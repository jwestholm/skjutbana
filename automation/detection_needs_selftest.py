"""Selftest: per-game detector needs (src/engine/detection_needs.py) and the scanner's bookkeeping-only mode."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
import time
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

from src.engine import detection_needs as dn


class Tests(unittest.TestCase):
    def tearDown(self):
        dn.set_scene(None)

    def test_declaration_is_found_through_overlay_and_game_scene(self):
        game = NS(detectors={'legacy': False, 'shadows': False})
        dn.set_scene(NS(inner=NS(game=game)))
        self.assertEqual(dn.snapshot(), {'legacy': False, 'shadows': False})

    def test_undeclared_games_keep_everything(self):
        dn.set_scene(NS(inner=NS(game=NS())))
        self.assertEqual(dn.snapshot(), {'legacy': True, 'shadows': True})
        dn.set_scene(NS(detectors={'shadows': False}))                 # partial declaration
        self.assertEqual(dn.snapshot(), {'legacy': True, 'shadows': False})

    def test_env_override_per_key(self):
        dn.set_scene(NS(detectors={'legacy': False, 'shadows': False}))
        with patch.dict(os.environ, {'SKJUTBANA_DETECTORS': 'legacy=1'}):
            self.assertEqual(dn.snapshot(), {'legacy': True, 'shadows': False})

    def test_scanner_bookkeeping_only_hands_events_over_and_activates(self):
        from src.engine.camera.hit_scanner import HitScanner
        s = HitScanner()
        s.enabled = True; s.state = s.STATE_ARMING; s.arm_until_ts = time.time() - 1
        s.frame_history.append(NS(timestamp=1., gray=None)); s._active_tracks[1] = object()   # stale legacy state
        ev = NS(state='pending', peak_ts=time.time(), lifecycle_state=None, note='')
        s.audio_events.append(ev)
        dn.set_scene(NS(detectors={'legacy': False}))
        import sys
        with patch.object(sys.modules['src.engine.camera.hit_scanner'], '_detector_gray', side_effect=AssertionError('no grey conversion')):
            s.update(1 / 60)
        self.assertEqual(s.state, s.STATE_ACTIVE)                      # shot events can be created
        self.assertEqual((ev.state, ev.lifecycle_state), ('delegated', 'DELEGATED'))   # never a legacy miss
        self.assertIn(ev, list(s.audio_events))                        # still visible to object-path discovery
        self.assertEqual(s.last_status, 'legacy_not_needed')
        self.assertEqual((len(s.frame_history), len(s._active_tracks)), (0, 0))     # nothing stale kept

    def test_games_declare_their_shot_pairing(self):
        dn.set_scene(NS(inner=NS(game=NS(shot_pair_s=0.45))))
        self.assertEqual(dn.pair_s(), 0.45)
        dn.set_scene(NS(inner=NS(game=NS())))                          # undeclared -> engine default stays
        self.assertEqual(dn.pair_s(), 0.0)
        dn.set_scene(NS(shot_pair_s=5.0))                              # bounded
        self.assertEqual(dn.pair_s(), dn.MAX_PAIR_S)
        from content.games.snowmen_charter_game import SnowmenCharterGame
        from content.games.kompetensprov_ak.game import KompetensprovAKGame
        self.assertEqual(SnowmenCharterGame.shot_pair_s, 0.45)
        self.assertFalse(hasattr(KompetensprovAKGame, 'shot_pair_s'))  # rapid series: doubles stay two shots

    def test_pang_declares_object_path_and_scan_only(self):
        from content.games.light_targets_game import LightTargetsGame
        self.assertEqual(LightTargetsGame.detectors, {'legacy': False, 'shadows': False})


if __name__ == '__main__':
    unittest.main()
