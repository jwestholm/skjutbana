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
        print(f"[AUTO-CALIBRATION] {self.last_result}", flush=True)
        return self.last_result

    def run(self, app, reason: str) -> dict:
        import pygame
        from src.engine.camera.aruco_calibrator import ArucoCalibrator
        from src.engine.camera.camera_manager import camera_manager
        screen = getattr(app, "screen", None) or pygame.display.get_surface()
        if reason == "startup":
            # Start where the projection was calibrated (same rule as automation.bench calibration-check);
            # a later move by the operator/API triggers its own recalibration at the new place.
            try:
                from pygame._sdl2.video import Window
                from src.engine.settings import load_camera_calibration
                pos = (((load_camera_calibration() or {}).get("setup_at_calibration") or {}).get("window") or {}).get("sdl_desktop_position")
                if pos:
                    Window.from_display_module().position = (int(pos[0]), int(pos[1]))
                    for _ in range(10):
                        _drain_events(pygame); time.sleep(0.03)
            except Exception:
                pass
        calibrator = ArucoCalibrator()
        if not calibrator.available or screen is None:
            return dict(reason=reason, saved=False, error="aruco or screen unavailable")
        end = time.monotonic() + SETTLE_S
        while time.monotonic() < end:
            _drain_events(pygame); calibrator.render_markers(screen); pygame.display.flip()
            camera_manager.update(); time.sleep(0.03)
        fits = []
        for _ in range(FRAMES):
            _drain_events(pygame); calibrator.render_markers(screen); pygame.display.flip()
            time.sleep(0.12); camera_manager.update()
            frame = camera_manager.get_latest_frame()
            if frame is not None:
                fits.append(calibrator.detect_and_calibrate(frame))
        _repost_quit(pygame)
        good = [f for f in fits if getattr(f, "success", False)]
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


auto_calibration = AutoCalibration()
