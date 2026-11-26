"""Offline REAL-only fusion; nested session holdout calibration, never live authority."""
from __future__ import annotations
import argparse
import datetime as dt
import json
import shutil
from pathlib import Path
import numpy as np
from automation.dense_feature_extract import extract
from automation.dense_feature_fusion import fit, probabilities, winners, evaluate, calibrate, candidate_labels
from automation.loss_taxonomy import discover
from automation.bench.candidate_cache import file_hash
from src.engine.camera.dense_peak_model import FEATURES_V2

REGISTRY = Path('/data/skjutbana/models/real_fusion')


def coordinate_meta(meta):
    # A verified object miss supplies negatives without inventing physical XY.
    rows = []
    for m in meta:
        row = dict(m)
        if m.get('label_valid') and m['truth'] is None:
            row['dist'] = 1e9
        elif m.get('dist') is not None and m.get('truth') and m.get('inside') != [m['truth']]:
            # Exact coordinate proximity alone cannot assert the requested object.
            row['dist'] = max(6., m['dist'])
        rows.append(row)
    return rows


def counts(picks, tau=0., margin=0.):
    r = evaluate(picks, tau, margin)
    r['wrong_object'] = r['wrong'] - r['coordinate_error']
    return r


def gate(hits, sessions, folds):
    reasons = []
    if hits < 200: reasons.append(f'{hits} labelled real hits < 200')
    if sessions < 8: reasons.append(f'{sessions} labelled sessions < 8')
    if not folds or sum(f['model']['correct'] for f in folds) <= sum(f['rule']['correct'] for f in folds):
        reasons.append('LOSO correct does not exceed rule')
    if any(any(f['model'][k] for k in ('wrong_object','coordinate_error','false')) for f in folds):
        reasons.append('model errors in held-out folds')
    if any(f['model']['correct'] < f['rule']['correct'] - 1 for f in folds):
        reasons.append('a fold loses more than one correct shot versus rule')
    if any(f.get('unavailable') for f in folds): reasons.append('unavailable training/calibration fold')
    return dict(recommend_live=not reasons, reasons=reasons)


def model_probabilities(model, X):
    if model['kind'] == 'logreg':
        return probabilities(model, X)
    Z = np.clip((X-np.array(model['mu']))/np.array(model['sd']), -8, 8)
    W1,b1,W2,b2 = [np.array(v) for v in model['params']]
    z = np.tanh(Z@W1+b1)@W2+b2[0]
    return 1/(1+np.exp(-np.clip(z,-30,30)))


def fitted(X, meta, shots, features, held=None, learner='logreg'):
    sessions = sorted({s['session'] for s in shots if s.get('label_valid')})
    if held in sessions: raise AssertionError('outer held session leaked')
    if len(sessions) < 2: raise ValueError('need separate fit and calibration sessions')
    # Frozen deterministic split; never choose it from outcomes or outer fold scores.
    calibration = sessions[::3]
    training = [s for s in sessions if s not in calibration]
    keep = np.array([m['session'] in training for m in meta], dtype=bool)
    model = fit(X[keep], coordinate_meta([m for m,k in zip(meta,keep) if k]), features)
    if not model['solver']['converged']: raise ValueError('nonconverged logistic fit')
    if learner == 'mlp':
        from automation.can_peak_model import fit_mlp
        tm = coordinate_meta([m for m,k in zip(meta,keep) if k])
        labels = candidate_labels(tm)
        order = np.array(sorted(np.flatnonzero(labels >= 0), key=lambda i:(tm[i]['session'],tm[i]['sid'],
                         tm[i].get('bright',False),tuple(tm[i].get('camera_xy',[])))),dtype=int)
        Z = np.clip((X[keep][order]-np.array(model['mu']))/np.array(model['sd']),-8,8)
        params = fit_mlp(Z,labels[order].astype(float))
        model.update(kind='mlp', params=[v.tolist() for v in params],
                     solver=dict(solver='existing numpy Adam',iterations=4000,seed=0,hidden=16))
        del model['w'], model['b']
    cm = np.array([m['session'] in calibration for m in meta], dtype=bool)
    cs = [s for s in shots if s['session'] in calibration]
    if not any(s.get('label_valid') and s['truth'] for s in cs):
        raise ValueError('calibration requires labelled hits')
    tau, margin, result = calibrate(winners([m for m,k in zip(meta,cm) if k], cs, model_probabilities(model,X[cm])))
    labels = candidate_labels(coordinate_meta([m for m,k in zip(meta,keep) if k]))
    model.update(training_positive_candidates=int((labels == 1).sum()),
                 training_negative_candidates=int((labels == 0).sum()),
                 schema='real_fusion_offline_v1', tau=tau, margin=margin,
                 calibration_sessions=calibration, outer_held_session=held,
                 calibration_result=result, training_pool_sessions=sessions)
    assert not set(model['training_sessions']) & set(calibration)
    return model


def evaluate_dataset(X, meta, shots, features, out, learner="logreg"):
    sessions = sorted({s['session'] for s in shots})
    folds = []; aggregate = []; rule_all = []
    for held in sessions:
        keep = np.array([m['session'] != held for m in meta], dtype=bool)
        train_shots = [s for s in shots if s['session'] != held]
        hm = [m for m,k in zip(meta,keep) if not k]
        hs = [s for s in shots if s['session'] == held]
        rp = winners(hm,hs,rule=True); rule_all.extend(rp)
        fold = dict(session=held, rule=counts(rp))
        try:
            model = fitted(X[keep], [m for m,k in zip(meta,keep) if k], train_shots, features, held, learner)
            hp = winners(hm,hs,model_probabilities(model,X[~keep]))
            hp = [(s,m,float(p >= model['tau'] and gap >= model['margin']),1.) for s,m,p,gap in hp]
            path = out/f'fold_{held}.json'; path.write_text(json.dumps(model,indent=2))
            fold.update(model_sha256=file_hash(path), training_sessions=model['training_sessions'],
                        calibration_sessions=model['calibration_sessions'])
        except ValueError as exc:
            fold['unavailable'] = str(exc)
            hp = [(s,None,0.,0.) for s in hs]
        aggregate.extend(hp); fold['model'] = counts(hp,.5); folds.append(fold)
    hits = sum(bool(s.get('label_valid') and s['truth']) for s in shots)
    labelled_sessions = len({s['session'] for s in shots if s.get('label_valid') and s['truth']})
    report = dict(status='SHADOW_ONLY',live_authority=False,runtime_compatible=False,
        measurement='OFFLINE_RECORDED_CANDIDATE_EVALUATION; not live-path-equivalent or physical validation',
        protocol=f'REAL-only {learner}; outer LOSO; deterministic inner session holdout calibration; no synthetic prior',
        synthetic_prior='not used; optional synthetic prior omitted to isolate REAL-only training',
        sessions=sessions, labelled_hit_sessions=labelled_sessions, labelled_hits=hits,
        exact_hits=sum(bool(s.get('label_valid') and s['truth'] and s.get('exact')) for s in shots),
        object_only_hits=sum(bool(s.get('label_valid') and s['truth'] and not s.get('exact')) for s in shots),
        verified_misses=sum(s.get('label_valid') and s['truth'] is None for s in shots),
        unknown=sum(not s.get('label_valid') for s in shots), candidates=len(meta),
        coordinate_training='exact real <=2 camera px; 2..6 px ignored; object-only excluded; verified misses negative',
        folds=folds, model_loso=counts(aggregate,.5), rule_loso=counts(rule_all),
        **gate(hits,labelled_sessions,folds))
    try:
        model = fitted(X,meta,shots,features,learner=learner)
        path = out/'model.json'; path.write_text(json.dumps(model,indent=2))
        report['model_sha256'] = file_hash(path)
    except ValueError as exc:
        report['final_model_unavailable'] = str(exc)
        report['recommend_live'] = False
        report['reasons'].append('final model unavailable')
    (out/'decisions.jsonl').write_text(''.join(json.dumps(dict(session=s['session'],sid=s['sid'],accepted=bool(p>=.5),candidate=m))+'\n' for s,m,p,g in aggregate))
    return report


def register(out, registry):
    registry.parent.mkdir(parents=True,exist_ok=True)
    shutil.copytree(out,registry)  # refuses overwrite, including same-night reruns
    return str(registry)


def run(out, registry=None):
    out.mkdir(parents=True,exist_ok=False)
    entries = [dict(e,split='real_sessions') for e in discover()]
    (out/'inputs.json').write_text(json.dumps(entries,indent=2))
    arrays=[]; meta=[]; shots=[]; hashes={}
    for e in entries:
        for p in [Path(e['log']),Path(e['session'])/'session.json',Path(e['session'])/'camera_index.jsonl',Path(e['session'])/'camera.bin',Path(e['session'])/'camera.bin.zc',Path(e['session'])/'camera_chunks.json'] + [Path(e[k]) for k in ('truth','object_truth') if e.get(k)]:
            if p.exists(): hashes[str(p)] = file_hash(p)
        _, X, m, s = extract(e); arrays.append(X); meta.extend(m); shots.extend(s)
    X = np.concatenate(arrays) if arrays else np.empty((0,len(FEATURES_V2)))
    np.savez_compressed(out/'real.npz',X=X,features=np.array(FEATURES_V2))
    for name, rows in [('meta',meta),('shots',shots)]:
        (out/f'{name}.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    report = evaluate_dataset(X,meta,shots,list(FEATURES_V2),out)
    mlp_out = out/'mlp'; mlp_out.mkdir()
    mlp = evaluate_dataset(X,meta,shots,list(FEATURES_V2),mlp_out,learner='mlp')
    (mlp_out/'report.json').write_text(json.dumps(mlp,indent=2))
    report['mlp_arm'] = mlp
    # Primary verdict remains the predeclared logistic arm; no choosing a live
    # recommendation by shopping across held-out model outcomes.
    report['primary_arm'] = 'logreg'
    report['input_sha256'] = hashes
    report['source_sha256'] = {str(p):file_hash(p) for p in [Path(__file__),Path('automation/dense_feature_extract.py'),Path('automation/dense_feature_fusion.py'),Path('src/engine/camera/dense_peak_model.py'),Path('automation/can_peak_model.py'),Path('automation/can_peak_dataset.py'),Path('automation/loss_taxonomy.py'),Path('automation/nightly_real.py')]}
    sources = out/'source'; sources.mkdir()
    for name in report['source_sha256']:
        source = Path(name); shutil.copy2(source,sources/source.name)
    report['artifact_sha256'] = {str(p.relative_to(out)):file_hash(p) for p in sorted(out.rglob('*')) if p.is_file()}
    report['registry'] = str(registry or REGISTRY/dt.date.today().isoformat()/out.parent.name)
    (out/'report.json').write_text(json.dumps(report,indent=2))
    lines=['# REAL fusion — SHADOW ONLY','',f"recommend_live={str(report['recommend_live']).lower()}",', '.join(report['reasons']), '',report['measurement'],'',report['protocol'],'',f"Hits {report['labelled_hits']}; misses {report['verified_misses']}; UNKNOWN {report['unknown']}",'','Session | Model correct/wrong object/coordinate/false | Rule correct/wrong object/coordinate/false','--- | --- | ---']
    for f in report['folds']:
        values=['/'.join(str(f[a][k]) for k in ('correct','wrong_object','coordinate_error','false')) for a in ('model','rule')]
        lines.append(f"{f['session']} | {values[0]} | {values[1]}")
    lines += ['', 'MLP second arm LOSO: '+json.dumps(mlp['model_loso']), 'MLP gate: '+json.dumps({k:mlp[k] for k in ('recommend_live','reasons')})]
    lines += ['', 'Reproduce from repo root with a fresh destination:', '`OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m automation.real_fusion --output NEW_NIGHT/model`', '', 'Fold coefficients and training/calibration sessions are hash-pinned in report.json. Source snapshots are under source/. No live loader/settings are modified.']
    (out/'REPORT.md').write_text('\n'.join(lines)+'\n')
    register(out,Path(report['registry']))
    return report


if __name__ == '__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    print(json.dumps(run(a.output),indent=2))
