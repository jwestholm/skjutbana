"""Per-game detector needs (engine mechanic): a game declares what it needs, the engine runs nothing else.

Jimmy 2026-12-03: "jag vill inte ha saker som körs som inte behövs ... det ska ju spelen tala om". Measured the
same evening (evaluation_runs/pang_stall_20261203): unused detectors stall the main loop and invalidate scans.

A game (or scene) declares, next to the existing ``hit_precision`` (accuracy level, see precision_flash.py) and
``illum_assist`` / ``illum_*`` (scanning):

    detectors = {"legacy": False, "shadows": False}

``legacy``   the generic camera hit path: full-frame grey conversion of every frame, candidate detection and
             tracks, the async CV worker and the legacy PRE snapshot.  Shot bookkeeping always runs (audio
             events and shot ids): the object path takes its shot ids and frozen regions from it.
``shadows``  SHADOW-only research models: AI shadow worker, dense peak model and rescue shadow.

A missing attribute or key means True: games that declare nothing behave exactly as before.
``SKJUTBANA_DETECTORS="legacy=1,shadows=0"`` overrides per key (measurements/diagnosis).
"""
from __future__ import annotations

import json
import os

KEYS = ("legacy", "shadows")
_declared: dict = {}
_pair_s: float = 0.0
MAX_PAIR_S = 0.6


def _game_attr(scene, name):
    seen = set()
    obj = scene
    for _ in range(4):                       # OverlayScene -> GameScene -> game object
        if obj is None or id(obj) in seen:
            break
        seen.add(id(obj))
        if hasattr(type(obj), name) or name in getattr(obj, "__dict__", {}):
            return getattr(obj, name, None)
        obj = getattr(obj, "inner", None) or getattr(obj, "game", None)
    return None


def pair_s() -> float:
    """Audio peaks within this many seconds after a shot belong to the same shot (echo/impact report), declared by
    the game as `shot_pair_s` (one shot at a time: ~0.45; rapid-fire games keep the engine default 0.15 so a real
    double stays two shots). Measured 2026-12-03 (games_verify_20261203): an echo 0.25 s after the shot made every
    game except PANG abstain on every shot; real sessions have 42 close-peak gaps of 0.15-0.45 s in 15 logs."""
    return _pair_s


def _declaration(scene) -> dict:
    seen = set()
    obj = scene
    for _ in range(4):                       # OverlayScene -> GameScene -> game object
        if obj is None or id(obj) in seen:
            break
        seen.add(id(obj))
        value = getattr(obj, "detectors", None)
        if isinstance(value, dict):
            return {k: bool(value[k]) for k in KEYS if k in value}
        obj = getattr(obj, "inner", None) or getattr(obj, "game", None)
    return {}


_logged = None


def set_scene(scene) -> None:
    """Called by the main loop for the active scene (cheap). Logs the resolved detectors when they change."""
    global _declared, _logged, _pair_s
    try:
        _declared = _declaration(scene)
    except Exception:
        _declared = {}
    try:
        value = float(_game_attr(scene, "shot_pair_s") or 0.0)
        _pair_s = max(0.0, min(MAX_PAIR_S, value))
    except Exception:
        _pair_s = 0.0
    state = dict(snapshot(), shot_pair_s=_pair_s)
    if state != _logged:
        _logged = state
        print("[DETECTORS] " + json.dumps(dict(state, scene=type(scene).__name__ if scene is not None else None,
                                                override=os.environ.get("SKJUTBANA_DETECTORS") or None)), flush=True)


def _override() -> dict:
    out = {}
    for part in os.environ.get("SKJUTBANA_DETECTORS", "").split(","):
        if "=" in part:
            key, value = part.split("=", 1)
            key = key.strip()
            if key in KEYS:
                out[key] = value.strip().lower() in ("1", "on", "true", "yes")
    return out


def enabled(key: str) -> bool:
    override = _override()
    if key in override:
        return override[key]
    return _declared.get(key, True)


def snapshot() -> dict:
    return {k: enabled(k) for k in KEYS}
