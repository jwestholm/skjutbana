"""Muzzle-flash preview: timeline contact sheet + will the camera see a hole in it? (offscreen, no projector)

    python3 flash_preview.py [--background frame.png] [--out DIR] [--size 760x580]

Renders hud_overlay.draw_flame over a game picture (default: a dark trench-like gradient) at several moments,
and at the brightest moment computes the camera level per pixel with the project's camera model
(src/engine/colorsafe.camera_level: the camera sees projected light almost only through green).  A hole is
visible where the projected light behind it reaches about grey 96 (minimum) and gives ~0 false blobs from about
grey 128 (hole lab 2026-11-22).  Prints the share of the screen above both levels and writes:
  flash_sheet.png      the flash over time
  flash_visibility.png red < grey 96, yellow 96-128, green >= 128 (at the brightest moment)
Env overrides (SKYTTEGRAV_FILL_ALPHA, SKYTTEGRAV_STAR_ALPHA, ...) work as in the game.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO))


def main(argv=None):
    import cv2
    import moderngl
    import hud_overlay as hud_mod
    from src.engine.colorsafe import camera_level

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--background")
    ap.add_argument("--out", default=".")
    ap.add_argument("--size", default="760x580")
    a = ap.parse_args(argv)
    w, h = (int(v) for v in a.size.split("x"))
    if a.background:
        bg = cv2.cvtColor(cv2.resize(cv2.imread(a.background), (w, h)), cv2.COLOR_BGR2RGB)
    else:
        yy = np.linspace(0, 1, h)[:, None, None]
        bg = (np.array([34, 28, 24]) * (1.2 - 0.6 * yy) + np.zeros((h, w, 3))).astype(np.uint8)
    try:
        ctx = moderngl.create_standalone_context(backend="egl")
    except Exception:
        ctx = moderngl.create_standalone_context()
    tex = ctx.texture((w, h), 4)
    fbo = ctx.framebuffer(color_attachments=[tex])
    fbo.use()
    hud = hud_mod.HudOverlay(ctx)
    rgba = np.dstack([bg, np.full((h, w), 255, np.uint8)])

    def render(age):
        tex.write(np.ascontiguousarray(rgba[::-1]).tobytes())
        hud.draw_flame(age, w, h, seed=1.3)
        return np.frombuffer(fbo.read(components=3), dtype=np.uint8).reshape(h, w, 3)[::-1].copy()

    total = hud_mod.flash_total_s()
    ages = [hud_mod.FLASH_DELAY_S + f * (total - hud_mod.FLASH_DELAY_S) for f in (0.05, 0.15, 0.3, 0.5, 0.75, 0.95)]
    tiles = []
    for age in ages:
        im = render(age)[:, :, ::-1].copy()
        cv2.putText(im, f"t={age:.2f}s", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        tiles.append(cv2.resize(im, (w // 2, h // 2)))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out / "flash_sheet.png"), np.vstack([np.hstack(tiles[:3]), np.hstack(tiles[3:])]))

    # brightest moment (by mean camera level)
    best_age, best_lvl = None, None
    for age in np.linspace(hud_mod.FLASH_DELAY_S, total, 40):
        lvl = camera_level(render(float(age)))
        if best_lvl is None or lvl.mean() > best_lvl.mean():
            best_age, best_lvl = float(age), lvl
    g96 = float(camera_level(np.array([[[96, 96, 96]]], np.uint8)).ravel()[0])
    g128 = float(camera_level(np.array([[[128, 128, 128]]], np.uint8)).ravel()[0])
    vis = np.zeros((h, w, 3), np.uint8)
    vis[best_lvl < g96] = (40, 40, 220)
    vis[(best_lvl >= g96) & (best_lvl < g128)] = (40, 220, 220)
    vis[best_lvl >= g128] = (60, 200, 60)
    cv2.imwrite(str(out / "flash_visibility.png"), vis)
    lit_s = sum(1 for age in np.linspace(0, total, 120)
                if np.median(camera_level(render(float(age)))) >= g96) * total / 120
    print(f"brightest at t={best_age:.2f}s: screen >= grey128 {100 * np.mean(best_lvl >= g128):.0f} %, "
          f">= grey96 {100 * np.mean(best_lvl >= g96):.0f} %, median camera level {np.median(best_lvl):.0f} "
          f"(grey96={g96:.0f}, grey128={g128:.0f}); median >= grey96 for {lit_s:.2f} s "
          f"(~{lit_s * 25:.0f} camera frames at 25 fps)")
    hud.release()


if __name__ == "__main__":
    main()
