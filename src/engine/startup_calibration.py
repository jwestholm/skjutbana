"""Automatic recalibration at application start and after the game window moves (Jimmy 2026-11-25).

Why: the ceiling-mounted projector is switched on/off with a physical button (pressing it nudges the projector) and is
sometimes re-aimed; a 22 camera-px (~1 cm) drift was measured on 2026-11-25.  Every hit decision maps camera XY to game
XY through this calibration, so it is refreshed whenever the setup may have changed.

Behaviour: when requested (startup, setWindowPos, a WINDOWMOVED event after the window settles) the live loop shows
the ArUco marker board for ~1.5 s, fits a fresh calibration on several camera frames and - only if the fit is good
(enough markers, low reprojection error) - backs up content/settings.json to /data/skjutbana/backups and saves +
applies the new calibration (the optional lens model is kept only if it beats the plain homography).  On failure the
previous calibration stays and a clear warning is printed.  SKJUTBANA_AUTO_CALIBRATE=0 disables it.
"""
from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

MIN_MARKERS = 12
MAX_REPROJECTION_PX = 3.0
SETTLE_S = 1.5
FRAMES = 6
MOVE_DEBOUNCE_S = 1.0


_QUIT_SEEN = False


def _drain_events(pygame) -> None:
    """Service the window while the markers are shown WITHOUT leaving events queued.

    2026-11-25: pygame.event.pump() here let SDL/pygame window events (WINDOWLEAVE when the window moves under
    the mouse) pile up for the ~3 s calibration; the next main-loop event.get() then corrupted pygame's small-object
    memory.  Every run whose calibration was rejected (main loop resumes at once) segfaulted ~1 s later at a
    random site (audio thread, json, pygame.event.get): 8/8 crashes; draining with get() instead: 0/4; a passing
    calibration (main thread busy longer) 0/5; dropping only WINDOWLEAVE from the queue: 0/2.  Calibration ignores
    input; a QUIT is re-posted afterwards.
    """
    global _QUIT_SEEN
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            _QUIT_SEEN = True


def _repost_quit(pygame) -> None:
    global _QUIT_SEEN
    if _QUIT_SEEN:
        _QUIT_SEEN = False
        pygame.event.post(pygame.event.Event(pygame.QUIT))


def _save_frame(frame, reason: str, index: int) -> None:
    """Opt-in measurement: SKJUTBANA_CALIB_SAVE_DIR keeps the raw marker frames for offline evaluation."""
    root = os.environ.get("SKJUTBANA_CALIB_SAVE_DIR")
    if not root:
        return
    try:
        import cv2
        d = Path(root) / f"{time.strftime('%Y%m%dT%H%M%S', time.localtime(_RUN_T0[0]))}_{reason}"
        d.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(d / f"frame_{index:02d}.png"), frame)
    except Exception as exc:
        print(f"[AUTO-CALIBRATION] frame save failed: {exc}", flush=True)


_RUN_T0 = [time.time()]


class AutoCalibration:
    def __init__(self) -> None:
        self.pending_reason: str | None = None
        self.pending_after = 0.0
        self.last_result: dict | None = None

    @staticmethod
    def enabled() -> bool:
        return os.environ.get("SKJUTBANA_AUTO_CALIBRATE", "1") != "0"

    def request(self, reason: str, delay_s: float = 0.0) -> None:
        if self.enabled():
            if self.pending_reason == "startup":   # startup placement + calibration always wins
                self.pending_after = max(self.pending_after, time.monotonic() + delay_s)
                return
            self.pending_reason = reason
            self.pending_after = time.monotonic() + delay_s

    def step(self, app) -> dict | None:
        """Call once per live frame; runs (blocking, ~2-3 s) when a request is due."""
        if self.pending_reason is None or time.monotonic() < self.pending_after:
            return None
        reason, self.pending_reason = self.pending_reason, None
        try:
            self.last_result = self.run(app, reason)
        except Exception as exc:   # never take the game down because of calibration
            self.last_result = dict(reason=reason, saved=False, error=f"{type(exc).__name__}: {exc}")
        if reason=='startup' and not self.last_result.get('saved') and not self.last_result.get('skipped'):
            from src.engine.display_guard import enter_desktop_preview
            enter_desktop_preview(app,'projector startup calibration failed; saved calibration kept')
            self.last_result['desktop_fallback']=True
        print(f"[AUTO-CALIBRATION] {self.last_result}", flush=True)
        return self.last_result

    def run(self, app, reason: str) -> dict:
        import pygame
        from src.engine.display_guard import projector_display_index
        if projector_display_index() is None:
            return dict(reason=reason,saved=False,skipped='no_projector_display')
        from src.engine.display_guard import desktop_preview
        if desktop_preview is True:
            return dict(reason=reason,saved=False,skipped='desktop_preview')
        _RUN_T0[0] = time.time()
        from src.engine.camera.aruco_calibrator import ArucoCalibrator
        from src.engine.camera.camera_manager import camera_manager
        screen = getattr(app, "screen", None) or pygame.display.get_surface()
        if reason == "startup":
            # Start where the projection was calibrated (same rule as automation.bench calibration-check);
            # a later move by the operator/API triggers its own recalibration at the new place.
            try:
                from src.engine.settings import load_camera_calibration
                from src.engine.display_window import display_window
                pos = (((load_camera_calibration() or {}).get("setup_at_calibration") or {}).get("window") or {}).get("sdl_desktop_position")
                if pos:
                    display_window().position = (int(pos[0]), int(pos[1]))
                    for _ in range(10):
                        _drain_events(pygame); time.sleep(0.03)
                    print(f"[AUTO-CALIBRATION] window at {display_window().position} display "
                          f"{display_window().display_index} (setup {list(pos)})", flush=True)
            except Exception as exc:
                print(f"[AUTO-CALIBRATION] startup window move failed: {exc!r}", flush=True)
        calibrator = ArucoCalibrator()
        if not calibrator.available or screen is None:
            return dict(reason=reason, saved=False, error="aruco or screen unavailable")
        end = time.monotonic() + SETTLE_S
        while time.monotonic() < end:
            _drain_events(pygame); calibrator.render_markers(screen); pygame.display.flip()
            camera_manager.update(); time.sleep(0.03)
        fits, frames = [], []
        for _ in range(FRAMES):
            _drain_events(pygame); calibrator.render_markers(screen); pygame.display.flip()
            time.sleep(0.12); camera_manager.update()
            frame = camera_manager.get_latest_frame()
            if frame is not None:
                fits.append(calibrator.detect_and_calibrate(frame))
                frames.append(frame)
                _save_frame(frame, reason, len(fits))
        if len(frames) >= 3:   # median of the settled frames: less noise, more decodable markers
            import cv2
            import numpy as np
            gray = np.median(np.stack([cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames]), axis=0).astype(np.uint8)
            fits.append(calibrator.detect_and_calibrate(cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)))
        frames.clear()
        good = [f for f in fits if getattr(f, "success", False)]
        refined = None
        if good and os.environ.get("SKJUTBANA_CALIB_DOT_GRID", "1") != "0":
            best_aruco = max(good, key=lambda f: (f.marker_count, -f.reprojection_error_px))
            refined = self._dot_grid(pygame, screen, calibrator, camera_manager, best_aruco, reason)
        _repost_quit(pygame)
        if refined is not None and refined.get("ok"):
            best = max(good, key=lambda f: (f.marker_count, -f.reprojection_error_px))
            best.calibration_dict["camera_distortion"] = refined["model"]
            res = dict(reason=reason, markers=int(best.marker_count),
                       reprojection_error_px=round(float(best.reprojection_error_px), 2), fits=f"{len(good)}/{len(fits)}",
                       dot_grid=refined["report"], lens_model_accepted=True)
            import config
            src = Path(getattr(config, "SETTINGS_PATH", "content/settings.json"))
            backup_dir = Path("/data/skjutbana/backups"); backup_dir.mkdir(parents=True, exist_ok=True)
            backup = backup_dir / f"settings.backup_{time.strftime('%Y%m%dT%H%M%S')}_{os.getpid()}_auto.json"
            shutil.copy2(src, backup)
            calibrator.save_and_apply(best, refit_lens=False)
            return dict(res, saved=True, backup=str(backup))
        if refined is not None:
            print(f"[AUTO-CALIBRATION] dot grid not used: {refined.get('report')}", flush=True)
        if not good:
            return dict(reason=reason, saved=False, frames=len(fits), error="no marker fit - check that the projector "
                        "shows the full board and the camera sees it; previous calibration kept")
        best = min(good, key=lambda f: f.reprojection_error_px)
        res = dict(reason=reason, markers=int(best.marker_count), reprojection_error_px=round(float(best.reprojection_error_px), 2),
                   fits=f"{len(good)}/{len(fits)}")
        if best.marker_count < MIN_MARKERS or best.reprojection_error_px > MAX_REPROJECTION_PX:
            return dict(res, saved=False, error="fit quality too low; previous calibration kept")
        from src.engine import lens_model
        model, fit_report = lens_model.evaluate_and_build(best.calibration_dict)
        if model is not None:
            best.calibration_dict["camera_distortion"] = model
        res["lens_model_accepted"] = model is not None
        import config
        src = Path(getattr(config, "SETTINGS_PATH", "content/settings.json"))
        backup_dir = Path("/data/skjutbana/backups"); backup_dir.mkdir(parents=True, exist_ok=True)
        backup = backup_dir / f"settings.backup_{time.strftime('%Y%m%dT%H%M%S')}_{os.getpid()}_auto.json"
        shutil.copy2(src, backup)
        calibrator.save_and_apply(best, refit_lens=False)
        return dict(res, saved=True, backup=str(backup))


    def _dot_grid(self, pygame, screen, calibrator, camera_manager, aruco_fit, reason) -> dict | None:
        """Dense dot-grid refinement (src/engine/calibration_refine.py); None/ok=False -> ArUco path unchanged."""
        try:
            import numpy as np
            from src.engine import calibration_refine, lens_model
            d = aruco_fit.calibration_dict or {}
            if len(d.get("camera_points") or ()) < 8:
                return dict(ok=False, report=dict(reason="too few markers for identification"))
            m0, _H, _ = lens_model.fit(d["camera_points"], d["viewport_points"])
            pm0 = lens_model.parse({"camera_distortion": m0})
            vp = calibrator.viewport_rect
            viewport = (vp.x, vp.y, vp.w, vp.h)
            end = time.monotonic() + 0.8
            while time.monotonic() < end:
                _drain_events(pygame); calibration_refine.render_grid(screen, viewport); pygame.display.flip()
                camera_manager.update(); time.sleep(0.03)
            greens = []
            for _ in range(FRAMES):
                _drain_events(pygame); calibration_refine.render_grid(screen, viewport); pygame.display.flip()
                time.sleep(0.12); camera_manager.update()
                frame = camera_manager.get_latest_frame()
                if frame is not None:
                    greens.append(frame[:, :, 1])
                    _save_frame(frame, reason + "_dots", len(greens))
            if len(greens) < 3:
                return dict(ok=False, report=dict(reason="no camera frames"))
            green = np.median(np.stack(greens), axis=0).astype(np.uint8)
            return calibration_refine.refine(green, viewport, lambda x, y: lens_model.screen_to_camera(pm0, x, y))
        except Exception as exc:
            return dict(ok=False, report=dict(reason=f"{type(exc).__name__}: {exc}"))


auto_calibration = AutoCalibration()
