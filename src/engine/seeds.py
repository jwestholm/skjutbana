"""Reproducible randomness for games and tools (engine mechanic, opt-in).

    from src.engine.seeds import seeded_rng
    self.rng = seeded_rng("pang")          # random.Random

Without ``SKJUTBANA_SEED`` every call returns an unseeded ``random.Random()`` (behaviour as before).  With
``SKJUTBANA_SEED=<int>`` each named stream is seeded from (seed, name), so a measurement run can replay the same
rooms, layouts and targets every time while separate streams (game, test shots, ...) stay independent.
Physics that runs on real frame time is not made deterministic by this.
"""
from __future__ import annotations

import hashlib
import os
import random


def seed_value() -> int | None:
    raw = os.environ.get("SKJUTBANA_SEED", "").strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return int.from_bytes(hashlib.sha256(raw.encode()).digest()[:8], "little")


def seeded_rng(name: str) -> random.Random:
    seed = seed_value()
    if seed is None:
        return random.Random()
    digest = hashlib.sha256(f"{seed}:{name}".encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "little"))
