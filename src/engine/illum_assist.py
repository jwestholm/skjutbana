"""Gentle illumination assist (SHADOW research, default off) - Jimmy 2026-11-26.

A hole is only visible where projected light is behind it (hole lab 11-22: invisible below grey ~48, SNR 11 at 128).
Instead of a white flash (avoided: discomfort / photosensitivity) two gentle patterns light the board once per shot:

* ``scan``    - one soft grey band (level LEVEL, not white) moves once from top to bottom of the game viewport
                (~1 s, no blinking: every point brightens once, smoothly).  Per camera pixel the composite is the mean
                of its two brightest frames = the board lit uniformly.
* ``circles`` - soft grey discs fade in/out once around the shot's top dense candidates (physical.candidates /
                object result) - only where we believe the hole may be.

Each measurement is compared with the previous lit reference (precision_flash.find_new_holes: relative darkening,
old holes cancel) and the strongest new dark blob is logged as ``[ILLUM-ASSIST] {json}``.  The reference is one scan
taken when a game is quiet, and is updated after every measurement (scan: whole composite; circles: inside discs).
Never alternating stripes or repeated flashes.  Shot detection is blocked while a pattern is visible (blocks()).
It never changes a game award: results are logged and kept for automation (``illumResults``).

Enable: SKJUTBANA_ILLUM_ASSIST=scan | circles.
"""
from __future__ import annotations

import json
import math
import os
import threading
import time

import numpy as np

LEVEL = int(os.environ.get("SKJUTBANA_ILLUM_LEVEL", "150"))   # grey, not white
SCAN_BAND = 0.40          # band height as a fraction of the viewport height
SCAN_SOFT = 0.15          # soft ramp at each band edge (fraction of the band)
SCAN_S = 1.5              # top -> bottom (slow, gentle)
SELECT_MARGIN = 0.06      # viewport heights kept clear of the band's soft edge when selecting lit frames
CIRCLE_R = 26.0           # game px
CIRCLE_FADE_S, CIRCLE_HOLD_S = 0.15, 0.45
LATENCY_S = 0.14          # a drawn change appears in frames received ~140 ms later
SETTLE_AFTER_PEAK_S = 0.8
QUIET_FOR_REFERENCE_S = 2.0
RECOVERY_S = 0.4
TOP_K = 3
# Minimum blob mass (sum of relative darkening).  2026-11-26 live run scan2: projected test holes 3.7-9.7 (p10-p90),
# residue at earlier holes after a reference update <= 0.7 (area 2-6 px) -> 15/20 audio-only controls "found" a hole
# without it.  Chosen on scan2, validated on later runs.  Real pellet holes still need physical validation.
MIN_MASS = float(os.environ.get("SKJUTBANA_ILLUM_MIN_MASS", "1.5"))
MAX_NOISE_MAD = 0.03        # lit/ref relative noise; ~0.007 normal, 0.07 = reference of different content -> invalid
MIN_LIT_FRAMES = 3          # a pass with fewer fully lit frames for some pixel is not a valid measurement


def _game(scene):
    try:
        from src.engine.test_shots import _inner
        return getattr(_inner(scene), "game", None) if scene is not None else None
    except Exception:
        return None


def mode(scene=None) -> str | None:
    """A game may opt in with attribute `illum_assist = "scan" | "circles" | "off"` (wins over the env)."""
    g = getattr(_game(scene), "illum_assist", None)
    if isinstance(g, str) and g.strip().lower() in ("scan", "circles", "off"):
        m = g.strip().lower()
        return None if m == "off" else m
    m = os.environ.get("SKJUTBANA_ILLUM_ASSIST", "").strip().lower()
    return m if m in ("scan", "circles") else None


class IllumAssist:
    def __init__(self) -> None:
        self.state = "idle"               # idle | pass | processing
        self.ref = None                   # float32 composite (camera crop)
        self.ref_crop = None
        self.ref_checked = False
        self.pass_info: dict | None = None
        self.frames: list = []
        self.t0 = 0.0
        self.t_end = 0.0
        self.pending: list[dict] = []     # shots waiting for a measurement
        self.candidates: dict = {}        # peak_ts -> camera xy list
        self.results: list[dict] = []
        self.last_peak = 0.0
        self.seq = 0                      # number of results recorded so far (results_since)
        self.gen = 0                      # bumped by reset(); a pass of an older generation is discarded
        self.quick_ref = False
        self._scene = None
        self._subscribed = False
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ gating
    def blocks(self, peak_ts: float) -> bool:
        if self.state == "pass":
            return peak_ts >= self.t0 - 0.3
        return self.t_end > 0 and self.t0 - 0.3 <= peak_ts <= self.t_end + RECOVERY_S

    # ------------------------------------------------------------------ events
    def _subscribe(self) -> None:
        if self._subscribed:
            return
        try:
            from src.engine.events import event_bus
            event_bus.subscribe(self._on_event)
            self._subscribed = True
        except Exception:
            pass

    def _on_event(self, message) -> None:
        try:
            ev, d = message.get("event"), message.get("data") or {}
        except AttributeError:
            return
        pts = []
        if ev == "physical.candidates":
            pts = [c.get("camera_xy") for c in d.get("candidates") or []]
        elif ev == "physical.object_result" and d.get("final", True):
            zc = (d.get("zone_candidates") or {}).get("candidates") or []
            pts = [c.get("camera_xy") for c in zc] or [[p.get("cx"), p.get("cy")] for p in d.get("dense_peaks") or []]
        else:
            return
        pts = [p for p in pts if p and p[0] is not None][:TOP_K]
        peak = d.get("peak_ts")
        if pts and peak:
            with self._lock:
                self.candidates.setdefault(round(float(peak), 3), pts)

    # ------------------------------------------------------------------ main-thread driver (last step before flip)
    def results_since(self, seq: int) -> tuple[int, list[dict]]:
        """For games (main thread): results recorded after sequence number `seq` -> (new seq, results)."""
        with self._lock:
            n, k = self.seq, min(max(0, self.seq - seq), len(self.results))
            return n, [dict(r) for r in self.results[len(self.results) - k:]]

    def reset(self, quick: bool = False) -> None:
        """Forget the reference (a game moved its board / started a new leg): next pass is a fresh reference."""
        # also while a pass is running: that pass belongs to the old board and is discarded (generation check)
        # quick=True: a game moved its own static board between darts (no hands on the paper) - one reference pass,
        # no null-control pass.  The game still needs both witnesses to agree for an automatic score.
        self.quick_ref = bool(quick)
        self.gen += 1
        self.ref, self.ref_crop, self.ref_checked = None, None, False
        self.pending.clear()
        if self.state == "pass":
            self.state, self.frames = "idle", []
        _GY.clear()          # camera->game maps are rebuilt from the current calibration

    def render(self, screen, scene=None) -> None:
        m = mode(scene)
        if m is None or screen is None:
            if m is None and self.state == "idle":
                self.ref, self.ref_crop, self.ref_checked = None, None, False
            return
        self._subscribe()
        self._scene = scene
        vp = _viewport(scene)
        if vp is None:
            if self.state == "idle":
                self.ref, self.ref_crop, self.ref_checked = None, None, False  # menu: next game starts with a fresh reference
            return
        now = time.time()
        peak = _last_peak_ts()
        if peak > self.last_peak:
            self.last_peak = peak
            if self.ref is not None and self.ref_checked and not self.blocks(peak):
                self.pending.append(dict(peak_ts=peak))
        if self.state == "idle":
            self._maybe_start(m, vp, now)
        if self.state == "pass":
            self._draw(screen, vp, now)
            self._collect(now)

    def _maybe_start(self, m, vp, now) -> None:
        from src.engine.board_audit import _unresolved_shot, board_audit
        if board_audit.state != "idle" or _unresolved_shot():
            return
        if self.ref is None or not self.ref_checked:
            if now - self.last_peak >= QUIET_FOR_REFERENCE_S:
                # reference, then a control scan with no shot (must find nothing; it becomes the reference)
                kind = "reference" if self.ref is None else "reference_check"
                self._start(dict(kind=kind, mode="scan", vp=vp), now)
            return
        settle = getattr(_game(self._scene), "illum_settle_s", None) or SETTLE_AFTER_PEAK_S
        if not self.pending or now - self.pending[0]["peak_ts"] < settle:
            return
        shot = self.pending.pop(0)
        self.pending.clear()                                       # one measurement per burst
        info = dict(kind="measure", mode=m, vp=vp, peak_ts=shot["peak_ts"])
        if m == "circles":
            with self._lock:
                key = min(self.candidates, key=lambda k: abs(k - shot["peak_ts"]), default=None)
                pts = self.candidates.get(key) if key is not None and abs(key - shot["peak_ts"]) < 0.5 else None
                self.candidates = {k: v for k, v in self.candidates.items() if k > now - 10}
            discs = []
            for cx, cy in pts or []:
                g = _camera_to_game(cx, cy)
                if g is not None:
                    discs.append((vp[0] + g[0], vp[1] + g[1]))
            if not discs:
                self._record(dict(info, vp=None, holes=[], reason="no_candidates"))
                return
            info["discs"] = discs
        self._start(info, now)

    def _start(self, info, now) -> None:
        # A game may restrict the sweep to its play area (game-local x, y, w, h) and give the band content: a surface of
        # exactly that size (per-pixel alpha; only fully opaque pixels are measured).  It must be identical every pass.
        g = _game(self._scene)
        rect = getattr(g, "illum_assist_rect", None)
        if rect is not None and info["mode"] == "scan":
            info["rect"] = tuple(float(v) for v in rect)
            surf = getattr(g, "illum_assist_surface", None)
            if surf is not None:
                try:
                    import pygame
                    info["surface"] = surf
                    info["alpha"] = pygame.surfarray.array_alpha(surf).T.copy()     # (h, w)
                except Exception:
                    info.pop("surface", None)
        info["gen"] = self.gen
        self.pass_info, self.frames, self.t0, self.state = info, [], now, "pass"
        info["t0"] = now
        focus = getattr(g, "illum_focus", None)
        if focus is not None and info["mode"] == "scan" and info.get("rect") is not None:
            # ring sweep: lit from the focus point outward (game x, y, px per unit x, px per unit y, max radius units)
            info["focus"] = tuple(float(v) for v in focus)
        scan_s = getattr(g, "illum_scan_s", None)          # a game may sweep slower (more lit frames per pixel)
        info["scan_s"] = float(scan_s) if scan_s else SCAN_S
        info["duration"] = info["scan_s"] + 0.1 if info["mode"] == "scan" else 2 * CIRCLE_FADE_S + CIRCLE_HOLD_S

    # ------------------------------------------------------------------ drawing
    def _draw(self, screen, vp, now) -> None:
        import pygame
        t = now - self.t0
        info = self.pass_info
        ox, oy, w, h = vp
        if info["mode"] == "scan" and info.get("focus") is not None and info.get("surface") is not None:
            return self._draw_ring(screen, info, ox, oy, t)
        if info["mode"] == "scan":
            rx, ry, rw, rh = info.get("rect") or (0.0, 0.0, w, h)
            top, left = oy + ry, int(round(ox + rx))
            surf = info.get("surface")
            band = SCAN_BAND * rh
            centre = top - band / 2 + (rh + band) * min(1.0, t / info.get("scan_s", SCAN_S))
            soft = SCAN_SOFT * band
            y0, y1 = int(max(top, centre - band / 2)), int(min(top + rh, centre + band / 2))
            for y in range(y0, y1):
                d = band / 2 - abs(y + 0.5 - centre)           # distance inside the band edge
                a = 1.0 if d >= soft else max(0.0, d / soft)
                a = a * a * (3 - 2 * a)                          # smoothstep
                if a <= 0:
                    continue
                if surf is not None:
                    sy = int(round(y - top))
                    if not 0 <= sy < surf.get_height():
                        continue
                    row = surf.subsurface((0, sy, surf.get_width(), 1))
                    if a < 0.999:
                        row = row.copy()
                        row.set_alpha(int(255 * a))
                    screen.blit(row, (left, y))
                    continue
                lv = int(LEVEL * a)
                if a >= 0.999:
                    pygame.draw.line(screen, (lv, lv, lv), (left, y), (left + int(rw) - 1, y))
                else:
                    # soft edge: blend toward the band level over the current content
                    s = _row_surface(int(rw))
                    s.set_alpha(int(255 * a))
                    screen.blit(s, (left, y))
        else:
            f, hold = CIRCLE_FADE_S, CIRCLE_HOLD_S
            env = min(1.0, t / f) if t < f else (1.0 if t < f + hold else max(0.0, 1 - (t - f - hold) / f))
            if env <= 0:
                return
            disc = _disc_surface()
            disc.set_alpha(int(255 * env))
            r = disc.get_width() // 2
            for x, y in info["discs"]:
                screen.blit(disc, (int(x) - r, int(y) - r))

    def _draw_ring(self, screen, info, ox, oy, t) -> None:
        """Expanding ring of the game's lit surface around the focus point (soft edges, no flashing)."""
        import pygame
        rx, ry, rw, rh = info["rect"]
        surf = info["surface"]
        if info.get("_dist") is None:
            fx, fy, sx, sy, rmax = info["focus"]
            yy, xx = np.mgrid[0:surf.get_height(), 0:surf.get_width()].astype(np.float32)
            info["_dist"] = np.hypot((xx + rx - fx) / sx, (yy + ry - fy) / sy)       # (h, w) in focus units
            info["_alpha"] = info["alpha"].astype(np.float32) if info.get("alpha") is not None else None
        d = info["_dist"]
        rmax = info["focus"][4]
        band = SCAN_BAND * rmax
        c = -band / 2 + (rmax + band) * min(1.0, t / info.get("scan_s", SCAN_S))
        soft = SCAN_SOFT * band
        inside = band / 2 - np.abs(d - c)
        a = np.clip(inside / soft, 0.0, 1.0)
        a = a * a * (3 - 2 * a)
        if not (a > 0).any():
            return
        out = surf.copy()
        al = pygame.surfarray.pixels_alpha(out)
        base = info["_alpha"] if info["_alpha"] is not None else 255.0
        al[...] = (a * base).T.astype(np.uint8)
        del al
        screen.blit(out, (int(round(ox + rx)), int(round(oy + ry))))

    # ------------------------------------------------------------------ frames
    def _collect(self, now) -> None:
        info = self.pass_info
        try:
            from src.engine.camera.camera_manager import camera_manager
            ring = camera_manager.get_ring_snapshot()
        except Exception:
            ring = []
        lo, hi = self.t0 + LATENCY_S - 0.05, self.t0 + info["duration"] + LATENCY_S + 0.12
        have = {id(f) for f in self.frames}
        for f in ring:
            if lo <= f.timestamp <= hi and id(f) not in have:
                self.frames.append(f)
                have.add(id(f))
        if now > hi + 0.05:
            frames, self.frames = self.frames, []
            self.state, self.t_end = "processing", now
            threading.Thread(target=self._process, args=(info, frames), daemon=True, name="illum-assist").start()

    def _process(self, info, frames) -> None:
        t = time.perf_counter()
        out = dict(info)
        out.pop("vp", None)
        out.pop("surface", None)
        out.pop("alpha", None)
        out.pop("_dist", None)
        out.pop("_alpha", None)
        try:
            crop = self.ref_crop or _viewport_crop(info["vp"], frames[0].frame_bgr.shape if frames else None)
            if crop is None or len(frames) < 3:
                raise RuntimeError(f"no crop or too few frames ({len(frames)})")
            x0, y0, x1, y1 = crop
            if info.get("gen", self.gen) != self.gen:
                raise RuntimeError("discarded: reset during the pass")
            comp, n_used = _composite(info, frames, crop)
            out["frames"] = len(frames)
            out["min_lit_frames"] = n_used
            if info["kind"] == "reference":
                self.ref, self.ref_crop = comp, crop
                if getattr(self, "quick_ref", False) and n_used >= MIN_LIT_FRAMES:
                    self.ref_checked = True
                    out["quick"] = True
                out["holes"] = []
                _save(comp, "reference")
            else:
                from src.engine.precision_flash import FlashConfig, find_new_holes
                lit = ((comp > 0) & (self.ref > 25)).astype(np.uint8)     # lit in this pass (0 = never fully lit) and in the reference
                mask = None
                if info["mode"] == "circles":
                    mask = np.zeros(comp.shape, np.uint8)
                    for x, y in info["discs"]:
                        g = (x - info["vp"][0], y - info["vp"][1])
                        c = _game_to_camera(*g)
                        if c is not None:
                            r = _camera_radius(g, CIRCLE_R * 0.6)
                            import cv2
                            cv2.circle(mask, (int(round(c[0] - x0)), int(round(c[1] - y0))), int(r), 1, -1)
                scope = lit if mask is None else (lit & mask)
                holes, diag = find_new_holes(self.ref, comp, FlashConfig(), max_holes=8, valid_mask=scope)
                if os.environ.get("SKJUTBANA_ILLUM_SAVE_DIR"):          # diagnostics only
                    _save(comp, info["kind"])
                    _save(self.ref, info["kind"] + "_ref")
                    _save(np.where(scope > 0, 128 + 400 * (1 - comp / np.maximum(self.ref, 1)), 0), info["kind"] + "_dark")
                out["weak_blobs"] = sum(1 for hh in holes if hh["mass"] < MIN_MASS)
                holes = [hh for hh in holes if hh["mass"] >= MIN_MASS]
                out["n_holes"] = len(holes)                      # complete count (the list below is capped)
                out["valid"] = bool(n_used >= MIN_LIT_FRAMES and diag.get("noise_mad", 0) <= MAX_NOISE_MAD)
                holes = holes[:3]
                for hh in holes:
                    cx, cy = hh["x"] + x0, hh["y"] + y0
                    g = _camera_to_game(cx, cy)
                    hh.update(camera_xy=[round(cx, 2), round(cy, 2)],
                              game_xy=None if g is None else [round(g[0], 2), round(g[1], 2)])
                out.update(holes=[{k: (round(v, 3) if isinstance(v, float) else v) for k, v in hh.items()} for hh in holes],
                           threshold=round(diag.get("threshold", 0), 4), noise_mad=round(diag.get("noise_mad", 0), 4))
                if info["kind"] == "reference_check":
                    # the null control (no shot) must find nothing with enough light, otherwise check again
                    self.ref_checked = bool(out["valid"] and not out["n_holes"])
                upd = lit if mask is None else (lit & mask)
                self.ref = np.where(upd > 0, comp, self.ref).astype(np.float32)
        except Exception as exc:
            out["error"] = f"{type(exc).__name__}: {exc}"
        out["ms"] = round((time.perf_counter() - t) * 1000, 1)
        self._record(out)
        self.state = "idle"

    def _record(self, out) -> None:
        out = {k: v for k, v in out.items() if k != "vp"}
        out["ts"] = round(time.time(), 3)
        with self._lock:
            self.results.append(out)
            del self.results[:-500]
            self.seq += 1
        import sys as _sys
        _sys.stdout.write("[ILLUM-ASSIST] " + json.dumps(out) + "\n")     # one write: lines from threads never interleave
        _sys.stdout.flush()


_GY: dict = {}


def _game_y_map(crop):
    """Game y for every camera pixel of the crop (coarse grid through the live mapping, bilinear upsampling)."""
    import cv2
    key = (crop, id(_game_y_map))
    if key in _GY:
        return _GY[key]
    x0, y0, x1, y1 = crop
    step = 24
    xs, ys = np.arange(x0, x1 + step, step), np.arange(y0, y1 + step, step)
    grid = np.full((len(ys), len(xs)), np.nan, np.float32)
    for j, cy in enumerate(ys):
        for i, cx in enumerate(xs):
            g = _camera_to_game(cx, cy)
            if g is not None:
                grid[j, i] = g[1]
    if np.isnan(grid).all():
        raise RuntimeError("no camera->game mapping")
    grid = np.where(np.isnan(grid), np.nanmedian(grid), grid)
    full = cv2.resize(grid, (len(xs) * step, len(ys) * step), interpolation=cv2.INTER_LINEAR)
    out = full[:y1 - y0, :x1 - x0]
    for k in [k for k in _GY if k[0] != crop and k != ("x", crop)]:
        _GY.pop(k, None)
    _GY[key] = out
    return out


def _game_x_map(crop):
    """Game x for every camera pixel of the crop (same scheme as _game_y_map)."""
    import cv2
    key = ("x", crop)
    if key in _GY:
        return _GY[key]
    x0, y0, x1, y1 = crop
    step = 24
    xs, ys = np.arange(x0, x1 + step, step), np.arange(y0, y1 + step, step)
    grid = np.full((len(ys), len(xs)), np.nan, np.float32)
    for j, cy in enumerate(ys):
        for i, cx in enumerate(xs):
            g = _camera_to_game(cx, cy)
            if g is not None:
                grid[j, i] = g[0]
    if np.isnan(grid).all():
        raise RuntimeError("no camera->game mapping")
    grid = np.where(np.isnan(grid), np.nanmedian(grid), grid)
    out = cv2.resize(grid, (len(xs) * step, len(ys) * step), interpolation=cv2.INTER_LINEAR)[:y1 - y0, :x1 - x0]
    _GY[key] = out
    return out


def _composite(info, frames, crop):
    """Mean of the frames in which the pattern was FULLY drawn at each pixel (selected by render time), so game
    content - often brighter than the pattern - never enters the lit image.  Pixels never fully lit are 0 (invalid
    for find_new_holes).  Returns (composite, minimum lit-frame count over the lit area)."""
    x0, y0, x1, y1 = crop
    t0 = info["t0"]
    stack = np.stack([f.frame_bgr[y0:y1, x0:x1, 1] for f in frames]).astype(np.float32)
    rt = np.array([f.timestamp - LATENCY_S for f in frames]) - t0          # render time of each frame
    if info["mode"] == "scan":
        rx, ry, rw, rh = info.get("rect") or (0.0, 0.0, info["vp"][2], info["vp"][3])
        band = SCAN_BAND * rh
        flat_half = band / 2 - SCAN_SOFT * band - SELECT_MARGIN * rh
        scan_s = info.get("scan_s", SCAN_S)
        centre = ry - band / 2 + (rh + band) * np.clip(rt / scan_s, 0, 1)   # game y of the band centre
        gy = _game_y_map(crop)
        region = None
        if info.get("rect") is not None:
            gx = _game_x_map(crop)
            ix, iy = np.floor(gx - rx).astype(np.int32), np.floor(gy - ry).astype(np.int32)
            region = (ix >= 1) & (iy >= 1) & (ix < int(rw) - 1) & (iy < int(rh) - 1)
            alpha = info.get("alpha")
            if alpha is not None:
                ok = np.zeros(gy.shape, bool)
                ok[region] = alpha[iy[region], ix[region]] >= 250
                # erode by ~2 game px so a blended rim never counts as lit
                import cv2
                region = cv2.erode(ok.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        acc = np.zeros(gy.shape, np.float32)
        cnt = np.zeros(gy.shape, np.float32)
        coord = gy
        if info.get("focus") is not None:
            fx, fy, sx, sy, rmax = info["focus"]
            gx2 = _game_x_map(crop)
            coord = np.hypot((gx2 - fx) / sx, (gy - fy) / sy)                # distance from the focus, units
            band = SCAN_BAND * rmax
            flat_half = band / 2 - SCAN_SOFT * band - SELECT_MARGIN * rmax
            centre = -band / 2 + (rmax + band) * np.clip(rt / scan_s, 0, 1)
        for k in range(len(frames)):
            if rt[k] < 0 or rt[k] > scan_s:
                continue
            sel = np.abs(coord - centre[k]) <= flat_half
            if region is not None:
                sel &= region
            acc[sel] += stack[k][sel]
            cnt[sel] += 1
        comp = np.where(cnt > 0, acc / np.maximum(cnt, 1), 0).astype(np.float32)
        lit = cnt[cnt > 0]
        return comp, int(np.percentile(lit, 1)) if lit.size else 0
    f, hold = CIRCLE_FADE_S, CIRCLE_HOLD_S
    keep = (rt >= f + 0.03) & (rt <= f + hold - 0.03)
    if keep.sum() < 2:
        raise RuntimeError(f"only {int(keep.sum())} fully lit frames")
    return stack[keep].mean(axis=0), int(keep.sum())


_ROW: dict = {}


def _row_surface(w):
    import pygame
    if w not in _ROW:
        s = pygame.Surface((w, 1))
        s.fill((LEVEL, LEVEL, LEVEL))
        _ROW[w] = s
    return _ROW[w]


def _viewport(scene):
    try:
        from src.engine.test_shots import _inner, _viewport as tv
        inner = _inner(scene)
        if getattr(inner, "game", None) is None:
            return None
        from src.engine.settings import load_viewport_rect
        vx, vy, vw, vh = [float(v) for v in load_viewport_rect()]
        vp = (vx, vy, vw, vh)
        return vp if tv(scene) is not None else None
    except Exception:
        return None


def _viewport_crop(vp, shape):
    if vp is None or shape is None:
        return None
    pts = [_game_to_camera(x, y) for x, y in ((0, 0), (vp[2], 0), (0, vp[3]), (vp[2], vp[3]))]
    if any(p is None for p in pts):
        return None
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    h, w = shape[:2]
    return (max(0, int(min(xs)) - 12), max(0, int(min(ys)) - 12), min(w, int(max(xs)) + 13), min(h, int(max(ys)) + 13))


def _camera_radius(g, r_game):
    a, b = _game_to_camera(*g), _game_to_camera(g[0] + r_game, g[1])
    return 10.0 if a is None or b is None else max(4.0, math.hypot(b[0] - a[0], b[1] - a[1]))


def _game_to_camera(x, y):
    try:
        from src.engine.input.hit_regions import game_to_camera_point
        p = game_to_camera_point(float(x), float(y))
        return None if p is None else (float(p[0]), float(p[1]))
    except Exception:
        return None


def _camera_to_game(x, y):
    try:
        from src.engine.input.hit_regions import camera_to_game_point
        p = camera_to_game_point(float(x), float(y))
        return None if p is None else (float(p[0]), float(p[1]))
    except Exception:
        return None


def _last_peak_ts() -> float:
    try:
        from src.engine.audio.audio_peak_detector import audio_peak_detector
        return float(getattr(audio_peak_detector, "last_peak_ts", 0.0) or 0.0)
    except Exception:
        return 0.0


_DISC = {}


def _disc_surface():
    """Soft grey disc (radius CIRCLE_R game px ~ client px), flat core, smooth edge."""
    import pygame
    r = int(CIRCLE_R)
    if r not in _DISC:
        size = 2 * r + 1
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
        d = np.hypot(xx, yy) / r
        a = np.clip((1.0 - d) / 0.3, 0, 1)
        a = a * a * (3 - 2 * a)
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        px = pygame.surfarray.pixels3d(surf)
        px[...] = LEVEL
        del px
        al = pygame.surfarray.pixels_alpha(surf)
        al[...] = (255 * a).T.astype(np.uint8)
        del al
        _DISC[r] = surf
    return _DISC[r].copy()


def _save(comp, label) -> None:
    root = os.environ.get("SKJUTBANA_ILLUM_SAVE_DIR")
    if not root:
        return
    try:
        import cv2
        os.makedirs(root, exist_ok=True)
        cv2.imwrite(os.path.join(root, f"{time.strftime('%H%M%S')}_{label}.png"), np.clip(comp, 0, 255).astype(np.uint8))
    except Exception:
        pass


illum_assist = IllumAssist()
