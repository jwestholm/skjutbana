"""Read-only scoring of recorded projected-dot burst trials; no detector tuning.

Usage: python3 -m automation.burst_shadow_score RUN --output NEW_DIRECTORY
These are logged candidate evaluations, not replay or physical-paper accuracy.
"""
import argparse
from collections import Counter
import json
import hashlib
import math
from pathlib import Path


VARIANTS = ('raw', 'count', 'stationary', 'count_stationary')


def select(record, path, variant):
    """Existing vetoes only. Count BEFORE motion pruning; unknown motion is not static."""
    result = record.get(path, {})
    if result.get('status') != 'ok':
        return []
    holes = result.get('holes', [])
    count = len(record['members']) - len(record.get('followers', []))
    if variant in ('count', 'count_stationary') and len(holes) > count:
        return []
    return [h for h in holes if variant not in ('stationary', 'count_stationary') or h.get('motion') is False]


def matches(holes, truth, tolerance=3.):
    """Maximum one-to-one matching, not greedy/order dependent."""
    assigned = {}
    def visit(i, seen):
        for j, point in enumerate(truth):
            if j in seen or math.dist(holes[i], point) > tolerance:
                continue
            seen.add(j)
            if j not in assigned or visit(assigned[j], seen):
                assigned[j] = i
                return True
        return False
    return sum(visit(i, set()) for i in range(len(holes)))


def score(run):
    plan_raw=(run/'plan.json').read_bytes();log_raw=(run/'app.log').read_bytes()
    plan=json.loads(plan_raw)
    records = []; malformed = 0; trailing = 0
    for line in log_raw.decode(errors='replace').splitlines():
        if not line.startswith('[BURST-SHADOW] '):continue
        try:
            payload=line.split('] ',1)[1];record,end=json.JSONDecoder().raw_decode(payload)
            records.append(record);trailing+=bool(payload[end:].strip())
        except ValueError: malformed += 1
    totals = {}; rows = []; consumed = set()
    for trial in plan:
        if trial['kind'] == 'single':continue
        truth = [s['game_xy'] for s in trial['specs'] if s and s.get('mode') != 'peak_only']
        candidates = [(i, r) for i, r in enumerate(records) if 'A35' in r and r.get('members')
                      and abs(r['members'][0][1] - trial['sent'][0]) < .6]
        if len(candidates)>1:raise ValueError('Ambiguous trial/record timestamp match')
        rec = candidates[0][1] if candidates else None
        if candidates:
            index=candidates[0][0]
            if index in consumed:raise ValueError('Record reused by multiple trials')
            consumed.add(index)
        for path in ('A35', 'A35B'):
            for variant in VARIANTS:
                row=dict(game=trial['game'],kind=trial['kind'],path=path,variant=variant,
                         truth=len(truth),trials=1,no_record=int(rec is None),correct=0,false=0,unmapped=0)
                if rec is not None:
                    selected=select(rec,path,variant)
                    points=[h['game_xy'] for h in selected if h.get('game_xy') is not None]
                    row['correct']=matches(points,truth);row['false']=len(points)-row['correct']
                    row['unmapped']=len(selected)-len(points)
                rows.append(row)
                for game in (trial['game'],'ALL'):
                    key='|'.join((game,trial['kind'],path,variant))
                    counts=totals.setdefault(key,Counter())
                    counts.update({k:row[k] for k in ('truth','trials','no_record','correct','false','unmapped')})
    return dict(validation='logged projected-dot candidates only; no replay, no physical paper accuracy',
                input_sha256=dict(plan=hashlib.sha256(plan_raw).hexdigest(),log=hashlib.sha256(log_raw).hexdigest()),
                run=str(run.resolve()),malformed_log_lines=malformed,trailing_log_lines=trailing,
                unmatched_result_records=sum('A35' in r for r in records)-len(consumed),totals=totals,rows=rows)


def main():
    p=argparse.ArgumentParser();p.add_argument('run',type=Path);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();result=score(a.run);a.output.mkdir(parents=True,exist_ok=False)
    (a.output/'report.json').write_text(json.dumps(result,indent=2))
    for key,value in result['totals'].items():
        if key.startswith('ALL|') and '|A35|' in key:print(key,dict(value))
    print('Malformed lines:',result['malformed_log_lines'],'unmatched results:',result['unmatched_result_records'])


if __name__=='__main__':main()
