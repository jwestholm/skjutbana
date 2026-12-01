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
desktop_preview: bool | None = None  # Set by App, not by offline policy fixtures.


def projector_display_index(count: int | None = None) -> int | None:
    """Use the calibrated SDL display slot only while that topology exists."""
    if os.environ.get('SKJUTBANA_DESKTOP_PREVIEW')=='1':return None
    import pygame
    from src.engine.settings import load_camera_calibration
    sizes=pygame.display.get_desktop_sizes()
    count=len(sizes) if count is None else min(count,len(sizes))
    if count<1:return None
    win=(((load_camera_calibration() or {}).get('setup_at_calibration') or {}).get('window') or {})
    saved=win.get('desktop_sizes') or []
    if saved and count<len(saved):return None
    try:index=int(win.get('display_index',1 if count>1 else 0))
    except (TypeError,ValueError):return None
    if count==1:
        # A calibrated projector-only installation remains supported. An absent
        # second screen must never be replaced by its old desktop coordinates.
        return 0 if len(saved)==1 and index==0 and tuple(saved[0])==tuple(sizes[0]) else None
    return index if 0<=index<count else None


def center_on_primary() -> None:
    from pygame._sdl2 import WINDOWPOS_CENTERED
    from src.engine.display_window import display_window
    display_window().position=WINDOWPOS_CENTERED  # SDL display zero, including nonzero desktop origins.


def enter_desktop_preview(app, reason: str) -> None:
    """Recover a visible window when HDMI exists but projection cannot be verified."""
    global desktop_preview
    import pygame
    desktop_preview=True
    center_on_primary()
    pygame.mouse.set_visible(True)
    app._sync_runtime_services(force=True)
    print(f'[DISPLAY] Desktop preview on first screen: {reason}',flush=True)


class DisplayGuard:
    def __init__(self) -> None:
        self.last_check = 0.0
        self.last_count: int | None = None

    def step(self, app=None) -> str | None:
        global desktop_preview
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
        if previous is None or count == previous:
            return None
        desktop_preview=projector_display_index(count) is None
        if app is not None:app._sync_runtime_services(force=True)
        if desktop_preview:
            center_on_primary()
            pygame.mouse.set_visible(True)
            return '[DISPLAY-GUARD] projector unavailable; first-screen desktop preview'
        if count<previous:return None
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
