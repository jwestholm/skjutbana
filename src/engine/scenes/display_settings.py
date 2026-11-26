"""Inställningar > Ljushet: engine-wide display gamma (saved in content/settings.json, applied to every game)."""
from __future__ import annotations

import pygame

from src.engine.scene import Scene, SceneSwitch
from src.engine.settings import DEFAULT_DISPLAY_GAMMA, load_display_gamma, save_display_gamma

WHITE = (240, 240, 240)
SOFT = (190, 190, 190)
YELLOW = (255, 220, 80)


class DisplaySettingsScene(Scene):
    """LEFT/RIGHT ändrar gamma i steg om 0,05 (0,3-1,0), R = standard 0,5, ESC = tillbaka.  Bilden här visas med
    vald ljushet, så gråskalan och färgrutorna visar effekten direkt på tavlan."""

    wants_hit_scanning = False
    wants_camera_preview = False

    def __init__(self, bg_color=(18, 18, 18), **kwargs) -> None:
        super().__init__()
        self.bg_color = bg_color
        self.gamma = load_display_gamma()
        self.font = None
        self.small = None

    def on_enter(self) -> None:
        self.font = pygame.font.SysFont(None, 44)
        self.small = pygame.font.SysFont(None, 26)
        self.gamma = load_display_gamma()

    def _set(self, value: float) -> None:
        self.gamma = round(max(0.3, min(1.0, value)), 2)
        save_display_gamma(self.gamma)

    def handle_event(self, event):
        if event.type != pygame.KEYDOWN:
            return None
        if event.key == pygame.K_ESCAPE:
            from src.engine.scenes.menu import MenuScene
            return SceneSwitch(MenuScene())
        if event.key in (pygame.K_LEFT, pygame.K_DOWN):
            self._set(self.gamma - 0.05)
        elif event.key in (pygame.K_RIGHT, pygame.K_UP):
            self._set(self.gamma + 0.05)
        elif event.key == pygame.K_r:
            self._set(DEFAULT_DISPLAY_GAMMA)
        return None

    def update(self, dt):
        return None

    def render(self, screen) -> None:
        screen.fill(self.bg_color)
        w, h = screen.get_size()
        title = self.font.render(f"Ljushet (gamma): {self.gamma:.2f}", True, YELLOW)
        screen.blit(title, (40, 30))
        for i, line in enumerate(("VÄNSTER/HÖGER ändrar  ·  R = standard 0,50  ·  ESC = tillbaka",
                                  "Lägre värde = ljusare mörka partier: kameran ser hålen bättre. 1,00 = oförändrad bild.")):
            screen.blit(self.small.render(line, True, SOFT), (40, 80 + 26 * i))
        # grey ramp and colour patches: the effect is visible on the board immediately
        steps = 16
        bw = (w - 80) / steps
        for i in range(steps):
            g = int(255 * i / (steps - 1))
            pygame.draw.rect(screen, (g, g, g), pygame.Rect(int(40 + i * bw), 160, int(bw) + 1, 120))
        colours = [(120, 20, 20), (20, 90, 20), (20, 20, 110), (90, 60, 20), (60, 20, 80), (40, 40, 40)]
        cw = (w - 80) / len(colours)
        for i, c in enumerate(colours):
            pygame.draw.rect(screen, c, pygame.Rect(int(40 + i * cw), 310, int(cw) - 6, 140))
        screen.blit(self.small.render("Mörka färger (så som spelen ritar dem)", True, WHITE), (40, 460))
