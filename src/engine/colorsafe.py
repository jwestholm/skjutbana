"""Colour-safe display transform (opt-in, engine-wide) - Jimmy 2026-11-25.

The camera sees projected light almost only through green (measured 2026-11-22: camera level ~ 16R^2.2 + 115G^2.2 +
35B^2.2 + 37), and a hole only shows where light is projected behind it (gray >= ~96-128 gives ~0 false blobs, dark
areas are pure noise).  This module makes a "colour-safe" version of what is shown: black/dark lifted to dark gray,
shadows brightened (gamma), and low-green colours (reds, blues, magentas) get some green so the camera sees them -
"lighter for the computer, not the eye".  Bright colours are almost unchanged.

Presets: off | mild | medium | strong (strong ~ Can Shootout's background gamma 0.5).
API:
    apply_array(rgb_uint8, preset)       -> new array (HxWx3, RGB)
    apply_surface(surface, preset)       -> in place on a pygame Surface (final frame or a loaded image)
    load_image(path, preset)             -> pygame Surface converted once at load time (images, backgrounds)
    preset_for(scene)                    -> scene.colorsafe ('off' default), env SKJUTBANA_COLORSAFE overrides
"""
from __future__ import annotations

import os

import numpy as np

PRESETS = {
    "off": None,
    #          floor  gamma  green_ratio  green_mix
    "mild":   (32,    0.80,  0.40,        0.50),
    "medium": (48,    0.65,  0.50,        0.60),
    "strong": (64,    0.50,  0.55,        0.70),
}
_LUTS: dict[str, np.ndarray] = {}


def _channel_lut(floor: float, gamma: float) -> np.ndarray:
    x = np.arange(256, dtype=np.float32) / 255.0
    return (floor + (255.0 - floor) * x ** gamma).astype(np.float32)


def camera_level(rgb: np.ndarray) -> np.ndarray:
    f = np.asarray(rgb, np.float32) / 255.0
    return 16 * f[..., 0] ** 2.2 + 115 * f[..., 1] ** 2.2 + 35 * f[..., 2] ** 2.2 + 37


def apply_array(rgb: np.ndarray, preset: str) -> np.ndarray:
    params = PRESETS.get(preset)
    if params is None:
        return rgb
    floor, gamma, ratio, mix = params
    lut = _LUTS.get(preset)
    if lut is None:
        lut = _LUTS[preset] = _channel_lut(floor, gamma)
    out = lut[np.asarray(rgb, np.uint8)]                      # per-channel lift (fast table lookup)
    r, g, b = out[..., 0], out[..., 1], out[..., 2]
    want = ratio * np.maximum(r, b)                           # low-green colours get some green
    g += mix * np.clip(want - g, 0, None)
    return np.clip(out, 0, 255).astype(np.uint8)


def apply_surface(surface, preset: str):
    if PRESETS.get(preset) is None:
        return surface
    import pygame
    arr = pygame.surfarray.pixels3d(surface)                  # (W, H, 3) view
    arr[...] = apply_array(arr, preset)
    del arr
    return surface


def load_image(path, preset: str):
    import pygame
    surf = pygame.image.load(str(path))
    try:
        surf = surf.convert()
    except Exception:
        pass
    return apply_surface(surf, preset)


def preset_for(scene) -> str:
    env = os.environ.get("SKJUTBANA_COLORSAFE")
    value = env if env else getattr(scene, "colorsafe", "off")
    value = str(value or "off").lower()
    return value if value in PRESETS else "off"
