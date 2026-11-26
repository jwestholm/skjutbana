"""Dart rules: pure Python, no pygame.  Board classification (mm), game modes, checkout hints.

All geometry is in millimetres relative to the board centre, +x right, +y DOWN (screen convention).
Score is decided by the hole CENTRE.  `classify()` also reports the distance to the nearest field boundary so the
game can refuse to score a hole whose position uncertainty crosses a wire (never guess).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

# WDF regulation board (mm, radius from centre)
BULL_R_MM = 6.35
OUTER_BULL_R_MM = 15.9
TREBLE_IN_MM = 99.0
TREBLE_OUT_MM = 107.0
DOUBLE_IN_MM = 162.0
DOUBLE_OUT_MM = 170.0
BOARD_R_MM = 225.5
SECTORS = (20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5)   # clockwise from top
RADII = (BULL_R_MM, OUTER_BULL_R_MM, TREBLE_IN_MM, TREBLE_OUT_MM, DOUBLE_IN_MM, DOUBLE_OUT_MM)


@dataclass(frozen=True)
class Dart:
    """One scored dart.  mult 0 = miss, 1/2/3 = single/double/treble; number 25 = bull (mult 1 outer, 2 inner)."""
    number: int
    mult: int

    @property
    def points(self) -> int:
        return self.number * self.mult

    @property
    def is_double(self) -> bool:
        return self.mult == 2

    @property
    def label(self) -> str:
        if self.mult == 0:
            return "Miss"
        if self.number == 25:
            return "Bull" if self.mult == 2 else "25"
        return {1: "", 2: "D", 3: "T"}[self.mult] + str(self.number)


MISS = Dart(0, 0)


@dataclass(frozen=True)
class Classification:
    dart: Dart
    r_mm: float
    angle_deg: float          # clockwise from top
    margin_mm: float          # distance from the hole centre to the nearest boundary of its field


def classify(x_mm: float, y_mm: float) -> Classification:
    r = math.hypot(x_mm, y_mm)
    ang = math.degrees(math.atan2(x_mm, -y_mm)) % 360.0          # 0 = up, clockwise
    radial = min(abs(r - b) for b in RADII)
    if r <= OUTER_BULL_R_MM:
        dart = Dart(25, 2 if r <= BULL_R_MM else 1)
        return Classification(dart, r, ang, radial)
    if r > DOUBLE_OUT_MM:
        return Classification(MISS, r, ang, r - DOUBLE_OUT_MM)
    idx = int(((ang + 9.0) % 360.0) // 18.0)
    number = SECTORS[idx]
    # angular distance to the nearest wire, converted to mm at this radius
    off = (ang + 9.0) % 18.0
    ang_margin = math.radians(min(off, 18.0 - off)) * r
    if r <= TREBLE_IN_MM:
        mult = 1
    elif r <= TREBLE_OUT_MM:
        mult = 3
    elif r <= DOUBLE_IN_MM:
        mult = 1
    else:
        mult = 2
    return Classification(Dart(number, mult), r, ang, min(radial, ang_margin))


def ambiguous(x_mm: float, y_mm: float, uncertainty_mm: float) -> bool:
    """True when a disc of `uncertainty_mm` around the hole centre touches another field (incl. miss)."""
    return classify(x_mm, y_mm).margin_mm < uncertainty_mm


def field_center_mm(d: Dart) -> tuple[float, float]:
    """Centre of a field in board mm (+y down); bull/25/miss -> the board centre."""
    if d.number == 25 or d.mult == 0:
        return (0.0, 0.0)
    r = {1: (OUTER_BULL_R_MM + TREBLE_IN_MM) / 2 if d.mult == 1 else 0, 2: (DOUBLE_IN_MM + DOUBLE_OUT_MM) / 2,
         3: (TREBLE_IN_MM + TREBLE_OUT_MM) / 2}[d.mult]
    a = math.radians(SECTORS.index(d.number) * 18.0)
    return (r * math.sin(a), -r * math.cos(a))


def all_darts() -> list[Dart]:
    out = [Dart(n, m) for n in range(1, 21) for m in (1, 2, 3)]
    return out + [Dart(25, 1), Dart(25, 2)]


# ----------------------------------------------------------------------------------------------- checkouts
_PREF_DOUBLES = [20, 16, 8, 18, 12, 10, 4, 6, 14, 2, 19, 17, 15, 13, 11, 9, 7, 5, 3, 1]


def _finisher_ok(d: Dart, out_rule: str) -> bool:
    if out_rule == "straight":
        return d.mult > 0
    if out_rule == "double":
        return d.is_double
    return d.mult in (2, 3)          # master out


def _dart_cost(d: Dart) -> float:
    """Lower is easier/nicer.  Prefer big singles/trebles to set up, avoid bull, prefer favourite doubles."""
    if d.number == 25:
        return 3.0 if d.mult == 2 else 2.0
    if d.mult == 3:
        return 1.0 + (0 if d.number in (20, 19, 18) else 0.3)
    if d.mult == 2:
        return 1.2 + 0.05 * _PREF_DOUBLES.index(d.number)
    return 0.5 + (0 if d.number >= 10 else 0.2)


def checkout(remaining: int, darts_left: int = 3, out_rule: str = "double") -> list[Dart] | None:
    """Best finish for `remaining` with at most `darts_left` darts, or None if impossible."""
    if remaining <= 0 or darts_left <= 0:
        return None
    scoring = [d for d in all_darts()]
    finishers = [d for d in scoring if _finisher_ok(d, out_rule)]
    best, best_cost = None, 1e9
    for n in range(1, darts_left + 1):
        if n == 1:
            for f in finishers:
                if f.points == remaining:
                    c = _dart_cost(f)
                    if c < best_cost:
                        best, best_cost = [f], c
        elif n == 2:
            for a in scoring:
                for f in finishers:
                    if a.points + f.points == remaining:
                        c = 10 + _dart_cost(a) + _dart_cost(f)
                        if c < best_cost:
                            best, best_cost = [a, f], c
        else:
            by_pts: dict[int, list[Dart]] = {}
            for f in finishers:
                by_pts.setdefault(f.points, []).append(f)
            for a in scoring:
                for b in scoring:
                    rest = remaining - a.points - b.points
                    for f in by_pts.get(rest, ()):
                        c = 20 + _dart_cost(a) + _dart_cost(b) + _dart_cost(f) + (0.01 if b.points > a.points else 0)
                        if c < best_cost:
                            best, best_cost = [a, b, f], c
        if best is not None:
            return best          # fewest darts first
    return None


def setup_hint(remaining: int, darts_left: int, out_rule: str) -> list[Dart]:
    """No finish possible this turn: suggest the scoring target (leave a nice double when it matters)."""
    if out_rule == "straight":
        return [Dart(20, 3)]
    for d in (Dart(20, 3), Dart(19, 3), Dart(20, 1), Dart(19, 1), Dart(18, 1), Dart(16, 1)):
        left = remaining - d.points
        if left > 0 and checkout(left, 3, out_rule) is not None and left <= 170:
            return [d]
    return [Dart(20, 3)]


# ----------------------------------------------------------------------------------------------- games
@dataclass
class Player:
    name: str
    score: int = 0
    legs: int = 0
    darts_thrown: int = 0
    points_scored: int = 0
    marks: dict = field(default_factory=dict)       # cricket
    target: int = 1                                  # around the clock
    opened: bool = True                              # double-in
    history: list = field(default_factory=list)      # list of turns (list[str])

    @property
    def average(self) -> float:
        """3-dart average."""
        return 3.0 * self.points_scored / self.darts_thrown if self.darts_thrown else 0.0


@dataclass
class Options:
    mode: str = "x01"            # x01 | cricket | clock | highscore
    start: int = 501             # x01: 301 / 501 / 701
    in_rule: str = "straight"    # straight | double
    out_rule: str = "double"     # straight | double | master
    legs: int = 1                # first to N legs
    rounds: int = 7              # highscore rounds
    clock_skip: bool = False     # around the clock: double/treble advance 2/3
    hints: bool = True


CRICKET_NUMBERS = (20, 19, 18, 17, 16, 15, 25)


class Game:
    """Turn-based state machine.  Feed darts with throw(); undo() reverts the last dart (operator correction)."""

    def __init__(self, names: list[str], opts: Options):
        assert 1 <= len(names) <= 6
        self.opts = opts
        self.players = [Player(n) for n in names]
        self.leg_starter = 0
        self._snapshots: list = []
        self.winner: int | None = None
        self.leg_winner: int | None = None
        self.message = ""
        self._new_leg()

    # --- state -------------------------------------------------------------------------------------
    def _new_leg(self):
        for p in self.players:
            p.score = self.opts.start if self.opts.mode == "x01" else 0
            p.marks = {n: 0 for n in CRICKET_NUMBERS}
            p.target = 1
            p.opened = self.opts.in_rule != "double"
            p.history = []
        self.current = self.leg_starter
        self.round = 1
        self.turn_darts: list[Dart] = []
        self.turn_start_score = self.players[self.current].score
        self.leg_winner = None

    def _snapshot(self):
        import copy
        return copy.deepcopy({k: v for k, v in self.__dict__.items() if k != "_snapshots"})

    @property
    def player(self) -> Player:
        return self.players[self.current]

    @property
    def darts_left(self) -> int:
        return 3 - len(self.turn_darts)

    @property
    def finished(self) -> bool:
        return self.winner is not None

    # --- input -------------------------------------------------------------------------------------
    def throw(self, dart: Dart) -> str:
        """Apply one dart.  Returns an event: 'ok', 'bust', 'turn_over', 'leg_won', 'game_won'."""
        if self.finished:
            return "game_won"
        self._snapshots.append(self._snapshot())
        p = self.player
        self.turn_darts.append(dart)
        p.darts_thrown += 1
        ev = {"x01": self._x01, "cricket": self._cricket, "clock": self._clock,
              "highscore": self._highscore}[self.opts.mode](p, dart)
        if ev in ("bust", "leg_won"):
            return self._end_turn(ev)
        if self.darts_left == 0:
            return self._end_turn("turn_over")
        return ev

    def undo(self) -> bool:
        if not self._snapshots:
            return False
        state = self._snapshots.pop()
        snaps = self._snapshots
        self.__dict__.update(state)
        self._snapshots = snaps
        return True

    def _end_turn(self, ev: str) -> str:
        p = self.player
        p.history.append([d.label for d in self.turn_darts] + (["BUST"] if ev == "bust" else []))
        if ev == "leg_won":
            p.legs += 1
            self.leg_winner = self.current
            if p.legs >= self.opts.legs:
                self.winner = self.current
                return "game_won"
            self.leg_starter = (self.leg_starter + 1) % len(self.players)
            self._new_leg()
            return "leg_won"
        if self.opts.mode == "highscore" and self.current == len(self.players) - 1 and self.round >= self.opts.rounds:
            best = max(range(len(self.players)), key=lambda i: self.players[i].score)
            self.players[best].legs += 1
            self.winner = best
            return "game_won"
        self.current = (self.current + 1) % len(self.players)
        if self.current == self.leg_starter:
            self.round += 1
        self.turn_darts = []
        self.turn_start_score = self.player.score
        return ev

    # --- modes -------------------------------------------------------------------------------------
    def _x01(self, p: Player, d: Dart) -> str:
        if not p.opened:
            if d.is_double:
                p.opened = True
            else:
                return "ok"
        new = p.score - d.points
        out = self.opts.out_rule
        min_left = 0 if out == "straight" else 2
        if new < 0 or (0 < new < min_left):
            p.points_scored -= self.turn_start_score - p.score     # turn's points do not count
            p.score = self.turn_start_score
            return "bust"
        if new == 0:
            if not _finisher_ok(d, out):
                p.points_scored -= self.turn_start_score - p.score
                p.score = self.turn_start_score
                return "bust"
            p.points_scored += d.points
            p.score = 0
            return "leg_won"
        p.points_scored += d.points
        p.score = new
        return "ok"

    def _cricket(self, p: Player, d: Dart) -> str:
        if d.number not in CRICKET_NUMBERS or d.mult == 0:
            return "ok"
        hits = d.mult
        have = p.marks[d.number]
        close = min(hits, 3 - have)
        p.marks[d.number] = have + close
        extra = hits - close
        if extra:
            others_open = any(o.marks[d.number] < 3 for o in self.players if o is not p)
            if others_open:
                p.score += extra * d.number
                p.points_scored += extra * d.number
        if all(v >= 3 for v in p.marks.values()) and all(p.score >= o.score for o in self.players):
            return "leg_won"
        return "ok"

    def _clock(self, p: Player, d: Dart) -> str:
        want = p.target
        hit = (d.number == want and d.mult > 0) if want <= 20 else (d.number == 25 and d.mult > 0)
        if hit:
            step = d.mult if (self.opts.clock_skip and want <= 20) else 1
            p.target = want + step
            if p.target > 20 and want <= 20:
                p.target = 21           # 21 = bull
            elif want > 20:
                p.target = 22
            p.score = min(p.target - 1, 21)
            if p.target >= 22:
                return "leg_won"
        return "ok"

    def _highscore(self, p: Player, d: Dart) -> str:
        p.score += d.points
        p.points_scored += d.points
        return "ok"

    # --- hints -------------------------------------------------------------------------------------
    def hint_target(self) -> Dart | None:
        """The field to aim at with the next dart (softly lit on the board when hints are on), or None."""
        if not self.opts.hints or self.finished:
            return None
        p = self.player
        if self.opts.mode == "x01":
            if not p.opened:
                return Dart(20, 2)
            co = checkout(p.score, self.darts_left, self.opts.out_rule)
            if co:
                return co[0]
            if p.score <= 170 and self.opts.out_rule != "straight":
                return setup_hint(p.score, self.darts_left, self.opts.out_rule)[0]
            return Dart(20, 3)
        if self.opts.mode == "cricket":
            for n in CRICKET_NUMBERS:
                if p.marks[n] < 3:
                    return Dart(n, 3) if n != 25 else Dart(25, 2)
            for n in CRICKET_NUMBERS:
                if any(o.marks[n] < 3 for o in self.players if o is not p):
                    return Dart(n, 3) if n != 25 else Dart(25, 2)
            return None
        if self.opts.mode == "clock":
            return Dart(25, 1) if p.target > 20 else Dart(p.target, 1)
        return Dart(20, 3)

    def hint(self) -> str:
        if not self.opts.hints or self.finished:
            return ""
        p = self.player
        if self.opts.mode == "x01":
            if not p.opened:
                return "Öppna med en dubbel"
            co = checkout(p.score, self.darts_left, self.opts.out_rule)
            if co:
                return f"Kvar {p.score}: " + " · ".join(d.label for d in co)
            if p.score <= 170 and self.opts.out_rule != "straight":
                return f"Kvar {p.score}: ingen utgång med {self.darts_left} pil{'ar' if self.darts_left > 1 else ''} – sikta " + setup_hint(p.score, self.darts_left, self.opts.out_rule)[0].label
            return f"Kvar {p.score}: sikta T20"
        if self.opts.mode == "cricket":
            for n in CRICKET_NUMBERS:
                if p.marks[n] < 3:
                    name = "Bull" if n == 25 else str(n)
                    return f"Stäng {name} (behöver {3 - p.marks[n]})"
            leader = max(o.score for o in self.players)
            for n in CRICKET_NUMBERS:
                if any(o.marks[n] < 3 for o in self.players if o is not p):
                    return f"Ta poäng på {'Bull' if n == 25 else n} (ledning: {p.score - leader:+d})"
            return ""
        if self.opts.mode == "clock":
            return "Nästa: " + ("Bull" if p.target > 20 else str(p.target))
        return f"Runda {self.round}/{self.opts.rounds} · sikta T20"
