"""Offline board-hole temporal labelling. No detector decisions are truth."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
import numpy as np

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def rows(path):
    return [json.loads(s) for s in Path(path).read_text().splitlines() if s.strip()]


def depth(frame, xy):
    """Dimensionless dark core relative to annulus; fixed camera XY, no snapping."""
    x, y = (int(round(v)) for v in xy)
    patch = frame[max(0,y-10):y+11, max(0,x-10):x+11]
    if patch.shape != (21,21):
        return float('nan')
    yy, xx = np.mgrid[-10:11,-10:11]; r = xx*xx+yy*yy
    ring = float(np.median(patch[(r>=49)&(r<=100)]))
    return 1-float(np.mean(patch[r<=9]))/max(ring,1)


def peak_step(ts, v, shots):
    """Fallback (2026-11-26): darkening STEP measured at each shot itself - PRE in [peak-0.4, peak-0.08], POST in
    [peak+0.35, peak+1.0] (the engine's own windows).  Projected animation after a hit (Snögubbar: parasol flies,
    snowman melts) creates later transitions that confuse the free onset search; it does not change these windows.
    Assign only if exactly one shot shows a clear, persistent step and it is >= 2x every other shot's step."""
    ts, v = np.asarray(ts), np.asarray(v)
    rows = []
    for s in shots:
        pk = s['peak_ts']
        pre = v[(ts >= pk - .4) & (ts <= pk - .08)][-3:]
        post = v[(ts >= pk + .35) & (ts <= pk + 1.0)][:3]
        if len(pre) < 3 or len(post) < 3 or not np.all(np.isfinite(np.r_[pre, post])):
            continue
        change = float(np.median(post) - np.median(pre))
        noise = float(np.median(abs(pre - np.median(pre))))
        ok = change >= max(.025, 6 * noise) and float(min(post)) - float(np.median(pre)) >= .6 * change
        rows.append((change, ok, s))
    good = [r for r in rows if r[1]]
    if len(good) != 1:
        return None
    best = good[0]
    others = [r[0] for r in rows if r is not best and r[0] > 0]
    if others and best[0] < 2 * max(others):
        return None
    return dict(shot_id=best[2]['shot_id'], needs_review=False, confidence='peak_step_supported',
                reason='peak_step', candidates=[best[2]],
                onset_evidence=dict(step=best[0], other_steps=sorted(others, reverse=True)[:3]))


def onset(ts, values, shots):
    """Only preceding PRE and subsequent persistence samples; never cross next peak for proof.

    Scan chronological transitions independently of shot identity. Three samples on
    each side suppress single-frame flashes. A large recording gap stays an interval.
    """
    ts, v = np.asarray(ts), np.asarray(values)
    options = []
    for i in range(3,len(v)-2):
        pre, post = v[i-3:i], v[i:i+3]
        if not np.all(np.isfinite(np.r_[pre,post])): continue
        change = float(np.median(post)-np.median(pre))
        noise = float(np.median(abs(pre-np.median(pre))))
        if change < max(.025,6*noise): continue
        # All POST samples must retain a majority of the change.
        if min(post)-np.median(pre) < .6*change: continue
        # The interval covers receipt/exposure uncertainty (not calibrated exposure).
        lo, hi = float(ts[i-1]-.20), float(ts[i])
        candidates = [s for s in shots if lo <= s['peak_ts'] <= hi]
        # Do not borrow persistence from beyond another shot.
        if any(hi < s['peak_ts'] <= ts[i+2] for s in shots): continue
        options.append(dict(change=change, interval=[lo,hi], last_pre_ts=float(ts[i-1]),
                            first_post_ts=hi, persistence_end_ts=float(ts[i+2]),
                            gap_s=float(ts[i]-ts[i-1]), candidates=candidates))
    step = peak_step(ts, v, shots)
    if not options:
        if step is not None:
            return step
        return dict(shot_id=None, needs_review=True, confidence='unresolved',
                    reason='weak_signal_or_missing_frames', candidates=shots, onset_evidence=None)
    best = max(options,key=lambda o:o['change'])
    # Similar separate transitions are competing physical explanations.
    competing = [o for o in options if o['change'] >= .8*best['change'] and
                 abs(o['first_post_ts']-best['first_post_ts']) > .6]
    candidates = {s['shot_id']:s for o in [best,*competing] for s in o['candidates']}
    unique = len(best['candidates']) == 1 and not competing
    causal_valid=False
    if len(best['candidates']) == 1:
        peak=best['candidates'][0]['peak_ts']
        pre_idx=np.where(ts <= peak-.08)[0][-3:]
        post_idx=np.where(ts >= best['first_post_ts'])[0][:3]
        if len(pre_idx)==3 and len(post_idx)==3:
            pre=v[pre_idx]; post=v[post_idx]
            change=float(np.median(post)-np.median(pre))
            causal_valid=bool(np.all(np.isfinite(np.r_[pre,post])) and
                              change >= max(.025,6*float(np.median(abs(pre-np.median(pre))))) and
                              min(post)-np.median(pre) >= .6*change)
            best['causal_pre_ts']=ts[pre_idx].tolist()
            best['causal_post_ts']=ts[post_idx].tolist()
            best['causal_darkening']=change
            best['causal_pre_depth']=pre.tolist()
            best['causal_post_depth']=post.tolist()
    unique = unique and causal_valid
    if not unique and step is not None:
        return step
    if not unique:
        grouped = group_step(ts, v, shots)
        if grouped is not None:
            return grouped
    return dict(shot_id=best['candidates'][0]['shot_id'] if unique else None,
                needs_review=not unique, confidence='temporal_supported' if unique else 'unresolved',
                reason='persistent_onset' if unique else ('hole_without_shot' if not candidates else 'missing_or_weak_causal_reference' if len(best['candidates'])==1 and not causal_valid else 'ambiguous_onset'),
                candidates=list(candidates.values()), onset_evidence=best)


PAIR_S = 0.15   # same as the engine's dense pairing: a second peak 64-97 ms after a shot is its impact/echo

# Shot-group step (2026-12-04): in PANG the game draws the hit object's NAME over the hit spot ~0.4-1.9 s after the
# shot.  The hole itself is visible at +0.2-0.35 s, but the text makes a much larger transition at the hole, so the
# free onset search picks the text time ("hole_without_shot", 12 of 15 unresolved holes on 3 Dec) and peak_step's
# POST window (+0.35..+1.0 s) is spoiled by the same text.  Here every shot GROUP (a shot and its echo peaks
# <= GROUP_S apart) is tested at its own time only: PRE = last 3 frames <= first peak - 0.08 s, POST = first 3 frames
# in [first peak + EARLY_POST_S, next group).  Assign only if exactly one group shows a clear persistent step and it
# is >= 2x every other group's step.  Causal at the shot, independent of later picture changes; separate confidence.
GROUP_S = 0.45
EARLY_POST_S = 0.20


def group_step(ts, v, shots):
    ts, v = np.asarray(ts), np.asarray(v)
    groups = []
    for s in sorted(shots, key=lambda s: s['peak_ts']):
        if groups and s['peak_ts'] - groups[-1][-1]['peak_ts'] <= GROUP_S:
            groups[-1].append(s)
        else:
            groups.append([s])
    rows = []
    for k, g in enumerate(groups):
        t0 = g[0]['peak_ts']
        nxt = groups[k + 1][0]['peak_ts'] if k + 1 < len(groups) else np.inf
        prev = groups[k - 1][-1]['peak_ts'] if k else -np.inf
        sel_pre = (ts <= t0 - .08) & (ts > prev)            # never a PRE from before another shot
        sel_post = (ts >= t0 + EARLY_POST_S) & (ts < nxt)
        pre, post = v[sel_pre][-3:], v[sel_post][:3]
        if len(pre) < 3 or len(post) < 3 or not np.all(np.isfinite(np.r_[pre, post])):
            continue
        if ts[sel_pre][-1] < t0 - .5 or ts[sel_post][0] > t0 + .6:
            continue                                         # recording gap around the shot: not measurable
        change = float(np.median(post) - np.median(pre))
        noise = float(np.median(abs(pre - np.median(pre))))
        ok = change >= max(.025, 6 * noise) and float(min(post)) - float(np.median(pre)) >= .6 * change
        rows.append((change, ok, g, pre, post))
    good = [r for r in rows if r[1]]
    if len(good) != 1:
        return None
    best = good[0]
    others = [r[0] for r in rows if r is not best and r[0] > 0]
    if others and best[0] < 2 * max(others):
        return None
    g = best[2]
    return dict(shot_id=g[0]['shot_id'], needs_review=False, confidence='group_step_supported',
                reason='step_at_shot_group', candidates=g,
                onset_evidence=dict(step=best[0], group=[s['shot_id'] for s in g], other_steps=sorted(others, reverse=True)[:3],
                                    pre_depth=best[3].tolist(), post_depth=best[4].tolist()))


def merge_followers(shots):
    """One physical shot gives two audio peaks (report + impact, measured 65-97 ms apart); the engine pairs them
    (paired_follower_of / gameplay_owner=False).  Logs may not carry that flag, so pair by time here as well."""
    out = []
    for s in shots:
        if out and s['peak_ts'] - out[-1]['peak_ts'] <= PAIR_S:
            out[-1].setdefault('followers', []).append(s['shot_id'])
            continue
        out.append(dict(s))
    return out


def collect_shots(session, audit, log=None):
    found = {}
    def add(s):
        if s.get('gameplay_owner') is False:
            return
        if s.get('shot_id') is not None and s.get('peak_ts') is not None:
            sid = s['shot_id']; t = float(s['peak_ts'])
            if sid in found and abs(found[sid]['peak_ts']-t)>.01:
                raise ValueError('Conflicting shot timestamps/IDs')
            found[sid] = dict(shot_id=sid,peak_ts=t,source='scanner_peak')
    for s in audit.get('shots',[]): add(s)
    for name in ('shots.jsonl','events.jsonl'):
        p=session/name
        if p.exists():
            for s in rows(p): add(s.get('data',s))
    if log:
        from automation.can_dense_offline import load_shots
        for s in load_shots(log).values(): add(s)
    if found: return merge_followers(sorted(found.values(),key=lambda s:s['peak_ts']))
    # Audio peaks are opportunities, never proof of shots or impacts. IDs are local.
    idx=session/'audio_index.jsonl'
    if not idx.exists(): return []
    threshold=float(audit.get('audio_peak_threshold',.28)); previous=-float('inf')
    with (session/'audio.pcm').open('rb') as f:
        for r in rows(idx):
            b=r['block']; t=float(b['receive_wall_ts'])
            f.seek(r['offset']); pcm=np.frombuffer(f.read(r['length']),dtype='<i2')
            if len(pcm) and np.max(abs(pcm.astype(float)))/32768>=threshold and t-previous>=.15:
                previous=t; sid='audio_'+str(len(found)+1)
                found[sid]=dict(shot_id=sid,peak_ts=t,source='audio_threshold_opportunity')
    return merge_followers(list(found.values()))


def run(session, audit_dir, out, log=None):
    audit=json.loads((audit_dir/'audit.json').read_text())
    if audit.get('summary',{}).get('baseline'):
        raise ValueError('Baseline audit cannot identify NEW holes; provide an after audit')
    paths=[out,Path(str(out)+'.review.json'),Path(str(out)+'.shots.jsonl')]
    if any(p.exists() for p in paths): raise FileExistsError('Refusing to overwrite output or sidecars')
    holes=audit.get('holes',[]); shots=collect_shots(session,audit,log)
    start=-float('inf')
    if audit.get('previous'):
        previous=Path(audit['previous']).parent/'audit.json'
        if not previous.exists():
            raise ValueError('Previous audit metadata missing; cannot bound the round')
        start=max(json.loads(previous.read_text()).get('frame_ts') or [-float('inf')])
    end=min(audit.get('frame_ts') or [float('inf')])
    if audit.get('white_start_ts'):     # frames received after the white request may already show the inspection
        end=min(end, float(audit['white_start_ts'])+0.1)
    shots=[s for s in shots if start < s['peak_ts'] < end]
    from src.engine.source_recording import SourceSessionReader
    reader=SourceSessionReader(session)
    ts=[]; signals=[]
    for row,frame in reader.iter_camera_frames():
        t=float(row['acquisition']['receive_wall_ts'])
        # Audit's final board is an offline spatial oracle, never a causal frame.
        if not start <= t < end: continue
        ts.append(t)
        signals.append([depth(frame[:,:,1],h['camera_xy']) if frame is not None else float('nan') for h in holes])
    order=np.argsort(ts); ts=np.asarray(ts)[order]
    signals=np.asarray(signals).reshape(len(ts),len(holes)) if holes else np.empty((len(ts),0))
    signals=signals[order]
    results=[]
    for n,h in enumerate(holes):
        a=onset(ts,signals[:,n],shots)
        results.append(dict(hole_index=n,camera_x=h['camera_xy'][0],camera_y=h['camera_xy'][1],
                            source='board_audit_temporal_onset',assignment_method='disc_annulus_persistent_onset_v1',**a))
    # Several audit components assigned to one shot cannot silently become separate truths.
    for r in results:
        if r['shot_id'] is not None and sum(x['shot_id']==r['shot_id'] for x in results)>1:
            r.update(needs_review=True,confidence='unresolved',reason='multiple_holes_one_shot')
    truth=[]; per_shot=[]
    for s in shots:
        assigned=[r for r in results if r['shot_id']==s['shot_id'] and not r['needs_review']]
        pending=[r['hole_index'] for r in results if r['needs_review'] and any(c['shot_id']==s['shot_id'] for c in r['candidates'])]
        per_shot.append(dict(**s,status='assigned' if assigned else 'needs_review' if pending else 'no_new_hole',hole_indices=[r['hole_index'] for r in assigned],review_hole_indices=pending))
        for r in assigned: truth.append(dict(**r,wall_ts=s['peak_ts']))
    events=rows(session/'events.jsonl') if (session/'events.jsonl').exists() else []
    summary=dict(holes=len(holes),shots=len(shots),assigned=len(truth),needs_review=sum(r['needs_review'] for r in results),
                 no_new_hole=sum(s['status']=='no_new_hole' for s in per_shot),recording_mode='window' if any(e.get('kind')=='window_mode' for e in events) else 'full_or_unspecified',frames=len(ts))
    report=dict(summary=summary,holes=results,shots=per_shot,session=str(session),audit=str(audit_dir),
                parameters=dict(core_radius_px=3,annulus_radii_px=[7,10],min_change=.025,noise_mad_multiple=6,frames_per_side=3,receipt_allowance_s=.20,causal_pre_guard_s=.08),
                limits='Offline labels only. Receipt timestamps are not exposure truth. no_new_hole is not a miss. Audio opportunities are not verified shots.')
    from hashlib import sha256
    inputs=[Path(__file__),Path(__file__).parents[1]/'src/engine/source_recording.py',
            audit_dir/'audit.json',session/'session.json',session/'camera_index.jsonl',session/'camera.bin']
    if audit.get('previous'): inputs.append(Path(audit['previous']).parent/'audit.json')
    if log: inputs.append(Path(log))
    inputs.extend(session/name for name in ('events.jsonl','shots.jsonl','audio_index.jsonl','audio.pcm') if (session/name).exists())
    report['input_sha256']={}
    for p in inputs:
        if p.is_file():
            h=sha256()
            with p.open('rb') as f:
                for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
            report['input_sha256'][str(p.resolve())]=h.hexdigest()
    out.parent.mkdir(parents=True,exist_ok=True)
    for p,content in zip(paths, [''.join(json.dumps(r)+'\n' for r in truth),json.dumps(report,indent=2),''.join(json.dumps(r)+'\n' for r in per_shot)]):
        with p.open('x') as f: f.write(content)
    print(json.dumps(summary)); return report


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('session',type=Path); p.add_argument('audit',type=Path)
    p.add_argument('--out',type=Path); p.add_argument('--shot-log',type=Path,help='Recorded OBJECT-HIT log with scanner IDs; never used for XY')
    a=p.parse_args(); run(a.session,a.audit,a.out or a.session/'ground_truth_audit.jsonl',a.shot_log)

if __name__=='__main__': main()
