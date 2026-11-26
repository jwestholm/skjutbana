"""Candidate-set consensus: let the GAME score an array of possible hole coordinates (Jimmy 2026-11-25).

The engine sometimes cannot say which of 2-3 dark peaks is the pellet hole, yet every plausible peak may lead to the
same game outcome ("all of them are in the 5-zone").  The engine publishes the candidate array
(`physical.candidates`, also `zone_candidates` inside every `physical.object_result`); a game that wants it calls

    value, details = candidate_consensus(candidates, classify)

where `classify(game_xy)` returns the game's outcome for one coordinate (zone/score/object id/None for miss).  A value
is returned only when the strongest peak is itself a plausible pellet hole AND every plausible candidate among the
top-k classifies identically; otherwise None (abstain).  The engine never awards through this by itself; the OBJECT
opt-in (SKJUTBANA_OBJECT_ZONE_CONSENSUS=1) uses the same rule with "object id" as the outcome.

Evidence for the rule (offline, 10 real sessions, objects as outcome): +3 correct of 63 hits, 0 wrong, 0 awards on 32
verified misses (/data/skjutbana/evaluation_runs/zone_consistent_20261125_01).  Real holes have core >= 0.098.
"""
from __future__ import annotations

from typing import Any, Callable, Sequence

MIN_CORE = 0.08     # 0.06 produced wrong/false awards on synthetic VAL/TEST (2026-11-26); 0.08: none
MIN_S = 11.0
FRAC = 0.6          # a candidate is plausible if its score >= FRAC * strongest
TOP_K = 3


def hole_like(c: dict, min_core: float = MIN_CORE) -> bool:
    return (not c.get("bright")) and float(c.get("core", 0)) >= min_core and (
        float(c.get("core", 0)) >= 0.4 or float(c.get("bipolar", 9)) <= 1.8)


def candidate_consensus(candidates: Sequence[dict], classify: Callable[[Any], Any], *, min_core: float = MIN_CORE,
                        min_s: float = MIN_S, frac: float = FRAC, top_k: int = TOP_K):
    """Return (value, details).  `candidates` sorted strongest first, each with game_xy, s, core, bipolar."""
    cands = [c for c in candidates if not c.get("bright")][:top_k]
    details = dict(classified=[], reason=None)
    if not cands:
        details["reason"] = "no_candidates"
        return None, details
    c0 = cands[0]
    if not hole_like(c0, min_core) or float(c0.get("s", 0)) < min_s or c0.get("game_xy") is None:
        details["reason"] = "strongest_not_a_plausible_hole"
        return None, details
    plausible = [c for c in cands if hole_like(c, min_core) and float(c.get("s", 0)) >= max(min_s, frac * float(c0["s"]))
                 and c.get("game_xy") is not None]
    values = []
    for c in plausible:
        v = classify(tuple(c["game_xy"]))
        values.append(v)
        details["classified"].append(dict(game_xy=c["game_xy"], s=c.get("s"), core=c.get("core"), value=v))
    first = values[0]
    if first is None:
        details["reason"] = "strongest_classified_as_miss"
        return None, details
    if any(v != first for v in values[1:]):
        details["reason"] = "candidates_disagree"
        return None, details
    details["reason"] = "consensus"
    return first, details
