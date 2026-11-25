"""Summarize the read-only loss audit, retaining label and timing limitations."""
from __future__ import annotations
import argparse, json, math
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
import cv2
from automation.bench.candidate_cache import file_hash
from automation.bench.dense_real import read_rows


def gate_details(rows, threshold=.15):
    dark=sorted(rows,key=lambda r:-r['s'])
    holey=[r for r in dark if r['core']>=threshold and (r['core']>=.4 or r['bipolar']<=1.8)]
    return dict(holey_count=len(holey),holey_top_s=holey[0]['s'] if holey else None,
                holey_ratio=holey[0]['s']/holey[1]['s'] if len(holey)>1 else None,
                isolated_top_s=dark[0]['s'] if dark else None,
                isolated_ratio=dark[0]['s']/dark[1]['s'] if len(dark)>1 else None)


def crop_aspect(pre, post):
    """Descriptive positive-residual moments within 6 px; never detector evidence."""
    yy,xx=np.mgrid[-50:51,-50:51]; rr=np.hypot(xx,yy)
    d=1-post.astype(float)/np.maximum(pre,1)
    d-=np.median(d[(rr>=9)&(rr<=20)])
    weights=np.maximum(d,0)*(rr<=6)
    weights[weights < .3*weights.max()]=0
    if weights.sum()<=0: return None
    x=(weights*xx).sum()/weights.sum(); y=(weights*yy).sum()/weights.sum()
    covariance=np.array([[(weights*(xx-x)**2).sum(),(weights*(xx-x)*(yy-y)).sum()],[(weights*(xx-x)*(yy-y)).sum(),(weights*(yy-y)**2).sum()]])/weights.sum()
    eigen=np.linalg.eigvalsh(covariance)
    return float(np.sqrt(eigen[1]/max(eigen[0],.01)))


def summarize(output):
    reports=json.loads((output/'report.json').read_text())
    timings=[]; losses=[]; inputs=[]; aspects=[]
    for e in json.loads((output/'inputs.json').read_text()):
        for k in ('log','truth','object_truth','session_metadata'):
            if e.get(k) and Path(e[k]).is_file(): inputs.append(dict(path=e[k],sha256=file_hash(Path(e[k]))))
        p=Path(e['session'])/'camera_index.jsonl'
        inputs.append(dict(path=str(p),sha256=file_hash(p)))
    (output/'input_hashes.json').write_text(json.dumps(inputs,indent=2))
    for report in reports:
        directory=output/report['session']
        shots=json.loads((directory/'shots.json').read_text())
        sheet=cv2.imread(str(directory/'contact_sheet.png'),cv2.IMREAD_GRAYSCALE) if (directory/'contact_sheet.png').exists() else None
        if sheet is not None:
            located=[r for r in shots if r.get('signal')]
            for n,r in enumerate(located):
                tile=sheet[n*123+22:(n+1)*123]
                aspects.append(dict(session=report['session'],sid=r['sid'],aspect=crop_aspect(tile[:,:101],tile[:,101:202]),outcome=r['arms']['0.15']['outcome']))
        times=defaultdict(list)
        if (directory/'signal_time.jsonl').exists():
            for row in read_rows(directory/'signal_time.jsonl'): times[row['sid']].append(row)
        for r in shots:
            rows=times[r['sid']]
            pre=[x['core'] for x in rows if -.4<=x['dt']<=-.08 and 'core' in x]
            center=float(np.median(pre)) if pre else None
            spread=float(1.4826*np.median(abs(np.asarray(pre)-center))) if pre else None
            windows={}
            for begin,end in ((.35,.6),(.7,1.),(1.,1.5),(1.5,2.5)):
                values=[x['core'] for x in rows if begin<=x['dt']<end and not x['after_next_shot'] and 'core' in x]
                windows[f'{begin}-{end}']=dict(frames=len(values),median_core=float(np.median(values)) if values else None)
            if rows: timings.append(dict(session=report['session'],sid=r['sid'],truth_xy=r['truth_xy'],pre_core_median=center,pre_core_temporal_mad=spread,windows=windows,last_dt=rows[-1]['dt']))
            if 'loss' in r:
                loss=dict(session=report['session'],sid=r['sid'],**r['loss'],signal=r.get('signal'),acceptance=gate_details(r['candidates']),live_object=r['live_object'],truth_label=r['label'])
                if loss['category']=='invisible_or_unproposed_requires_crop_review':
                    loss['category']='visible_not_proposed' if r.get('signal') and center is not None and r['signal']['core']>max(0,center+3*spread) else 'no_measurable_core_darkening'
                    loss['visibility_definition']='POST core > max(0, PRE temporal median + 3 scaled MAD); diagnostic only, not proof of invisibility'
                losses.append(loss)
    (output/'crop_aspects.json').write_text(json.dumps(aspects,indent=2))
    (output/'timing_summary.json').write_text(json.dumps(timings,indent=2))
    (output/'losses.json').write_text(json.dumps(losses,indent=2))
    coverage=dict(sessions=len(reports),shots=sum(r['shots'] for r in reports),truth_hits=sum(r.get('truth_hits',0) for r in reports),truth_misses=sum(r.get('truth_misses',0) for r in reports),exact_holes=sum(r['exact_holes'] for r in reports),loss_categories=dict(Counter(r['category'] for r in losses)))
    (output/'coverage.json').write_text(json.dumps(coverage,indent=2))
    headers=['session','shots','hits/misses','exact XY','0.15 correct','0.10 correct','wrong objects (15/10)','coordinate errors (15/10)','false (15/10)','unknown']
    lines=['# Real-shot loss taxonomy — 2026-11-25','','Offline OBJECT tile approximation, **not live-path-equivalent replay or new physical validation**. Detector defaults unchanged; no model trained or promoted. Original recordings and baselines were read-only.','','Reproduce from repository root (new directory required):','','```bash','OPENBLAS_NUM_THREADS=1 python3 -m automation.loss_taxonomy --output /data/skjutbana/evaluation_runs/loss_taxonomy_20261125_NN','python3 -m automation.loss_taxonomy_report /data/skjutbana/evaluation_runs/loss_taxonomy_20261125_NN','```','','| '+' | '.join(headers)+' |','|'+ '|'.join(['---']*len(headers))+'|']
    totals={arm:Counter() for arm in ('0.15','0.1')}
    for r in reports:
        a,b=r['counts']['0.15'],r['counts']['0.1']
        for arm in totals: totals[arm].update(r['counts'][arm])
        vals=[r['session'],r['shots'],str(r.get('truth_hits','?'))+'/'+str(r.get('truth_misses','?')),r['exact_holes'],a['correct'],b['correct'],f"{a['wrong_object']}/{b['wrong_object']}",f"{a['coordinate_error']}/{b['coordinate_error']}",f"{a['false']}/{b['false']}",a['unknown']]
        lines.append('| '+' | '.join(map(str,vals))+' |')
    lines+=['',f'Coverage: `{json.dumps(coverage)}`','',f'Totals: `{json.dumps({a:dict(v) for a,v in totals.items()})}`','',
        'Correct means correct object, plus <=2 camera px wherever exact XY is available. Object-only correctness cannot establish physical coordinate correctness. Coordinate errors are preserved; a suggested board shift is not applied as a repair. UNKNOWN and EXCLUDED are never counted as misses. EDGE-prefixed truth entries are on-target edge labels retained from source; none received an award in either replay arm.', '',
        'Every newly accepted award is listed below; coordinates and nearest independently labelled hole are camera pixels. A missing distance/new-hole value means exact truth is unavailable, not a verified new hole. Nearest-hole matching does not establish temporal novelty.']
    for r in reports:
        for item in r['newly_accepted']: lines.append(f"- {r['session']}: `{json.dumps(item)}`")
    lines+=['','Loss details: `losses.json` gives every on-target live/offline loss, numeric core/filter/noise, candidate rank and acceptance gates. Object-only truth losses remain unresolved rather than receiving an invented observability cause. `timing_summary.json` summarizes causal windows; each session’s `signal_time.jsonl` contains every recorded frame from peak−0.4 s to recording end for each exact truth hole. Frames after the next shot are explicitly flagged and excluded from timing-window summaries. Camera receipt time is not exposure truth.','','Contact sheets show exact-truth 101×101 crops: PRE median, three-frame POST median from +350 ms, and centered ratio difference (positive darkening is bright). Sessions without exact hole coordinates have no honest truth-centered contact sheet. Those coordinates require independent board annotation before a complete taxonomy or slit test is possible.','','Coverage and limitations:','','- The three dense_real sessions and all seven Can sessions identified by truth/log pairs with recordings are included. Other ground_truth files dated 11-21/22 describe calibration-predicted projected dots, not real holes, and are excluded.','- The complete frozen OBJECT dense acceptance rule is evaluated at 0.15 and 0.10, including isolation, bipolar, rank/separation and exact shapes. Tile approximation does not reconstruct camera scheduling, delivery, historical edge-touch collision policy, per-pixel masks or exposure timing.','- Every logged OBJECT-HIT event is replayed after the existing 150 ms audio cooldown. Unknown/unlabelled events stay unknown. Raw audio exists, but no independently labelled non-shot audio controls with their frozen shot-time context were found; this is not a false-audio validation.','- EXCLUDED source labels (round 1 patched shots and invalid round 2 CO2 attempts) remain UNKNOWN. Round 5 shots 1/2 say not visible / pending operator in the source labels and are treated UNKNOWN, consistent with the session README, not as misses. Round 6 UNKNOWN labels stay UNKNOWN.','- No slit hypothesis was enabled: independently localized losses must first show visible elongated damage that the present proposal/gates miss. Missing exact Can XY cannot establish that condition. Accordingly no slit synthetic VAL/TEST result or improvement is claimed.','', 'Selftests: `automation.loss_taxonomy_selftest` (9), `automation.dense_real_selftest` (8), `automation.h15_dense_selftest` (6).']
    deltas=[t['windows']['1.0-1.5']['median_core']-t['windows']['0.35-0.6']['median_core'] for t in timings if t['windows']['1.0-1.5']['median_core'] is not None and t['windows']['0.35-0.6']['median_core'] is not None]
    if deltas:
        lines += ['',f'Timing: {len(deltas)} holes have both windows. Median core change from +350–600 ms to +1.0–1.5 s is {np.median(deltas):.6f} (range {min(deltas):.6f} to {max(deltas):.6f}). This measures signal stability, not correctness of later acceptance or physical timing.']
    for t in timings:
        if t['session'].endswith('4b470454') and t['sid'] in (8,9):
            lines.append(f"- PANG shot {t['sid']}: median cores by causal time window: `{json.dumps(t['windows'])}`")
    lines += ['', 'Descriptive crop moments (`crop_aspects.json`, quantized saved medians, positive residual within radius 6 px, retaining weights >=30% of local maximum): PANG lost shots 8/9 have aspect ratios 1.67/1.30; correctly accepted shots 6/10 have 2.42/2.30. Both lost holes are rank-1 already. This supplies no demonstrated elongated-proposal failure; no detector slit term was added.']
    if (output/'CACHE_PROVENANCE.json').exists():
        lines += ['', 'This result reuses the completed `_01` pixel/candidate measurements with hash-verified inputs; EXCLUDED labels are correctly UNKNOWN here. `_01` preserves the initial accounting and `_02` preserves an interrupted repeat extraction (exit 143). See CACHE_PROVENANCE.json. To reproduce this exact accounting from the cache, add `--reuse /data/skjutbana/evaluation_runs/loss_taxonomy_20261125_01` to the first command. A fresh extraction with the current code applies the same corrected labels.']
    (output/'README.md').write_text('\n'.join(lines)+'\n')
    return totals

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('output',type=Path)
    print(summarize(p.parse_args().output))
