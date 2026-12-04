"""Selftest: src/engine/burst_hits.evaluate (multi-hole burst evidence, shared live/offline decision)."""
import unittest

import numpy as np

from src.engine import burst_hits

CFG = burst_hits.live_config()


def scene(seed=0, level=180.0, h=260, w=360):
    rng = np.random.default_rng(seed)
    base = level + 6.0 * np.sin(np.arange(w)[None, :] / 23.0) + 4.0 * np.cos(np.arange(h)[:, None] / 17.0)
    return [np.clip(base + rng.normal(0, 1.2, (h, w)), 0, 255).astype(np.float32) for _ in range(3)], rng


def hole(frames, x, y, depth=0.35, r=2.2):
    yy, xx = np.mgrid[:frames[0].shape[0], :frames[0].shape[1]]
    d = depth * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * r * r))
    return [f * (1.0 - d).astype(np.float32) for f in frames]


def noisy_copy(frames, rng):
    return [np.clip(f + rng.normal(0, 1.2, f.shape), 0, 255).astype(np.float32) for f in frames]


class Tests(unittest.TestCase):
    def test_two_holes_both_found_unordered_and_offset(self):
        pre, rng = scene()
        post = hole(hole(noisy_copy(pre, rng), 100, 90), 240, 170)
        r = burst_hits.evaluate(pre, post, hole(hole(noisy_copy(pre, rng), 100, 90), 240, 170), config=CFG, origin=(1000, 500))
        got = sorted((round(h['camera_xy'][0]), round(h['camera_xy'][1])) for h in r['holes'])
        self.assertEqual(got, [(1100, 590), (1240, 670)])

    def test_no_new_hole_gives_nothing(self):
        pre, rng = scene(1)
        r = burst_hits.evaluate(pre, noisy_copy(pre, rng), noisy_copy(pre, rng), config=CFG)
        self.assertEqual(r['holes'], [])

    def test_transient_change_fails_B(self):
        pre, rng = scene(2)
        a = hole(noisy_copy(pre, rng), 150, 120)
        r = burst_hits.evaluate(pre, a, noisy_copy(pre, rng), config=CFG)   # gone again in B
        self.assertEqual(r['holes'], [])
        self.assertIn('pair_B', [c['reject'] for c in r['rejected']])
        self.assertEqual(len(burst_hits.evaluate(pre, a, config=CFG)['holes']), 1)   # A only: accepted

    def test_full_darkening_is_not_a_pellet_hole(self):
        pre, rng = scene(3)
        a = hole(noisy_copy(pre, rng), 150, 120, depth=0.97, r=2.6)
        r = burst_hits.evaluate(pre, a, hole(noisy_copy(pre, rng), 150, 120, depth=0.97, r=2.6), config=CFG)
        self.assertEqual(r['holes'], [])
        self.assertIn('core_above_max', [c['reject'] for c in r['rejected']])

    def test_dark_pre_light_floor(self):
        pre, rng = scene(4, level=20.0)
        r = burst_hits.evaluate(pre, hole(noisy_copy(pre, rng), 150, 120), hole(noisy_copy(pre, rng), 150, 120), config=CFG)
        self.assertEqual(r['holes'], [])
        self.assertIn('light_floor', [c['reject'] for c in r['rejected']])

    def test_invalid_inputs_fail_closed(self):
        pre, rng = scene(5)
        post = hole(noisy_copy(pre, rng), 150, 120)
        cases = {
            'frame_count': (pre[:2], post, None, CFG),
            'frame_shape': (pre, [post[0], post[1], post[2][:-1]], None, CFG),
            'non_finite': (pre, [post[0], post[1], np.where(post[2] > 0, np.nan, post[2]).astype(np.float32)], None, CFG),
            'config_keys': (pre, post, None, {k: v for k, v in CFG.items() if k != 'min_s'}),
            'config_values': (pre, post, None, dict(CFG, min_core=float('nan'))),
        }
        for why, (p, a, b, cfg) in cases.items():
            r = burst_hits.evaluate(p, a, b, config=cfg)
            self.assertEqual(r['status'], 'invalid_input:' + why)
            self.assertEqual(r['holes'], [])
        self.assertEqual(burst_hits.evaluate([], [], config=CFG)['status'], 'invalid_input:frame_count')
        r = burst_hits.evaluate(pre, post, post, config=CFG)
        self.assertEqual((r['status'], r['used_b'], r['config']['min_core']), ('ok', True, CFG['min_core']))


if __name__ == '__main__':
    unittest.main()
