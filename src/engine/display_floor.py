"""Display black floor (opt-in, default OFF; 2026-11-20).

Pure black (#000000) leaves the paper unlit, so the camera cannot see a hole there (live AI test:
0 correct on 'black' in every arm; visibility probe: holes on black/dark content invisible).  A
minimum projected luminance lights the paper so a hole shows as a dark spot.  Applied as the very
last step before every display flip, for every game, without touching game logic.

SKJUTBANA_DISPLAY_BLACK_FLOOR=<0-255>          grey floor, e.g. 24 (per channel max(pixel, floor))
SKJUTBANA_DISPLAY_BLACK_FLOOR_RGB=r,g,b         coloured floor instead (e.g. 18,20,28 - dark blue-grey)
SKJUTBANA_DISPLAY_BLACK_FLOOR_TEXTURE=<amp>     static low-contrast texture of +-amp grey on the floor
                                               (fixed seed: never changes between frames, so it adds
                                               no temporal change for the detector)
Scenes are exempt while they run camera calibration (attribute _auto_cal_phase not None) or when
they set display_floor_exempt = True.  Test it with the projector ON; results must be reported
separately from projector-off runs.
"""
from __future__ import annotations

import os

_CACHE: dict = {}


def _config():
    rgb = os.environ.get("SKJUTBANA_DISPLAY_BLACK_FLOOR_RGB", "").strip()
    grey = os.environ.get("SKJUTBANA_DISPLAY_BLACK_FLOOR", "").strip()
    try:
        if rgb:
            col = tuple(max(0, min(255, int(v))) for v in rgb.split(","))[:3]
        elif grey:
            g = max(0, min(255, int(grey)))
            col = (g, g, g)
        else:
            return None
        amp = max(0, min(64, int(os.environ.get("SKJUTBANA_DISPLAY_BLACK_FLOOR_TEXTURE", "0") or 0)))
    except ValueError:
        return None
    if len(col) != 3 or max(col) <= 0:
        return None
    return col, amp


def apply(surface, scene=None) -> None:
    """Final display step; projected automation test holes (src/engine/test_shots.py) are drawn last."""
    _apply(surface, scene)
    if surface is not None:
        from src.engine import render_dump      # opt-in research recorder (SKJUTBANA_RENDER_DUMP_DIR), before test holes
        render_dump.capture(surface)
        from src.engine import render_motion    # local render-motion veto history (dense viewport search)
        render_motion.capture(surface)
    if surface is not None and not (scene is not None and getattr(scene, "_auto_cal_phase", None) is not None):
        from src.engine.board_audit import board_audit   # neutral white inspection (measurement only)
        board_audit.render(surface)
        from src.engine.illum_assist import illum_assist   # opt-in gentle illumination assist (SHADOW research)
        illum_assist.render(surface, scene)
        from src.engine.test_shots import test_shots
        test_shots.render(surface)


_BRIGHT = {"key": None, "lut": None, "t": 0.0}


def brightness_gamma(scene=None) -> float:
    """Global display brightness for every game (Jimmy 2026-11-25): output = 255 * (in/255) ** gamma per channel.
    gamma < 1 lifts dark tones (holes become visible) while keeping hue order; 1.0 = unchanged.
    Order: env SKJUTBANA_DISPLAY_GAMMA > content/settings.json "display": {"gamma"} (menu: Inställningar > Ljushet)
    > the game's display_gamma > engine default 0.5 (measured: Range 33->100 %, Kompetensprov 67->100 %,
    ShootDontShoot 42->90 % on projected test shots, 0 far awards, all audio-only controls abstained)."""
    from src.engine import display_guard
    if display_guard.desktop_preview is True:
        return 1.0  # Projector illumination is not a monitor colour grade.
    import os
    env = os.environ.get("SKJUTBANA_DISPLAY_GAMMA")
    if env:
        try:
            return max(0.3, min(1.0, float(env)))
        except ValueError:
            return 1.0
    import time
    now = time.monotonic()
    if now - _BRIGHT["t"] > 2.0:          # settings re-read at most every 2 s
        _BRIGHT["t"] = now
        try:
            from src.engine.settings import _load_settings_dict
            _BRIGHT["gamma"] = (_load_settings_dict().get("display") or {}).get("gamma")
        except Exception:
            _BRIGHT["gamma"] = None
    g = _BRIGHT.get("gamma")
    if g is None:                         # no global setting: a game may ask for its own (display_gamma attribute)
        inner = getattr(scene, "inner", None) or scene
        game = getattr(inner, "game", None)
        g = getattr(game, "display_gamma", None) if game is not None else None
    if g is None:                         # engine default (Jimmy 2026-11-26): 0.5 lifts dark tones so holes show
        from src.engine.settings import DEFAULT_DISPLAY_GAMMA
        g = DEFAULT_DISPLAY_GAMMA
    try:
        return max(0.3, min(1.0, float(g)))
    except (TypeError, ValueError):
        return 1.0


def _apply_brightness(surface, scene=None) -> None:
    g = brightness_gamma(scene)
    if g >= 0.999:
        return
    import numpy as np
    import pygame
    if _BRIGHT["key"] != g:
        _BRIGHT["key"] = g
        _BRIGHT["lut"] = np.clip(255.0 * (np.arange(256) / 255.0) ** g + 0.5, 0, 255).astype(np.uint8)
    if surface.get_bitsize() == 32:       # in place on the raw buffer: ~0.7 ms for 800x600 (fancy indexing ~9 ms)
        import cv2
        buf = surface.get_buffer()
        try:
            raw = np.frombuffer(buf, np.uint8)
            cv2.LUT(raw, _BRIGHT["lut"], dst=raw)   # the padding/alpha byte of a display surface is not shown
        finally:
            del buf
        return
    arr = pygame.surfarray.pixels3d(surface)
    arr[...] = _BRIGHT["lut"][arr]
    del arr


def _apply(surface, scene=None) -> None:
    """Last step before every display flip: opt-in colour-safe transform (per game), then the optional env floor.

    Colour-safe (src/engine/colorsafe.py, docs/COLORSAFE.md) is chosen by the game (`colorsafe = "mild"|"medium"|
    "strong"`, default off) or SKJUTBANA_COLORSAFE; the env black floor below is the older global experiment.
    Calibration scenes and display_floor_exempt scenes are never changed (ArUco markers must stay exact)."""
    if surface is None:
        return
    if scene is not None and (getattr(scene, "display_floor_exempt", False)
                              or getattr(scene, "_auto_cal_phase", None) is not None):
        return
    from src.engine import colorsafe
    preset = colorsafe.preset_for(scene)
    if preset != "off":
        colorsafe.apply_surface(surface, preset)
    _apply_brightness(surface, scene)
    cfg = _config()
    if cfg is None:
        return
    import pygame
    col, amp = cfg
    if amp <= 0:
        surface.fill(col, special_flags=pygame.BLEND_RGB_MAX)
        return
    key = (surface.get_size(), col, amp)
    tex = _CACHE.get(key)
    if tex is None:
        import numpy as np
        w, h = surface.get_size()
        rng = np.random.default_rng(20261120)
        # smooth blotchy texture (paper-like), fixed for the whole run
        small = rng.normal(0.0, 1.0, (max(2, h // 24), max(2, w // 24), 1))
        import cv2
        big = cv2.resize(small.astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
        big = big[..., None] if big.ndim == 2 else big
        arr = np.clip(np.array(col, np.float32)[None, None, :] + amp * big / max(1e-6, np.abs(big).max()), 0, 255)
        tex = pygame.surfarray.make_surface(arr.astype(np.uint8).transpose(1, 0, 2))
        _CACHE.clear()
        _CACHE[key] = tex
    surface.blit(tex, (0, 0), special_flags=pygame.BLEND_RGB_MAX)
