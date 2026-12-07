"""Regression checks for the camera presentation measurements, without hardware."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from automation.projected_presentation_check import replay, static_choice, sweep_readout


class PresentationTests(unittest.TestCase):
    def test_incomplete_plan_and_reused_frames_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan = dict(references=['kitchen'], tests=['kitchen', 'kitchen'], sweeps=[])
            (root/'plan.json').write_text(json.dumps(plan))
            with self.assertRaisesRegex(ValueError, 'controls'):
                replay(root)
            plan['sweeps'] = [(mode, active) for mode in ('vertical', 'ring') for active in (True, False, True)]
            (root/'plan.json').write_text(json.dumps(plan))
            (root/'frame_sequences.json').write_text(json.dumps({'ref_0': [1, 2], 'test_0': [2, 3]}))
            with self.assertRaisesRegex(ValueError, 'reused'):
                replay(root)

    def test_static_choice_uses_the_camera_colours(self):
        a = np.full((36, 48, 3), (190, 110, 40), np.uint8)
        b = a[:, :, ::-1]
        self.assertEqual(static_choice(b + 1, {'warm': a, 'cool': b}), 'cool')
        self.assertEqual(static_choice(a - 1, {'cool': b, 'warm': a}), 'warm')
        self.assertIsNone(static_choice(a, {'first': a, 'second': a.copy()}))

    def test_forward_reverse_and_static_sweeps(self):
        y, x = np.indices((36, 48))
        radius = np.hypot((x + .5 - 24) / 48, (y + .5 - 18) / 36) / np.sqrt(.5)
        times = np.linspace(0, 1, 21)
        background = np.full((36, 48, 3), 100, np.uint8)
        for radial, position in [(False, (y + .5) / 36), (True, radius)]:
            with self.subTest(radial=radial):
                frames = np.stack([np.where(np.abs(position - t)[:, :, None] < .07,
                                            180, background) for t in times])
                self.assertTrue(sweep_readout(frames, background, times, radial)['ordered'])
                self.assertFalse(sweep_readout(frames[::-1], background, times, radial)['ordered'])
                quiet = np.broadcast_to(background, frames.shape)
                result = sweep_readout(quiet, background, times, radial)
                self.assertFalse(result['ordered'])
                self.assertEqual(result['peak_change_dn'], [0, 0, 0])


if __name__ == '__main__':
    unittest.main()
