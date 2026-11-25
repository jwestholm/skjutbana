"""One long-lived pygame._sdl2 Window wrapper for the display-module window.

Root cause of the 2026-11-25 startup segfaults (pygame 2.6.1): ``Window.from_display_module()`` stores a raw pointer to
the new Python wrapper in the SDL window data ("pg_window"), and pygame's event module puts that object into every
window event's dict (WINDOWLEAVE, WINDOWMOVED, ...).  A temporary wrapper (``Window.from_display_module().position =
...``) is freed right after the statement, leaving the pointer dangling; the next window event then increfs freed
memory and corrupts pymalloc pools -> segfaults ~1 s later at random places (audio thread PyObject_Malloc, json,
pygame.event.get).  Every caller must use display_window() instead, which creates the wrapper once per SDL window and
keeps it (and any previous one) alive for the life of the process.
"""
from __future__ import annotations

_WRAPPERS: list = []      # never released: their addresses may sit in SDL window data
_KEY = None


def _window_key():
    import pygame
    try:
        info = pygame.display.get_wm_info()
        return info.get("window") or id(pygame.display.get_surface())
    except Exception:
        return id(pygame.display.get_surface())


def display_window():
    """The pygame._sdl2.video.Window for the current display window (created once, kept alive)."""
    global _KEY
    from pygame._sdl2.video import Window
    key = _window_key()
    if not _WRAPPERS or key != _KEY:
        _WRAPPERS.append(Window.from_display_module())
        _KEY = key
    return _WRAPPERS[-1]
