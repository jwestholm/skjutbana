"""SHADOW only: may one extra evidence rescue a borderline dense OBJECT candidate? (2026-11-26)

Offline screen (evaluation_runs/sprof1_validation_20261126/screen.py): the live rule abstains on weak hole-like
candidates (8 <= s < 11).  Three per-peak features, thresholds chosen on synthetic VAL only, rescued such candidates
with 0 wrong / 0 false on TEST, aug_heldout and the real sets (real 56 -> 58/59/58).  29 features were screened
against the same TEST, so this needs independent physical evidence: this module logs what each rescue WOULD award.
It never changes the gameplay decision.  Same features (dense_peak_model.feature_tiles) and same rule as offline.
Disable with SKJUTBANA_RESCUE_SHADOW=0.

2026-12-04: `weak_core` CANDIDATE SCREEN (CO2 steel BB): the rank-1 dark peak is strong and isolated but its core
is below the live gate (real CO2 holes 0.03-0.08 on 18 Nov).  Exploratory: thresholds were picked on null windows
after the positives had been inspected (evaluation_runs/co2_weak_20261204: 0 of 438 nulls pass s >= 19 / ratio >= 1.3
/ core >= 0.03 with the light floor, thin margins, 180 grid settings on the same nulls; +3 of 9 missed real CO2
singles; REAL75 +1).  weak_core_screen() runs independently of the base rule; the live hook adds the PRE light level
and every PRE x POST pair's core for the screened peak.  Logged, never decides.  Needs an independently labelled
CO2 session before any gameplay use.
"""
from __future__ import annotations

import os

from src.engine.camera.dense_peak_model import FEATURES

# feature -> (sign, threshold); sign +1 means value >= threshold, -1 means value <= threshold
RESCUES = {
    "post_tstd": (1, 1.392),
    "s_over_tile_median": (1, 1.495),
    "ratio_next": (1, 1.373),
}
_IX = {f: FEATURES.index(f) for f in ("s", "core", "bipolar", *RESCUES)}
WEAK_CORE_CONTRACT = "weak_core_screen_v1_rank1_s19_r1.3_core0.03"


def _envf(name, default):
    try:
        v = float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return float(default)
    return v if v == v and abs(v) != float("inf") else float(default)


def weak_core_config() -> dict:
    """Resolved once per call site (never read inside the screen)."""
    return dict(min_s=_envf("SKJUTBANA_WEAK_CORE_S", 19.0), min_ratio=_envf("SKJUTBANA_WEAK_CORE_RATIO", 1.3),
                min_core=_envf("SKJUTBANA_WEAK_CORE_MIN", 0.03), max_core=0.75, max_bip=1.8, min_level=35.0,
                contract=WEAK_CORE_CONTRACT)


def weak_core_screen(cands, config):
    """Rank-1 dark candidate if strong + isolated with a weak but non-zero hole-like core, else None.  Independent of
    the base rule (the live path may abstain for reasons the feature-only base rule does not see)."""
    dark = sorted(cands, key=lambda c: -c["s"])
    if not dark:
        return None
    t = dark[0]
    s2 = dark[1]["s"] if len(dark) > 1 else 0.0
    ratio = t["s"] / s2 if s2 > 0 else 99.0          # finite for the JSON log line
    if (t["s"] >= config["min_s"] and ratio >= config["min_ratio"]
            and config["min_core"] <= t["core"] <= config["max_core"] and t["bipolar"] <= config["max_bip"]):
        return dict(t, ratio=ratio)
    return None


def enabled() -> bool:
    return os.environ.get("SKJUTBANA_RESCUE_SHADOW", "1") != "0"


def _holey(c, core_min):
    return c["core"] >= core_min and (c["core"] >= 0.4 or c["bipolar"] <= 1.8)


def decide(cands, *, core_min=0.10, min_s=11.0, ratio=1.15, weak_s=8.0,
           iso_s=18.0, iso_ratio=1.5, iso_core=0.06):
    """cands: dicts with s, core, bipolar and the RESCUES features (dark candidates of all region tiles).
    Returns (base_pick, weak_pick, {feature: rescued_pick or None}).  base_pick is the frozen rule on these tiles;
    a rescue is only considered when the base rule abstains."""
    dark = sorted(cands, key=lambda c: -c["s"])
    holey = [c for c in dark if _holey(c, core_min)]
    if holey:
        s2 = holey[1]["s"] if len(holey) > 1 else 0.0
        if holey[0]["s"] >= min_s and (s2 <= 0 or holey[0]["s"] / s2 >= ratio):
            return holey[0], None, {f: None for f in RESCUES}
    if dark:
        s2 = dark[1]["s"] if len(dark) > 1 else 0.0
        if dark[0]["s"] >= iso_s and (s2 <= 0 or dark[0]["s"] / s2 >= iso_ratio) and dark[0]["core"] >= iso_core:
            return dark[0], None, {f: None for f in RESCUES}
    weak = None
    if holey:
        s2 = holey[1]["s"] if len(holey) > 1 else 0.0
        if weak_s <= holey[0]["s"] < min_s and (s2 <= 0 or holey[0]["s"] / s2 >= ratio):
            weak = holey[0]
    rescued = {}
    for f, (sign, thr) in RESCUES.items():
        rescued[f] = weak if weak is not None and sign * weak[f] >= sign * thr else None
    return None, weak, rescued


def candidates_from_rows(rows):
    """feature_tiles rows -> candidate dicts (camera xy + the features decide() needs)."""
    out = []
    for cx, cy, s, f in rows:
        d = {k: float(f[i]) for k, i in _IX.items()}
        d.update(cx=float(cx), cy=float(cy))
        out.append(d)
    return out
