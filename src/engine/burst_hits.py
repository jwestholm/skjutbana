"""Multi-hole ("burst" / semiskott) evidence on one camera crop - the single shared decision (2026-12-04).

A burst of quick shots (CO2 doubles 0.23-0.6 s, 3-5 shot strings, two shooters) leaves several new holes between one
PRE taken before the first shot and POST frames taken after the last.  The per-shot dense rule cannot see them: its
POST window is cut by the next peak, and its single-winner 1.15x ratio rejects every frame with two real holes.

evaluate() verifies EVERY candidate on its own with the live whole-viewport gates (shot_dense_hit / object_physical
_query._dense_observe): dense_top matched filter, s >= 11, hole-like core/bipolar, core <= 0.75 (not animation), PRE
light floor, and fixed-XY support on every PRE x POST pair (A, and B when given).  No winner ratio between holes, no
forced count, no coordinate adjustment.  The result is an UNORDERED list of supported hole locations; which shot made
which hole is not observable.  A merged pair of close holes is one location (multiplicity unknown).

Pure function on arrays: the live owner query and the offline harness
(/data/skjutbana/evaluation_runs/burst_mode_20261204) call the same code.  Not wired into gameplay yet: no game can
receive a burst award until a per-game declaration, the registry owner/member state and live verification exist
(Codex review design_r1, 2026-12-04).
"""
from __future__ import annotations

import os

import numpy as np

CONTRACT = "burst_hits_v1_dense_top_pre3_postA3_postB3"


def _f(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return float(default)


def _median0(stack):
    if len(stack) == 3:
        a, b, c = stack[0], stack[1], stack[2]
        return np.maximum(np.minimum(a, b), np.minimum(np.maximum(a, b), c))
    return np.median(np.stack(stack), axis=0)


KEYS = ("min_s", "min_core", "strong_core", "max_bip", "max_core", "min_level", "top_n", "n_frames")


def live_config() -> dict:
    """Resolve the live dense-viewport acceptance values ONCE at the call site (same env names as
    object_physical_query._dense_observe); evaluate() itself never reads the environment."""
    from src.engine.shot_dense_hit import MIN_PRE_LEVEL
    return dict(min_s=_f("SKJUTBANA_OBJECT_DENSE_MIN_S", 11.0), min_core=_f("SKJUTBANA_OBJECT_DENSE_MIN_CORE", 0.09),
                strong_core=_f("SKJUTBANA_OBJECT_DENSE_STRONG_CORE", 0.4), max_bip=_f("SKJUTBANA_OBJECT_DENSE_MAX_BIPOLAR", 1.8),
                max_core=_f("SKJUTBANA_SHOT_DENSE_MAX_CORE", 0.75), min_level=float(MIN_PRE_LEVEL),
                top_n=int(_f("SKJUTBANA_BURST_TOP_N", 8)), n_frames=3)


def _invalid(pre, post_a, post_b, g):
    """Fail-closed input contract: exactly n_frames PRE and A frames, B empty or n_frames, one 2-D shape, finite."""
    if set(KEYS) - set(g):
        return "config_keys"
    if not all(isinstance(g[k], (int, float)) and np.isfinite(g[k]) for k in KEYS):
        return "config_values"
    n = int(g["n_frames"])
    if len(pre) != n or len(post_a) != n or len(post_b) not in (0, n):
        return "frame_count"
    shapes = {np.shape(f) for f in (*pre, *post_a, *post_b)}
    if len(shapes) != 1 or len(next(iter(shapes))) != 2 or min(next(iter(shapes))) < 64:
        return "frame_shape"
    if not all(np.isfinite(np.asarray(f, np.float32)).all() for f in (*pre, *post_a, *post_b)):
        return "non_finite"
    return None


def _hole_like(core: float, bip: float, g: dict) -> bool:
    return core >= g["min_core"] and (core >= g["strong_core"] or bip <= g["max_bip"])


def evaluate(pre, post_a, post_b=None, *, config, origin=(0.0, 0.0), valid_mask=None) -> dict:
    """pre / post_a / post_b: float32 detector-grey frames of ONE camera crop (same shape); origin = the crop's camera
    (x0, y0); config = live_config() resolved by the caller.  Returns dict(status, holes=[...], rejected=[...],
    contract, config, used_b).  status 'ok' or 'invalid_input:<why>' (fail closed: no holes).  Each entry:
    camera_xy, s, core, bipolar, level, and for rejected the first failed gate."""
    from src.engine.shot_dense_h15 import dense_top, _core_bipolar
    g = dict(config)
    pre = list(pre or [])
    post_a = list(post_a or [])
    post_b = list(post_b or [])
    out = dict(status="ok", holes=[], rejected=[], contract=CONTRACT, config=g, used_b=bool(post_b))
    why = _invalid(pre, post_a, post_b, g)
    if why:
        out["status"] = "invalid_input:" + why
        return out
    pre = [np.asarray(p, np.float32) for p in pre]
    post_a = [np.asarray(p, np.float32) for p in post_a]
    post_b = [np.asarray(p, np.float32) for p in post_b]
    pre_m, a_m = _median0(pre), _median0(post_a)
    h, w = pre_m.shape
    ox, oy = float(origin[0]), float(origin[1])
    kw = {} if valid_mask is None else {"valid_mask": valid_mask}
    for x, y, s in dense_top(pre_m, a_m, top_n=int(g["top_n"]), **kw):
        core, bip = _core_bipolar(pre_m, a_m, x, y)
        c = dict(camera_xy=[x + ox, y + oy], s=float(s), core=float(core), bipolar=float(bip))
        xi, yi = int(round(x)), int(round(y))
        why = None
        if s < g["min_s"]:
            why = "s"
        elif not _hole_like(core, bip, g):
            why = "not_hole_like"
        elif core > g["max_core"]:
            why = "core_above_max"
        elif not (20 <= xi < w - 20 and 20 <= yi < h - 20):
            why = "edge"
        if why is None:
            c["level"] = level = float(np.median(np.median(np.stack([p[yi - 12:yi + 13, xi - 12:xi + 13] for p in pre]), axis=0)))
            if level < g["min_level"]:
                why = "light_floor"
        if why is None:
            for name, posts in (("A", post_a), ("B", post_b)):
                for p in pre:
                    for q in posts:
                        pc, pb = _core_bipolar(p, q, x, y)
                        if not _hole_like(pc, pb, g):
                            why = f"pair_{name}"
                            break
                    if why:
                        break
                if why:
                    break
        if why is None:
            out["holes"].append(c)
        else:
            c["reject"] = why
            out["rejected"].append(c)
    out["holes"].sort(key=lambda c: -c["s"])
    return out
