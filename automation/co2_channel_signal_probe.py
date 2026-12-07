"""Read-only per-channel local-change diagnostic for labelled CO2 AR15 sessions.

This is an exploratory signal probe, not a detector or an accuracy evaluation.
It compares a 11 px diameter impact patch with a 10..20 px local annulus in
three BGR channels, using three nearest camera frames around PRE and A35-like
timestamps. Fixed, labelled no-impact windows provide spatial negative samples.
No thresholds are selected or installed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import cv2
import numpy as np

from src.engine.camera.camera_manager import apply_frame_transform
from src.engine.camera_bin_store import open_camera_bin


DEFAULT_SESSIONS = (
    Path('/data/skjutbana/source_sessions/20261118T155321Z_04f1be81'),
    Path('/data/skjutbana/source_sessions/20261118T135339Z_da06f87a_ar15cut'),
)
CONTROL_POINTS = ((1750, 1100), (2050, 1250), (2350, 1400),
                  (2650, 1550), (1900, 1600), (2500, 1100))
WINDOW_RADIUS = 20
PRE_OFFSET_S = -0.10
POST_OFFSET_S = 0.72


def local_bgr_darkening(pre: np.ndarray, post: np.ndarray) -> list[float]:
    """Return annulus-minus-impact-patch change for B,G,R (positive is darker)."""
    if pre.shape != post.shape or pre.ndim != 3 or pre.shape[2] != 3:
        raise ValueError('pre and post must be same-sized BGR crops')
    h, w = pre.shape[:2]
    yy, xx = np.ogrid[:h, :w]
    cx, cy = w // 2, h // 2
    radius2 = (xx - cx) ** 2 + (yy - cy) ** 2
    impact = radius2 <= 25
    annulus = (radius2 >= 100) & (radius2 <= 400)
    delta = post.astype(np.float32) - pre.astype(np.float32)
    return [float(np.median(delta[annulus, channel]) -
                  np.median(delta[impact, channel])) for channel in range(3)]


class SessionFrames:
    def __init__(self, source: Path):
        self.source = source
        self.rows = [json.loads(line) for line in (source / 'camera_index.jsonl').read_text().splitlines()]
        self.times = np.asarray([row['acquisition']['receive_wall_ts'] for row in self.rows], dtype=float)
        self.handle = open_camera_bin(source)

    def close(self):
        self.handle.close()

    def event_features(self, timestamp: float, points: list[tuple[int, int]],
                       pre_offset_s: float = PRE_OFFSET_S,
                       post_offset_s: float = POST_OFFSET_S) -> list[list[float]]:
        targets = (timestamp + pre_offset_s, timestamp + post_offset_s)
        pre_indices = [int(i) for i in np.argsort(np.abs(self.times - targets[0]))[:3]]
        post_indices = [int(i) for i in np.argsort(np.abs(self.times - targets[1]))[:3]]
        return self.features_at_indices(pre_indices, post_indices, points)

    def features_at_indices(self, pre_indices: list[int], post_indices: list[int],
                            points: list[tuple[int, int]]) -> list[list[float]]:
        indices = set(pre_indices + post_indices)
        images = {}
        for i in indices:
            row = self.rows[i]
            self.handle.seek(int(row['offset']))
            encoded = self.handle.read(int(row['length']))
            image = cv2.imdecode(np.frombuffer(encoded, np.uint8), cv2.IMREAD_COLOR)
            if image is None:
                raise RuntimeError(f'cannot decode indexed frame {i}')
            acquisition = row['acquisition']
            images[i] = apply_frame_transform(
                image, int(acquisition.get('rotation', 0) or 0),
                bool(acquisition.get('mirror_horizontal')),
                bool(acquisition.get('mirror_vertical')))

        medians = []
        for frame_indices in (pre_indices, post_indices):
            target_crops = []
            for x, y in points:
                crops = []
                for i in frame_indices:
                    x0, y0 = x - WINDOW_RADIUS, y - WINDOW_RADIUS
                    crop = images[i][y0:y0 + 2 * WINDOW_RADIUS + 1,
                                     x0:x0 + 2 * WINDOW_RADIUS + 1]
                    if crop.shape[:2] != (2 * WINDOW_RADIUS + 1,) * 2:
                        raise RuntimeError(f'point {(x, y)} leaves image bounds')
                    crops.append(crop.astype(np.float32))
                target_crops.append(np.median(np.stack(crops), axis=0))
            medians.append(target_crops)
        return [local_bgr_darkening(pre, post)
                for pre, post in zip(medians[0], medians[1])]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def probe_session(source: Path) -> dict:
    source = Path(source)
    truths = [json.loads(line) for line in (source / 'ground_truth.jsonl').read_text().splitlines()]
    positive = [row for row in truths if 'camera_x' in row and
                row.get('weapon') == 'co2_ar15']
    controls = [row for row in truths if row.get('kind') == 'no_impact']
    frames = SessionFrames(source)
    try:
        positive_values = []
        for row in positive:
            point = (round(float(row['camera_x'])), round(float(row['camera_y'])))
            value = frames.event_features(float(row['wall_ts']), [point])[0]
            positive_values.append(dict(wall_ts=row['wall_ts'], xy=list(point),
                                        note=row.get('note'), bgr=value))
        negative_values = []
        for row in controls:
            points = [point for point in CONTROL_POINTS
                      if all(math.dist(point, (float(p['camera_x']), float(p['camera_y']))) >= 30
                             for p in positive)]
            if not points:
                continue
            values = frames.event_features(float(row['wall_ts']), list(points))
            negative_values.extend(dict(wall_ts=row['wall_ts'], xy=list(point), bgr=value)
                                   for point, value in zip(points, values))
    finally:
        frames.close()

    p = np.asarray([row['bgr'] for row in positive_values], dtype=float)
    n = np.asarray([row['bgr'] for row in negative_values], dtype=float)
    summary = {}
    for label, values in (('positive', p), ('no_impact_control', n)):
        summary[label] = dict(n=len(values), median=values_median(values),
                              p90=np.percentile(values, 90, axis=0).round(3).tolist() if len(values) else None,
                              max=values.max(axis=0).round(3).tolist() if len(values) else None,
                              fraction_any_channel_ge_3=float(np.mean(np.max(values, axis=1) >= 3))
                              if len(values) else None)
    return dict(session=source.name, method=dict(pre_offset_s=PRE_OFFSET_S,
                post_offset_s=POST_OFFSET_S, frames_per_state=3, impact_radius_px=5,
                annulus_radius_px=[10, 20], channel_order='BGR', control_points=CONTROL_POINTS),
                input_sha256={name: _sha256(source / name) for name in
                              ('camera_index.jsonl', 'ground_truth.jsonl', 'session.json',
                               'camera_chunks.json', 'camera.bin.zc')},
                positive=positive_values, no_impact_control=negative_values, summary=summary)


def probe_f9_archive(archive: Path) -> dict:
    """Measure the five visually reviewed F9 candidates in the saved CO2 round."""
    archive = Path(archive)
    audit_path = archive / 'audits/215532_manual/audit.json'
    audit = json.loads(audit_path.read_text())
    source_dirs = sorted((archive / 'source').glob('*'))
    if len(source_dirs) != 1:
        raise RuntimeError(f'expected one source session under {archive / "source"}, got {len(source_dirs)}')
    source = source_dirs[0]
    shot_log = None
    for line in (archive / 'app.log').read_text(errors='replace').splitlines():
        marker = '[OBJECT-HIT-CURRENT] '
        if marker not in line:
            continue
        try:
            row = json.loads(line.split(marker, 1)[1])
        except json.JSONDecodeError:
            continue
        if row.get('shot_id') == 1 and row.get('pre_frame_ts'):
            shot_log = row
            break
    if shot_log is None:
        raise RuntimeError('cannot find first shot PRE frame set in app.log')
    frames = SessionFrames(source)
    pre_indices = [int(np.argmin(np.abs(frames.times - float(t))))
                   for t in shot_log['pre_frame_ts']]
    audit_ts = float(audit['frame_ts'][-1])
    eligible = np.flatnonzero(frames.times <= audit_ts)
    if not len(eligible):
        raise RuntimeError('no indexed frame at or before F9 audit')
    post_index = int(eligible[-1])
    frame_times = frames.times.copy()
    points = [tuple(round(float(v)) for v in row['camera_xy']) for row in audit['holes']]
    try:
        values = frames.features_at_indices(pre_indices, [post_index], points)
    finally:
        frames.close()
    qualitative = ('visually_new_dark_1', 'visually_new_dark_2',
                   'ambiguous_overlap_1', 'ambiguous_overlap_2', 'preexisting')
    measurements = []
    for row, point, value, note in zip(audit['holes'], points, values, qualitative):
        measurements.append(dict(camera_xy=list(point), qualitative_review=note,
                                 max_channel_ge_3=max(value) >= 3, bgr=value,
                                 audit_area=row.get('area'), audit_depth=row.get('depth')))
    input_files = [archive / 'app.log', audit_path,
                   source / 'camera_index.jsonl', source / 'session.json',
                   source / 'camera.bin']
    return dict(validation='separate physical CO2 session; F9 candidates have qualitative photo review, no per-shot XY attribution',
                archive=str(archive), source_session=source.name,
                pre_frame_ts=[frame_times[i] for i in pre_indices],
                audit_last_frame_ts=audit_ts,
                selected_post_frame_ts=frame_times[post_index],
                selected_post_frame_gap_ms=round((audit_ts - frame_times[post_index]) * 1000, 1),
                method=dict(pre_frames=len(pre_indices), post_frames=1, impact_radius_px=5,
                            annulus_radius_px=[10, 20], channel_order='BGR'),
                input_sha256={str(path): _sha256(path) for path in input_files if path.exists()},
                candidates=measurements,
                summary=dict(candidate_count=len(measurements),
                             candidate_positions_any_channel_ge_3=sum(r['max_channel_ge_3']
                                                                      for r in measurements)))


def values_median(values: np.ndarray):
    return np.median(values, axis=0).round(3).tolist() if len(values) else None


def screen_to_camera_xy(homography: np.ndarray, screen_xy: tuple[float, float]) -> tuple[int, int]:
    point = np.linalg.inv(np.asarray(homography, dtype=float)) @ np.asarray(
        [screen_xy[0], screen_xy[1], 1.0])
    point = point[:2] / point[2]
    return round(float(point[0])), round(float(point[1]))


def probe_projected_run(run_dir: Path) -> dict:
    """Measure projected weak dots and peak-only controls in a saved live capture."""
    run_dir = Path(run_dir)
    results_path = run_dir / 'results.json'
    result_data = json.loads(results_path.read_text())
    events = result_data.get('range_target_game', result_data)
    source_dirs = sorted((run_dir / 'source').glob('*'))
    if len(source_dirs) != 1:
        raise RuntimeError(f'expected one source session under {run_dir / "source"}, got {len(source_dirs)}')
    source = source_dirs[0]
    session_path = source / 'session.json'
    session = json.loads(session_path.read_text())
    settings = session['settings']['content/settings.json']['content']
    homography = np.asarray(settings['camera_calibration']['homography'], dtype=float)
    frames = SessionFrames(source)
    groups = {'projected_weak_dot': [], 'peak_only_control': []}
    try:
        for event in events:
            mode = event.get('mode')
            if mode == 'xy':
                group = 'projected_weak_dot'
            elif mode == 'peak_only':
                group = 'peak_only_control'
            else:
                continue
            screen = event.get('screen_xy')
            if not screen or event.get('drawn') is None:
                continue
            xy = screen_to_camera_xy(homography, screen)
            value = frames.event_features(float(event['drawn']), [xy],
                                          pre_offset_s=-0.12, post_offset_s=0.16)[0]
            groups[group].append(dict(event_n=event.get('n'), drawn=event['drawn'],
                                       screen_xy=screen, camera_xy=list(xy), bgr=value))
    finally:
        frames.close()
    summary = {}
    for label, rows in groups.items():
        array = np.asarray([row['bgr'] for row in rows], dtype=float)
        summary[label] = dict(n=len(array), median=values_median(array),
                              p90=np.percentile(array, 90, axis=0).round(3).tolist() if len(array) else None,
                              max=array.max(axis=0).round(3).tolist() if len(array) else None,
                              fraction_any_channel_ge_3=float(np.mean(np.max(array, axis=1) >= 3))
                              if len(array) else None)
    camera_blob = next((source / name for name in ('camera.bin.zc', 'camera.bin')
                        if (source / name).exists()), None)
    inputs = [results_path, run_dir / 'plan.json', source / 'camera_index.jsonl', session_path]
    if camera_blob is not None:
        inputs.append(camera_blob)
    return dict(validation='projected marks from saved live camera capture; signal-only diagnostic, not physical-hit validation',
                run=str(run_dir), source_session=source.name,
                method=dict(pre_offset_s=-0.12, post_offset_s=0.16, frames_per_state=3,
                            impact_radius_px=5, annulus_radius_px=[10, 20],
                            channel_order='BGR', coordinates='inverse saved camera-to-screen homography'),
                input_sha256={str(path): _sha256(path) for path in inputs if path.exists()},
                projected_weak_dot=groups['projected_weak_dot'],
                peak_only_control=groups['peak_only_control'], summary=summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sessions', nargs='*', type=Path, default=DEFAULT_SESSIONS)
    parser.add_argument('--projected-run', type=Path,
                        help='also score one saved live projected-dot run directory')
    parser.add_argument('--f9-archive', type=Path,
                        help='also measure reviewed F9 candidates from one archived physical CO2 session')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = dict(validation='same-session exploratory channel signal probe; not detector replay, holdout, or physical acceptance',
                  sessions=[probe_session(source) for source in args.sessions])
    if args.projected_run:
        result['projected_run'] = probe_projected_run(args.projected_run)
    if args.f9_archive:
        result['f9_archive'] = probe_f9_archive(args.f9_archive)
    rendered = json.dumps(result, indent=2)
    if args.output:
        args.output.write_text(rendered + '\n')
    print(rendered)


if __name__ == '__main__':
    main()
