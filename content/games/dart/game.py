"""Dart – 1–6 spelare, 301/501/701, Cricket, Jorden runt, Högsta poäng.

Detection (2026-11-26 design, aligned with Codex):
- One dart at a time.  Two independent witnesses per dart:
  1. the dense whole-viewport rule path (hit_precision "HIT", no flash) -> HitEvent with camera-accurate XY, or an
     abstention we learn from `physical.object_result` (final, gameplay owner);
  2. the flash-free scan pass (engine illum_assist, opted in with `illum_assist = "scan"`): a soft gray band sweeps
     the board once after the shot and compares to the previous lit reference.
- Score = field of the hole CENTRE in mm (rules.classify).  Never guess: disagreement, several new holes, no hole, or a
  centre closer to a wire than the measured uncertainty -> UNKNOWN -> operator dialog (Enter accept / M miss / R re-shoot).
- Every decision is logged as `[DART] {...}` for physical validation against board audits.
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import sys
import threading
import time
from pathlib import Path

import pygame

from src.engine.input.hit_input import hit_input
from src.engine import virtual_shooter as VS
from src.engine.seeds import seeded_rng

_HERE = Path(__file__).resolve().parent


def _load(name):
    spec = importlib.util.spec_from_file_location(f"dart_{name}", _HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


R = _load("rules")
try:
    GFX = _load("gfx")
except Exception as _exc:          # graphics are optional for headless tests
    GFX = None
    print(f"[DART] graphics unavailable: {type(_exc).__name__}: {_exc}", flush=True)

# Provisional uncertainty (mm).  To be replaced by the projector boundary study + real-hole validation.
U_MM = float(os.environ.get("SKJUTBANA_DART_U_MM", "2.5"))          # both agree; projected-dot study 2026-11-26: n=83 median 0.53 p90 1.03 max 2.16 mm
AGREE_MM = float(os.environ.get("SKJUTBANA_DART_AGREE_MM", "3.0"))  # max distance between dense and scan XY
SCAN_TIMEOUT_S = 7.0
DENSE_TIMEOUT_S = 3.0
RESULT_SHOW_S = 1.2
CALIB_GRID = (13, 9)                   # geometry dot grid over the viewport at game start (~35 dots on the board)
WATCH_PEAK = 0.10                      # lit photo of a known hole: conservative "it changed" floor (to be
WATCH_MASS = 0.6                       # re-derived from real hole-in-hole shots and no-shot null passes)
HIH_MM = 6.0                           # a small change this close to a known hole = hole in hole
NOISY_PX = 6.0                         # same wall spot (game px) for the recurring-false-scan-hole memory
MARK_HOLD_S = 10.0                     # dart markers + label stay, then fade out (Jimmy: they cover the board)
MARK_FADE_S = 1.0
STATE_DIR = Path(os.environ.get("SKJUTBANA_STATE_DIR", Path.home() / ".local/state/skjutbana"))
CABINET_W = 220                                                      # game px

MODES = [("501", dict(mode="x01", start=501)), ("301", dict(mode="x01", start=301)),
         ("701", dict(mode="x01", start=701)), ("Cricket", dict(mode="cricket")),
         ("Jorden runt", dict(mode="clock")), ("Högsta poäng", dict(mode="highscore"))]
IN_RULES = [("Rak", "straight"), ("Dubbel", "double")]
OUT_RULES = [("Dubbel", "double"), ("Rak (rest 0)", "straight"), ("Master (D/T)", "master")]
LEGS = [1, 2, 3, 5]
ROUNDS = [5, 7, 10]
MOVES = ["Varje pil", "Varje tur", "Aldrig"]     # Jimmy 2026-11-26: default after every dart (wear)
MOVE_MAX_MM = 40.0                   # a nudge stays within this distance of the game's start position
MARK_MIN_S = 4.0                     # required marking: banner time before the (self-validating) new reference
MARK_PAUSE_S = 6.0                   # optional marking: "Markera. Därefter Spelare N" (Enter skips)
CPU_LEVELS = [lv[0] for lv in VS.LEVELS] + ["Jämn match"]   # 2026-11-27: computer opponents (honest scatter)
CPU_PRIOR_DARTS = 15                               # "Jämn match": weight of the Pub-level prior (darts)
CPU_DART_S = 1.6                                   # s between two computer darts (readable on the wall)
MARKS = ["Varje spelare", "Varje omgång", "Valfritt", "Av"]   # Jimmy 2026-11-27
PALETTE_NAMES = [("Färgstark", "farg"), ("Klassisk ljus", "klassisk_ljus"), ("Kontrast", "tavla_kontrast"),
                 ("Pastell", "pastell")]


def _log(tag, d):
    sys.stdout.write(f"[DART] {tag} " + json.dumps(d, separators=(",", ":"), default=str) + "\n")   # one write
    sys.stdout.flush()


class DartGame:
    # One shot at a time: an echo/impact report up to 0.45 s after the shot belongs to the same shot
    # (src/engine/detection_needs.py; measured 2026-12-03: with the 0.15 s default every shot with a 0.25 s echo
    # was lost).
    shot_pair_s = 0.45
    MARK_HOLD_S = MARK_HOLD_S
    MARK_FADE_S = MARK_FADE_S
    hit_precision = "HIT"              # dense whole-viewport exact XY, no precision flash
    precision_flash = "off"
    colorsafe = "off"                  # palette is camera-safe by design
    CABINET_W = CABINET_W
    illum_scan_s = 2.2                 # slower sweep: 5-6 lit frames per pixel, robust to a dropped camera frame
    illum_settle_s = 1.5               # scan starts only after the dense decision window (deadline 1.2 s) is over

    def __init__(self, game_root, viewport: pygame.Rect):
        self.game_root = Path(game_root) if game_root else _HERE
        self.viewport = viewport.copy()
        self.illum_assist = "off"          # no sweep on the setup screen; set at game start
        self.phase = "setup"
        self.setup = self._load_setup()
        self.setup_row = 0
        self.game: R.Game | None = None
        self.board_c = (viewport.w / 2, viewport.h / 2)      # game px
        self.palette = "klassisk_ljus"
        self.illum_assist_rect = None
        self.illum_assist_surface = None
        self.illum_focus = None                # (x, y, px/mm x, px/mm y, radius mm): ring sweep from the aim point
        self.cab_side = "left"
        self.ppm = self._px_per_mm()
        self.pending: dict | None = None        # dart being measured
        self.confirm: dict | None = None        # UNKNOWN dialog
        self.show: dict | None = None           # last result banner
        self.turn_marks: list = []              # (game_xy, label, vclock, points) of the current turn (not drawn)
        self.review_marks: list = []            # (game_xy, label, vclock) of the finished turn, drawn then faded
        self.message = ""
        self._q: list = []
        self._lock = threading.Lock()
        self._seq = 0
        self._ready_at = 0.0
        self._gfx = None
        self.stats = dict(auto=0, manual=0, unknown=0, reshoot=0, stray=0, uncertain=0)
        self.vclock = 0.0                      # advances only when no dart is in its dense window (fades pause)
        self.vis_changes: list = []            # wall times at which the picture changed (fade steps, banner off)
        self.turn_uncertain: set = set()
        self._last_peak = _last_peak_ts()
        self._stray = False

    # ------------------------------------------------------------------ setup persistence
    def _load_setup(self) -> dict:
        d = dict(mode=0, players=2, in_rule=0, out_rule=0, legs=0, rounds=1, hints=True, scan=True, palette=0, ask=False,
                 move=0, mark=True, calib=True, cpu=0, cpu_level=2, equal=True)
        try:
            d.update(json.loads((STATE_DIR / "dart_setup.json").read_text()))
        except Exception:
            pass
        d["players"] = min(6, max(1, int(d.get("players", 2))))
        d["cpu"] = min(d["players"], max(0, int(d.get("cpu", 0))))
        return d

    def _save_setup(self):
        try:
            STATE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = STATE_DIR / "dart_setup.json.tmp"
            tmp.write_text(json.dumps(self.setup))
            tmp.replace(STATE_DIR / "dart_setup.json")
        except Exception:
            pass

    def _px_per_mm(self):
        """Game px per mm on the wall.  A tape-measured value wins: STATE_DIR/dart_scale.json
        {"px_per_mm_x": vx, "px_per_mm_y": vy} (2026-11-26: projected 451 mm board measured 430 x 330 mm -> the
        projector stretches x/y differently; the global viewport_physical_* settings are not used for darts then)."""
        try:
            d = json.loads((STATE_DIR / "dart_scale.json").read_text())
            vx = float(d.get("px_per_mm_x", d.get("px_per_mm")))
            vy = float(d.get("px_per_mm_y", d.get("px_per_mm")))
            if 0.3 < vx < 3.0 and 0.3 < vy < 3.0:
                return (vx, vy)
        except Exception:
            pass
        try:
            from src.engine.settings import load_viewport_physical_width_cm
            v = self.viewport.w / (load_viewport_physical_width_cm() * 10.0)
        except Exception:
            v = self.viewport.w / 900.0
        return (v, v)

    def _mark_mode(self) -> int:
        m = self.setup.get("mark", 0)
        if isinstance(m, bool):                       # older saved setups: True/False
            return 0 if m else 3
        return int(m) % len(MARKS)

    SETUP_TITLES = ("Dart", "Dart – spelregler", "Dart – mätning och tavla")

    def setup_rows(self):
        """Three short pages (2026-11-27: 13 rows made the chalk text too small to read on the wall; the computer
        players and "play the round to the end" made one page too long again).  Tab / the last row = next page."""
        s = self.setup
        mode = MODES[s["mode"]][1]["mode"]
        page = getattr(self, "setup_page", 0) % 3
        if page == 0:
            rows = [("Spel", MODES[s["mode"]][0], "mode"), ("Spelare", str(s["players"]), "players"),
                    ("Varav datorer", "Inga" if not s.get("cpu") else str(s["cpu"]), "cpu")]
            if s.get("cpu"):
                rows.append(("Datornivå", CPU_LEVELS[s.get("cpu_level", 2) % len(CPU_LEVELS)], "cpu_level"))
            rows += [("Regler", "visa (R)", "rules"), ("Spelregler", "fler val", "page")]
            return rows
        if page == 1:
            rows = []
            if mode == "x01":
                rows += [("In", IN_RULES[s["in_rule"]][0], "in_rule"), ("Ut", OUT_RULES[s["out_rule"]][0], "out_rule")]
            if mode == "highscore":
                rows.append(("Rundor", str(ROUNDS[s["rounds"]]), "rounds"))
            else:
                rows.append(("Legs (först till)", str(LEGS[s["legs"]]), "legs"))
                rows.append(("Spela klart omgången", "Ja" if s.get("equal", True) else "Nej", "equal"))
            rows += [("Tips", "På" if s["hints"] else "Av", "hints"), ("Mätning och tavla", "fler val", "page")]
            return rows
        return [("Färger", PALETTE_NAMES[s["palette"] % len(PALETTE_NAMES)][0], "palette"),
                ("Mätrand efter skott", "På" if s["scan"] else "Av", "scan"),
                ("Flytta tavlan", MOVES[s.get("move", 0) % len(MOVES)], "move"),
                ("Markera", MARKS[self._mark_mode()], "mark"),
                ("Prickkontroll vid start", "På" if s.get("calib", True) else "Av", "calib"),
                ("Fråga vid osäker pil", "På" if s.get("ask") else "Av", "ask"),
                ("Tillbaka till början", "", "page")]

    def _change(self, key, step):
        s = self.setup
        if key == "rules":
            self.show_rules = True
            return
        if key == "page":
            self.setup_page = (getattr(self, "setup_page", 0) + (1 if step >= 0 else -1)) % 3
            self.setup_row = 0
            return
        sizes = dict(move=len(MOVES), palette=len(PALETTE_NAMES), mode=len(MODES), in_rule=len(IN_RULES), out_rule=len(OUT_RULES), legs=len(LEGS), rounds=len(ROUNDS))
        if key == "players":
            s["players"] = (s["players"] - 1 + step) % 6 + 1
            s["cpu"] = min(s.get("cpu", 0), s["players"])
        elif key == "cpu":
            s["cpu"] = (s.get("cpu", 0) + step) % (s["players"] + 1)
        elif key == "cpu_level":
            s["cpu_level"] = (s.get("cpu_level", 2) + step) % len(CPU_LEVELS)
        elif key == "mark":
            s["mark"] = (self._mark_mode() + step) % len(MARKS)
        elif key in ("hints", "scan", "ask", "calib"):
            s[key] = not s[key]
        elif key == "equal":
            s["equal"] = not s.get("equal", True)
        else:
            s[key] = (s[key] + step) % sizes[key]

    def options(self) -> R.Options:
        s = self.setup
        o = R.Options(**MODES[s["mode"]][1])
        o.in_rule, o.out_rule = IN_RULES[s["in_rule"]][1], OUT_RULES[s["out_rule"]][1]
        o.legs, o.rounds, o.hints = LEGS[s["legs"]], ROUNDS[s["rounds"]], s["hints"]
        o.equal_turns = bool(s.get("equal", True))
        return o

    # ------------------------------------------------------------------ lifecycle
    def on_enter(self):
        hit_input.subscribe(self._on_hit)
        try:
            from src.engine.events import event_bus
            event_bus.subscribe(self._on_bus)
        except Exception:
            pass

    def on_exit(self):
        try:
            hit_input.unsubscribe(self._on_hit)
        except Exception:
            pass
        try:
            from src.engine.events import event_bus
            event_bus.unsubscribe(self._on_bus)
        except Exception:
            pass
        if self.game is not None:
            _log("exit", dict(stats=self.stats))

    def _start_game(self):
        self._save_setup()
        n, n_cpu = self.setup["players"], min(self.setup.get("cpu", 0), self.setup["players"])
        n_hum = n - n_cpu
        names = [f"Spelare {i + 1}" for i in range(n_hum)]
        names += ["Datorn"] if n_cpu == 1 else [f"Dator {i + 1}" for i in range(n_cpu)]
        self.game = R.Game(names, self.options())
        lv = self.setup.get("cpu_level", 2) % len(CPU_LEVELS)
        self.cpu_even = lv >= len(VS.LEVELS)                 # "Jämn match": follows the humans' measured average
        sigma = VS.LEVELS[lv][1] if not self.cpu_even else 20.0
        self.cpu = {n_hum + i: VS.VirtualShooter(sigma, name=names[n_hum + i]) for i in range(n_cpu)}
        self._cpu_next = 0.0
        self.illum_assist = "scan" if self.setup["scan"] else "off"
        self._place_board()
        self.palette = PALETTE_NAMES[self.setup["palette"] % len(PALETTE_NAMES)][1]
        if GFX is not None:
            try:
                if self._gfx is None:
                    self._gfx = GFX.Graphics(self.viewport, self.ppm)
                self._gfx.prepare(self)        # ~2 s: pre-renders board, lit board; sets illum_assist_rect/surface
            except Exception as exc:
                _log("gfx_error", dict(error=f"{type(exc).__name__}: {exc}"))
        self.pending = self.confirm = self.show = None
        self.turn_marks = []
        self.review_marks = []
        self.known_holes: list = []                  # game xy of every decided dart this game (the scan must not re-count them)
        self.base_c = self.board_c
        self.used_centres = [self.board_c]
        self.between_until = 0.0
        self.phase = "prepare"
        self._prepare_since = time.time()
        self.calib_pts = []
        self.calib_state = "off"
        if self.setup.get("calib", True):
            self._request_calib()
        try:
            from src.engine.illum_assist import illum_assist
            illum_assist.reset()
            self._seq = illum_assist.seq
        except Exception:
            pass
        _log("start", dict(options=vars(self.options()), players=len(names), board_c=self.board_c,
                           cab=self.cab_side, ppm=self.ppm,
                           cpu={i: dict(name=v.name, sigma=v.sigma_mm, seed=v.seed) for i, v in self.cpu.items()},
                           cpu_level=CPU_LEVELS[lv]))

    # ------------------------------------------------------------------ board placement (wear)
    def _hist_path(self):
        return STATE_DIR / "dart_board_recent.json"

    def _place_board(self):
        vw, vh = self.viewport.w, self.viewport.h
        rx, ry = R.BOARD_R_MM * self.ppm[0], R.BOARD_R_MM * self.ppm[1]
        try:
            hist = json.loads(self._hist_path().read_text())
        except Exception:
            hist = []
        last_side = hist[-1].get("side") if hist else None
        self.cab_side = "right" if last_side == "left" else "left"
        x_lo = (CABINET_W if self.cab_side == "left" else 0) + rx + 4
        x_hi = (vw - CABINET_W if self.cab_side == "right" else vw) - rx - 4
        y_lo, y_hi = ry + 4, vh - ry - 4
        rng = seeded_rng("dart_board_placement")
        best, best_cost = None, 1e9
        for _ in range(200):
            c = (rng.uniform(x_lo, max(x_lo, x_hi)), rng.uniform(y_lo, max(y_lo, y_hi)))
            # wear: keep the treble/bull areas away from recent ones (normalised viewport distance)
            cost = sum(max(0.0, 1.0 - math.hypot((c[0] - h["x"]) / vw, (c[1] - h["y"]) / vh) / 0.12) for h in hist[-30:])
            cost += 0.3 * math.hypot((c[0] - vw / 2) / vw, (c[1] - vh / 2) / vh) * -1 + rng.random() * 0.05
            if cost < best_cost:
                best, best_cost = c, cost
        self.board_c = (round(best[0], 1), round(best[1], 1))
        hist.append(dict(x=self.board_c[0], y=self.board_c[1], side=self.cab_side, t=time.time()))
        try:
            STATE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = self._hist_path().with_suffix(".tmp")
            tmp.write_text(json.dumps(hist[-96:]))
            tmp.replace(self._hist_path())
        except Exception:
            pass

    def to_mm(self, gx, gy):
        return ((gx - self.board_c[0]) / self.ppm[0], (gy - self.board_c[1]) / self.ppm[1])

    def to_game(self, x_mm, y_mm):
        return (self.board_c[0] + x_mm * self.ppm[0], self.board_c[1] + y_mm * self.ppm[1])

    def _nudge_board(self, quick, reason="flytt"):
        """Move the board a few cm (whole game px: the pre-rendered sub-pixel surfaces are reused) to the spot whose
        bull is farthest from every bull position used in this game; then a fresh scan reference."""
        vw, vh = self.viewport.w, self.viewport.h
        rx, ry = R.BOARD_R_MM * self.ppm[0], R.BOARD_R_MM * self.ppm[1]
        x_lo = (CABINET_W if self.cab_side == "left" else 0) + rx + 4
        x_hi = (vw - CABINET_W if self.cab_side == "right" else vw) - rx - 4
        y_lo, y_hi = ry + 4, vh - ry - 4
        bx, by = self.base_c
        best, best_d = None, -1.0
        rng = seeded_rng("dart_board_nudge")
        # Jimmy 2026-11-27: the board may use the whole height (holes piled up around the middle); sideways it
        # stays within MOVE_MAX_MM of the start (the chalkboard is beside it).
        for dx in range(-int(MOVE_MAX_MM * self.ppm[0]), int(MOVE_MAX_MM * self.ppm[0]) + 1):
            for dy in range(int(math.floor(y_lo - self.board_c[1])), int(math.ceil(y_hi - self.board_c[1])) + 1):
                c = (self.board_c[0] + dx, self.board_c[1] + dy)          # integer steps keep the sub-pixel part
                if not (x_lo <= c[0] <= x_hi and y_lo <= c[1] <= y_hi):
                    continue
                if abs((c[0] - bx) / self.ppm[0]) > MOVE_MAX_MM:
                    continue
                d = min(math.hypot((c[0] - u[0]) / self.ppm[0], (c[1] - u[1]) / self.ppm[1]) for u in self.used_centres)
                d += rng.random() * 0.5
                if d > best_d:
                    best, best_d = c, d
        if best is None or best == self.board_c:
            return False
        self.board_c = (round(best[0], 3), round(best[1], 3))
        self.used_centres.append(self.board_c)
        if self._gfx is not None:
            try:
                self._gfx.prepare(self)          # cached surfaces: same sub-pixel phase
            except Exception as exc:
                _log("gfx_error", dict(error=f"{type(exc).__name__}: {exc}"))
        self.vis_changes.append(time.time())
        self._start_prepare(quick=quick, reason=reason)
        _log("move", dict(board_c=self.board_c, min_dist_mm=round(best_d, 1), quick=quick))
        return True

    # ------------------------------------------------------------------ local mapping check (projected dots)
    def _request_calib(self):
        """Project the engine's geometry dot grid once per game and measure where the camera maps each dot.
        The residual (camera->game minus drawn position) is the local mapping error on the wall; every dart XY is
        corrected by the residuals of the nearest dots.  The board itself is projected, so this is the right
        reference also for real holes.  Engine mechanics only (board_audit geometry check)."""
        try:
            from src.engine.board_audit import board_audit
            from src.engine.settings import load_viewport_rect
            vx, vy, vw, vh = [float(v) for v in load_viewport_rect()]
            board_audit.check_grid = (CALIB_GRID[0], CALIB_GRID[1], 0.37)
            r = board_audit.request("dart_calib", viewport=(vw, vh), pattern="dots", origin=(vx, vy))
            self.calib_state = "running" if r.get("started") else "failed"
            self._calib_t0 = time.time()
            if not r.get("started"):
                _log("calib", dict(error=r.get("reason")))
        except Exception as exc:
            self.calib_state = "failed"
            _log("calib", dict(error=f"{type(exc).__name__}: {exc}"))

    def _poll_calib(self):
        if self.calib_state != "running":
            return
        try:
            from src.engine.board_audit import board_audit, _camera_to_game
        except Exception:
            self.calib_state = "failed"
            return
        res = board_audit.last_result or {}
        if board_audit.state != "idle" or res.get("label") != "dart_calib":
            if time.time() - getattr(self, "_calib_t0", 0) > 20:
                self.calib_state = "failed"
                _log("calib", dict(error="timeout"))
            return
        pts = []
        for d in res.get("dots") or []:
            obs = d.get("observed_camera_xy")
            if not obs:
                continue
            back = _camera_to_game(*obs)
            if back is None:
                continue
            gx, gy = d["game_xy"]
            pts.append((gx, gy, back[0] - gx, back[1] - gy))
        self.calib_pts = pts
        self.calib_state = "done" if len(pts) >= 6 else "failed"
        if pts:
            import statistics as st
            mags = [math.hypot(p[2], p[3]) for p in pts]
            _log("calib", dict(dots=len(pts), median_px=round(st.median(mags), 3), max_px=round(max(mags), 3),
                               mean_dx=round(st.mean(p[2] for p in pts), 3), mean_dy=round(st.mean(p[3] for p in pts), 3),
                               used=self.calib_state == "done", dir=res.get("dir")))

    def corr(self, g):
        """Game XY measured by the camera -> corrected by the local projected-dot residuals (IDW of nearest 4)."""
        if g is None or not getattr(self, "calib_pts", None) or self.calib_state != "done":
            return g
        near = sorted(self.calib_pts, key=lambda p: (p[0] - g[0]) ** 2 + (p[1] - g[1]) ** 2)[:4]
        ws = [1.0 / max(1.0, math.hypot(p[0] - g[0], p[1] - g[1])) ** 2 for p in near]
        dx = sum(w * p[2] for w, p in zip(ws, near)) / sum(ws)
        dy = sum(w * p[3] for w, p in zip(ws, near)) / sum(ws)
        return (g[0] - dx, g[1] - dy)

    def _start_prepare(self, quick, reason=""):
        self.phase = "prepare"
        self._prepare_since = time.time()
        self.prepare_reason = reason
        try:
            from src.engine.illum_assist import illum_assist
            if self.illum_assist == "scan":
                illum_assist.reset(quick=quick)
                self._seq = illum_assist.seq
        except Exception:
            pass

    # ------------------------------------------------------------------ inputs (other threads -> queue)
    def _on_hit(self, hit):
        with self._lock:
            self._q.append(("hit", dict(game_xy=(float(hit.game_x), float(hit.game_y)),
                                        shot_id=getattr(hit, "shot_id", None), sim=bool(getattr(hit, "is_simulated", False)),
                                        ts=float(getattr(hit, "timestamp", 0) or time.time()))))

    def _on_bus(self, message):
        try:
            ev, d = message.get("event"), message.get("data") or {}
        except AttributeError:
            return
        if ev != "physical.object_result" or not d.get("final", True):
            return
        with self._lock:
            self._q.append(("result", dict(shot_id=d.get("shot_id"), peak_ts=d.get("peak_ts"), status=d.get("status"),
                                           reason=d.get("reason"), follower=d.get("paired_follower_of"))))

    def _drain(self):
        with self._lock:
            q, self._q = self._q, []
        return q

    # ------------------------------------------------------------------ per-frame logic
    def _update_focus(self):
        """Where the player most likely aims: the hinted field, else the bull (everyone starts at the centre).
        Only the illumination order and tie-breaks use it - it never creates a hit (Jimmy 2026-11-26)."""
        if self.game is None or self.game.finished:
            return
        tgt = self.game.hint_target() if self.game.opts.hints else None
        fx, fy = R.field_center_mm(tgt) if tgt else (0.0, 0.0)
        gx, gy = self.to_game(fx, fy)
        rmax = R.BOARD_R_MM + math.hypot(fx, fy) + 5.0
        self.illum_focus = (gx, gy, self.ppm[0], self.ppm[1], rmax)
        self.focus_mm = (fx, fy)

    def update(self, dt):
        now = time.time()
        if self.accepting():
            self._update_focus()                # frozen while a dart is measured (the engine reads it at pass start)
        if not (self.pending is not None and not self.pending.get("dense_done")):
            self.vclock += dt
        if self.phase == "between" and now >= self.between_until:
            self._end_between()
        if self.phase == "prepare":
            self._update_prepare(now)
        self._watch_peaks()
        for kind, d in self._drain():
            self._on_input(kind, d, now)
        if self.phase == "play" and self.pending:
            self._poll_scan()
            self._maybe_decide(now)
        if (self.phase == "play" and self._cpu_turn() and self.pending is None and self.confirm is None
                and now >= self._ready_at and now >= self._cpu_next):
            self._cpu_throw(now)
        if self.show and self.vclock > self.show["until"]:
            self.show = None                     # banners live on the chalkboard (off the board): not a board change
        if any(MARK_HOLD_S <= self.vclock - m[2] <= MARK_HOLD_S + MARK_FADE_S + 0.1 for m in self.review_marks):
            self.vis_changes.append(now)                 # a marker is fading this frame
        self.vis_changes = [t for t in self.vis_changes if t > now - 10]

    def _end_between(self):
        self.show = None
        marked = bool(getattr(self, "_mark_required", False))
        if marked:
            n = len(self.known_holes)
            self.known_holes = []                    # the board was patched: no old holes to account for
            self.review_marks = []
            _log("marked", dict(forgot_known_holes=n))
        self._mark_required = False
        if self._cpu_turn():
            # the computer needs no scan reference; the humans' next turn always gets a full one (after its turn)
            self.phase = "play"
            self._ready_at = time.time() + 0.3
            self._cpu_next = time.time() + 2.0
            self.show = dict(text=self.game.player.name, sub="kastar", until=self.vclock + 2.0, big=True)
            return
        move = self.setup.get("move", 0) % len(MOVES)
        if move in (0, 1) and self._nudge_board(quick=False, reason="markera" if marked else "flytt"):
            return
        # no move: a new full reference anyway (hands may have been on the paper - patching)
        self._start_prepare(quick=False, reason="markera" if marked else "")

    def _update_prepare(self, now):
        self._poll_calib()
        if getattr(self, "calib_state", "off") == "running":
            return                                   # the scan reference waits for the dots (engine does too)
        if self.illum_assist != "scan":
            self.phase = "play"
            return
        try:
            from src.engine.illum_assist import illum_assist
            ready = illum_assist.ref_checked
        except Exception:
            ready = True
        if ready:
            self.phase = "play"
            self._ready_at = now + 0.3
            self.message = ""
            if self.game is not None and not self.game.finished:
                cpu = self._cpu_turn()
                self.show = dict(text=self.game.player.name, sub="kastar" if cpu else "skjut",
                                 until=self.vclock + 2.5, big=True)
                self._cpu_next = now + 2.0
            _log("ready", dict(prepare_s=round(now - self._prepare_since, 1)))
            try:
                from src.engine.illum_assist import illum_assist
                self._seq = illum_assist.seq
            except Exception:
                pass
        elif now - self._prepare_since > (180 if getattr(self, "prepare_reason", "") == "markera" else 45):
            # never switch the second witness off silently; the operator may choose to (S)
            self.message = "Mätranden blir inte klar – S = spela utan den"

    def accepting(self) -> bool:
        return (self.phase == "play" and self.pending is None and self.confirm is None
                and self.game is not None and not self.game.finished and time.time() >= self._ready_at
                and not self._cpu_turn() and _scan_idle(self.illum_assist))

    # ------------------------------------------------------------------ computer player (engine virtual shooter)
    def _cpu_turn(self) -> bool:
        g = self.game
        return g is not None and not g.finished and g.current in getattr(self, "cpu", {})

    def _cpu_sigma(self, shooter) -> float:
        """Fixed level, or "Jämn match": the spread whose simulated average equals the humans' measured average."""
        if not getattr(self, "cpu_even", False):
            return shooter.sigma_mm
        hum = [p for i, p in enumerate(self.game.players) if i not in self.cpu]
        darts = sum(p.darts_thrown for p in hum)
        pts = sum(p.points_scored for p in hum)
        # shrink toward the "Pub" level: one lucky first turn (140) must not turn the computer into a pro
        # (projected test 2026-11-27: sigma 5 mm after the human's first turn).  CPU_PRIOR_DARTS pseudo-darts.
        prior = VS.LEVELS[2][2]
        avg = 3.0 * (pts + CPU_PRIOR_DARTS * prior / 3.0) / (darts + CPU_PRIOR_DARTS)
        return VS.sigma_for_average(avg)

    def _cpu_throw(self, now):
        """One computer dart: aim like a sensible player, land with the level's scatter.  Never a camera hit."""
        g = self.game
        shooter = self.cpu[g.current]
        shooter.sigma_mm = self._cpu_sigma(shooter)
        tgt = g.aim_target() or R.Dart(20, 3)
        shot = shooter.shoot(R.field_center_mm(tgt))
        c = R.classify(*shot["land"])
        gxy = self.to_game(*shot["land"])
        _log("cpu", dict(player=g.current, name=shooter.name, aim=tgt.label, aim_mm=[round(v, 2) for v in shot["aim"]],
                         land_mm=[round(v, 2) for v in shot["land"]], sigma=shot["sigma"], seed=shot["seed"],
                         n=shot["n"], dart=c.dart.label))
        self._cpu_next = now + CPU_DART_S
        self._apply(c.dart, gxy, auto=True, virtual=True)

    def _on_input(self, kind, d, now):
        if self.phase != "play" or self.game is None or self.game.finished:
            return
        if self._cpu_turn():
            self._intrusion(d)
            return
        if kind == "result":
            if d.get("follower"):
                return
            if self.pending and self.pending.get("shot_id") == d.get("shot_id"):
                self.pending["dense_status"] = d.get("status")
                self.pending["dense_done"] = True
                if d.get("peak_ts"):
                    self.pending["peak_ts"] = float(d["peak_ts"])      # the audio peak (HitEvent.timestamp is later)
                return
            if self.pending or self.confirm or now < self._ready_at or self._cpu_turn():
                self._intrusion(d)
                return
            self._new_pending(now, shot_id=d.get("shot_id"), peak_ts=d.get("peak_ts"))
            self.pending["dense_status"] = d.get("status")
            self.pending["dense_done"] = True
        elif kind == "hit":
            if d["sim"]:
                # mouse / simulated input: the XY is exact by definition (development & demo)
                if self.accepting():
                    self._new_pending(now, shot_id=d["shot_id"], peak_ts=d["ts"])
                    self.pending.update(dense_xy=d["game_xy"], dense_done=True, sim=True)
                return
            if self.pending and (self.pending.get("shot_id") in (None, d["shot_id"])):
                self.pending["shot_id"] = d["shot_id"]
                self.pending["dense_xy"] = d["game_xy"]
                return
            if self.pending or self.confirm:
                self._intrusion(d)
                return
            self._new_pending(now, shot_id=d["shot_id"], peak_ts=d["ts"])
            self.pending["dense_xy"] = d["game_xy"]

    def _watch_peaks(self):
        """Every physical shot must be accounted for, also ones the engine blocks during a scan pass."""
        pk = _last_peak_ts()
        if pk <= self._last_peak + 0.15:          # same burst (muzzle + impact follower 64-97 ms)
            self._last_peak = max(self._last_peak, pk)
            return
        self._last_peak = pk
        if self.phase in ("between", "prepare") and self.game is not None and not self.game.finished:
            # a shot during the marking pause / reference sweep cannot be measured: say so, never lose it silently
            self.stats["stray"] += 1
            self.show = dict(text="Vänta!", sub="skottet räknades inte", until=self.vclock + 3.0, big=True)
            _log("shot_while_waiting", dict(peak_ts=pk, phase=self.phase))
            return
        if self.phase != "play" or self.game is None or self.game.finished:
            return
        p = self.pending
        if p is not None and p.get("peak_ts") and abs(pk - float(p["peak_ts"])) <= 0.25:
            return
        if p is None and self._accepting_shot():
            return                                 # a normal new dart; its result/hit follows
        self.stats["stray"] += 1
        if p is not None:
            p["intrusion"] = True
        else:
            self._stray = True                     # a hole we did not measure: the next dart is not trustworthy
        if p is None and self._cpu_turn():
            self.show = dict(text="Vänta!", sub=f"{self.game.player.name} kastar – skottet räknades inte",
                             until=self.vclock + 3.0, big=True)
            self._cpu_next = max(self._cpu_next, time.time() + 3.0)
        _log("stray_shot", dict(peak_ts=pk, pending=bool(p), cpu_turn=self._cpu_turn()))

    def _accepting_shot(self) -> bool:
        """Like accepting(), but the engine may already have queued THIS shot for its scan (illum_assist.pending is
        filled in the render step, before the game's next update sees the peak) - 2026-11-26 real dart: the
        follower peak of the first real shot was taken as a stray shot."""
        return (self.phase == "play" and self.pending is None and self.confirm is None
                and self.game is not None and not self.game.finished and time.time() >= self._ready_at
                and not self._cpu_turn() and _scan_idle(self.illum_assist, ignore_pending=True))

    def _intrusion(self, d):
        """A shot while another dart is still being measured: the current dart can no longer be trusted."""
        if self.pending:
            self.pending["intrusion"] = True
        _log("intrusion", d)

    def _new_pending(self, now, shot_id, peak_ts):
        stray, self._stray = self._stray, False
        self.pending = dict(stray=stray, shot_id=shot_id, peak_ts=peak_ts, t=now, dense_xy=None, dense_done=False,
                            dense_status=None, scan=None, scan_done=self.illum_assist != "scan", intrusion=False)

    def _poll_scan(self):
        if self.pending["scan_done"]:
            return
        try:
            from src.engine.illum_assist import illum_assist
            self._seq, res = illum_assist.results_since(self._seq)
        except Exception:
            self.pending["scan_done"] = True
            return
        self._scan_buf = (getattr(self, "_scan_buf", []) + [r for r in res if r.get("kind") == "measure"])[-20:]
        if not self.pending.get("dense_done"):
            return                                   # the audio peak time is known once the dense result is in
        pk = float(self.pending.get("peak_ts") or 0)
        for r in self._scan_buf:
            if r.get("peak_ts") and abs(float(r["peak_ts"]) - pk) <= 0.5:
                self.pending["scan"] = r
                self.pending["scan_done"] = True
                self._scan_buf.remove(r)
                break

    def _maybe_decide(self, now):
        p = self.pending
        age = now - p["t"]
        dense_ready = p["dense_done"] or age > DENSE_TIMEOUT_S
        scan_ready = p["scan_done"] or age > SCAN_TIMEOUT_S
        if not (dense_ready and scan_ready):
            return
        self.pending = None
        self._decide(p)

    # ------------------------------------------------------------------ decision
    def _decide(self, p):
        self._cur_shot = (p.get("shot_id"), p.get("peak_ts"))
        if p.get("dense_xy") is not None and not p.get("sim") and not p.get("_corrected"):
            p["dense_raw"] = p["dense_xy"]
            p["dense_xy"] = self.corr(p["dense_xy"])
        p["_corrected"] = True
        holes = []
        scan_err = None
        if self.illum_assist == "scan":
            r = p.get("scan")
            if r is None:
                scan_err = "scan_missing"
            elif r.get("error"):
                scan_err = "scan_error"
            else:
                holes = [self.corr(tuple(h["game_xy"])) for h in r.get("holes") or [] if h.get("game_xy")]
                # a hole the scan did not measure before (a shot during preparation / a missing pass) shows up again:
                # drop holes at the position of an already decided dart (2026-11-26 real: bull came back as "new")
                known = getattr(self, "known_holes", [])
                kept = [h for h in holes if all(math.hypot(*(a - b for a, b in zip(self.to_mm(*h), self.to_mm(*k))))
                                                > AGREE_MM for k in known)]
                if len(kept) < len(holes):
                    p["scan_known_dropped"] = len(holes) - len(kept)
                holes = kept
                # recurring scan-only "holes" at the same wall spot (a tape edge that moves, 2026-11-26: game xy
                # ~(612, 306) five times) never count as a single witness
                noisy = [h for h in holes if self._noisy_spot(h)]
                if noisy and not p.get("dense_xy"):
                    p["scan_noisy_dropped"] = len(noisy)
                    holes = [h for h in holes if h not in noisy]
        dense = p.get("dense_xy")
        if dense is not None and holes:
            for h in holes:
                if math.hypot(*(a - b for a, b in zip(self.to_mm(*h), self.to_mm(*dense)))) > 30.0:
                    self._noisy_note(h)          # the dense witness saw this dart elsewhere: a false scan spot
        pk = float(p.get("peak_ts") or 0)
        if dense is not None and not p.get("sim") and any(pk - 0.45 <= t <= pk + 1.25 for t in self.vis_changes):
            p["dense_untrusted"] = "picture changed around the shot"      # a fading marker/banner can look like a hole
            dense = None
        dense_off_board = False
        if dense is not None and math.hypot(*self.to_mm(*dense)) > R.BOARD_R_MM:
            dense, dense_off_board = None, True          # outside the board is a miss (Jimmy 2026-11-26)
        scan_ok = self.illum_assist == "scan" and scan_err is None and (p.get("scan") or {}).get("valid", False)
        reason, xy_mm, u = None, None, U_MM
        if p.get("sim"):
            xy_mm, u = self.to_mm(*dense), 0.0
        elif p.get("intrusion"):
            reason = "Flera skott under mätningen"
        elif p.get("stray"):
            reason = "Ett skott utanför tur har inte mätts"
        elif self.illum_assist == "scan" and scan_err is None and not (p.get("scan") or {}).get("valid", False):
            reason = "Mätranden fick för lite ljus"
        elif len(holes) > 1:
            reason = "Flera nya hål"
            if dense:
                xy_mm = self.to_mm(*dense)
        elif holes and dense:
            a, b = self.to_mm(*holes[0]), self.to_mm(*dense)
            if math.hypot(a[0] - b[0], a[1] - b[1]) > AGREE_MM:
                reason = "Mätningarna skiljer sig"
                xy_mm = a
            else:
                xy_mm = a
        elif holes or dense:
            # one witness only: never automatic (Codex 2026-11-26) until single-witness accuracy is validated
            xy_mm = self.to_mm(*(holes[0] if holes else dense))
            reason = "Bara en mätning hittade hålet" if self.illum_assist == "scan" else None
            u = 2 * U_MM
        elif scan_ok and self._hole_in_hole(p):
            return
        elif scan_ok:
            # the whole lit board was measured and neither witness has a hole on it: the shot missed the board
            rec = dict(shot_id=p.get("shot_id"), peak_ts=p.get("peak_ts"), dense_status=p.get("dense_status"),
                       dense_off_board=dense_off_board, dart="Miss", player=self.game.current,
                       turn_dart=len(self.game.turn_darts) + 1)
            # never certain: a pellet into/against an old hole or a paper flap shows no new hole either
            # (2026-11-26 real: dart 2 at the bull scored Miss; the hole opened only with dart 3 next to it)
            rec["known_holes_near"] = len(self.known_holes)
            if not dense_off_board:
                # Jimmy 2026-11-27 game night: darts on the white wire / in old holes scored "Miss" although they hit
                # (board audits: real holes nobody measured).  No evidence of a miss = no score: the dart is not
                # counted and the player throws again.  A hole seen OFF the board (dense) is still a real Miss.
                rec["dart"] = None
                _log("no_hole_reshoot", rec)
                self.stats["reshoot"] += 1
                self.message = "Hittade inget hål – skjut igen"
                self.show = dict(text="Hittade inget hål", sub="skjut igen", until=self.vclock + 4.0, big=True)
                self._ready_at = time.time() + 1.0
                return
            _log("auto_miss", rec)
            self.stats["uncertain"] += 1
            self._apply(R.MISS, None, auto=True, uncertain=True,
                        cands=[R.MISS, R.Dart(25, 2), R.Dart(25, 1)] + [R.Dart(n, m) for n in (20, 1, 5) for m in (1, 3)])
            return
        else:
            reason = "Inget hål hittades"
        on = (p.get("scan") or {}).get("onset") or {}
        if on.get("used") and on.get("game_xy") and (reason is not None or xy_mm is None):
            # one shot, several new spots: the one that darkened first is the pellet (tape/paper moved later)
            xy_mm = self.to_mm(*self.corr(tuple(on["game_xy"])))
            p["onset_used"] = True
        if xy_mm is None and (holes or dense):
            fm = getattr(self, "focus_mm", (0.0, 0.0))
            src = dense if dense else min(holes, key=lambda h: math.hypot(self.to_mm(*h)[0] - fm[0],
                                                                         self.to_mm(*h)[1] - fm[1]))  # tie-break: aim
            if dense and holes:
                near = min(holes, key=lambda h: math.hypot(h[0] - dense[0], h[1] - dense[1]))
                if math.hypot(*(a - b for a, b in zip(self.to_mm(*near), self.to_mm(*dense)))) <= AGREE_MM:
                    src = near                                        # the scan centroid of THIS hole
            xy_mm = self.to_mm(*src)                                  # for the operator's candidate list only
        cands = []
        if xy_mm is not None:
            c = R.classify(*xy_mm)
            cands = self._candidates(xy_mm, max(u, 2 * U_MM))
            if reason is None and c.margin_mm < u:
                reason = "Nära tråden"
        rec = dict(shot_id=p.get("shot_id"), peak_ts=p.get("peak_ts"), dense_xy=dense, dense_status=p.get("dense_status"),
                   onset=on or None, onset_used=bool(p.get("onset_used")),
                   scan_holes=holes, scan_err=scan_err, xy_mm=xy_mm, u=u, reason=reason,
                   cands=[d.label for d in cands], player=self.game.current, turn_dart=len(self.game.turn_darts) + 1)
        if reason is None:
            dart = R.classify(*xy_mm).dart
            rec["dart"] = dart.label
            _log("auto", rec)
            self.stats["auto"] += 1
            self._apply(dart, self.to_game(*xy_mm), auto=True,
                        cands=self._candidates(xy_mm, 2 * U_MM) + [R.MISS])
        elif self.setup.get("ask"):
            self.stats["unknown"] += 1
            _log("unknown", rec)
            self.confirm = dict(rec=rec, cands=cands or [R.MISS], idx=None,
                                xy=None if xy_mm is None else self.to_game(*xy_mm))
        else:
            # Jimmy 2026-11-26: no question per dart.  Score the best estimate, mark it "?" (Backspace undoes).
            best = cands[0] if cands else R.MISS
            rec["dart"] = best.label
            self.stats["uncertain"] += 1
            _log("uncertain", rec)
            self._apply(best, None if xy_mm is None else self.to_game(*xy_mm), auto=True, uncertain=True,
                        cands=cands + [R.MISS])

    def _hole_in_hole(self, p) -> bool:
        """No new hole anywhere on the lit board, but a small change at a known hole: the pellet went through the
        old hole (Jimmy 2026-11-27).  Scored at the old hole's field, always "?".  A change away from every known
        hole is a faint new hole, scored there, also "?".  Returns True when it decided the dart."""
        scan = p.get("scan") or {}
        # only changes ON the board (the camera crop also sees a margin around it: 2026-11-27 projected test found
        # changes at the viewport edge that are no hole at all)
        qc = [q for q in (scan.get("quiet_change") or []) if q.get("game_xy")
              and math.hypot(*self.to_mm(*self.corr(tuple(q["game_xy"])))) <= R.DOUBLE_OUT_MM + 5.0]
        # lit photos of the known holes: the clearest change wins (only above the conservative floor)
        grown = [w for w in (scan.get("watch") or []) if w.get("peak", 0) >= WATCH_PEAK and w.get("mass", 0) >= WATCH_MASS]
        if grown:
            w = max(grown, key=lambda w: w["mass"])
            qc = [dict(game_xy=w["game_xy"], via="lit_photo", peak=w["peak"], mass=w["mass"])] + qc
        if not qc:
            return False
        fm = getattr(self, "focus_mm", (0.0, 0.0))
        best = None
        for q in qc:
            g = self.corr(tuple(q["game_xy"]))
            mm = self.to_mm(*g)
            near = [(math.hypot(*(a - b for a, b in zip(mm, self.to_mm(*k)))), k) for k in self.known_holes]
            near = [x for x in near if x[0] <= HIH_MM]
            if near:
                k = min(near)[1]
                cand = ("hole_in_hole", self.to_mm(*k), k)
            else:
                cand = ("faint_new_hole", mm, g)
            score = (0 if cand[0] == "hole_in_hole" else 1, math.hypot(cand[1][0] - fm[0], cand[1][1] - fm[1]))
            if best is None or score < best[0]:
                best = (score, cand)
        kind, mm, gxy = best[1]
        dart = R.classify(*mm).dart
        rec = dict(shot_id=p.get("shot_id"), peak_ts=p.get("peak_ts"), kind=kind, quiet_change=qc, xy_mm=list(mm),
                   dart=dart.label, player=self.game.current, turn_dart=len(self.game.turn_darts) + 1)
        self.stats["uncertain"] += 1
        _log("uncertain", dict(rec, reason="Hål i hål" if kind == "hole_in_hole" else "Svag ny fläck"))
        self._apply(dart, tuple(gxy), auto=True, uncertain=True,
                    cands=self._candidates(mm, 2 * U_MM) + [R.MISS])
        return True

    # ------------------------------------------------------------------ recurring false scan spots (persistent)
    def _noisy_path(self):
        return STATE_DIR / "dart_noisy_spots.json"

    def _noisy_load(self):
        if getattr(self, "_noisy", None) is None:
            try:
                self._noisy = json.loads(self._noisy_path().read_text())
            except Exception:
                self._noisy = []
        return self._noisy

    def _noisy_spot(self, g):
        return any(math.hypot(g[0] - n["x"], g[1] - n["y"]) <= NOISY_PX and n["count"] >= 2 for n in self._noisy_load())

    def _noisy_note(self, g):
        """A scan hole that the dense witness did not confirm, far from it: remember the wall spot."""
        spots = self._noisy_load()
        for n in spots:
            if math.hypot(g[0] - n["x"], g[1] - n["y"]) <= NOISY_PX:
                n["count"] += 1
                n["t"] = time.time()
                break
        else:
            spots.append(dict(x=round(g[0], 1), y=round(g[1], 1), count=1, t=time.time()))
        try:
            STATE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = self._noisy_path().with_suffix(".tmp")
            tmp.write_text(json.dumps(spots[-200:]))
            tmp.replace(self._noisy_path())
        except Exception:
            pass

    def _candidates(self, xy_mm, r):
        out = [R.classify(*xy_mm).dart]
        for k in range(24):
            a = 2 * math.pi * k / 24
            d = R.classify(xy_mm[0] + r * math.cos(a), xy_mm[1] + r * math.sin(a)).dart
            if d not in out:
                out.append(d)
        return out

    @property
    def illum_watch_points(self):
        """Known holes for the engine's lit before/after 'photos' (hole-in-hole evidence)."""
        return list(getattr(self, "known_holes", []))[-60:]

    def _apply(self, dart, game_xy, auto, uncertain=False, cands=None, virtual=False):
        sid, pk = getattr(self, "_cur_shot", (None, None))
        if not virtual:
            self.last_dart = dict(cands=list(cands or [dart]), xy=game_xy, dart=dart, shot_id=sid, peak_ts=pk)
        self._cur_shot = (None, None)
        if game_xy is not None and not virtual:
            self.known_holes.append(tuple(game_xy))          # a computer dart makes no hole
        g = self.game
        before = g.current
        points = (0 if g.opts.mode == "x01" and not g.player.opened and not dart.is_double else dart.points)
        ev = g.throw(dart)
        self.turn_marks.append((game_xy, dart.label + ("?" if uncertain else ""), self.vclock, points))
        if virtual:
            # the computer's darts are drawn as they land (no hole to detect during its turn)
            self.review_marks = [(m[0], m[1], self.vclock, m[3]) for m in self.turn_marks]
        idx = len(self.turn_marks) - 1
        if uncertain:
            self.turn_uncertain.add(idx)
        # NOT "current changed": with one player the turn passes to the same player (2026-11-26 bug)
        turn_over = ev in ("turn_over", "leg_won", "game_won", "bust", "checked_out", "leg_draw", "game_drawn")
        if turn_over:
            # Jimmy 2026-11-26: nothing on the board while throwing; after the last dart show all darts + a summary,
            # then they fade out (MARK_HOLD_S).  The chalkboard updates after every dart.
            labels = [m[1] for m in self.turn_marks]
            pts = 0 if ev == "bust" else sum(m[3] for m in self.turn_marks)
            text = {"bust": "BUST!", "leg_won": "Leg vunnet!", "game_won": "Vinst!", "checked_out": "Utgång!",
                    "leg_draw": "Oavgjort – nytt leg", "game_drawn": "Oavgjort!"}.get(ev, f"{pts} poäng")
            sub = " · ".join(labels)
            n_unc = len(self.turn_uncertain)
            if n_unc:
                sub += f"  ({n_unc} osäker{'a' if n_unc > 1 else ''} – Backspace ångrar)"
            self.review_marks = [(m[0], m[1], self.vclock, m[3]) for m in self.turn_marks]
            self.show = dict(text=text, sub=sub, until=self.vclock + MARK_HOLD_S)
            self.turn_marks = []
            self.turn_uncertain = set()
        else:
            # Jimmy 2026-11-26: show the score of every dart at once, big (on the chalkboard - never over the board)
            lab = dart.label + ("?" if uncertain else "")
            self.show = dict(text=lab, sub=f"{points} poäng" if (dart.mult > 1 and dart.number != 25) or points != dart.points else "",
                             until=self.vclock + 3.0, big=True)
        self.vis_changes.append(time.time())           # markers / scoreboard / banner changed now
        self._ready_at = time.time() + 1.0
        if ev == "leg_won" and self.illum_assist == "scan":
            pass   # board and reference stay valid across legs
        if ev in ("game_won", "game_drawn"):
            self.phase = "over"
            self.show = None                     # the big winner / draw banner says it all (no half-hidden panel)
            _log("game_over", dict(winner=g.winner, drawn=g.game_drawn, stats=self.stats))
        elif turn_over:
            nxt = g.players[g.current].name
            mm = self._mark_mode()
            round_done = g.current == g.leg_starter or ev in ("leg_won", "leg_draw")
            # nothing to patch after a computer turn (no holes); "every round" still marks the humans' holes
            required = (mm == 0 and not virtual) or (mm == 1 and round_done and len(self.known_holes) > 0)
            self.phase = "between"
            self._mark_required = required
            _log("turn_end", dict(next=nxt, ev=ev, mark_required=required))
            if required:
                # Jimmy 2026-11-27: mark (patch) before the next player - assumed done, no key press.  After a
                # short pause the game forgets every known hole and takes a full new reference; the scan's null
                # control only passes when two sweeps see the same board, i.e. when the patching is finished and
                # nobody stands at the board any more.  Then "Spelare N - skjut".
                self.between_until = time.time() + MARK_MIN_S
                self.between_text = f"Markera tavlan. Därefter {nxt}"
            else:
                optional = mm == 2
                self.between_until = time.time() + (MARK_PAUSE_S if optional else 2.0)
                self.between_text = (f"Markera. Därefter {nxt}" if optional else f"Därefter {nxt}")
            if ev == "checked_out":
                # equal turns: the rest of the round may still answer (Jimmy 2026-11-27)
                self.between_text += " – sista chansen"
        elif self.setup.get("move", 0) % len(MOVES) == 0 and self.phase == "play" and not virtual:
            self._nudge_board(quick=True)

    # ------------------------------------------------------------------ keys
    @property
    def voice_commands(self):
        """Voice opts into navigation only; physical decisions remain keyboard-only."""
        if self.confirm is not None or self.pending is not None:
            return {}
        if getattr(self, "show_rules", False):
            return {"fortsätt": "return", "tillbaka": "return"}
        if self.phase == "setup":
            key = self.setup_rows()[self.setup_row % len(self.setup_rows())][2]
            commands = {"upp": "up", "ner": "down", "nästa sida": "tab", "regler": "r"}
            if getattr(self, "setup_page", 0):
                commands["tillbaka"] = "previous_page"
                commands["föregående sida"] = "previous_page"
            if key not in ("scan", "calib", "ask"):
                commands.update({"vänster": "left", "höger": "right", "starta": "return", "välj": "return"})
            commands.update({name + " spelare": str(i) for i, name in enumerate(
                ("en", "två", "tre", "fyra", "fem", "sex"), 1)})
            return commands
        if self.phase == "over":
            return {"nytt spel": "return", "regler": "r"}
        # No pause-skipping: marking and physical settling must finish normally.
        return {}

    def voice_previous_page(self):
        if self.phase == "setup" and getattr(self, "setup_page", 0) and not getattr(self, "show_rules", False):
            self._change("page", -1)

    def handle_event(self, event):
        if event.type != pygame.KEYDOWN:
            return None
        k = event.key
        if getattr(self, "show_rules", False):
            self.show_rules = False                    # any key closes the rules page
            return None
        if k == pygame.K_r and self.phase in ("setup", "over"):
            self.show_rules = True                     # only outside play: a panel over the board disturbs detection
            return None
        if self.phase == "setup":
            rows = self.setup_rows()
            self.setup_row %= len(rows)
            if k == pygame.K_UP:
                self.setup_row = (self.setup_row - 1) % len(rows)
            elif k == pygame.K_DOWN:
                self.setup_row = (self.setup_row + 1) % len(rows)
            elif k in (pygame.K_LEFT, pygame.K_RIGHT):
                self._change(rows[self.setup_row][2], -1 if k == pygame.K_LEFT else 1)
            elif pygame.K_1 <= k <= pygame.K_6:
                self.setup["players"] = k - pygame.K_0
                self.setup["cpu"] = min(self.setup.get("cpu", 0), self.setup["players"])
            elif k == pygame.K_TAB:
                self._change("page", 1)
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                if rows[self.setup_row][2] in ("page", "rules"):
                    self._change(rows[self.setup_row][2], 1)
                else:
                    self._start_game()
            return None
        if self.phase == "over":
            if k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.phase = "setup"
                self.game = None
                self.illum_assist = "off"
            elif k == pygame.K_BACKSPACE and self.game and self.game.undo():
                self.phase = "play"
            return None
        if self.confirm is not None:
            c = self.confirm
            if k in (pygame.K_LEFT, pygame.K_UP):
                c["idx"] = (len(c["cands"]) - 1) if c["idx"] is None else (c["idx"] - 1) % len(c["cands"])
            elif k in (pygame.K_RIGHT, pygame.K_DOWN):
                c["idx"] = 0 if c["idx"] is None else (c["idx"] + 1) % len(c["cands"])
            elif k in (pygame.K_RETURN, pygame.K_KP_ENTER) and c["idx"] is not None:   # explicit choice only
                dart = c["cands"][c["idx"]]
                self._manual(dart, c)
            elif k == pygame.K_m:
                self._manual(R.MISS, c)
            elif k == pygame.K_r:
                self.stats["reshoot"] += 1
                if c.get("xy") is not None:
                    self.known_holes.append(tuple(c["xy"]))        # the hole stays on the paper
                _log("reshoot", dict(rec=c["rec"]))
                self.confirm = None
                self.message = "Skottet räknades inte – skjut igen"
                self._ready_at = time.time() + 0.6
            return None
        if self.phase == "between" and k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            self.between_until = 0.0
            return None
        if self.phase == "prepare" and k == pygame.K_s:
            self.illum_assist = "off"
            self.phase = "play"
            self.message = "Spelar utan mätrand"
            _log("scan_off_by_operator", {})
            return None
        if self.phase in ("play", "between", "prepare"):
            if k in (pygame.K_BACKSPACE, pygame.K_k) and self.phase == "between":
                self.phase = "play"                 # undo/correct during the marking pause reopens the turn
                self.between_until = 0.0
            if k == pygame.K_BACKSPACE and self.game and self.game.undo():
                if not self.turn_marks and self.review_marks:
                    # undo across the turn boundary: the finished turn is open again without its last dart
                    self.turn_marks = [(m[0], m[1], self.vclock, m[3]) for m in self.review_marks]
                    self.turn_uncertain = {i for i, m in enumerate(self.turn_marks) if m[1].endswith("?")}
                    self.review_marks = []
                if self.turn_marks:
                    self.turn_marks.pop()
                self.turn_uncertain.discard(len(self.turn_marks))
                self.vis_changes.append(time.time())
                _log("undo", {})
                self.show = dict(text="Ångrad", sub="", until=self.vclock + 1.5)
            elif k == pygame.K_k and getattr(self, "last_dart", None) and self.game and self.game.turn_darts is not None:
                ld = self.last_dart
                if self.game.undo():
                    if not self.turn_marks and self.review_marks:
                        self.turn_marks = [(m[0], m[1], self.vclock, m[3]) for m in self.review_marks]
                        self.review_marks = []
                    if self.turn_marks:
                        self.turn_marks.pop()
                    self.turn_uncertain.discard(len(self.turn_marks))
                    cands = []
                    for d in ld["cands"]:
                        if d not in cands:
                            cands.append(d)
                    self.confirm = dict(rec=dict(reason="", title="Rätta pilen", shot_id=ld.get("shot_id"),
                                                 peak_ts=ld.get("peak_ts"), was=ld["dart"].label), cands=cands,
                                        idx=0, xy=ld["xy"])
                    self.vis_changes.append(time.time())
                    _log("correct_open", dict(was=ld["dart"].label, cands=[d.label for d in cands]))
            elif k == pygame.K_m and self.accepting():
                self._manual(R.MISS, None)
        return None

    def _manual(self, dart, c):
        self.stats["manual"] += 1
        _log("manual", dict(dart=dart.label, rec=(c or {}).get("rec")))
        self.confirm = None
        self._apply(dart, (c or {}).get("xy"), auto=False)

    # ------------------------------------------------------------------ view model for graphics
    def scoreboard(self) -> dict:
        g = self.game
        o = g.opts
        title = {"x01": f"{o.start} · {dict(straight='Rak', double='Dubbel', master='Master')[o.out_rule]} ut"
                        + (" · Dubbel in" if o.in_rule == "double" else ""),
                 "cricket": "Cricket", "clock": "Jorden runt", "highscore": f"Högsta poäng · {o.rounds} rundor"}[o.mode]
        if o.legs > 1:
            title += f" · först till {o.legs}"
        players = []
        for i, p in enumerate(g.players):
            darts = ([d.label + ("?" if k in self.turn_uncertain else "") for k, d in enumerate(g.turn_darts)]
                     if i == g.current else [])
            score = p.score
            if o.mode == "clock":
                score = "Bull" if p.target > 20 else p.target
            players.append(dict(name=p.name, score=score, legs=p.legs, active=i == g.current and not g.finished,
                                darts_this_turn=darts, avg=round(p.average, 1),
                                marks=dict(p.marks) if o.mode == "cricket" else None,
                                last=" ".join(p.history[-1]) if p.history else ""))
        msg = self.message
        if g.finished:
            msg = (f"{g.players[g.winner].name} vinner!" if g.winner is not None else
                   "Oavgjort! " + " och ".join(g.players[i].name for i in g.game_drawn))
        elif self.phase == "between":
            msg = getattr(self, "between_text", "")
        elif self.phase == "prepare":
            msg = self.message or "Förbereder tavlan …"
        elif self.pending:
            msg = "Mäter …"
        elif self.confirm:
            msg = "Kontrollera pilen"
        else:
            msg = f"Pil {len(g.turn_darts) + 1} av 3" + (f" · runda {g.round}" if o.mode == "highscore" else "")
        # the suggested field glows softly while the game waits for the dart; it never changes during a measurement
        # updated at the decision (not when the next dart becomes allowed), so the glow never changes just before a shot
        tgt = g.hint_target() if (self.pending is None and self.confirm is None and self.phase == "play") else None
        return dict(title=title, players=players, hint=g.hint() if not g.finished else "", message=msg, mode=o.mode, legs_to_win=o.legs if o.legs > 1 else 0,
                    hint_target=None if tgt is None else (tgt.number, tgt.mult))

    # ------------------------------------------------------------------ render
    def render(self, screen):
        if GFX is None:
            return self._render_fallback(screen)
        if self._gfx is None:
            self._gfx = GFX.Graphics(self.viewport, self.ppm)
        self._gfx.draw(screen, self)

    def _render_fallback(self, screen):
        vp = self.viewport
        screen.fill((120, 120, 120), vp)
        f = pygame.font.Font(None, 28)
        y = vp.y + 20
        lines = ([f"{a}: {b}" for a, b, _ in self.setup_rows()] if self.phase == "setup"
                 else [self.scoreboard()["message"], self.scoreboard()["hint"]])
        for ln in lines:
            screen.blit(f.render(ln, True, (255, 255, 255)), (vp.x + 20, y))
            y += 30


def _last_peak_ts() -> float:
    try:
        from src.engine.audio.audio_peak_detector import audio_peak_detector
        return float(getattr(audio_peak_detector, "last_peak_ts", 0.0) or 0.0)
    except Exception:
        return 0.0


def _scan_idle(mode, ignore_pending=False) -> bool:
    if mode != "scan":
        return True
    try:
        from src.engine.illum_assist import illum_assist
        return illum_assist.state == "idle" and (ignore_pending or not illum_assist.pending)
    except Exception:
        return True


def create_game(game_root, viewport):
    return DartGame(game_root, viewport)
