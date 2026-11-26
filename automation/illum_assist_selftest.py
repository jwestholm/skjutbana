"""Selftest: gentle illumination assist (src/engine/illum_assist.py); CPU only, synthetic frames.

Synthetic camera = game coordinates (patched y map).  The scan band is drawn exactly where illum_assist puts it at
each render time; outside the band the "game" may be animated and BRIGHTER than the band (the 2026-11-26 live
failure: balloon background ~220 vs band 150 produced false holes with a brightest-frames composite)."""
from types import SimpleNamespace as S
from unittest.mock import patch

import cv2
import numpy as np

import src.engine.illum_assist as ia

H, W = 300, 400
VP = (0, 0, W, H)


def scan_frames(rng, t0, dots=(), animated=False, fps=25):
    out = []
    band = ia.SCAN_BAND * H
    n = int((ia.SCAN_S + 0.1) * fps)
    for k in range(n):
        rt = k / fps
        c = -band / 2 + (H + band) * min(1.0, rt / ia.SCAN_S)
        g = (rng.uniform(150, 240, (H, W)) if animated else np.full((H, W), 40.0)).astype(np.float32)
        yy = np.arange(H)[:, None]
        g = np.where(np.abs(yy - c) <= band / 2, 150.0, g)
        g = (g + rng.normal(0, 2, g.shape)).clip(0, 255).astype(np.uint8)
        cv2.circle(g, (100, 100), 2, 10, -1)                       # old hole: dark in every pass
        for d in dots:
            cv2.circle(g, d, 2, 20, -1)
        out.append(S(frame_bgr=np.dstack([g, g, g]), timestamp=t0 + rt + ia.LATENCY_S))
    return out


def run(a, kind, t0, **kw):
    a._process(dict(kind=kind, mode="scan", vp=VP, t0=t0, peak_ts=t0), scan_frames(np.random.default_rng(int(t0)), t0, **kw))
    return a.results[-1]


def main():
    gy = np.repeat(np.arange(H, dtype=np.float32)[:, None], W, axis=1)
    with patch.object(ia, "_game_y_map", return_value=gy):
        for animated in (False, True):
            a = ia.IllumAssist()
            a.ref_crop = (0, 0, W, H)
            run(a, "reference", 10.0, animated=animated)
            r = run(a, "reference_check", 20.0, animated=animated)
            assert a.ref_checked and not r["holes"], (animated, r)          # no shot -> nothing new
            assert r["min_lit_frames"] >= 3, r
            r = run(a, "measure", 30.0, dots=[(250, 180)], animated=animated)
            h = r["holes"]
            assert len(h) == 1 and abs(h[0]["x"] - 250) < 1 and abs(h[0]["y"] - 180) < 1, (animated, r)
            r = run(a, "measure", 40.0, dots=[(250, 180)], animated=animated)
            assert not r["holes"], (animated, r)                             # reference updated
        # too few frames -> error, never a hole
        a._process(dict(kind="measure", mode="circles", vp=VP, t0=0.0, discs=[(50, 50)], peak_ts=1.0),
                   [S(frame_bgr=np.zeros((H, W, 3), np.uint8), timestamp=0.0)] * 3)
        assert "error" in a.results[-1] and not a.results[-1].get("holes"), a.results[-1]
    a = ia.IllumAssist()
    a.state, a.t0 = "pass", 100.0
    assert a.blocks(100.5) and not a.blocks(99.0)
    a.state, a.t_end = "idle", 102.0
    assert a.blocks(102.3) and not a.blocks(103.0)
    assert ia.mode() is None                                                 # default off
    print("illum_assist_selftest: OK")


if __name__ == "__main__":
    main()
