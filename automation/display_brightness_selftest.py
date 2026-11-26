"""Selftest: global display gamma (src/engine/display_floor.brightness_gamma / _apply_brightness)."""
import os, pygame
from src.engine import display_floor as d


def main():
    pygame.init()
    scr = pygame.display.set_mode((64, 48))
    os.environ["SKJUTBANA_DISPLAY_GAMMA"] = "1.0"
    scr.fill((40, 60, 0)); d._apply_brightness(scr); assert scr.get_at((1, 1))[:3] == (40, 60, 0)
    os.environ["SKJUTBANA_DISPLAY_GAMMA"] = "0.6"
    scr.fill((40, 60, 0)); d._apply_brightness(scr); c = scr.get_at((1, 1))[:3]
    assert c[0] > 70 and c[1] > 95 and c[2] == 0, c                # darks lifted, black stays black
    scr.fill((255, 0, 0)); d._apply_brightness(scr); assert scr.get_at((1, 1))[:3] == (255, 0, 0)
    s = pygame.Surface((8, 8), depth=24); s.fill((40, 40, 40)); d._apply_brightness(s)
    assert s.get_at((1, 1))[0] > 70
    os.environ["SKJUTBANA_DISPLAY_GAMMA"] = "0.1"; assert d.brightness_gamma() == 0.3   # clamped
    os.environ.pop("SKJUTBANA_DISPLAY_GAMMA")
    from types import SimpleNamespace as S
    d._BRIGHT["t"] = 1e18; d._BRIGHT["gamma"] = None                  # no global setting
    scene = S(game=S(display_gamma=0.6))
    assert abs(d.brightness_gamma(scene) - 0.6) < 1e-9 and d.brightness_gamma(S(game=S())) == 0.5   # engine default
    d._BRIGHT["gamma"] = 0.9                                          # global setting wins
    assert abs(d.brightness_gamma(scene) - 0.9) < 1e-9
    d._BRIGHT["t"] = 0.0
    print("display_brightness selftest: OK")


if __name__ == "__main__":
    main()
