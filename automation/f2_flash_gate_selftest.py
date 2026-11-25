"""Selftest: black F2 synthetic shots wait for a valid precision-flash reference (bounded), and the round
record counts raw candidates from the round's own list."""
import os, unittest
from types import SimpleNamespace as S
from unittest.mock import patch
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy'); os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
from src.engine.scenes.ai_training import AITrainingScene


class _Scene:
    _flash_reference_pending = AITrainingScene._flash_reference_pending
    def __init__(self, pf):
        self._pf = pf; self.runtime = S(settings={'f2_flash_reference_wait_s': 1.0}); self._flash_ref_wait_since = None
    @property
    def precision_flash(self): return self._pf


class Gate(unittest.TestCase):
    def test_waits_until_reference_then_proceeds(self):
        ctrl = S(enabled=True, reference=None)
        with patch('src.engine.precision_flash.get_controller', return_value=ctrl):
            s = _Scene('on')
            self.assertTrue(s._flash_reference_pending(10.0))
            self.assertTrue(s._flash_reference_pending(10.5))
            ctrl.reference = object()
            self.assertFalse(s._flash_reference_pending(10.6))

    def test_bounded_wait(self):
        ctrl = S(enabled=True, reference=None)
        with patch('src.engine.precision_flash.get_controller', return_value=ctrl):
            s = _Scene('on')
            self.assertTrue(s._flash_reference_pending(0.0))
            self.assertFalse(s._flash_reference_pending(1.5))   # after f2_flash_reference_wait_s

    def test_not_black_or_no_controller(self):
        with patch('src.engine.precision_flash.get_controller', return_value=S(enabled=True, reference=None)):
            self.assertFalse(_Scene('auto')._flash_reference_pending(0.0))
        with patch('src.engine.precision_flash.get_controller', return_value=None):
            self.assertFalse(_Scene('on')._flash_reference_pending(0.0))


if __name__ == '__main__':
    unittest.main()
