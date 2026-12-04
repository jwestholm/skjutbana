"""Whole-viewport SHOT/HIT adapter (default on since 2026-11-25; SKJUTBANA_SHOT_DENSE=0 = off); existing query owner.

No ordinary-selector fallback. Camera pixels remain canonical. Projected test
holes and offline replay do not establish physical accuracy.
"""
import os
import math


def viewport_region(scene, regions, legacy, viewport):
    # Default ON since 2026-11-25 on branch claude/hitdetect-push-20261125: projected test shots on the live rig,
    # region-less games (ShootDontShoot/Range/Balloon/PhysicalCapture): generic path 7 ok / 25 far (wrong awards),
    # this adapter 13 ok / 0 far / 19 abstain.  SKJUTBANA_SHOT_DENSE=0 restores the generic one-POST path.
    if os.environ.get('SKJUTBANA_SHOT_DENSE', '1') != '1' or viewport is None or legacy:
        return None
    from src.engine.input.object_hit_v2223 import GameHitRegionV240
    inner = getattr(scene, 'inner', None) or scene
    if getattr(inner, 'game', None) is None:
        return None
    if getattr(scene, 'shot_input_mode', None) == 'SHOT_ONLY':
        return None
    from src.engine.precision_flash import resolve_policy, resolve_aggregation
    flash, level, preference = resolve_policy(scene)
    precision = str(getattr(scene, 'hit_precision', None) or '').upper()
    # A ZONE game with a ceasefire SERIES flash (Kompetensprov) still scores every shot live from an ordinary hit;
    # the series flash is a separate end-of-series measurement, so live shots may use this adapter.
    series_zone = (precision == 'ZONE' and resolve_aggregation(scene) == 'series' and preference == 'auto')
    if flash and not series_zone:
        return None
    if precision not in ('', 'NONE', 'SHOT', 'HIT', 'HIT_MISS') and not series_zone:
        return None
    _, _, w, h = viewport
    if w <= 0 or h <= 0:
        return None
    # Regions WITHOUT a physical query are search context for the generic path (game classifies the XY itself,
    # e.g. Kompetensprov's zone mask, GameObjectsTest): the dense whole-viewport search replaces that path.
    # Regions WITH a physical query (OBJECT/ZONE owners) keep their owner.
    if any(r.metadata.get('physical_query') for r in regions):
        return None
    return GameHitRegionV240('__dense_shot_viewport__', 0, 0, w, h,
        metadata={'dense_shot': True, 'physical_query': {
            'mode': 'OBJECT', 'result_semantics': 'OBJECT_HIT', 'evidence_method': 'dense'}})


def is_dense_shot(snapshot):
    return any(r.metadata.get('dense_shot') for r in getattr(snapshot, 'game_regions', ()))


def select_pre(ring, peak, previous=-math.inf):
    # Exact recorded frames; never nearest-frame substitution or a newer fallback.
    return sorted((f for f in ring if max(peak-.4, previous+.35) <= f.timestamp <= peak-.08),
                  key=lambda f: f.timestamp)[-3:]


def deliver(snapshot, scanner):
    """Called once by the registry publication boundary, including for abstentions."""
    from src.engine.input.hit_input import hit_input
    from src.engine.shot_context_v250 import annotate_hit_event_v250, ShotEmissionContextV250
    event = next((e for e in scanner.audio_events if e.shot_id == snapshot.shot_id), None)
    q = snapshot.object_query
    result = q.result
    hit = None
    if (getattr(scanner, 'enabled', False) and event is not None and event.state == 'dense_pending' and
            result['status'] == 'PHYSICAL_HIT' and not result.get('paired_follower_of')):
        hyp = result['hypotheses'][0]
        cx, cy = hyp['camera_xy']
        g = hyp['game_xy']
        vp = snapshot.viewport_xywh
        if g and all(math.isfinite(v) for v in (*g, cx, cy)) and 0 <= g[0] < vp[2] and 0 <= g[1] < vp[3]:
            candidate = hit_input._build_event_from_camera(source='camera', camera_x=cx, camera_y=cy)
            # Reject a changed mapping rather than notifying with current-scene coordinates.
            if (math.hypot(candidate.game_x-g[0], candidate.game_y-g[1]) < 1e-3 and
                    math.hypot(candidate.screen_x-vp[0]-g[0], candidate.screen_y-vp[1]-g[1]) < 1e-3):
                hit = annotate_hit_event_v250(candidate, ShotEmissionContextV250(snapshot.shot_id, snapshot.peak_ts))
    if event is not None:
        event.state = 'matched' if hit is not None else 'missed'
        event.lifecycle_state = 'COMPLETED' if hit is not None else 'EXPIRED'
    if hit is not None:
        hit_input._notify(hit)
    result['dense_shot_emitted'] = hit is not None
    if hit is None and not result.get('paired_follower_of'):
        # No unique coordinate: give games/AI the candidate array (src/engine/candidate_consensus.py) to score.
        zc = result.get('zone_candidates') or {}
        if zc.get('candidates'):
            try:
                from src.engine.events import event_bus
                event_bus.emit('physical.candidates', dict(shot_id=snapshot.shot_id, peak_ts=snapshot.peak_ts,
                               candidates=zc['candidates'], semantics='POSSIBLE_HOLES_NOT_AN_AWARD'),
                               source='DENSE_SHOT')
            except Exception:
                pass


MIN_PRE_LEVEL = float(os.environ.get('SKJUTBANA_SHOT_DENSE_MIN_PRE_LEVEL', '35'))


def consensus(peaks, tiles, *, min_core, strong_core, max_bip, min_s, min_ratio):
    """Fixed-XY support on every exact PRE/POST pair; no coordinate adjustment."""
    from src.engine.shot_dense_h15 import _core_bipolar
    if not peaks:
        return False
    top = peaks[0]
    if top['s'] < min_s or (len(peaks) > 1 and top['s'] < min_ratio*peaks[1]['s']):
        return False
    for tile in tiles:
        geom = tile['geometry']
        x, y = top['cx']-geom.crop_x0, top['cy']-geom.crop_y0
        if not (20 <= x < geom.crop_x1-geom.crop_x0-20 and 20 <= y < geom.crop_y1-geom.crop_y0-20):
            continue
        # Light floor (2026-11-25): in very dark projected content the camera is noise-limited; a projected-test
        # far award came from a dark textured spot at PRE level 26 while every correct detection was >= 44.
        import numpy as _np
        xi, yi = int(round(x)), int(round(y))
        level = float(_np.median(_np.median(_np.stack([p[yi-12:yi+13, xi-12:xi+13] for p in tile['dense_pre_frames']]), axis=0)))
        if level < MIN_PRE_LEVEL:
            return False
        for pre in tile['dense_pre_frames']:
            for post in tile['dense_post']:
                core, bipolar = _core_bipolar(pre, post, x, y)
                if core < min_core or (core < strong_core and bipolar > max_bip):
                    return False
        return True
    return False


def cancel_changed_scene(registry, scene, scanner):
    try:   # burst SHADOW acquisition follows the same scene/enable epoch (src/engine/burst_shadow.py)
        from src.engine import burst_shadow as _bs
        _bs.burst_shadow.cancel_if_stale(scene, getattr(scanner, 'enabled', False) and _bs.enabled())
    except Exception as exc:
        print(f'[BURST-SHADOW] cancel error {type(exc).__name__}: {exc}', flush=True)
    for snap in tuple(getattr(registry, '_snapshots', {}).values()):
        if getattr(snap, 'dense_shot_scene', None) is not None and (
                snap.dense_shot_scene is not scene or not getattr(scanner, 'enabled', False)):
            q = snap.object_query
            if q is not None and not q.published:
                q.hypotheses = []
                q.finish('UNCERTAIN', 'dense_shot_scene_changed_or_disabled')
