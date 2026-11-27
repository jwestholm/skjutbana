"""Opt-in hit-stop with rewind (2026-11-27, Jimmy's decision after the 0/10 real Balloons round).

Animated games defeat PRE/POST hole detection: every moving edge or shine spot looks like a new hole, and a hole on
a moving object changes background between PRE and POST.  A game that sets

    hit_freeze = dict(hold_s=1.4, rewind_s=0.28)

gets, on every audio shot peak: game updates paused (game time stands still) and the picture frozen on the frame
that was rendered `rewind_s` before the shot - which is what the camera's PRE frames show (projector + camera
latency ~0.14 s, PRE frames 0.08-0.4 s before the peak).  The camera then sees the same picture before and after the
shot; only the hole differs.  After `hold_s` the game continues from its state at the shot.  Engine mechanics only:
the game sets one attribute.  The dense viewport search skips its render-motion drop for frozen shots.
"""
from __future__ import annotations

import time

import pygame

RING_S = 0.9                 # rendered history kept (s)
FOLLOWER_S = 0.15            # muzzle + impact peaks of one shot


class HitFreeze:
    def __init__(self) -> None:
        self.ring: list = []         # (render_ts, surface)
        self.until = 0.0
        self.frozen = None
        self.last_peak = 0.0
        self.freeze_peaks: list = []  # peaks covered by a freeze (for the detector)

    def config(self, game):
        cfg = getattr(game, "hit_freeze", None)
        if not cfg:
            return None
        return dict(hold_s=float(cfg.get("hold_s", 1.4)), rewind_s=float(cfg.get("rewind_s", 0.28)))

    def reset(self) -> None:
        """New game: no history, no freeze, and peaks from before the game never trigger one."""
        self.ring, self.until, self.frozen = [], 0.0, None
        self.last_peak = _last_peak_ts()

    @property
    def active(self) -> bool:
        return self.frozen is not None and time.time() < self.until

    def covers(self, peak_ts: float) -> bool:
        return any(abs(peak_ts - p) <= FOLLOWER_S + 0.05 for p in self.freeze_peaks[-20:])

    def poll(self, game) -> None:
        """Called by the game scene before the game's update: start/extend/end a freeze on new audio peaks."""
        cfg = self.config(game)
        if cfg is None:
            return
        now = time.time()
        peak = _last_peak_ts()
        if peak > self.last_peak + FOLLOWER_S:
            self.last_peak = peak
            if self.frozen is None or now >= self.until:
                frame = self._frame_at(peak - cfg["rewind_s"])
                if frame is not None:
                    self.frozen = frame
                    print(f"[HIT-FREEZE] start peak={peak:.3f} rewind_s={cfg['rewind_s']} hold_s={cfg['hold_s']} "
                          f"ring={len(self.ring)} lag_ms={(now - peak) * 1000:.0f}", flush=True)
                else:
                    print(f"[HIT-FREEZE] no frame peak={peak:.3f} ring={len(self.ring)}", flush=True)
            if self.frozen is not None:
                self.until = now + cfg["hold_s"]          # a second shot during the hold keeps the same picture
                self.freeze_peaks.append(peak)
                del self.freeze_peaks[:-50]
        elif peak > self.last_peak:
            self.last_peak = peak                          # follower peak of the same shot
            if self.frozen is not None and now < self.until:
                self.freeze_peaks.append(peak)
        if self.frozen is not None and now >= self.until:
            self.frozen = None

    def capture(self, screen, rect, game) -> None:
        """Keep the rendered game picture (only for games that opted in)."""
        if self.config(game) is None or self.active:
            return
        now = time.time()
        try:
            self.ring.append((now, screen.subsurface(rect).copy()))
        except ValueError:
            return
        while self.ring and self.ring[0][0] < now - RING_S:
            self.ring.pop(0)

    def draw(self, screen, rect) -> bool:
        if not self.active:
            return False
        screen.blit(self.frozen, rect.topleft)
        return True

    def _frame_at(self, t):
        if not self.ring:
            return None
        older = [f for f in self.ring if f[0] <= t]
        return (older[-1] if older else self.ring[0])[1]


def _last_peak_ts() -> float:
    try:
        from src.engine.audio.audio_peak_detector import audio_peak_detector
        return float(getattr(audio_peak_detector, "last_peak_ts", 0.0) or 0.0)
    except Exception:
        return 0.0


hit_freeze = HitFreeze()
