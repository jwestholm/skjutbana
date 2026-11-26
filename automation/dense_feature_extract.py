"""Task H: re-extract frozen split attempts from recorded pixels, never old X.

python3 -m automation.dense_feature_extract --output NEW_DIR [--jobs 2]
Preserves v6aug session splits and all attempts including zero-candidate shots.
Augmented DEV attempts are regenerated deterministically with seed 6, depth .3..1,
scale .8..1.2 and existing stamps; new draw order is explicitly not historical v6.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import re
import shutil
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import numpy as np
from automation.bench.candidate_cache import file_hash
from automation.bench.dense_real import frozen_mapper, cooldown_shots, read_rows
from automation.can_dense_offline import Frames, load_shots
from automation.can_peak_dataset import shot_rows
from automation.can_peak_augment import AugFrames
from automation.loss_taxonomy import discover, truth_label
from src.engine.camera.dense_peak_model import FEATURES_V2, FEATURE_CONTRACT
from src.engine.game_objects.geometry import shape_contains

BASE = Path('/data/skjutbana/evaluation_runs')
FROZEN = BASE/'can_peak_model_20261121/v6aug'


def registration():
    sources={}
    for directory in ('can_projected_20261121','can_real_20261121'):
        for log in sorted((BASE/directory).glob('*.log')):
            matches=re.findall(r'\[SOURCE-RECORD\] recording to (\S+)',log.read_text(errors='replace'))
            if matches:
                session=Path(matches[0]); sources[session.name]=dict(session=str(session),log=str(log))
    entries=[]
    for split in ('dev','val','test','real'):
        by=defaultdict(list)
        for s in read_rows(FROZEN/f'{split}_shots.jsonl'): by[s['session']].append(s)
        for session, attempts in by.items():
            entry=dict(**sources[session],split=split,attempts=attempts)
            entry['harness']=str(Path(entry['log']).with_suffix('.jsonl'))
            if split=='real':entry['harness']=str(Path(entry['log']).parent/'truth.jsonl')
            entries.append(entry)
    # Full real inventory: exact holes, object-only labels, verified misses and UNKNOWN.
    for e in discover(): entries.append(dict(e,split='real_sessions'))
    # The old Can real split is already present in the real inventory. Do not double-fit it.
    return entries


def extract(entry):
    import cv2
    cv2.setNumThreads(1)
    session=Path(entry['session']); print('extract',entry['split'],session.name,flush=True)
    settings=json.loads((session/'session.json').read_text())['settings']['content/settings.json']['content']
    mapping=frozen_mapper(settings)
    shots=cooldown_shots(load_shots(entry['log']))
    ordered=sorted(shots, key=lambda sid:shots[sid]['peak_ts'])
    following={sid: shots[ordered[i+1]]['peak_ts'] if i+1<len(ordered) else math.inf for i,sid in enumerate(ordered)}
    base=Frames(session); frames=AugFrames(base)
    exact={int(t['shot_id']):t for t in read_rows(entry['truth'])} if entry.get('truth') and Path(entry['truth']).exists() else {}
    objects={int(t['shot_id']):t for t in read_rows(entry['object_truth'])} if entry.get('object_truth') else {}
    if entry['split']=='real_sessions':
        attempts=[dict(sid=sid) for sid in ordered]
    else: attempts=entry['attempts']
    X=[]; meta=[]; manifest=[]; diagnostics=[]
    bank=None
    try:
        for attempt in attempts:
            vsid=attempt['sid']; sid=vsid%100000; augmented=vsid>=100000
            shot=shots.get(sid)
            if shot is None:
                raise ValueError(f'Missing frozen attempt {session.name}/{vsid}')
            shapes={p['object_id']:p.get('shape') for p in shot.get('per_object',[])}
            frames.stamp=None; target=None; target_camera=None
            if entry['split']=='real_sessions':
                t=exact.get(sid); ot=objects.get(sid)
                target_camera=[t['camera_x'],t['camera_y']] if t and 'camera_x' in t else None
                label=truth_label(ot)
                if target_camera and not ot:
                    ins=[o for o,s in shapes.items() if s and shape_contains(s,*mapping(*target_camera))]
                    label=ins[0] if len(ins)==1 else (None if not ins else 'UNKNOWN')
                truth=label; valid=label!='UNKNOWN'
            else:
                truth=attempt['truth']; valid=True
                # Exact synthetic targets are read from the source harness, never candidate outputs.
                truthfile=Path(entry['harness'])
                if not exact:
                    exact={int(t['shot_id']):t for t in read_rows(truthfile) if t.get('kind')=='shot' and t.get('shot_id') is not None}
                t=exact.get(sid,{})
                target=t.get('truth_game_xy') if t.get('source')!='operator_visual' else None
            if augmented:
                from src.engine.offline.hole_stamps import StampSet
                if bank is None: bank=StampSet()
                seed=int.from_bytes(hashlib.sha256(f'6:{session.name}:{vsid}'.encode()).digest()[:8],'little')
                rng=np.random.default_rng(seed)
                regs=[r for r in shot['frozen_regions'] if shapes.get(r.get('object_id'))] or shot['frozen_regions']
                for _ in range(200):
                    r=regs[int(rng.integers(len(regs)))]; x,y,w,h=r['camera_aabb']
                    cx,cy=rng.uniform(x,x+w),rng.uniform(y,y+h)
                    from src.engine.camera.object_physical_query import _dense_dx
                    gx,gy=mapping(cx,cy); gx+=_dense_dx(gx)
                    inside=[o for o,s in shapes.items() if s and shape_contains(s,gx,gy)]
                    if len(inside)==1:
                        truth=inside[0]; target=[gx,gy]; break
                else: raise ValueError('No augmentation target')
                frames.stamp=(bank.patch(rng,float(rng.uniform(.8,1.2)),extra_blur_px=.4)[0]*float(rng.uniform(.3,1))).astype(np.float32)
                frames.cx,frames.cy,frames.t0=cx,cy,shot['peak_ts']+.02
            rows=shot_rows(shot,frames,mapping,following[sid],bright_candidates=True)
            exact_available=target_camera is not None or target is not None
            sh=dict(session=session.name,sid=vsid,truth=truth,label_valid=valid,
                exact=exact_available,augmented=augmented,n_candidates=len(rows),split=entry['split'])
            manifest.append(sh)
            for r in rows:
                inside=[o for o,s in shapes.items() if s and shape_contains(s,*r['game_xy'])]
                distance=math.dist([r['cx'],r['cy']],target_camera) if target_camera else math.dist(r['game_xy'],target) if target else None
                m=dict(sh,inside=inside,dist=distance,distance_units='camera_px' if target_camera else 'game_px',
                    tolerance=2. if target_camera else 3.,camera_xy=[r['cx'],r['cy']],game_xy=r['game_xy'],s=r['s'],bright=r['bright'],core=r['f'][1],bipolar=r['f'][2])
                X.append(r['f']);meta.append(m)
        return entry['split'],np.asarray(X,np.float32).reshape(-1,len(FEATURES_V2)),meta,manifest
    finally: base.fh.close()


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True,type=Path);p.add_argument('--jobs',default=2,type=int);p.add_argument('--registration',type=Path,help='Reuse a frozen input registration instead of discovery')
    a=p.parse_args();a.output.mkdir(parents=True,exist_ok=False)
    shutil.copyfile("src/engine/camera/dense_peak_model.py", a.output/"dense_peak_model_at_extraction.py")
    entries=json.loads(a.registration.read_text()) if a.registration else registration()
    for e in entries:
        required=[Path(e['log']),Path(e['session'])/'session.json',Path(e['session'])/'camera_index.jsonl']
        if e.get('harness'):required.append(Path(e['harness']))
        for path in required:
            if not path.exists():raise FileNotFoundError(path)
    (a.output/'registration.json').write_text(json.dumps(entries,indent=2))
    paths=set()
    for e in entries:
        session=Path(e['session'])
        paths.update([Path(e['log']),session/'session.json',session/'camera_index.jsonl'])
        for key in ('truth','object_truth'):
            if e.get(key) and Path(e[key]).exists():paths.add(Path(e[key]))
        harness=Path(e.get('harness') or Path(e['log']).with_suffix('.jsonl'))
        if harness.exists():paths.add(harness)
    paths.update(FROZEN.glob('*_shots.jsonl'))
    paths.update(Path('src/engine/camera').glob('dense_peak_model.py'))
    (a.output/'input_hashes.json').write_text(json.dumps([dict(path=str(f.resolve()),sha256=file_hash(f)) for f in sorted(paths)],indent=2))
    combined=defaultdict(lambda:[[],[],[]])
    shards=a.output/'sessions';shards.mkdir()
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        pending={pool.submit(extract,e):e for e in entries}
        for future in as_completed(pending):
            e=pending[future]
            split,X,meta,shots=future.result()
            name=f"{split}_{Path(e['session']).name}"
            np.savez_compressed(shards/f'{name}.npz',X=X,features=np.array(FEATURES_V2))
            for suffix,rows in (('meta',meta),('shots',shots)):
                (shards/f'{name}_{suffix}.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
            combined[split][0].append(X);combined[split][1].extend(meta);combined[split][2].extend(shots)
            print('completed',name,len(shots),len(X),flush=True)
    for split,(arrays,meta,shots) in combined.items():
        np.savez_compressed(a.output/f'{split}.npz',X=np.concatenate(arrays),features=np.array(FEATURES_V2))
        for suffix,rows in (('meta',meta),('shots',shots)):
            (a.output/f'{split}_{suffix}.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    (a.output/'extraction.json').write_text(json.dumps(dict(status='SHADOW_ONLY',contract=FEATURE_CONTRACT,
        measurement='OFFLINE_RECORDED_TILE_FEATURES; not live-path-equivalent replay',
        augmentation='new stable SHA256 seed per attempt; historical v6 draws not reconstructed',
        splits={s:dict(candidates=sum(len(x) for x in v[0]),shots=len(v[2])) for s,v in combined.items()}),indent=2))


if __name__=='__main__':main()
