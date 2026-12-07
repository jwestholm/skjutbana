import unittest

import numpy as np

from automation.co2_channel_signal_probe import local_bgr_darkening, screen_to_camera_xy


class ChannelSignalProbeTests(unittest.TestCase):
    def test_equal_channel_hole_returns_equal_darkening(self):
        pre = np.full((41, 41, 3), 180, dtype=np.uint8)
        post = pre.copy()
        post[15:26, 15:26] -= 8
        self.assertEqual(local_bgr_darkening(pre, post), [8.0, 8.0, 8.0])

    def test_channel_specific_hole_is_preserved_in_bgr_order(self):
        pre = np.full((41, 41, 3), 180, dtype=np.uint8)
        post = pre.copy()
        post[15:26, 15:26, 0] -= 6
        post[15:26, 15:26, 2] -= 2
        self.assertEqual(local_bgr_darkening(pre, post), [6.0, 0.0, 2.0])

    def test_invalid_shapes_are_rejected(self):
        with self.assertRaises(ValueError):
            local_bgr_darkening(np.zeros((10, 10), dtype=np.uint8),
                                np.zeros((10, 10), dtype=np.uint8))

    def test_projected_control_uses_inverse_saved_homography(self):
        h = np.asarray([[2.0, 0.0, 10.0], [0.0, 4.0, -8.0], [0.0, 0.0, 1.0]])
        self.assertEqual(screen_to_camera_xy(h, (30.0, 12.0)), (10, 5))


if __name__ == '__main__':
    unittest.main()
