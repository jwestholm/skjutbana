"""Inställningar > Skärmsläckare: on/off and timings, written to the local screensaver json (src/engine/screensaver.py).

The pictures themselves are listed in that json (anyone can add their own); this scene shows which are found.
"""
from __future__ import annotations

import pygame

from src.engine.scene import Scene, SceneSwitch
from src.engine.screensaver import image_path, screensaver

WHITE = (240, 240, 240)
SOFT = (170, 170, 170)
YELLOW = (255, 220, 80)
GREEN = (120, 210, 120)
RED = (230, 110, 100)
CHOICES = {"idle_s": (15, 30, 60, 120, 300, 600), "show_s": (5, 10, 20, 30, 60), "fade_s": (1, 2, 3, 5, 8)}


class ScreensaverSettingsScene(Scene):
    """UPP/NER väljer rad, VÄNSTER/HÖGER ändrar, ENTER = av/på eller visa nu, ESC = tillbaka."""

    wants_hit_scanning = False
    wants_camera_preview = False
    screensaver_ok = True          # "visa nu" (and the normal idle start) work here too

    def __init__(self, bg_color=(18, 18, 18), **kwargs) -> None:
        super().__init__()
        self.bg_color = bg_color
        self.row = 0
        self.font = self.small = None
        self.cfg = {}

    def on_enter(self) -> None:
        self.font = pygame.font.SysFont(None, 40)
        self.small = pygame.font.SysFont(None, 24)
        self.cfg = dict(screensaver.config())

    ROWS = ("enabled", "idle_s", "show_s", "fade_s", "show_now")

    def _change(self, step: int) -> None:
        key = self.ROWS[self.row]
        if key == "enabled":
            self.cfg["enabled"] = not self.cfg.get("enabled")
        elif key in CHOICES:
            opts = CHOICES[key]
            cur = float(self.cfg.get(key, opts[0]))
            i = min(range(len(opts)), key=lambda j: abs(opts[j] - cur))
            self.cfg[key] = opts[max(0, min(len(opts) - 1, i + step))]
        else:
            return
        screensaver.save(self.cfg)
        self.cfg = dict(screensaver.config())

    def handle_event(self, event):
        if event.type != pygame.KEYDOWN:
            return None
        if event.key == pygame.K_ESCAPE:
            from src.engine.scenes.menu import MenuScene
            return SceneSwitch(MenuScene())
        if event.key == pygame.K_UP:
            self.row = (self.row - 1) % len(self.ROWS)
        elif event.key == pygame.K_DOWN:
            self.row = (self.row + 1) % len(self.ROWS)
        elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
            self._change(1 if event.key == pygame.K_RIGHT else -1)
        elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            if self.ROWS[self.row] == "show_now":
                screensaver.start_now()
            else:
                self._change(1)
        return None

    def update(self, dt):
        return None

    def render(self, screen) -> None:
        screen.fill(self.bg_color)
        cfg = self.cfg or screensaver.config()
        screen.blit(self.font.render("Skärmsläckare", True, YELLOW), (40, 26))
        labels = (f"Skärmsläckare: {'PÅ' if cfg.get('enabled') else 'AV'}",
                  f"Startar efter: {int(cfg.get('idle_s', 60))} s utan aktivitet i menyn",
                  f"Visningstid per bild: {int(cfg.get('show_s', 20))} s",
                  f"Toning mellan bilder: {int(cfg.get('fade_s', 5))} s",
                  "Visa nu (valfri tangent avslutar)")
        for i, text in enumerate(labels):
            col = YELLOW if i == self.row else WHITE
            screen.blit(self.small.render(("> " if i == self.row else "  ") + text, True, col), (40, 80 + 30 * i))
        y = 250
        screen.blit(self.small.render(f"Bilder och inställningar: {screensaver.config_path}", True, SOFT), (40, y))
        images = cfg.get("images") or []
        if not images:
            screen.blit(self.small.render("Inga bilder i filen - se content/screensaver.example.json", True, RED), (40, y + 28))
        for i, entry in enumerate(images[:8]):
            entry = entry if isinstance(entry, dict) else {"file": entry}
            path = image_path(entry, screensaver.config_path.parent)
            ok = path.is_file()
            name = entry.get("title") or path.name
            screen.blit(self.small.render(f"{'OK     ' if ok else 'SAKNAS '} {name}  ({entry.get('frame', 'wood')})", True,
                                          GREEN if ok else RED), (40, y + 28 + 24 * i))
        if len(images) > 8:
            screen.blit(self.small.render(f"... och {len(images) - 8} till", True, SOFT), (40, y + 28 + 24 * 8))
        screen.blit(self.small.render("UPP/NER väljer  ·  VÄNSTER/HÖGER ändrar  ·  ENTER  ·  ESC tillbaka", True, SOFT),
                    (40, screen.get_height() - 40))
