"""Selftest: dart game decision flow (content/games/dart/game.py), headless, synthetic witnesses.

Never auto-score unless BOTH witnesses (dense XY + valid scan with exactly one new hole) agree and the centre is
clear of every wire by the uncertainty; everything else goes to an explicit operator choice."""
import importlib.util
import math
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["SKJUTBANA_STATE_DIR"] = "/tmp/claude-dart-selftest-state"

import pygame  # noqa: E402

pygame.init()
spec = importlib.util.spec_from_file_location("dart_game_mod", ROOT / "content/games/dart/game.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
R = M.R
M._scan_idle = lambda mode: True
PEAK = [100.0]
M._last_peak_ts = lambda: PEAK[0]


def polar(r, ang):
    a = math.radians(ang)
    return r * math.sin(a), -r * math.cos(a)


def new_game():
    g = M.DartGame("", pygame.Rect(20, 10, 760, 580))
    g.setup.update(mode=0, players=2, scan=True)
    g._start_game()
    g.phase, g._ready_at = "play", 0
    return g


def shoot(g, dense_mm, scan_mm_list, valid=True, shot_id=1, follower=False, extra_peak=None):
    PEAK[0] += 10
    pk = PEAK[0]
    g._last_peak = pk          # the dart's own peak, seen by _watch_peaks
    g._ready_at = 0
    # engine order: shot_dense_hit.deliver() notifies the HitEvent, then the bus result is emitted
    if dense_mm:
        g._on_hit(type("H", (), dict(game_x=g.to_game(*dense_mm)[0], game_y=g.to_game(*dense_mm)[1], shot_id=shot_id,
                                     is_simulated=False, timestamp=pk))())
    g._on_bus({"event": "physical.object_result",
               "data": dict(final=True, shot_id=shot_id, peak_ts=pk, status="PHYSICAL_HIT" if dense_mm else "UNCERTAIN")})
    g.update(0.016)
    assert g.pending is not None, "dart must be pending"
    if extra_peak is not None:
        PEAK[0] = pk + extra_peak
        g.update(0.016)
    holes = [dict(game_xy=list(g.to_game(*m))) for m in scan_mm_list]
    g.pending["scan"] = dict(kind="measure", peak_ts=pk, holes=holes, n_holes=len(holes), valid=valid)
    g.pending["scan_done"] = True
    g.update(0.016)
    assert g.pending is None


def main():
    n = 0
    # 1. agreement, clear of wires -> automatic T20
    g = new_game()
    t20 = polar(103, 0)
    shoot(g, (t20[0] + 0.4, t20[1]), [t20])
    assert g.confirm is None and g.game.turn_darts == [R.Dart(20, 3)] and g.game.player.score == 441, g.game.turn_darts
    n += 1
    # 2. disagreement -> operator, no default; Enter alone does nothing
    shoot(g, polar(103, 0), [polar(130, 90)], shot_id=2)
    assert g.confirm is not None and g.confirm["idx"] is None
    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    assert g.confirm is not None and len(g.game.turn_darts) == 1
    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    assert g.confirm is None and len(g.game.turn_darts) == 2
    n += 1
    # 3. two new scan holes -> operator; R = re-shoot, not counted
    shoot(g, polar(50, 0), [polar(50, 0), polar(50, 180)], shot_id=3)
    assert g.confirm is not None
    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
    assert g.confirm is None and len(g.game.turn_darts) == 2
    n += 1
    # 4. one witness only -> operator; M = miss counted
    shoot(g, polar(50, 0), [], shot_id=4)
    assert g.confirm is not None and "Bara en" in g.confirm["rec"]["reason"]
    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_m))
    assert g.game.current == 1 and g.game.players[0].history[-1][-1] == "Miss"
    n += 1
    # 5. near the treble wire -> operator, candidates include both fields
    edge = polar(99.3, 0)
    shoot(g, edge, [edge], shot_id=5)
    labels = [d.label for d in g.confirm["cands"]]
    assert g.confirm is not None and "T20" in labels and "20" in labels, labels
    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
    n += 1
    # 6. invalid scan (too little light) -> operator
    shoot(g, polar(50, 0), [polar(50, 0)], valid=False, shot_id=6)
    assert g.confirm is not None and "ljus" in g.confirm["rec"]["reason"]
    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
    n += 1
    # 7. a second shot during the measurement -> operator
    shoot(g, polar(50, 0), [polar(50, 0)], shot_id=7, extra_peak=1.0)
    assert g.confirm is not None and "Flera skott" in g.confirm["rec"]["reason"], g.confirm["rec"]
    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
    n += 1
    # 8. follower result of the same burst is ignored; muzzle/impact follower peak 80 ms later is not an intrusion
    shoot(g, polar(50, 0), [polar(50, 0)], shot_id=8, extra_peak=0.08)
    assert g.confirm is None and g.game.turn_darts[-1] == R.Dart(20, 1), g.confirm
    n += 1
    # 9. a stray shot while not accepting poisons the next dart
    g._ready_at = time.time() + 5
    PEAK[0] += 3
    g.update(0.016)
    g._ready_at = 0
    shoot(g, polar(50, 0), [polar(50, 0)], shot_id=9)
    assert g.confirm is not None and "utanför tur" in g.confirm["rec"]["reason"]
    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
    n += 1
    # 9b. off the board = miss: no scan hole on the (valid) lit board and no dense hole on the board
    g._ready_at = 0
    for sid, dense in ((10, None), (11, (300.0, 0.0))):  # 11: dense found something outside the board
        auto, thrown = g.stats["auto"], sum(p.darts_thrown for p in g.game.players)
        shoot(g, dense, [], shot_id=sid)
        assert g.confirm is None and g.stats["auto"] == auto + 1, g.confirm
        assert sum(p.darts_thrown for p in g.game.players) == thrown + 1
    # ...but an invalid scan never turns "nothing found" into a miss
    shoot(g, None, [], valid=False, shot_id=12)
    assert g.confirm is not None
    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
    n += 1
    # 10. simulated (mouse) hit is exact by definition
    g2 = new_game()
    g2._on_hit(type("H", (), dict(game_x=g2.to_game(*polar(166, 0))[0], game_y=g2.to_game(*polar(166, 0))[1],
                                  shot_id=None, is_simulated=True, timestamp=time.time()))())
    g2.update(0.016)
    g2.pending["scan_done"] = True
    g2.update(0.016)
    assert g2.game.turn_darts == [R.Dart(20, 2)], g2.game.turn_darts
    n += 1
    # 11. board placement stays inside the viewport and clear of the cabinet
    for _ in range(30):
        g3 = new_game()
        rx, ry = R.BOARD_R_MM * g3.ppm[0], R.BOARD_R_MM * g3.ppm[1]
        cx, cy = g3.board_c
        assert ry <= cy <= 580 - ry and rx <= cx <= 760 - rx
        if g3.cab_side == "left":
            assert cx - rx >= M.CABINET_W
        else:
            assert cx + rx <= 760 - M.CABINET_W
    n += 1
    # 12. undo restores the score
    g4 = new_game()
    shoot(g4, polar(103, 0), [polar(103, 0)], shot_id=20)
    g4.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_BACKSPACE))
    assert g4.game.player.score == 501 and not g4.game.turn_darts
    n += 1
    print(f"dart_game_selftest: {n} checks passed")


if __name__ == "__main__":
    main()
