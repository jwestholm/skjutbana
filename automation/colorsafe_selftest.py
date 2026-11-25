"""Selftest: engine colour-safe transform (src/engine/colorsafe.py, display_floor.apply) and muzzle flash shape."""
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
import numpy as np
import pygame

from src.engine import colorsafe, display_floor
from src.engine.precision_flash import FlashConfig, PrecisionFlash, muzzle_levels, resolve_flash_shape


class Scene:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class ColorSafeTest(unittest.TestCase):
    def setUp(self):
        os.environ.pop("SKJUTBANA_COLORSAFE", None)

    def test_off_is_identity(self):
        rgb = np.random.default_rng(1).integers(0, 256, (8, 8, 3), dtype=np.uint8)
        self.assertIs(colorsafe.apply_array(rgb, "off"), rgb)

    def test_presets_lift_camera_level_monotonically(self):
        black = np.zeros((1, 1, 3), np.uint8)
        red = np.array([[[205, 74, 62]]], np.uint8)
        levels = [float(colorsafe.camera_level(colorsafe.apply_array(c, p)).mean())
                  for p in ("off", "mild", "medium", "strong") for c in (black,)]
        self.assertEqual(levels, sorted(levels))
        self.assertGreaterEqual(int(colorsafe.apply_array(black, "strong")[0, 0, 0]), 60)
        r = colorsafe.apply_array(red, "medium")[0, 0]
        self.assertGreater(int(r[1]), 74)               # red gets green for the camera
        self.assertGreater(int(r[0]), int(r[1]))        # but still looks red
        white = np.full((1, 1, 3), 255, np.uint8)
        self.assertTrue((colorsafe.apply_array(white, "strong") == 255).all())

    def test_preset_resolution(self):
        self.assertEqual(colorsafe.preset_for(Scene()), "off")
        self.assertEqual(colorsafe.preset_for(Scene(colorsafe="Medium")), "medium")
        self.assertEqual(colorsafe.preset_for(Scene(colorsafe="bogus")), "off")
        os.environ["SKJUTBANA_COLORSAFE"] = "strong"
        self.assertEqual(colorsafe.preset_for(Scene(colorsafe="mild")), "strong")

    def test_display_floor_applies_and_respects_exemptions(self):
        surf = pygame.Surface((4, 4)); surf.fill((0, 0, 0))
        display_floor.apply(surf, Scene(colorsafe="strong"))
        self.assertGreater(surf.get_at((0, 0))[0], 50)
        for scene in (Scene(colorsafe="strong", display_floor_exempt=True),
                      Scene(colorsafe="strong", _auto_cal_phase="markers")):
            surf.fill((0, 0, 0)); display_floor.apply(surf, scene)
            self.assertEqual(tuple(surf.get_at((0, 0)))[:3], (0, 0, 0))


class MuzzleShapeTest(unittest.TestCase):
    def test_shape_resolution(self):
        self.assertEqual(resolve_flash_shape(Scene()), ("flat", None))
        self.assertEqual(resolve_flash_shape(Scene(precision_flash_shape="muzzle")), ("muzzle", (0.5, 0.5)))
        self.assertEqual(resolve_flash_shape(Scene(precision_flash_shape="muzzle", precision_flash_center=(2, -1)))[1], (1.0, 0.0))

    def test_levels(self):
        cfg = FlashConfig()
        lv = muzzle_levels(101, 51, (0.5, 0.5), cfg)
        self.assertAlmostEqual(float(lv[25, 50]), 1.0, places=3)
        self.assertAlmostEqual(float(lv.min()), cfg.muzzle_edge_level, places=2)

    def test_centre_change_retires_reference(self):
        pf = PrecisionFlash(log=lambda *_: None)
        scene = Scene(precision_flash="on", precision_flash_shape="muzzle")
        pf.sync_policy(scene); pf.reference = np.ones((4, 4), np.float32)
        pf.sync_policy(scene); self.assertIsNotNone(pf.reference)
        scene.precision_flash_center = (0.3, 0.5)
        pf.sync_policy(scene); self.assertIsNone(pf.reference)

    def test_render_muzzle(self):
        pf = PrecisionFlash(log=lambda *_: None)
        pf.sync_policy(Scene(precision_flash="on", precision_flash_shape="muzzle"))
        pf.state = pf.FLASHING
        screen = pygame.Surface((64, 48)); pf.render(screen)
        c, e = screen.get_at((32, 24)), screen.get_at((0, 0))
        self.assertTrue(all(abs(a - b) <= 2 for a, b in zip(tuple(c)[:3], FlashConfig().color)))
        self.assertLess(e[0], c[0])


if __name__ == "__main__":
    unittest.main()
