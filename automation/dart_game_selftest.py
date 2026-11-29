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
import shutil
shutil.rmtree("/tmp/claude-dart-selftest-state", ignore_errors=True)   # fresh setup/wear/noisy-spot state every run

import pygame  # noqa: E402

pygame.init()
spec = importlib.util.spec_from_file_location("dart_game_mod", ROOT / "content/games/dart/game.py")
M = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = M
spec.loader.exec_module(M)
R = M.R
M._scan_idle = lambda mode, ignore_pending=False: True
PEAK = [100.0]
M._last_peak_ts = lambda: PEAK[0]


def polar(r, ang):
    a = math.radians(ang)
    return r * math.sin(a), -r * math.cos(a)


def new_game(ask=True, move=2, mark=False):
    g = M.DartGame("", pygame.Rect(20, 10, 760, 580))
    g.setup.update(mode=0, players=2, scan=True, ask=ask, move=move, mark=mark, calib=False)
    g._start_game()
    g.phase, g._ready_at = "play", 0
    return g


def shoot(g, dense_mm, scan_mm_list, valid=True, shot_id=1, follower=False, extra_peak=None, keep_known=False):
    if not keep_known:
        g.known_holes = []         # tests reuse positions; the known-hole filter has its own case
    if g.phase == "between":       # the marking pause / move between turns has its own cases
        g._end_between()
    if g.phase == "prepare":
        g.phase = "play"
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
    # 10: nothing found anywhere -> NOT a miss (Jimmy 2026-11-27: wire hits scored Miss): not counted, throw again
    thrown = sum(p.darts_thrown for p in g.game.players)
    shoot(g, None, [], shot_id=10)
    assert g.confirm is None and sum(p.darts_thrown for p in g.game.players) == thrown and g.stats["reshoot"] >= 1
    assert "skjut igen" in g.message
    # 11: dense found a hole outside the board -> a real Miss ("Miss?", never certain)
    thrown = sum(p.darts_thrown for p in g.game.players)
    shoot(g, (300.0, 0.0), [], shot_id=11)
    assert g.confirm is None and g.stats["uncertain"] >= 1, g.confirm
    assert sum(p.darts_thrown for p in g.game.players) == thrown + 1
    # ...but an invalid scan never turns "nothing found" into a miss
    shoot(g, None, [], valid=False, shot_id=12)
    assert g.confirm is not None
    g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
    n += 1
    # 9c. regression 2026-11-26 (first real shot): the engine queued the shot for its scan before the game saw the
    #     peak -> accepting() is False for that frame; the shot's own peak must NOT be a stray shot
    real_idle = M._scan_idle
    M._scan_idle = lambda mode, ignore_pending=False: ignore_pending
    g._ready_at = 0
    PEAK[0] += 10
    g.update(0.016)
    assert not g._stray, "own shot taken as stray"
    M._scan_idle = real_idle
    g._last_peak = PEAK[0]
    n += 1
    # 9d. regression 2026-11-26 (real): a dart the scan never measured (shot during preparation) shows up again in
    #     the next scan; the known-hole filter drops it and the new dart is scored automatically
    g5 = new_game()
    bull, s11 = polar(4, 30), polar(60, 270)
    shoot(g5, bull, [], shot_id=30)                       # scan missing -> operator chooses Bull
    assert g5.confirm is not None
    g5.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
    g5.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    shoot(g5, s11, [bull, s11], shot_id=31, keep_known=True)
    assert g5.confirm is None and g5.game.turn_darts[-1] == R.Dart(11, 1), (g5.confirm, g5.game.turn_darts)
    # and with an unknown extra hole the operator is offered THIS dart's field (nearest the dense XY), not the old one
    shoot(g5, polar(60, 90), [polar(130, 200), polar(60, 90)], shot_id=32, keep_known=True)
    assert g5.confirm is not None and g5.confirm["cands"][0] == R.Dart(6, 1), g5.confirm["cands"]
    n += 1
    # 9e. default (Jimmy 2026-11-26): no question per dart - best estimate scored and marked "?"; Backspace undoes
    g6 = new_game(ask=False)
    shoot(g6, polar(99.3, 0), [polar(99.3, 0)], shot_id=40)          # near the treble wire
    assert g6.confirm is None and g6.game.turn_darts[-1] in (R.Dart(20, 1), R.Dart(20, 3))
    assert g6.scoreboard()["players"][0]["darts_this_turn"][-1].endswith("?") and g6.stats["uncertain"] == 1
    shoot(g6, polar(60, 90), [polar(60, 90)], shot_id=41)            # clear agreement -> no "?"
    assert not g6.scoreboard()["players"][0]["darts_this_turn"][-1].endswith("?")
    shoot(g6, polar(60, 270), [], shot_id=42)                        # one witness -> best estimate, turn over
    assert g6.game.current == 1 and "osäker" in g6.show["sub"], g6.show
    # markers fade after MARK_HOLD_S of visual time; the picture change is logged
    assert not g6.turn_marks and len(g6.review_marks) == 3, "markers only after the turn, all three"
    g6.review_marks = [((100.0, 100.0), "20", 0.0, 20)]
    g6.vclock = M.MARK_HOLD_S + 0.5
    g6.show = None
    g6.vis_changes = []
    g6.update(0.0)
    assert g6.vis_changes, "fade must be logged as a picture change"
    # a shot during that change: the dense witness is not trusted (scan alone -> uncertain, never auto)
    if g6.phase == "between":
        g6._end_between()
    g6.phase = "play"
    g6._ready_at = 0
    PEAK[0] = time.time()
    g6.vis_changes = [PEAK[0] - 0.2]
    pk = PEAK[0]
    g6._last_peak = pk
    g6._on_hit(type("H", (), dict(game_x=g6.to_game(*polar(60, 180))[0], game_y=g6.to_game(*polar(60, 180))[1],
                                  shot_id=43, is_simulated=False, timestamp=pk))())
    g6._on_bus({"event": "physical.object_result", "data": dict(final=True, shot_id=43, peak_ts=pk, status="PHYSICAL_HIT")})
    g6.update(0.016)
    g6.pending["scan"] = dict(kind="measure", peak_ts=pk, holes=[dict(game_xy=list(g6.to_game(*polar(60, 180))))],
                              n_holes=1, valid=True)
    g6.pending["scan_done"] = True
    unc = g6.stats["uncertain"]
    g6.update(0.016)
    assert g6.stats["uncertain"] == unc + 1, "dense must be dropped when the picture changed around the shot"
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
    # 11b. nothing drawn on the board during a turn; undo across the turn boundary reopens the turn
    g7 = new_game(ask=False)
    shoot(g7, polar(60, 90), [polar(60, 90)], shot_id=50)
    assert g7.review_marks == [] and len(g7.turn_marks) == 1
    shoot(g7, polar(60, 270), [polar(60, 270)], shot_id=51)
    shoot(g7, polar(60, 180), [polar(60, 180)], shot_id=52)
    assert g7.game.current == 1 and len(g7.review_marks) == 3 and g7.show["text"] == "20 poäng", g7.show
    g7.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_BACKSPACE))
    assert g7.game.current == 0 and len(g7.turn_marks) == 2 and not g7.review_marks
    n += 1
    # 11c. one player: the turn still ends after three darts (review + summary)
    g8 = M.DartGame("", pygame.Rect(20, 10, 760, 580))
    g8.setup.update(mode=0, players=1, scan=True, ask=False, move=2, mark=False, calib=False)
    g8._start_game()
    g8.phase, g8._ready_at = "play", 0
    for k, a in enumerate((90, 270, 180)):
        shoot(g8, polar(60, a), [polar(60, a)], shot_id=60 + k)
    assert len(g8.review_marks) == 3 and g8.show and g8.show["text"].endswith("poäng") and not g8.turn_marks, g8.show
    n += 1
    # 11d. K corrects the last dart (2026-11-26 real: tape fold scored 25, it was Bull): candidate dialog, Enter
    g9 = new_game(ask=False)
    shoot(g9, None, [polar(10.3, 90)], shot_id=70)          # scan only, at the fold -> "25?"
    assert g9.game.turn_darts[-1] == R.Dart(25, 1) and g9.show.get("big")
    g9.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_k))
    assert g9.confirm is not None and not g9.game.turn_darts
    labels = [d.label for d in g9.confirm["cands"]]
    assert "Bull" in labels, labels
    while g9.confirm["cands"][g9.confirm["idx"]] != R.Dart(25, 2):
        g9.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
    g9.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    assert g9.confirm is None and g9.game.turn_darts == [R.Dart(25, 2)] and g9.game.player.score == 451
    n += 1
    # 11e. move after every dart: whole-pixel nudge (same sub-pixel phase), within MOVE_MAX_MM of the start, bulls
    #      spread; classification follows the new centre; a known hole keeps its paper position
    g10 = new_game(ask=False, move=0, mark=True)
    c0 = g10.board_c
    shoot(g10, polar(60, 90), [polar(60, 90)], shot_id=80)
    assert g10.phase == "prepare" and g10.board_c != c0 and not g10.game.finished
    whole = lambda d: abs(d - round(d)) < 1e-6                 # float-safe "whole pixels" (nightly 2026-11-27)
    assert whole(g10.board_c[0] - c0[0]) and whole(g10.board_c[1] - c0[1])
    # sideways within MOVE_MAX_MM; vertically the whole viewport height (Jimmy 2026-11-27)
    assert abs((g10.board_c[0] - c0[0]) / g10.ppm[0]) <= M.MOVE_MAX_MM + 1e-6
    assert R.BOARD_R_MM * g10.ppm[1] <= g10.board_c[1] <= g10.viewport.h - R.BOARD_R_MM * g10.ppm[1]
    shoot(g10, polar(60, 270), [polar(60, 270)], shot_id=81)    # mm relative to the NEW centre
    assert g10.game.turn_darts[-1] == R.Dart(11, 1), g10.game.turn_darts
    shoot(g10, polar(103, 0), [polar(103, 0)], shot_id=82)
    assert g10.phase == "between" and "Markera" in g10.between_text and "Spelare 2" in g10.between_text
    g10.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))   # Enter = done marking
    g10.update(0.016)
    assert g10.phase == "prepare" and len(g10.used_centres) == 4
    for i, u in enumerate(g10.used_centres):
        for v in g10.used_centres[:i]:
            assert math.hypot(u[0] - v[0], u[1] - v[1]) >= 1
    # move never: board stays for the whole game
    g11 = new_game(ask=False, move=2, mark=False)
    c1 = g11.board_c
    for k in range(4):
        shoot(g11, polar(60, 90 * k), [polar(60, 90 * k)], shot_id=90 + k)
    assert g11.board_c == c1
    # move after every turn: only at the turn boundary
    g12 = new_game(ask=False, move=1, mark=False)
    c2 = g12.board_c
    shoot(g12, polar(60, 0), [polar(60, 0)], shot_id=95)
    assert g12.board_c == c2 and g12.phase == "play"
    shoot(g12, polar(60, 90), [polar(60, 90)], shot_id=96)
    shoot(g12, polar(60, 180), [polar(60, 180)], shot_id=97)
    g12._end_between()
    assert g12.board_c != c2
    n += 1
    # 11f. a shot during the marking pause / preparation is announced, never silently lost
    g13 = new_game(ask=False, move=2, mark=True)
    for k in range(3):
        shoot(g13, polar(60, 90 * k), [polar(60, 90 * k)], shot_id=100 + k)
    assert g13.phase == "between"
    PEAK[0] += 10
    g13.update(0.016)
    assert g13.stats["stray"] == 1 and g13.show["text"] == "Vänta!", g13.show
    n += 1
    # 11g. projected-dot correction: a uniform mapping error of (+1.0, -0.5) game px is removed from every witness
    g14 = new_game(ask=False)
    g14.calib_state = "done"
    g14.calib_pts = [(x, y, 1.0, -0.5) for x in range(100, 700, 60) for y in range(40, 560, 60)]
    c = g14.corr((300.0, 250.0))
    assert abs(c[0] - 299.0) < 1e-6 and abs(c[1] - 250.5) < 1e-6, c
    t = polar(103, 0)                                     # true T20; both witnesses see it shifted by the error
    raw = g14.to_game(*t)
    shifted = (raw[0] + 1.0, raw[1] - 0.5)
    g14._ready_at = 0
    PEAK[0] += 10
    pk = PEAK[0]
    g14._last_peak = pk
    g14._on_hit(type("H", (), dict(game_x=shifted[0], game_y=shifted[1], shot_id=120, is_simulated=False, timestamp=pk))())
    g14._on_bus({"event": "physical.object_result", "data": dict(final=True, shot_id=120, peak_ts=pk, status="PHYSICAL_HIT")})
    g14.update(0.016)
    g14.pending["scan"] = dict(kind="measure", peak_ts=pk, holes=[dict(game_xy=list(shifted))], n_holes=1, valid=True)
    g14.pending["scan_done"] = True
    g14.update(0.016)
    assert g14.game.turn_darts[-1] == R.Dart(20, 3)
    xy = g14.last_dart["xy"]
    assert math.hypot(xy[0] - raw[0], xy[1] - raw[1]) < 1e-6, (xy, raw)
    n += 1
    # 11h. one shot, two new scan spots (hole + tape moved): the onset witness picks the pellet for the best estimate
    g15 = new_game(ask=False)
    hole, flap = polar(4, 30), polar(10.3, 90)              # Bull hole; the flap lies in 25
    g15._ready_at = 0
    PEAK[0] += 10
    pk = PEAK[0]
    g15._last_peak = pk
    g15._on_bus({"event": "physical.object_result", "data": dict(final=True, shot_id=130, peak_ts=pk, status="UNCERTAIN")})
    g15.update(0.016)
    g15.pending["scan"] = dict(kind="measure", peak_ts=pk, valid=True, n_holes=2,
                               holes=[dict(game_xy=list(g15.to_game(*flap)), bipolar_change=True),
                                      dict(game_xy=list(g15.to_game(*hole)))],
                               onset=dict(used=True, blobs=2, onset_s=0.04, game_xy=list(g15.to_game(*hole))))
    g15.pending["scan_done"] = True
    g15.update(0.016)
    assert g15.game.turn_darts[-1] == R.Dart(25, 2), g15.game.turn_darts
    assert 0 in g15.turn_uncertain                          # still marked "?"
    n += 1
    # 11i. hole in hole: no new hole on the lit board, but a known hole changed -> its field, "?"; a faint change
    #      away from old holes -> scored there, "?"; no change at all -> "Miss?"
    g16 = new_game(ask=False)
    old_bull = g16.to_game(*polar(3, 0))
    g16.known_holes = [old_bull, g16.to_game(*polar(103, 0))]
    def quiet_shot(g, watch=None, qc=None, sid=140):
        g._ready_at = 0
        PEAK[0] += 10
        pk = PEAK[0]
        g._last_peak = pk
        g._on_bus({"event": "physical.object_result", "data": dict(final=True, shot_id=sid, peak_ts=pk, status="UNCERTAIN")})
        g.update(0.016)
        g.pending["scan"] = dict(kind="measure", peak_ts=pk, valid=True, n_holes=0, holes=[], watch=watch or [],
                                 quiet_change=qc or [])
        g.pending["scan_done"] = True
        g.update(0.016)
    quiet_shot(g16, watch=[dict(game_xy=list(old_bull), peak=0.3, mass=3.0), dict(game_xy=list(g16.known_holes[1]), peak=0.02, mass=0.0)])
    assert g16.game.turn_darts[-1] == R.Dart(25, 2) and 0 in g16.turn_uncertain, g16.game.turn_darts
    quiet_shot(g16, qc=[dict(game_xy=list(g16.to_game(*polar(130, 90))), peak=0.09, area=5)], sid=141)
    assert g16.game.turn_darts[-1] == R.Dart(6, 1), g16.game.turn_darts            # faint new hole, scored there
    thrown = g16.game.players[0].darts_thrown
    quiet_shot(g16, watch=[dict(game_xy=list(old_bull), peak=0.03, mass=0.1)], sid=142)   # below the floor
    # no evidence of anything: not counted, throw again (Jimmy 2026-11-27) - never a silent "Miss"
    assert g16.game.players[0].darts_thrown == thrown and "skjut igen" in g16.message
    n += 1
    # 11j. K works while the board re-references after a dart (move after every dart); required marking needs no
    #      key: after MARK_MIN_S the known holes are forgotten and a full reference starts ("Markera" banner)
    g17 = new_game(ask=False, move=0, mark=0)
    shoot(g17, polar(60, 90), [polar(60, 90)], shot_id=150)
    assert g17.phase == "prepare"
    g17.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_k))
    assert g17.confirm is not None and not g17.game.turn_darts
    g17.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    assert g17.confirm is None and g17.game.turn_darts == [R.Dart(6, 1)]
    shoot(g17, polar(60, 270), [polar(60, 270)], shot_id=151)
    shoot(g17, polar(103, 0), [polar(103, 0)], shot_id=152, keep_known=True)
    assert g17.phase == "between" and g17._mark_required and g17.known_holes
    g17.between_until = 0.0                                   # time passes; nobody pressed anything
    g17.update(0.016)
    assert g17.phase == "prepare" and g17.prepare_reason == "markera" and g17.known_holes == []
    # optional/off modes never require marking; mode 1 only at the end of a round
    g18 = new_game(ask=False, move=2, mark=1)
    for k in range(3):
        shoot(g18, polar(60, 30 * k), [polar(60, 30 * k)], shot_id=160 + k)
    assert g18.phase == "between" and not g18._mark_required          # player 1 done, round not complete
    for k in range(3):
        shoot(g18, polar(60, 200 + 30 * k), [polar(60, 200 + 30 * k)], shot_id=170 + k)
    assert g18._mark_required                                          # round complete
    # setup: three short pages, Tab / the page row switch, Enter on the page row does not start the game; every
    # page of every mode / computer setting has at most 8 rows (legible chalk on the wall)
    g19 = M.DartGame("", pygame.Rect(20, 10, 760, 580))
    for mode in range(len(M.MODES)):
        for cpu in (0, 1):
            g19.setup.update(mode=mode, cpu=cpu, players=2)
            for page in range(3):
                g19.setup_page = page
                rows = g19.setup_rows()
                assert any(r[2] == "page" for r in rows) and len(rows) <= 8, (mode, cpu, page, len(rows))
    g19.setup.update(mode=0, cpu=0)
    g19.setup_page = 0
    g19.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB))
    assert g19.setup_page == 1 and any(r[2] == "out_rule" for r in g19.setup_rows())
    g19.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_TAB))
    assert g19.setup_page == 2 and any(r[2] == "mark" for r in g19.setup_rows())
    g19.setup_row = len(g19.setup_rows()) - 1
    g19.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    assert g19.phase == "setup" and g19.setup_page == 0
    n += 1
    # 12. undo restores the score
    g4 = new_game()
    shoot(g4, polar(103, 0), [polar(103, 0)], shot_id=20)
    g4.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_BACKSPACE))
    assert g4.game.player.score == 501 and not g4.game.turn_darts
    n += 1

    # 20. rules page (2026-11-27): R opens it in setup/over, any key closes it, never during play; text per mode
    g20 = M.DartGame("", pygame.Rect(20, 10, 760, 580))
    g20.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
    assert g20.show_rules and g20.phase == "setup"
    g20.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    assert not g20.show_rules and g20.phase == "setup"           # closing does not start the game
    g21 = new_game(ask=False)
    g21.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
    assert not getattr(g21, "show_rules", False)
    t, lines = R.rules_text(R.Options(out_rule="double"))
    assert "501" in t and any("Bust" in ln for ln in lines) and any("dubbel eller bull" in ln for ln in lines)
    assert "Cricket" in R.rules_text(R.Options(mode="cricket"))[0]
    n += 1

    # 22. computer vs computer (Jimmy 2026-11-27): a full 501 game, honest scatter, no holes, no camera darts
    def cpu_game(players, cpu, level=2, move=2, mark=0):
        g = M.DartGame("", pygame.Rect(20, 10, 760, 580))
        g.setup.update(mode=0, players=players, cpu=cpu, cpu_level=level, scan=True, ask=False, move=move, mark=mark,
                       calib=False)
        g._start_game()
        g.phase, g._ready_at = "play", 0
        return g

    def run_cpu(g, max_steps=600):
        for _ in range(max_steps):
            if g.phase == "between":
                g._end_between()
            if g.phase == "prepare":
                g.phase = "play"
            if g.phase == "over" or not g._cpu_turn():
                return
            g._ready_at = g._cpu_next = 0
            g.update(0.016)

    g22 = cpu_game(2, 2, level=3)
    assert [p.name for p in g22.game.players] == ["Dator 1", "Dator 2"] and set(g22.cpu) == {0, 1}
    run_cpu(g22, 2000)
    assert g22.phase == "over" and g22.game.winner in (0, 1), g22.phase
    assert g22.known_holes == [] and g22.pending is None and g22.stats["auto"] == 0
    assert all(p.darts_thrown > 0 for p in g22.game.players)
    n += 1

    # 23. human vs computer: the computer only throws on its own turn, a real shot then is not counted, no marking
    #     pause after its turn, and the human's next turn gets a full new reference
    g23 = cpu_game(2, 1, level=2, mark=0)
    assert [p.name for p in g23.game.players] == ["Spelare 1", "Datorn"]
    assert not g23._cpu_turn() and g23.accepting()
    for i, r_ in enumerate((103, 50, 130)):
        shoot(g23, polar(r_, 0), [polar(r_, 0)], shot_id=230 + i)
    assert g23.phase == "between" and g23._mark_required             # the human's holes: mark
    g23._end_between()
    assert g23.phase == "play" and g23._cpu_turn() and not g23.accepting() and g23.known_holes == []
    # Live order: audio warning, then a non-simulated camera HitEvent, then the object result.
    # The hit must not open a pending human dart or consume a computer dart.
    before_cpu = [p.darts_thrown for p in g23.game.players]
    g23._cpu_next = 0
    PEAK[0] += 10
    g23._watch_peaks()
    assert g23.show["text"] == "Vänta!" and g23._cpu_next > time.time() + 2.5
    g23._on_input("hit", dict(sim=False, game_xy=g23.to_game(60, 0), shot_id=239, ts=PEAK[0]), time.time())
    assert g23.pending is None and [p.darts_thrown for p in g23.game.players] == before_cpu
    g23._ready_at = 0
    g23._on_bus({"event": "physical.object_result",
                 "data": dict(final=True, shot_id=239, peak_ts=PEAK[0] + 5, status="PHYSICAL_HIT")})
    g23.update(0.016)
    assert g23.pending is None                                        # a real shot never becomes a computer dart
    assert [p.darts_thrown for p in g23.game.players] == before_cpu
    for _ in range(3):
        g23._ready_at = g23._cpu_next = 0
        g23.update(0.016)
    assert g23.phase == "between" and not g23._mark_required          # nothing to patch after the computer
    assert g23.known_holes == [] and len(g23.review_marks) == 3
    g23._end_between()
    assert g23.phase == "prepare" and not g23._cpu_turn()             # full reference before the human throws
    n += 1

    # 24. "Jämn match": the computer's spread follows the human's measured average
    g24 = cpu_game(2, 1, level=len(M.CPU_LEVELS) - 1)
    hp = g24.game.players[0]
    s0 = g24._cpu_sigma(g24.cpu[1])                                   # nothing thrown yet: the Pub level
    hp.darts_thrown, hp.points_scored = 3, 140                       # one lucky first turn
    s_lucky = g24._cpu_sigma(g24.cpu[1])
    hp.darts_thrown, hp.points_scored = 300, 6000                    # 3-dart average 60 over 100 turns
    s60 = g24._cpu_sigma(g24.cpu[1])
    hp.points_scored = 3000                                          # average 30
    s30 = g24._cpu_sigma(g24.cpu[1])
    assert abs(s0 - 20.0) < 0.5 and s_lucky > 14, (s0, s_lucky)
    assert 12 < s60 < 16.5 and 27 < s30 < 32 and s30 > s60, (s60, s30)
    n += 1
    # 25. Wall regression: setup help stays readable on two separate lines, clear of the last row.
    screen = pygame.Surface((800, 600))
    rc = M.GFX.RC
    original_text = rc.ChalkLayer.text
    calls = []
    def record_text(layer, text, pos, size, *args, **kwargs):
        rect = original_text(layer, text, pos, size, *args, **kwargs)
        calls.append((text, size, rect.copy()))
        return rect
    rc.ChalkLayer.text = record_text
    try:
        rc._setup_cache.clear()
        for mode in range(len(M.MODES)):
            for page in range(3):
                g20.setup.update(mode=mode, players=6, cpu=6)
                g20.setup_page = page
                calls.clear()
                rc._setup_cache.clear()
                g20._gfx._draw_setup(screen, g20) if g20._gfx else M.GFX.Graphics(g20.viewport, g20.ppm)._draw_setup(screen, g20)
                help_lines = [c for c in calls if c[0].startswith(("Upp/ner:", "Tab:"))]
                assert len(help_lines) == 2, help_lines
                assert all(size >= 20 and rect.w <= 688 for _, size, rect in help_lines), help_lines
                assert help_lines[0][2].bottom < help_lines[1][2].top
                last = [c[2] for c in calls if c[0] == g20.setup_rows()[-1][0]][0]
                assert last.bottom < help_lines[0][2].top, (last, help_lines)
    finally:
        rc.ChalkLayer.text = original_text
    n += 1

    # 26. Turn summary must remain visible during required, optional and unmarked pauses.
    graphics = M.GFX.Graphics(g23.viewport, g23.ppm)
    g23.phase = "between"
    g23.show = dict(text="180 poäng", sub="T20 · T20 · T20", until=100)
    graphics.prepare(g23)
    banners = []
    graphics._banner = lambda screen, text, sub="", **kw: banners.append((text, sub, kw))
    for required, message in ((True, "Markera tavlan. Därefter Spelare 1"),
                              (False, "Markera. Därefter Spelare 1"), (False, "Därefter Spelare 1")):
        g23._mark_required, g23.between_text = required, message
        banners.clear()
        graphics.draw(screen, g23)
        assert banners[0] == ("180 poäng", "T20 · T20 · T20", {"at_top": True}), banners
        assert banners[1][2].get("over_board"), banners
    n += 1

    # 27. Long summary/help text wraps inside the panel at readable size instead of shrinking to 12 px.
    graphics = M.GFX.Graphics(g23.viewport, g23.ppm)
    graphics.prepare(g23)
    class Blits:
        def __init__(self): self.rects = []
        def blit(self, surface, dest):
            rect = dest.copy() if isinstance(dest, pygame.Rect) else surface.get_rect(topleft=dest)
            self.rects.append(rect)
            return rect
    for title, sub in (("Oavgjort – nytt leg", "T20? · T20? · T20? (3 osäkra – Backspace ångrar)"),
                       ("Leg vunnet!", "T20 · T20 · D20"), ("Vänta!", "Datorn kastar – skjut sedan")):
        sink = Blits()
        graphics._banner(sink, title, sub, at_top=True)
        panel = sink.rects[0]
        assert g23.viewport.contains(panel), panel
        assert all(panel.contains(rect) for rect in sink.rects[1:]), sink.rects
        assert all(rect.height >= 20 for rect in sink.rects[1:]), sink.rects
        assert all(a.bottom <= b.top for a, b in zip(sink.rects[1:], sink.rects[2:])), sink.rects
    n += 1
    # 28. Six-player Cricket: names/scores cannot overlap averages or the active player's darts.
    g28 = M.DartGame("", pygame.Rect(20, 10, 760, 580))
    g28.setup.update(mode=3, players=6, cpu=0, calib=False)
    g28._start_game()
    g28.phase = "play"
    g28.game.throw(R.Dart(20, 3))
    graphics = M.GFX.Graphics(g28.viewport, g28.ppm)
    graphics.prepare(g28)
    calls.clear()
    rc.ChalkLayer.text = record_text
    try:
        graphics.cab._build_content(graphics._cab_model(g28.scoreboard()))
    finally:
        rc.ChalkLayer.text = original_text
    names = [rect for text, _, rect in calls if text.startswith("Spelare ")]
    darts = [rect for text, _, rect in calls if text == "T20 · – · –"]
    assert len(names) == 6 and len(darts) == 1, calls
    assert not any(text.startswith("Snitt") for text, _, _ in calls), calls
    assert all(a.bottom < b.top for a, b in zip(names, names[1:])), names
    assert names[-1].bottom < darts[0].top, (names, darts)
    table = [rect for text, _, rect in calls if text == "20"]
    assert darts[0].bottom < table[0].top, (darts, table)
    n += 1
    # 29. Double-in: unopened singles are darts, but contribute zero to the displayed turn total.
    for virtual in (False, True):
        g29 = M.DartGame("", pygame.Rect(20, 10, 760, 580))
        g29.setup.update(mode=1, players=1, cpu=0, in_rule=1, move=2, mark=3, calib=False, scan=False)
        g29._start_game()
        g29.phase = "play"
        g29._apply(R.Dart(20, 1), g29.to_game(0, -60), auto=True, virtual=virtual)
        assert g29.game.player.score == 301 and g29.show["sub"] == "0 poäng"
        g29._apply(R.Dart(20, 2), g29.to_game(0, -166), auto=True, virtual=virtual)
        g29._apply(R.Dart(20, 3), g29.to_game(0, -103), auto=True, virtual=virtual)
        assert g29.game.player.score == 201 and g29.show["text"] == "100 poäng", g29.show
        assert sum(m[3] for m in g29.review_marks) == 100
        assert g29.show["sub"] == "20 · D20 · T20"
    n += 1
    print(f"dart_game_selftest: {n} checks passed")


if __name__ == "__main__":
    main()
