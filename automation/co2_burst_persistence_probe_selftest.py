"""Focused tests for the read-only next-burst persistence metric."""
import unittest

import numpy as np

from automation.co2_burst_persistence_probe import change_metrics


class PersistenceMetricsTests(unittest.TestCase):
    def test_exact_persistent_change_is_one(self):
        pre = np.full((30, 30), 100, dtype=np.float32)
        post = pre.copy()
        post[10:20, 10:20] -= np.arange(10, dtype=np.float32)[:, None] + 1
        later = post.copy()
        result = change_metrics(pre, post, later, 15, 15, radius=4)
        self.assertAlmostEqual(result['sign_agreement'], 1.0)
        self.assertAlmostEqual(result['spatial_change_cosine'], 1.0)

    def test_reverted_change_is_not_persistent(self):
        pre = np.full((30, 30), 100, dtype=np.float32)
        post = pre.copy()
        post[10:20, 10:20] -= np.arange(10, dtype=np.float32)[:, None] + 1
        later = pre.copy()
        result = change_metrics(pre, post, later, 15, 15, radius=4)
        self.assertLess(result['sign_agreement'], 1.0)
        self.assertIsNone(result['spatial_change_cosine'])


if __name__ == '__main__':
    unittest.main()
