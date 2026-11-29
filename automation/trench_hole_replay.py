"""Replay the actual trench hole finder, without camera, display or TCP.

Example (a new output directory is required)::
  python3 -m automation.trench_hole_replay --session SESSION --app-log app18.log \
      --settings POST_CALIBRATION_SETTINGS --baseline-source baseline.py --output NEW_DIR

Timestamped reference flashes are replayed in order, including resets. Older
recordings lack some reference times/frames and are explicitly marked
PARTIAL_REFERENCE_HISTORY. --truth-proxy accepts reviewed camera-coordinate
labels (never detector inputs); --settings-timeline handles calibration changes
at reference boundaries. Neither contract is independent physical validation.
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

CURRENT_SOURCE_SHA256 = hashlib.sha256(Path(current.__file__).read_bytes()).hexdigest()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_baseline(path):
    source = Path(path).read_text()
    # Remove only the acquisition dependency, preserving the detector calculation.
    acquisition = '        from src.engine.camera.camera_manager import camera_manager\n'
    snapshot = '        ring = camera_manager.get_ring_snapshot()'
    if 'def find_frames(' not in source:
        if acquisition not in source or snapshot not in source:
            raise ValueError('Expected find_frames() or the cf7523c legacy find() seam')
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
    return dict(shots=len(rows), labelled_shots=sum(bool(r.get('truth_points')) for r in rows),
                unverified_emissions=sum(r['status'] == 'HOLE' and 'error_px' not in r for r in results),
                correct=sum(r.get('error_px', math.inf) <= 3 for r in results),
                wrong=sum(r.get('error_px', 0) > 3 for r in results),
                statuses={s: sum(r['status'] == s for r in results) for s in sorted({r['status'] for r in results})})


def run(args):
    args.output.mkdir(parents=True, exist_ok=False)  # never overwrite a baseline
    cv2.setNumThreads(1)
    reader = SourceSessionReader(args.session)
    index = reader.camera_index()
    logs = [json.loads(line.split('[SKYTTEGRAV-DETECT] ', 1)[1])
            for line in args.app_log.read_text().splitlines() if '[SKYTTEGRAV-DETECT] {' in line]
    events = [r for r in logs if 'shot_monotonic' in r]
    shots = [r for r in events if not r.get('reference')]
    complete_references = bool(events and events[0].get('reference')) and all(
        'shot_monotonic' in r for r in logs if r.get('reference'))
    settings = json.loads(args.settings.read_text())
    timeline_path = getattr(args, 'settings_timeline', None)
    timeline = json.loads(timeline_path.read_text()) if timeline_path else []
    if timeline != sorted(timeline, key=lambda item: item['since_monotonic']):
        raise ValueError('Calibration timeline must be ordered by monotonic time')
    proxy_path = getattr(args, 'truth_proxy', None)
    proxy = json.loads(proxy_path.read_text()) if proxy_path else None
    if proxy is not None and proxy.get('schema') != 'trench-hole-proxy-1':
        raise ValueError('Unsupported proxy schema')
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
    mapping_errors = []
    records = []
    reference_records = []
    calibration_records = []
    geometry_cache = {}
    used_proxy_peaks = set()
    previous_calibration = None
    with open_camera_bin(reader.directory) as camera:
        for number, shot in enumerate(events):
            peak = shot['shot_monotonic']
            event_settings = args.settings
            for item in timeline:
                if peak >= item['since_monotonic']:
                    event_settings = Path(item['settings'])
            cfg = json.loads(event_settings.read_text())
            mapper = make_mapper(cfg)
            # Every calibration switch occurs at a reference in the real log.
            calibration_hash = digest(event_settings)
            if previous_calibration is not None and calibration_hash != previous_calibration and not shot.get('reference'):
                raise ValueError('Calibration changed without a recorded reference flash')
            previous_calibration = calibration_hash
            if calibration_hash not in geometry_cache:
                geometry = current.FlashHoleFinder(*cfg['viewport'][2:])
                geometry._to_game = mapper
                geometry_cache[calibration_hash] = geometry._build_area(
                    tuple(index[0]['acquisition'].get('frame_shape', [2160, 3840, 3])))
            x0, y0, x1, y1, mask = geometry_cache[calibration_hash]
            for finder in finders.values():
                finder._area = (0, 0, x1 - x0, y1 - y0, mask)
                finder._to_game = lambda x, y: mapper(x + x0, y + y0)
            calibration_records.append(dict(event=number, path=str(event_settings), sha256=calibration_hash))
            for c in shot.get('candidates', []):
                gx, gy = mapper(*c['cam'])
                mapping_errors.append(math.hypot(gx - c['x'], gy - c['y']))
            if mapping_errors and max(mapping_errors) > 0.2:
                raise ValueError('Calibration does not match logged coordinates; use a calibration timeline')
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
            truth_points = [shot['test_hole']] if shot.get('test_hole') else []
            label = None
            if proxy is not None and not shot.get('reference'):
                labels = [r for r in proxy['shots'] if abs(float(r['shot_monotonic']) - peak) <= 0.05]
                if len(labels) > 1:
                    raise ValueError('Ambiguous proxy-to-shot time match')
                if labels:
                    label = labels[0]
                    label_peak = float(label['shot_monotonic'])
                    if label_peak in used_proxy_peaks:
                        raise ValueError('Proxy label reused by multiple shots')
                    used_proxy_peaks.add(label_peak)
                    truth_points = [mapper(*h['camera_xy']) for h in label.get('holes', [])
                                    if h['confidence'] in ('high', 'medium')]
            rec = dict(index=number, peak=peak, truth=shot.get('test_hole'),
                       truth_points=truth_points, proxy_label=label, live=shot)
            for name, finder in finders.items():
                if name == 'baseline' and not hasattr(finder, 'find_frames'):
                    finder._offline_ring = frames
                    result = finder.find(peak, reference=bool(shot.get('reference')))
                else:
                    result = finder.find_frames(frames, peak, reference=bool(shot.get('reference')))
                if result['status'] == 'HOLE' and truth_points:
                    result['error_px'] = min(math.hypot(result['x'] - tx, result['y'] - ty) for tx, ty in truth_points)
                for candidate in result.get('candidates', []):
                    # find_frames sees a cropped view; published camera XY must
                    # remain canonical full-frame coordinates, not crop-local.
                    candidate['cam'] = [int(candidate['cam'][0] + x0), int(candidate['cam'][1] + y0)]
                rec[name] = result
                # Counterfactual single-step comparison: restore the historical
                # emitted-hole context. q references evolve from acquired frames.
                if not complete_references:
                    finder.known = [(r['x'], r['y']) for r in shots if r['shot_monotonic'] <= peak and r['status'] == 'HOLE']
            (reference_records if shot.get('reference') else records).append(rec)
            print(number, rec['baseline']['status'], rec['current']['status'], flush=True)
    report = dict(contract='TIMESTAMPED_REFERENCE_REPLAY' if complete_references else 'PARTIAL_REFERENCE_HISTORY',
                  tolerance_game_px=3, truth_basis=proxy.get('basis') if proxy else 'projected_test_holes',
                  limitation='Proxy labels are image-derived, not independent physical truth. '
                  + ('' if complete_references else 'Some legacy reference times/frames are absent.'),
                  session=str(args.session), app_log_sha256=digest(args.app_log),
                  settings_sha256=digest(args.settings), baseline_sha256=digest(args.baseline_source),
                  current_sha256=CURRENT_SOURCE_SHA256,
                  camera_index_sha256=digest(args.session / 'camera_index.jsonl'),
                  truth_proxy_sha256=digest(proxy_path) if proxy_path else None,
                  detector_parameters={name: {key: getattr(module, key, None) for key in
                      ('MIN_SCORE', 'MIN_LIT_DIP', 'COMPACT_WEAK_ENABLED', 'WEAK_SCORE_FLOOR', 'WEAK_COMPONENT_MAX_AREA')}
                      for name, module in [('baseline', baseline), ('current', current)]},
                  calibrations=calibration_records,
                  numpy=np.__version__, opencv=cv2.__version__,
                  mapping_max_error_px=max(mapping_errors, default=None),
                  baseline=summary(records, 'baseline'), current=summary(records, 'current'),
                  baseline_live_status_matches=sum(r['baseline']['status'] == r['live']['status'] for r in records),
                  baseline_live_xy_matches=sum(all(r['baseline'].get(k) == r['live'].get(k) for k in ('status', 'x', 'y'))
                                               for r in records),
                  baseline_live_frame_counts_match=sum(all(r['baseline'][k] == r['live'][k]
                      for k in ('pre_frames', 'lit_frames')) for r in records + reference_records),
                  references=reference_records,
                  rows=records)
    (args.output / 'results.json').write_text(json.dumps(report, indent=2))
    print(json.dumps({k: v for k, v in report.items() if k != 'rows'}, indent=2))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('session', 'app-log', 'settings', 'baseline-source', 'output'):
        parser.add_argument('--' + flag, type=Path, required=True)
    parser.add_argument('--settings-timeline', type=Path)
    parser.add_argument('--truth-proxy', type=Path)
    args = parser.parse_args()
    run(args)


if __name__ == '__main__':
    main()
