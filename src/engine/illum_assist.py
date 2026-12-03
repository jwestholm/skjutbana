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
DECISION_WAIT_S = 4.0     # max wait for a game's illum_wants_measure decision
REF_RETRY_S = 1.0         # pause after a failed reference pass
REF_RETRY_NO_FRAMES_S = 10.0
DECIDED_R = 14.0          # camera px: a scan hole this close to a hole decided without a pass is that hole
TOP_K = 3
# Minimum blob mass (sum of relative darkening).  2026-11-26 live run scan2: projected test holes 3.7-9.7 (p10-p90),
# residue at earlier holes after a reference update <= 0.7 (area 2-6 px) -> 15/20 audio-only controls "found" a hole
# without it.  Chosen on scan2, validated on later runs.  Real pellet holes still need physical validation.
MIN_MASS = float(os.environ.get("SKJUTBANA_ILLUM_MIN_MASS", "1.5"))
MAX_NOISE_MAD = 0.03        # lit/ref relative noise; ~0.007 normal, 0.07 = reference of different content -> invalid
OBJECT_SETTLE_S = 1.3      # objects mode: light only after the dense decision window (POST up to 1.2 s)
OBJECT_MARGIN = 3          # game px lit around each object outline (holes on the edge stay measurable)
# Band progression (scan): at most one normal step per draw, so a stalled main loop pauses the band instead of
# skipping rows (live 2026-12-03: every UNKNOWN came from a 280-700 ms stall during the sweep). The pass then lasts
# longer by the stall, bounded; coverage (MIN_LIT_FRAMES per pixel) still decides validity.
MAX_DRAW_STEP_S = 0.05
COVER_MARGIN = 4.0           # game px: the scan's coverage domain is the viewport minus this edge
MAX_SCAN_EXTEND_S = 1.5
MIN_LIT_FRAMES = 3          # a pass with fewer fully lit frames for some pixel is not a valid measurement


def _game(scene):
    try:
        from src.engine.test_shots import _inner
        return getattr(_inner(scene), "game", None) if scene is not None else None
    except Exception:
        return None


def object_light_settings() -> dict:
    """content/settings.json "object_light": {"enabled": bool, "precision": [levels], "authority": "shadow"}.
    Engine-wide (Jimmy 2026-11-27): the precision level of a game decides, the game does nothing."""
    try:
        from src.engine.settings import _load_settings_dict
        d = dict(_load_settings_dict().get("object_light") or {})
    except Exception:
        d = {}
    env = os.environ.get("SKJUTBANA_OBJECT_LIGHT")
    if env is not None:
        d["enabled"] = env.strip() not in ("0", "off", "")
    d.setdefault("enabled", False)
    d.setdefault("precision", ["OBJECT", "ZONE"])
    d.setdefault("authority", "shadow")
    return d


def mode(scene=None) -> str | None:
    """A game may opt in with attribute `illum_assist = "scan" | "circles" | "off"` (wins over everything).
    Otherwise the engine setting object_light lights the shot objects for the configured precision levels."""
    game = _game(scene)
    g = getattr(game, "illum_assist", None)
    if isinstance(g, str) and g.strip().lower() in ("scan", "circles", "objects", "off"):
        m = g.strip().lower()
        return None if m == "off" else m
    m = os.environ.get("SKJUTBANA_ILLUM_ASSIST", "").strip().lower()
    if m in ("scan", "circles", "objects"):
        return m
    if game is not None:
        ol = object_light_settings()
        level = str(getattr(game, "hit_precision", None) or "OBJECT").upper()
        if ol["enabled"] and level in [str(x).upper() for x in ol["precision"]]:
            return "objects"
    return None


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
        self.objects: dict = {}           # peak_ts -> {shapes, status, object_id} from physical.object_result
        self.decided_holes: list = []     # camera xy of holes a game decided without a pass (not in the reference yet)
        self.results: list[dict] = []
        self.last_peak = 0.0
        self.seq = 0                      # number of results recorded so far (results_since)
        self.gen = 0                      # bumped by reset(); a pass of an older generation is discarded
        self.quick_ref = False
        self._scene = None
        self._subscribed = False
        self._lock = threading.RLock()   # reset() and result commits share it (generation-checked)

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
        if ev == "physical.object_result" and peak and not d.get("paired_follower_of"):
            hyp = (d.get("hypotheses") or [{}])[0] or {}
            shapes = []
            for o in d.get("per_object") or []:
                oid = o.get("object_id")
                if not oid or oid == "__dense_shot_viewport__" or not o.get("game_aabb"):
                    continue
                shapes.append(dict(object_id=oid, aabb=list(o["game_aabb"]), shape=o.get("shape")))
            with self._lock:
                self.objects[round(float(peak), 3)] = dict(shapes=shapes, status=d.get("status"),
                                                            object_id=d.get("object_id"), shot_id=d.get("shot_id"),
                                                            hole=hyp.get("camera_xy") if d.get("status") == "PHYSICAL_HIT" else None)

    # ------------------------------------------------------------------ main-thread driver (last step before flip)
    def results_since(self, seq: int) -> tuple[int, list[dict]]:
        """For games (main thread): results recorded after sequence number `seq` -> (new seq, results)."""
        with self._lock:
            n, k = self.seq, min(max(0, self.seq - seq), len(self.results))
            return n, [dict(r) for r in self.results[len(self.results) - k:]]

    def working_on(self, peak_ts: float, tol: float = 0.5) -> bool:
        """True while a shot at peak_ts is still queued, being swept or being analysed (games keep waiting)."""
        with self._lock:
            if any(abs(p["peak_ts"] - peak_ts) <= tol for p in self.pending):
                return True
            info = getattr(self, "pass_info", None) or {}
            return self.state != "idle" and info.get("peak_ts") is not None and abs(info["peak_ts"] - peak_ts) <= tol

    def _check_gen(self, info) -> None:
        if info.get("gen", self.gen) != self.gen:
            raise RuntimeError("discarded: reset during processing")

    def reset(self, quick: bool = False) -> None:
        """Forget the reference (a game moved its board / started a new leg): next pass is a fresh reference."""
        # also while a pass is running: that pass belongs to the old board and is discarded (generation check)
        # quick=True: a game moved its own static board between darts (no hands on the paper) - one reference pass,
        # no null-control pass.  The game still needs both witnesses to agree for an automatic score.
        with self._lock:
            self.quick_ref = bool(quick)
            self.gen += 1
            self.ref, self.ref_crop, self.ref_checked = None, None, False
            self.pending.clear()
            self.decided_holes = []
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
        if self.state == "idle" and getattr(self, "_fresh_ref_needed", None) == self.gen:
            # A shot whose measurement was invalid left a hole the reference does not contain: a later pass would
            # report it as new for the NEXT shot (live 2026-12-03, hall). Fresh reference + null control first;
            # games wait for ref/ref_checked before SKJUT!, and peaks are not measured until then.
            self._fresh_ref_needed = None
            print("[ILLUM-ASSIST] fresh reference after an invalid measurement", flush=True)
            self.reset(quick=False)
        if self.state == "idle":
            self._maybe_start(m, vp, now)
        if self.state == "pass":
            self._draw(screen, vp, now)
            self._collect(now)

    def _maybe_start(self, m, vp, now) -> None:
        from src.engine.board_audit import _unresolved_shot, board_audit
        busy = _unresolved_shot()
        # A game whose shots are decided only by the object path (and this scan) may let the sweep start while
        # the legacy scanner still tracks for up to 2 s (PANG 2026-12-03: the band always started 2.0 s late).
        if busy == "unresolved_scanner_event" and getattr(_game(self._scene), "illum_ignore_scanner_events", False):
            busy = None
        if board_audit.state != "idle" or busy:
            return
        if self.ref is None or not self.ref_checked:
            if now < getattr(self, "_ref_retry_at", 0.0):
                return                                           # no back-to-back bands after a failed pass
            if now - self.last_peak >= QUIET_FOR_REFERENCE_S:
                # reference, then a control scan with no shot (must find nothing; it becomes the reference)
                kind = "reference" if self.ref is None else "reference_check"
                self._start(dict(kind=kind, mode="scan", vp=vp), now)
            return
        settle = getattr(_game(self._scene), "illum_settle_s", None) or (OBJECT_SETTLE_S if m == "objects" else SETTLE_AFTER_PEAK_S)
        if not self.pending or now - self.pending[0]["peak_ts"] < settle:
            return
        # Optional game hook: a shot the game already decided needs no pass (the band only shows when it
        # decides something). None = not decided yet: wait, bounded. The opaque band makes the lit
        # composite independent of game content, so a skipped pass leaves the reference valid; the skipped
        # shot's hole (object-path position) is remembered and dropped from later passes until a full pass
        # has put it into the reference.
        wants = getattr(_game(self._scene), "illum_wants_measure", None)
        if callable(wants):
            try:
                want = wants(self.pending[0]["peak_ts"])
            except Exception:
                want = True
            if want is None and now - self.pending[0]["peak_ts"] < DECISION_WAIT_S:
                return
            if want is False:
                with self._lock:
                    # Its hole is not in the reference: later passes must not report it as new (and, with
                    # several skipped shots, must not push the real new hole out of the capped list).
                    peak = self.pending[0]["peak_ts"]
                    hole = None
                    for p in self.pending:                       # every peak of the burst (echo peaks too)
                        key = min(self.objects, key=lambda k: abs(k - p["peak_ts"]), default=None)
                        h = (self.objects.get(key) or {}).get("hole") if key is not None and abs(key - p["peak_ts"]) < 0.5 else None
                        if h and (float(h[0]), float(h[1])) not in self.decided_holes:
                            self.decided_holes.append((float(h[0]), float(h[1])))
                            hole = hole or h
                    self.results.append(dict(kind="skipped", mode=m, peak_ts=peak, ts=now, hole=hole))
                    del self.results[:-500]
                    self.seq += 1
                self.pending.clear()
                return
        shot = self.pending.pop(0)
        self.pending.clear()                                       # one measurement per burst
        info = dict(kind="measure", mode=m, vp=vp, peak_ts=shot["peak_ts"])
        if m == "objects":
            with self._lock:
                key = min(self.objects, key=lambda k: abs(k - shot["peak_ts"]), default=None)
                obj = self.objects.get(key) if key is not None and abs(key - shot["peak_ts"]) < 0.5 else None
                self.objects = {k: v for k, v in self.objects.items() if k > now - 30}
            info["rule"] = None if obj is None else {k: obj.get(k) for k in ("status", "object_id", "shot_id")}
            if obj and obj["shapes"]:
                info["shapes"] = obj["shapes"]              # light the game's own objects (frozen at the shot)
            else:
                m = "circles"                               # region-less game: light the strongest candidates
                info["mode"] = "objects"
                info["fallback"] = "candidates"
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
        watch = getattr(g, "illum_watch_points", None)
        if watch:
            info["watch"] = [tuple(float(v) for v in w) for w in watch][:60]    # game xy of known holes
        focus = getattr(g, "illum_focus", None)
        if focus is not None and info["mode"] == "scan" and info.get("rect") is not None:
            # ring sweep: lit from the focus point outward (game x, y, px per unit x, px per unit y, max radius units)
            info["focus"] = tuple(float(v) for v in focus)
        scan_s = getattr(g, "illum_scan_s", None)          # a game may sweep slower (more lit frames per pixel)
        info["scan_s"] = float(scan_s) if scan_s else SCAN_S
        band = getattr(g, "illum_scan_band", None)         # ... or faster with a wider band (same lit time per pixel)
        info["band"] = float(band) if band else SCAN_BAND
        if getattr(g, "illum_diagnostics", True) is False:
            info["diagnostics"] = False                     # skip onset/quiet-change witnesses (~2.5 s each)
        level = getattr(g, "illum_level", None)            # band grey level (default LEVEL); brighter = gentler on light scenes
        if level is not None:
            info["level"] = int(level)
        margin = getattr(g, "illum_select_margin", None)   # guard at the band's soft edge (viewport heights)
        if margin is not None:
            info["select_margin"] = float(margin)
        edge = getattr(g, "illum_edge_margin_px", None)    # camera px kept clear inside the lit edge (default 15)
        if edge is not None:
            info["edge_margin_px"] = int(edge)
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
            band = info.get("band", SCAN_BAND) * rh
            scan_s = info.get("scan_s", SCAN_S)
            u = min(1.0, t / scan_s)
            if info.get("_u") is not None:          # never more than one normal step since the last draw
                u = min(u, info["_u"] + min(max(0.0, now - info["_u_t"]), MAX_DRAW_STEP_S) / scan_s)
            info["_u"], info["_u_t"] = u, now
            if u >= 1.0 and info.get("u_done_at") is None:
                info["u_done_at"] = now
                info["span_s"] = now - self.t0
            # The band actually drawn, per frame: the lit composite uses these, not the schedule, so a stalled
            # main loop (live 2026-12-02: up to 1.4 s under memory pressure) cannot fake holes at the band edge.
            info.setdefault("_draws", []).append((now, u))
            centre = top - band / 2 + (rh + band) * u
            soft = SCAN_SOFT * band
            y0, y1 = int(max(top, centre - band / 2)), int(min(top + rh, centre + band / 2))
            if surf is None:
                # flat part in one fill; only the soft edges row by row
                fy0, fy1 = int(max(y0, np.ceil(centre - band / 2 + soft))), int(min(y1, np.floor(centre + band / 2 - soft)))
                if fy1 > fy0:
                    lvl = info.get("level", LEVEL)
                    pygame.draw.rect(screen, (lvl, lvl, lvl), (left, fy0, int(rw), fy1 - fy0))
            for y in range(y0, y1):
                if surf is None and fy0 <= y < fy1:
                    continue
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
                lv = int(info.get("level", LEVEL) * a)
                if a >= 0.999:
                    pygame.draw.line(screen, (lv, lv, lv), (left, y), (left + int(rw) - 1, y))
                else:
                    # soft edge: blend toward the band level over the current content
                    s = _row_surface(int(rw), info.get("level", LEVEL))
                    s.set_alpha(int(255 * a))
                    screen.blit(s, (left, y))
        else:
            f, hold = CIRCLE_FADE_S, CIRCLE_HOLD_S
            env = min(1.0, t / f) if t < f else (1.0 if t < f + hold else max(0.0, 1 - (t - f - hold) / f))
            if env <= 0:
                return
            if info.get("shapes"):
                if info.get("_shape_surf") is None:
                    info["_shape_surf"] = _shapes_surface(info["shapes"], (int(vp[2]), int(vp[3])))
                ss = info["_shape_surf"]
                ss.set_alpha(int(255 * env))
                screen.blit(ss, (int(ox), int(oy)))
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
        band = info.get("band", SCAN_BAND) * rmax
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
        end = self.t0 + info["duration"]
        if info.get("mode") == "scan" and info.get("focus") is None and "_u" in info:
            # the pass ends when the band has really reached the bottom (later after a stall), bounded
            done = info.get("u_done_at")
            if done is None and now - self.t0 > info["duration"] + MAX_SCAN_EXTEND_S:
                done = info["u_done_at"] = now
                info["span_s"] = now - self.t0
                info["band_incomplete"] = True
            end = math.inf if done is None else done + (info["duration"] - info.get("scan_s", SCAN_S))
        lo, hi = self.t0 + LATENCY_S - 0.05, end + LATENCY_S + 0.12
        have = {id(f) for f in self.frames}
        for f in ring:
            if lo <= f.timestamp <= hi and id(f) not in have:
                self.frames.append(f)
                have.add(id(f))
        if now > hi + 0.05:
            frames, self.frames = [f for f in self.frames if f.timestamp <= hi], []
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
        out.pop("_shape_surf", None)
        out.pop("_u", None)
        out.pop("_u_t", None)
        draws = out.pop("_draws", None)
        if draws and len(draws) > 1:
            out["max_draw_gap_ms"] = round(1000 * max(b[0] - a[0] for a, b in zip(draws, draws[1:])), 1)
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
                if n_used < MIN_LIT_FRAMES:
                    # Live 2026-12-02: a reference with 1 lit frame (frames dropped while the game loaded) made every
                    # later check invalid (noise vs a bad reference) and the scan never became ready.
                    raise RuntimeError(f"reference with only {n_used} lit frames")
                with self._lock:                                 # commit atomically, only for the current board
                    self._check_gen(info)
                    self.ref, self.ref_crop = comp, crop
                    self.decided_holes = []                      # a fresh reference contains every hole
                    if getattr(self, "quick_ref", False) and n_used >= MIN_LIT_FRAMES:
                        self.ref_checked = True
                        out["quick"] = True
                out["holes"] = []
                _save(comp, "reference")
            else:
                from src.engine.precision_flash import FlashConfig, find_new_holes
                ref0 = self.ref                                  # immutable input: a reset during the analysis cannot
                if ref0 is None:                                 # change what this pass is compared with
                    self._check_gen(info)
                    raise RuntimeError("no reference")
                lit = ((comp > 0) & (ref0 > 25)).astype(np.uint8)     # lit in this pass (0 = never fully lit) and in the reference
                mask = None
                if info.get("shapes"):
                    gxm, gym = _game_x_map(crop), _game_y_map(crop)
                    gm = _shapes_mask(info["shapes"], (int(info["vp"][2]), int(info["vp"][3])), OBJECT_MARGIN - 1)
                    ix = np.clip(np.floor(gxm).astype(np.int32), 0, gm.shape[1] - 1)
                    iy = np.clip(np.floor(gym).astype(np.int32), 0, gm.shape[0] - 1)
                    inside = (gxm >= 0) & (gym >= 0) & (gxm < gm.shape[1]) & (gym < gm.shape[0])
                    mask = (gm[iy, ix] & inside).astype(np.uint8)
                elif info.get("discs"):
                    mask = np.zeros(comp.shape, np.uint8)
                    for x, y in info["discs"]:
                        g = (x - info["vp"][0], y - info["vp"][1])
                        c = _game_to_camera(*g)
                        if c is not None:
                            r = _camera_radius(g, CIRCLE_R * 0.6)
                            import cv2
                            cv2.circle(mask, (int(round(c[0] - x0)), int(round(c[1] - y0))), int(r), 1, -1)
                scope = lit if mask is None else (lit & mask)
                cfg = FlashConfig()
                edge = os.environ.get("SKJUTBANA_ILLUM_EDGE_MARGIN_PX") or info.get("edge_margin_px")
                if edge is not None:
                    cfg = FlashConfig(edge_margin_px=int(edge))
                holes, diag = find_new_holes(ref0, comp, cfg, max_holes=8, valid_mask=scope)
                if os.environ.get("SKJUTBANA_ILLUM_SAVE_DIR"):          # diagnostics only
                    _save(comp, info["kind"])
                    _save(ref0, info["kind"] + "_ref")
                    _save(np.where(scope > 0, 128 + 400 * (1 - comp / np.maximum(ref0, 1)), 0), info["kind"] + "_dark")
                out["weak_blobs"] = sum(1 for hh in holes if hh["mass"] < MIN_MASS)
                holes = [hh for hh in holes if hh["mass"] >= MIN_MASS]
                with self._lock:
                    decided = list(self.decided_holes)
                if decided:
                    keep = [hh for hh in holes if all((hh["x"] + x0 - a) ** 2 + (hh["y"] + y0 - b) ** 2 > DECIDED_R ** 2
                                                      for a, b in decided)]
                    out["decided_dropped"] = len(holes) - len(keep)
                    holes = keep
                out["n_holes"] = len(holes)                      # complete count (the list below is capped)
                out["valid"] = bool(n_used >= MIN_LIT_FRAMES and diag.get("noise_mad", 0) <= MAX_NOISE_MAD
                                    and not info.get("band_incomplete"))
                holes = holes[:3]
                for hh in holes:
                    if hh.get("bipolar_change") and "core_x" in hh:
                        # moved tape/paper flap next to the hole: the hole is the darkest core, not the centroid
                        hh["centroid_xy"] = [round(hh["x"] + x0, 2), round(hh["y"] + y0, 2)]
                        hh["x"], hh["y"] = hh["core_x"], hh["core_y"]
                        hh["refined"] = "core"
                    cx, cy = hh["x"] + x0, hh["y"] + y0
                    g = _camera_to_game(cx, cy)
                    hh.update(camera_xy=[round(cx, 2), round(cy, 2)],
                              game_xy=None if g is None else [round(g[0], 2), round(g[1], 2)])
                out.update(holes=[{k: (round(v, 3) if isinstance(v, float) else v) for k, v in hh.items()} for hh in holes],
                           threshold=round(diag.get("threshold", 0), 4), noise_mad=round(diag.get("noise_mad", 0), 4))
                if info.get("watch") and info["kind"] in ("measure", "reference_check"):
                    out["watch"] = _watch_points(info, comp, ref0, crop)
                diag_on = info.get("diagnostics", True)
                if diag_on and info["kind"] == "measure" and info.get("peak_ts") and (
                        out.get("n_holes", 0) >= 2 or any(hh.get("bipolar_change") for hh in out.get("holes") or [])):
                    out["onset"] = _onset_witness(info["peak_ts"], crop)
                elif diag_on and info["kind"] == "measure" and info.get("peak_ts") and out.get("n_holes", 0) == 0:
                    # no new hole on the whole lit area: small changes in the ordinary camera frames (an old hole
                    # that got bigger = hole in hole; 2026-11-27 real darts: 2 of 4 "Miss?" showed one at the bull,
                    # null windows without a shot 0/15)
                    out["quiet_change"] = _quiet_changes(info["peak_ts"], crop)
                if info["kind"] == "measure" and info.get("mode") == "objects":
                    _log_object_light(info, out)
                upd = lit if mask is None else (lit & mask)
                with self._lock:                                 # commit atomically, only for the current board
                    self._check_gen(info)
                    if info["kind"] == "reference_check":
                        # the null control (no shot) must find nothing with enough light, otherwise check again
                        self.ref_checked = bool(out["valid"] and not out["n_holes"])
                    if info["kind"] == "measure" and not out["valid"]:
                        self._fresh_ref_needed = self.gen
                    if out["valid"] or (info["kind"] == "reference_check" and n_used >= MIN_LIT_FRAMES):
                        # a well-lit null control may replace a noisy reference (it is the reference's own repair);
                        # Live 2026-12-02: an invalid pass (2 lit frames under load) written into the reference made
                        # the next pass report 7 false holes and the game awarded the wrong one.
                        self.ref = np.where(upd > 0, comp, ref0).astype(np.float32)
                    if decided and out.get("valid") and mask is None:     # now in the reference (a full-area pass)
                        self.decided_holes = [h for h in self.decided_holes if h not in decided]
        except Exception as exc:
            out["error"] = f"{type(exc).__name__}: {exc}"
            if info["kind"] == "measure":
                with self._lock:                           # the shot's hole was never put into the reference
                    if info.get("gen", self.gen) == self.gen:
                        self._fresh_ref_needed = self.gen
            if info["kind"] in ("reference", "reference_check"):
                # no camera frames (e.g. a second app holds the camera) -> retry slowly, not a band every 2 s
                self._ref_retry_at = time.time() + (REF_RETRY_NO_FRAMES_S if not frames else REF_RETRY_S)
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
    stack = np.stack([f.frame_bgr[y0:y1, x0:x1, 1] for f in frames])          # uint8; widened only where summed
    rt = np.array([f.timestamp - LATENCY_S for f in frames]) - t0          # render time of each frame
    if info["mode"] == "scan":
        rx, ry, rw, rh = info.get("rect") or (0.0, 0.0, info["vp"][2], info["vp"][3])
        band = info.get("band", SCAN_BAND) * rh
        flat_half = band / 2 - SCAN_SOFT * band - info.get("select_margin", SELECT_MARGIN) * rh
        scan_s = info.get("scan_s", SCAN_S)
        centre = ry - band / 2 + (rh + band) * np.clip(rt / scan_s, 0, 1)   # game y of the band centre
        draws = info.get("_draws")
        if draws and info.get("focus") is None:
            # where the band really was when each frame was rendered (last draw before it), not the schedule
            dts = np.array([d[0] for d in draws]);us = np.array([d[1] for d in draws])
            idx = np.searchsorted(dts, rt + t0, side="right") - 1
            centre = np.where(idx >= 0, ry - band / 2 + (rh + band) * us[np.clip(idx, 0, None)], -1e9)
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
            band = info.get("band", SCAN_BAND) * rmax
            flat_half = band / 2 - SCAN_SOFT * band - info.get("select_margin", SELECT_MARGIN) * rmax
            centre = -band / 2 + (rmax + band) * np.clip(rt / scan_s, 0, 1)
        span = max(scan_s, float(info.get("span_s") or 0.0)) if draws else scan_s   # a paused band ran longer
        use = np.nonzero((rt >= 0) & (rt <= span) & (centre > -1e8))[0]
        c = centre[use]
        if info.get("focus") is None and len(use) and np.all(np.diff(c) >= 0):
            # The band only moves forward, so each pixel is lit by one contiguous run of frames: prefix sums give
            # the same mean with ~5 numpy calls instead of ~6 per frame. Those many small calls each had to win
            # the GIL back from the legacy detector thread (live 2026-12-03: analysis 0.6 s -> 3.6 s under load).
            # uint16 prefix sums of the uint8 frames (exact up to 257 frames): no float copy of the whole stack
            pref = np.zeros((len(use) + 1,) + gy.shape, np.uint16 if len(use) <= 257 else np.float32)
            np.cumsum(stack[use], axis=0, out=pref[1:], dtype=pref.dtype)
            k0 = np.searchsorted(c, (coord - flat_half).ravel(), side="left").reshape(gy.shape)
            k1 = np.searchsorted(c, (coord + flat_half).ravel(), side="right").reshape(gy.shape)
            acc = (np.take_along_axis(pref, k1[None], 0)[0].astype(np.float32)
                   - np.take_along_axis(pref, k0[None], 0)[0].astype(np.float32))
            cnt = (k1 - k0).astype(np.float32)
            del pref
            if region is not None:
                acc[~region] = 0
                cnt[~region] = 0
        else:
            for k in use:
                sel = np.abs(coord - centre[k]) <= flat_half
                if region is not None:
                    sel &= region
                acc[sel] += stack[k][sel]
                cnt[sel] += 1
        comp = np.where(cnt > 0, acc / np.maximum(cnt, 1), 0).astype(np.float32)
        if info.get("rect") is None and info.get("focus") is None:
            # Coverage over the whole decision domain (the viewport minus a thin edge), unlit pixels included: a
            # pass that never lit a stripe is not "valid" (Codex 2026-12-03: the lit-only percentile let a half
            # covered board pass and call the other half a MISS).
            gx = _game_x_map(crop)
            vw, vh = float(info["vp"][2]), float(info["vp"][3])
            dom = (gx >= COVER_MARGIN) & (gx <= vw - COVER_MARGIN) & (gy >= COVER_MARGIN) & (gy <= vh - COVER_MARGIN)
            if dom.any():
                return comp, int(np.percentile(cnt[dom], 0.1))
        lit = cnt[cnt > 0]
        return comp, int(np.percentile(lit, 1)) if lit.size else 0
    f, hold = CIRCLE_FADE_S, CIRCLE_HOLD_S
    keep = (rt >= f + 0.03) & (rt <= f + hold - 0.03)
    if keep.sum() < 2:
        raise RuntimeError(f"only {int(keep.sum())} fully lit frames")
    return stack[keep].mean(axis=0, dtype=np.float32), int(keep.sum())


_ROW: dict = {}


def _row_surface(w, level=LEVEL):
    import pygame
    if (w, level) not in _ROW:
        s = pygame.Surface((w, 1))
        s.fill((level, level, level))
        _ROW[(w, level)] = s
    return _ROW[(w, level)]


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


def _shape_pixels(sh, size, grow=0):
    """Boolean mask (h, w) in game px of one frozen object (shape snapshot, else its aabb), grown by `grow` px."""
    from src.engine.game_objects.geometry import shape_contains
    w, h = size
    x, y, bw, bh = sh["aabb"]
    x0, y0 = max(0, int(np.floor(x)) - grow - 1), max(0, int(np.floor(y)) - grow - 1)
    x1, y1 = min(w, int(np.ceil(x + bw)) + grow + 2), min(h, int(np.ceil(y + bh)) + grow + 2)
    m = np.zeros((h, w), bool)
    if x1 <= x0 or y1 <= y0:
        return m
    shape = sh.get("shape")
    if shape:
        fast = _raster(shape, (w, h))
        if fast is not None:
            m |= fast
        else:                                            # unknown kind: exact but slow point test
            for yy in range(y0, y1):
                for xx in range(x0, x1):
                    if shape_contains(shape, xx + 0.5, yy + 0.5):
                        m[yy, xx] = True
    else:
        m[max(0, int(y)):min(h, int(y + bh)), max(0, int(x)):min(w, int(x + bw))] = True
    if grow > 0:
        import cv2
        m = cv2.dilate(m.astype(np.uint8), np.ones((2 * grow + 1, 2 * grow + 1), np.uint8)) > 0
    return m


def _raster(shape, size):
    """Vectorised rasterisation of rect / ellipse / circle / polygon / union snapshots (pixel centres), or None."""
    import cv2
    w, h = size
    kind = str(shape.get("kind", "rect")).lower()
    if kind == "union":
        out = np.zeros((h, w), bool)
        for part in shape.get("parts") or []:
            r = _raster(part, size)
            if r is None:
                return None
            out |= r
        return out
    if kind == "polygon":
        pts = np.round(np.array(shape.get("points") or [], np.float64) * 16 - 8).astype(np.int32)
        out = np.zeros((h, w), np.uint8)
        if len(pts) >= 3:
            cv2.fillPoly(out, [pts], 1, lineType=cv2.LINE_8, shift=4)
        return out > 0
    if kind in ("rect", "ellipse", "circle"):
        x, y, bw, bh = (float(shape.get(k, 0)) for k in ("x", "y", "width", "height"))
        x0, y0 = max(0, int(np.floor(x))), max(0, int(np.floor(y)))
        x1, y1 = min(w, int(np.ceil(x + bw)) + 1), min(h, int(np.ceil(y + bh)) + 1)
        out = np.zeros((h, w), bool)
        if x1 <= x0 or y1 <= y0:
            return out
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float64)
        px, py = xx + 0.5, yy + 0.5
        if kind == "rect":
            inside = (px >= x) & (px < x + bw) & (py >= y) & (py < y + bh)
        else:
            if kind == "circle":
                r = min(bw, bh) / 2.0
                rx = ry = max(r, 1e-6)
            else:
                rx, ry = max(bw / 2.0, 1e-6), max(bh / 2.0, 1e-6)
            inside = ((px - (x + bw / 2.0)) / rx) ** 2 + ((py - (y + bh / 2.0)) / ry) ** 2 <= 1.0
        out[y0:y1, x0:x1] = inside
        return out
    return None


def _shapes_mask(shapes, size, grow=0):
    m = None
    for sh in shapes:
        k = _shape_pixels(sh, size, grow)
        m = k if m is None else (m | k)
    return m if m is not None else np.zeros((size[1], size[0]), bool)


def _shapes_surface(shapes, size):
    """Viewport-size surface: flat LEVEL grey over every object (+ margin), transparent elsewhere."""
    import pygame
    m = _shapes_mask(shapes, size, OBJECT_MARGIN)
    surf = pygame.Surface(size, pygame.SRCALPHA)
    px = pygame.surfarray.pixels3d(surf)
    px[...] = LEVEL
    del px
    al = pygame.surfarray.pixels_alpha(surf)
    al[...] = (m.T * 255).astype(np.uint8)
    del al
    return surf


def _onset_witness(peak_ts, crop) -> dict:
    """One shot, several new dark spots (or a bipolar change): which spot darkened FIRST in the ordinary camera
    frames around the shot (src/engine/onset_core).  Only reported with >= 2 spots; the earliest spot's core is the
    pellet, the rest is tape/paper moving (2026-11-27)."""
    try:
        from src.engine.camera.camera_manager import camera_manager
        from src.engine.onset_core import onset_core
        x0, y0, x1, y1 = crop
        ring = camera_manager.get_ring_snapshot()
        pre = [f.frame_bgr[y0:y1, x0:x1, 1].astype(np.float32) for f in ring if peak_ts - 0.4 <= f.timestamp < peak_ts - 0.05]
        post = [(f.timestamp, f.frame_bgr[y0:y1, x0:x1, 1].astype(np.float32)) for f in ring
                if peak_ts <= f.timestamp <= peak_ts + 1.1]
        r = onset_core(pre, post, peak_ts)
        if len(r.get("blobs") or []) < 2 or r.get("shot") is None:
            return dict(blobs=len(r.get("blobs") or []), used=False)
        sh = r["shot"]
        cx, cy = sh["core_x"] + x0, sh["core_y"] + y0
        g = _camera_to_game(cx, cy)
        return dict(blobs=len(r["blobs"]), used=True, onset_s=sh["onset_s"], camera_xy=[round(cx, 2), round(cy, 2)],
                    game_xy=None if g is None else [round(g[0], 2), round(g[1], 2)],
                    others=[b["onset_s"] for b in r["blobs"] if b is not sh])
    except Exception as exc:
        return dict(error=f"{type(exc).__name__}: {exc}")


WATCH_R = 9                 # camera px window around a known hole


def _watch_points(info, comp, ref, crop) -> list:
    """Lit 'photos' of known holes: darkening between the lit reference and this pass inside a small window around
    every watched point (game xy).  A pellet through an old hole enlarges/darkens it.  Saved as before/after PNG
    pairs under SKJUTBANA_ILLUM_SAVE_DIR/holes when set."""
    import cv2
    x0, y0, x1, y1 = crop
    out = []
    root = os.environ.get("SKJUTBANA_ILLUM_SAVE_DIR")
    for k, (gx, gy) in enumerate(info.get("watch") or []):
        c = _game_to_camera(gx, gy)
        if c is None:
            continue
        cx, cy = int(round(c[0] - x0)), int(round(c[1] - y0))
        r = WATCH_R
        if not (r <= cx < comp.shape[1] - r and r <= cy < comp.shape[0] - r):
            continue
        a = comp[cy - r:cy + r + 1, cx - r:cx + r + 1].astype(np.float32)
        b = ref[cy - r:cy + r + 1, cx - r:cx + r + 1].astype(np.float32)
        if (a <= 0).any() or float(np.median(b)) <= 25:
            continue                                  # not fully lit in this pass / not lit in the reference
        rel = a / np.maximum(b, 1.0)
        rel = rel / max(float(np.median(rel)), 1e-3)  # local gain: only the hole's own change counts
        d = 1.0 - rel
        out.append(dict(game_xy=[round(gx, 2), round(gy, 2)], peak=round(float(d.max()), 4),
                        mass=round(float(np.clip(d - 0.03, 0, None).sum()), 3),
                        grown_px=int((d >= 0.08).sum())))
        if root:
            try:
                hd = os.path.join(root, "holes")
                os.makedirs(hd, exist_ok=True)
                pair = np.hstack([b, a, np.clip(128 + 400 * d, 0, 255)])
                cv2.imwrite(os.path.join(hd, f"{time.strftime('%H%M%S')}_{info['kind']}_{k:02d}.png"),
                            cv2.resize(np.clip(pair, 0, 255).astype(np.uint8), None, fx=6, fy=6,
                                       interpolation=cv2.INTER_NEAREST))
            except Exception:
                pass
    return out


def _quiet_changes(peak_ts, crop) -> list:
    try:
        from src.engine.camera.camera_manager import camera_manager
        from src.engine.onset_core import onset_core
        x0, y0, x1, y1 = crop
        ring = camera_manager.get_ring_snapshot()
        pre = [f.frame_bgr[y0:y1, x0:x1, 1].astype(np.float32) for f in ring if peak_ts - 0.4 <= f.timestamp < peak_ts - 0.05]
        post = [(f.timestamp, f.frame_bgr[y0:y1, x0:x1, 1].astype(np.float32)) for f in ring
                if peak_ts <= f.timestamp <= peak_ts + 1.1]
        out = []
        for b in onset_core(pre, post, peak_ts).get("blobs", [])[:5]:
            cx, cy = b["core_x"] + x0, b["core_y"] + y0
            g = _camera_to_game(cx, cy)
            out.append(dict(camera_xy=[round(cx, 2), round(cy, 2)], game_xy=None if g is None else [round(g[0], 2), round(g[1], 2)],
                            peak=round(b["peak"], 4), area=b["area"], onset_s=b["onset_s"]))
        return out
    except Exception as exc:
        return [dict(error=f"{type(exc).__name__}: {exc}")]


def _log_object_light(info, out) -> None:
    """SHADOW: which object the lit measurement would award, next to the rule's decision."""
    from src.engine.game_objects.geometry import shape_contains
    holes = []
    for h in out.get("holes") or []:
        g = h.get("game_xy")
        objs = []
        if g:
            for sh in info.get("shapes") or []:
                shape = sh.get("shape")
                x, y, bw, bh = sh["aabb"]
                inside = shape_contains(shape, g[0], g[1]) if shape else (x <= g[0] < x + bw and y <= g[1] < y + bh)
                if inside:
                    objs.append(sh["object_id"])
        holes.append(dict(game_xy=g, objects=objs, mass=h.get("mass")))
    would = None
    if out.get("valid") and len(holes) == 1 and len(holes[0]["objects"]) == 1:
        would = holes[0]["objects"][0]
    line = dict(peak_ts=info.get("peak_ts"), rule=info.get("rule"), lit=("shapes" if info.get("shapes") else "candidates"),
                objects=[sh["object_id"] for sh in info.get("shapes") or []], holes=holes, n_holes=out.get("n_holes"),
                valid=out.get("valid"), would_award=would)
    import sys as _sys
    _sys.stdout.write("[OBJECT-LIGHT] " + json.dumps(line) + "\n")
    _sys.stdout.flush()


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
        cv2.imwrite(os.path.join(root, f"{time.strftime('%H%M%S')}_{int(time.time() * 1000) % 1000:03d}_{label}.png"),
                    np.clip(comp, 0, 255).astype(np.uint8))
    except Exception:
        pass


illum_assist = IllumAssist()
