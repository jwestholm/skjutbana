"""Selftest: src/engine/hit_freeze (opt-in hit-stop with rewind), headless, synthetic clock and audio peaks."""
import os
import sys
import time
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pygame  # noqa: E402

pygame.init()
import src.engine.hit_freeze as HF  # noqa: E402

T = [1000.0]
PEAK = [0.0]


class Game:
    hit_freeze = dict(hold_s=1.0, rewind_s=0.25)


def main():
    screen = pygame.Surface((100, 80))
    rect = pygame.Rect(10, 10, 60, 40)
    g = Game()
    with patch.object(HF.time, "time", lambda: T[0]), patch.object(HF, "_last_peak_ts", lambda: PEAK[0]):
        f = HF.HitFreeze()
        f.reset()
        # render frames every 50 ms, colour = frame index
        for k in range(20):
            T[0] += 0.05
            screen.fill((k, 0, 0), rect)
            f.poll(g)
            f.capture(screen, rect, g)
        shot = T[0] - 0.02
        PEAK[0] = shot
        T[0] += 0.03
        f.poll(g)
        assert f.active and f.covers(shot), "a shot freezes"
        # frozen picture = frame rendered ~0.25 s before the shot -> colour 19 - 5 = 14 (+-1)
        out = pygame.Surface((100, 80))
        assert f.draw(out, rect)
        c = out.get_at((20, 20))[0]
        assert 13 <= c <= 15, c
        # follower peak 80 ms later: still covered, no new freeze start
        PEAK[0] = shot + 0.08
        f.poll(g)
        assert f.covers(shot + 0.08)
        # after hold_s the game runs again
        T[0] += 1.1
        f.poll(g)
        assert not f.active
        # games without the attribute: never frozen, nothing captured
        class Plain: pass
        f2 = HF.HitFreeze()
        f2.reset()
        f2.capture(screen, rect, Plain())
        PEAK[0] += 5
        f2.poll(Plain())
        assert not f2.active and not f2.ring
    print("hit_freeze_selftest: 4 checks passed")


if __name__ == "__main__":
    main()
