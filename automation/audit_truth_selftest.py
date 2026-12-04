"""Synthetic physical onset, gap and output-contract checks."""
import unittest
import tempfile
import json
from unittest.mock import patch
from pathlib import Path
import numpy as np
from automation.audit_truth import depth, onset, run


class AuditTruthTests(unittest.TestCase):
    def setUp(self):
        self.ts=np.arange(20)*.1
        self.shots=[dict(shot_id=1,peak_ts=.65)]

    def test_frames(self):
        a=np.full((40,40),200.,dtype=float); b=a.copy()
        yy,xx=np.mgrid[:40,:40]; b[(xx-20)**2+(yy-20)**2<=9]=160
        self.assertAlmostEqual(depth(b,(20,20))-depth(a,(20,20)),.2)
        v=[depth(a if t<.7 else b,(20,20)) for t in self.ts]
        r=onset(self.ts,v,self.shots)
        self.assertEqual(r['shot_id'],1); self.assertFalse(r['needs_review'])

    def test_gap_two_peaks(self):
        ts=[0,.1,.2,2,2.1,2.2]
        r=onset(ts,[0,0,0,.2,.2,.2],[dict(shot_id=1,peak_ts=.8),dict(shot_id=2,peak_ts=1.5)])
        self.assertTrue(r['needs_review']); self.assertEqual(len(r['candidates']),2)

    def test_no_frames(self):
        self.assertTrue(onset([],[],self.shots)['needs_review'])

    def test_weak(self):
        self.assertTrue(onset(self.ts,[0]*7+[.01]*13,self.shots)['needs_review'])

    def test_transient(self):
        self.assertTrue(onset(self.ts,[0]*7+[.2]+[0]*12,self.shots)['needs_review'])

    def test_without_shot(self):
        r=onset(self.ts,[0]*7+[.2]*13,[])
        self.assertEqual(r['reason'],'hole_without_shot'); self.assertIsNone(r['shot_id'])

    def test_group_step_despite_later_overlay(self):
        ts=np.arange(40)*.1                                   # hole at +0.2 s; game text over it from +1.2 s
        v=[0]*9+[.15]*8+[.6]*23
        r=onset(ts,v,[dict(shot_id=7,peak_ts=.65),dict(shot_id=8,peak_ts=.9)])   # shot + echo
        self.assertEqual((r['shot_id'],r['confidence'],r['needs_review']),(7,'group_step_supported',False))
        self.assertEqual(r['onset_evidence']['group'],[7,8])

    def test_group_step_refusals(self):
        ts=np.arange(60)*.1
        v=[0]*9+[.15]*8+[.6]*43                               # the step is at 0.9 s, the only shot is at 3.0 s
        self.assertIsNone(onset(ts,v,[dict(shot_id=1,peak_ts=3.0)])['shot_id'])
        v=[0]*9+[.15]*21+[.3]*30                              # two groups both step clearly -> no claim
        self.assertIsNone(onset(ts,v,[dict(shot_id=1,peak_ts=.65),dict(shot_id=2,peak_ts=2.75)])['shot_id'])

    def test_no_future_shot(self):
        r=onset(self.ts,[0]*7+[.2]*13,[dict(shot_id=2,peak_ts=1.5)])
        self.assertIsNone(r['shot_id'])

    def test_outputs_and_no_new_hole(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            audit={'holes':[{'camera_xy':[20,20]}], 'shots':[
                {'shot_id':1,'peak_ts':.65}, {'shot_id':2,'peak_ts':3.0}]}
            (p/'audit.json').write_text(json.dumps(audit))
            a=np.full((40,40,3),200,dtype=np.uint8); b=a.copy()
            yy,xx=np.mgrid[:40,:40]; b[(xx-20)**2+(yy-20)**2<=9]=160
            frames=[({'acquisition':{'receive_wall_ts':float(t)}},a if t<.7 else b) for t in self.ts]
            with patch('src.engine.source_recording.SourceSessionReader') as reader:
                reader.return_value.iter_camera_frames.return_value=iter(frames)
                report=run(p,p,p/'truth')
            truth=[json.loads(l) for l in (p/'truth').read_text().splitlines()]
            self.assertEqual([r['shot_id'] for r in truth],[1])
            self.assertEqual(report['shots'][1]['status'],'no_new_hole')
            self.assertEqual(truth[0]['wall_ts'],.65)
            self.assertTrue(all(t<=.65-.08 for t in truth[0]['onset_evidence']['causal_pre_ts']))
            self.assertTrue((p/'truth.review.json').exists())

    def test_requires_causal_reference(self):
        ts=np.arange(.6,1.6,.1)
        r=onset(ts,[0]*3+[.2]*7,[dict(shot_id=1,peak_ts=.75)])
        self.assertTrue(r['needs_review'])

    def test_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'audit.json').write_text('{}'); (p/'truth').write_text('preserve')
            with self.assertRaises(FileExistsError): run(p,p,p/'truth')
            self.assertEqual((p/'truth').read_text(),'preserve')

    def test_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'audit.json').write_text('{"summary":{"baseline":true}}')
            with self.assertRaises(ValueError): run(p,p,p/'truth')

if __name__=='__main__': unittest.main()
