"""Record Kinect v1 RGB (MJPG .avi) + registered depth (mm, compressed .npz per second) + timestamps; standalone.

usage: python posewithguns/probe/kinect_record.py OUT_DIR SECONDS
"""
import json
import sys
import time
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kinect  # noqa: E402

out = Path(sys.argv[1])
seconds = float(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
vw = cv2.VideoWriter(str(out / "rgb.avi"), cv2.VideoWriter_fourcc(*"MJPG"), 30, (640, 480))
idx = open(out / "frames.jsonl", "w")
kinect.depth()
acc = kinect.accel()
flip = bool(acc and acc[0][1] < -4.0)          # hanging upside down -> rotate both images 180 deg
(out / "meta.json").write_text(json.dumps(dict(accel=acc[0] if acc else None, tilt_raw=acc[1] if acc else None,
                                                 upside_down=flip, started=time.time())))
print(f"accel={acc} upside_down={flip}", flush=True)
t0 = time.time()
n, chunk, chunk_ts, chunk_no = 0, [], [], 0
print(f"recording {seconds:.0f} s -> {out}", flush=True)
while time.time() - t0 < seconds:
    rgb, vts = kinect.video()
    depth, dts = kinect.depth(fmt=4)
    wall = time.time()
    if rgb is None or depth is None:
        continue
    if flip:
        rgb, depth = rgb[::-1, ::-1].copy(), depth[::-1, ::-1].copy()
    vw.write(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
    chunk.append(depth)
    chunk_ts.append(wall)
    idx.write(json.dumps(dict(i=n, wall=round(wall, 4), video_ts=vts, depth_ts=dts, chunk=chunk_no, k=len(chunk) - 1)) + "\n")
    n += 1
    if len(chunk) >= 30:
        np.savez_compressed(out / f"depth_{chunk_no:05d}.npz", depth=np.stack(chunk), wall=np.array(chunk_ts))
        chunk, chunk_ts, chunk_no = [], [], chunk_no + 1
    if n % 300 == 0:
        print(f"{n} frames, {n / (wall - t0):.1f} fps", flush=True)
if chunk:
    np.savez_compressed(out / f"depth_{chunk_no:05d}.npz", depth=np.stack(chunk), wall=np.array(chunk_ts))
vw.release()
idx.close()
kinect.stop()
print(f"done: {n} frames in {time.time() - t0:.0f} s", flush=True)
