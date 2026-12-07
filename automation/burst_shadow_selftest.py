"""Selftest: burst SHADOW acquisition (src/engine/burst_shadow.py) - join rule, generation reset, audio watermark,
pending audio, single shots, cap, PRE kept across ring eviction, and the two holes of a real double found."""
import os
import unittest
from unittest.mock import patch
from types import SimpleNamespace as NS

import numpy as np

from src.engine import burst_shadow as bs

FPS = 25.0
T0 = 1000.0
H, W = 300, 400


def background(seed=0):
    rng = np.random.default_rng(seed)
    base = 170 + 8 * np.sin(np.arange(W)[None, :] / 19.0) + 5 * np.cos(np.arange(H)[:, None] / 13.0)
    return base, rng


def ring(holes, t_from=T0 - 1.0, t_to=T0 + 4.0, seed=0):
    """holes: [(t_visible, x, y)] -> camera frames (BGR uint8) every 40 ms with the holes darkened after t_visible."""
    base, rng = background(seed)
    yy, xx = np.mgrid[:H, :W]
    out = []
    t = t_from
    while t <= t_to:
        g = base + rng.normal(0, 1.0, (H, W))
        for tv, x, y in holes:
            if t >= tv:
                g = g * (1.0 - 0.35 * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * 2.2 ** 2)))
        img = np.clip(g, 0, 255).astype(np.uint8)
        out.append(NS(frame_bgr=np.dstack([img, img, img]), timestamp=round(t, 4)))
        t += 1.0 / FPS
    return out


SCENE = object()


def TO_GAME(x, y):
    return (x - 60, y - 50)


def snap(sid, peak, scene=SCENE, to_game=None):
    region = NS(object_id=bs.VIEWPORT_ID, x=60.0, y=50.0, width=280.0, height=200.0)
    # a NEW closure per snapshot, like the live registry (identity comparison cancelled every burst live)
    to_game = to_game or (lambda x, y: TO_GAME(x, y))
    return NS(shot_id=sid, peak_ts=peak, camera_regions=[region], object_camera_to_game=to_game,
              viewport_xywh=(20.0, 10.0, 280.0, 200.0), dense_shot_scene=scene)


def shadow(watermark=lambda: 1e12, pending=lambda: False, allow_a_only_close=False):
    s = bs.BurstShadow(watermark=watermark, audio_pending=pending, motion=lambda *a: False,
                       allow_a_only_close=allow_a_only_close)
    s.threaded = False
    return s


def run(s, frames, until, step=0.04):
    t = T0
    while t <= until:
        s.tick([f for f in frames if f.timestamp <= t], now=t)
        t += step


class Tests(unittest.TestCase):
    def test_double_two_holes_found(self):
        frames = ring([(T0 + 0.11, 120, 120), (T0 + 0.41, 260, 180)])
        s = shadow()
        s.on_dense_snapshot(snap(1, T0), frames)
        s.on_dense_snapshot(snap(2, T0 + 0.3), frames)
        run(s, frames, T0 + 2.0)
        self.assertEqual(len(s.results), 1)
        r = s.results[0]
        self.assertEqual([m[0] for m in r['members']], [1, 2])
        got = sorted((round(h['camera_xy'][0]), round(h['camera_xy'][1])) for h in r['A35']['holes'])
        self.assertEqual(got, [(120, 120), (260, 180)])
        self.assertTrue(r['count_consistent'])
        self.assertEqual(r['A35']['holes'][0]['motion'], False)

    def test_experimental_a_only_close_catches_burst_before_next_shot(self):
        # A later shot can arrive after the burst join horizon but before B35 is
        # available. In shadow replay, close the prior burst with complete A35
        # evidence, then let the next shot establish its own PRE.
        frames=ring([(T0+.11,120,120),(T0+.41,260,180)])
        s=shadow(allow_a_only_close=True)
        with patch.object(bs,'JOIN_S',.7):
            s.on_dense_snapshot(snap(1,T0),frames)
            s.on_dense_snapshot(snap(2,T0+.3),frames)
            run(s,frames,T0+1.1)
        self.assertEqual(len(s.results),1)
        self.assertEqual([m[0] for m in s.results[0]['members']],[1,2])
        self.assertEqual(len(s.results[0]['A35']['holes']),2)
        self.assertNotIn('A35B',s.results[0])
        self.assertTrue(s.results[0]['count_consistent'])

    def test_object_game_uses_viewport_camera_box(self):
        frames = ring([(T0 + 0.11, 120, 120), (T0 + 0.41, 260, 180)])
        s = shadow()
        vp = NS(x=60.0, y=50.0, width=280.0, height=200.0)
        for sid, t in ((1, T0), (2, T0 + 0.3)):
            sn = snap(sid, t); sn.camera_regions = [NS(object_id='can', x=100.0, y=100.0, width=40.0, height=40.0)]
            s.on_dense_snapshot(sn, frames, viewport_camera=vp)
        run(s, frames, T0 + 2.0)
        got = sorted((round(h['camera_xy'][0]), round(h['camera_xy'][1])) for h in s.results[0]['A35']['holes'])
        self.assertEqual(got, [(120, 120), (260, 180)])

    def test_member_without_mapping_keeps_burst(self):
        frames = ring([(T0 + 0.11, 120, 120), (T0 + 0.41, 260, 180)])
        s = shadow()
        s.on_dense_snapshot(snap(1, T0), frames)
        sn = snap(2, T0 + 0.3); sn.object_camera_to_game = None   # OBJECT game: no target region at that instant
        s.on_dense_snapshot(sn, frames)
        self.assertEqual(len(s.open.members), 2)

    def test_object_expansion_is_opt_in_and_respects_global_shadow_disable(self):
        from unittest.mock import patch
        with patch.dict(os.environ,{},clear=True),patch.object(bs,'enabled',return_value=True):
            self.assertFalse(bs.object_enabled())
            with patch.dict(os.environ,{'SKJUTBANA_BURST_OBJECT_SHADOW':'1'}):self.assertTrue(bs.object_enabled())
        with patch.dict(os.environ,{'SKJUTBANA_BURST_OBJECT_SHADOW':'1'}),patch.object(bs,'enabled',return_value=False):
            self.assertFalse(bs.object_enabled())

    def test_object_scene_change_cancels_even_without_mapping(self):
        frames=ring([]);s=shadow();s.on_dense_snapshot(snap(1,T0),frames)
        first=s.open;sn=snap(2,T0+.3,scene=object());sn.object_camera_to_game=None
        s.on_dense_snapshot(sn,frames)
        self.assertTrue(first.published)
        self.assertNotIn((2,T0+.3),first.members)

    def test_join_rule_by_timestamps(self):
        frames = ring([])
        s = shadow()
        s.on_dense_snapshot(snap(1, T0), frames)
        s.on_dense_snapshot(snap(2, T0 + 0.6), frames)          # < last + 1.0 -> joins
        self.assertEqual(len(s.open.members), 2)
        first = s.open
        s.on_dense_snapshot(snap(3, T0 + 1.7), frames)          # >= last + 1.0 -> new burst, old one unresolved
        self.assertIsNot(s.open, first)
        self.assertTrue(first.published)
        self.assertEqual(len(s.open.members), 1)

    def test_member_resets_post_generation(self):
        frames = ring([])
        s = shadow()
        s.on_dense_snapshot(snap(1, T0), frames)
        run(s, frames, T0 + 0.5)
        self.assertEqual(len(s.open.a), 3)
        s.on_dense_snapshot(snap(2, T0 + 0.45), frames)
        self.assertEqual((s.open.generation, s.open.a, s.open.b), (1, [], []))
        run(s, frames, T0 + 2.2)
        self.assertTrue(all(t >= T0 + 0.45 + bs.A_AGE_S for t in s.results[0]['a_ts']))

    def test_audio_watermark_and_pending_gate_publication(self):
        frames = ring([(T0 + 0.11, 120, 120), (T0 + 0.41, 260, 180)])
        wm = {'t': 0.0}
        pend = {'v': True}
        s = shadow(watermark=lambda: wm['t'], pending=lambda: pend['v'])
        s.on_dense_snapshot(snap(1, T0), frames)
        s.on_dense_snapshot(snap(2, T0 + 0.3), frames)
        run(s, frames, T0 + 2.0)
        self.assertEqual(s.results, [])                          # watermark behind the join horizon
        wm['t'] = T0 + 2.0
        run(s, frames, T0 + 2.1)
        self.assertEqual(s.results, [])                          # an audio event still waits for dispatch
        pend['v'] = False
        s.tick(frames, now=T0 + 2.2)
        self.assertEqual(len(s.results), 1)

    def test_single_shot_not_evaluated(self):
        frames = ring([(T0 + 0.11, 120, 120)])
        s = shadow()
        s.on_dense_snapshot(snap(1, T0), frames)
        run(s, frames, T0 + 2.0)
        self.assertTrue(s.open.published)
        self.assertEqual(s.results, [])

    def test_cap_without_frames_is_unresolved(self):
        frames = ring([], t_to=T0 + 0.2)                         # camera stops: no POST ever
        s = shadow()
        s.on_dense_snapshot(snap(1, T0), frames)
        s.on_dense_snapshot(snap(2, T0 + 0.3), frames)
        s.tick(frames, now=T0 + 0.3 + bs.MAX_SPAN_S + bs.CAP_EXTRA_S + bs.JOIN_S + 0.1)
        self.assertTrue(s.open.published)
        self.assertEqual(s.results, [])

    def test_pre_survives_ring_eviction(self):
        frames = ring([(T0 + 0.11, 120, 120), (T0 + 0.41, 260, 180)])
        s = shadow()
        s.on_dense_snapshot(snap(1, T0), frames)
        s.on_dense_snapshot(snap(2, T0 + 0.3), frames)
        later = [f for f in frames if f.timestamp > T0]          # PRE frames gone from the ring
        run(s, later, T0 + 2.0)
        self.assertEqual(len(s.results[0]['A35']['holes']), 2)

    def test_default_on_env_off(self):
        old = os.environ.pop('SKJUTBANA_BURST_SHADOW', None)
        try:
            self.assertTrue(bs.enabled())                        # on by default since the live measurement 2026-12-04
            os.environ['SKJUTBANA_BURST_SHADOW'] = '0'
            self.assertFalse(bs.enabled())
        finally:
            os.environ.pop('SKJUTBANA_BURST_SHADOW', None)
            if old is not None:
                os.environ['SKJUTBANA_BURST_SHADOW'] = old

    def test_scene_or_mapping_change_cancels(self):
        frames = ring([])
        s = shadow()
        s.on_dense_snapshot(snap(1, T0), frames)
        first = s.open
        s.on_dense_snapshot(snap(2, T0 + 0.8, scene=object()), frames)   # other scene inside the join window
        self.assertTrue(first.published and first.pre == [])
        self.assertEqual(len(s.open.members), 1)
        second = s.open
        s.on_dense_snapshot(snap(3, T0 + 1.4, scene=second.scene, to_game=lambda x, y: (x + 0.5, y)), frames)  # new mapping
        self.assertTrue(second.published)
        self.assertEqual(len(s.open.members), 1)
        s.on_dense_snapshot(snap(4, T0 + 1.5, scene=object()), frames)  # no PRE after the previous peak + 0.35
        self.assertIsNone(s.open)                               # explicit: no burst rather than a contaminated PRE
        s.on_dense_snapshot(snap(5, T0 + 2.5), frames)
        s.cancel_if_stale(object(), True)                       # scene switched under an open burst
        self.assertTrue(s.open.published)

    def test_frames_released_and_watermark_covers_B(self):
        frames = ring([(T0 + 0.11, 120, 120), (T0 + 0.41, 260, 180)])
        wm = {'t': T0 + 0.3 + bs.JOIN_S}                         # join horizon passed, last B frame not yet
        s = shadow(watermark=lambda: wm['t'])
        s.on_dense_snapshot(snap(1, T0), frames)
        s.on_dense_snapshot(snap(2, T0 + 0.3), frames)
        run(s, frames, T0 + 2.0)
        self.assertEqual(s.results, [])
        wm['t'] = max(s.open.b_ts)
        s.tick(frames, now=T0 + 2.04)
        self.assertEqual(len(s.results), 1)
        self.assertEqual((s.open.pre, s.open.a, s.open.b), ([], [], []))

    def test_future_frames_ignored(self):
        frames = ring([])
        s = shadow()
        s.on_dense_snapshot(snap(1, T0), frames)
        s.tick(frames, now=T0 + 0.1)                            # whole recording passed in, now = +0.1 s
        self.assertEqual((s.open.a, s.open.b), ([], []))

    def test_single_worker_bounded(self):
        import threading
        gate = threading.Event()
        calls = []

        def slow(pre, a, b, bounds):
            if b is None:
                calls.append(1)                                 # one job = A35 (b None) + A35B
            gate.wait(5)
            return dict(status='ok', holes=[], rejected=[])
        frames = ring([], t_to=T0 + 12.0)
        s = bs.BurstShadow(evaluate=slow, watermark=lambda: 1e12, audio_pending=lambda: False, motion=lambda *a: None)
        for k, t in enumerate((T0, T0 + 3.0, T0 + 6.0)):          # three separate doubles, worker blocked
            s.on_dense_snapshot(snap(2 * k + 1, t), frames)
            s.on_dense_snapshot(snap(2 * k + 2, t + 0.3), frames)
            tt = t + 0.3
            while not s.open.published:
                s.tick([f for f in frames if f.timestamp <= tt], now=tt); tt += 0.04
        gate.set()
        s._worker.join(0.1)
        self.assertLessEqual(len(calls), 2)                     # one running + one queued; the third was skipped
        self.assertEqual(sum(1 for t in threading.enumerate() if t.name == 'burst-shadow'), 1)


if __name__ == '__main__':
    unittest.main()
