"""Read-only real-shot loss audit; offline tile approximation, never live validation."""
from __future__ import annotations
import argparse, json, math, re, shutil
from pathlib import Path
import cv2
import numpy as np
from automation.bench.dense_real import frozen_mapper, cooldown_shots, read_rows
from automation.bench.candidate_cache import file_hash
from automation.can_dense_offline import Frames, load_shots
from automation.can_peak_dataset import shot_rows
from automation.can_peak_compare import outcome_obj
from src.engine.game_objects.geometry import shape_contains
from src.engine.shot_dense_h15 import _core_bipolar
from src.engine.camera.dense_peak_model import feature_frame_indices
from src.engine.winner_selection_flags import h11_kernel


import os as _os
# The live dense core gate (object_physical_query; 0.09 since 2026-12-03). Arms 0.15/0.1 stay for continuity.
LIVE_CORE = float(_os.environ.get('SKJUTBANA_OBJECT_DENSE_MIN_CORE', '0.09'))
LIVE_ARM = str(LIVE_CORE)


def pick(rows, threshold):
    dark = sorted([r for r in rows if not r.get('bright')], key=lambda r:-r['s'])
    holey = [r for r in dark if r['core'] >= threshold and (r['core'] >= .4 or r['bipolar'] <= 1.8)]
    import os
    iso_core = float(os.environ.get('SKJUTBANA_OBJECT_DENSE_ISOLATED_MIN_CORE', '0.06'))   # parity with live
    for candidates, minimum, ratio in ((holey,11,1.15),(dark,18,1.5)):
        if candidates and candidates[0]['s'] >= minimum and (len(candidates)==1 or candidates[0]['s'] >= ratio*candidates[1]['s']):
            if candidates is dark and candidates[0]['core'] < iso_core:
                continue
            return candidates[0]
    return None


def signal(pre, post):
    """Centered 101px crop; same H15 math with full filter support at center."""
    if pre.shape != (101,101) or post.shape != pre.shape: return None
    d = 1-post/np.maximum(pre,1)
    d -= cv2.blur(d,(41,41))
    mf = cv2.filter2D(d,cv2.CV_32F,h11_kernel())
    noise = np.sqrt(np.maximum(cv2.blur(d*d,(31,31)),1e-8))+1e-3
    core,bip = _core_bipolar(pre,post,50,50)
    return dict(core=core,bipolar=bip,matched_filter=float(mf[50,50]),local_noise=float(noise[50,50]),score=float(mf[50,50]/noise[50,50]))


def truth_label(row):
    if row is None: return "UNKNOWN"
    label=row.get("truth_object", "UNKNOWN")
    if label in ("UNKNOWN", "EXCLUDED") or ("pending" in row.get("source", "") and "not visible" in row.get("note", "")):
        return "UNKNOWN"
    return label


def crop(frame, xy):
    x,y=map(lambda v:int(round(v)),xy)
    return frame[y-50:y+51,x-50:x+51].copy()


def discover():
    base=Path('/data/skjutbana/evaluation_runs')
    cfg=json.loads(Path('/data/skjutbana/nightly/dataset_manifest.json').read_text())['dense_real']
    entries={Path(e['session']).name:dict(e) for e in cfg['sessions']}
    for directory in (base/'can_real_20261121',base/'can_real_20261122'):
        for truth in sorted(directory.glob('truth*.jsonl')):
            suffix=truth.stem.removeprefix('truth')
            log=directory/('live'+suffix+'.log')
            if not log.exists(): continue
            matches=re.findall(r'\[SOURCE-RECORD\] recording to (\S+)',log.read_text(errors='replace'))
            if not matches: continue
            session=Path(matches[0]); key=session.name
            if key in entries: entries[key]['object_truth']=str(truth)
            else: entries[key]=dict(session=str(session), log=str(log), truth=str(session/'ground_truth.jsonl'),object_truth=str(truth), session_metadata=str(session/'session.json'))
    # Real rounds labelled automatically from board audits (automation/nightly_real.py, audit_truth): truth XY per
    # assigned shot; the object label follows from the frozen shapes (outside every shape = verified miss).
    for directory in sorted((base/'real_rounds').glob('*/')):
        log=directory/'app.log'; truths=sorted(directory.glob('audit_truth_*.jsonl'))
        if not log.exists() or not truths: continue
        if '[DART] start' in log.read_text(errors='replace'):
            continue   # dart rounds are HIT/XY scoring, evaluated by automation/dart_real_eval (not object replay)
        matches=re.findall(r'\[SOURCE-RECORD\] recording to (\S+)',log.read_text(errors='replace'))
        if not matches: continue
        session=Path(matches[0]); merged=directory/'truth_merged.jsonl'
        rows_out=[]
        for t in truths: rows_out.extend(l for l in t.read_text().splitlines() if l.strip())
        merged.write_text('\n'.join(rows_out)+'\n')
        entries[session.name]=dict(session=str(session), log=str(log), truth=str(merged), session_metadata=str(session/'session.json'))
    return list(entries.values())


def run(output):
    output.mkdir(exist_ok=False,parents=True)
    entries=discover(); reports=[]
    (output/'inputs.json').write_text(json.dumps(entries,indent=2))
    for e in entries:
        session=Path(e['session']); dest=output/session.name; dest.mkdir()
        print(session.name,flush=True)
        frames=Frames(session)
        settings=json.loads(Path(e['session_metadata']).read_text())['settings']['content/settings.json']['content']
        mapper=frozen_mapper(settings)
        raw=load_shots(e['log']); shots=cooldown_shots(raw)
        truth={int(t['shot_id']):t for t in read_rows(e['truth'])} if Path(e['truth']).exists() else {}
        objects={int(t['shot_id']):t for t in read_rows(e['object_truth'])} if e.get('object_truth') else {}
        prepared={}; results=[]; tiles=[]
        ordered=list(shots.items())
        for n,(sid,shot) in enumerate(ordered):
            nxt=ordered[n+1][1]['peak_ts'] if n+1<len(ordered) else math.inf
            shapes={p['object_id']:p.get('shape') for p in shot.get('per_object',[])}
            rows=shot_rows(shot,frames,mapper,nxt,bright_candidates=False)
            for r in rows:
                r.update(core=float(r['f'][1]),bipolar=float(r['f'][2]),inside=[o for o,s in shapes.items() if s and shape_contains(s,*r['game_xy'])])
                r.pop('f')
            t=truth.get(sid); ot=objects.get(sid)
            # Pending/unlocated holes explicitly remain unknown, never verified misses.
            label=truth_label(ot)
            xy=[t['camera_x'],t['camera_y']] if t and 'camera_x' in t else None
            if xy and not ot:
                inside=[o for o,s in shapes.items() if s and shape_contains(s,*mapper(*xy))]
                label=inside[0] if len(inside)==1 else (None if not inside else 'UNKNOWN')
            arms={}
            for threshold in sorted({.15,.10,LIVE_CORE},reverse=True):
                p=pick(rows,threshold); obj=outcome_obj(p)
                if obj=='AMBIG': obj=None
                distance=math.dist([p['cx'],p['cy']],xy) if p and xy else None
                outcome=('unknown' if label=='UNKNOWN' else 'uncertain' if obj is None else 'false' if label is None else 'wrong_object' if obj!=label else 'coordinate_error' if distance is not None and distance>2 else 'correct')
                arms[str(threshold)]=dict(pick=p,object=obj,outcome=outcome,distance_camera_px=distance)
            result=dict(sid=sid,peak_ts=shot['peak_ts'],truth=ot or t,label=label,truth_xy=xy,live_object=shot.get('object_id'),arms=arms,candidates=rows)
            if xy:
                pre_i,post_i=feature_frame_indices(frames.ts,shot['peak_ts'],shot.get('pre_frame_ts',[]),next_peak=nxt)
                if pre_i and len(post_i)==3:
                    pre=np.median([crop(frames.gray(i),xy) for i in pre_i],axis=0).astype(np.float32)
                    post=np.median([crop(frames.gray(i),xy) for i in post_i],axis=0).astype(np.float32)
                    result['signal']=signal(pre,post)
                    prepared[sid]=(xy,pre,shot['peak_ts'],nxt)
                    tile=np.hstack([pre,post,np.clip(128+128*(1-post/np.maximum(pre,1)),0,255)]).astype('uint8')
                    tile=cv2.copyMakeBorder(tile,22,0,0,0,cv2.BORDER_CONSTANT,value=255)
                    cv2.putText(tile,f'shot {sid}: PRE | POST | ratio diff',(3,15),cv2.FONT_HERSHEY_SIMPLEX,.38,0,1)
                    tiles.append(tile)
            if label not in (None,'UNKNOWN') and (arms['0.15']['outcome']!='correct' or shot.get('object_id')!=label):
                near=[(i+1,r) for i,r in enumerate(rows) if xy and math.dist([r['cx'],r['cy']],xy)<=4]
                s=result.get('signal')
                if not xy: cause='unresolved_missing_exact_truth_xy'
                elif not s: cause='timing_missing_exact_frames'
                elif arms['0.15']['outcome']=='coordinate_error': cause='mapping_or_truth_alignment_boundary'
                elif not near: cause='invisible_or_unproposed_requires_crop_review'
                elif arms['0.15']['outcome']=='correct': cause='timing_audio_delivery_or_live_replay_difference'
                else: cause='proposed_rejected'
                result['loss']=dict(category=cause,truth_peak_ranks=[i for i,r in near],gates=[dict(rank=i,min_core=r['core']<.15,bipolar=r['core']<.4 and r['bipolar']>1.8,score=r['s']<11) for i,r in near])
            results.append(result)
        # Stream each frame only once for every independently located hole, including after later shots.
        with (dest/'signal_time.jsonl').open('w') as f:
            for i,ts in enumerate(frames.ts):
                active=[(sid,v) for sid,v in prepared.items() if ts>=v[2]-.4]
                if not active: continue
                frame=frames.gray(i)
                for sid,(xy,pre,peak,nxt) in active:
                    m=signal(pre,crop(frame,xy))
                    f.write(json.dumps(dict(sid=sid,frame_index=i,dt=float(ts-peak),after_next_shot=bool(ts>=nxt),**(m or {})))+'\n')
        frames.fh.close()
        if tiles: cv2.imwrite(str(dest/'contact_sheet.png'),np.vstack(tiles))
        (dest/'shots.json').write_text(json.dumps(results,indent=2))
        newly=[]
        holes=[(sid,[t['camera_x'],t['camera_y']]) for sid,t in truth.items() if 'camera_x' in t]
        for r in results:
            a,b=r['arms']['0.15'],r['arms']['0.1']
            if b['object'] and (not a['object'] or a['pick']!=b['pick']):
                p=b['pick']; nearest=min([(math.dist([p['cx'],p['cy']],xy),sid) for sid,xy in holes],default=(None,None))
                newly.append(dict(sid=r['sid'],camera_xy=[p['cx'],p['cy']],object=b['object'],outcome=b['outcome'],nearest_truth_distance=nearest[0],nearest_truth_sid=nearest[1],new_hole=(nearest[1]==r['sid'] and nearest[0]<=2) if holes else None))
        counts={arm:{k:sum(r['arms'][arm]['outcome']==k for r in results) for k in ('correct','wrong_object','coordinate_error','false','uncertain','unknown')} for arm in sorted({a for r in results for a in r['arms']})}
        reports.append(dict(session=session.name,shots=len(results),truth_hits=sum(r['label'] not in (None,'UNKNOWN') for r in results),truth_misses=sum(r['label'] is None for r in results),raw_events=len(raw),cooldown_excluded=len(raw)-len(shots),exact_holes=len(prepared),counts=counts,newly_accepted=newly,losses=[dict(sid=r['sid'],**r['loss']) for r in results if 'loss' in r]))
        (output/'report.json').write_text(json.dumps(reports,indent=2))

def reuse(output, baseline):
    """Reuse immutable measured pixels/candidates; correct excluded-label accounting only."""
    for item in json.loads((baseline/'input_hashes.json').read_text()):
        if file_hash(Path(item['path'])) != item['sha256']:
            raise ValueError('Cached source changed: '+item['path'])
    reports=json.loads((baseline/'report.json').read_text())
    entries=json.loads((baseline/'inputs.json').read_text())
    if len(reports)!=len(entries): raise ValueError('Incomplete cached replay')
    shutil.copytree(baseline,output)
    for report in reports:
        path=output/report['session']/'shots.json'
        shots=json.loads(path.read_text())
        for r in shots:
            if r['label']=='EXCLUDED':
                r['label']='UNKNOWN'
                r.pop('loss',None)
                for arm in r['arms'].values(): arm['outcome']='unknown'
        path.write_text(json.dumps(shots,indent=2))
        report['truth_hits']=sum(r['label'] not in (None,'UNKNOWN') for r in shots)
        report['truth_misses']=sum(r['label'] is None for r in shots)
        report['losses']=[dict(sid=r['sid'],**r['loss']) for r in shots if 'loss' in r]
        report['counts']={arm:{k:sum(r['arms'][arm]['outcome']==k for r in shots) for k in ('correct','wrong_object','coordinate_error','false','uncertain','unknown')} for arm in sorted({a for r in shots for a in r['arms']})}
    (output/'report.json').write_text(json.dumps(reports,indent=2))
    (output/'CACHE_PROVENANCE.json').write_text(json.dumps(dict(baseline=str(baseline),baseline_report_sha256=file_hash(baseline/'report.json'),change='EXCLUDED truth labels count as UNKNOWN; measured candidates, signals, coordinates unchanged'),indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',type=Path,required=True)
    p.add_argument('--reuse',type=Path,help='Reuse a complete hash-verified measurement; preserve it')
    a=p.parse_args()
    reuse(a.output,a.reuse) if a.reuse else run(a.output)
