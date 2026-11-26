"""PoseWithGuns probe: Kinect v1 RGB + registered depth -> MediaPipe Pose Landmarker; standalone, never touches the game.

Run in the isolated venv:  ~/.venvs/posewithguns/bin/python posewithguns/probe/kinect_pose_probe.py [lite|full|heavy] [seconds]
Writes an overlay image (RGB + skeleton | depth) and prints model latency, effective FPS, CPU use and people found.
"""
import os
import sys
import time
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kinect  # noqa: E402

MODEL = sys.argv[1] if len(sys.argv) > 1 else "lite"
SECONDS = float(sys.argv[2]) if len(sys.argv) > 2 else 10
OUT = Path(os.environ.get("PWG_OUT", "/tmp/posewithguns_probe"))
SNAP_S = float(os.environ.get("PWG_SNAP_S", "0"))      # >0: also save an overlay every N seconds
OUT.mkdir(parents=True, exist_ok=True)
MODELS = Path.home() / ".venvs/posewithguns/models"
EDGES = [(11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (11, 23), (12, 24), (23, 24), (23, 25), (25, 27),
         (24, 26), (26, 28), (0, 11), (0, 12)]


def cpu_s():
    with open("/proc/self/stat") as f:
        p = f.read().split()
    return (int(p[13]) + int(p[14])) / os.sysconf("SC_CLK_TCK")


def save(rgb, depth, res, path):
    img = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    h, w = img.shape[:2]
    info = []
    for k, pose in enumerate(res.pose_landmarks):
        col = [(0, 255, 0), (0, 160, 255)][k % 2]
        pts = [(int(p.x * w), int(p.y * h), p.visibility) for p in pose]
        for a, b in EDGES:
            if pts[a][2] > .4 and pts[b][2] > .4:
                cv2.line(img, pts[a][:2], pts[b][:2], col, 2)
        for x, y, v in pts:
            if v > .4:
                cv2.circle(img, (x, y), 3, col, -1)
        # distance of the torso from the depth image (mm)
        tx, ty = int(np.mean([pts[i][0] for i in (11, 12, 23, 24)])), int(np.mean([pts[i][1] for i in (11, 12, 23, 24)]))
        d = depth[max(0, ty - 5):ty + 6, max(0, tx - 5):tx + 6] if depth is not None else None
        dist = int(np.median(d[d > 0])) if d is not None and (d > 0).any() else None
        info.append(dict(person=k + 1, torso_px=(tx, ty), torso_mm=dist))
    dv = np.zeros_like(img) if depth is None else cv2.applyColorMap(cv2.convertScaleAbs(np.clip(depth, 0, 5000), alpha=255 / 5000), cv2.COLORMAP_TURBO)
    if depth is not None:
        dv[depth == 0] = 0
    cv2.imwrite(str(path), np.hstack([img, dv]))
    return info


def main():
    V = mp.tasks.vision
    opts = V.PoseLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=str(MODELS / f"pose_landmarker_{MODEL}.task")),
                                   running_mode=V.RunningMode.VIDEO, num_poses=2,
                                   min_pose_detection_confidence=0.5, min_tracking_confidence=0.5)
    lm = V.PoseLandmarker.create_from_options(opts)
    t_end = time.time() + SECONDS
    n, lat, people, cpu0, t0 = 0, [], [], cpu_s(), time.time()
    last = None
    next_snap = [0.0]
    while time.time() < t_end:
        rgb, ts = kinect.video()
        depth, _ = kinect.depth(fmt=4)            # registered to the RGB image, millimetres
        if rgb is None:
            continue
        t = time.perf_counter()
        res = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), int(time.time() * 1000))
        lat.append((time.perf_counter() - t) * 1000)
        people.append(len(res.pose_landmarks))
        n += 1
        last = (rgb, depth, res)
        if SNAP_S and time.time() >= next_snap[0]:
            next_snap[0] = time.time() + SNAP_S
            save(rgb, depth, res, OUT / f"pose_{MODEL}_{int(time.time() - t0):03d}s.jpg")
    wall, cpu = time.time() - t0, cpu_s() - cpu0
    kinect.stop()
    info = save(*last, OUT / f"pose_{MODEL}.jpg")
    lat = np.array(lat)
    print(f"model={MODEL} frames={n} fps={n / wall:.1f} latency ms median={np.median(lat):.1f} p90={np.percentile(lat, 90):.1f} "
          f"cpu={100 * cpu / wall:.0f}% (of one core) people(max/mean)={max(people)}/{np.mean(people):.2f} last={info} -> {OUT}")


if __name__ == "__main__":
    main()
