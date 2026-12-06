"""Dense dot-grid refinement of the camera<->screen calibration (2026-11-25).

Why: ArUco gives 24 marker centres at most, and live often only 11-14 decode (bottom rows blur), so the mapping is
extrapolated at the board edges.  Measured against an independent projected dot grid (88 dots over the viewport,
`geometryCheck`), the saved calibration erred median 1.58 / p90 3.99 / max 9.58 game px (bottom-right worst).
Fitting the existing radial lens model plus a cubic screen-plane residual polynomial on the dot grid, trained on one
parity of the grid and tested on the other parity of a DIFFERENT run: median 0.41 / p90 0.70 / max 1.58 px
(/data/skjutbana/evaluation_runs/calib_study_20261125/geo_eval.json).

Flow (startup_calibration): ArUco fit -> preliminary lens mapping -> project an 11 x 8 dark-dot grid on white ->
median camera frame -> each dot identified at its predicted camera position (unique, <= IDENT_PX) -> fit lens +
residual polynomial -> parity cross-validation gate.  On any failure the ArUco calibration path is used unchanged.
Pure functions here (selftested); rendering/capture stay in startup_calibration.
"""
from __future__ import annotations

import math
from typing import Sequence

import numpy as np

import os as _os
GRID_NX, GRID_NY = (int(v) for v in _os.environ.get("SKJUTBANA_CALIB_GRID", "16x12").lower().split("x"))
GRID_MARGIN = 6.0       # client px inside the viewport edges
DOT_R = 3               # client px
IDENT_PX = 25.0         # camera px between predicted and observed dot
POLY_DEGREE = int(_os.environ.get("SKJUTBANA_CALIB_POLY_DEGREE", "4"))
MIN_DOTS = int(0.8 * GRID_NX * GRID_NY)   # 70 of 88 for the default grid
MAX_CV_P90 = 2.0        # game/client px, parity cross-validation
MAX_CV_MAX = 4.0
# A few dots may be misread (2026-12-03: one dot 18 px off after the board's holes were patched; every startup
# calibration was rejected and the window fell back to the desktop). Up to this many gross outliers are dropped;
# the remaining dots must still pass the same cross-validation limits.
MAX_OUTLIER_FRACTION = 0.02


def grid_points(viewport) -> list[tuple[float, float]]:
    """Client-pixel dot centres over a viewport (x, y, w, h)."""
    x, y, w, h = (float(v) for v in viewport)
    # Integer pixels: the dots are drawn at whole pixels, so the truth must be exactly what is drawn.
    return [(float(round(x + GRID_MARGIN + i * (w - 2 * GRID_MARGIN) / (GRID_NX - 1))),
             float(round(y + GRID_MARGIN + j * (h - 2 * GRID_MARGIN) / (GRID_NY - 1))))
            for j in range(GRID_NY) for i in range(GRID_NX)]


def render_grid(screen, viewport) -> None:
    import pygame
    screen.fill((245, 245, 245))
    for x, y in grid_points(viewport):
        pygame.draw.circle(screen, (8, 8, 8), (int(round(x)), int(round(y))), DOT_R)


def find_dots(green: np.ndarray, min_dark: float = 25.0) -> list[tuple[float, float]]:
    """Weighted centroids of small dark blobs in a (median) green camera frame."""
    import cv2
    g = green.astype(np.float32)
    dark = cv2.medianBlur(green, 41).astype(np.float32) - g
    n, lab, st, _ = cv2.connectedComponentsWithStats((dark > min_dark).astype(np.uint8))
    out = []
    for i in range(1, n):
        if not 6 <= st[i, 4] <= 600:
            continue
        x0, y0, w, h = (int(v) for v in st[i, :4])
        wgt = dark[y0:y0 + h, x0:x0 + w] * (lab[y0:y0 + h, x0:x0 + w] == i)
        s = float(wgt.sum())
        if s > 0:
            yy, xx = np.mgrid[y0:y0 + h, x0:x0 + w]
            out.append((float((wgt * xx).sum() / s), float((wgt * yy).sum() / s)))
    return out


def identify(found, predicted_camera, max_distance=IDENT_PX) -> list:
    """Return unique nearest marker observations within the given camera-pixel distance."""
    if not found:
        return [None] * len(predicted_camera)
    f = np.asarray(found, dtype=np.float64)
    picks = []
    for p in predicted_camera:
        if p is None:
            picks.append(None)
            continue
        d = np.hypot(f[:, 0] - p[0], f[:, 1] - p[1])
        k = int(np.argmin(d))
        picks.append(k if d[k] <= max_distance else None)
    counts = {}
    for k in picks:
        if k is not None:
            counts[k] = counts.get(k, 0) + 1
    return [None if k is None or counts[k] > 1 else tuple(f[k]) for k in picks]


def fit_model(cam: Sequence, scr: Sequence, degree: int = POLY_DEGREE):
    """Radial lens model + homography (lens_model.fit) + screen residual polynomial -> camera_distortion dict."""
    from src.engine import lens_model
    cam = np.asarray(cam, dtype=np.float64).reshape(-1, 2)
    scr = np.asarray(scr, dtype=np.float64).reshape(-1, 2)
    model, H, rms = lens_model.fit(cam, scr)
    parsed = lens_model.parse({"camera_distortion": model})
    base = lens_model.map_camera_points(parsed, cam)
    center = scr.mean(axis=0)
    scale = np.maximum(np.abs(scr - center).max(axis=0), 1.0)
    A = lens_model.poly_terms(base, degree, center, scale)
    coef, *_ = np.linalg.lstsq(A, scr - base, rcond=None)
    model["screen_residual_poly"] = dict(degree=degree, center=center.tolist(), scale=scale.tolist(),
                                         coef_x=coef[:, 0].tolist(), coef_y=coef[:, 1].tolist())
    return model


def map_with(model, cam) -> np.ndarray:
    from src.engine import lens_model
    return lens_model.map_camera_points(lens_model.parse({"camera_distortion": model}), cam)


def cross_validate(cam, scr, index, per_point=False) -> dict:
    """Fit on one parity of the grid index, test on the other (both ways)."""
    cam = np.asarray(cam, dtype=np.float64)
    scr = np.asarray(scr, dtype=np.float64)
    index = np.asarray(index)
    errs = []
    per = np.full(len(index), np.nan)
    for parity in (0, 1):
        tr, te = index % 2 == parity, index % 2 != parity
        if tr.sum() < 20 or te.sum() < 1:
            continue
        m = fit_model(cam[tr], scr[tr])
        e = np.hypot(*(map_with(m, cam[te]) - scr[te]).T)
        per[te] = e
        errs.extend(e.tolist())
    if not errs:
        return dict(n=0)
    e = np.sort(np.asarray(errs))
    out = dict(n=len(e), median=float(np.median(e)), p90=float(e[int(0.9 * (len(e) - 1))]), max=float(e[-1]))
    if per_point:
        out["per_point"] = per
    return out


def refine(green: np.ndarray, viewport, screen_to_camera) -> dict:
    """Full dot-grid stage on a median green frame.  Returns dict(ok, model?, report)."""
    pts = grid_points(viewport)
    pred = []
    for x, y in pts:
        try:
            p = screen_to_camera(x, y)
            pred.append(None if p is None or not all(map(math.isfinite, p)) else (float(p[0]), float(p[1])))
        except Exception:
            pred.append(None)
    obs = identify(find_dots(green), pred)
    idx = [i for i, o in enumerate(obs) if o is not None]
    report = dict(dots=len(pts), observed=len(idx))
    if len(idx) < MIN_DOTS:
        return dict(ok=False, report=dict(report, reason=f"only {len(idx)} dots identified (need {MIN_DOTS})"))
    cam = [obs[i] for i in idx]
    scr = [pts[i] for i in idx]
    cv = cross_validate(cam, scr, idx, per_point=True)
    per = cv.pop("per_point", None)
    if (cv.get("n", 0) and cv["max"] > MAX_CV_MAX and cv["p90"] <= MAX_CV_P90 and per is not None):
        bad = [k for k in range(len(idx)) if np.isfinite(per[k]) and per[k] > MAX_CV_MAX]
        if 0 < len(bad) <= max(2, int(MAX_OUTLIER_FRACTION * len(idx))):
            report["dropped_outliers"] = [dict(screen=[round(v, 1) for v in scr[k]], cv_px=round(float(per[k]), 2))
                                          for k in bad]
            keep = [k for k in range(len(idx)) if k not in set(bad)]
            cam, scr, idx = [cam[k] for k in keep], [scr[k] for k in keep], [idx[k] for k in keep]
            cv = cross_validate(cam, scr, idx)
    report["cv"] = {k: (round(v, 3) if isinstance(v, float) else v) for k, v in cv.items()}
    if cv.get("n", 0) == 0 or cv["p90"] > MAX_CV_P90 or cv["max"] > MAX_CV_MAX:
        return dict(ok=False, report=dict(report, reason="cross-validation above limits"))
    model = fit_model(cam, scr)
    res = np.hypot(*(map_with(model, cam) - np.asarray(scr)).T)
    model["fit"] = dict(source="dot_grid_v1", dots=len(idx), rms_screen_px=float(np.sqrt((res ** 2).mean())),
                        cv_median_screen_px=cv["median"], cv_p90_screen_px=cv["p90"], cv_max_screen_px=cv["max"],
                        accepted=True)
    report["fit_rms"] = round(float(np.sqrt((res ** 2).mean())), 3)
    return dict(ok=True, model=model, report=report, camera_points=cam, screen_points=scr)
