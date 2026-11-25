"""Bring the game window back to the projector when the projector display returns (2026-11-25).

Observed: switching the projector input (PS3) removed the HDMI display; X/SDL moved the window to the primary screen
and it stayed there after the projector came back, so detection silently failed (0/20 test shots) until a restart.
The guard acts only on the TRANSITION "fewer displays -> the calibrated display set is back": it moves the window to
the position stored with the calibration (setup_at_calibration.window.sdl_desktop_position) and requests a
recalibration.  It never fights a deliberate move while the display set is unchanged.  SKJUTBANA_DISPLAY_GUARD=0
disables it.
"""
from __future__ import annotations

import os
import time

CHECK_S = 2.0


class DisplayGuard:
    def __init__(self) -> None:
        self.last_check = 0.0
        self.last_count: int | None = None

    def step(self) -> str | None:
        if os.environ.get("SKJUTBANA_DISPLAY_GUARD", "1") == "0":
            return None
        now = time.monotonic()
        if now - self.last_check < CHECK_S:
            return None
        self.last_check = now
        try:
            import pygame
            count = len(pygame.display.get_desktop_sizes())
        except Exception:
            return None
        previous, self.last_count = self.last_count, count
        if previous is None or count <= previous:
            return None
        return self._restore(count)

    def _restore(self, count: int) -> str | None:
        try:
            from src.engine.settings import load_camera_calibration
            setup = (load_camera_calibration() or {}).get("setup_at_calibration") or {}
            win = setup.get("window") or {}
            pos = win.get("sdl_desktop_position")
            want = len(win.get("desktop_sizes") or ())
            if not pos or (want and count < want):
                return None
            from src.engine.display_window import display_window
            display_window().position = (int(pos[0]), int(pos[1]))
            from src.engine.startup_calibration import auto_calibration
            auto_calibration.request("display_returned", delay_s=1.5)
            msg = f"[DISPLAY-GUARD] display count {count}: window moved back to {tuple(pos)}, recalibration requested"
            print(msg, flush=True)
            return msg
        except Exception as exc:
            print(f"[DISPLAY-GUARD] restore failed: {exc}", flush=True)
            return None


display_guard = DisplayGuard()
