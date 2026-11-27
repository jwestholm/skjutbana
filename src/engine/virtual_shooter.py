"""Virtual shooter: a computer opponent that throws/shoots honestly (2026-11-27, Jimmy: "jag vill inte förlora varje
gång, men jag vill inte heller vinna pga fusk").

Engine mechanics only.  The game decides WHERE the computer aims (its rules and strategy).  This module decides
where the shot LANDS: the aim point plus a bivariate Gaussian scatter.  That is the standard skill model for darts
(Tibshirani, Price & Taylor, "A Statistician Plays Darts"): one spread parameter sigma (mm) per player.  A
computer shot never touches the camera, the projector picture or the physical detection.  It is a computed point,
logged with its aim, sigma and random draw so every computer result can be audited afterwards.

Levels are spreads in mm.  The 3-dart averages next to them were simulated 2026-11-27 with content/games/dart/rules.py
(501 double out, aiming at the game's own hint target, 300 games per level).
"""
from __future__ import annotations

import math
import random

# (name, sigma mm, simulated 3-dart average in 501 double out)
LEVELS = [("Nybörjare", 45.0, 21.8), ("Hobby", 30.0, 29.5), ("Pub", 20.0, 41.8), ("Klubb", 12.0, 68.3),
          ("Elit", 8.0, 88.4)]
# sigma -> simulated 3-dart average (same simulation, more points), used to match a human's measured average
_SIGMA_AVG = [(5.0, 115.6), (8.0, 88.4), (12.0, 68.3), (16.0, 50.1), (20.0, 41.8), (30.0, 29.5), (45.0, 21.8),
              (60.0, 15.2)]


def sigma_for_average(avg: float) -> float:
    """The spread whose simulated 3-dart average equals `avg` (log-linear interpolation, clamped 5..60 mm)."""
    pts = _SIGMA_AVG
    if avg >= pts[0][1]:
        return pts[0][0]
    if avg <= pts[-1][1]:
        return pts[-1][0]
    for (s0, a0), (s1, a1) in zip(pts, pts[1:]):
        if a1 <= avg <= a0:
            f = (math.log(a0) - math.log(avg)) / (math.log(a0) - math.log(a1))
            return s0 + f * (s1 - s0)
    return 20.0


class VirtualShooter:
    def __init__(self, sigma_mm: float, seed: int | None = None, name: str = "Datorn"):
        self.sigma_mm = float(sigma_mm)
        self.name = name
        self.seed = random.SystemRandom().randrange(1 << 30) if seed is None else int(seed)
        self.rng = random.Random(self.seed)
        self.shots = 0

    def shoot(self, aim_mm: tuple[float, float]) -> dict:
        """Where one shot aimed at `aim_mm` lands (mm, same frame as the aim)."""
        dx, dy = self.rng.gauss(0.0, self.sigma_mm), self.rng.gauss(0.0, self.sigma_mm)
        self.shots += 1
        return dict(aim=(float(aim_mm[0]), float(aim_mm[1])), land=(aim_mm[0] + dx, aim_mm[1] + dy),
                    sigma=round(self.sigma_mm, 2), n=self.shots, seed=self.seed, name=self.name)
