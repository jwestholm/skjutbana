"""Selftest: src/engine/onset_core - the spot that darkens first after a shot is the pellet (tape moves later)."""
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.engine.onset_core import onset_core  # noqa: E402


def frames(hole, flap, flap_delay, merged=False, seed=0):
    rng = np.random.default_rng(seed)
    base = np.full((100, 120), 150.0, np.float32)
    pre = [(base + rng.normal(0, 1.5, base.shape)).astype(np.float32) for _ in range(4)]
    post = []
    for k in range(28):
        t = 100.0 + k * 0.04
        g = base.copy()
        if k >= 1:
            cv2.circle(g, hole, 2, 100, -1)
        if k >= 1 + flap_delay:
            if merged:
                cv2.line(g, (hole[0] + 2, hole[1]), (hole[0] + 12, hole[1] + 3), 112, 3)
            else:
                cv2.circle(g, flap, 3, 115, -1)
        post.append((t, (g + rng.normal(0, 1.5, g.shape)).astype(np.float32)))
    return pre, post


def main():
    # two spots: the hole appears at +0.04 s, the flap two frames later -> the shot is the hole
    pre, post = frames((40, 50), (70, 55), 2)
    r = onset_core(pre, post, 100.0)
    s = r["shot"]
    assert len(r["blobs"]) == 2 and abs(s["core_x"] - 40) < 1.5 and abs(s["core_y"] - 50) < 1.5, r
    # the bigger/darker later spot must not win
    pre, post = frames((40, 50), (70, 55), 3, seed=1)
    for _, g in post[4:]:
        cv2.circle(g, (70, 55), 4, 90, -1)
    r = onset_core(pre, post, 100.0)
    assert abs(r["shot"]["core_x"] - 40) < 1.5, r
    # merged: hole + a fold streak growing from it later -> the earliest pixels are the hole
    pre, post = frames((40, 50), None, 2, merged=True, seed=2)
    r = onset_core(pre, post, 100.0)
    b = r["shot"]
    assert abs(b["onset_x"] - 40) <= 2.0 and abs(b["onset_y"] - 50) <= 2.0, b
    # no change -> no shot
    pre, post = frames((40, 50), (70, 55), 2, seed=3)
    post = [(t, pre[0].copy()) for t, _ in post]
    assert onset_core(pre, post, 100.0)["shot"] is None
    print("onset_core_selftest: 4 checks passed")


if __name__ == "__main__":
    main()
