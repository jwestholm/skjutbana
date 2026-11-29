"""Replay the actual trench hole finder, without camera, display or TCP.

Example (a new output directory is required)::
  python3 -m automation.trench_hole_replay --session SESSION --app-log app18.log \
      --settings POST_CALIBRATION_SETTINGS --baseline-source baseline.py --output NEW_DIR

The old reference lines have no timestamps and source-window recordings omit
startup reference frames. Such a replay is explicitly PARTIAL_REFERENCE_HISTORY,
not an end-to-end or physical validation. Truth is used only after detection.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import types

import cv2
import numpy as np

from src.engine import lens_model
from src.engine.camera_bin_store import open_camera_bin
from src.engine.source_recording import SourceSessionReader
from content.games import infinite_trench_holes as current


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_baseline(path):
    source = Path(path).read_text()
    # Remove only the acquisition dependency, preserving the detector calculation.
    acquisition = '        from src.engine.camera.camera_manager import camera_manager\n'
    snapshot = '        ring = camera_manager.get_ring_snapshot()'
    if acquisition not in source or snapshot not in source:
        raise ValueError('Expected the cf7523c legacy find() seam')
    source = source.replace(acquisition, '').replace(snapshot, '        ring = self._offline_ring')
    module = types.ModuleType('trench_replay_baseline')
    exec(compile(source, str(path), 'exec'), module.__dict__)
    return module


def make_mapper(settings):
    calibration = settings['camera_calibration']
    lens = lens_model.parse(calibration)
    homography = np.array(calibration['homography'], dtype=np.float32)
    vx, vy = settings['viewport'][:2]

    def camera_to_game(x, y):
        if lens is not None:
            sx, sy = lens_model.camera_to_screen(lens, x, y)
        else:
            sx, sy = cv2.perspectiveTransform(np.array([[[x, y]]], dtype='f4'), homography)[0, 0]
        return float(sx - vx), float(sy - vy)
    return camera_to_game


def decode_green(data, acquisition, box):
    # Same decode and transform order as SourceSessionReader.iter_camera_frames;
    # kept here to avoid importing the live camera singleton in an offline tool.
    image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError('Recorded camera frame cannot be decoded')
    rotation = int(acquisition.get('rotation', 0) or 0)
    code = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}.get(rotation)
    if code is not None:
        image = cv2.rotate(image, code)
    if acquisition.get('mirror_horizontal'):
        image = cv2.flip(image, 1)
    if acquisition.get('mirror_vertical'):
        image = cv2.flip(image, 0)
    x0, y0, x1, y1 = box
    return image[y0:y1, x0:x1, 1].copy()


def summary(rows, arm):
    results = [r[arm] for r in rows]
    return dict(shots=len(rows), correct=sum(r.get('error_px', math.inf) <= 3 for r in results),
                wrong=sum(r.get('error_px', 0) > 3 for r in results),
                statuses={s: sum(r['status'] == s for r in results) for s in sorted({r['status'] for r in results})})


def run(args):
    args.output.mkdir(parents=True, exist_ok=False)  # never overwrite a baseline
    cv2.setNumThreads(1)
    reader = SourceSessionReader(args.session)
    index = reader.camera_index()
    logs = [json.loads(line.split('[SKYTTEGRAV-DETECT] ', 1)[1])
            for line in args.app_log.read_text().splitlines() if '[SKYTTEGRAV-DETECT] {' in line]
    shots = [r for r in logs if 'shot_monotonic' in r and not r.get('reference')]
    settings = json.loads(args.settings.read_text())
    mapper = make_mapper(settings)
    baseline = load_baseline(args.baseline_source)
    finders = {}
    for name, module in [('baseline', baseline), ('current', current)]:
        finder = module.FlashHoleFinder(*settings['viewport'][2:])
        finder.reset()
        finder._to_game = mapper
        finders[name] = finder
    x0, y0, x1, y1, mask = finders['baseline']._build_area((2160, 3840, 3))
    for finder in finders.values():
        finder._area = (0, 0, x1 - x0, y1 - y0, mask)
        finder._to_game = lambda x, y: mapper(x + x0, y + y0)
    mapping_errors = [math.hypot(mapper(*c['cam'])[0] - c['x'], mapper(*c['cam'])[1] - c['y'])
                      for shot in shots for c in shot.get('candidates', [])]
    if mapping_errors and max(mapping_errors) > 0.2:
        raise ValueError('Settings do not match logged camera/game coordinates; use post-calibration settings')
    records = []
    with open_camera_bin(reader.directory) as camera:
        for number, shot in enumerate(shots):
            peak = shot['shot_monotonic']
            frames = []
            times, greens = [], []
            for row in index:
                timestamp = row['acquisition']['read_complete_monotonic']
                if peak - 0.30 <= timestamp <= peak + 1.10:
                    camera.seek(row['offset'])
                    greens.append(decode_green(camera.read(row['length']), row['acquisition'], (x0, y0, x1, y1)))
                    times.append(timestamp)
            for timestamp, green in zip(times, greens):
                frames.append(types.SimpleNamespace(acquisition={'read_complete_monotonic': float(timestamp)},
                              frame_bgr=np.broadcast_to(green[:, :, None], (*green.shape, 3))))
            rec = dict(index=number, peak=peak, truth=shot.get('test_hole'), live=shot)
            for name, finder in finders.items():
                if name == 'baseline':
                    finder._offline_ring = frames
                    result = finder.find(peak)
                else:
                    result = finder.find_frames(frames, peak)
                if result['status'] == 'HOLE' and rec['truth']:
                    result['error_px'] = math.hypot(result['x'] - rec['truth'][0], result['y'] - rec['truth'][1])
                rec[name] = result
                # Counterfactual single-step comparison: restore the historical
                # emitted-hole context. q references evolve from acquired frames.
                finder.known = [(r['x'], r['y']) for r in shots[:number + 1] if r['status'] == 'HOLE']
            records.append(rec)
            print(number, rec['baseline']['status'], rec['current']['status'], flush=True)
    report = dict(contract='PARTIAL_REFERENCE_HISTORY', tolerance_game_px=3,
                  limitation='Legacy reference timestamps/maps and some reference frames are absent. '
                  'This reproduces shot calculations and emitted context, not the missing reference lifecycle.',
                  session=str(args.session), app_log_sha256=digest(args.app_log),
                  settings_sha256=digest(args.settings), baseline_sha256=digest(args.baseline_source),
                  current_sha256=digest(Path(current.__file__)),
                  numpy=np.__version__, opencv=cv2.__version__,
                  mapping_max_error_px=max(mapping_errors, default=None),
                  baseline=summary(records, 'baseline'), current=summary(records, 'current'),
                  baseline_live_status_matches=sum(r['baseline']['status'] == r['live']['status'] for r in records),
                  rows=records)
    (args.output / 'results.json').write_text(json.dumps(report, indent=2))
    print(json.dumps({k: v for k, v in report.items() if k != 'rows'}, indent=2))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('session', 'app-log', 'settings', 'baseline-source', 'output'):
        parser.add_argument('--' + flag, type=Path, required=True)
    args = parser.parse_args()
    run(args)


if __name__ == '__main__':
    main()
