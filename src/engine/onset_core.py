"""Onset witness: which new dark spot appeared FIRST after a shot (2026-11-27, Jimmy: "one shot and two holes - the
first one is the shot, the other is the tape moving").

A pellet makes its hole at impact; a lifted tape/paper flap or a fold moves a camera frame or more later (real tape
fold 2026-11-26: the hole core darkened at +0.04 s, the lifted lobe at +0.11 s).  Given the camera frames before
the shot and the sequence after it (static picture assumed: darts, a frozen game), every new dark blob of the
settled POST image gets an onset time - the first frame in which its core reached half of its final darkening.
The earliest blob is the shot.  Pure function (numpy/cv2), engine-wide; consumers decide how to use it.
"""
from __future__ import annotations

import numpy as np

SETTLED = (0.3, 1.0)        # s after the peak: the settled POST image
ONSET_WINDOW = 1.0          # s after the peak searched for the onset
MIN_DARK = 0.06             # relative darkening floor
MIN_AREA, MAX_AREA = 3, 600
ONSET_FRACTION = 0.3        # a pixel has "started" when it reached 30 % of its settled darkening (hole at +0.04 s
                            # reached ~28-30 % on the real tape fold, the flap 0 %)


def onset_core(pre, post, peak_ts: float) -> dict:
    """pre: list of gray frames (float) before the peak; post: list of (timestamp, gray) after it.
    Returns {"blobs": [{x, y, core_x, core_y, peak, area, onset_s}], "shot": blob or None, "threshold"}."""
    import cv2
    if len(pre) < 2 or not post:
        return dict(blobs=[], shot=None, error="frames")
    pre_m = np.median(np.stack(pre), axis=0).astype(np.float32)
    pre_m = np.maximum(pre_m, 1.0)
    settled = [g for t, g in post if SETTLED[0] <= t - peak_ts <= SETTLED[1]]
    if not settled:
        return dict(blobs=[], shot=None, error="no settled frames")
    fin = np.median(np.stack(settled), axis=0).astype(np.float32)

    def darkening(img):
        d = 1.0 - img / pre_m
        return cv2.GaussianBlur(d - cv2.blur(d, (31, 31)), (0, 0), 0.8)

    d_fin = darkening(fin)
    mad = float(np.median(np.abs(d_fin - np.median(d_fin)))) * 1.4826
    thr = max(MIN_DARK, 6.0 * mad)
    n, lab, st, _ = cv2.connectedComponentsWithStats((d_fin >= thr).astype(np.uint8), connectivity=8)
    seq = sorted(((t, g) for t, g in post if 0.0 <= t - peak_ts <= ONSET_WINDOW), key=lambda q: q[0])
    times = np.array([t - peak_ts for t, _ in seq])
    D = np.stack([darkening(g.astype(np.float32)) for _, g in seq]) if seq else None   # (frames, h, w)
    blobs = []
    for i in range(1, n):
        area = int(st[i, cv2.CC_STAT_AREA])
        if not MIN_AREA <= area <= MAX_AREA or D is None:
            continue
        ys, xs = np.nonzero(lab == i)
        w = d_fin[ys, xs]
        core = w >= 0.7 * float(w.max())
        cw = w[core]
        # per-pixel onset: first frame in which the pixel reached ONSET_FRACTION of its settled darkening.
        # Only pixels that end up clearly dark (>= half the blob peak) vote; inside a blob where the hole and a
        # moving flap merged, the earliest pixels are the hole.
        strong = w >= 0.5 * float(w.max())
        sy, sx, sw = ys[strong], xs[strong], w[strong]
        frac = D[:, sy, sx] / np.maximum(sw, 1e-6)[None, :]
        reached = frac >= ONSET_FRACTION
        first = np.where(reached.any(axis=0), reached.argmax(axis=0), len(times))
        k = int(first.min())
        onset = None if k >= len(times) else round(float(times[k]), 3)
        early = first == k
        ew = sw[early]
        blobs.append(dict(x=float((xs * w).sum() / w.sum()), y=float((ys * w).sum() / w.sum()),
                          core_x=float((xs[core] * cw).sum() / cw.sum()), core_y=float((ys[core] * cw).sum() / cw.sum()),
                          onset_x=float((sx[early] * ew).sum() / ew.sum()), onset_y=float((sy[early] * ew).sum() / ew.sum()),
                          peak=float(w.max()), mass=float(w.sum()), area=area, onset_s=onset,
                          onset_pixels=int(early.sum())))
    timed = [b for b in blobs if b["onset_s"] is not None]
    shot = min(timed, key=lambda b: (b["onset_s"], -b["peak"])) if timed else None
    return dict(blobs=sorted(blobs, key=lambda b: -b["mass"]), shot=shot, threshold=round(thr, 4))
