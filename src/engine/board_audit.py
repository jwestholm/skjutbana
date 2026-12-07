"""Board audit: neutral white inspection images -> new real holes -> automatic ground truth for the shots since.

Measurement only.  It never changes a detector decision or a game award; it records what the engine decided and
compares that afterwards with the physical board.  Research consensus 2026-11-25
(docs/HIT_DETECTION_FOCUS_2026-11-25.md): every real session must label itself.

Usage
    send_command('boardAudit', {"label": "before"})     # projector shows white ~1.5 s, camera median, analysis
    send_command('boardAuditResult', {})                 # last finished audit (summary + paths)
    env SKJUTBANA_BOARD_AUDIT=1                          # games may call board_audit.request() at round
                                                         # boundaries (Snowmen: before the first and after the
                                                         # last shot).  Default off: nothing white appears.
Never during a live shot: request() refuses while an engine shot is younger than BUSY_S.

Each audit is saved under /data/skjutbana/board_audits/<YYYYmmdd>/<HHMMSS>_<label>/ :
    board_g.png        median green channel of the settled white frames (camera orientation as the app's ring)
    audit.json         new holes (camera/game xy, depth), the engine records since the previous audit and the match
New holes = dark in this audit and not dark in the previous audit (same camera geometry).  Shots and holes are matched
by camera distance; holes inside a frozen target (exact game shape when known) without an award are flagged
"possible missed hit" -- an operator still confirms; unknown is never counted as a miss.
"""
from __future__ import annotations

import json
import math
import os
import threading
import time
from pathlib import Path

ROOT = Path(os.environ.get("SKJUTBANA_BOARD_AUDIT_ROOT", "/data/skjutbana/board_audits"))
WHITE = (235, 235, 235)
SETTLE_S = 1.0          # projector + camera settle (a drawn change appears in frames received ~140 ms later)
FRAMES = 8
TIMEOUT_S = 4.0
BUSY_S = 2.5            # never start while an engine shot decision may still need frames
HOLE_THR = 8.0          # green-level darkening vs 31 px median; 12 missed two faint real holes (9, 14) on 2026-11-26, 6 picks noise
OLD_FRACTION = 0.45     # hole already present before if previous darkening >= this * new darkening
MATCH_PX = 12.0         # camera px between an engine coordinate and a hole
DOT_R = 3               # geometry-check dot radius (client px)
RECOVERY_S = 1.0
SWEEP_PX_S = 240.0      # display-latency sweep: bar speed (client px/s), 6 px wide, 3 s
SWEEP_W = 6
SWEEP_S = 3.0        # after the white image: camera frames still contain white -> no shot evidence
MAX_RECORDS = 5000


def enabled() -> bool:
    return os.environ.get("SKJUTBANA_BOARD_AUDIT", "0") == "1"


class BoardAudit:
    def __init__(self) -> None:
        self.state = "idle"            # idle | white | processing
        self.label = ""
        self.t0 = 0.0
        self.frames: list = []
        self.records: list[dict] = []  # engine records since the last audit
        self.last_result: dict | None = None
        self._last_shot_ts = 0.0
        self._subscribed = False
        self._lock = threading.Lock()
        self.prev_path: Path | None = None
        self.pattern = "white"
        self.origin = None
        self.geometry_centres = ()
        self.t_end = 0.0
        self.viewport = None
        self.on_done = None
        self.manual_pending = None

    # ------------------------------------------------------------------ API
    def request(self, label: str = "audit", viewport=None, on_done=None, pattern: str = "white",
                origin=None, *, grid=None, game_points=None) -> dict:
        """pattern 'white' = board audit; 'dots' = geometry check (dark dot grid over the game viewport, measurement
        of the camera->screen mapping against known projected positions; `origin` = viewport top-left in client px)."""
        if pattern == "white":
            self._subscribe()        # a geometry check is not an audit: never starts record retention
        if self.state != "idle":
            return {"started": False, "reason": "busy:" + self.state}
        busy = _unresolved_shot()
        if busy or time.time() - max(self._last_shot_ts, _last_peak_ts()) < BUSY_S:
            return {"started": False, "reason": busy or "recent_shot"}
        if pattern == "dots":
            grid = grid or getattr(self, "check_grid", None) or (10, 7, 0.5)
            self.geometry_centres = self._dot_centres(viewport, origin, grid, game_points)
        self.state, self.label, self.t0, self.frames = "white", str(label)[:40], time.time(), []
        self.viewport, self.on_done = viewport, on_done
        self.pattern, self.origin = pattern, origin
        print(f"[BOARD-AUDIT] start label={self.label}", flush=True)
        return {"started": True, "label": self.label}

    def request_when_ready(self, label: str, viewport=None) -> None:
        """Queue an audit; retried every frame until the engine has no open shot (e.g. ESC right after a shot)."""
        self.pending = (label, viewport, time.time())

    def request_manual(self, viewport=None) -> dict:
        """F9 waits for protected evidence, without replacing an automatic round audit.

        Repeated presses while waiting coalesce into one pending photograph.
        The direct request API keeps its existing busy/refusal contract.
        """
        self._subscribe()  # retain shot records even while an automatic audit has priority
        if self.manual_pending is not None:
            return {"started": False, "queued": True, "reason": "manual_already_pending"}
        if getattr(self, "pending", None) is not None:
            result = {"started": False, "reason": "automatic_audit_pending"}
        else:
            result = self.request("manual", viewport=viewport)
        if not result.get("started"):
            self.manual_pending = (viewport, time.time())
            return dict(result, queued=True)
        return result

    def _try_pending(self) -> None:
        p = getattr(self, "pending", None)
        manual = p is None and self.manual_pending is not None
        if manual:
            viewport, requested = self.manual_pending
            p = ("manual", viewport, requested)
        if p is None or self.state != "idle":
            return
        if time.time() - p[2] > 30.0:          # bound waiting without interrupting protected evidence
            if manual:
                self.manual_pending = None
                print("[BOARD-AUDIT] pending F9 expired after 30 s", flush=True)
            else:
                self.pending = None
            return
        if self.request(p[0], viewport=p[1]).get("started"):
            if manual:
                self.manual_pending = None
            else:
                self.pending = None

    @property
    def active(self) -> bool:
        return self.state == "white"

    def blocks(self, peak_ts: float) -> bool:
        """True when a shot's PRE/POST camera evidence could contain the inspection image (white or dots)."""
        if self.state == "white":
            return peak_ts >= self.t0 - 0.5
        if self.t_end <= 0.0:
            return False                      # no inspection has run in this process
        return self.t0 - 0.5 <= peak_ts <= self.t_end + RECOVERY_S

    def subscribe(self) -> None:
        """Start collecting engine records now (so a later audit can match the shots since this moment)."""
        self._subscribe()

    # ------------------------------------------------------------------ render (last step before flip)
    def render(self, screen) -> None:
        if self.state != "white":
            self._try_pending()
        if self.state != "white":
            return
        screen.fill(WHITE)
        if self.pattern == "sweep":
            import pygame
            ox, oy = self.origin
            w, h = self.viewport
            x = ox + ((time.time() - self.t0) * SWEEP_PX_S) % w     # no flashing: one dark bar moving steadily
            pygame.draw.rect(screen, (8, 8, 8), pygame.Rect(int(x) - SWEEP_W // 2, int(oy), SWEEP_W, int(h)))
            self._collect_sweep()
            return
        if self.pattern == "colors":
            import pygame
            for (x, y, w, h), rgb in self.color_patches():
                pygame.draw.rect(screen, rgb, pygame.Rect(int(x), int(y), int(w), int(h)))
        if self.pattern == "dots":
            import pygame
            for x, y in self.geometry_centres:
                pygame.draw.circle(screen, (8, 8, 8), (int(round(x)), int(round(y))), DOT_R)
        self._collect()

    def color_patches(self):
        """12 x 8 patches over the viewport; colours from a fixed seed set (white patch = 'white' run)."""
        if self.viewport is None or self.origin is None:
            return []
        import random as _r
        ox, oy = self.origin
        w, h = self.viewport
        pw, ph = w / 12.0, h / 8.0
        rng = _r.Random(int(getattr(self, "color_seed", 0)))
        levels = (0, 40, 80, 120, 160, 200, 235)
        out = []
        for j in range(8):
            for i in range(12):
                rgb = (235, 235, 235) if getattr(self, "color_seed", 0) < 0 else tuple(rng.choice(levels) for _ in range(3))
                out.append(((ox + i * pw, oy + j * ph, pw, ph), rgb))
        return out

    @staticmethod
    def _dot_centres(viewport, origin, grid, game_points):
        """Freeze the rendered client pixels for both presentation and later measurement."""
        if viewport is None or origin is None:
            return ()
        ox, oy = origin
        w, h = viewport
        if game_points is not None:
            if not isinstance(game_points, (list, tuple)):
                raise ValueError("points must be a list of viewport pixel pairs")
            centres = []
            for point in game_points:
                if (not isinstance(point, (list, tuple)) or len(point) != 2
                        or any(type(value) is not int for value in point)):
                    raise ValueError("each point must contain two integer viewport pixels")
                x, y = point
                if not (0 <= x < w and 0 <= y < h):
                    raise ValueError("point outside viewport")
                centres.append((round(ox + x), round(oy + y)))
            return tuple(centres)
        nx, ny, phase = grid
        if nx <= 0 or ny <= 0 or not math.isfinite(phase):
            raise ValueError("grid dimensions must be positive and phase finite")
        sx, sy = (w - 12) / float(nx), (h - 12) / float(ny)
        return tuple((round(ox + 6 + (i + phase) * sx), round(oy + 6 + (j + phase) * sy))
                     for j in range(ny) for i in range(nx))

    def _collect_sweep(self) -> None:
        now = time.time()
        try:
            from src.engine.camera.camera_manager import camera_manager
            ring = camera_manager.get_ring_snapshot()
        except Exception:
            ring = []
        have = {id(f) for f in self.frames}
        for f in ring:
            if f.timestamp >= self.t0 + 0.3 and id(f) not in have:
                self.frames.append(f)
                have.add(id(f))
        if now - self.t0 > SWEEP_S:
            frames, self.frames = self.frames, []
            self.state = "processing"
            self.t_end = now
            threading.Thread(target=self._process_sweep, args=(frames,), daemon=True, name="sweep").start()

    def _process_sweep(self, frames) -> None:
        out = {"label": self.label, "frames": len(frames)}
        try:
            out = analyse_sweep(frames, self.label, self.t0, self.origin, self.viewport)
        except Exception as exc:
            out["error"] = f"{type(exc).__name__}: {exc}"
        self.last_result = out
        print("[LATENCY-SWEEP] " + json.dumps(dict(label=self.label, dir=out.get("dir"), error=out.get("error"),
                                                   **(out.get("summary") or {}))), flush=True)
        self.state, self.pattern = "idle", "white"

    def _collect(self) -> None:
        now = time.time()
        try:
            from src.engine.camera.camera_manager import camera_manager
            ring = camera_manager.get_ring_snapshot()
        except Exception:
            ring = []
        have = {id(f) for f in self.frames}
        for f in ring:
            if f.timestamp >= self.t0 + SETTLE_S and id(f) not in have and len(self.frames) < FRAMES:
                self.frames.append(f)
                have.add(id(f))
        if len(self.frames) >= FRAMES or now - self.t0 > TIMEOUT_S:
            frames, self.frames = self.frames, []
            self.state = "processing"
            self.t_end = now
            with self._lock:
                records, self.records = self.records, []
            threading.Thread(target=self._process, args=(frames, records, self.label, self.viewport),
                             daemon=True, name="board-audit").start()

    # ------------------------------------------------------------------ engine records
    def _subscribe(self) -> None:
        if self._subscribed:
            return
        try:
            from src.engine.events import event_bus
            from src.engine.input.hit_input import hit_input
            event_bus.subscribe(self._on_event)
            hit_input.subscribe(self._on_hit)
            self._subscribed = True
        except Exception as exc:   # pragma: no cover - engine not importable in some tools
            print(f"[BOARD-AUDIT] subscribe failed: {exc}", flush=True)

    def _on_event(self, message) -> None:
        try:
            if message.get("event") != "physical.object_result":
                return
            d = message.get("data") or {}
        except AttributeError:
            return
        if d.get("final", True) is not True:
            return
        sid = d.get("shot_id")
        rec = dict(kind="object", shot_id=sid, t=time.time(), status=None, reason=None, object_id=None,
                   camera_xy=None, game_xy=None, gameplay_owner=d.get("gameplay_owner", True),
                   paired_follower_of=d.get("paired_follower_of"), regions=[],
                   dense_viewport="dense_shot_emitted" in d, dense_emitted=bool(d.get("dense_shot_emitted")))
        try:
            from src.engine.input.object_hit_v2223 import object_hit_registry_v2223 as reg
            snap = reg.snapshot_for_shot(int(sid))
            q = getattr(snap, "object_query", None)
            if q is not None:
                c = q.compact_record(gameplay=snap.object_gameplay, current=snap.object_current)
                dx = c.get("diagnostic_xy") or {}
                rec.update(status=c.get("status"), reason=c.get("reason"), object_id=c.get("object_id"),
                           peak_ts=c.get("peak_ts"), camera_xy=dx.get("camera_xy"), game_xy=dx.get("game_xy"))
                aabb = {r["object_id"]: r["camera_aabb"] for r in c.get("frozen_regions") or []}
                rec["regions"] = [dict(object_id=o["object_id"], camera_aabb=aabb.get(o["object_id"]),
                                       game_aabb=o.get("game_aabb"), shape=o.get("shape"))
                                  for o in c.get("per_object") or []]
        except Exception as exc:
            rec["error"] = type(exc).__name__
        self._last_shot_ts = time.time()
        self._append(rec)

    def _append(self, rec) -> None:
        with self._lock:
            if len(self.records) >= MAX_RECORDS:
                self.records = self.records[-(MAX_RECORDS // 2):]
                self.records_truncated = True
            self.records.append(rec)

    def _on_hit(self, hit) -> None:
        rec = dict(kind="hit", t=time.time(), source=getattr(hit, "source", None), shot_id=getattr(hit, "shot_id", None),
                   simulated=bool(getattr(hit, "is_simulated", False)),
                   camera_xy=[float(getattr(hit, "camera_x", 0) or 0), float(getattr(hit, "camera_y", 0) or 0)],
                   game_xy=[float(getattr(hit, "game_x", 0) or 0), float(getattr(hit, "game_y", 0) or 0)])
        self._last_shot_ts = time.time()
        self._append(rec)

    # ------------------------------------------------------------------ analysis (worker thread)
    def _process(self, frames, records, label, viewport) -> None:
        out: dict = {"label": label, "frames": len(frames)}
        if self.pattern == "colors":
            try:
                out = save_colors(frames, label, self.color_patches(), self.origin)
            except Exception as exc:
                out["error"] = f"{type(exc).__name__}: {exc}"
            self.last_result = out
            print("[COLOR-CHECK] " + json.dumps(dict(label=label, dir=out.get("dir"), error=out.get("error"))), flush=True)
            self.state, self.pattern = "idle", "white"
            return
        if self.pattern == "dots":
            with self._lock:
                self.records = records + self.records      # a geometry check is not an audit: keep the records
            try:
                out = save_geometry(frames, label, self.geometry_centres, self.origin, viewport)
            except Exception as exc:
                out["error"] = f"{type(exc).__name__}: {exc}"
            self.last_result = out
            print("[GEOMETRY-CHECK] " + json.dumps(dict(label=label, dir=out.get("dir"), error=out.get("error"),
                                                         **(out.get("summary") or {}))), flush=True)
            self.state, self.pattern = "idle", "white"
            return
        try:
            out = analyse(frames, records, label, self.prev_path, viewport, white_start_ts=self.t0)
            if out.get("board_path"):
                self.prev_path = Path(out["board_path"])
        except Exception as exc:
            out["error"] = f"{type(exc).__name__}: {exc}"
        self.last_result = out
        s = out.get("summary", {})
        print("[BOARD-AUDIT] " + json.dumps(dict(label=label, dir=out.get("dir"), error=out.get("error"), **s)),
              flush=True)
        self.state = "idle"
        cb = self.on_done
        if cb is not None:
            try:
                cb(out)
            except Exception:
                pass


def _last_peak_ts() -> float:
    try:
        from src.engine.audio.audio_peak_detector import audio_peak_detector
        return float(getattr(audio_peak_detector, "last_peak_ts", 0.0) or 0.0)
    except Exception:
        return 0.0


def _unresolved_shot() -> str | None:
    """Name a reason when any engine shot decision is still open (its POST frames must not see the white image)."""
    try:
        from src.engine.input.object_hit_v2223 import object_hit_registry_v2223 as reg
        with reg._lock:
            snaps = list(reg._snapshots.values())
        if any(getattr(s, "object_query", None) is not None and not getattr(s.object_query, "final", True)
               for s in snaps):
            return "unresolved_object_query"
    except Exception:
        pass
    try:
        from src.engine.camera.hit_scanner import hit_scanner
        if any(str(getattr(e, "state", "")) in ("pending", "dense_pending") for e in hit_scanner.audio_events):
            return "unresolved_scanner_event"
    except Exception:
        pass
    return None


def blocks_shot(peak_ts: float) -> bool:
    try:
        if board_audit.blocks(float(peak_ts)):
            return True
        from src.engine.illum_assist import illum_assist   # gentle illumination pattern on screen
        return illum_assist.blocks(float(peak_ts))
    except Exception:
        return False


def _camera_to_game(x, y):
    try:
        from src.engine.input.hit_regions import camera_to_game_point
        p = camera_to_game_point(float(x), float(y))
        return None if p is None else (float(p[0]), float(p[1]))
    except Exception:
        return None


def find_dark(board, prev=None):
    """Dark spots in `board` (uint8 green) that are not already dark in `prev` (same geometry) -> list of dicts."""
    import cv2
    import numpy as np
    g = board.astype(np.float32)
    bright = cv2.blur(g, (61, 61)) > 120
    bright = cv2.erode(bright.astype(np.uint8), np.ones((41, 41), np.uint8)) > 0
    dark = (cv2.medianBlur(board, 31).astype(np.float32) - g) * bright
    old = None
    if prev is not None and prev.shape == board.shape:
        p = prev.astype(np.float32)
        old = cv2.dilate(cv2.medianBlur(prev, 31).astype(np.float32) - p, np.ones((5, 5), np.uint8))
    mask = (dark > HOLE_THR).astype(np.uint8)
    n, lab, st, cen = cv2.connectedComponentsWithStats(mask)
    holes = []
    for i in range(1, n):
        a = int(st[i, 4])
        if not 4 <= a <= 400:
            continue
        ys, xs = np.nonzero(lab == i)
        depth = float(dark[ys, xs].max())
        prev_depth = float(old[ys, xs].max()) if old is not None else None
        if prev_depth is not None and prev_depth >= OLD_FRACTION * depth:
            continue
        w, h = int(st[i, 2]), int(st[i, 3])
        holes.append(dict(camera_xy=[round(float(cen[i][0]), 1), round(float(cen[i][1]), 1)], area=a,
                          depth=round(depth, 1), prev_depth=None if prev_depth is None else round(prev_depth, 1),
                          elongation=round(max(w, h) / max(1, min(w, h)), 2)))
    return holes


def _inside_shape(region, gx, gy) -> bool | None:
    shape = region.get("shape")
    if shape is None:
        return None
    try:
        from src.engine.game_objects.geometry import shape_contains
        return bool(shape_contains(shape, gx, gy))
    except Exception:
        return None


def match(holes, records, viewport=None):
    """Pure matching (selftested).  Returns (shots, holes, summary).

    OBJECT games award only through physical.object_result; when a batch has object records, ordinary HitEvents
    (the generic camera path still emits them) are diagnostics, listed as legacy_hits and never counted as awards.
    """
    objects = [r for r in records if r.get("kind") == "object"]
    shots, legacy = [], []
    for r in records:
        if r.get("kind") == "object" and r.get("gameplay_owner") is False:
            continue                      # paired follower of the same physical shot
        if r.get("kind") == "hit" and r.get("simulated"):
            continue
        # Per shot: a HitEvent within 2 s of an object result belongs to that shot (dense delivery or the generic
        # path's diagnostic in an OBJECT game); only a HitEvent with no object result is an ordinary award.
        if r.get("kind") == "hit" and r.get("shot_id") is not None:
            covered = any(o.get("shot_id") == r.get("shot_id") for o in objects)   # exact ownership
        else:
            covered = r.get("kind") == "hit" and any(abs(float(o.get("t", 0)) - float(r.get("t", 0))) < 2.0
                                                      for o in objects)            # legacy events without an id
        (legacy if covered else shots).append(dict(r))
    for h in holes:
        h["verdict"] = None
        h["matched_shots"] = []

    def nearest(cxy):
        best = min(holes, key=lambda h: math.hypot(h["camera_xy"][0] - cxy[0], h["camera_xy"][1] - cxy[1]),
                   default=None)
        if best is None:
            return None, None
        d = math.hypot(best["camera_xy"][0] - cxy[0], best["camera_xy"][1] - cxy[1])
        return (best, round(d, 2)) if d <= MATCH_PX else (None, None)

    def awarded(s):
        if s.get("kind") == "hit":
            return True
        if s.get("dense_viewport"):
            return bool(s.get("dense_emitted"))      # the game received a HitEvent only if delivery succeeded
        return s.get("status") == "OBJECT_HIT"
    owner = {}
    for i, s in enumerate(shots):
        cxy = s.get("camera_xy")
        s["hole"] = None
        if cxy:
            best, d = nearest(cxy)
            if best is not None:
                s["hole"] = dict(camera_xy=best["camera_xy"], dist_px=d)
                best["matched_shots"].append(s.get("shot_id", f"hit{i}"))
        key = None if s["hole"] is None else tuple(s["hole"]["camera_xy"])
        if awarded(s) and key is not None and key in owner:
            s["verdict"] = "award_duplicate_hole"   # one hole cannot confirm two awards
        else:
            s["verdict"] = ("award_confirmed" if awarded(s) and s["hole"] else
                            "award_without_new_hole" if awarded(s) else
                            "coordinate_on_new_hole_no_award" if s["hole"] else "no_award")
            if s["verdict"] == "award_confirmed":
                owner[key] = s.get("shot_id")
    for s in legacy:
        best, d = nearest(s["camera_xy"]) if s.get("camera_xy") else (None, None)
        s["hole"] = None if best is None else dict(camera_xy=best["camera_xy"], dist_px=d)
    for h in holes:
        if h["matched_shots"]:
            h["verdict"] = "matched"
            continue
        x, y = h["camera_xy"]
        inside = []
        for s in shots:
            if s["verdict"] == "award_confirmed":
                continue                  # one shot -> one hole: this shot already owns another new hole
            for reg in s.get("regions") or ():
                a = reg.get("camera_aabb")
                if not a or not (a[0] - 4 <= x <= a[0] + a[2] + 4 and a[1] - 4 <= y <= a[1] + a[3] + 4):
                    continue
                g = h.get("game_xy")
                exact = _inside_shape(reg, g[0], g[1]) if g else None
                if exact is False:
                    continue
                inside.append(dict(shot_id=s.get("shot_id"), object_id=reg.get("object_id"), exact_shape=exact))
        h["inside_targets"] = inside
        # An end-of-round photo has no time: the candidates are the unawarded shots whose frozen target contained
        # the hole.  automation/audit_truth.py assigns the actual shot from the recording (temporal onset).
        h["verdict"] = "possible_missed_hit" if inside else "outside_targets"
    summ = dict(new_holes=len(holes), shots=len(shots),
                awards=sum(1 for s in shots if awarded(s)),
                award_confirmed=sum(1 for s in shots if s["verdict"] == "award_confirmed"),
                award_without_new_hole=sum(1 for s in shots if s["verdict"] == "award_without_new_hole"),
                award_duplicate_hole=sum(1 for s in shots if s["verdict"] == "award_duplicate_hole"),
                possible_missed_hit=sum(1 for h in holes if h["verdict"] == "possible_missed_hit"),
                outside_targets=sum(1 for h in holes if h["verdict"] == "outside_targets"))
    if legacy:
        summ["legacy_hits_diagnostic"] = len(legacy)
        summ["legacy_hits_on_new_hole"] = sum(1 for s in legacy if s["hole"])
    return shots, holes, summ, legacy


def analyse(frames, records, label, prev_path=None, viewport=None, white_start_ts=None) -> dict:
    import cv2
    import numpy as np
    if len(frames) < 3:
        return {"label": label, "error": f"only {len(frames)} settled frames", "frames": len(frames)}
    stack = np.stack([f.frame_bgr[:, :, 1] for f in frames])
    board = np.median(stack, axis=0).astype(np.uint8)
    prev = cv2.imread(str(prev_path), cv2.IMREAD_GRAYSCALE) if prev_path and Path(prev_path).exists() else None
    holes = find_dark(board, prev)
    for h in holes:
        g = _camera_to_game(*h["camera_xy"])
        h["game_xy"] = None if g is None else [round(g[0], 2), round(g[1], 2)]
    if viewport is not None:
        w, hgt = viewport
        holes = [h for h in holes if h["game_xy"] and 3 <= h["game_xy"][0] <= w - 3 and 3 <= h["game_xy"][1] <= hgt - 3]
    shots, holes, summ, legacy = match(holes, records, viewport)
    summ["baseline"] = prev is None
    stamp = time.strftime("%H%M%S")
    d = ROOT / time.strftime("%Y%m%d") / f"{stamp}_{label}"
    d.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(d / "board_g.png"), board)
    out = dict(label=label, dir=str(d), board_path=str(d / "board_g.png"),
               previous=str(prev_path) if prev is not None else None,
               frame_ts=[round(f.timestamp, 4) for f in frames], viewport=viewport,
               white_start_ts=white_start_ts,   # projector white requested (frames from here on are not gameplay)
               params=dict(HOLE_THR=HOLE_THR, OLD_FRACTION=OLD_FRACTION, MATCH_PX=MATCH_PX),
               summary=summ, holes=holes, shots=shots, legacy_hits=legacy,
               note="measurement only; possible_missed_hit needs operator confirmation; unknown is never a miss")
    (d / "audit.json").write_text(json.dumps(out, indent=1, default=str))
    if holes:   # contact sheet for quick review
        tiles = []
        for h in holes[:40]:
            x, y = int(h["camera_xy"][0]), int(h["camera_xy"][1])
            t = board[max(0, y - 24):y + 24, max(0, x - 24):x + 24]
            if t.shape != (48, 48):
                continue
            t = cv2.cvtColor(cv2.resize(t, (96, 96), interpolation=cv2.INTER_NEAREST), cv2.COLOR_GRAY2BGR)
            col = {"matched": (0, 160, 0), "possible_missed_hit": (0, 0, 230)}.get(h["verdict"], (160, 120, 0))
            cv2.rectangle(t, (0, 0), (95, 95), col, 2)
            tiles.append(t)
        if tiles:
            while len(tiles) % 8:
                tiles.append(np.full_like(tiles[0], 255))
            cv2.imwrite(str(d / "holes.jpg"), np.vstack([np.hstack(tiles[i:i + 8]) for i in range(0, len(tiles), 8)]))
    return out


def save_geometry(frames, label, grid, origin, viewport) -> dict:
    """Median frame of the dot grid + the projected positions and the live calibration's prediction per dot."""
    import cv2
    import numpy as np
    from src.engine.calibration_refine import identify
    from src.engine.input.hit_regions import game_to_camera_point
    if len(frames) < 3:
        return {"label": label, "error": f"only {len(frames)} settled frames"}
    board = np.median(np.stack([f.frame_bgr[:, :, 1] for f in frames]), axis=0).astype(np.uint8)
    d = ROOT.parent / "geometry_checks" / time.strftime("%Y%m%d") / f"{time.strftime('%H%M%S')}_{label}"
    d.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(d / "board_g.png"), board)
    ox, oy = origin
    dots, errs = [], []
    found = _find_dots(board)
    game_points = [(x - ox, y - oy) for x, y in grid]
    predicted = []
    for gx, gy in game_points:
        try:
            p = game_to_camera_point(gx, gy)
        except Exception:
            p = None
        predicted.append(None if p is None else [float(p[0]), float(p[1])])
    observations = identify(found, predicted, max_distance=30.0)
    for (gx, gy), cam, point in zip(game_points, predicted, observations):
        obs = None if point is None else [round(float(v), 2) for v in point]
        back = _camera_to_game(*obs) if obs else None
        err = None if back is None else round(math.hypot(back[0] - gx, back[1] - gy), 3)
        if err is not None:
            errs.append(err)
        dots.append(dict(game_xy=[round(gx, 2), round(gy, 2)], predicted_camera_xy=cam, observed_camera_xy=obs,
                         live_mapping_error_game_px=err))
    summ = dict(dots=len(grid), observed=len(errs))
    if errs:
        e = sorted(errs)
        summ.update(median_game_px=round(e[len(e) // 2], 3), p90_game_px=round(e[int(0.9 * (len(e) - 1))], 3),
                    max_game_px=round(e[-1], 3))
    out = dict(label=label, dir=str(d), summary=summ, viewport=viewport, origin=list(origin), dot_radius=DOT_R,
               dots=dots, frame_ts=[round(f.timestamp, 4) for f in frames])
    (d / "geometry.json").write_text(json.dumps(out, indent=1))
    return out


def analyse_sweep(frames, label, t0, origin, viewport) -> dict:
    """Bar position in each camera frame -> render time -> latency = camera receipt - render time."""
    import numpy as np
    from src.engine.input.hit_regions import game_to_camera_point, camera_to_game_point
    ox, oy = origin
    w, h = viewport
    rows = []
    for f in frames:
        g = f.frame_bgr[:, :, 1]
        xs = []
        for gy in (h * 0.3, h * 0.5, h * 0.7):                       # three camera rows across the board
            a = game_to_camera_point(0.0, gy); b = game_to_camera_point(w - 1.0, gy)
            if a is None or b is None:
                continue
            n = int(abs(b[0] - a[0]))
            cx = np.linspace(a[0], b[0], n); cy = np.linspace(a[1], b[1], n)
            prof = g[np.clip(cy.astype(int), 0, g.shape[0] - 1), np.clip(cx.astype(int), 0, g.shape[1] - 1)].astype(float)
            prof = np.convolve(prof, np.ones(5) / 5, mode="same")
            edge = max(12, n // 40)                      # the viewport's dark border is not the bar
            prof[:edge] = prof[-edge:] = np.inf
            k = int(np.argmin(prof))
            if prof[k] < 0.6 * np.median(prof):
                p = camera_to_game_point(float(cx[k]), float(cy[k]))
                if p is not None:
                    xs.append(float(p[0]))
        if not xs:
            continue
        gx = float(np.median(xs))
        phase = (f.timestamp - t0) * SWEEP_PX_S
        lap = round((phase - gx) / w)            # which pass of the bar (bar wraps every w px)
        t_render = t0 + (gx + lap * w) / SWEEP_PX_S
        rows.append(dict(ts=round(f.timestamp, 4), bar_game_x=round(gx, 1), latency_s=round(f.timestamp - t_render, 4)))
    lat = np.array([r["latency_s"] for r in rows]) if rows else np.array([])
    summ = dict(frames=len(frames), measured=len(rows))
    if len(lat):
        summ.update(median_s=round(float(np.median(lat)), 4), p10_s=round(float(np.percentile(lat, 10)), 4),
                    p90_s=round(float(np.percentile(lat, 90)), 4))
    d = ROOT.parent / "latency_checks" / time.strftime("%Y%m%d") / f"{time.strftime('%H%M%S')}_{label}"
    d.mkdir(parents=True, exist_ok=True)
    out = dict(label=label, dir=str(d), summary=summ, rows=rows, speed_px_s=SWEEP_PX_S)
    (d / "latency.json").write_text(json.dumps(out, indent=1))
    return out


def save_colors(frames, label, patches, origin) -> dict:
    """Median camera green inside the central 40 % of each projected patch (measurement for a colour model)."""
    import numpy as np
    if len(frames) < 3:
        return {"label": label, "error": f"only {len(frames)} settled frames"}
    board = np.median(np.stack([f.frame_bgr[:, :, 1] for f in frames]), axis=0)
    from src.engine.input.hit_regions import game_to_camera_point
    ox, oy = origin
    rows = []
    for (x, y, w, h), rgb in patches:
        cx, cy = x + w / 2 - ox, y + h / 2 - oy
        pts = [game_to_camera_point(cx + dx * w * 0.2, cy + dy * h * 0.2) for dx in (-1, 1) for dy in (-1, 1)]
        if any(p is None for p in pts):
            continue
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        x0, x1, y0, y1 = int(min(xs)), int(max(xs)), int(min(ys)), int(max(ys))
        roi = board[max(0, y0):y1 + 1, max(0, x0):x1 + 1]
        if roi.size:
            rows.append(dict(rgb=list(rgb), game_xy=[round(cx, 1), round(cy, 1)], green=round(float(np.median(roi)), 2)))
    d = ROOT.parent / "color_checks" / time.strftime("%Y%m%d") / f"{time.strftime('%H%M%S')}_{label}"
    d.mkdir(parents=True, exist_ok=True)
    out = dict(label=label, dir=str(d), patches=rows, frame_ts=[round(f.timestamp, 4) for f in frames])
    (d / "colors.json").write_text(json.dumps(out, indent=1))
    return out


def _find_dots(board):
    """Sub-pixel centroids of small dark blobs (dot grid) in a median green frame."""
    import cv2
    import numpy as np
    g = board.astype(np.float32)
    dark = cv2.medianBlur(board, 41).astype(np.float32) - g
    mask = (dark > 25).astype(np.uint8)
    n, lab, st, cen = cv2.connectedComponentsWithStats(mask)
    out = []
    for i in range(1, n):
        if 6 <= st[i, 4] <= 600:
            x0, y0, w, h = st[i, 0], st[i, 1], st[i, 2], st[i, 3]
            wgt = dark[y0:y0 + h, x0:x0 + w] * (lab[y0:y0 + h, x0:x0 + w] == i)
            s = float(wgt.sum())
            if s > 0:
                yy, xx = np.mgrid[y0:y0 + h, x0:x0 + w]
                out.append((float((wgt * xx).sum() / s), float((wgt * yy).sum() / s)))
    return out


board_audit = BoardAudit()
