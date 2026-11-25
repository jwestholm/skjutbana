"""Local render-motion veto for the whole-viewport dense search (2026-11-25).

ShootDontShoot (video scene) produced a far award: a projected test dot landed in a dark area and the strongest
hole-like peak was a walking person's leg.  The full render-change mask fixes this but loses recall to incomplete
history.  This keeps a small always-on ring of half-resolution grey renders (copied before test holes are drawn) and
answers one question for the winning candidate only: did the projected content change near this client point during
the shot window?  If yes, the dark change is projected motion, not a pellet hole.  No coverage -> no opinion.
"""
from __future__ import annotations

import os
import time
from collections import deque

import numpy as np

KEEP_S = 4.0
SCALE = 2           # half resolution
RADIUS = 10         # client px around the candidate
THRESHOLD = 24      # grey levels (0-255)


class RenderMotion:
    def __init__(self) -> None:
        self.ring: deque = deque()
        self.size = None

    def capture(self, surface) -> None:
        import pygame
        now = time.time()
        try:
            w, h = surface.get_size()
            small = pygame.transform.scale(surface, (w // SCALE, h // SCALE))
            arr = pygame.surfarray.pixels3d(small)
            grey = (arr[..., 0].astype(np.uint16) + 2 * arr[..., 1] + arr[..., 2]) // 4
            del arr
            grey = grey.T.astype(np.uint8)          # (h, w)
        except Exception:
            return
        if self.size != grey.shape:
            self.ring.clear()
            self.size = grey.shape
        if self.ring and np.array_equal(self.ring[-1][1], grey):
            self.ring[-1] = (self.ring[-1][0], grey, now)      # unchanged content: extend the last entry
            return
        self.ring.append((now, grey, now))
        while self.ring and self.ring[0][2] < now - KEEP_S:
            self.ring.popleft()

    def changed_near(self, client_xy, t0: float, t1: float) -> bool | None:
        """True if the render changed within RADIUS of client_xy between t0 and t1; None without coverage."""
        if not self.ring or self.ring[0][0] > t0:
            return None
        x, y = int(client_xy[0]) // SCALE, int(client_xy[1]) // SCALE
        r = RADIUS // SCALE + 1
        rows = [g for (start, g, end) in self.ring if end >= t0 and start <= t1]
        if len(rows) < 2:
            return False if rows else None
        h, w = rows[0].shape
        x0, x1, y0, y1 = max(0, x - r), min(w, x + r + 1), max(0, y - r), min(h, y + r + 1)
        if x0 >= x1 or y0 >= y1:
            return None
        patch = np.stack([g[y0:y1, x0:x1].astype(np.int16) for g in rows])
        return bool((patch.max(axis=0) - patch.min(axis=0)).max() > THRESHOLD)


render_motion = RenderMotion()


def capture(surface) -> None:
    if os.environ.get("SKJUTBANA_RENDER_MOTION", "1") == "0" or surface is None:
        return
    render_motion.capture(surface)
