"""Skyttegraven live hole finder (auto-detect plan step 3, 2026-11-29): the NEW hole under the player's muzzle flash.

During the shot freeze the 3D picture stands still and a transparent muzzle light covers the screen, so every camera
change between the frames before the shot (PRE) and the lit frozen frames comes from that light.  Per pixel

    q = (lit - pre) / (Lfull - pre)

is the share of the possible brightening the pixel got: paper ~1 whether the scene was dark or bright there (alpha
blending brightens bright pixels less, so plain lit-pre makes sky/rim look like holes), a hole ~0. The strongest
small q-dip inside the game area must also have new change against the reference. Old-hole distance is diagnostic.
Measured offline 2026-11-29 on synthetic holes: 12/13 found, median ~3.6 game px
(/data/skjutbana/evaluation_runs/trench_flash_20261129).  Camera XY -> game XY through the live calibration.
"""
from __future__ import annotations

import math
import os
import time

import numpy as np

PRE_WINDOW = (-0.25, -0.03)          # s relative to the shot (camera read time)
LIT_WINDOW = (0.15, 1.10)            # covers the freeze + muzzle light as the camera sees it (~+0.27 s latency)
READY_AFTER_S = LIT_WINDOW[1] + 0.10
MIN_SCORE = float(os.environ.get("SKYTTEGRAV_DETECT_MIN_SCORE", "20"))
MIN_LIT_DIP = float(os.environ.get("SKYTTEGRAV_DETECT_MIN_LIT_DIP", "12"))  # camera levels (true holes 21-27, 2026-11-29)
MAX_PRE_BRIGHT = 8.0                 # camera levels: a bright dot BEFORE the shot is a scene light, not a hole
OLD_HOLE_PX = 8.0                    # diagnostic proximity only; never a veto
STATUS_BAND_Y = 45.0                 # game px: the 3D status card (drawn over the flash) sits above this
EDGE_PX = 10.0
GRID = 48                            # camera px step for the game-area mask (mapping costs ~1 ms/point)


def brightest_two_mean(images):
    """Exact top-two mean for uint8 images, without a float32 frame stack/sort."""
    top = np.maximum(images[0], images[1])
    second = np.minimum(images[0], images[1])
    for image in images[2:]:
        np.maximum(second, np.minimum(top, image), out=second)
        np.maximum(top, image, out=top)
    return (top.astype(np.float32) + second.astype(np.float32)) * 0.5


class FlashHoleFinder:
    def __init__(self, width: int, height: int):
        self.width, self.height = int(width), int(height)
        self.known: list[tuple[float, float]] = []   # diagnostic context, never a spatial veto
        self._area = None                            # (x0, y0, x1, y1, mask) on the camera frame

    def reset(self):
        self.known.clear()
        self.q_ref = None
        self._area = None                            # recalibrated at game start -> rebuild the mask

    # ------------------------------------------------------------------ geometry
    def _to_game(self, cx, cy):
        from src.engine.input.hit_regions import camera_to_game_point
        try:
            p = camera_to_game_point(float(cx), float(cy))
        except Exception:
            return None
        return None if p is None else (float(p[0]), float(p[1]))

    def _inside(self, g):
        return (g is not None and EDGE_PX < g[0] < self.width - EDGE_PX
                and STATUS_BAND_Y < g[1] < self.height - EDGE_PX)

    def prepare(self):
        """Build the game-area mask now (call in a background thread after calibration, before the first shot)."""
        from src.engine.camera.camera_manager import camera_manager
        ring = []
        for _ in range(100):                          # camera may still be starting
            ring = camera_manager.get_ring_snapshot()
            if ring:
                break
            time.sleep(0.2)
        if ring and self._area is None:
            t0 = time.monotonic()
            self._area = self._build_area(ring[-1].frame_bgr.shape)
            print(f"[SKYTTEGRAV-DETECT] game-area mask ready in {(time.monotonic() - t0) * 1000:.0f} ms "
                  f"({'ok' if self._area is not None else 'NO CALIBRATION'})", flush=True)

    def _build_area(self, shape):
        import cv2
        h, w = shape[:2]
        ys, xs = np.mgrid[0:h:GRID, 0:w:GRID]
        ok = np.array([self._inside(self._to_game(x, y)) for x, y in zip(xs.ravel(), ys.ravel())]).reshape(xs.shape)
        if not ok.any():
            return None
        rows, cols = np.where(ok)
        y0, y1 = max(0, rows.min() * GRID - 40), min(h, (rows.max() + 1) * GRID + 40)
        x0, x1 = max(0, cols.min() * GRID - 40), min(w, (cols.max() + 1) * GRID + 40)
        full = cv2.resize(ok.astype(np.uint8), (xs.shape[1] * GRID, xs.shape[0] * GRID),
                          interpolation=cv2.INTER_NEAREST)[:h, :w]
        return x0, y0, x1, y1, full[y0:y1, x0:x1] > 0

    # ------------------------------------------------------------------ detection
    def find(self, shot_mono: float, reference: bool = False) -> dict:
        """Run once the lit window has passed (time.monotonic() >= shot_mono + READY_AFTER_S).

        reference=True: a flash without a shot (game start, or after a shot that got no flash) - its q map, which
        contains every old hole on the paper, becomes the reference.  A shot's new hole is then where q dropped
        against the reference (old holes cancel), and that shot's q becomes the next reference."""
        from src.engine.camera.camera_manager import camera_manager
        return self.find_frames(camera_manager.get_ring_snapshot(), shot_mono, reference=reference)

    def find_frames(self, ring, shot_mono: float, reference: bool = False) -> dict:
        """Same calculation on supplied acquired frames; no camera access (offline replay seam)."""
        import cv2
        t_start = time.monotonic()
        frames = []
        for f in ring:
            t = (f.acquisition or {}).get("read_complete_monotonic")
            if t is not None and PRE_WINDOW[0] - 0.05 <= t - shot_mono <= LIT_WINDOW[1]:
                frames.append((float(t) - shot_mono, f.frame_bgr))
        pre_f = [g for t, g in frames if PRE_WINDOW[0] <= t <= PRE_WINDOW[1]]
        lit_f = [g for t, g in frames if LIT_WINDOW[0] <= t <= LIT_WINDOW[1]]
        info = dict(pre_frames=len(pre_f), lit_frames=len(lit_f))
        if len(pre_f) < 2 or len(lit_f) < 4:
            return dict(info, status="NO_FRAMES")
        if self._area is None:
            self._area = self._build_area(pre_f[0].shape)
        if self._area is None:
            return dict(info, status="NO_CALIBRATION")
        x0, y0, x1, y1, area = self._area
        pre = np.mean([g[y0:y1, x0:x1, 1].astype(np.float32) for g in pre_f], axis=0)
        lit = brightest_two_mean([g[y0:y1, x0:x1, 1] for g in lit_f])
        lf = cv2.dilate(cv2.GaussianBlur(lit, (0, 0), 2), np.ones((31, 31), np.uint8))
        q = (lit - pre) / np.maximum(lf - pre, 15.0)
        qs = cv2.GaussianBlur(q, (0, 0), 1.5)
        gain = cv2.GaussianBlur(lit - pre, (0, 0), 10)
        info["flash_gain"] = round(float(np.median(gain[area])), 1)
        if info["flash_gain"] < 10:                   # no muzzle light in the lit window (shot not frozen)
            return dict(info, status="NO_FLASH")
        ref, self.q_ref = getattr(self, "q_ref", None), qs
        if reference:
            self.known.clear()
            return dict(info, status="REFERENCE", ms=round((time.monotonic() - t_start) * 1000))
        dip = 100.0 * (cv2.GaussianBlur(q, (0, 0), 10) - qs)      # small dark dot in THIS flash
        if ref is not None and ref.shape == qs.shape:
            d = ref - qs                              # newly darkened since the reference: old holes cancel
            # both: a hole-like dot now AND new against the reference (a different frozen scene alone leaves
            # q differences at scene edges; an old hole alone is a dot in both flashes)
            dip = np.minimum(dip, 100.0 * (d - cv2.GaussianBlur(d, (0, 0), 10)))
            info["against"] = "reference"
        else:
            info["against"] = "none"
        dip[~(area & (gain >= 10))] = -1e9
        # a hole is DARKER than its surroundings in the lit picture; a small bright scene light (lantern, muzzle of
        # an enemy) also has low q because it barely brightens, but it stays bright -> not a hole
        lit_dip = cv2.GaussianBlur(lit, (0, 0), 10) - cv2.GaussianBlur(lit, (0, 0), 1.5)
        dip[lit_dip < MIN_LIT_DIP] = -1e9
        pre_bright = cv2.GaussianBlur(pre, (0, 0), 1.5) - cv2.GaussianBlur(pre, (0, 0), 10)
        dip[pre_bright > MAX_PRE_BRIGHT] = -1e9
        cands = []
        for _ in range(12):
            cy, cx = np.unravel_index(int(np.argmax(dip)), dip.shape)
            s = float(dip[cy, cx])
            if s < MIN_SCORE:
                break
            dip[max(0, cy - 14):cy + 15, max(0, cx - 14):cx + 15] = -1e9
            g = self._to_game(cx + x0, cy + y0)
            if not self._inside(g):
                continue
            old = any(math.hypot(g[0] - k[0], g[1] - k[1]) < OLD_HOLE_PX for k in self.known)
            cands.append(dict(x=round(g[0], 1), y=round(g[1], 1), score=round(s, 1), old=old,
                              cam=[int(cx + x0), int(cy + y0)]))
        info["candidates"] = cands[:6]
        info["ms"] = round((time.monotonic() - t_start) * 1000)
        # The reference-difference test above supplies novelty evidence. Distance
        # to an old hole cannot reject a separately measured change beside it.
        new = cands
        if not new:
            return dict(info, status="NO_HOLE")
        best = new[0]
        self.known.append((best["x"], best["y"]))
        return dict(info, status="HOLE", x=best["x"], y=best["y"], score=best["score"])
