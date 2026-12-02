"""Skyttegraven live hole finder (auto-detect plan step 3, 2026-11-29): the NEW hole under the player's muzzle flash.

During the shot freeze the 3D picture stands still and a transparent muzzle light covers the screen, so every camera
change between the frames before the shot (PRE) and the lit frozen frames comes from that light.  Per pixel

    q = (lit - pre) / (Lfull - pre)

is the share of the possible brightening the pixel got: paper ~1 whether the scene was dark or bright there (alpha
blending brightens bright pixels less, so plain lit-pre makes sky/rim look like holes), a hole ~0. The strongest
small q-dip inside the game area must also have new change against the reference. Old-hole distance is diagnostic.
Measured offline 2026-11-29 on synthetic holes: 12/13 found, median ~3.6 game px
(/data/skjutbana/evaluation_runs/trench_flash_20261129).  Camera XY -> game XY through the live calibration.
"""
from __future__ import annotations

import math
import os
import time

import numpy as np

PRE_WINDOW = (-0.25, -0.03)          # s relative to the shot (camera read time)
LIT_WINDOW = (0.15, 1.10)            # covers the freeze + muzzle light as the camera sees it (~+0.27 s latency)
READY_AFTER_S = LIT_WINDOW[1] + 0.10
SCAN_S = float(os.environ.get("SKYTTEGRAV_SCAN_S", "1.5"))         # must match hud_overlay.SCAN_S
REF_LIT_WINDOW = (0.15, SCAN_S + 0.45)                             # reference = top->bottom scan
REF_READY_AFTER_S = REF_LIT_WINDOW[1] + 0.10
MIN_SCORE = float(os.environ.get("SKYTTEGRAV_DETECT_MIN_SCORE", "20"))
MIN_LIT_DIP = float(os.environ.get("SKYTTEGRAV_DETECT_MIN_LIT_DIP", "12"))  # camera levels (true holes 21-27, 2026-11-29)
# Experiment 2026-11-29 (real shots): inside the enemy area the false scene-edge holes are gone, and real hits on
# the enemy scored 13-17. Opt-in lower score floor for candidates inside the targets (default off = MIN_SCORE).
TARGET_MIN_SCORE = float(os.environ.get("SKYTTEGRAV_TARGET_MIN_SCORE", "0") or 0)
TARGET_MARGIN_PX = float(os.environ.get("SKYTTEGRAV_TARGET_MARGIN_PX", "25"))   # game px around enemy parts
COMPACT_WEAK_ENABLED = os.environ.get('SKYTTEGRAV_DETECT_COMPACT_WEAK', '') == '1'
LENIENT_CHANGE_ENABLED = os.environ.get('SKYTTEGRAV_LENIENT_CHANGE', '') == '1'
LENIENT_MIN_CHANGE_DN = 12.0         # independent lower bound; never softened by normal detector tuning
WEAK_SCORE_FLOOR = 12.0              # experimental, default OFF; requires an actual reference
WEAK_COMPONENT_MAX_AREA = 64         # camera px at this 4K rig; not a universal pellet-size model
MAX_PRE_BRIGHT = 8.0                 # camera levels: a bright dot BEFORE the shot is a scene light, not a hole
OLD_HOLE_PX = 8.0                    # diagnostic proximity only; never a veto
STATUS_BAND_Y = 45.0                 # game px: the 3D status card (drawn over the flash) sits above this
EDGE_PX = 10.0
GRID = 48                            # camera px step for the game-area mask (mapping costs ~1 ms/point)


def brightest_two_mean(images):
    """Exact top-two mean for uint8 images, without a float32 frame stack/sort."""
    top = np.maximum(images[0], images[1])
    second = np.minimum(images[0], images[1])
    for image in images[2:]:
        np.maximum(second, np.minimum(top, image), out=second)
        np.maximum(top, image, out=top)
    return (top.astype(np.float32) + second.astype(np.float32)) * 0.5


def compact_weak_evidence(novelty, cx, cy, score):
    """Weak novelty must form a small, closed half-height component.

    Measures the unmasked reference-change map, so threshold masks/NMS cannot
    cut a scene edge into an apparently compact blob. This is experimental
    acceptance evidence, not an old-hole/target-position veto.
    """
    import cv2
    if (novelty is None or cx < 12 or cy < 12
            or cx + 13 > novelty.shape[1] or cy + 13 > novelty.shape[0]):
        return None
    patch = novelty[cy - 12:cy + 13, cx - 12:cx + 13]
    _, labels, stats, _ = cv2.connectedComponentsWithStats((patch >= score * 0.5).astype(np.uint8))
    label = labels[12, 12]
    if label == 0:
        return None
    x, y, w, h, area = map(int, stats[label])
    if area > WEAK_COMPONENT_MAX_AREA or x == 0 or y == 0 or x + w == 25 or y + h == 25:
        return None
    return dict(area_camera_px=area, bbox_patch_px=[x, y, w, h], half_height_score=round(score * 0.5, 3))


def surface_change_bounds(pre_images, lit):
    """Conservative local-contrast interval for light carry-through a in [0,1].

    Gaussian differences are linear: extrema of DoG(lit - a*PRE) occur at
    the endpoints. Include every PRE frame instead of choosing a favourable
    actor pose. This is a measured nuisance model, not proof of invariant optics.
    """
    import cv2
    def contrast(image):
        return cv2.GaussianBlur(image, (0, 0), 1.5) - cv2.GaussianBlur(image, (0, 0), 10)
    first = contrast(lit)
    low, high = first.copy(), first.copy()
    samples = [first[::16, ::16].copy()]
    for image in pre_images:
        response = contrast(lit - image.astype(np.float32))
        np.minimum(low, response, out=low)
        np.maximum(high, response, out=high)
        samples.append(response[::16, ::16].copy())
    samples = np.asarray(samples)
    noise = 1.4826 * float(np.median(np.abs(samples - np.median(samples, axis=0))))
    return dict(low=low, high=high, noise=noise)


def read_frozen_render(record, shot_mono, width, height):
    """Load a bridge-owned clean render; missing/corrupt provenance has no opinion.

    Never substitute camera images or enemy circles for the actual render.
    """
    import hashlib
    from pathlib import Path
    import cv2
    try:
        meta = record['clean_render']
        if (record.get('accepted') is not True or record['width'] != width or record['height'] != height
                or abs(float(record['shot_monotonic']) - shot_mono) > .001
                or meta['frame_monotonic'] != record['frame_monotonic']
                or meta['kind'] != 'frozen_rgb_before_hud_v1'):
            return None
        raw = Path(meta['path']).read_bytes()
        if hashlib.sha256(raw).hexdigest() != meta['sha256']:
            return None
        image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        if image is None or image.shape != (height, width, 3):
            return None
        image.flags.writeable = False
        return image
    except (OSError, KeyError, TypeError, ValueError):
        return None


class FlashHoleFinder:
    def __init__(self, width: int, height: int):
        self.width, self.height = int(width), int(height)
        self.known: list[tuple[float, float]] = []   # diagnostic context, never a spatial veto
        self._area = None                            # (x0, y0, x1, y1, mask) on the camera frame
        self._lenient_previous = None

    def reset(self):
        self.known.clear()
        self.q_ref = None
        self._area = None                            # recalibrated at game start -> rebuild the mask
        self._lenient_previous = None

    def _lenient_change(self, previous, current, targets):
        """Only an observed pixel strictly inside a frozen part may be proposed.

        Normal detection owns scoring priority. A scan reference is never used
        as a comparable flame observation. Missing render provenance abstains.
        """
        import cv2
        if previous is None or previous['box'] != current['box']:
            return dict(reason='no_comparable_shot')
        if not targets:
            return dict(reason='no_frozen_parts')
        old, new = previous['bounds'], current['bounds']
        gap = np.maximum(np.maximum(old['low'] - new['high'], new['low'] - old['high']), 0)
        threshold = max(LENIENT_MIN_CHANGE_DN, MIN_LIT_DIP, 6.0 * math.hypot(old['noise'], new['noise']))
        search = gap.copy()
        search[~(previous['valid'] & current['valid'])] = -1e9
        x0, y0, _, _ = current['box']
        # Exact RGB inequality: deliberately conservative; the DoG support must
        # be unchanged, not merely the candidate centre. No missing-mask fallback.
        renders = (previous.get('render'), current.get('render'))
        changed_render = None
        if all(isinstance(r, np.ndarray) and r.shape == (self.height, self.width, 3) for r in renders):
            changed_render = cv2.dilate(np.any(renders[0] != renders[1], axis=2).astype('u1'),
                                        np.ones((7, 7), 'u1')) > 0
        candidates = []
        for _ in range(100):
            cy, cx = np.unravel_index(int(np.argmax(search)), search.shape)
            value = float(search[cy, cx])
            if value < threshold:
                break
            search[max(0, cy - 10):cy + 11, max(0, cx - 10):cx + 11] = -1e9
            g = self._to_game(cx + x0, cy + y0)
            if not self._inside(g):
                continue
            if cx < 20 or cy < 20 or cx + 21 > gap.shape[1] or cy + 21 > gap.shape[0]:
                continue
            patch = gap[cy - 20:cy + 21, cx - 20:cx + 21]
            _, labels, stats, _ = cv2.connectedComponentsWithStats((patch >= value * 0.5).astype(np.uint8))
            label = labels[20, 20]
            if label == 0:
                continue
            x, y, w, h, area = map(int, stats[label])
            if not (4 <= area <= 256 and x > 0 and y > 0 and x + w < 41 and y + h < 41):
                continue
            proof = 'missing_render_pair'
            if changed_render is not None:
                proof = 'unchanged_render_support'
                # Cover +/-40 camera px (four sigma of the broad DoG) at
                # one-pixel spacing. Warp through the same calibrated mapper.
                for dy in range(-40, 41):
                    for dx in range(-40, 41):
                        point = self._to_game(cx + x0 + dx, cy + y0 + dy)
                        if point is None or not all(math.isfinite(v) for v in point):
                            proof = 'unmapped_render_support'
                            break
                        gx, gy = int(round(point[0])), int(round(point[1]))
                        if not (0 <= gx < self.width and 0 <= gy < self.height):
                            proof = 'unmapped_render_support'
                            break
                        if changed_render[gy, gx]:
                            proof = 'render_changed'
                            break
                    if proof != 'unchanged_render_support':
                        break
            candidates.append(dict(x=round(g[0], 1), y=round(g[1], 1), score=round(value, 2),
                                   cam=[int(cx + x0), int(cy + y0)], area_camera_px=area,
                                   inside=any(math.hypot(g[0]-tx, g[1]-ty) <= r for tx, ty, r in targets),
                                   render_evidence=proof))
        verified = [c for c in candidates if c['render_evidence'] == 'unchanged_render_support']
        inside = [c for c in verified if c['inside']]
        outside = [c for c in verified if not c['inside']]
        # Several inside proposals are not vetoes. A clearly stronger outside
        # change (2x the strongest inside) remains ambiguous. This is a fixed
        # experimental margin, not a threshold fitted to these recordings.
        accepted = bool((len(inside) == 1 and not outside) or
                        (2 <= len(inside) <= 3 and len(outside) <= 1 and
                         (not outside or max(c['score'] for c in outside) < 2 * inside[0]['score'])))
        chosen = sorted(inside, key=lambda c: (-c['score'], c['cam'])) if accepted else []
        return dict(reason='accepted' if accepted else 'unverified_render' if candidates and not verified
                    else 'ambiguous' if inside else 'no_proven_change',
                    threshold_dn=round(threshold, 3), candidates=chosen + [c for c in candidates if c not in chosen],
                    verified_inside=len(inside), verified_outside=len(outside),
                    render_pair_available=changed_render is not None)

    # ------------------------------------------------------------------ geometry
    def _to_game(self, cx, cy):
        from src.engine.input.hit_regions import camera_to_game_point
        try:
            p = camera_to_game_point(float(cx), float(cy))
        except Exception:
            return None
        return None if p is None else (float(p[0]), float(p[1]))

    def _inside(self, g):
        return (g is not None and EDGE_PX < g[0] < self.width - EDGE_PX
                and STATUS_BAND_Y < g[1] < self.height - EDGE_PX)

    def prepare(self):
        """Build the game-area mask now (call in a background thread after calibration, before the first shot)."""
        from src.engine.camera.camera_manager import camera_manager
        ring = []
        for _ in range(100):                          # camera may still be starting
            ring = camera_manager.get_ring_snapshot()
            if ring:
                break
            time.sleep(0.2)
        if ring and self._area is None:
            t0 = time.monotonic()
            self._area = self._build_area(ring[-1].frame_bgr.shape)
            print(f"[SKYTTEGRAV-DETECT] game-area mask ready in {(time.monotonic() - t0) * 1000:.0f} ms "
                  f"({'ok' if self._area is not None else 'NO CALIBRATION'})", flush=True)

    def _build_area(self, shape):
        import cv2
        h, w = shape[:2]
        ys, xs = np.mgrid[0:h:GRID, 0:w:GRID]
        ok = np.array([self._inside(self._to_game(x, y)) for x, y in zip(xs.ravel(), ys.ravel())]).reshape(xs.shape)
        if not ok.any():
            return None
        rows, cols = np.where(ok)
        y0, y1 = max(0, rows.min() * GRID - 40), min(h, (rows.max() + 1) * GRID + 40)
        x0, x1 = max(0, cols.min() * GRID - 40), min(w, (cols.max() + 1) * GRID + 40)
        full = cv2.resize(ok.astype(np.uint8), (xs.shape[1] * GRID, xs.shape[0] * GRID),
                          interpolation=cv2.INTER_NEAREST)[:h, :w]
        return x0, y0, x1, y1, full[y0:y1, x0:x1] > 0

    # ------------------------------------------------------------------ detection
    def find(self, shot_mono: float, reference: bool = False, targets=None, secondary_targets=None, render_frame=None) -> dict:
        """Run once the lit window has passed (time.monotonic() >= shot_mono + READY_AFTER_S).

        reference=True: a flash without a shot (game start, or after a shot that got no flash) - its q map, which
        contains every old hole on the paper, becomes the reference.  A shot's new hole is then where q dropped
        against the reference (old holes cancel), and that shot's q becomes the next reference."""
        from src.engine.camera.camera_manager import camera_manager
        return self.find_frames(camera_manager.get_ring_snapshot(), shot_mono, reference=reference, targets=targets,secondary_targets=secondary_targets,render_frame=render_frame)

    def find_frames(self, ring, shot_mono: float, reference: bool = False, targets=None,secondary_targets=None, render_frame=None) -> dict:
        """targets: [(x, y, r)] game-px circles of the enemies' hit parts in the FROZEN shot frame (Jimmy
        2026-11-29: only look for the new hole around the enemies - a hole at the horizon or in the trees is a miss
        anyway, and scene edges there produced false holes).  None = whole game area; [] = no enemy on screen."""
        """Same calculation on supplied acquired frames; no camera access (offline replay seam)."""
        import cv2
        t_start = time.monotonic()
        lit_window = REF_LIT_WINDOW if reference else LIT_WINDOW
        frames = []
        for f in ring:
            t = (f.acquisition or {}).get("read_complete_monotonic")
            if t is not None and PRE_WINDOW[0] - 0.05 <= t - shot_mono <= lit_window[1]:
                frames.append((float(t) - shot_mono, f.frame_bgr))
        pre_f = [g for t, g in frames if PRE_WINDOW[0] <= t <= PRE_WINDOW[1]]
        lit_f = [g for t, g in frames if lit_window[0] <= t <= lit_window[1]]
        info = dict(pre_frames=len(pre_f), lit_frames=len(lit_f))
        if len(pre_f) < 2 or len(lit_f) < 4:
            self._lenient_previous = None
            return dict(info, status="NO_FRAMES")
        if self._area is None:
            self._area = self._build_area(pre_f[0].shape)
        if self._area is None:
            self._lenient_previous = None
            return dict(info, status="NO_CALIBRATION")
        x0, y0, x1, y1, area = self._area
        pre = np.mean([g[y0:y1, x0:x1, 1].astype(np.float32) for g in pre_f], axis=0)
        lit = brightest_two_mean([g[y0:y1, x0:x1, 1] for g in lit_f])
        lf = cv2.dilate(cv2.GaussianBlur(lit, (0, 0), 2), np.ones((31, 31), np.uint8))
        q = (lit - pre) / np.maximum(lf - pre, 15.0)
        qs = cv2.GaussianBlur(q, (0, 0), 1.5)
        gain = cv2.GaussianBlur(lit - pre, (0, 0), 10)
        info["flash_gain"] = round(float(np.median(gain[area])), 1)
        if info["flash_gain"] < 10:                   # no muzzle light in the lit window (shot not frozen)
            self._lenient_previous = None
            return dict(info, status="NO_FLASH")
        ref, self.q_ref = getattr(self, "q_ref", None), qs
        if reference:
            self._lenient_previous = None  # reference scan and muzzle flame are different observations
            self.known.clear()
            return dict(info, status="REFERENCE", ms=round((time.monotonic() - t_start) * 1000))
        previous_change = self._lenient_previous
        current_change = None
        if LENIENT_CHANGE_ENABLED:
            current_change = dict(render=render_frame, box=(x0, y0, x1, y1), valid=area & (gain >= 10),
                bounds=surface_change_bounds([g[y0:y1, x0:x1, 1] for g in pre_f], lit))
            self._lenient_previous = current_change
        novelty = None
        dip = 100.0 * (cv2.GaussianBlur(q, (0, 0), 10) - qs)      # small dark dot in THIS flash
        if ref is not None and ref.shape == qs.shape:
            d = ref - qs                              # newly darkened since the reference: old holes cancel
            # both: a hole-like dot now AND new against the reference (a different frozen scene alone leaves
            # q differences at scene edges; an old hole alone is a dot in both flashes)
            novelty = 100.0 * (d - cv2.GaussianBlur(d, (0, 0), 10))
            dip = np.minimum(dip, novelty)
            info["against"] = "reference"
        else:
            info["against"] = "none"
        dip[~(area & (gain >= 10))] = -1e9
        # a hole is DARKER than its surroundings in the lit picture; a small bright scene light (lantern, muzzle of
        # an enemy) also has low q because it barely brightens, but it stays bright -> not a hole
        lit_dip = cv2.GaussianBlur(lit, (0, 0), 10) - cv2.GaussianBlur(lit, (0, 0), 1.5)
        dip[lit_dip < MIN_LIT_DIP] = -1e9
        pre_bright = cv2.GaussianBlur(pre, (0, 0), 1.5) - cv2.GaussianBlur(pre, (0, 0), 10)
        dip[pre_bright > MAX_PRE_BRIGHT] = -1e9
        if targets is not None:
            info["target_parts"] = len(targets)
            if not targets and not secondary_targets: # no eligible target; reference still updates
                return dict(info, status="NO_TARGET")
        cands = [];secondary=[]
        for _ in range(60 if targets is not None else 12):
            cy, cx = np.unravel_index(int(np.argmax(dip)), dip.shape)
            s = float(dip[cy, cx])
            floor = min(MIN_SCORE, WEAK_SCORE_FLOOR) if COMPACT_WEAK_ENABLED else MIN_SCORE
            if targets is not None and TARGET_MIN_SCORE > 0:
                floor = min(floor, TARGET_MIN_SCORE)
            if s < floor:
                break
            dip[max(0, cy - 14):cy + 15, max(0, cx - 14):cx + 15] = -1e9
            weak_evidence = None
            g = self._to_game(cx + x0, cy + y0)
            primary=(targets is None or any(math.hypot(g[0]-tx,g[1]-ty)<=tr+TARGET_MARGIN_PX for tx,ty,tr in targets))
            secondary_hit=bool(secondary_targets) and any(math.hypot(g[0]-tx,g[1]-ty)<=tr for tx,ty,tr in secondary_targets)
            if not primary and not secondary_hit:continue
            target_floor = primary and targets is not None and TARGET_MIN_SCORE > 0 and s >= TARGET_MIN_SCORE
            if not primary and s<MIN_SCORE and not COMPACT_WEAK_ENABLED:continue
            if s < MIN_SCORE and not target_floor:
                weak_evidence = compact_weak_evidence(novelty, cx, cy, s)
                if weak_evidence is None:
                    continue
            if not self._inside(g):
                continue
            old = any(math.hypot(g[0] - k[0], g[1] - k[1]) < OLD_HOLE_PX for k in self.known)
            (cands if primary else secondary).append(dict(x=round(g[0], 1), y=round(g[1], 1), score=round(s, 1), old=old,
                              cam=[int(cx + x0), int(cy + y0)],
                              **({'weak_compact': weak_evidence} if weak_evidence is not None else {})))
        if secondary_targets is not None:
            info['secondary_candidates']=secondary[:6]
            info['selection_scope']='enemy' if cands else 'prop' if secondary else 'none'
        # Enemy candidates retain first priority. Prop search never lowers a
        # threshold or changes the measured XY, and never promotes an enemy.
        if not cands:cands=secondary
        info["candidates"] = cands[:6]
        info["ms"] = round((time.monotonic() - t_start) * 1000)
        # The reference-difference test above supplies novelty evidence. Distance
        # to an old hole cannot reject a separately measured change beside it.
        new = cands
        if not new:
            if LENIENT_CHANGE_ENABLED:
                change = self._lenient_change(previous_change, current_change, targets)
                info['lenient'] = change
                info['ms'] = round((time.monotonic() - t_start) * 1000)
                if change['reason'] == 'accepted':
                    best = change['candidates'][0]
                    return dict(info, status='CHANGE', evidence_kind='surface_change',
                                x=best['x'], y=best['y'], score=best['score'])
            return dict(info, status="NO_HOLE")
        best = new[0]
        self.known.append((best["x"], best["y"]))
        return dict(info, status="HOLE", x=best["x"], y=best["y"], score=best["score"])
