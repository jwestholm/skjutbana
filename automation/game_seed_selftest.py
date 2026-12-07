"""The main randomized games honor SKJUTBANA_SEED for reproducible replay."""
import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import tempfile
from pathlib import Path
import pygame
from unittest.mock import patch

from content.games.can_shootout_game import ShootStuffGame
from content.games.pop_the_balloon_game import PopTheBalloonGame
from content.games.snowmen_charter_game import SnowmenCharterGame
from content.games.dart.game import DartGame
from content.games.physical_capture_target import PhysicalCaptureTarget


def stream(game_type, seed):
    with patch.dict(os.environ, {"SKJUTBANA_SEED": str(seed)}):
        game = game_type("", pygame.Rect(0, 0, 800, 600))
        return [game.rng.random() for _ in range(8)]


def main():
    pygame.init()
    try:
        pygame.display.set_mode((800, 600))
        for game_type in (ShootStuffGame, PopTheBalloonGame, SnowmenCharterGame, PhysicalCaptureTarget):
            assert stream(game_type, 551205) == stream(game_type, 551205), game_type.__name__
        def dart_board(seed):
            with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {"SKJUTBANA_SEED": str(seed)}):
                game = DartGame("", pygame.Rect(0, 0, 800, 600))
                game._hist_path = lambda: Path(root) / "board_recent.json"
                game._place_board()
                return game.board_c
        assert dart_board(551205) == dart_board(551205), "DartGame board placement"
        print("OK: can, balloon, snowmen, dart and capture-target layouts replay from SKJUTBANA_SEED")
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
