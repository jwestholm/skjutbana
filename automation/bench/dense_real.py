"""Registered real-shot OBJECT replay. Offline tile approximation; never promotes models.

The manifest's dense_real entry owns a model and explicit sessions/logs.
Metadata, labels, indices, models and training splits are hash pinned. Saved session calibration, never today's settings, maps
camera pixels. real_train is development data and must never be called a test.
"""
from __future__ import annotations
import argparse
import json
import math
import shutil
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import numpy as np
from .candidate_cache import file_hash


def read_rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def validate(config):
    if config.get('audio_cooldown_s') != 0.15:
        raise ValueError('Real OBJECT replay requires audio cooldown 0.15 s')
    seen = set()
    for entry in [config['model'], *config['sessions']]:
        fields = ('path',) if 'path' in entry else ('log', 'truth', 'session_metadata', 'camera_index')
        for field in fields:
            if file_hash(Path(entry[field])) != entry[field + '_sha256']:
                raise ValueError(f'Dense input changed: {entry[field]}')
        if entry.get('object_truth') and file_hash(Path(entry['object_truth'])) != entry['object_truth_sha256']:
            raise ValueError('Object truth changed')
        if 'session' in entry:
            session = str(Path(entry['session']).resolve())
            if session in seen: raise ValueError('Duplicate dense REAL session')
            seen.add(session)
            if Path(entry['session_metadata']).resolve() != Path(session) / 'session.json':
                raise ValueError('Metadata must belong to registered session')
            if Path(entry['camera_index']).resolve() != Path(session) / 'camera_index.jsonl':
                raise ValueError('Camera index must belong to registered session')
    if not seen: raise ValueError('Empty dense REAL registration')
    for item in config.get('training_files', []):
        if file_hash(Path(item['path'])) != item['sha256']:
            raise ValueError(f"Dense training input changed: {item['path']}")
    if config.get('training_files'):
        expected = {f'{split}{suffix}' for split in ('dev','val','real','test')
                    for suffix in ('.npz','_meta.jsonl','_shots.jsonl')}
        if {Path(i['path']).name for i in config['training_files']} != expected:
            raise ValueError('Dense training requires frozen dev/val/real/test inputs')


def frozen_mapper(settings):
    from src.engine import lens_model
    cal = settings['camera_calibration']
    lens = lens_model.parse(cal)
    H = np.asarray(cal['homography'], float)  # camera -> screen, as HitInput
    vx, vy = settings['viewport'][:2]
    def convert(x, y):
        if lens is not None:
            sx, sy = lens_model.camera_to_screen(lens, x, y)
        else:
            p = H @ [x, y, 1.0]
            sx, sy = p[:2] / p[2]
        return float(sx - vx), float(sy - vy)
    return convert


def cooldown_shots(shots, cooldown=0.15):
    accepted, previous = {}, -math.inf
    for sid, shot in sorted(shots.items(), key=lambda p: p[1]['peak_ts']):
        if shot['peak_ts'] - previous < cooldown: continue
        accepted[sid] = shot
        previous = shot['peak_ts']
    return accepted


def classify(obj, truth_objects, distance, tolerance=2.0):
    if obj is None: return 'uncertain'
    if truth_objects is None: return 'unlabelled'
    if not truth_objects: return 'false'
    if obj not in truth_objects or distance is None or distance > tolerance: return 'wrong'
    return 'correct'


def run(config, output):
    validate(config)
    from automation.can_dense_offline import Frames, load_shots
    from automation.can_peak_dataset import shot_rows
    from automation.can_peak_compare import rule_pick, model_pick, outcome_obj
    from src.engine.camera.dense_peak_model import FEATURES, FEATURES_V2, PeakModel
    from src.engine.game_objects.geometry import shape_contains
    out = Path(output); out.mkdir(parents=True, exist_ok=False)
    model = PeakModel(config['model']['path'])
    X, meta, manifest, details, reports = [], [], [], [], []
    for entry in config['sessions']:
        session = Path(entry['session'])
        settings = json.loads(Path(entry['session_metadata']).read_text())['settings']['content/settings.json']['content']
        to_game = frozen_mapper(settings)
        shots = cooldown_shots(load_shots(entry['log']))
        truth = {int(t['shot_id']): t for t in read_rows(entry['truth'])}
        object_truth = {int(t['shot_id']): t['truth_object'] for t in read_rows(entry['object_truth'])
                        if t.get('kind') == 'shot' and 'truth_object' in t} if entry.get('object_truth') else {}
        frames = Frames(session)
        counts = {arm: dict(correct=0, wrong=0, false=0, uncertain=0, unlabelled=0, correct_object=0, wrong_object=0, outside_2px=0) for arm in ('rule', 'shadow')}
        truth_hits = truth_misses = 0
        try:
            ordered = list(shots.items())
            for index, (sid, shot) in enumerate(ordered):
                nxt = ordered[index+1][1]['peak_ts'] if index+1 < len(ordered) else math.inf
                rows = shot_rows(shot, frames, to_game, nxt, bright_candidates=model.uses_bright)
                shapes = {p['object_id']: p.get('shape') for p in shot.get('per_object', [])}
                t = truth.get(sid)
                truth_xy = (t['camera_x'], t['camera_y']) if t else None
                gxy = to_game(*truth_xy) if t else None
                objects = [oid for oid, sh in shapes.items() if sh and shape_contains(sh, *gxy)] if t else None
                pairs = []
                for row in rows:
                    inside = [oid for oid, sh in shapes.items() if sh and shape_contains(sh, *row['game_xy'])]
                    dist = math.dist((row['cx'], row['cy']), truth_xy) if t else None
                    m = dict(session=session.name, sid=sid, truth=objects[0] if objects and len(objects)==1 else None,
                             exact=t is not None, dist=dist, distance_units='camera_px', inside=inside,
                             s=row['s'], game_xy=row['game_xy'], camera_xy=[row['cx'], row['cy']],
                             core=row['f'][1], bipolar=row['f'][2], split='real_train', label_valid=t is not None,
                             bright=row.get("bright", False))
                    pairs.append((row['f'], m))
                    if t: X.append(row['f']); meta.append(m)
                manifest.append(dict(session=session.name, sid=sid, truth=objects[0] if objects and len(objects)==1 else None,
                                     label_valid=t is not None, split='real_train', n_candidates=len(rows)))
                # Independent object labels can cover verified misses without an exact hole XY.
                scoring_objects = ([object_truth[sid]] if object_truth[sid] is not None else []) if sid in object_truth else objects
                if scoring_objects is not None:
                    if scoring_objects: truth_hits += 1
                    else: truth_misses += 1
                for arm, pick in [('rule', rule_pick(pairs)), ('shadow', model_pick(pairs, model)[0])]:
                    obj = outcome_obj(pick)
                    if obj == 'AMBIG': obj = None
                    distance = math.dist(pick['camera_xy'], truth_xy) if pick and t else None
                    result = 'unlabelled' if scoring_objects is None else classify(obj, scoring_objects, distance)
                    counts[arm][result] += 1
                    if obj and scoring_objects:
                        counts[arm]['correct_object' if obj in scoring_objects else 'wrong_object'] += 1
                        if distance is not None and distance > 2: counts[arm]['outside_2px'] += 1
                    details.append(dict(session=session.name, sid=sid, arm=arm, object=obj, truth_objects=scoring_objects,
                                        distance_camera_px=distance, outcome=result, candidates=len(rows)))
        finally:
            frames.fh.close()
        reports.append(dict(session=session.name, shots=len(shots), truth_hits=truth_hits, truth_misses=truth_misses, labelled=len(set(shots)&set(truth)), **counts))
    features = FEATURES_V2 if model.uses_bright else FEATURES
    np.savez_compressed(out/'real_train.npz', X=np.asarray(X, np.float32).reshape(-1, len(features)), features=np.array(features))
    for name, rows in [('real_train_meta', meta), ('real_train_shots', manifest), ('decisions', details)]:
        (out/f'{name}.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    report = dict(status='SHADOW_ONLY', live_authority=False, measurement='OFFLINE_OBJECT_TILE_APPROXIMATION',
                  model_sha256=config['model']['path_sha256'], audio_cooldown_s=0.15,
                  training_split='real_train; never test; exact labels in camera pixels', sessions=reports,
                  hard_constraint_pass=all(r[a]['wrong']==r[a]['false']==0 for r in reports for a in ('rule','shadow')),
                  registration=config)
    (out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


def train_registered(config, replay_output):
    """Copy fixed dense splits into a new run; add REAL only to fitting."""
    validate(config)
    if not config.get('training_files'): return None
    out = Path(replay_output) / 'peak_model'
    out.mkdir(exist_ok=False)
    for item in config['training_files']:
        shutil.copyfile(item['path'], out / Path(item['path']).name)
    from automation.can_peak_model import main as train_peak_model
    with (out / 'training.log').open('w') as log, redirect_stdout(log), redirect_stderr(log):
        train_peak_model([str(out), '--real-train', str(replay_output)])
    trained = json.loads((out/'model.json').read_text())
    return dict(status='SHADOW_ONLY', live_authority=False, model_sha256=file_hash(out/'model.json'),
                metrics={k: trained.get(k) for k in ('dev_oof','val','test','real_dev_only','real_train_development')},
                path=str(out/'model.json'))


def main():
    p = argparse.ArgumentParser(); p.add_argument('--manifest', required=True); p.add_argument('--output', required=True)
    a = p.parse_args()
    config = json.loads(Path(a.manifest).read_text())['dense_real']
    report = run(config, a.output)
    report['training'] = train_registered(config, a.output)
    (Path(a.output)/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))

if __name__ == '__main__': main()
