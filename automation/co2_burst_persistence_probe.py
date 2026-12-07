"""Read-only probe of whether burst candidates persist in the next burst's PRE image.

This is a diagnostic only. It does not modify detector or gameplay decisions.
Run with a source-session directory and its burst replay JSON report.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import cv2
import numpy as np

from src.engine.camera.camera_manager import apply_frame_transform
from src.engine.camera_bin_store import open_camera_bin


def change_metrics(pre, post, later, x, y, radius=7):
    """Measure dark/light change persistence in a fixed square around camera XY."""
    xi, yi = round(x), round(y)
    slices = (slice(yi-radius, yi+radius+1), slice(xi-radius, xi+radius+1))
    d1 = post[slices] - pre[slices]
    d2 = later[slices] - pre[slices]
    nonzero = d1 != 0
    agreement = float(np.mean(np.sign(d1[nonzero]) == np.sign(d2[nonzero]))) if np.any(nonzero) else None
    a = d1.ravel() - np.mean(d1)
    b = d2.ravel() - np.mean(d2)
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    cosine = float(np.dot(a, b) / denom) if denom else None
    return dict(post_minus_pre_mean=float(np.mean(d1)),
                later_minus_pre_mean=float(np.mean(d2)),
                sign_agreement=agreement, spatial_change_cosine=cosine)


def probe(source, report_path):
    source, report_path = Path(source), Path(report_path)
    report = json.loads(report_path.read_text())
    index_path = source / 'camera_index.jsonl'
    truth_path = source / 'ground_truth.jsonl'
    rows = [json.loads(line) for line in index_path.read_text().splitlines()]
    timestamps = np.asarray([row['acquisition']['receive_wall_ts'] for row in rows], dtype=float)
    truths = [json.loads(line) for line in truth_path.read_text().splitlines()]
    file_handle = open_camera_bin(source)
    cache = {}

    def frame(timestamp):
        idx = int(np.argmin(np.abs(timestamps - float(timestamp))))
        if abs(timestamps[idx] - timestamp) > .002:
            raise RuntimeError(f'frame timestamp mismatch: requested {timestamp}, got {timestamps[idx]}')
        if idx not in cache:
            row = rows[idx]
            file_handle.seek(int(row['offset']))
            encoded = file_handle.read(int(row['length']))
            image = cv2.imdecode(np.frombuffer(encoded, np.uint8), cv2.IMREAD_COLOR)
            if image is None:
                raise RuntimeError(f'cannot decode indexed frame {idx}')
            acq = row['acquisition']
            image = apply_frame_transform(image, int(acq.get('rotation', 0) or 0),
                                          bool(acq.get('mirror_horizontal')),
                                          bool(acq.get('mirror_vertical')))
            cache[idx] = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32)
        return cache[idx]

    groups = [row for row in report['engine_statuses'] if row.get('members') and not row.get('status')]
    results = []
    try:
        for i, current in enumerate(groups[:-1]):
            pre = np.median(np.stack([frame(t) for t in current['pre_ts']]), axis=0)
            post = np.median(np.stack([frame(t) for t in current['a_ts']]), axis=0)
            later = np.median(np.stack([frame(t) for t in groups[i+1]['pre_ts']]), axis=0)
            local_truth = []
            for row in truths:
                if 'camera_x' not in row:
                    continue
                if current['members'][0][1]-.01 <= row['wall_ts'] <= current['members'][-1][1]+.01:
                    point = (float(row['camera_x']), float(row['camera_y']))
                    if all(math.dist(point, prev) > 4 for prev in local_truth):
                        local_truth.append(point)
            for candidate in current.get('A35', {}).get('holes', []):
                x, y = candidate['camera_xy']
                metrics = change_metrics(pre, post, later, x, y)
                nearest = min((math.dist((x, y), point) for point in local_truth), default=float('inf'))
                results.append(dict(burst=current.get('burst'), xy=[x, y],
                                    truth_distance_px=round(nearest, 2) if math.isfinite(nearest) else None,
                                    label=('matched_gt' if nearest <= 6 else
                                           'unlabelled_control' if not local_truth else 'unmatched_candidate'),
                                    **{k: round(v, 3) if v is not None else None
                                       for k, v in metrics.items()}))
    finally:
        file_handle.close()
    hashes = {}
    for path in (index_path, truth_path, source/'session.json', report_path):
        hashes[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    return dict(validation='same-session exploratory exact-frame persistence diagnostic; no threshold selected; not holdout',
                source_session=source.name, report=str(report_path), input_sha256=hashes,
                candidate_count=len(results), candidates=results)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('source_session', type=Path)
    parser.add_argument('burst_report', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = probe(args.source_session, args.burst_report)
    rendered = json.dumps(result, indent=2)
    if args.output:
        args.output.write_text(rendered + '\n')
    print(rendered)


if __name__ == '__main__':
    main()
