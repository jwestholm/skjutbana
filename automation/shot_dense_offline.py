"""Recorded projected-dot evaluation using the actual dense viewport query.

Offline candidate evaluation, NOT live-path-equivalent scheduling or physical
validation. No display, camera reader, running app, or today's settings used.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
from types import SimpleNamespace as S
import numpy as np
from automation.can_dense_offline import Frames
from automation.bench.dense_real import frozen_mapper
from src.engine.camera.object_physical_query import ObjectPhysicalQuery
from src.engine.input.object_hit_v2223 import (ObjectShotSnapshotV2223, GameHitRegionV240,
    transform_game_rect_to_camera_aabb)
from src.engine.shot_dense_hit import select_pre


def truth_rows(path):
    rows = {}
    decoder = json.JSONDecoder()
    for line in path.read_text(errors='replace').splitlines():
        if '[TEST-SHOT-RESULT] ' in line:
            r, _ = decoder.raw_decode(line.split('[TEST-SHOT-RESULT] ', 1)[1])
            rows[(r['n'], r['peak_ts'])] = r
        elif line.startswith('{'):
            r = json.loads(line)
            if 'peak_ts' in r and 'game_xy' in r:
                rows[(r['n'], r['peak_ts'])] = r
    return list(rows.values())


def classify(xy, truth):
    if xy is None:
        return 'uncertain', None
    distance = math.dist(xy, truth)
    return ('correct' if distance <= 6 else 'far'), distance


def replay(session, shots):
    settings = json.loads((session/'session.json').read_text())['settings']['content/settings.json']['content']
    vp = tuple(settings['viewport'])
    to_game = frozen_mapper(settings)
    from src.engine import lens_model
    lens = lens_model.parse(settings['camera_calibration'])
    inv = np.linalg.inv(np.asarray(settings['camera_calibration']['homography'], float))
    def to_camera(x, y):
        if lens is not None:
            return lens_model.screen_to_camera(lens, x, y)
        p = inv @ [x, y, 1.]
        return tuple(p[:2]/p[2])
    region = GameHitRegionV240('__dense_shot_viewport__',0,0,vp[2],vp[3],metadata={
        'dense_shot':True, 'physical_query':{'mode':'OBJECT','result_semantics':'OBJECT_HIT','evidence_method':'dense'}})
    camera_region = transform_game_rect_to_camera_aabb(region, vp, to_camera)
    frames = Frames(session)
    previous = -math.inf
    output = []
    for truth in sorted(shots, key=lambda r:r['peak_ts']):
        pk = truth['peak_ts']
        if not frames.ts[0] <= pk <= frames.ts[-1]:
            continue
        # Index rows are references, matching CameraManager ring selection exactly.
        refs = [S(timestamp=float(t), index=i) for i,t in enumerate(frames.ts) if pk-.4 <= t <= pk-.08]
        pre_refs = select_pre(refs, pk, previous)
        snap = ObjectShotSnapshotV2223(truth['n'], pk, pk, (), game_regions=(region,),
            camera_regions=(camera_region,), transform_available=True, viewport_xywh=vp)
        pre = [S(timestamp=f.timestamp,frame_bgr=frames.gray(f.index)) for f in pre_refs]
        q = ObjectPhysicalQuery(snap, pre, camera_to_game=to_game)
        next_pk = min((r['peak_ts'] for r in shots if r['peak_ts'] > pk+.15), default=math.inf)
        age=max(.35,float(os.environ.get('SKJUTBANA_OBJECT_DENSE_POST_AGE_S',.35)))
        need=max(3,int(os.environ.get('SKJUTBANA_OBJECT_DENSE_POST_FRAMES',3)))
        post_indices = np.where((frames.ts >= pk+age) & (frames.ts <= pk+q.deadline_s) & (frames.ts < next_pk))[0][:need]
        for i in post_indices:
            if q.final: break
            q.observe(S(timestamp=float(frames.ts[i]),frame_bgr=frames.gray(int(i))), delivered_ts=float(frames.ts[i]))
        if not q.final: q.finish_deadline(pk+q.deadline_s)
        xy = None
        if q.result['status'] == 'PHYSICAL_HIT':
            xy = q.result['hypotheses'][0]['game_xy']
            if xy is None or not (0 <= xy[0] < vp[2] and 0 <= xy[1] < vp[3]): xy = None
        verdict, distance = classify(xy, truth['game_xy'])
        output.append(dict(n=truth['n'],game=truth['game'],mode=truth['mode'],peak_ts=pk,
            truth_xy=truth['game_xy'],game_xy=xy,verdict=verdict,distance_px=distance,
            reason=q.result['reason'],pre_ts=q.pre_times,post_ts=[float(frames.ts[i]) for i in post_indices],
            live_hits=truth.get('hits'),dense_peaks=q.result.get('dense_peaks')))
        previous = pk
    frames.fh.close()
    return output


def sha(path, length=None):
    h = hashlib.sha256()
    with path.open('rb') as f:
        remaining = path.stat().st_size if length is None else length
        while remaining:
            block = f.read(min(remaining,1024*1024))
            if not block: raise ValueError('Source truncated during snapshot')
            h.update(block); remaining -= len(block)
    return h.hexdigest()


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--lab',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    report={'qualification':'offline candidate evaluation; projected dots; not physical validation',
        'false_semantics':'false aliases far (distance >6 px), not a second category; false_on_verified_miss unavailable',
        'scope':'whole-viewport counterfactual on every recorded game; live adapter excludes explicit OBJECT/ZONE/EXACT/shot_only',
        'environment':{k:v for k,v in os.environ.items() if k.startswith(('SKJUTBANA_OBJECT_DENSE','SKJUTBANA_H15','SKJUTBANA_OBJECT_RENDER_MASK'))},
        'inputs':{},'source_hashes':{},'games':{}}
    all_rows=[]
    session_root = a.lab/'sessions' if (a.lab/'sessions').exists() else a.lab
    for config in sorted(session_root.iterdir()):
        if not config.is_dir(): continue
        paths=[a.lab/f'app_{config.name}.log',a.lab/f'results_{config.name}.jsonl']
        truths={}
        for path in paths:
            if path.exists():
                frozen=a.out/'inputs'/path.name
                frozen.parent.mkdir(parents=True,exist_ok=True)
                data=path.read_bytes()
                frozen.write_bytes(data[:data.rfind(b'\n')+1])
                report['inputs'][str(path)] = {'snapshot':str(frozen),'sha256':sha(frozen)}
                for r in truth_rows(frozen): truths[(r['n'],r['peak_ts'])]=r
        for session in sorted(config.iterdir()):
            if not (session/'session.json').exists(): continue
            frozen=a.out/'inputs'/config.name/session.name
            frozen.mkdir(parents=True)
            for name in ('session.json','camera_index.jsonl'):
                data=(session/name).read_bytes()
                if name.endswith('jsonl'): data=data[:data.rfind(b'\n')+1]
                (frozen/name).write_bytes(data)
                report['inputs'][str(session/name)]={'snapshot':str(frozen/name),'sha256':sha(frozen/name)}
            # Keep data in place. Pin the exact byte prefix addressed by frozen index rows.
            index=[json.loads(l) for l in (frozen/'camera_index.jsonl').read_text().splitlines()]
            length=max((r['offset']+r['length'] for r in index),default=0)
            source=(session/'camera.bin').resolve()
            (frozen/'camera.bin').symlink_to(source)
            report['inputs'][str(source)]={'prefix_bytes':length,'sha256':sha(source,length)}
            rows=replay(frozen,list(truths.values()))
            for r in rows:
                r.update(config=config.name,session=str(session))
                key=config.name+'/'+r['game']
                counts=report['games'].setdefault(key,dict(correct=0,far=0,uncertain=0,false=0,false_on_verified_miss=None,total=0))
                counts[r['verdict']]+=1;counts['total']+=1
                counts['false']+=r['verdict']=='far'
            all_rows+=rows
    for file in (Path(__file__),Path('src/engine/shot_dense_hit.py'),Path('src/engine/camera/object_physical_query.py'),Path('src/engine/shot_dense_h15.py')):
        report['source_hashes'][str(file)]=sha(file)
    (a.out/'shots.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in all_rows))
    (a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report['games'],indent=2))

if __name__=='__main__': main()
