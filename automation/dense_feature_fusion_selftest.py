"""Measurement invariants: errors cannot hide behind object identity/missing GT."""
import unittest
import numpy as np
from automation.dense_feature_fusion import evaluate, calibrate, candidate_labels, auc, fit_logistic


class FusionTests(unittest.TestCase):
    def test_coordinate_error_is_wrong_even_on_right_object(self):
        sh=dict(truth='a',exact=True,label_valid=True)
        m=dict(inside=['a'],dist=2.1,tolerance=2.)
        r=evaluate([(sh,m,1.,1.)])
        self.assertEqual((r['correct'],r['wrong'],r['coordinate_error']),(0,1,1))

    def test_no_candidates_unknown_and_miss_denominators(self):
        picks=[(dict(truth='a',exact=True),None,0.,0.),
               (dict(truth='UNKNOWN',label_valid=False),dict(inside=['a']),1.,1.),
               (dict(truth=None),dict(inside=['a']),1.,1.)]
        r=evaluate(picks)
        self.assertEqual((r['on'],r['misses'],r['unknown'],r['false'],r['uncertain']),(1,1,1,1,1))

    def test_calibration_cannot_keep_coordinate_error(self):
        picks=[(dict(truth='a',exact=True),dict(inside=['a'],dist=1.,tolerance=2.),.99,1.),
               (dict(truth='a',exact=True),dict(inside=['a'],dist=4.,tolerance=2.),.98,1.)]
        tau,margin,r=calibrate(picks)
        self.assertGreater(tau,.98)
        self.assertEqual((r['correct'],r['wrong'],r['false']),(1,0,0))

    def test_logistic_fit_converges_and_separates(self):
        X=np.array([[-2.],[-1.],[1.],[2.]])
        y=np.array([0.,0.,1.,1.])
        w,b,diagnostic=fit_logistic(X,y)
        self.assertTrue(diagnostic['converged'])
        self.assertGreater(w[0],0.)
        np.testing.assert_array_equal(X@w+b>0,y.astype(bool))

    def test_object_only_is_not_coordinate_training_truth(self):
        m=[dict(truth='a',dist=None),dict(truth='a',dist=1.,tolerance=2.),
           dict(truth='a',dist=3.,tolerance=2.),dict(truth=None,dist=8.),
           dict(truth='a',dist=0.,label_valid=False)]
        np.testing.assert_array_equal(candidate_labels(m),[-1,1,-1,0,-1])
        self.assertEqual(auc(np.array([False,True]),np.array([1.,1.])),.5)
        self.assertIsNone(auc(np.array([True]),np.array([1.])))

if __name__=='__main__':unittest.main()
