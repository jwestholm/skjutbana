"""Regression checks for read-only burst scoring."""
import unittest
import json
import tempfile
from pathlib import Path
from automation.burst_shadow_score import matches,select,score

class Tests(unittest.TestCase):
    def test_matching_is_not_greedy_and_does_not_duplicate_truth(self):
        self.assertEqual(matches([(1,0),(0,0)],[(0,0),(3,0)],2),2)
        self.assertEqual(matches([(0,0),(0,0)],[(0,0)],2),1)
    def test_unknown_motion_does_not_prove_stationary(self):
        r={'members':[(1,0),(2,.3)],'A35':{'status':'ok','holes':[{'motion':False},{'motion':True},{'motion':None}]}}
        self.assertEqual(len(select(r,'A35','stationary')),1)
        self.assertEqual(select(r,'A35','count_stationary'),[])
        self.assertEqual(select(r,'A35','count'),[])
        self.assertEqual(len(select(r,'A35','raw')),3)
    def test_log_trailing_output_and_missing_trials_keep_denominator(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            plan=[dict(game='test',kind='double',sent=[t],specs=[dict(game_xy=[1,2]),dict(game_xy=[5,6])]) for t in (10,20)]
            record=dict(members=[[1,10]],A35=dict(status='ok',holes=[dict(game_xy=[1,2],motion=False)]))
            (root/'plan.json').write_text(json.dumps(plan))
            (root/'app.log').write_text('[BURST-SHADOW] '+json.dumps(record)+' other worker output\n[BURST-SHADOW] broken\n')
            result=score(root);raw=result['totals']['ALL|double|A35|raw']
            self.assertEqual((raw['truth'],raw['correct'],raw['no_record']),(4,1,1))
            self.assertEqual((result['malformed_log_lines'],result['trailing_log_lines']),(1,1))

    def test_failed_evaluation_is_not_accepted(self):
        self.assertEqual(select({'A35':{'status':'error','holes':[{}]}},'A35','raw'),[])

if __name__=='__main__':unittest.main()
