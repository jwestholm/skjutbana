"""SHADOW only: may one extra evidence rescue a borderline dense OBJECT candidate? (2026-11-26)

Offline screen (evaluation_runs/sprof1_validation_20261126/screen.py): the live rule abstains on weak hole-like
candidates (8 <= s < 11).  Three per-peak features, thresholds chosen on synthetic VAL only, rescued such candidates
with 0 wrong / 0 false on TEST, aug_heldout and the real sets (real 56 -> 58/59/58).  29 features were screened
against the same TEST, so this needs independent physical evidence: this module logs what each rescue WOULD award.
It never changes the gameplay decision.  Same features (dense_peak_model.feature_tiles) and same rule as offline.
Disable with SKJUTBANA_RESCUE_SHADOW=0.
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
