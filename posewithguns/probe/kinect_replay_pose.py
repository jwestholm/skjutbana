"""Offline: run MediaPipe Pose on a Kinect recording -> overlay video (RGB+skeleton | depth) + per-frame JSONL.

usage: python posewithguns/probe/kinect_replay_pose.py REC_DIR [lite|full|heavy]
"""
import glob
import json
import sys
import time
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

rec = Path(sys.argv[1])
model = sys.argv[2] if len(sys.argv) > 2 else "full"
MODELS = Path.home() / ".venvs/posewithguns/models"
EDGES = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (11, 23), (12, 24), (23, 24), (23, 25), (25, 27),
         (24, 26), (26, 28), (0, 11), (0, 12), (27, 31), (28, 32)]
V = mp.tasks.vision
lm = V.PoseLandmarker.create_from_options(V.PoseLandmarkerOptions(
    base_options=mp.tasks.BaseOptions(model_asset_path=str(MODELS / f"pose_landmarker_{model}.task")),
    running_mode=V.RunningMode.VIDEO, num_poses=2, min_pose_detection_confidence=0.4, min_tracking_confidence=0.4))
depth = []
for f in sorted(glob.glob(str(rec / "depth_*.npz"))):
    depth.extend(list(np.load(f)["depth"]))
cap = cv2.VideoCapture(str(rec / "rgb.avi"))
vw = cv2.VideoWriter(str(rec / f"replay_{model}.avi"), cv2.VideoWriter_fourcc(*"MJPG"), 20, (1280, 480))
out = open(rec / f"pose_{model}.jsonl", "w")
i, t_ms, lat = 0, 0, []
while True:
    ok, bgr = cap.read()
    if not ok:
        break
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    t = time.perf_counter()
    res = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), t_ms)
    lat.append((time.perf_counter() - t) * 1000)
    t_ms += 50
    d = depth[i] if i < len(depth) else np.zeros((480, 640), np.uint16)
    img = bgr.copy()
    people = []
    for k, pose in enumerate(res.pose_landmarks):
        col = [(0, 255, 0), (0, 160, 255)][k % 2]
        pts = [(int(p.x * 640), int(p.y * 480), p.visibility) for p in pose]
        for a, b in EDGES:
            if pts[a][2] > .4 and pts[b][2] > .4:
                cv2.line(img, pts[a][:2], pts[b][:2], col, 2)
        for x, y, v in pts:
            if v > .4:
                cv2.circle(img, (x, y), 3, col, -1)
        mm = []
        for x, y, v in pts:
            if 0 <= x < 640 and 0 <= y < 480 and v > .4:
                win = d[max(0, y - 2):y + 3, max(0, x - 2):x + 3]
                mm.append(int(np.median(win[win > 0])) if (win > 0).any() else 0)
            else:
                mm.append(0)
        world = [[round(p.x, 3), round(p.y, 3), round(p.z, 3)] for p in res.pose_world_landmarks[k]]
        people.append(dict(px=[[x, y, round(v, 2)] for x, y, v in pts], depth_mm=mm, world=world))
    dv = cv2.applyColorMap(cv2.convertScaleAbs(np.clip(d, 0, 5000), alpha=255 / 5000), cv2.COLORMAP_TURBO)
    dv[d == 0] = 0
    frame = np.hstack([img, dv])
    cv2.putText(frame, f"{i / 20:6.1f}s  personer: {len(people)}", (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    vw.write(frame)
    out.write(json.dumps(dict(i=i, people=people)) + "\n")
    i += 1
vw.release()
out.close()
lat = np.array(lat)
print(f"frames={i} latency ms median={np.median(lat):.1f} p90={np.percentile(lat, 90):.1f}")
