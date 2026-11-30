"""Hardware-free regression tests for trench camera ownership/timing."""
import ast
import io
import json
from pathlib import Path
import queue
import sys
import time
import types
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from content.games.infinite_trench_holes import FlashHoleFinder, brightest_two_mean, compact_weak_evidence, surface_change_bounds
from content.games import infinite_trench_holes as hole_module


def load_class(path, name, **namespace):
    tree = ast.parse(Path(path).read_text())
    node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)
    scope = dict(time=time, queue=queue, json=json, sys=sys, math=__import__('math'), **namespace)
    exec(compile(ast.Module(body=[node], type_ignores=[]), path, 'exec'), scope)
    return scope[name]


class TrenchStub:
    def restart_world(self, seed=None):
        return True

    def handle(self):
        pass

    def _update_game(self, dt):
        return 'running'


Bridge = load_class('assets/games/infinite_trench/3d/skjutbana_bridge.py', 'SkjutbanaTrench',
                    Trench=TrenchStub, VERDICT='camera', HOLD_S=.75, DETECT_TIMEOUT_S=2.5,
                    FLASH_ENABLED=True, flash_total_s=lambda: .62, MOUSE_TESTSHOT=False)
Adapter = load_class('content/games/infinite_trench_game.py', 'InfiniteTrenchGame')


class Tests(unittest.TestCase):
    def lenient_observation(self, pre, lit):
        return dict(box=(0, 0, 200, 200), valid=np.ones((200, 200), dtype=bool),
                    bounds=surface_change_bounds([pre, pre.copy()], lit))

    def lenient_finder(self):
        f = FlashHoleFinder(200, 200)
        f._to_game = lambda x, y: (float(x), float(y))
        return f

    def test_lenient_moving_render_without_physical_change_abstains(self):
        before = np.full((200, 200), 80, dtype='f4')
        after = before.copy()
        before[75:110, 70:85] = 20
        after[75:110, 115:130] = 20
        old = self.lenient_observation(before, .55 * before + 80)
        new = self.lenient_observation(after, .55 * after + 80)
        result = self.lenient_finder()._lenient_change(old, new, [(120, 95, 30)])
        self.assertEqual(result['reason'], 'no_proven_change')

    def test_lenient_signed_change_measures_pixel_not_target_centre(self):
        pre = np.full((200, 200), 80, dtype='f4')
        lit = np.full_like(pre, 140)
        old = self.lenient_observation(pre, lit)
        for sign in (-1, 1):
            changed = lit.copy()
            changed[97:104, 97:104] += sign * 40
            new = self.lenient_observation(pre, changed)
            f = self.lenient_finder()
            result = f._lenient_change(old, new, [(110, 100, 15)])
            self.assertEqual(result['reason'], 'accepted')
            self.assertAlmostEqual(result['candidates'][0]['x'], 100., delta=1)
            self.assertNotEqual(result['candidates'][0]['x'], 110.)
            self.assertEqual(f._lenient_change(new, new, [(110, 100, 15)])['reason'], 'no_proven_change')
            self.assertEqual(f._lenient_change(old, new, [(120, 100, 5)])['reason'], 'no_proven_change')
            self.assertEqual(f._lenient_change(None, new, [(100, 100, 15)])['reason'], 'no_comparable_shot')
            self.assertEqual(f._lenient_change(old, new, None)['reason'], 'no_frozen_parts')

    def test_lenient_multiple_changes_abstain(self):
        pre = np.full((200, 200), 80, dtype='f4')
        lit = np.full_like(pre, 140)
        changed = lit.copy()
        changed[77:84, 77:84] -= 40
        changed[127:134, 127:134] -= 40
        result = self.lenient_finder()._lenient_change(self.lenient_observation(pre, lit),
            self.lenient_observation(pre, changed), [(100, 100, 65)])
        self.assertEqual(result['reason'], 'ambiguous')

    def test_lenient_live_seam_is_opt_in_and_reference_resets_history(self):
        pre = np.full((200, 200, 3), 40, dtype='u1')
        lit = np.full_like(pre, 130)
        changed = lit.copy()
        changed[97:104, 97:104] = 170  # folded/brightened surface: no dark hole needed
        def frames(post, peak):
            return [types.SimpleNamespace(acquisition={'read_complete_monotonic': peak + t}, frame_bgr=image)
                    for t, image in [(-.2, pre), (-.1, pre), (.2, post), (.3, post), (.4, post), (.5, post)]]
        for enabled in (False, True):
            f = self.lenient_finder()
            f._area = (0, 0, 200, 200, np.ones((200, 200), dtype=bool))
            with patch.object(hole_module, 'LENIENT_CHANGE_ENABLED', enabled):
                self.assertEqual(f.find_frames(frames(lit, 10.), 10., targets=[(100, 100, 15)])['status'], 'NO_HOLE')
                result = f.find_frames(frames(changed, 20.), 20., targets=[(100, 100, 15)])
                self.assertEqual(result['status'], 'CHANGE' if enabled else 'NO_HOLE')
                self.assertEqual(f.find_frames(frames(changed, 20.), 20., targets=[(100, 100, 15)])['status'], 'NO_HOLE')
                f.find_frames(frames(lit, 30.), 30., reference=True)
                self.assertIsNone(f._lenient_previous)
                self.assertEqual(f.find_frames(frames(changed, 40.), 40., targets=[(100, 100, 15)])['status'], 'NO_HOLE')

    def test_change_result_uses_existing_camera_verdict_channel(self):
        a = self.adapter()
        a._detect_thread = types.SimpleNamespace(is_alive=lambda: False)
        a._detect_result = (100., None, dict(status='CHANGE', x=101.3, y=110.4, score=15.3), 'shot', 1)
        sent = []
        a._send = lambda command: sent.append(command) or True
        a._step_detection()
        self.assertEqual(sent, ['DETECT 101.30 110.40 15.3 100.000000\n'])

    def test_frozen_context_join_is_unique_accepted_and_same_geometry(self):
        from automation.trench_hole_replay import frozen_shot_context
        row = dict(accepted=True, shot_monotonic=100., width=200, height=200,
                   enemies={'one': [dict(x=100, y=100, r=15)]})
        self.assertEqual(frozen_shot_context([row], 100., 200, 200), ([(100., 100., 15.)], 'frozen_frame'))
        self.assertEqual(frozen_shot_context([row, row], 100., 200, 200)[1], 'ambiguous')
        self.assertEqual(frozen_shot_context([dict(row, accepted=False)], 100., 200, 200)[1], 'missing')
        self.assertEqual(frozen_shot_context([row], 100., 760, 580)[1], 'geometry_mismatch')

    def test_missing_measurement_invalidates_lenient_history(self):
        f = self.lenient_finder()
        f._lenient_previous = object()
        self.assertEqual(f.find_frames([], 10., targets=[(100, 100, 15)])['status'], 'NO_FRAMES')
        self.assertIsNone(f._lenient_previous)

    def test_replay_loads_current_baseline_without_camera_import(self):
        from automation.trench_hole_replay import load_baseline, summary
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'baseline.py'
            path.write_text(Path('content/games/infinite_trench_holes.py').read_text())
            module = load_baseline(path)
            self.assertTrue(hasattr(module.FlashHoleFinder, 'find_frames'))
        result = summary([dict(truth_points=[], baseline=dict(status='HOLE')),
                          dict(truth_points=[[10, 10]], baseline=dict(status='NO_HOLE'))], 'baseline')
        self.assertEqual(result['labelled_shots'], 1)
        self.assertEqual(result['unverified_emissions'], 1)
        self.assertEqual(result['wrong'], 0)  # absent labels are not negative truth

    def test_weak_component_requires_small_closed_reference_change(self):
        novelty = np.zeros((41, 41), dtype='f4')
        novelty[18:23, 18:23] = 14
        before = novelty.copy()
        evidence = compact_weak_evidence(novelty, 20, 20, 14)
        self.assertEqual(evidence['area_camera_px'], 25)
        np.testing.assert_array_equal(novelty, before)
        self.assertIsNone(compact_weak_evidence(None, 20, 20, 14))
        novelty[18:23, :] = 14  # a scene edge must not be closed by the inspection crop
        self.assertIsNone(compact_weak_evidence(novelty, 20, 20, 14))
        novelty[:] = 0
        novelty[15:26, 15:26] = 14
        self.assertIsNone(compact_weak_evidence(novelty, 20, 20, 14))

    def test_weak_acceptance_is_opt_in_and_repeated_hole_is_not_new(self):
        finder = FlashHoleFinder(200, 200)
        pre = np.full((200, 200, 3), 40, dtype='u1')
        lit = np.full_like(pre, 150)
        lit[98:103, 98:103] = 125
        frames = [types.SimpleNamespace(acquisition={'read_complete_monotonic': 10 + t}, frame_bgr=image)
                  for t, image in [(-.2, pre), (-.1, pre), (.2, lit), (.3, lit), (.4, lit), (.5, lit)]]
        for enabled in (False, True):
            finder.reset()
            finder._area = (0, 0, 200, 200, np.ones((200, 200), dtype=bool))
            finder._to_game = lambda x, y: (float(x), float(y))
            finder.q_ref = np.ones((200, 200), dtype='f4')
            with patch.object(hole_module, 'COMPACT_WEAK_ENABLED', enabled):
                first = finder.find_frames(frames, 10.)
                self.assertEqual(first['status'], 'HOLE' if enabled else 'NO_HOLE')
                if enabled:
                    self.assertIn('weak_compact', first['candidates'][0])
                    self.assertEqual(finder.find_frames(frames, 10.)['status'], 'NO_HOLE')

    def test_brightest_two_exact_and_input_immutable(self):
        rng = np.random.default_rng(145)
        for count in (2, 3, 17, 24):
            frames = rng.integers(0, 256, (count, 31, 37), dtype=np.uint8)
            frames[:, 0, :] = 255
            before = frames.copy()
            expected = np.sort(frames.astype('f4'), axis=0)[-2:].mean(0)
            np.testing.assert_array_equal(brightest_two_mean(list(frames)), expected)
            np.testing.assert_array_equal(frames, before)

    def test_near_old_hole_requires_evidence_not_distance(self):
        finder = FlashHoleFinder(200, 200)
        finder.reset()
        finder._area = (0, 0, 200, 200, np.ones((200, 200), dtype=bool))
        finder._to_game = lambda x, y: (float(x), float(y))
        finder.q_ref = np.ones((200, 200), dtype='f4')
        finder.known = [(100., 100.)]
        pre = np.full((200, 200, 3), 40, dtype='u1')
        lit = np.full_like(pre, 150)
        lit[97:104, 97:104] = 45
        frames = [types.SimpleNamespace(acquisition={'read_complete_monotonic': 10 + t}, frame_bgr=image)
                  for t, image in [(-.2, pre), (-.1, pre), (.2, lit), (.3, lit), (.4, lit), (.5, lit)]]
        first = finder.find_frames(frames, 10.)
        self.assertEqual(first['status'], 'HOLE')
        self.assertTrue(first['candidates'][0]['old'])
        second = finder.find_frames(frames, 10.)
        self.assertEqual(second['status'], 'NO_HOLE')  # identical hole is not new

    def test_frozen_verdict_does_not_follow_later_render(self):
        bridge = Bridge.__new__(Bridge)
        frozen, later = object(), object()
        bridge._verdict_frame = frozen
        bridge.demo_presented_frame = later
        bridge.enemies = types.SimpleNamespace(active={})
        seen = []
        bridge._frozen_lookup = lambda x, y, frame: seen.append(frame)
        bridge.decide_demo_shot = lambda hit: True
        bridge.shot_log_path = None
        classified=[]
        def classify(frame,xy,source,**kwargs):
            classified.append(frame);return dict(kind='unresolved')
        with patch.dict(sys.modules,{'field_props':types.SimpleNamespace(scene_shot_outcome=classify)}):
            bridge._verdict((100, 100), 'camera')
        self.assertEqual(seen, [frozen])
        self.assertEqual(classified,[frozen])
        self.assertIsNone(bridge._verdict_frame)

    def test_prop_damage_consumes_frozen_xy_after_query_closes(self):
        bridge=Bridge.__new__(Bridge)
        frozen=types.SimpleNamespace(width=200,height=200,view_projection=np.eye(4))
        bridge._verdict_frame=frozen;bridge.demo_pending=True;bridge.shot_log_path=None
        bridge.enemies=types.SimpleNamespace(active={});bridge._frozen_lookup=lambda *args:None
        calls=[]
        def close(hit):bridge.demo_pending=False;return True
        def damage(x,y,frame,origin,direction):
            self.assertFalse(bridge.demo_pending);self.assertIs(frame,frozen);calls.append((x,y))
            return types.SimpleNamespace(entity_id='lamp-A',part_id='globe',state='broken',metadata={'prop_kind':'field_lantern'})
        bridge.decide_demo_shot=close;bridge.field_props=types.SimpleNamespace(hit=damage)
        modules={'field_props':types.SimpleNamespace(scene_shot_outcome=lambda *args,**kw:dict(kind='prop')),
                 'enemy_system':types.SimpleNamespace(ray_from_screen=lambda *args:((0,0,0),(0,0,1)))}
        with patch.dict(sys.modules,modules):bridge._verdict((31.25,64.75),'camera')
        self.assertEqual(calls,[(31.25,64.75)]);self.assertEqual(bridge.last_scene_shot['kind'],'prop')

    def test_restart_requires_fresh_reference_and_clears_old_texture(self):
        bridge = Bridge.__new__(Bridge)
        bridge.shot_freeze = types.SimpleNamespace(frozen=object(), entries=[object()], last_store=25.)
        bridge.external_shots = queue.Queue()
        bridge.external_shots.put(15.)
        bridge._reference_epoch = 3
        bridge._reference_ready = True
        self.assertTrue(bridge.restart_world())
        self.assertEqual(bridge._reference_epoch, 4)
        self.assertFalse(bridge._reference_ready)
        self.assertEqual(bridge.shot_freeze.entries, [])
        self.assertTrue(bridge.external_shots.empty())
        self.assertIsNone(bridge.detect_msg)

    def test_no_reference_flash_on_death_screen(self):
        bridge = Bridge.__new__(Bridge)
        bridge.reflash_request = time.monotonic()
        bridge.shot_freeze = types.SimpleNamespace(active=False)
        bridge.demo_pending = False
        bridge.arcade = types.SimpleNamespace(alive=False)
        bridge._step_reflash()  # must return before importing pygame / selecting a texture
        self.assertIsNotNone(bridge.reflash_request)

    def test_shots_rejected_until_reference_ack(self):
        bridge = Bridge.__new__(Bridge)
        bridge.external_exit = types.SimpleNamespace(set=lambda: None)
        bridge.external_shots = queue.Queue()
        bridge.demo_pending = False
        bridge.demo_shot_ready = bridge.demo_mode = bridge.running = True
        bridge._reference_ready = False
        with patch.object(sys, 'stdin', io.StringIO(f'SHOT {time.monotonic()}\n')):
            bridge._read_commands()
        self.assertTrue(bridge.external_shots.empty())

    def adapter(self):
        a = Adapter.__new__(Adapter)
        a._bridge_events = queue.Queue()
        a._reference_epoch = 1
        a._reference_ready = True
        a._detect_queue = []
        a._pending_truth = {}
        a._reference_retry_at = 999.
        return a

    def test_restart_control_discards_old_queued_work(self):
        a = self.adapter()
        a._detect_queue = [(1., None, 'shot', 1)]
        a._bridge_events.put(dict(kind='reference_needed', epoch=2))
        a._bridge_events.put(dict(kind='shot_accepted', epoch=1, monotonic=1.))
        a._drain_bridge_events()
        self.assertFalse(a._reference_ready)
        self.assertEqual(a._detect_queue, [])
        self.assertIsNone(a._reference_retry_at)

    def test_stale_worker_cannot_publish_or_ack_new_world(self):
        a = self.adapter()
        a._reference_epoch = 2
        a._detect_thread = types.SimpleNamespace(is_alive=lambda: False)
        a._detect_result = (1., None, {'status': 'REFERENCE'}, 'reference', 1)
        a._send = lambda cmd: self.fail('Stale result published')
        a._step_detection()
        self.assertIsNone(a._detect_thread)

    def test_ack_schedules_only_current_accepted_shot(self):
        a = self.adapter()
        a._pending_truth[100.] = [50, 60]
        a._bridge_events.put(dict(kind='shot_accepted', epoch=1, monotonic=100.))
        a._drain_bridge_events()
        self.assertEqual(a._detect_queue, [(100., [50, 60], 'shot', 1)])

    def test_reference_handshake_waits_for_bridge_ready(self):
        a = self.adapter()
        a._reference_ready = False
        a._detect_thread = types.SimpleNamespace(is_alive=lambda: False)
        a._detect_result = (1., None, {'status': 'REFERENCE'}, 'reference', 1)
        sent = []
        a._send = lambda command: sent.append(command) or True
        a._step_detection()
        self.assertEqual(sent, ['REFERENCE_READY 1\n'])
        self.assertFalse(a._reference_ready)
        a._bridge_events.put(dict(kind='reference_ready', epoch=0))
        a._drain_bridge_events()
        self.assertFalse(a._reference_ready)
        a._bridge_events.put(dict(kind='reference_ready', epoch=1))
        a._drain_bridge_events()
        self.assertTrue(a._reference_ready)

    def test_reference_request_does_not_erase_pending_verdict(self):
        bridge = Bridge.__new__(Bridge)
        bridge.external_exit = types.SimpleNamespace(is_set=lambda: False)
        bridge.running = bridge.demo_pending = bridge._reference_requested = True
        bridge._reference_epoch = 1
        bridge.external_shots = queue.Queue()
        bridge._need_reference = lambda reason: self.fail('Reference erased a pending verdict')
        bridge._step_verdict = bridge._step_reflash = lambda: None
        bridge.handle()
        self.assertTrue(bridge._reference_requested)

    def test_player_cannot_die_while_reference_is_being_measured(self):
        bridge = Bridge.__new__(Bridge)
        bridge._reference_ready = False
        bridge.arcade = types.SimpleNamespace(alive=True)
        bridge.shot_freeze = None
        self.assertIsNone(bridge._update_game(.1))
        bridge._reference_ready = True
        self.assertEqual(bridge._update_game(.1), 'running')

    def test_replay_decode_matches_live_transform(self):
        import cv2
        from automation.trench_hole_replay import decode_green
        tree = ast.parse(Path('src/engine/camera/camera_manager.py').read_text())
        node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'apply_frame_transform')
        scope = dict(cv2=cv2, np=np)
        exec(compile(ast.Module(body=[node], type_ignores=[]), '<live-transform>', 'exec'), scope)
        image = np.random.default_rng(22).integers(0, 256, (64, 80, 3), dtype='u1')
        ok, buf = cv2.imencode('.jpg', image)
        self.assertTrue(ok)
        decoded = cv2.imdecode(buf, cv2.IMREAD_COLOR)
        for rotation in (0, 90, 180, 270):
            for horizontal, vertical in ((False, False), (True, False), (False, True), (True, True)):
                expected = scope['apply_frame_transform'](decoded, rotation, horizontal, vertical)
                h, w = expected.shape[:2]
                actual = decode_green(buf.tobytes(), dict(rotation=rotation, mirror_horizontal=horizontal,
                                      mirror_vertical=vertical), (0, 0, w, h))
                np.testing.assert_array_equal(actual, expected[:, :, 1])


if __name__ == '__main__':
    unittest.main()
