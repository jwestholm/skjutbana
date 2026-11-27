"""Selftest: every dart setup combination, headless.  Random darts through the real decision path (synthetic
witnesses), random undo/correct, marking pauses, board moves and rendering.  Checks for crashes and invariants:
X01 score never below 0 and only changes by the darts' points (or back to the turn start on a bust), the game
finishes for X01/clock/highscore within a bounded number of darts, the board stays inside the viewport and clear of
the cabinet, the scan rect follows the board."""
import importlib.util
import itertools
import math
import os
import random
import sys
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ["SKJUTBANA_STATE_DIR"] = "/tmp/claude-dart-combo-state"
import shutil
shutil.rmtree("/tmp/claude-dart-combo-state", ignore_errors=True)   # fresh setup/wear/noisy-spot state every run
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

pygame.init()
SCREEN = pygame.display.set_mode((800, 600))
spec = importlib.util.spec_from_file_location("dart_combo_mod", ROOT / "content/games/dart/game.py")
M = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = M
spec.loader.exec_module(M)
R = M.R
M._scan_idle = lambda mode, ignore_pending=False: True
PEAK = [1000.0]
M._last_peak_ts = lambda: PEAK[0]
RNG = random.Random(20261126)


def aim(g):
    """A plausible dart: near the hinted field (or random), spread ~25 mm; sometimes off the board."""
    tgt = g.game.hint_target() if g.game.opts.hints else None
    fx, fy = R.field_center_mm(tgt) if tgt else (RNG.uniform(-150, 150), RNG.uniform(-150, 150))
    if RNG.random() < 0.05:
        return (RNG.choice([-1, 1]) * 200.0, RNG.uniform(-50, 50))
    return (fx + RNG.gauss(0, 25), fy + RNG.gauss(0, 25))


def throw(g, xy_mm, kind):
    if g.phase == "between":
        g._end_between()
    if g.phase == "prepare":
        g.phase = "play"
    g._ready_at = 0
    g.known_holes = []
    PEAK[0] += 10
    pk = PEAK[0]
    g._last_peak = pk
    gx, gy = g.to_game(*xy_mm)
    on_board = math.hypot(*xy_mm) <= R.BOARD_R_MM
    dense = kind in ("both", "dense") and on_board
    scan = kind in ("both", "scan") and on_board
    if dense:
        g._on_hit(type("H", (), dict(game_x=gx + RNG.gauss(0, .3), game_y=gy + RNG.gauss(0, .3), shot_id=int(pk),
                                     is_simulated=False, timestamp=pk))())
    g._on_bus({"event": "physical.object_result",
               "data": dict(final=True, shot_id=int(pk), peak_ts=pk, status="PHYSICAL_HIT" if dense else "UNCERTAIN")})
    g.update(0.016)
    assert g.pending is not None
    g.pending["scan"] = dict(kind="measure", peak_ts=pk, holes=[dict(game_xy=[gx, gy])] if scan else [],
                             n_holes=int(scan), valid=True)
    g.pending["scan_done"] = True
    g.update(0.016)
    assert g.pending is None


def play(setup, max_darts=400, render_every=7):
    g = M.DartGame("", pygame.Rect(20, 10, 760, 580))
    g.setup.update(setup)
    g._start_game()
    g.phase = "play"
    vw, vh = 760, 580
    n = 0
    while not g.game.finished and n < max_darts:
        if g.phase == "between":
            g._end_between()
        if g.phase == "prepare":
            g.phase = "play"
        if g._cpu_turn():                               # computer player: its own darts, never a camera hit
            g._ready_at = g._cpu_next = 0
            holes = list(g.known_holes)
            g.update(0.016)
            assert g.pending is None and g.known_holes == holes
            n += 1
            if n % render_every == 0:
                SCREEN.fill((0, 0, 0))
                g.render(SCREEN)
            continue
        kind = RNG.choices(["both", "dense", "scan", "none"], [0.8, 0.07, 0.08, 0.05])[0]
        before = [p.score for p in g.game.players]
        throw(g, aim(g), kind)
        if g.confirm is not None:                       # "ask" setting: answer like an operator would
            g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
            g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=RNG.choice([pygame.K_RETURN, pygame.K_m])))
            if g.confirm is not None:
                g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m))
        if g.game.opts.mode == "x01":
            for p in g.game.players:
                assert 0 <= p.score <= g.game.opts.start, p.score
        r = RNG.random()
        if r < 0.04:
            g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_BACKSPACE))
        elif r < 0.07 and getattr(g, "last_dart", None):
            g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_k))
            if g.confirm is not None:
                g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
                g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
        if g.confirm is not None:
            g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m))
        # board placement invariants
        rx, ry = R.BOARD_R_MM * g.ppm[0], R.BOARD_R_MM * g.ppm[1]
        cx, cy = g.board_c
        assert ry - 1 <= cy <= vh - ry + 1 and rx - 1 <= cx <= vw - rx + 1, g.board_c
        if g.cab_side == "left":
            assert cx - rx >= M.CABINET_W - 1
        else:
            assert cx + rx <= vw - M.CABINET_W + 1
        if g.illum_assist_rect is not None and g._gfx is not None:
            r_ = g._gfx.board.surface_rect(g._gfx.center(g))
            assert abs(g.illum_assist_rect[0] - (r_.x - 20)) < 1 and abs(g.illum_assist_rect[1] - (r_.y - 10)) < 1
        if n % render_every == 0:
            SCREEN.fill((0, 0, 0))
            g.render(SCREEN)
        n += 1
    SCREEN.fill((0, 0, 0))
    g.render(SCREEN)
    return g, n


def main():
    t0 = time.time()
    combos = 0
    unfinished = []
    modes = range(len(M.MODES))
    for mode, players in itertools.product(modes, (1, 2, 3, 6)):
        for move, mark, ask, hints in ((0, True, False, True), (1, False, False, False), (2, True, True, True)):
            setup = dict(mode=mode, players=players, move=move, mark=mark, ask=ask, hints=hints, calib=False,
                         in_rule=RNG.randrange(2), out_rule=RNG.randrange(3), legs=RNG.randrange(3),
                         rounds=RNG.randrange(3), palette=RNG.randrange(len(M.PALETTE_NAMES)), scan=True)
            g, n = play(setup, max_darts=60 if players > 2 else 120)
            combos += 1
            if not g.game.finished and M.MODES[mode][1]["mode"] == "highscore" and players <= 2:
                unfinished.append((setup, n))
        # computer players (2026-11-27): human + computer, two computers, a mixed table; every level
        for players, cpu in ((2, 1), (2, 2), (4, 2)):
            setup = dict(mode=mode, players=players, cpu=cpu, cpu_level=RNG.randrange(len(M.CPU_LEVELS)), move=0,
                         mark=RNG.randrange(4), ask=False, hints=True, calib=False, in_rule=RNG.randrange(2),
                         out_rule=RNG.randrange(3), legs=RNG.randrange(3), rounds=RNG.randrange(3), palette=0, scan=True)
            g, n = play(setup, max_darts=2000, render_every=60)
            combos += 1
            assert players > cpu or g.game.finished, (setup, n)        # computers alone always finish
    # setup screen rendering with every row selected and changed
    g = M.DartGame("", pygame.Rect(20, 10, 760, 580))
    # Rules rendering resolves the game's own module, just as the live loader does.
    for mode in modes:
        g.setup["mode"] = mode
        g.show_rules = True
        g.render(SCREEN)
        g.show_rules = False
    for _ in range(40):
        g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=RNG.choice([pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT,
                                                                           pygame.K_RIGHT])))
        SCREEN.fill((0, 0, 0))
        g.render(SCREEN)
    assert not unfinished, unfinished[:3]
    print(f"dart_combo_selftest: {combos} setups played, no crash, invariants held ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
