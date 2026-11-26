"""Small synthetic checks for the offline nightly model stage."""
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
from automation.real_fusion import coordinate_meta, gate, evaluate_dataset, register, fitted
from automation.dense_feature_fusion import candidate_labels


def fixture():
    meta=[]; shots=[]; X=[]
    for session in ('a','b','c','d'):
        for sid in range(4):
            sh=dict(session=session,sid=sid,truth='obj' if sid%2 else None,
                    label_valid=True,exact=bool(sid%2))
            shots.append(sh)
            meta.append(dict(sh,dist=0. if sid%2 else None,tolerance=2.,inside=['obj'],
                             camera_xy=[sid,0],s=20.,core=.2,bipolar=0.,bright=False))
            X.append([float(sid%2)])
    return np.array(X),meta,shots


class RealFusionTests(unittest.TestCase):
    def test_gate(self):
        f=dict(model=dict(correct=11,wrong_object=0,coordinate_error=0,false=0),rule=dict(correct=10))
        self.assertTrue(gate(200,8,[f])['recommend_live'])
        self.assertFalse(gate(199,8,[f])['recommend_live'])
        self.assertFalse(gate(200,7,[f])['recommend_live'])
        for k in ('wrong_object','coordinate_error','false'):
            bad=dict(f,model=dict(f['model'],**{k:1}))
            self.assertFalse(gate(200,8,[bad])['recommend_live'])
        bad=dict(f,model=dict(f['model'],correct=8))
        self.assertFalse(gate(200,8,[f,bad])['recommend_live'])

    def test_labels(self):
        rows=[dict(label_valid=True,truth=None,dist=None),dict(label_valid=True,truth='a',dist=None),
              dict(label_valid=False,truth=None,dist=None)]
        np.testing.assert_array_equal(candidate_labels(coordinate_meta(rows)),[0,-1,-1])

    def test_fold_isolation_and_registry(self):
        X,m,s=fixture()
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'out';out.mkdir()
            r=evaluate_dataset(X,m,s,['signal'],out)
            for f in r['folds']:
                self.assertNotIn(f['session'],f['training_sessions']+f['calibration_sessions'])
                self.assertFalse(set(f['training_sessions']) & set(f['calibration_sessions']))
            self.assertFalse(r['recommend_live'])
            (out/'report.json').write_text(json.dumps(r))
            registry=Path(tmp)/'registry';register(out,registry)
            self.assertEqual((registry/'report.json').read_bytes(),(out/'report.json').read_bytes())
            with self.assertRaises(FileExistsError):register(out,registry)

    def test_stage_writes_full_registry(self):
        from unittest.mock import patch
        from automation.real_fusion import run
        X,m,s=fixture()
        entries=[dict(session=name,log='/nonexistent/log') for name in ('a','b','c','d')]
        def tiny_extract(entry):
            keep=np.array([row['session']==entry['session'] for row in m])
            # The production schema has 29 features; only signal differs here.
            from src.engine.camera.dense_peak_model import FEATURES_V2
            matrix=np.repeat(X[keep],len(FEATURES_V2),axis=1)
            return 'real_sessions',matrix,[r for r,k in zip(m,keep) if k],[r for r in s if r['session']==entry['session']]
        with tempfile.TemporaryDirectory() as tmp, patch('automation.real_fusion.discover',return_value=entries), patch('automation.real_fusion.extract',side_effect=tiny_extract):
            out=Path(tmp)/'night'/'model'; registry=Path(tmp)/'registry'
            result=run(out,registry)
            self.assertFalse(result['recommend_live'])
            for name in ('model.json','report.json','REPORT.md','real.npz','mlp/model.json','mlp/report.json'):
                self.assertEqual((out/name).read_bytes(),(registry/name).read_bytes())
            self.assertEqual(result['labelled_hits'],8)

    def test_mlp_and_latest_verdict(self):
        from automation.real_fusion import model_probabilities
        from automation.nightly_real import report_md
        X,m,s=fixture()
        model=fitted(X,m,s,['signal'],learner='mlp')
        self.assertEqual(model['kind'],'mlp')
        self.assertEqual(model_probabilities(model,X).shape,(len(X),))
        self.assertFalse(set(model['training_sessions']) & set(model['calibration_sessions']))
        self.assertIn('recommend_live=false',report_md(dict(night='test',status='OK',
            model=dict(recommend_live=False,reasons=['too few hits']))))

    def test_calibration_pixels_cannot_change_fit(self):
        X,m,s=fixture(); a=fitted(X,m,s,['signal'])
        changed=X.copy()
        for i,row in enumerate(m):
            if row['session'] in a['calibration_sessions']:changed[i]+=1000
        b=fitted(changed,m,s,['signal'])
        for key in ('mu','sd','w','b'):self.assertEqual(a[key],b[key])
        with self.assertRaises(AssertionError):fitted(X,m,s,['signal'],held='a')

if __name__=='__main__':unittest.main()
