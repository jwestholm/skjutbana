"""Measurement invariants; no camera or app."""
import unittest
import json, tempfile
from pathlib import Path
import numpy as np
from automation.loss_taxonomy import LIVE_CORE, pick, signal, truth_label, reuse
from automation.can_peak_compare import rule_pick
from automation.loss_taxonomy_report import gate_details, crop_aspect

class AuditTests(unittest.TestCase):
    def test_complete_rule_parity(self):
        rng=np.random.default_rng(31)
        for _ in range(1000):
            rows=[dict(s=float(rng.uniform(0,40)),core=float(rng.uniform(-.1,.8)),bipolar=float(rng.uniform(0,4)),bright=bool(rng.integers(2))) for i in range(int(rng.integers(12)))]
            self.assertEqual(pick(rows,.15),rule_pick([(None,r) for r in rows],min_core=.15))
            self.assertEqual(pick(rows,.10),rule_pick([(None,r) for r in rows],min_core=.10))
            self.assertEqual(pick(rows,LIVE_CORE),rule_pick([(None,r) for r in rows]))   # live default parity
    def test_isolated_arm_bypasses_min_core_but_not_floor(self):
        r=dict(s=20,core=.07,bipolar=9)
        self.assertIs(pick([r],.15),r)                      # below MIN_CORE, above the 0.06 floor
        self.assertIsNone(pick([dict(s=20,core=.01,bipolar=9)],.15))   # core-free isolated peak: not a hole
    def test_core_pair(self):
        a=dict(s=24,core=.11,bipolar=1)
        b=dict(s=20,core=.05,bipolar=3)
        self.assertIsNone(pick([a,b],.15))
        self.assertIs(pick([a,b],.10),a)
    def test_signal(self):
        pre=np.full((101,101),100,np.float32); post=pre.copy()
        self.assertEqual(signal(pre,post)['core'],0)
        post[48:53,48:53]=70
        self.assertAlmostEqual(signal(pre,post)['core'],.3,places=5)
        self.assertGreater(signal(pre,post)['score'],0)
    def test_unknown_not_miss(self):
        self.assertEqual(truth_label({"truth_object":"EXCLUDED"}),"UNKNOWN")
        self.assertEqual(truth_label({"truth_object":None,"source":"recording_pending","note":"not visible"}),"UNKNOWN")
        self.assertIsNone(truth_label({"truth_object":None}))

    def test_cached_accounting_and_source_guard(self):
        from automation.bench.candidate_cache import file_hash
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); baseline=root/'baseline';baseline.mkdir()
            source=root/'source';source.write_text('fixed')
            (baseline/'input_hashes.json').write_text(json.dumps([dict(path=str(source),sha256=file_hash(source))]))
            (baseline/'inputs.json').write_text('[{}]')
            (baseline/'report.json').write_text(json.dumps([dict(session='session')]))
            (baseline/'session').mkdir()
            shot=dict(sid=1,label='EXCLUDED',loss=dict(category='unresolved'),arms={a:dict(outcome='uncertain') for a in ('0.15','0.1')})
            (baseline/'session'/'shots.json').write_text(json.dumps([shot]))
            reuse(root/'new',baseline)
            report=json.loads((root/'new'/'report.json').read_text())[0]
            self.assertEqual(report['counts']['0.15']['unknown'],1)
            self.assertEqual(report['truth_hits'],0)
            self.assertEqual(json.loads((baseline/'session'/'shots.json').read_text())[0]['label'],'EXCLUDED')
            source.write_text('changed')
            with self.assertRaises(ValueError): reuse(root/'invalid',baseline)
            self.assertFalse((root/'invalid').exists())

    def test_crop_shape_is_diagnostic(self):
        pre=np.full((101,101),100.,np.float32);post=pre.copy();post[49:52,46:55]=50
        self.assertGreater(crop_aspect(pre,post),2)
        self.assertIsNone(crop_aspect(pre,pre))

    def test_gate_diagnostics(self):
        rows=[dict(s=24,core=.11,bipolar=1),dict(s=20,core=.05,bipolar=3)]
        d=gate_details(rows)
        self.assertEqual(d["holey_count"],0)
        self.assertAlmostEqual(d["isolated_ratio"],1.2)
        self.assertEqual(gate_details(rows,.10)["holey_count"],1)

    def test_border_unavailable(self):
        self.assertIsNone(signal(np.zeros((50,50)),np.zeros((50,50))))

if __name__=='__main__': unittest.main()
