"""Burst SHADOW (2026-12-04): what would the shared multi-hole evidence find for a string of quick shots?

Logs only ([BURST-SHADOW] lines); never awards, never changes a query, a scanner event or a game.  It is the
acquisition half of evaluation_runs/burst_mode_20261204/design_r2.md, run in shadow so real CO2 doubles/strings
produce live evidence and the plumbing (timestamp join rule, generation reset, audio watermark, immutable PRE) is
exercised before any game may receive a burst award (Codex r2: default-off acquisition/SHADOW first).

Rules (timestamps only, never CPU/query state):
* every whole-viewport dense snapshot (shot_dense_hit adapter) is a member candidate;
* it JOINS the open burst iff the burst is unpublished, peak < last_peak + JOIN_S and peak - first_peak <= MAX_SPAN_S
  and members < MAX_MEMBERS; joining moves last_peak and bumps the generation (POST collected so far is dropped);
  otherwise it opens a new burst (an unpublished burst that is superseded is logged as unresolved);
* PRE = the dense path's select_pre frames for the FIRST peak.  The burst keeps references to the camera frames
  (captured arrays are never written after acquisition), so ring eviction cannot change PRE; all cropping and the
  evaluation happen in a worker thread (main-thread cost per shot: three references);
* POST A = first 3 frames >= last_peak + A_AGE_S, B = first 3 frames >= last_peak + B_AGE_S (current generation);
* evaluation only after the join horizon closed (now >= last_peak + JOIN_S), A and B complete, the audio watermark
  (audio_peak_detector.processed_through_wall_ts, wall clock = the peaks' clock, advanced only after successful
  processing) passed both the join horizon and the last selected POST frame, and no audio event is still waiting
  for main-thread dispatch; frames newer than `now` are ignored; hard cap first_peak + MAX_SPAN_S + 3.2 s ->
  unresolved;
* a burst belongs to one scene + mapping epoch: a snapshot from another scene/mapping, a scene change
  (shot_dense_hit.cancel_changed_scene) or disabling cancels it; frame references are dropped on submission/cancel;
* single-member bursts are not evaluated (the ordinary path owns them); ONE worker thread with bounded admission
  (busy -> the burst is logged as skipped); the render-motion ring is snapshotted on the main thread.
DEFAULT ON since 2026-12-04 (Codex r3 condition met live, evaluation_runs/burst_live_20261204): same projected test
sequence with the shadow on vs off gave identical gameplay results, 0 vs 1 main-loop stalls > 150 ms during shooting,
RSS max 7958 vs 8034 MB, and in four animated/reacting games 0 stalls within 1 s after any shadow evaluation (worker
160-330 ms, niced). SKJUTBANA_BURST_SHADOW=0 disables it; off where a game declares detectors={"shadows": False}.
Covers whole-viewport dense shots and (since 2026-12-04) OBJECT-region games through the viewport's camera AABB
(cans, snowmen; opt-in SKJUTBANA_BURST_OBJECT_SHADOW=1; PANG declares shadows off). The same code can be
replayed on any recording (evaluation_runs/burst_mode_20261204/shadow_replay.py).
"""
from __future__ import annotations

import json
import math
import os
import queue
import threading
import time

import numpy as np

JOIN_S = 1.0
A_AGE_S = 0.35
B_AGE_S = 1.0
MAX_SPAN_S = 3.0
MAX_MEMBERS = 8
CAP_EXTRA_S = 2.2               # + JOIN_S: first + span + 3.2 s
N_FRAMES = 3
VIEWPORT_ID = "__dense_shot_viewport__"


PAIR_S = 0.15                    # members closer than this to the previous one are logged as followers


def enabled() -> bool:
    if os.environ.get("SKJUTBANA_BURST_SHADOW", "1") == "0":
        return False
    try:
        from src.engine import detection_needs
        return bool(detection_needs.enabled("shadows"))
    except Exception:
        return True


def object_enabled() -> bool:
    """OBJECT expansion is explicit opt-in until its separate cost/identity checks pass."""
    return enabled() and os.environ.get("SKJUTBANA_BURST_OBJECT_SHADOW", "0") == "1"


def _log(rec: dict) -> None:
    # one write per line: the worker thread and the main thread both log (interleaved prints broke a line live)
    import sys
    sys.stdout.write("[BURST-SHADOW] " + json.dumps(rec, separators=(",", ":"), default=str) + "\n")
    sys.stdout.flush()


class _Burst:
    __slots__ = ("bid", "generation", "members", "first", "last", "bounds", "pre", "pre_ts", "a", "b", "a_ts", "b_ts",
                 "camera_to_game", "mapping", "viewport", "scene", "published", "created")

    def __init__(self, bid, snap, bounds, pre, pre_ts):
        self.bid = bid
        self.generation = 0
        self.members = [(int(snap.shot_id), float(snap.peak_ts))]
        self.first = self.last = float(snap.peak_ts)
        self.bounds = bounds
        self.pre = pre                     # camera frame arrays (references, never written after capture)
        self.pre_ts = pre_ts
        self.a, self.b, self.a_ts, self.b_ts = [], [], [], []
        self.camera_to_game = getattr(snap, "object_camera_to_game", None)
        self.mapping = _mapping_signature(snap, bounds)
        self.viewport = getattr(snap, "viewport_xywh", None) or (0.0, 0.0)
        self.scene = getattr(snap, "dense_shot_scene", None)
        self.published = False
        self.created = time.time()

    def release(self):
        """Closed (published, skipped or cancelled): drop every camera frame reference."""
        self.published = True
        self.pre, self.a, self.b = [], [], []


class BurstShadow:
    def __init__(self, *, crop=None, evaluate=None, watermark=None, audio_pending=None, motion=None,
                 allow_a_only_close=False) -> None:
        self.lock = threading.Lock()
        self.open: _Burst | None = None
        self.n = 0
        self.last_frame_ts = -math.inf
        self.results: list = []            # bounded, for tests/diagnostics
        self._crop = crop or _feature_crop
        self._evaluate = evaluate or _evaluate
        self._watermark = watermark or _audio_watermark
        self._audio_pending = audio_pending or _audio_pending
        self._motion = motion or _motion_near
        # Experimental acquisition option used only for offline/shadow replay:
        # a quiet, closed burst may be checked at A35 before the slower B frame set.
        self.allow_a_only_close = bool(allow_a_only_close)
        self.threaded = True
        self._jobs: queue.Queue = queue.Queue(maxsize=1)
        self._worker = None

    # ------------------------------------------------------------------ hooks
    def on_dense_snapshot(self, snap, ring, viewport_camera=None) -> None:
        """begin_object_query for a whole-viewport dense snapshot, or (viewport_camera given: the viewport's camera
        AABB) for an OBJECT-region game's snapshot (main thread)."""
        peak = float(snap.peak_ts)
        b = self.open
        # Same scene object and the same camera->game mapping BY VALUE (the registry builds a new mapping closure for
        # every snapshot, so identity would cancel every burst - found live 2026-12-04).
        if b is not None and not b.published:
            sig = _mapping_signature(snap, b.bounds)
            scene_changed = getattr(snap, "dense_shot_scene", None) is not b.scene
            # A snapshot WITHOUT a mapping (OBJECT game with no target region at that instant, e.g. every can down)
            # says nothing about the calibration; only two different mappings mean a changed calibration.
            mapping_changed = sig is not None and b.mapping is not None and sig != b.mapping
            if scene_changed or mapping_changed:
                self.cancel("scene_changed" if scene_changed else "mapping_changed",
                            detail=None if not mapping_changed else dict(old=b.mapping, new=sig))
                b = self.open
        if b is not None and not b.published and peak < b.last + JOIN_S and peak - b.first <= MAX_SPAN_S \
                and len(b.members) < MAX_MEMBERS and peak >= b.first:
            b.members.append((int(snap.shot_id), peak))
            b.last = max(b.last, peak)
            b.generation += 1
            b.a, b.b, b.a_ts, b.b_ts = [], [], [], []
            return
        if b is not None and not b.published:
            b.release()
            if len(b.members) > 1:
                _log(dict(burst=b.bid, status="unresolved", reason="superseded_or_capped", members=b.members))
        bounds = _viewport_bounds(snap, viewport_camera)
        if bounds is None:
            self.open = None
            return
        from src.engine.shot_dense_hit import select_pre
        previous = b.last if b is not None else -math.inf
        frames = select_pre(ring, peak, previous)
        if len(frames) != N_FRAMES:
            self.open = None
            if peak - previous < JOIN_S + 1.0:              # a shot right after a closed burst: say so once
                _log(dict(status="no_burst", reason="no_safe_pre", peak=peak, previous_last=previous, pre_frames=len(frames)))
            return
        self.n += 1
        self.open = _Burst(self.n, snap, bounds, [f.frame_bgr for f in frames], [float(f.timestamp) for f in frames])

    def tick(self, ring, now=None) -> None:
        """Every main tick (main thread): collect POST frame references, close/evaluate when the rules allow."""
        b = self.open
        if b is None or b.published:
            return
        now = time.time() if now is None else float(now)
        if now > b.first + MAX_SPAN_S + CAP_EXTRA_S + JOIN_S:
            if len(b.members) > 1:
                _log(dict(burst=b.bid, status="unresolved", reason="cap", members=b.members,
                          a=len(b.a), b=len(b.b), watermark=self._watermark()))
            b.release()
            return
        gen = b.generation
        for f in sorted(ring, key=lambda f: f.timestamp):
            t = float(f.timestamp)
            if t > now:
                continue                                   # never a frame from the future (replay/clock skew)
            if len(b.a) < N_FRAMES and t >= b.last + A_AGE_S and t not in b.a_ts:
                b.a.append(f.frame_bgr); b.a_ts.append(t)
            if len(b.b) < N_FRAMES and t >= b.last + B_AGE_S and t not in b.b_ts:
                b.b.append(f.frame_bgr); b.b_ts.append(t)
        if now < b.last + JOIN_S or len(b.a) < N_FRAMES:
            return
        has_b = len(b.b) >= N_FRAMES
        if not has_b and not self.allow_a_only_close:
            return
        watermark_needed=max(b.last + JOIN_S, max(b.a_ts), max(b.b_ts) if has_b else -math.inf)
        if self._watermark() < watermark_needed or self._audio_pending():
            return
        if len(b.members) < 2:
            b.release()
            return
        job = (b.bid, gen, list(b.members), b.bounds, list(b.pre), list(b.pre_ts), list(b.a), list(b.a_ts), list(b.b) if has_b else [],
               list(b.b_ts), b.camera_to_game, b.viewport, _motion_snapshot(), now)
        b.release()
        if not self.threaded:
            self._run(*job)
            return
        if self._worker is None or not self._worker.is_alive():
            self._worker = threading.Thread(target=self._loop, name="burst-shadow", daemon=True)
            self._worker.start()
        try:
            self._jobs.put_nowait(job)
        except queue.Full:
            _log(dict(burst=job[0], status="skipped", reason="worker_busy", members=job[2]))

    def cancel(self, reason: str, detail=None) -> None:
        b = self.open
        if b is not None and not b.published:
            if len(b.members) > 1:
                _log(dict(burst=b.bid, status="unresolved", reason=reason, members=b.members,
                          **({"detail": detail} if detail else {})))
            b.release()

    def cancel_if_stale(self, scene, active: bool) -> None:
        """shot_dense_hit.cancel_changed_scene: same scene/enable epoch as the dense queries."""
        b = self.open
        if b is not None and not b.published and (not active or (b.scene is not None and b.scene is not scene)):
            self.cancel("scene_changed_or_disabled")

    def _loop(self) -> None:
        try:   # background evidence: lower scheduling priority (priority, not isolation)
            os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 10)
        except Exception:
            pass
        while True:
            job = self._jobs.get()
            try:
                self._run(*job)
            except Exception as exc:
                _log(dict(burst=job[0], status="error", error=f"{type(exc).__name__}: {exc}"))
            finally:
                del job

    # ------------------------------------------------------------------ worker
    def _run(self, bid, gen, members, bounds, pre, pre_ts, a, a_ts, b, b_ts, to_game, viewport, motion_ring, closed):
        t0 = time.perf_counter()
        peaks = [p for _, p in members]
        followers = [k for k in range(1, len(peaks)) if peaks[k] - peaks[k - 1] < PAIR_S]
        rec = dict(burst=bid, generation=gen, members=members, followers=followers,
                   span_s=round(members[-1][1] - members[0][1], 3), pre_ts=pre_ts, a_ts=a_ts, b_ts=b_ts, bounds=bounds,
                   rules=dict(join_s=JOIN_S, a_age_s=A_AGE_S, b_age_s=B_AGE_S, max_span_s=MAX_SPAN_S, pair_s=PAIR_S))
        try:
            pre, a, b = ([self._crop(f, bounds) for f in fs] for fs in (pre, a, b))
            variants = [("A35", None)] + ([ ("A35B", b) ] if b else [])
            for name, posts_b in variants:
                r = self._evaluate(pre, a, posts_b, bounds)
                holes = []
                for h in r.get("holes", []):
                    cx, cy = h["camera_xy"]
                    g = None
                    try:
                        g = to_game(cx, cy) if to_game else None
                    except Exception:
                        g = None
                    holes.append(dict(camera_xy=[round(cx, 1), round(cy, 1)],
                                      game_xy=None if g is None else [round(float(g[0]), 2), round(float(g[1]), 2)],
                                      s=round(h["s"], 2), core=round(h["core"], 3), bipolar=round(h["bipolar"], 2),
                                      motion=self._motion(g, viewport, min(pre_ts) - 0.15, closed, motion_ring)))
                rec[name] = dict(status=r.get("status"), holes=holes, n_rejected=len(r.get("rejected", [])))
                rec.setdefault("evidence", dict(contract=r.get("contract"), config=r.get("config")))
            rec["count_consistent"] = len(rec["A35"]["holes"]) <= len(members) - len(followers)
        except Exception as exc:
            rec["error"] = f"{type(exc).__name__}: {exc}"
        rec["ms"] = round((time.perf_counter() - t0) * 1000.0, 1)
        with self.lock:
            self.results.append(rec)
            del self.results[:-20]
        _log(rec)


def _mapping_signature(snap, bounds):
    """camera->game mapping compared by value: game xy of three fixed camera points (rounded to 1e-3 game px)."""
    fn = getattr(snap, "object_camera_to_game", None)
    if fn is None or bounds is None:
        return None
    out = []
    for x, y in ((bounds[0], bounds[1]), (bounds[2], bounds[1]), (bounds[0], bounds[3])):
        try:
            g = fn(float(x), float(y))
            out.append(None if g is None else (round(float(g[0]), 3), round(float(g[1]), 3)))
        except Exception:
            out.append(None)
    return tuple(out)


def _viewport_bounds(snap, viewport_camera=None):
    from src.engine.camera.dense_peak_model import tile_bounds
    if viewport_camera is not None:
        r = viewport_camera
        return tile_bounds([r.x, r.y, r.width, r.height])
    for r in getattr(snap, "camera_regions", ()) or ():
        if getattr(r, "object_id", None) == VIEWPORT_ID:
            return tile_bounds([r.x, r.y, r.width, r.height])
    return None


def _feature_crop(frame_bgr, bounds):
    from src.engine.camera.dense_peak_model import feature_crop
    return feature_crop(frame_bgr, bounds)


def _evaluate(pre, a, b, bounds):
    from src.engine import burst_hits
    return burst_hits.evaluate(pre, a, b, config=burst_hits.live_config(), origin=(bounds[0], bounds[1]))


def _audio_watermark() -> float:
    try:
        from src.engine.audio.audio_peak_detector import audio_peak_detector
        return float(getattr(audio_peak_detector, "processed_through_wall_ts", 0.0) or 0.0)
    except Exception:
        return 0.0


def _audio_pending() -> bool:
    try:
        from src.engine.audio.audio_peak_detector import audio_peak_detector
        return bool(audio_peak_detector.pending_events_snapshot())
    except Exception:
        return True


def _motion_snapshot():
    """Main thread: an immutable copy of the render-motion ring (entries are never mutated, only replaced)."""
    try:
        from src.engine.render_motion import render_motion
        return list(render_motion.ring)
    except Exception:
        return None


def _motion_near(game_xy, viewport, t0, t1, ring):
    """render_motion at the hole on the main-thread snapshot (client = game + viewport offset, as _dense_observe):
    True moved, False static, None no coverage (fail closed when awarding)."""
    if game_xy is None or ring is None:
        return None
    try:
        from collections import deque
        from src.engine.render_motion import RenderMotion
        rm = RenderMotion()
        rm.ring = deque(ring)
        return rm.changed_near((float(game_xy[0]) + float(viewport[0]), float(game_xy[1]) + float(viewport[1])), t0, t1)
    except Exception:
        return None


burst_shadow = BurstShadow()
