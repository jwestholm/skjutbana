"""Check a played round against the real holes in the board (no operator clicking needed).

1. (optional, needs projector + free camera) `--capture DIR`: projects flat pale yellow / white on the projector display
   (one still image each, no flashing) and saves camera images of the board.
2. Finds every hole inside the calibrated game viewport on the pale-yellow capture.
3. Matches each shot of the game log ([OBJECT-HIT] lines with gameplay) to a hole:
   - awarded shots: the detector's camera_xy vs the nearest hole (MATCHED if <= --match-px),
   - uncertain/unmatched shots: attributed to a remaining hole by PRE/POST darkening in the recording (needs --session).
4. Prints a summary and can write ground_truth.jsonl (wall_ts, camera_x, camera_y) for nightly/offline use.

    python3 -m automation.board_shot_check --log LIVE.log --capture OUTDIR [--session SESSION_DIR] [--write-truth]
    python3 -m automation.board_shot_check --log LIVE.log --image OUTDIR/paleyellow.png --session SESSION_DIR

Board mask: calibrated game viewport from content/settings.json (camera_calibration), eroded 30 px.
The operator still decides hit/miss of the game object if the hole is ambiguous; this tool gives positions.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import time
from pathlib import Path

import numpy as np

PROJECTOR_POS = (1920, 0)
PROJECTOR_SIZE = (1024, 768)


def capture(out_dir: Path) -> Path:
    import cv2
    import pygame
    os.environ.setdefault("SDL_VIDEO_WINDOW_POS", f"{PROJECTOR_POS[0]},{PROJECTOR_POS[1]}")
    out_dir.mkdir(parents=True, exist_ok=True)
    pygame.init(); scr = pygame.display.set_mode(PROJECTOR_SIZE, pygame.NOFRAME)
    cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
    if not cap.isOpened():
        pygame.quit(); raise SystemExit("camera busy: close the game first (only one process may own the camera)")
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 3840); cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 2160)
    try:
        for name, colour in (("paleyellow", (230, 220, 150)), ("white", (255, 255, 255))):
            t0 = time.time()
            while time.time() - t0 < 1.0:
                pygame.event.pump(); scr.fill(colour); pygame.display.flip(); cap.grab()
            frames = []
            for _ in range(20):
                pygame.event.pump(); scr.fill(colour); pygame.display.flip()
                ok, f = cap.read()
                if ok: frames.append(f)
                if len(frames) >= 8: break
            img = cv2.rotate(np.median(np.stack(frames), 0).astype(np.uint8), cv2.ROTATE_180)
            cv2.imwrite(str(out_dir / f"{name}.png"), img)
    finally:
        cap.release(); pygame.quit()
    return out_dir / "paleyellow.png"


def board_mask(shape) -> np.ndarray:
    import cv2
    from automation.can_dense_offline import mapper
    s = json.load(open("content/settings.json"))["camera_calibration"]
    vx, vy, vw, vh = s.get("viewport_rect", [0, 0, 760, 580])
    to_game = mapper(); H, W = shape[:2]; step = 8
    m = np.zeros((H // step + 1, W // step + 1), np.uint8)
    for iy, y in enumerate(range(0, H, step)):
        for ix, x in enumerate(range(0, W, step)):
            gx, gy = to_game(x, y)
            m[iy, ix] = 8 <= gx <= vw - 8 and 8 <= gy <= vh - 8
    full = cv2.resize(m, (W, H), interpolation=cv2.INTER_NEAREST)
    return cv2.erode(full, np.ones((61, 61), np.uint8))


def find_holes(image: Path, min_depth: float = 0.06) -> list[tuple[int, int, float]]:
    import cv2
    g = cv2.cvtColor(cv2.imread(str(image)), cv2.COLOR_BGR2GRAY).astype(np.float32)
    r = g / (cv2.GaussianBlur(g, (0, 0), 6) + 1); d = cv2.GaussianBlur(1 - r, (0, 0), 1.0)
    d[board_mask(g.shape) == 0] = 0
    holes = []; dd = d.copy()
    while len(holes) < 60:
        y, x = np.unravel_index(np.argmax(dd), dd.shape)
        if dd[y, x] < min_depth: break
        holes.append((int(x), int(y), round(float(dd[y, x]), 3))); dd[max(y - 10, 0):y + 11, max(x - 10, 0):x + 11] = 0
    return holes


def game_shots(log: Path) -> dict[int, dict]:
    shots = {}
    for line in open(log, errors="replace"):
        if not line.startswith("[OBJECT-HIT] "): continue
        try: d = json.JSONDecoder().raw_decode(line[13:])[0]
        except Exception: continue
        if d.get("gameplay"): shots[int(d["shot_id"])] = d
    return shots


def attribute_by_recording(session: Path, shots: dict, sids, holes):
    from automation.can_dense_offline import Frames
    F = Frames(session); peaks = sorted(s["peak_ts"] for s in shots.values()); out = {}
    for sid in sids:
        pk = shots[sid]["peak_ts"]; nxt = min([p for p in peaks if p > pk + 0.15] or [math.inf])
        pre = [i for i in np.where((F.ts < pk - 0.02) & (F.ts > pk - 1.0))[0][-3:]]
        post = [i for i in np.where((F.ts >= pk + 0.35) & (F.ts < min(nxt, pk + 1.5)))[0][:3]]
        if not pre or not post: continue
        a = np.median([F.gray(i) for i in pre], 0); b = np.median([F.gray(i) for i in post], 0); best = None
        for h in holes:
            x, y = h[:2]
            c = (b[y-2:y+3, x-2:x+3].mean() + 4) / (a[y-2:y+3, x-2:x+3].mean() + 4)
            ring = (b[y-8:y+9, x-8:x+9].mean() + 4) / (a[y-8:y+9, x-8:x+9].mean() + 4)
            v = 1 - c / ring
            if best is None or v > best[0]: best = (v, h)
        if best and best[0] > 0.05:
            out[sid] = (best[1], round(float(best[0]), 3)); holes = [h for h in holes if h != best[1]]
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--log", required=True); p.add_argument("--capture"); p.add_argument("--image")
    p.add_argument("--session"); p.add_argument("--match-px", type=float, default=4.0)
    p.add_argument("--write-truth", action="store_true", help="write SESSION/ground_truth.jsonl (never overwrites)")
    a = p.parse_args(argv)
    image = capture(Path(a.capture)) if a.capture else Path(a.image or "")
    if not image.is_file(): p.error("need --capture DIR or --image FILE")
    holes = find_holes(image); shots = game_shots(Path(a.log))
    used, rows, unresolved = set(), [], []
    for sid, d in sorted(shots.items()):
        cxy = (d.get("diagnostic_xy") or {}).get("camera_xy")
        if cxy and holes:
            j = int(np.argmin([math.hypot(h[0] - cxy[0], h[1] - cxy[1]) for h in holes]))
            dist = math.hypot(holes[j][0] - cxy[0], holes[j][1] - cxy[1])
            if dist <= a.match_px:
                used.add(j); rows.append(dict(shot_id=sid, wall_ts=d["peak_ts"], camera_x=float(holes[j][0]), camera_y=float(holes[j][1]),
                                              status=d["status"], object=d.get("object_id"), source="detector_dot_matched", dot_to_hole_px=round(dist, 1)))
                continue
        unresolved.append(sid)
    rest = [h for i, h in enumerate(holes) if i not in used]
    if unresolved and rest and a.session:
        for sid, (h, dark) in attribute_by_recording(Path(a.session), shots, unresolved, rest).items():
            d = shots[sid]; rows.append(dict(shot_id=sid, wall_ts=d["peak_ts"], camera_x=float(h[0]), camera_y=float(h[1]),
                                             status=d["status"], object=d.get("object_id"), source="recording_darkening", darkening=dark))
    rows.sort(key=lambda r: r["shot_id"]); located = {r["shot_id"] for r in rows}
    for r in rows: print(json.dumps(r))
    awarded_ok = sum(1 for r in rows if r["source"] == "detector_dot_matched" and r["status"] == "OBJECT_HIT")
    print(json.dumps(dict(holes_on_board=len(holes), shots=len(shots), located=len(located),
                          awarded_and_matched=awarded_ok, not_located=sorted(set(shots) - located),
                          unexplained_holes=max(0, len(holes) - len(located)))))
    if a.write_truth and a.session:
        out = Path(a.session) / "ground_truth.jsonl"
        if out.exists(): print(f"not written: {out} exists"); return 0
        out.write_text("".join(json.dumps(dict(wall_ts=r["wall_ts"], camera_x=r["camera_x"], camera_y=r["camera_y"],
                                                  shot_id=r["shot_id"], source=r["source"])) + "\n" for r in rows))
        print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
