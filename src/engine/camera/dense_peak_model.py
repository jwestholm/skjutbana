"""Per-peak features + small logistic scorer for dense OBJECT candidates (SHADOW research, default off).

One implementation shared by the offline dataset tool (automation/can_peak_dataset.py) and the live
OBJECT dense query, so offline and live scores are computed by the same code.  Tiles are per frozen region:
camera AABB + 36 px margin, grey via detector_gray (pointwise), PRE = recorded PRE frames, POST = the dense
POST frames.  The model never decides gameplay here; the live query only logs what it would have done.

Enable live shadow scoring with SKJUTBANA_OBJECT_DENSE_MODEL=<model.json> (from automation/can_peak_model.py).
"""
from __future__ import annotations

import json
import math
import os

import numpy as np

from src.engine.shot_dense_h15 import _core_bipolar, dense_top

RADII = (0, 1, 2, 3, 4, 6, 8)
FEATURES = (["s", "core", "bipolar", "rank", "ratio_next", "s_over_tile_median"]
            + [f"prof{r}" for r in RADII] + [f"prof{r}_z" for r in RADII]
            + ["pre_tstd", "post_tstd", "post_min_dk", "post_max_dk", "pre_max_dk", "consist", "edge", "local_level"])
FEATURES_V2 = FEATURES + ["is_bright"]        # v2: bright candidates (some real holes appear bright)
TILE_MARGIN = 36


# Version describes measurement inputs, not gameplay acceptance or model promotion.
FEATURE_CONTRACT = "dense_peak_v1_gray_float32_region36_pre3_post3"


def feature_crop(frame, bounds, *, already_gray=False):
    """Canonical camera crop, pointwise detector luma, float32 in 0..255 units.

    already_gray marks detector_gray output (including float synthetic stamps).
    It must not apply the optional L* LUT for a second time.
    """
    from src.engine.camera.detector_luma import detector_gray
    x0, y0, x1, y1 = bounds
    crop = frame[y0:y1, x0:x1]
    return np.asarray(crop if already_gray else detector_gray(crop), dtype=np.float32)


def post_eligible(timestamp, peak, age=.35):
    return timestamp - peak >= age


def feature_frame_indices(timestamps, peak, pre_times, *, next_peak=math.inf,
                          age=.35, need=3, deadline=1.2):
    """Recorded-input adapter: exact last-three PRE; first distinct eligible POST.

    Match timestamps to 2ms log precision, never substitute a newer PRE. Reject
    noncausal, unordered, stale or missing PRE. Deadline is inclusive; next-shot is a strict
    boundary. This cannot reconstruct unrecorded live delivery/ring eviction.
    """
    ts = np.asarray(timestamps, dtype=float)
    pre_times = list(pre_times)[-3:]
    if (not len(ts) or not pre_times or any(t >= peak for t in pre_times)
            or peak - max(pre_times) > .5
            or any(a >= b for a, b in zip(pre_times, pre_times[1:]))):
        return [], []
    pre = [int(np.argmin(np.abs(ts - t))) for t in pre_times]
    if any(abs(ts[i] - t) > .002 for i, t in zip(pre, pre_times)) or len(set(pre)) != len(pre):
        return [], []
    actual = ts[pre]
    if (np.any(actual >= peak) or peak - actual[-1] > .5
            or np.any(np.diff(actual) <= 0)):
        return [], []
    end = peak + deadline
    post = []
    for i in np.flatnonzero(post_eligible(ts, peak, age) & (ts <= end) & (ts < next_peak)):
        if post and ts[i] <= ts[post[-1]]:
            continue
        post.append(int(i))
        if len(post) == need:
            break
    return (pre, post) if len(post) == need else ([], [])


def feature_tiles(tiles, *, bright_candidates=False):
    """One shared feature-vector and deduplication entry for live/offline tiles.

    Each tile owns float32 detector-luma PRE/POST stacks and camera bounds.
    Bright vectors describe the swapped stacks, retaining historical units/signs.
    Profiles use the nominated centre and multi-POST median. dense_top currently
    nominates integer pixel centres; fractional centres are supported by ring_mean.
    """
    rows = []
    for bright in ((False, True) if bright_candidates else (False,)):
        part = []
        for tile in tiles:
            if not len(tile['post']):
                continue
            x0, y0 = tile['bounds'][:2]
            part.extend((cx, cy, s, f + ([float(bright)] if bright_candidates else []))
                        for cx, cy, s, f in tile_peaks(
                            np.asarray(tile['pre'], np.float32), np.asarray(tile['post'], np.float32),
                            x0, y0, bright=bright))
        rows.extend(dedupe(part))
    return rows


def ring_mean(a, x, y, r0, r1, d=None):
    if d is None:
        h, w = a.shape[-2:]
        yy, xx = np.mgrid[0:h, 0:w]
        d = np.hypot(xx - x, yy - y)
    m = (d >= r0) & (d < r1)
    return a[..., m].mean(axis=-1) if m.any() else np.zeros(a.shape[:-2])


def tile_bounds(camera_aabb):
    x, y, w, h = camera_aabb
    return (max(int(x) - TILE_MARGIN, 0), max(int(y) - TILE_MARGIN, 0),
            int(math.ceil(x + w)) + TILE_MARGIN, int(math.ceil(y + h)) + TILE_MARGIN)


def tile_peaks(pre_s, post_s, x0, y0, bright=False):
    """pre_s/post_s: float32 stacks (n, h, w) of one tile.  Returns [(cx, cy, s, feature_vector)].
    bright=True searches brightening dots by swapping PRE/POST (features then describe the brightening)."""
    if bright:
        pre_s, post_s = post_s, pre_s
    pre_m, post_m = np.median(pre_s, 0), np.median(post_s, 0)
    tops = dense_top(pre_m, post_m, top_n=6)
    ss = [t[2] for t in tops]
    med_s = float(np.median(ss)) if ss else 1.0
    out = []
    for k, (px, py, s) in enumerate(tops):
        xi, yi = int(round(px)), int(round(py))
        win = (slice(max(yi - 12, 0), yi + 13), slice(max(xi - 12, 0), xi + 13))
        pre_w, post_w = pre_s[(slice(None),) + win], post_s[(slice(None),) + win]
        cx_l, cy_l = px - win[1].start, py - win[0].start
        pm, qm = np.median(pre_w, 0), np.median(post_w, 0)
        hh, ww = pm.shape
        yy, xx = np.mgrid[0:hh, 0:ww]
        d = np.hypot(xx - cx_l, yy - cy_l)          # one distance grid per peak
        diff = pm - qm
        outer = ring_mean(diff, cx_l, cy_l, 9, 12.5, d)
        prof = [float(ring_mean(diff, cx_l, cy_l, r, r + 1, d) - outer) for r in RADII]
        tstd = float(np.median(np.abs(pre_w - pm), axis=0).mean()) + 0.5

        def spot(a):   # darkening proxy: surrounding ring minus centre
            return ring_mean(a, cx_l, cy_l, 4, 7, d) - ring_mean(a, cx_l, cy_l, 0, 2, d)
        dk_post, dk_pre = spot(post_w), spot(pre_w)
        core, bip = _core_bipolar(pre_m, post_m, px, py)
        g = np.hypot(*np.gradient(pm))
        nxt = ss[k + 1] if k + 1 < len(ss) else 0.0
        f = [s, core, bip, k, s / nxt if nxt > 0 else 3.0, s / max(med_s, 1e-3)] + prof + [p / tstd for p in prof] + [
            tstd, float(np.median(np.abs(post_w - qm), axis=0).mean()), float(-dk_post.max()), float(-dk_post.min()),
            float(-dk_pre.min()), float(-dk_post.max() + dk_pre.min()),
            float(g[max(int(cy_l) - 4, 0):int(cy_l) + 5, max(int(cx_l) - 4, 0):int(cx_l) + 5].mean()), float(pm.mean())]
        out.append((x0 + px, y0 + py, float(s), f))
    return out


def dedupe(rows, key_xy=lambda r: (r[0], r[1]), key_s=lambda r: r[2]):
    uniq = []
    for r in sorted(rows, key=lambda r: -key_s(r)):
        if all(math.hypot(key_xy(r)[0] - key_xy(q)[0], key_xy(r)[1] - key_xy(q)[1]) > 3 for q in uniq):
            uniq.append(r)
    return uniq


class PeakModel:
    def __init__(self, path):
        m = json.load(open(path))
        self.path = path
        self.kind = m.get("kind", "logreg")
        if self.kind == "stumps":
            self.trees = [tuple(t) for t in m["trees"]]
        elif self.kind == "mlp":
            self.W1, self.b1 = np.array(m["W1"]), np.array(m["b1"])
            self.W2, self.b2 = np.array(m["W2"]), float(m["b2"])
        else:
            self.w, self.b = np.array(m["w"]), float(m["b"])
        self.mu, self.sd = np.array(m["mu"]), np.array(m["sd"])
        self.tau = float(m["tau"])
        self.ambig_p = float(m.get("ambig_p", 0.85))
        self.features = list(m["features"])
        assert self.features in (list(FEATURES), list(FEATURES_V2)), "feature list mismatch"
        self.uses_bright = self.features == list(FEATURES_V2)

    def p(self, feats):
        X = (np.asarray(feats, np.float64) - self.mu) / self.sd
        X = np.atleast_2d(X)
        if self.kind == "stumps":
            z = np.zeros(len(X))
            for j, t, vl, vr in self.trees:
                z += np.where(X[:, int(j)] <= t, vl, vr)
        elif self.kind == "mlp":
            z = np.tanh(X @ self.W1 + self.b1) @ self.W2 + self.b2
        else:
            z = X @ self.w + self.b
        return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


_MODEL = None


def live_model():
    global _MODEL
    path = os.environ.get("SKJUTBANA_OBJECT_DENSE_MODEL")
    if not path:
        return None
    if _MODEL is None or _MODEL.path != path:
        _MODEL = PeakModel(path)
    return _MODEL
