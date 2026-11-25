"""Colour check against docs/COLOR_GUIDE.md: where would the camera see too little light to show a hole?

Predicted camera level per pixel (fitted 2026-11-22 on 125 projected colours, exposure 167):
    level = 16*R^2.2 + 115*G^2.2 + 35*B^2.2 + 37      (R,G,B in 0..1)
Guide: >= ~120 where shots can land (good), 80-120 marginal, < 80 holes hard to see, < 50 invisible.

    python3 -m automation.game_color_check --menu-id shoot_stuff_range [--seconds 7] [--out DIR]
    python3 -m automation.game_color_check --image path/to/background.png
Writes a heat map PNG (green >=120, yellow 80-120, red <80) next to the rendered frame when --out is given.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np


def camera_level(rgb: np.ndarray) -> np.ndarray:
    f = rgb.astype(np.float32) / 255.0
    return 16 * f[..., 0] ** 2.2 + 115 * f[..., 1] ** 2.2 + 35 * f[..., 2] ** 2.2 + 37


def summarise(rgb: np.ndarray, label: str, out: Path | None) -> dict:
    lvl = camera_level(rgb)
    res = dict(source=label, size=list(rgb.shape[:2][::-1]),
               good_ge120=round(float((lvl >= 120).mean()), 3), marginal_80_120=round(float(((lvl >= 80) & (lvl < 120)).mean()), 3),
               dark_lt80=round(float((lvl < 80).mean()), 3), invisible_lt50=round(float((lvl < 50).mean()), 3),
               median_level=round(float(np.median(lvl)), 1))
    if out is not None:
        import cv2
        out.mkdir(parents=True, exist_ok=True)
        heat = np.zeros(rgb.shape, np.uint8)
        heat[lvl >= 120] = (60, 200, 60); heat[(lvl >= 80) & (lvl < 120)] = (230, 200, 40); heat[lvl < 80] = (220, 40, 40)
        mix = (0.55 * rgb + 0.45 * heat).astype(np.uint8)
        stem = label.replace("/", "_")
        cv2.imwrite(str(out / f"{stem}_frame.png"), rgb[..., ::-1]); cv2.imwrite(str(out / f"{stem}_heat.png"), mix[..., ::-1])
    return res


def render_menu_game(menu_id: str, seconds: float, size=(760, 580)) -> np.ndarray:
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy"); os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    import pygame
    import main  # noqa: F401  same runtime layers as the application
    from src.engine.scene_factory import game_scene_from_menu_id
    pygame.init(); pygame.display.set_mode(size)
    scene = game_scene_from_menu_id(menu_id)
    if hasattr(scene, "on_enter"): scene.on_enter()
    import time
    surf = pygame.Surface(size)
    end = time.monotonic() + seconds          # games time intros with the real clock
    while time.monotonic() < end:
        pygame.event.pump()
        if hasattr(scene, "update"):
            try: scene.update(1 / 30)
            except TypeError: scene.update()
        time.sleep(1 / 30)
    scene.render(surf)
    return pygame.surfarray.array3d(surf).swapaxes(0, 1).copy()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--menu-id"); p.add_argument("--image"); p.add_argument("--seconds", type=float, default=7.0, help="real-time play before the frame (skips intros)"); p.add_argument("--out")
    a = p.parse_args(argv)
    out = Path(a.out) if a.out else None
    if a.image:
        import cv2
        rgb = cv2.imread(a.image)[..., ::-1]; label = Path(a.image).stem
    elif a.menu_id:
        rgb = render_menu_game(a.menu_id, a.seconds); label = a.menu_id
    else:
        p.error("--menu-id or --image")
    print(json.dumps(summarise(rgb, label, out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
