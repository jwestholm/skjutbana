"""Selftest: dart rules (content/games/dart/rules.py) — classification geometry, X01/cricket/clock/highscore, checkouts."""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "content" / "games"))
from dart import rules as R  # noqa: E402

D = R.Dart


def polar(r, ang_deg):
    a = math.radians(ang_deg)
    return r * math.sin(a), -r * math.cos(a)


def geometry():
    n = 0
    for i, num in enumerate(R.SECTORS):
        mid = i * 18.0
        for r, mult in ((50, 1), (103, 3), (130, 1), (166, 2)):
            c = R.classify(*polar(r, mid))
            assert c.dart == D(num, mult), (num, r, c)
            n += 1
        # just inside both wires of the sector
        for off in (-8.9, 8.9):
            assert R.classify(*polar(60, mid + off)).dart.number == num
    assert R.classify(0, 0).dart == D(25, 2)
    assert R.classify(*polar(6.0, 33)).dart == D(25, 2)
    assert R.classify(*polar(6.6, 33)).dart == D(25, 1)
    assert R.classify(*polar(15.0, 200)).dart == D(25, 1)
    assert R.classify(*polar(16.5, 0)).dart == D(20, 1)
    assert R.classify(*polar(170.5, 0)).dart == R.MISS
    assert R.classify(*polar(169.5, 0)).dart == D(20, 2)
    # y down: straight down is 3, right is 6, left is 11
    assert R.classify(0, 50).dart.number == 3 and R.classify(50, 0).dart.number == 6 and R.classify(-50, 0).dart.number == 11
    # margins
    assert abs(R.classify(*polar(103, 0)).margin_mm - 4.0) < 1e-6
    assert R.classify(*polar(100, 9.0)).margin_mm < 1e-6
    assert R.ambiguous(*polar(99.5, 0), 1.0) and not R.ambiguous(*polar(103, 0), 1.0)
    # random points: margin really is the distance to another field
    rng = random.Random(1)
    for _ in range(3000):
        x, y = rng.uniform(-180, 180), rng.uniform(-180, 180)
        c = R.classify(x, y)
        m = c.margin_mm
        if m > 0.05:
            for k in range(16):
                a = 2 * math.pi * k / 16
                q = R.classify(x + 0.95 * m * math.cos(a), y + 0.95 * m * math.sin(a)).dart
                assert q == c.dart, (x, y, m, q, c)
        n += 1
    return n


def x01():
    g = R.Game(["A", "B"], R.Options(start=301, out_rule="double"))
    for d in (D(20, 3), D(20, 3), D(20, 3)):
        g.throw(d)
    assert g.players[0].score == 121 and g.current == 1
    for d in (D(1, 1), D(1, 1), D(1, 1)):
        g.throw(d)
    # A: 121 -> T20 (61) T11 (28) -> bust attempt: S20 leaves 8? do proper checkout D14
    assert g.throw(D(20, 3)) == "ok" and g.throw(D(11, 3)) == "ok"
    assert g.throw(D(14, 2)) == "game_won" and g.winner == 0
    # bust: below zero, rest 1, finishing on a single with double out
    g = R.Game(["A", "B"], R.Options(start=301))
    g.players[0].score = g.turn_start_score = 40
    assert g.throw(D(20, 1)) == "ok" and g.players[0].score == 20
    assert g.throw(D(19, 1)) == "bust" and g.players[0].score == 40 and g.current == 1
    g = R.Game(["A"], R.Options(start=301))
    g.players[0].score = g.turn_start_score = 40
    assert g.throw(D(20, 2)) == "game_won"
    g = R.Game(["A"], R.Options(start=301))
    g.players[0].score = g.turn_start_score = 20
    assert g.throw(D(20, 1)) == "bust"
    g = R.Game(["A"], R.Options(start=301, out_rule="straight"))
    g.players[0].score = g.turn_start_score = 20
    assert g.throw(D(20, 1)) == "game_won"
    g = R.Game(["A"], R.Options(start=301, out_rule="master"))
    g.players[0].score = g.turn_start_score = 60
    assert g.throw(D(20, 3)) == "game_won"
    g = R.Game(["A"], R.Options(start=301, out_rule="master"))
    g.players[0].score = g.turn_start_score = 3
    assert g.throw(D(2, 1)) == "bust"                    # rest 1 impossible
    g = R.Game(["A"], R.Options(start=301))
    g.players[0].score = g.turn_start_score = 50
    assert g.throw(D(25, 2)) == "game_won"               # bull counts as double
    # double in
    g = R.Game(["A"], R.Options(start=301, in_rule="double"))
    g.throw(D(20, 3))
    assert g.players[0].score == 301
    g.throw(D(10, 2))
    assert g.players[0].score == 281
    g.throw(D(5, 1))
    assert g.players[0].score == 276
    # undo restores everything incl. bust/turn
    g = R.Game(["A", "B"], R.Options(start=301))
    g.players[0].score = g.turn_start_score = 40
    g.throw(D(20, 1))
    g.throw(D(19, 1))     # bust, turn passes
    assert g.current == 1
    assert g.undo() and g.current == 0 and g.players[0].score == 20 and len(g.turn_darts) == 1
    assert g.undo() and g.players[0].score == 40 and not g.turn_darts
    # legs: first to 2, starter rotates
    g = R.Game(["A", "B"], R.Options(start=301, out_rule="straight", legs=2))
    g.players[0].score = g.turn_start_score = 20
    assert g.throw(D(20, 1)) == "leg_won" and g.players[0].legs == 1 and g.current == 1 and g.players[0].score == 301
    # average
    g = R.Game(["A"], R.Options(start=501))
    for d in (D(20, 3), D(20, 1), D(20, 1)):
        g.throw(d)
    assert abs(g.players[0].average - 100) < 1e-9
    return 20


def checkouts():
    co = lambda n, k=3, o="double": [d.label for d in (R.checkout(n, k, o) or [])]
    assert co(170) == ["T20", "T20", "Bull"]
    assert co(40) == ["D20"]
    assert co(32) == ["D16"]
    assert co(50, 1) == ["Bull"]
    assert R.checkout(169, 3) is None and R.checkout(171, 3) is None
    assert R.checkout(1, 3) is None
    assert co(20, 1, "straight") == ["20"] or co(20, 1, "straight") == ["D10"]
    assert len(R.checkout(100, 2)) == 2
    for n in range(2, 171):
        c = R.checkout(n, 3)
        if c:
            assert sum(d.points for d in c) == n and c[-1].is_double, (n, c)
    impossible = [n for n in range(2, 171) if R.checkout(n, 3) is None]
    assert impossible == [159, 162, 163, 165, 166, 168, 169], impossible
    return 5


def cricket():
    g = R.Game(["A", "B"], R.Options(mode="cricket"))
    g.throw(D(20, 3)); g.throw(D(20, 3)); g.throw(D(20, 1))
    assert g.players[0].marks[20] == 3 and g.players[0].score == 80
    g.throw(D(20, 3))
    assert g.players[1].marks[20] == 3 and g.players[1].score == 0
    g.throw(D(19, 1)); g.throw(D(25, 2))
    assert g.players[1].marks[25] == 2
    g = R.Game(["A"], R.Options(mode="cricket"))
    seq = [D(n, 3) for n in (20, 19, 18, 17, 16, 15)] + [D(25, 2), D(25, 1)]
    ev = [g.throw(d) for d in seq]
    assert ev[-1] == "game_won", ev
    return 3


def clock():
    g = R.Game(["A"], R.Options(mode="clock"))
    for n in range(1, 21):
        g.throw(D(n, 1))
    assert g.players[0].target == 21
    assert g.throw(D(25, 1)) == "game_won"
    g = R.Game(["A"], R.Options(mode="clock", clock_skip=True))
    g.throw(D(1, 3))
    assert g.players[0].target == 4
    return 2


def highscore():
    g = R.Game(["A", "B"], R.Options(mode="highscore", rounds=2))
    ev = None
    for _ in range(2):
        for _ in range(3):
            ev = g.throw(D(20, 1))
        for _ in range(3):
            ev = g.throw(D(19, 1))
    assert ev == "game_won" and g.winner == 0 and g.players[0].score == 120
    return 1


def hints():
    g = R.Game(["A"], R.Options(start=501))
    g.players[0].score = 121
    assert g.hint().startswith("Kvar 121: ")
    g.players[0].score = 169
    assert "ingen utgång" in g.hint()
    g.players[0].score = 4
    assert g.hint_target() == D(2, 2)                      # going out on double 2 -> D2 is lit
    g.players[0].score = 121
    assert g.hint_target() == R.checkout(121, 3)[0]
    g.opts.hints = False
    assert g.hint_target() is None
    c = R.Game(["A"], R.Options(mode="clock"))
    assert c.hint_target() == D(1, 1)
    return 6


if __name__ == "__main__":
    n = geometry() + x01() + checkouts() + cricket() + clock() + highscore() + hints()
    print(f"dart_rules_selftest: {n} checks passed")
