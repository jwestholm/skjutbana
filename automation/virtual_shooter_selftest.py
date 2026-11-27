"""Selftest: engine virtual shooter (computer opponent scatter) and its level table.

The level averages in src/engine/virtual_shooter.py come from a simulation with the dart rules; this test re-runs a
smaller one and checks that every level still plays at its documented strength, that the levels are ordered, that the
scatter is unbiased with the given sigma, and that the same seed reproduces the same shots (audit)."""
import math
import random
import statistics as S
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "content" / "games"))
from src.engine import virtual_shooter as VS  # noqa: E402
from dart import rules as R  # noqa: E402


def play_501(sigma, seed, games=120):
    vs = VS.VirtualShooter(sigma, seed=seed)
    avgs = []
    for _ in range(games):
        g = R.Game(["A"], R.Options(start=501, out_rule="double"))
        n = 0
        while not g.finished and n < 400:
            tgt = g.aim_target() or R.Dart(20, 3)
            g.throw(R.classify(*vs.shoot(R.field_center_mm(tgt))["land"]).dart)
            n += 1
        assert g.finished, "a 501 game never ended"
        avgs.append(g.players[0].average)
    return S.median(avgs)


def main():
    n = 0
    # 1. scatter: unbiased, the given sigma, reproducible from the seed
    vs = VS.VirtualShooter(15.0, seed=7)
    pts = [vs.shoot((10.0, -5.0))["land"] for _ in range(4000)]
    mx, my = S.mean(p[0] for p in pts), S.mean(p[1] for p in pts)
    sx, sy = S.pstdev(p[0] for p in pts), S.pstdev(p[1] for p in pts)
    assert abs(mx - 10.0) < 0.8 and abs(my + 5.0) < 0.8, (mx, my)
    assert abs(sx - 15.0) < 0.8 and abs(sy - 15.0) < 0.8, (sx, sy)
    a, b = VS.VirtualShooter(20, seed=3), VS.VirtualShooter(20, seed=3)
    assert [a.shoot((0, 0))["land"] for _ in range(5)] == [b.shoot((0, 0))["land"] for _ in range(5)]
    n += 1
    # 2. every level plays at its documented 3-dart average (+-20 %), and the levels are ordered
    got = []
    for name, sigma, avg in VS.LEVELS:
        m = play_501(sigma, seed=11)
        assert abs(m - avg) <= 0.2 * avg, (name, sigma, m, avg)
        got.append(m)
    assert got == sorted(got), got
    n += 1
    # 3. "Jämn match": the sigma for a measured average is monotone and round-trips the table
    for s_, avg in VS._SIGMA_AVG:
        assert abs(VS.sigma_for_average(avg) - s_) < 1e-6
    ss = [VS.sigma_for_average(a) for a in (10, 20, 35, 50, 70, 100, 130)]
    assert ss == sorted(ss, reverse=True), ss
    n += 1
    print(f"virtual_shooter_selftest: {n} checks passed")


if __name__ == "__main__":
    main()
