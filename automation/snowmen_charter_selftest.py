"""Selftest: Snögubbar på Charter rules, layout spacing and shot bookkeeping (headless)."""
import itertools
import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
import pygame

pygame.init()
pygame.display.set_mode((800, 600))
from content.games.snowmen_charter_game import SHOTS_PER_PLAYER, SnowmenCharterGame  # noqa: E402


def game(seed=1, players=1):
    g = SnowmenCharterGame("", pygame.Rect(20, 10, 760, 580))
    g.rng.seed(seed)
    g.on_enter()
    g.n_players = players
    g._new_game()
    g.phase = "live"
    return g


def finish(g):
    g.phase_until = 0
    g.update(0.1)


class SnowmenTest(unittest.TestCase):
    def test_layout_never_overlaps(self):
        for seed in range(60):
            g = game(seed)
            for k in range(SHOTS_PER_PLAYER):
                rects = [g._footprint(s) for s in g.snowmen] + [g._gull_rect().inflate(30, 30)]
                self.assertFalse(any(a.colliderect(b) for a, b in itertools.combinations(rects, 2)))
                self.assertEqual(len(g.snowmen), 5)
                s = g.snowmen[k % 5]
                g._apply([f"parasol_{s.sid}"], None, None)
                finish(g)
            g.on_exit()

    def test_scoring_heat_and_gull(self):
        g = game(3)
        s = g.snowmen[0]
        pts = s.points
        g._apply([f"parasol_{s.sid}"], None, 1)
        self.assertEqual(g.players[0].score, pts)
        self.assertEqual(g.players[0].heat, 2)
        finish(g)
        s = g.snowmen[0]
        g._apply([f"parasol_{s.sid}"], None, 2)
        self.assertEqual(g.players[0].score, pts + 2 * s.points)
        finish(g)
        g._apply(["gull_mats"], None, 3)
        self.assertEqual(g.players[0].heat, 1)
        self.assertEqual(g.players[0].gull_hits, 1)
        finish(g)
        g._apply([], None, 4)
        self.assertEqual(g.players[0].heat, 1)
        g.on_exit()

    def test_regions_only_live_and_dense(self):
        g = game(5)
        self.assertTrue(g.get_hit_regions())
        meta = g.get_hit_regions()[0].metadata["physical_query"]
        self.assertEqual(meta.get("evidence_method"), "dense")
        g._apply([], None, 1)
        self.assertEqual(g.get_hit_regions(), ())
        g.on_exit()

    def test_two_players_alternate_and_game_over(self):
        g = game(7, players=2)
        order = []
        for _ in range(2 * SHOTS_PER_PLAYER):
            order.append(g.current)
            g._apply([], None, None)
            finish(g)
        self.assertEqual(order[:4], [0, 1, 0, 1])
        self.assertEqual(g.phase, "game_over")
        g.on_exit()

    def test_pending_timeout_counts_as_miss(self):
        import time
        g = game(9)
        g._pending[42] = time.monotonic() - 10
        g.update(0.1)
        self.assertEqual(g.players[0].shots, 1)
        self.assertEqual(g.phase, "result")
        g.on_exit()


if __name__ == "__main__":
    unittest.main()
