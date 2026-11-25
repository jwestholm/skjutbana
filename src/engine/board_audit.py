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
HOLE_THR = 12.0         # green-level darkening vs 31 px local median (snowmen_realshots_20261125: real holes 16-53)
OLD_FRACTION = 0.45     # hole already present before if previous darkening >= this * new darkening
MATCH_PX = 12.0         # camera px between an engine coordinate and a hole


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
        self.viewport = None
        self.on_done = None

    # ------------------------------------------------------------------ API
    def request(self, label: str = "audit", viewport=None, on_done=None) -> dict:
        self._subscribe()
        if self.state != "idle":
            return {"started": False, "reason": "busy:" + self.state}
        if time.time() - self._last_shot_ts < BUSY_S:
            return {"started": False, "reason": "recent_shot"}
        self.state, self.label, self.t0, self.frames = "white", str(label)[:40], time.time(), []
        self.viewport, self.on_done = viewport, on_done
        print(f"[BOARD-AUDIT] start label={self.label}", flush=True)
        return {"started": True, "label": self.label}

    @property
    def active(self) -> bool:
        return self.state == "white"

    def subscribe(self) -> None:
        """Start collecting engine records now (so a later audit can match the shots since this moment)."""
        self._subscribe()

    # ------------------------------------------------------------------ render (last step before flip)
    def render(self, screen) -> None:
        if self.state != "white":
            return
        screen.fill(WHITE)
        self._collect()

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
                   paired_follower_of=d.get("paired_follower_of"), regions=[])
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
        with self._lock:
            self.records.append(rec)

    def _on_hit(self, hit) -> None:
        rec = dict(kind="hit", t=time.time(), source=getattr(hit, "source", None),
                   simulated=bool(getattr(hit, "is_simulated", False)),
                   camera_xy=[float(getattr(hit, "camera_x", 0) or 0), float(getattr(hit, "camera_y", 0) or 0)],
                   game_xy=[float(getattr(hit, "game_x", 0) or 0), float(getattr(hit, "game_y", 0) or 0)])
        self._last_shot_ts = time.time()
        with self._lock:
            self.records.append(rec)

    # ------------------------------------------------------------------ analysis (worker thread)
    def _process(self, frames, records, label, viewport) -> None:
        out: dict = {"label": label, "frames": len(frames)}
        try:
            out = analyse(frames, records, label, self.prev_path, viewport)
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
    has_object = any(r.get("kind") == "object" for r in records)
    shots, legacy = [], []
    for r in records:
        if r.get("kind") == "object" and r.get("gameplay_owner") is False:
            continue                      # paired follower of the same physical shot
        if r.get("kind") == "hit" and r.get("simulated"):
            continue
        (legacy if has_object and r.get("kind") == "hit" else shots).append(dict(r))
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

    awarded = lambda s: (s.get("kind") == "hit") or (s.get("status") == "OBJECT_HIT")
    for i, s in enumerate(shots):
        cxy = s.get("camera_xy")
        s["hole"] = None
        if cxy:
            best, d = nearest(cxy)
            if best is not None:
                s["hole"] = dict(camera_xy=best["camera_xy"], dist_px=d)
                best["matched_shots"].append(s.get("shot_id", f"hit{i}"))
        s["verdict"] = ("award_confirmed" if awarded(s) and s["hole"] else
                        "award_without_new_hole" if awarded(s) else
                        "coordinate_on_new_hole_no_award" if s["hole"] else "no_award")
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
                possible_missed_hit=sum(1 for h in holes if h["verdict"] == "possible_missed_hit"),
                outside_targets=sum(1 for h in holes if h["verdict"] == "outside_targets"))
    if legacy:
        summ["legacy_hits_diagnostic"] = len(legacy)
        summ["legacy_hits_on_new_hole"] = sum(1 for s in legacy if s["hole"])
    return shots, holes, summ, legacy


def analyse(frames, records, label, prev_path=None, viewport=None) -> dict:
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


board_audit = BoardAudit()
