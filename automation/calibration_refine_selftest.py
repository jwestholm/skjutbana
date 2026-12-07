"""CPU selftest: dot-grid calibration refinement + lens model residual polynomial (no camera/projector).

    SDL_VIDEODRIVER=dummy python3 -m automation.calibration_refine_selftest
"""
from __future__ import annotations

import numpy as np

from src.engine import calibration_refine as cr
from src.engine import lens_model

VP = (20.0, 10.0, 760.0, 580.0)


def _truth_screen_to_camera(pts):
    """A synthetic projector+camera: homography, radial camera distortion and a smooth projector warp."""
    import cv2
    s = np.asarray(pts, float).reshape(-1, 2)
    warp = np.stack([2.5 * np.sin(s[:, 1] / 290.0), -1.8 * np.cos(s[:, 0] / 380.0)], 1)  # projector-side, px
    H = np.array([[2.1, 0.05, 1500.0], [0.02, 1.95, 900.0], [1e-6, 2e-6, 1.0]])
    u = cv2.perspectiveTransform((s + warp).reshape(-1, 1, 2), H).reshape(-1, 2)
    m = dict(cx=1920.0, cy=1080.0, n=3840.0, k1=-0.08, k2=0.01)
    return lens_model.distort_points(u, m)


def test_poly_roundtrip_and_absent_poly_unchanged():
    cam = _truth_screen_to_camera(cr.grid_points(VP))
    scr = np.asarray(cr.grid_points(VP))
    model = cr.fit_model(cam, scr)
    pm = lens_model.parse({"camera_distortion": model})
    assert pm is not None and "poly" in pm
    for (x, y) in [(30.0, 20.0), (400.0, 300.0), (770.0, 585.0)]:
        cx, cy = lens_model.screen_to_camera(pm, x, y)
        bx, by = lens_model.camera_to_screen(pm, cx, cy)
        assert abs(bx - x) < 1e-3 and abs(by - y) < 1e-3, (x, y, bx, by)
    plain = dict(model); plain.pop("screen_residual_poly")
    pp = lens_model.parse({"camera_distortion": plain})
    assert "poly" not in pp
    a = lens_model.camera_to_screen(pp, 2000.0, 1300.0)
    m, H, _ = lens_model.fit(cam, scr)   # same fit -> identical base mapping
    assert np.allclose(a, lens_model.camera_to_screen(lens_model.parse({"camera_distortion": m}), 2000.0, 1300.0))
    bad = dict(model, screen_residual_poly=dict(degree=3, center=[0, 0], scale=[0, 1], coef_x=[0] * 10, coef_y=[0] * 10))
    assert "poly" not in lens_model.parse({"camera_distortion": bad})       # invalid poly ignored


def test_poly_beats_lens_only_on_projector_warp():
    pts = cr.grid_points(VP)
    cam = _truth_screen_to_camera(pts)
    scr = np.asarray(pts)
    cv = cr.cross_validate(cam, scr, np.arange(len(pts)))
    m, H, _ = lens_model.fit(cam[::2], scr[::2])
    base = lens_model.map_camera_points(lens_model.parse({"camera_distortion": m}), cam[1::2])
    lens_only = float(np.median(np.hypot(*(base - scr[1::2]).T)))
    assert cv["median"] < 0.5 * lens_only, (cv, lens_only)
    assert cv["max"] < 1.0, cv


def test_identify_unique_and_refine_end_to_end():
    import cv2
    pts = cr.grid_points(VP)
    cam = _truth_screen_to_camera(pts)
    green = np.full((2160, 3840), 200, np.uint8)
    for x, y in cam:
        cv2.circle(green, (int(round(x)), int(round(y))), 5, 30, -1)
    green = cv2.GaussianBlur(green, (5, 5), 1.0)
    # preliminary mapping deliberately off by a few px (as an ArUco-only fit would be)
    m0, _, _ = lens_model.fit(cam[::3] + 3.0, np.asarray(pts)[::3])
    pm0 = lens_model.parse({"camera_distortion": m0})
    r = cr.refine(green, VP, lambda x, y: lens_model.screen_to_camera(pm0, x, y))
    assert r["ok"], r["report"]
    assert r["report"]["observed"] == len(pts)
    assert r["report"]["cv"]["max"] < 1.5, r["report"]
    # duplicate claims are rejected
    assert cr.identify([(10.0, 10.0)], [(11.0, 10.0), (9.0, 10.0)]) == [None, None]
    # too few dots -> not ok (fallback to ArUco path)
    r2 = cr.refine(np.full((2160, 3840), 200, np.uint8), VP, lambda x, y: lens_model.screen_to_camera(pm0, x, y))
    assert not r2["ok"]


def _green_with(cam, shifted=()):
    import cv2
    green = np.full((2160, 3840), 200, np.uint8)
    for i, (x, y) in enumerate(cam):
        dx = 16.0 if i in shifted else 0.0           # a misread dot (e.g. a patch on the board next to it)
        cv2.circle(green, (int(round(x + dx)), int(round(y))), 5, 30, -1)
    return cv2.GaussianBlur(green, (5, 5), 1.0)


def test_a_few_misread_dots_are_dropped_many_still_fail():
    # 2026-12-03: one dot ~18 px off made every startup calibration fail (desktop fallback).
    pts = cr.grid_points(VP)
    cam = _truth_screen_to_camera(pts)
    m0, _, _ = lens_model.fit(cam[::3] + 3.0, np.asarray(pts)[::3])
    pm0 = lens_model.parse({"camera_distortion": m0})
    s2c = lambda x, y: lens_model.screen_to_camera(pm0, x, y)
    r = cr.refine(_green_with(cam, shifted={77}), VP, s2c)
    assert r["ok"], r["report"]
    assert len(r["report"].get("dropped_outliers", [])) >= 1, r["report"]
    assert r["report"]["cv"]["max"] < 1.5, r["report"]
    bad = cr.refine(_green_with(cam, shifted=set(range(5, 190, 9))), VP, s2c)    # 21 misread dots: not a fluke
    assert not bad["ok"], bad["report"]


def test_calibration_check_exit_status():
    from automation.bench.calibration_check import exit_status
    for status in ("FAIL", "UNAVAILABLE", "PASS"):
        report = {"fresh_fit_successes": 8, "saved_calibration_validation": {"status": status}}
        assert exit_status(report, save_requested=False) == int(status != "PASS")
        assert exit_status(report, save_requested=True) == 1
        assert exit_status(dict(report, saved=True), save_requested=True) == 0
    assert exit_status({}, save_requested=False) == 1


def main():
    tests = [test_poly_roundtrip_and_absent_poly_unchanged, test_poly_beats_lens_only_on_projector_warp,
             test_identify_unique_and_refine_end_to_end, test_a_few_misread_dots_are_dropped_many_still_fail,
             test_calibration_check_exit_status]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"calibration_refine selftest: {len(tests)}/{len(tests)} OK")


if __name__ == "__main__":
    main()
