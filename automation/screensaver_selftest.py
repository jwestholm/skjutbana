"""Selftest: menu screensaver (src/engine/screensaver.py) driven by a local json; CPU only, generated images."""
import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

import pygame

from src.engine import screensaver as ss


class MenuScene:      # matched by class name, like the real menu
    pass


class GameScene:
    pass


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        cls.screen = pygame.display.set_mode((400, 300))

    def make(self, **cfg):
        d = Path(tempfile.mkdtemp())
        for name, colour in (('a.png', (200, 40, 40)), ('b.png', (40, 40, 200))):
            s = pygame.Surface((160, 90)); s.fill(colour); pygame.image.save(s, str(d / name))
        conf = dict(enabled=True, idle_s=10, show_s=20, fade_s=5,
                    images=[dict(file='a.png', frame='gold'), dict(file=str(d / 'b.png'), frame=[60, 40, 30])])
        conf.update(cfg)
        (d / 'screensaver.json').write_text(json.dumps(conf))
        sv = ss.Screensaver(config=d / 'screensaver.json'); sv.last_input = 0.
        return sv, d

    def centre(self):
        return tuple(self.screen.get_at((200, 150)))[:3]

    def test_starts_only_in_menus_after_idle_and_first_input_only_wakes(self):
        sv, _ = self.make()
        self.assertFalse(sv.render(self.screen, GameScene(), now=100.))       # games never
        self.assertFalse(sv.render(self.screen, MenuScene(), now=105.))       # idle clock restarted at 100
        self.assertTrue(sv.render(self.screen, MenuScene(), now=111.))
        self.assertEqual(self.centre(), (200, 40, 40))                       # first picture, true colour
        self.assertEqual(tuple(self.screen.get_at((2, 2)))[:3], (0, 0, 0))  # black background
        key = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)
        self.assertTrue(sv.consume(key)); self.assertFalse(sv.active)       # swallowed: only woke the menu
        self.assertFalse(sv.consume(key))                                    # next key reaches the menu

    def test_show_then_crossfade(self):
        sv, _ = self.make()
        sv.render(self.screen, MenuScene(), now=20.); t0 = sv.t0
        sv.render(self.screen, MenuScene(), now=t0 + 19.9)
        self.assertEqual(self.centre(), (200, 40, 40))
        sv.render(self.screen, MenuScene(), now=t0 + 22.5)
        r, g, b = self.centre(); self.assertTrue(90 < r < 150 and 90 < b < 150, (r, g, b))   # half way
        sv.render(self.screen, MenuScene(), now=t0 + 25.1)
        self.assertEqual(self.centre(), (40, 40, 200))                       # next picture (absolute path)

    def test_json_controls_it_and_is_reread_when_changed(self):
        sv, d = self.make(enabled=False)
        self.assertFalse(sv.render(self.screen, MenuScene(), now=50.))
        conf = json.loads((d / 'screensaver.json').read_text()); conf['enabled'] = True
        time.sleep(.01); (d / 'screensaver.json').write_text(json.dumps(conf)); sv._checked = -1e9
        sv.last_input = 0.; self.assertTrue(sv.render(self.screen, MenuScene(), now=60.))
        empty, _ = self.make(images=[dict(file='missing.jpg')])
        self.assertFalse(empty.render(self.screen, MenuScene(), now=60.))     # nothing readable -> nothing shown
        none = ss.Screensaver(config=d / 'nope.json'); none.last_input = 0.
        self.assertFalse(none.render(self.screen, MenuScene(), now=60.))      # no json -> off

    def test_settings_scene_writes_the_json_and_shows_now(self):
        from src.engine.scenes import screensaver_settings as sss
        sv, d = self.make()
        old = sss.screensaver; sss.screensaver = sv
        try:
            scene = sss.ScreensaverSettingsScene(); scene.on_enter()
            key = lambda k: scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=k))
            key(pygame.K_RETURN)                                              # row 0: off
            self.assertFalse(json.loads((d / 'screensaver.json').read_text())['enabled'])
            key(pygame.K_RETURN); key(pygame.K_DOWN); key(pygame.K_RIGHT)      # on; idle 10 -> 30
            self.assertEqual(json.loads((d / 'screensaver.json').read_text())['idle_s'], 30)
            for _ in range(3):key(pygame.K_DOWN)
            key(pygame.K_RETURN)                                              # "Visa nu"
            wrapped = NS(inner=scene)                                         # menus open it inside an OverlayScene
            self.assertTrue(sv.render(self.screen, wrapped, now=time.monotonic()))
            scene.render(self.screen)
        finally:
            sss.screensaver = old


if __name__ == '__main__':
    unittest.main()
