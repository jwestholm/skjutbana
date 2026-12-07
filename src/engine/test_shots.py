"""Projected test shots for play-testing any game without a gun (automation only, default off).

A test shot draws a persistent dark projected dot (a "hole") at a game point and injects one synthetic audio
peak through the normal microphone queue (AudioPeakDetector.inject_synthetic_event).  Everything after that is
the ordinary live path: camera PRE/POST, hit pipeline, game rules.  The tool records what the engine delivered
(HitEvent via hit_input, and physical.object_result for OBJECT games) and compares it with the drawn point.

Nothing happens unless the automation API asks for it:
    send_command('testShot', {"mode": "region"})          # inside a random enabled hit region (exact shape)
    send_command('testShot', {"mode": "random"})          # anywhere inside the game viewport
    send_command('testShot', {"mode": "xy", "x": gx, "y": gy})   # game-local point
    send_command('testShot', {"mode": "xy", "x": gx, "y": gy, "darken": 0.25})  # contrast probe, not real truth
    send_command('testShot', {"mode": "region", "echo_s": 0.25})  # + a second audio peak 0.25 s later (echo)
    send_command('testShot', {"mode": "peak_only"})       # audio peak WITHOUT a hole (clap/rattle control):
                                                          # any engine award is a false award
    send_command('testShotResults', {})                   # finished records (and clears them)
    send_command('clearTestHoles', {})                    # "patch the board": remove all projected test holes
Projected dots are NOT physical holes: they test the game/engine chain end to end, not paper-hole physics.
Drawn after the colour-safe/floor step (last thing before flip); never drawn in calibration scenes.
"""
from __future__ import annotations

import json
import math
import random
import time

RADIUS = 2.4          # game px (≈ projected size of an air-rifle hole; same as the 2026-11-21 can harness)
# Measured 2026-11-25 (recorded camera): a drawn dot appears in frames RECEIVED ~140 ms after the draw.  A real
# hole appears at impact (~audio peak) and, with ~66 ms exposure->receive latency, in frames received ~+55 ms
# after the peak.  Injecting the peak 0.085 s after the draw reproduces that: every PRE frame (legacy -350 ms,
# object path last three frames before the peak) is clean, and the dot shows up like a real hole.
# (0.20 s contaminated the object path's last PRE frame; 0.035 s showed the dot only after the legacy POST frame.)
ALIGN_S = float(__import__("os").environ.get("SKJUTBANA_TEST_SHOT_ALIGN_S", "0.085"))
RESULT_WINDOW_S = 4.0


class TestShots:
    def __init__(self) -> None:
        self.holes: list[tuple[float, float]] = []      # screen xy, persistent like paper holes
        self.hole_darken: dict[int, float] = {}        # optional test-only opacity; default marks unchanged
        self._mark_masks = {}
        self.pending: dict | None = None                # requested, not yet drawn
        self.open: list[dict] = []                      # drawn, waiting for engine output
        self.done: list[dict] = []
        self.rng = random.Random(20261125)
        self.n = 0
        self._subscribed = False

    # ------------------------------------------------------------------ API
    def request(self, scene, spec: dict) -> dict:
        vp = _viewport(scene)
        if vp is None:
            raise ValueError("no game viewport in the current scene")
        darken = spec.get("darken")
        if darken is not None:
            darken = float(darken)
            if not math.isfinite(darken) or not 0.0 <= darken <= 1.0:
                raise ValueError("darken must be finite and between 0 and 1")
            game = getattr(_inner(scene), "game", None)
            if getattr(game, "shot_input_mode", None) == "SHOT_ONLY":
                raise ValueError("contrast probes are not supported by the external 3D renderer")
        mode = str(spec.get("mode", "region"))
        truth, gx, gy = None, None, None
        if mode == "xy":
            gx, gy = float(spec["x"]), float(spec["y"])
        elif mode == "region":
            truth, gx, gy = self._pick_region(scene)
            if gx is None:
                mode = "random"
        if gx is None:
            gx, gy = self.rng.uniform(0.08, 0.92) * vp[2], self.rng.uniform(0.12, 0.92) * vp[3]
        if mode == "peak_only":
            truth = "NO_HOLE"
        self._subscribe()
        self.n += 1
        self.pending = dict(n=self.n, mode=mode, truth_region=truth, game_xy=[round(gx, 2), round(gy, 2)],
                            screen_xy=[vp[0] + gx, vp[1] + gy], scene=type(_inner(scene)).__name__,
                            game=type(getattr(_inner(scene), "game", None)).__name__, requested=time.time(),
                            echo_s=float(spec["echo_s"]) if spec.get("echo_s") else None)
        if darken is not None:
            self.pending["darken"] = darken
        return dict(self.pending)

    def results(self, clear: bool = True) -> list[dict]:
        now = time.time()
        for rec in list(self.open):
            if now - rec["peak_ts"] > RESULT_WINDOW_S:
                self.open.remove(rec)
                self._close(rec)
        out = list(self.done)
        if clear:
            self.done.clear()
        return out

    def clear_holes(self) -> None:
        self.holes.clear()
        self.hole_darken.clear()

    # ------------------------------------------------------------------ render (last step before flip)
    def render(self, screen) -> None:
        now = time.time()
        echo = getattr(self, "_echo_at", None)
        if echo is not None and now >= echo:
            # a second audio peak of the same "shot" (real shots give 2-4: echo/second report, 0.06-0.4 s)
            from src.engine.audio.audio_peak_detector import audio_peak_detector
            if audio_peak_detector.inject_synthetic_event(now) is not None:
                self._echo_at = None
                print(f"[TEST-SHOT] echo peak {now:.3f}", flush=True)
        if not self.holes and self.pending is None:
            return
        import pygame
        p = self.pending
        if p is not None and "drawn" not in p:
            p["drawn"] = now                                     # dot appears with this flip
            if p.get("mode") != "peak_only":                     # control: peak without any hole
                self.holes.append(tuple(p["screen_xy"]))
                if "darken" in p:
                    self.hole_darken[len(self.holes) - 1] = p["darken"]
        if p is not None and now - p["drawn"] >= ALIGN_S:
            from src.engine.audio.audio_peak_detector import audio_peak_detector
            if audio_peak_detector.inject_synthetic_event(now) is not None:   # cooldown -> retry next frame
                self.pending = None
                p.update(peak_ts=now, align_s=round(now - p["drawn"], 3), hits=[], object_results=[])
                self.open.append(p)
                if p.get("echo_s"):
                    self._echo_at = now + float(p["echo_s"])
                keys = ("n", "mode", "game", "truth_region", "game_xy") + (("darken",) if "darken" in p else ())
                print("[TEST-SHOT] " + json.dumps({k: p[k] for k in keys}),
                      flush=True)
        for index, (x, y) in enumerate(self.holes):
            if index not in self.hole_darken:
                pygame.draw.circle(screen, (8, 8, 8), (int(round(x)), int(round(y))), int(round(RADIUS)))
            else:
                # Alpha darkens the current pixels, preserving texture. Zero is
                # a true no-change control; default solid dots keep their old path.
                radius = int(round(RADIUS))
                alpha = int(round(self.hole_darken[index] * 255))
                key = (radius, alpha)
                mask = self._mark_masks.get(key)
                if mask is None:
                    mask = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
                    pygame.draw.circle(mask, (0, 0, 0, alpha), (radius, radius), radius)
                    self._mark_masks[key] = mask
                screen.blit(mask, (int(round(x)) - radius, int(round(y)) - radius))

    # ------------------------------------------------------------------ engine output
    def _subscribe(self) -> None:
        if self._subscribed:
            return
        from src.engine.input.hit_input import hit_input
        from src.engine.events import event_bus
        hit_input.subscribe(self._on_hit)
        event_bus.subscribe(self._on_event)
        self._subscribed = True

    def _current(self):
        now = time.time()
        live = [r for r in self.open if now - r["peak_ts"] <= RESULT_WINDOW_S]
        return live[-1] if live else None

    def _on_hit(self, hit) -> None:
        rec = self._current()
        if rec is None:
            return
        sx, sy = float(hit.screen_x), float(hit.screen_y)
        rec["hits"].append(dict(source=getattr(hit, "source", None),
                                camera_xy=[round(float(getattr(hit, "camera_x", 0) or 0), 1), round(float(getattr(hit, "camera_y", 0) or 0), 1)], game_xy=[round(float(hit.game_x), 2), round(float(hit.game_y), 2)],
                                error_px=round(math.hypot(sx - rec["screen_xy"][0], sy - rec["screen_xy"][1]), 2),
                                latency_s=round(time.time() - rec["peak_ts"], 3)))

    def _on_event(self, message) -> None:
        try:
            if message.get("event") != "physical.object_result":
                return
            d = message.get("data") or {}
            if d.get("final", True) is not True:
                return
        except AttributeError:
            return
        rec = self._current()
        if rec is None:
            return
        hyp = (d.get("hypotheses") or [{}])[0] or {}
        gxy = hyp.get("game_xy")
        err = None if not gxy else round(math.hypot(gxy[0] - rec["game_xy"][0], gxy[1] - rec["game_xy"][1]), 2)
        rec["object_results"].append(dict(status=d.get("status"), reason=d.get("reason"), object=hyp.get("object_id"),
                                          decision=(d.get("object_decision") or {}).get("state"),
                                          dense="dense_shot_emitted" in d, dense_emitted=bool(d.get("dense_shot_emitted")),
                                          camera_xy=hyp.get("camera_xy"), pre_frame_ts=d.get("pre_frame_ts"),
                                          game_xy=gxy, error_px=err, latency_s=round(time.time() - rec["peak_ts"], 3)))

    def _close(self, rec: dict) -> None:
        hits = rec["hits"]
        if rec.get("mode") == "peak_only":
            # Count only what a game receives: a delivered dense viewport HitEvent, an OBJECT decision OBJECT_HIT,
            # or an ordinary HitEvent when no object query owned the shot (generic path).
            objs = rec["object_results"]
            dense = any(o.get("dense") for o in objs)
            awarded = (any(o.get("dense_emitted") for o in objs) if dense else
                       any(o.get("decision") == "OBJECT_HIT" for o in objs) if objs else bool(hits))
            rec["verdict"] = "false_award" if awarded else "correct_abstain"
        else:
            rec["verdict"] = ("no_output" if not hits and not rec["object_results"]
                              else "hit_ok" if hits and min(h["error_px"] for h in hits) <= 6.0
                              else "hit_far" if hits else "object_only")
        print("[TEST-SHOT-RESULT] " + json.dumps({k: rec[k] for k in ("n", "mode", "game", "truth_region", "game_xy",
                                                                        "drawn", "peak_ts", "verdict", "hits", "object_results")}), flush=True)
        self.done.append(rec)

    # ------------------------------------------------------------------ picking
    def _pick_region(self, scene):
        try:
            src = _inner(scene) if callable(getattr(_inner(scene), "get_hit_regions", None)) else scene
            regions = [r for r in (src.get_hit_regions() or ()) if getattr(r, "enabled", True)
                       and getattr(r, "role", "target") == "target"]
        except Exception:
            regions = []
        if not regions:
            return None, None, None
        from src.engine.game_objects.geometry import shape_contains
        for _ in range(40):
            r = self.rng.choice(regions)
            shape = (getattr(r, "metadata", None) or {}).get("v250_object_snapshot", {}).get("shape")
            for _ in range(60):
                gx = r.x + r.width * self.rng.uniform(0.15, 0.85)
                gy = r.y + r.height * self.rng.uniform(0.15, 0.85)
                if shape is None or all(shape_contains(shape, gx + dx, gy + dy)
                                        for dx, dy in ((0, 0), (3, 0), (-3, 0), (0, 3), (0, -3))):
                    return r.object_id, gx, gy
        return None, None, None


def _inner(scene):
    return getattr(scene, "inner", None) or getattr(scene, "scene", None) or scene


def _viewport(scene):
    for s in (scene, _inner(scene)):
        vp = getattr(s, "viewport", None)
        if vp is not None:
            try:
                return (float(vp.x), float(vp.y), float(vp.w), float(vp.h))
            except AttributeError:
                pass
    return None


test_shots = TestShots()
