"""Reproducible Task H evidence inventory and session-held logistic evaluation.

Fits on synthetic DEV plus exact labelled REAL from other sessions. Threshold
and margin are calibrated on synthetic VAL only. TEST never selects anything.
REAL uses leave-one-session-out; object-only labels never become coordinate GT.
All models remain SHADOW; no live loader or settings are modified.
"""
from __future__ import annotations
import argparse
import json
import hashlib
from collections import defaultdict
from pathlib import Path
import numpy as np
from automation.can_peak_compare import rule_pick, outcome_obj
from automation.bench.candidate_cache import file_hash


def read(path):return [json.loads(s) for s in path.read_text().splitlines() if s]


def auc(y,x):
    if not y.any() or y.all():return None
    order=np.argsort(x,kind='stable'); ranks=np.empty(len(x)); xs=x[order]
    i=0
    while i<len(x):
        j=i+1
        while j<len(x) and xs[j]==xs[i]:j+=1
        ranks[order[i:j]]=(i+1+j)/2; i=j
    n=y.sum();return float((ranks[y].sum()-n*(n+1)/2)/(n*(len(y)-n)))


def candidate_labels(meta):
    # Preserve a buffer around exact positives instead of labelling localization
    # near-misses as definite negative evidence. Object-only candidates excluded.
    return np.array([-1 if not m.get('label_valid',True) or m.get('dist') is None
        else 1 if m['truth'] and m['dist']<=m.get('tolerance',3.)
        else -1 if m['truth'] and m['dist']<6 else 0 for m in meta])


def fit_logistic(Z,y,max_iterations=600):
    """Small deterministic BFGS solver for the existing balanced logistic objective.

    Same class weights and L2=1/n as can_peak_model.fit_logreg. Only optimizer
    differs, to make session-held fits practical without optional scipy/sklearn.
    """
    n,d=Z.shape; pos=y.mean()
    sw=np.where(y==1,.5/max(pos,1e-6),.5/max(1-pos,1e-6))
    def objective(w):
        z=Z@w[:-1]+w[-1]
        p=1/(1+np.exp(-np.clip(z,-30,30)))
        g=(p-y)*sw
        loss=float(np.mean((np.logaddexp(0,z)-y*z)*sw)+np.dot(w[:-1],w[:-1])/(2*n))
        gradient=np.r_[Z.T@g/n+w[:-1]/n,g.mean()]
        return loss,gradient
    w=np.zeros(d+1);H=np.eye(d+1);loss,g=objective(w)
    for iteration in range(max_iterations):
        if np.max(np.abs(g))<1e-6:break
        direction=-H@g; slope=float(g@direction)
        if slope>=0:H=np.eye(d+1);direction=-g;slope=-float(g@g)
        step=1.
        for _ in range(40):
            candidate=w+step*direction;new_loss,new_g=objective(candidate)
            if new_loss<=loss+1e-4*step*slope:break
            step*=.5
        else:raise ValueError('Logistic line search failed')
        delta=candidate-w;dg=new_g-g;curvature=float(delta@dg)
        if curvature>1e-12:
            h=H@dg
            H+=((curvature+dg@h)/curvature**2)*np.outer(delta,delta)-(np.outer(h,delta)+np.outer(delta,h))/curvature
        w,loss,g=candidate,new_loss,new_g
    diagnostic=dict(solver='numpy BFGS',iterations=iteration+1,objective=loss,
        gradient_inf=float(np.max(np.abs(g))),converged=bool(np.max(np.abs(g))<1e-6))
    return w[:-1],float(w[-1]),diagnostic


def fit(X, meta, features):
    y=candidate_labels(meta); mask=y>=0
    # Stable fit order despite independent extraction workers completing out of order.
    order=np.array(sorted(np.flatnonzero(mask),key=lambda i:(meta[i]['session'],meta[i]['sid'],
        meta[i].get('bright',False),tuple(meta[i].get('camera_xy',[])))),dtype=int)
    X=X[order];y=y[order]
    if not len(y) or len(np.unique(y))!=2:raise ValueError('Training requires exact positives and negatives')
    mu=X.mean(0);sd=X.std(0);sd=np.where(sd>1e-9,sd,1.)
    Z=np.clip((X-mu)/sd,-8,8)
    w,b,solver=fit_logistic(Z,y.astype(float))
    return dict(kind='logreg',mu=mu.tolist(),sd=sd.tolist(),w=w.tolist(),b=float(b),features=features,
        status='SHADOW_ONLY',live_authority=False,clip_standardized=8.,
        training_sessions=sorted({meta[i]['session'] for i in order}),training_candidates=int(mask.sum()),
        runtime_compatible=False,schema='task_h_offline_logreg_v1',solver=solver)


def probabilities(model,X):
    z=np.clip((X-np.array(model['mu']))/np.array(model['sd']),-8,8)@np.array(model['w'])+model['b']
    return 1/(1+np.exp(-np.clip(z,-30,30)))


def winners(meta,shots,p=None,rule=False):
    by=defaultdict(list)
    for i,m in enumerate(meta):by[(m['session'],m['sid'])].append((i,m))
    result=[]
    for sh in shots:
        rows=by.get((sh['session'],sh['sid']),[])
        if rule:
            pick=rule_pick([(None,m) for i,m in rows]); result.append((sh,pick,1.,1.))
        else:
            rows=sorted(rows,key=lambda r:-p[r[0]])
            if rows:
                i,m=rows[0]; margin=p[i]-p[rows[1][0]] if len(rows)>1 else 1.
                result.append((sh,m,float(p[i]),float(margin)))
            else:result.append((sh,None,0.,0.))
    return result


def evaluate(picks,tau=0.,margin=0.):
    r=dict(on=0,misses=0,correct=0,wrong=0,false=0,uncertain=0,unknown=0,
        exact_on=0,exact_correct=0,coordinate_error=0,object_only_correct=0)
    for sh,m,p,gap in picks:
        if not sh.get('label_valid',True):r['unknown']+=1;continue
        truth=sh['truth'];r['on' if truth else 'misses']+=1
        if truth and sh.get('exact'):r['exact_on']+=1
        obj=outcome_obj(m) if m and p>=tau and gap>=margin else None
        if obj in (None,'AMBIG'):r['uncertain']+=1
        elif truth is None:r['false']+=1
        elif obj!=truth:r['wrong']+=1
        elif sh.get('exact') and (m.get('dist') is None or m['dist']>m.get('tolerance',3.)):
            r['wrong']+=1;r['coordinate_error']+=1
        else:
            r['correct']+=1
            r['exact_correct' if sh.get('exact') else 'object_only_correct']+=1
    return r


def calibrate(picks):
    # Search the actual VAL decision cutpoints. A coarse .99/.999 grid can
    # incorrectly report total abstention when fitted logits are very confident.
    best=None
    for margin in (0.,.05,.1,.2,.3,.4):
        bad=[]
        for sh,m,p,gap in picks:
            if gap<margin:continue
            result=evaluate([(sh,m,p,gap)])
            if result['wrong'] or result['false']:bad.append(p)
        tau=max(.5,float(np.nextafter(max(bad),np.inf))) if bad else .5
        r=evaluate(picks,tau,margin)
        if r['wrong'] or r['false']:raise AssertionError('Unsafe VAL calibration')
        key=(r['correct'],tau,margin)
        if best is None or key>best[0]:best=(key,tau,margin,r)
    return best[1:]


def transform(X,features,variant):
    if variant=='baseline':return X
    # Single, offline evidence hypothesis: radiometric relative radial profile.
    Y=X.copy();level=np.maximum(X[:,features.index('local_level')],1.)
    for i,f in enumerate(features):
        if f.startswith('prof') and not f.endswith('_z'):Y[:,i]/=level
    return Y


def run(root,out,models_from=None):
    out.mkdir(exist_ok=False)
    data={}
    for split in ('dev','val','test','real','real_sessions'):
        with np.load(root/f'{split}.npz') as z:X=z['X'].astype(float);features=z['features'].tolist()
        data[split]=(X,read(root/f'{split}_meta.jsonl'),read(root/f'{split}_shots.jsonl'))
    groups={s:{m['session'] for m in v[2]} for s,v in data.items()}
    for a,b in (('dev','val'),('dev','test'),('val','test'),('real_sessions','dev'),('real_sessions','val'),('real_sessions','test')):
        if groups[a]&groups[b]:raise ValueError('Session leakage '+a+' '+b)
    def fit_model(name,X,meta):
        if models_from is None:return fit(X,meta,features)
        # Same extraction directory only: recalibration never changes fitted weights.
        if models_from.parent.resolve()!=root.resolve():raise ValueError('Models must belong to this extraction')
        origin=models_from/f'{name}.json'
        model=json.loads(origin.read_text())
        actual=sorted({m['session'] for m,y in zip(meta,candidate_labels(meta)) if y>=0})
        if actual!=model['training_sessions'] or features!=model['features']:
            raise ValueError('Frozen model training lineage mismatch')
        model['fitted_model_sha256']=file_hash(origin)
        return model
    # One per-feature AUC in each domain, labels always exact and unit-aware.
    inventory={}
    for split,(X,meta,shots) in data.items():
        labels=candidate_labels(meta);keep=labels>=0;y=labels[keep]==1
        inventory[split]=dict(candidates=int(keep.sum()),positive=int(y.sum()),auc={f:auc(y,X[keep,i]) for i,f in enumerate(features)})
    (out/'inventory.json').write_text(json.dumps(inventory,indent=2))
    report=dict(status='SHADOW_ONLY',measurement='OFFLINE_CANDIDATE_EVALUATION',
        live_authority=False,source_sha256=file_hash(Path(__file__)),
        dataset_hashes={str(f.name):file_hash(f) for f in sorted(root.glob('*.npz'))},
        fitted_models_from=str(models_from) if models_from else None,
        labels='synthetic <=3 game px; exact real <=2 camera px; object-only separate; UNKNOWN excluded',
        calibration='synthetic VAL only; no real-only tuning; real leave-one-session-out',variants={},rule={})
    for split,(X,meta,shots) in data.items():report['rule'][split]=evaluate(winners(meta,shots,rule=True))
    Xr,mr,sr=data['real_sessions'];Xd,md,sd=data['dev']
    for variant in ('baseline','relative_profile'):
        mats={s:transform(v[0],features,variant) for s,v in data.items()}
        trainX=np.concatenate([mats['dev'],mats['real_sessions']]); trainm=md+mr
        model=fit_model(f'model_{variant}',trainX,trainm)
        tau,margin,validation=calibrate(winners(data['val'][1],data['val'][2],probabilities(model,mats['val'])))
        model.update(tau=tau,margin=margin,variant=variant,calibration_sessions=sorted(groups['val']))
        path=out/f'model_{variant}.json';path.write_text(json.dumps(model,indent=2))
        results={}
        for split,(X,meta,shots) in data.items():
            results[split]=evaluate(winners(meta,shots,probabilities(model,mats[split])),tau,margin)
        folds=[]; allpicks=[]
        for held in sorted(groups['real_sessions']):
            keep=np.array([m['session']!=held for m in mr]); held_i=np.flatnonzero(~keep)
            fold=fit_model(f'fold_{variant}_{held}',np.concatenate([mats['dev'],mats['real_sessions'][keep]]),md+[m for m,k in zip(mr,keep) if k])
            if held in fold['training_sessions']:raise AssertionError('Held session in training')
            ft,fm,_=calibrate(winners(data['val'][1],data['val'][2],probabilities(fold,mats['val'])))
            hp=winners([mr[i] for i in held_i],[s for s in sr if s['session']==held],probabilities(fold,mats['real_sessions'][held_i]))
            # Normalize decisions to a common 0/1 acceptance for aggregate OOF scoring.
            hp=[(s,m,float(p>=ft and g>=fm),1.) for s,m,p,g in hp];allpicks.extend(hp)
            fold.update(tau=ft,margin=fm,variant=variant,held_session=held,calibration_sessions=sorted(groups['val']))
            fpath=out/f'fold_{variant}_{held}.json';fpath.write_text(json.dumps(fold,indent=2))
            folds.append(dict(session=held,tau=ft,margin=fm,result=evaluate(hp,.5),model_sha256=file_hash(fpath)))
        results['real_loso']=evaluate(allpicks,.5)
        report['variants'][variant]=dict(tau=tau,margin=margin,model_sha256=file_hash(path),results=results,real_folds=folds)
        print(variant,json.dumps(results),flush=True)
    a=report['variants']['baseline']['results'];b=report['variants']['relative_profile']['results']
    keep=(b['val']['correct']>a['val']['correct'] and b['real_loso']['correct']>a['real_loso']['correct']
        and all(b[s]['wrong']==b[s]['false']==0 for s in ('val','real_loso')))
    report['refinement']=dict(hypothesis='raw radial profiles / local PRE level',kept=keep,
        selection_basis='VAL plus real LOSO; TEST not used for selection',
        existing_refinements='multi-POST median existed before Task H; radial rings accept floats but dense_top nominates integer centres')
    report['refinement_auc']={}
    for split,(X,meta,shots) in data.items():
        labels=candidate_labels(meta);keep_labels=labels>=0;y=labels[keep_labels]==1
        relative=transform(X,features,'relative_profile')
        report['refinement_auc'][split]={f:dict(raw=auc(y,X[keep_labels,i]),relative=auc(y,relative[keep_labels,i]))
            for i,f in enumerate(features) if f.startswith('prof') and not f.endswith('_z')}
    report['selected_variant']='relative_profile' if keep else 'baseline'
    selected=report['variants'][report['selected_variant']]['results']
    report['zero_error_constraint_pass']=all(selected[s]['wrong']==selected[s]['false']==0 for s in ('val','test','real_loso'))
    # Frozen original fusion uses synthetic DEV alone. Refit this diagnostic too,
    # to distinguish sharing-code parity from actual domain generalization.
    devonly=fit_model('model_dev_only',data['dev'][0],md)
    dt,dm,_=calibrate(winners(data['val'][1],data['val'][2],probabilities(devonly,data['val'][0])))
    devonly.update(tau=dt,margin=dm,variant='dev_only_diagnostic')
    dp=out/'model_dev_only.json';dp.write_text(json.dumps(devonly,indent=2))
    report['dev_only_diagnostic']=dict(model_sha256=file_hash(dp),results={s:evaluate(winners(m,sh,probabilities(devonly,X)),dt,dm) for s,(X,m,sh) in data.items()})
    (out/'report.json').write_text(json.dumps(report,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('dataset',type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--models-from',type=Path);a=p.parse_args();run(a.dataset,a.output,a.models_from)
