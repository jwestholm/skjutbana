from __future__ import annotations

"""
Skjutprylar - physically scaled two-player target game.

Default virtual distance: 20 m
Distance controls: + / - in 5 m steps (starts a fresh match).

Physical hit policy:
- OBJECT_HIT queries frozen regions and retains observed coordinates as diagnostics.
- One supported exact frozen GameObject scores; competing objects remain UNKNOWN.
- No center snapping, SHADOW fallback or synthetic HitInput event.
- CURRENT is independently logged; OBJECT is not global accuracy validation.

Target dimensions below are the explicit physical game-world dimensions used for
projection. Standard beverage-can dimensions are representative 33 cl dimensions;
the humorous objects use intentionally explicit approximate game dimensions.
"""

from dataclasses import dataclass, replace
import math
import os
import json
import numpy as np
import time
from types import SimpleNamespace

import pygame

from src.engine.game_objects import (
    HitShapeSpec,
    ObjectGeometry,
    ObjectManager,
    PenetrationMode,
    ProjectileProfile,
    WorldPlacement,
    make_breakable_object,
)
from src.engine.game_objects.props import (spawn_prop, prop_definition, PropEffects,
    prepare_prop_images, draw_prop_parts, draw_prop_debris, draw_prop_preview)
from src.engine.game_objects.physics import DebrisPhysics
from src.engine.input.hit_input import HitEvent, hit_input
from src.engine.input.hit_regions import object_hit_regions, hit_context_snapshot_for_shot
from src.engine.input.object_hit_v2223 import object_hit_registry_v2223
from src.engine.audio.audio_peak_detector import audio_peak_detector
from src.engine.events import event_bus
from src.engine.camera.object_physical_query import ObjectPhysicalQuery  # warm before PANG
from src.engine.range_projection import (
    RangeProjectionGeometry,
    cm_to_viewport_px_x,
    cm_to_viewport_px_y,
    projected_ground_anchor_y_px,
    projected_lateral_offset_px,
    projected_size_on_wall_cm,
    projected_target_height_px,
)
from src.engine.settings import load_range_projection_settings
from src.engine.seeds import seeded_rng


# ---------------------------------------------------------------------------
# Match / range
# ---------------------------------------------------------------------------

DEFAULT_DISTANCE_M = 20.0
DISTANCE_STEP_M = 5.0
MAX_DISTANCE_M = 100.0
SHOTS_PER_PLAYER = 5
PLAYERS = (1, 2)

SHELF_HEIGHT_CM = 135.0
# Table height varies per player turn so new rounds do not land in old (patched) holes on the
# physical screen.  Range is the table's leg length in cm at the target distance; the rendered
# shelf must also move at least TABLE_MIN_MOVE_TARGET_H tallest-target heights from the last turns.
TABLE_HEIGHT_RANGE_CM = (35.0, 260.0)
TABLE_MIN_MOVE_TARGET_H = 2.5
# The old fixed 135 cm table wore out (and taped over) that band of the screen: always keep away from it.
TABLE_WORN_HEIGHTS_CM = (SHELF_HEIGHT_CM,)
# The whole table also slides sideways a little per turn (metres at the target distance), never so far that a
# target leaves the screen (TABLE_SIDE_MARGIN_PX), and at least TABLE_MIN_SIDE_MOVE_TARGET_W widest-target
# widths from the recent turns when possible.
TABLE_SIDE_RANGE_M = (-0.45, 0.45)
# Edge rule (Jimmy 2026-11-22): "if the bullet breaks the line it is a hit".  The hole on the screen has the
# real projectile diameter (4.5 mm pellet / BB), so a target counts when that disc touches its shape.
# SKJUTBANA_CAN_EDGE_HITS=0 restores the centre-point test.
PROJECTILE_DIAMETER_MM = 4.5
# Background gamma for hole visibility (hole lab 2026-11-22); 1.0 = original colours.
BG_GAMMA = 0.5
TABLE_SIDE_MARGIN_PX = 40
TABLE_MIN_SIDE_MOVE_TARGET_W = 1.5
# Recent shelf positions survive restarts so a new game does not land where the last one ended.
TABLE_HISTORY_PATH = os.environ.get(
    "SKJUTBANA_CAN_TABLE_HISTORY",
    os.path.expanduser("~/.local/state/skjutbana/can_table_recent.json"))
HORIZON_Y_NORM = 0.43
HUD_HEIGHT = 132

INTRO_SECONDS = 1.55
SHOT_RESULT_SECONDS = 1.8
# Presentation profile: allow the player to follow a fall on the projected rack.
# Engine default remains Earth gravity; this game deliberately uses a softer fall.
CAN_PROP_GRAVITY = 6.5
CAN_PROP_TIME_SCALE = .85
PLAYER_RESULT_SECONDS = 2.15

PERFECT_FIVE_BONUS = 500
STREAK_BONUS_STEP = 25
MAX_STREAK_BONUS = 100

# Seven targets but only five shots: choose your priorities.
TARGET_LATERAL_OFFSETS_M = (-0.90, -0.60, -0.30, 0.0, 0.30, 0.60, 0.90)

GAME_PROJECTILE = ProjectileProfile(
    profile_id="shoot_stuff",
    damage=1.0,
    penetration_power=0.0,
    max_object_hits=1,
    tags=frozenset({"shoot_stuff_game"}),
)

# ---------------------------------------------------------------------------
# Optional stable-projection comparison; normal gameplay reacts immediately.
OBJECT_COMPARE_HOLD_VISUALS = os.environ.get("SKJUTBANA_OBJECT_COMPARE", "0") == "1"
CAN_SFX_ENABLED = os.environ.get("SKJUTBANA_CAN_SFX", "1") != "0"

# ---------------------------------------------------------------------------
# Target definitions
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class TargetSpec:
    target_id: str
    title: str
    subtitle: str
    width_cm: float
    height_cm: float
    points: int
    draw_kind: str
    primary: tuple[int, int, int]
    secondary: tuple[int, int, int]
    shape_kind: str = "rect"


TARGET_SPECS = (
    TargetSpec(
        "mini_can", "MINIBURK", "Liten men dryg",
        5.0, 8.0, 225, "can",
        (75, 153, 210), (95, 150, 200), "can",
    ),
    TargetSpec(
        "soda_can", "LÄSKBURK", "Klassikern",
        6.6, 11.5, 125, "can",
        # 2026-11-22 lighter red (was (205,74,62)/(121,31,27)): projector red is nearly black to the camera;
        # measured weakest-hole SNR 3.6 -> 13.3 (front) and 3.0 -> 8.7 (dark side) on real holes.
        (240, 120, 110), (205, 115, 100), "can",
    ),
    TargetSpec(
        "toilet_roll", "GLASFLASKA", "Krossbart glas",
        7.5, 22.0, 175, "bottle",
        (235, 229, 210), (176, 165, 146), "ellipse",
    ),
    TargetSpec(
        "gold_can", "GULDBURK", "Helt onödigt blank",
        6.6, 11.5, 300, "can",
        (245, 191, 57), (205, 160, 70), "can",
    ),
    TargetSpec(
        "rubber_duck", "NALLEBJÖRN", "Lösa armar, mjuk landning",
        16.0, 24.0, 250, "teddy",
        (250, 211, 56), (240, 170, 70), "ellipse",
    ),
    TargetSpec(
        "beans_xxl", "BÖNBURK XXL", "Stor. Inte smart.",
        10.0, 15.0, 100, "can",
        (115, 173, 87), (120, 165, 100), "can",
    ),
    TargetSpec(
        "sardines", "SARDINER", "Låg profil",
        12.5, 3.5, 275, "tin",
        (143, 177, 191), (120, 160, 175), "rect",
    ),
)


# ---------------------------------------------------------------------------
# Presentation
# ---------------------------------------------------------------------------

SKY_TOP = (53, 91, 128)
SKY_BOTTOM = (167, 191, 199)
GROUND_TOP = (89, 115, 73)
GROUND_BOTTOM = (53, 73, 48)
TEXT = (247, 246, 239)
MUTED = (202, 206, 201)
PANEL = (12, 18, 22)
# Light shadow for targets/plates near the shooting area (colour guide: no dark areas where shots land).
SHADOW_LIGHT = (150, 170, 140)
PANEL_2 = (23, 31, 36)
AMBER = (255, 190, 70)
GOOD = (105, 235, 145)
BAD = (255, 91, 82)
CYAN = (100, 220, 245)
WHITE = (255, 255, 255)
BLACK = (12, 14, 15)
WOOD = (109, 70, 42)
WOOD_LIGHT = (151, 100, 59)
WOOD_DARK = (70, 43, 29)


@dataclass
class ImpactMarker:
    x: float
    y: float
    hit: bool
    label: str
    created: float
    lifetime: float = 1.45


@dataclass
class ScorePop:
    x: float
    y: float
    text: str
    created: float
    lifetime: float = 1.25


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    radius: float
    life: float
    max_life: float
    kind: str = "spark"


def hit_sound_wave(target_id, rate):
    """Original short synthesized cues; no downloaded/copyrighted assets."""
    duration = .22 if target_id == 'rubber_duck' else .18
    t = np.arange(int(rate*duration), dtype=np.float64)/rate
    rng = np.random.default_rng(250)
    if target_id == 'rubber_duck':
        # Soft fabric/wood thud for the teddy; legacy ids remain stable for logs.
        noise=np.convolve(rng.standard_normal(len(t)),np.ones(21)/21,mode='same')
        wave=.55*noise+.45*np.sin(2*np.pi*95*t)
        envelope=np.minimum(1,t/.006)*np.exp(-24*t)
    elif target_id == 'toilet_roll':
        # Short inharmonic glass scatter, not the old paper-roll thump.
        wave=.35*rng.standard_normal(len(t))*np.exp(-35*t)
        for frequency in (1900,2710,3670,4930):wave+=.2*np.sin(2*np.pi*frequency*t)*np.exp(-30*t)
        envelope=np.minimum(1,t/.001)*np.exp(-8*t)
    else:
        frequency = dict(mini_can=1450,soda_can=950,gold_can=1250,
                         beans_xxl=420,sardines=2100).get(target_id,950)
        wave = sum(np.sin(2*np.pi*frequency*ratio*t)*np.exp(-decay*t)*gain
                   for ratio,decay,gain in ((1,14,1),(1.47,22,.5),(2.31,32,.3)))
        wave += .12*rng.standard_normal(len(t))*np.exp(-90*t)
        envelope = np.minimum(1,t/.002)
    wave *= envelope*np.minimum(1,(duration-t)/.012)
    wave *= .24/max(1e-9,float(np.max(np.abs(wave))))
    return np.asarray(wave*32767,dtype=np.int16)


def build_hit_sounds():
    """Use Pygame's existing mixer; build/cache once on game entry, never per frame."""
    try:
        config = pygame.mixer.get_init()
        if not config or config[1] != -16 or config[2] not in (1,2):
            return {}
        rate,_,channels = config
        sounds = {}
        for spec in TARGET_SPECS:
            wave = hit_sound_wave(spec.target_id,rate)
            if channels == 2:
                wave = np.repeat(wave[:,None],2,axis=1)
            sounds[spec.target_id] = pygame.sndarray.make_sound(np.ascontiguousarray(wave))
        return sounds
    except (pygame.error,RuntimeError):
        return {}


class ShootStuffGame:
    # One shot at a time: an echo/impact report up to 0.45 s after the shot belongs to the same shot
    # (src/engine/detection_needs.py; measured 2026-12-03: with the 0.15 s default every shot with a 0.25 s echo
    # was lost).
    shot_pair_s = 0.45
    OBJECT_EVIDENCE_METHOD = 'dense'   # engine H15 dense OBJECT decision (None = older OBJECT rule; selftest fixtures)
    owns_hit_presentation = True

    def __init__(self, game_root: str, viewport: pygame.Rect) -> None:
        del game_root
        self.viewport = viewport.copy()
        self.local_viewport = pygame.Rect(0, 0, self.viewport.w, self.viewport.h)
        self.manager = ObjectManager()
        self.rng = seeded_rng("can_shootout")

        self.distance_m = DEFAULT_DISTANCE_M

        self.font_huge = None
        self.font_big = None
        self.font_medium = None
        self.font_small = None
        self.font_tiny = None

        self.player = 1
        self.shots_used = {1: 0, 2: 0}
        self.score = {1: 0, 2: 0}
        self.hits = {1: 0, 2: 0}
        self.streak = {1: 0, 2: 0}
        self.best_streak = {1: 0, 2: 0}
        self.perfect_bonus_given = {1: False, 2: False}

        self.phase = "intro"
        self.phase_until = 0.0
        self.overlay_title = ""
        self.overlay_subtitle = ""
        self.overlay_color = TEXT

        self.markers: list[ImpactMarker] = []
        self.score_pops: list[ScorePop] = []
        self.knocked_targets = []
        self.particles: list[Particle] = []

        self._subscribed = False
        self._target_geometry: dict[str, tuple[float, float, float, float]] = {}
        self._shelf_y = float(self.viewport.h * 0.66)
        self._shelf_height_cm = SHELF_HEIGHT_CM
        self._rack_shift_m = 0.0
        self._recent_shelf_ys: list[float] = []
        self._recent_shift_xs: list[float] = []
        self._load_table_history()
        self._last_resolution_line = ""
        self._last_hit_shot_id = None
        self._background_cache = None
        self._hit_sounds = {}
        self._sfx_played = set()
        self._seen_object_shots = set()
        self._query_owner = f"can:{id(self)}"
        self._round_token = 0
        self._last_render = None
        self._comparison_frame = None
        self._comparison_shot = None
        self._pending_object_shots = {}
        self._frozen_query_frame = None
        self._live_presented_ts = None
        self._last_render_was_live = False
        self._awaiting_reaction_shots = set()
        self._last_sfx = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def on_enter(self) -> None:
        if self._subscribed: return
        self.font_huge = pygame.font.Font(None, 92)
        self.font_big = pygame.font.Font(None, 50)
        self.font_medium = pygame.font.Font(None, 30)
        self.font_small = pygame.font.Font(None, 23)
        self.font_tiny = pygame.font.Font(None, 17)

        self._hit_sounds = build_hit_sounds()
        if not self._subscribed:
            event_bus.subscribe(self._on_object_event)
            hit_input.subscribe(self._on_hit)
            self._subscribed = True

        try:  # launcher/operator override of the start distance (in-game distance keys still work)
            start_m = float(os.environ.get("SKJUTBANA_CAN_DISTANCE_M", DEFAULT_DISTANCE_M))
        except ValueError:
            start_m = DEFAULT_DISTANCE_M
        self.distance_m = max(self._minimum_distance_m(), min(MAX_DISTANCE_M, start_m))
        self.distance_m = self._snap_distance(self.distance_m)
        self._start_match()

    def on_exit(self) -> None:
        self._retire_object_queries('game_exit')
        if hasattr(self,"_prop_effects"):self._prop_effects.close()
        for sound in self._hit_sounds.values():
            try: sound.stop()
            except (pygame.error,RuntimeError): pass
        self._hit_sounds.clear()
        if self._subscribed:
            hit_input.unsubscribe(self._on_hit)
            event_bus.unsubscribe(self._on_object_event)
            self._subscribed = False

    # ------------------------------------------------------------------
    # Projection / range
    # ------------------------------------------------------------------

    def _projection_geometry(self) -> RangeProjectionGeometry:
        settings = load_range_projection_settings()
        return RangeProjectionGeometry(
            wall_distance_m=float(settings.get("wall_distance_m", 6.3)),
            viewport_physical_width_cm=float(
                settings.get("viewport_physical_width_cm", 90.0)
            ),
            viewport_physical_height_cm=float(
                settings.get("viewport_physical_height_cm", 70.0)
            ),
            viewport_bottom_world_cm=float(
                settings.get("viewport_bottom_world_cm", 105.0)
            ),
        )

    def _minimum_distance_m(self) -> float:
        wall = self._projection_geometry().wall_distance_m
        return max(
            DISTANCE_STEP_M,
            math.ceil(float(wall) / DISTANCE_STEP_M) * DISTANCE_STEP_M,
        )

    @staticmethod
    def _snap_distance(value: float) -> float:
        return round(float(value) / DISTANCE_STEP_M) * DISTANCE_STEP_M

    def _change_distance(self, delta: float) -> None:
        minimum = self._minimum_distance_m()
        requested = self._snap_distance(self.distance_m + delta)
        new_distance = max(minimum, min(MAX_DISTANCE_M, requested))
        if abs(new_distance - self.distance_m) < 0.01:
            return
        self.distance_m = new_distance

        # Distance is a match setting. Changing it deliberately starts a fresh,
        # fair two-player match instead of silently moving already-shot targets.
        self._start_match()
        self.overlay_title = f"{self.distance_m:.0f} METER"
        self.overlay_subtitle = "Ny match • målen är fysiskt omskalade"
        self.overlay_color = AMBER
        self.phase = "intro"
        self.phase_until = time.monotonic() + INTRO_SECONDS

        print(f"[SHOOT-STUFF] distance changed -> {self.distance_m:.0f}m; fresh match")

    def _projected_size_px(self, spec: TargetSpec) -> tuple[float, float]:
        geometry = self._projection_geometry()
        width_wall_cm = projected_size_on_wall_cm(
            spec.width_cm,
            self.distance_m,
            geometry.wall_distance_m,
        )
        width_px = cm_to_viewport_px_x(
            width_wall_cm,
            self.local_viewport,
            geometry.viewport_physical_width_cm,
        )
        height_px = projected_target_height_px(
            spec.height_cm,
            self.distance_m,
            self.local_viewport,
            geometry,
        )
        return max(2.0, width_px), max(2.0, height_px)

    def _shelf_y_bounds(self) -> tuple[float, float]:
        max_target_h = max(self._projected_size_px(s)[1] for s in TARGET_SPECS)
        sign_h = max(58, int(self.viewport.h * 0.08))
        # room above the targets for the distance sign, below the HUD
        return float(HUD_HEIGHT + max_target_h + sign_h + 34 + 8), float(self.viewport.h - 64)

    def _load_table_history(self) -> None:
        try:
            with open(TABLE_HISTORY_PATH, encoding="utf-8") as handle:
                data = json.load(handle)
            if data.get("viewport") == [self.viewport.w, self.viewport.h]:
                self._recent_shelf_ys = [float(y) for y in data.get("shelf_ys", [])][-6:]
                self._recent_shift_xs = [float(x) for x in data.get("shift_xs", [])][-6:]
        except Exception:
            pass

    def _save_table_history(self) -> None:
        try:
            os.makedirs(os.path.dirname(TABLE_HISTORY_PATH), exist_ok=True)
            tmp = TABLE_HISTORY_PATH + ".tmp"
            with open(tmp, "w") as fh:
                json.dump(dict(viewport=[self.viewport.w, self.viewport.h], shelf_ys=self._recent_shelf_ys[-6:],
                               shift_xs=self._recent_shift_xs[-6:]), fh)
            os.replace(tmp, TABLE_HISTORY_PATH)
        except Exception as exc:
            print(f"[CAN-TABLE] history not saved: {exc}", flush=True)

    def _rack_extent_px(self, shift_m: float) -> tuple[float, float]:
        xs = []
        for spec, lateral_m in zip(TARGET_SPECS, TARGET_LATERAL_OFFSETS_M):
            w = self._projected_size_px(spec)[0]
            c = self._target_center_x(lateral_m + shift_m, raw=True)
            xs += [c - w * 0.5, c + w * 0.5]
        return min(xs), max(xs)

    def _pick_table_side(self) -> None:
        """Slide the whole table sideways for this turn, keeping every target on screen."""
        old = self._rack_shift_m
        self._rack_shift_m = 0.0
        base = self._target_center_x(0.0, raw=True)
        max_w = max(self._projected_size_px(s)[0] for s in TARGET_SPECS)
        min_move = TABLE_MIN_SIDE_MOVE_TARGET_W * max_w
        best = None
        for _ in range(60):
            m = self.rng.uniform(*TABLE_SIDE_RANGE_M)
            lo, hi = self._rack_extent_px(m)
            if lo < TABLE_SIDE_MARGIN_PX or hi > self.viewport.w - TABLE_SIDE_MARGIN_PX:
                continue
            dx = self._target_center_x(m, raw=True) - base
            gap = min((abs(dx - p) for p in self._recent_shift_xs[-3:]), default=1e9)
            if best is None or gap > best[0]:
                best = (gap, m, dx)
            if gap >= min_move:
                break
        self._rack_shift_m = best[1] if best is not None else 0.0
        if best is None:
            self._rack_shift_m = old if old else 0.0
            return
        self._recent_shift_xs.append(best[2])
        print(f"[CAN-TABLE] player={self.player} side_shift_m={best[1]:+.2f} side_shift_px={best[2]:+.0f} "
              f"move_px={best[0] if best[0] < 1e9 else 0:.0f}", flush=True)

    def _pick_table_height(self) -> None:
        """New random leg length for this turn (fixed 135 cm with SKJUTBANA_CAN_FIXED_TABLE=1)."""
        if os.environ.get("SKJUTBANA_CAN_FIXED_TABLE") == "1":
            self._shelf_height_cm = SHELF_HEIGHT_CM
            self._rack_shift_m = 0.0
            return
        self._pick_table_side()
        max_target_h = max(self._projected_size_px(s)[1] for s in TARGET_SPECS)
        min_move = TABLE_MIN_MOVE_TARGET_H * max_target_h
        lo, hi = self._shelf_y_bounds()
        best = None
        for _ in range(60):
            cm = self.rng.uniform(*TABLE_HEIGHT_RANGE_CM)
            y = self._projected_shelf_y(cm)
            if not (lo <= y <= hi):
                continue
            avoid = self._recent_shelf_ys[-3:] + [self._projected_shelf_y(c) for c in TABLE_WORN_HEIGHTS_CM]
            gap = min(abs(y - p) for p in avoid)
            if best is None or gap > best[0]:
                best = (gap, cm, y)
            if gap >= min_move:
                break
        if best is not None:
            self._shelf_height_cm = best[1]
            self._recent_shelf_ys.append(best[2])
            self._save_table_history()
            print(f"[CAN-TABLE] player={self.player} table_height_cm={best[1]:.0f} shelf_y={best[2]:.0f} "
                  f"move_px={best[0] if best[0] < 1e9 else 0:.0f}", flush=True)

    def _projected_shelf_y(self, height_cm: float | None = None) -> float:
        geometry = self._projection_geometry()
        ground_y = projected_ground_anchor_y_px(
            self.distance_m,
            self.local_viewport,
            geometry,
            horizon_y_norm=HORIZON_Y_NORM,
        )
        shelf_height_wall_cm = projected_size_on_wall_cm(
            self._shelf_height_cm if height_cm is None else height_cm,
            self.distance_m,
            geometry.wall_distance_m,
        )
        shelf_height_px = cm_to_viewport_px_y(
            shelf_height_wall_cm,
            self.local_viewport,
            geometry.viewport_physical_height_cm,
        )
        max_target_h = max(self._projected_size_px(s)[1] for s in TARGET_SPECS)
        shelf_y = ground_y - shelf_height_px
        return max(
            float(HUD_HEIGHT + max_target_h + 34),
            min(float(self.viewport.h - 64), float(shelf_y)),
        )

    def _target_center_x(self, lateral_offset_m: float, raw: bool = False) -> float:
        geometry = self._projection_geometry()
        offset_px = projected_lateral_offset_px(
            lateral_offset_m + (0.0 if raw else self._rack_shift_m),
            self.distance_m,
            self.local_viewport,
            geometry,
        )
        return float(self.viewport.w * 0.5 + offset_px)

    # ------------------------------------------------------------------
    # GameObject rack
    # ------------------------------------------------------------------

    def _touch_radius_px(self) -> float:
        """Projectile radius on the physical screen, in game px (the hole is real size, not distance-scaled)."""
        if os.environ.get("SKJUTBANA_CAN_EDGE_HITS", "1") == "0":
            return 0.0
        geometry = self._projection_geometry()
        px_per_mm = self.local_viewport.w / (geometry.viewport_physical_width_cm * 10.0)
        return 0.5 * PROJECTILE_DIAMETER_MM * px_per_mm

    def _with_edge_rule(self, shape: HitShapeSpec) -> HitShapeSpec:
        r = self._touch_radius_px()
        return replace(shape, touch_radius=r) if r > 0 else shape

    @staticmethod
    def _prop_kind(spec):
        return {'bottle':'green_bottle','teddy':'teddy_bear','tin':'fish_tin'}.get(
            spec.draw_kind,'food_tin' if spec.target_id=='beans_xxl' else 'drink_can')

    def _shape_for_spec(self, spec, geometry=None):
        definition=prop_definition(self._prop_kind(spec));pieces=[]
        for part in definition['parts'].values():
            pieces.extend(HitShapeSpec.polygon(p) for p in part['polygons'])
        shape=pieces[0] if len(pieces)==1 else HitShapeSpec.union(*pieces)
        return self._with_edge_rule(shape)

    def _build_rack(self) -> None:
        if hasattr(self,"_prop_effects"):self._prop_effects.close()
        self.manager = ObjectManager()
        self._prop_effects = PropEffects(self.manager,DebrisPhysics(gravity=CAN_PROP_GRAVITY,time_scale=CAN_PROP_TIME_SCALE))
        self._target_geometry.clear()
        self._shelf_y = self._projected_shelf_y()

        for index, (spec, lateral_m) in enumerate(
            zip(TARGET_SPECS, TARGET_LATERAL_OFFSETS_M)
        ):
            target_w, target_h = self._projected_size_px(spec)
            center_x = self._target_center_x(lateral_m)
            geometry = ObjectGeometry(
                x=center_x - target_w * 0.5,
                y=self._shelf_y - target_h,
                width=target_w,
                height=target_h,
            )

            kind=self._prop_kind(spec)
            world=WorldPlacement(distance_m=self.distance_m,
                world_x_m=float(lateral_m+self._rack_shift_m),world_y_m=self._shelf_height_cm/100.,
                world_z_m=self.distance_m)
            scale=(spec.height_cm/100.)/prop_definition(kind)['height_m']
            parts=spawn_prop(self.manager,kind,spec.target_id,geometry,
                owner=f'player_{self.player}',world=world,scale=scale,touch_radius=self._touch_radius_px())
            tint=spec.primary if kind=='drink_can' else None
            prepare_prop_images(kind,tint)
            for obj in parts:
                obj.hit_depth=float(self.distance_m)+obj.z_index*.001
                obj.metadata.update(spec_index=index,title=spec.title,subtitle=spec.subtitle,
                    points=spec.points,physical_width_cm=spec.width_cm,physical_height_cm=spec.height_cm,
                    virtual_distance_m=self.distance_m,prop_tint=tint)
                self._target_geometry[obj.object_id]=geometry.aabb

    def get_hit_regions(self):
        regions = self.manager.get_hit_regions()
        if self.phase != "live":
            return regions
        if OBJECT_COMPARE_HOLD_VISUALS and self._last_render is not None:
            self._comparison_frame = self._last_render.copy()
        regions = tuple(replace(r, metadata={**r.metadata,
            'can_query_owner': self._query_owner, 'can_round': self._round_token,
            'can_player':self.player,'can_distance_m':self.distance_m}) for r in regions)
        # evidence_method='dense': the engine's measured H15 dense OBJECT decision (0 wrong on 28 board-verified
        # real shots; previously only via SKJUTBANA_OBJECT_DENSE=1 in the launcher, not from the menu).
        return object_hit_regions(regions, top_k=3, owner=self._query_owner, evidence_method=self.OBJECT_EVIDENCE_METHOD,
            surface_after_ts=self._live_presented_ts, require_presented_surface=True)

    def on_object_shot_frozen(self, snapshot):
        if self.phase != 'live': return
        self._pending_object_shots[snapshot.shot_id]=snapshot.peak_ts
        if self._frozen_query_frame is None and self._last_render is not None:
            self._frozen_query_frame=self._last_render.copy()

    def _retire_object_queries(self, reason):
        object_hit_registry_v2223.cancel_object_queries(self._query_owner,reason)
        for sid in self._awaiting_reaction_shots:
            snap=hit_context_snapshot_for_shot(sid)
            if snap is not None:
                snap.object_gameplay.update(reaction_expected=False,reaction_cancelled=reason)
        self._awaiting_reaction_shots.clear()
        self._pending_object_shots.clear()
        self._frozen_query_frame=None
        self._comparison_shot=None
        self._comparison_frame=None
        self._live_presented_ts=None
        self._last_render_was_live=False

    def on_frame_presented(self, timestamp):
        if self._last_render_was_live and self._live_presented_ts is None:
            self._live_presented_ts=timestamp
        if self._pending_object_shots or self._comparison_shot is not None: return
        for sid in tuple(self._awaiting_reaction_shots):
            snap=hit_context_snapshot_for_shot(sid)
            if snap is not None:
                snap.object_gameplay['reaction_presented_ts']=timestamp
                snap.object_gameplay['audio_to_visual_ms']=(timestamp-snap.peak_ts)*1000.
                snap.object_current['projection_changed_before_current_finished']=not bool(snap.object_current.get('state'))
            self._awaiting_reaction_shots.discard(sid)

    @property
    def shot_critical_updates_required(self):
        return self.phase == 'result' and not OBJECT_COMPARE_HOLD_VISUALS

    # ------------------------------------------------------------------
    # Match flow
    # ------------------------------------------------------------------

    def _start_match(self) -> None:
        self.player = 1
        self.shots_used = {1: 0, 2: 0}
        self.score = {1: 0, 2: 0}
        self.hits = {1: 0, 2: 0}
        self.streak = {1: 0, 2: 0}
        self.best_streak = {1: 0, 2: 0}
        self.perfect_bonus_given = {1: False, 2: False}
        self.markers.clear()
        self.score_pops.clear()
        self.knocked_targets.clear()
        self.particles.clear()
        self._last_resolution_line = ""
        self._rebuild_visual_world()
        self._start_player(1)

    def _start_player(self, player: int) -> None:
        self._retire_object_queries('game_round_or_distance_changed')
        self._round_token += 1
        self.player = player
        self._pick_table_height()
        self._rebuild_visual_world()
        self._build_rack()
        self.phase = "intro"
        self.phase_until = time.monotonic() + INTRO_SECONDS
        self.overlay_title = f"SPELARE {player}"
        self.overlay_subtitle = (
            f"5 skott • 7 mål • {self.distance_m:.0f} meter • välj smart"
        )
        self.overlay_color = CYAN if player == 1 else AMBER

    def _finalize_current_player(self) -> None:
        if (
            self.hits[self.player] == SHOTS_PER_PLAYER
            and not self.perfect_bonus_given[self.player]
        ):
            self.perfect_bonus_given[self.player] = True
            self.score[self.player] += PERFECT_FIVE_BONUS
            self.score_pops.append(
                ScorePop(
                    self.viewport.w * 0.5,
                    self.viewport.h * 0.45,
                    f"5/5! +{PERFECT_FIVE_BONUS}",
                    time.monotonic(),
                    lifetime=1.8,
                )
            )

        self.phase = "player_result"
        self.phase_until = time.monotonic() + PLAYER_RESULT_SECONDS
        self.overlay_title = f"SPELARE {self.player}: {self.score[self.player]} P"
        self.overlay_subtitle = (
            f"{self.hits[self.player]}/5 träffar • "
            f"bästa svit {self.best_streak[self.player]}"
        )
        self.overlay_color = CYAN if self.player == 1 else AMBER

    def _advance_after_player_result(self) -> None:
        if self.player == 1:
            self._start_player(2)
        else:
            self._end_game()

    def _end_game(self) -> None:
        self.phase = "game_over"
        p1, p2 = self.score[1], self.score[2]
        if p1 > p2:
            self.overlay_title = "SPELARE 1 VINNER!"
            self.overlay_color = CYAN
        elif p2 > p1:
            self.overlay_title = "SPELARE 2 VINNER!"
            self.overlay_color = AMBER
        else:
            self.overlay_title = "OAVGJORT!"
            self.overlay_color = TEXT
        self.overlay_subtitle = f"{p1}  -  {p2}"

        for _ in range(90):
            self._spawn_celebration_particle()

    # ------------------------------------------------------------------
    # Input / exact gameplay resolution
    # ------------------------------------------------------------------

    @property
    def voice_commands(self):
        return {"börja om": "restart:r"}

    def handle_event(self, event: pygame.event.Event):
        if event.type != pygame.KEYDOWN:
            return None

        if event.key == pygame.K_r:
            self._start_match()
            return None

        unicode_value = str(getattr(event, "unicode", "") or "")
        if unicode_value == "+" or event.key == pygame.K_KP_PLUS:
            self._change_distance(+DISTANCE_STEP_M)
            return None
        if unicode_value == "-" or event.key == pygame.K_KP_MINUS:
            self._change_distance(-DISTANCE_STEP_M)
            return None

        return None

    def _on_hit(self, hit: HitEvent) -> None:
        # CURRENT is comparison only; a late callback cannot spend another shot.
        sid = getattr(hit, 'shot_id', None)
        if not getattr(hit, 'is_simulated', False):
            snap = hit_context_snapshot_for_shot(sid) if sid is not None else None
            if snap is not None and snap.object_query is not None:
                snap.object_current.update(camera_xy=[float(hit.camera_x),float(hit.camera_y)],
                    game_xy=[float(hit.game_x),float(hit.game_y)], timestamp=float(hit.timestamp),
                    source=hit.source, emitted=True)
            return
        if self.phase == 'live':
            resolution = self.manager.resolve_hit(hit, GAME_PROJECTILE)
            self._apply_gameplay(None,resolution,dict(game_xy=[hit.game_x,hit.game_y]),simulated=True)

    def _on_object_event(self, message):
        if message.get('event') != 'physical.object_result':
            return
        physical = message['data']
        if physical.get('final',True) is not True: return
        sid = int(physical['shot_id'])
        self._pending_object_shots.pop(sid,None)
        snap = hit_context_snapshot_for_shot(sid)
        if snap is None:
            return
        if sid in self._seen_object_shots:
            snap.object_gameplay['duplicate_object_callbacks']=snap.object_gameplay.get('duplicate_object_callbacks',0)+1
            return
        owned = any(r.metadata.get('can_query_owner') == self._query_owner and
            r.metadata.get('can_round') == self._round_token for r in snap.game_regions)
        if not owned:
            if any(r.metadata.get('can_query_owner')==self._query_owner for r in snap.game_regions):
                snap.object_gameplay=dict(accepted=False,reason='stale_game_round',reaction_expected=False)
            return
        self._seen_object_shots.add(sid)
        if len(self._seen_object_shots)>256:
            self._seen_object_shots.remove(min(self._seen_object_shots))
        if self.phase != 'live':
            snap.object_gameplay = dict(accepted=False,reason='outside_live_game_window',reaction_expected=False)
            return
        resolution_started=time.perf_counter()
        resolution,hypothesis = self.manager.resolve_object_query(physical,GAME_PROJECTILE)
        resolution_ms=(time.perf_counter()-resolution_started)*1000.
        if hypothesis is None and physical.get('hypotheses'):
            hypothesis = physical['hypotheses'][0]  # diagnostic marker only
        if OBJECT_COMPARE_HOLD_VISUALS:
            self._comparison_shot = sid
        self._apply_gameplay(physical,resolution,hypothesis)
        snap.object_gameplay['exact_resolution_ms']=resolution_ms
        self._awaiting_reaction_shots.add(sid)

    def _play_hit_sound(self, spec, shot_id):
        if shot_id in self._sfx_played:
            return
        self._sfx_played.add(shot_id)
        if len(self._sfx_played)>256:
            self._sfx_played.remove(min(self._sfx_played))
        sound = self._hit_sounds.get(spec.target_id)
        if not CAN_SFX_ENABLED:
            self._last_sfx=dict(status='MUTED_BY_EXPLICIT_OPTION',start_ts=None,cue=spec.target_id)
        elif sound is not None:
            self._last_sfx=audio_peak_detector.play_feedback(sound,owner=self._query_owner,
                shot_id=shot_id,cue=spec.target_id)
        else:
            self._last_sfx=dict(status='UNAVAILABLE',start_ts=None,cue=spec.target_id)

    def _apply_gameplay(self, physical, result, hypothesis, *, simulated=False):
        now = time.monotonic()
        self.phase = 'processing'
        self._live_presented_ts=None
        self._last_sfx=None
        self._last_hit_shot_id = None if physical is None else physical['shot_id']
        geometry_before = {obj.object_id:(obj.geometry.x,obj.geometry.y,obj.geometry.width,
            obj.geometry.height,int(obj.metadata.get('spec_index',0))) for obj in self.manager.objects}
        interactions = [] if result is None else [i for i in result.interactions if i.object_id in self._target_geometry]
        xy = None if hypothesis is None else hypothesis.get('game_xy')
        gameplay_x,gameplay_y = xy if xy is not None else (None,None)
        self.shots_used[self.player] += 1

        if interactions:
            interaction = interactions[0]
            obj = self.manager.get(interaction.object_id)
            spec_index = int(obj.metadata.get("spec_index", 0)) if obj else 0
            spec = TARGET_SPECS[spec_index]
            base_points = int(obj.metadata.get("points", spec.points)) if obj else spec.points

            self.streak[self.player] += 1
            self.best_streak[self.player] = max(
                self.best_streak[self.player],
                self.streak[self.player],
            )
            streak_bonus = min(
                MAX_STREAK_BONUS,
                max(0, self.streak[self.player] - 1) * STREAK_BONUS_STEP,
            )
            gained = base_points + streak_bonus
            self.score[self.player] += gained
            self.hits[self.player] += 1

            self.markers.append(
                ImpactMarker(
                    gameplay_x,
                    gameplay_y,
                    True,
                    f"{spec.title} +{gained}",
                    now,
                )
            )
            self.score_pops.append(
                ScorePop(
                    gameplay_x,
                    gameplay_y - max(
                        12.0,
                        geometry_before[interaction.object_id][3] * 0.7,
                    ),
                    f"+{gained}",
                    now,
                )
            )

            geom = geometry_before.get(interaction.object_id)
            if geom is not None:
                x, y, w, h, idx = geom
                self._spawn_knock_animation(
                    x,
                    y,
                    w,
                    h,
                    idx,
                    gameplay_x,
                    gameplay_y,
                )

            subtitle = spec.subtitle + f" • +{base_points}"
            if streak_bonus:
                subtitle += f" • svit +{streak_bonus}"

            self.overlay_title = self._hit_exclamation(spec)
            self.overlay_subtitle = subtitle
            self.overlay_color = GOOD
            self._last_resolution_line = f"Objektträff: {spec.title}"
            if not simulated:
                self._play_hit_sound(spec,self._last_hit_shot_id)
        else:
            self.streak[self.player] = 0
            if xy is not None:
                self.markers.append(ImpactMarker(gameplay_x,gameplay_y,False,'MISS',now))
                self._spawn_miss_particles(gameplay_x,gameplay_y)
            uncertain = physical is not None and (physical['status'] == 'UNCERTAIN' or
                physical.get('object_decision',{}).get('state')=='UNKNOWN')
            self.overlay_title = 'OSÄKERT' if uncertain else 'MISS!'
            self.overlay_subtitle = 'Ingen säker objektträff' if uncertain else 'Ingen träff i målformen'
            self.overlay_color = AMBER if uncertain else BAD
            self._last_resolution_line = self.overlay_subtitle
        if physical is not None:
            snap = hit_context_snapshot_for_shot(self._last_hit_shot_id)
            snap.object_gameplay = dict(accepted=bool(interactions),owner=self._query_owner,
                exact_collision=[i.object_id for i in interactions],
                chosen_rank=hypothesis.get('rank') if interactions and hypothesis else None,
                hypothesis_game_xy=xy,physical_status=physical['status'],
                decision_ts=time.time(),audio_to_gameplay_ms=(time.time()-physical['peak_ts'])*1000.,
                player=self.player,shot=self.shots_used[self.player],distance_m=self.distance_m,
                score=self.score[self.player],comparison_hold_visuals=OBJECT_COMPARE_HOLD_VISUALS,
                reaction_expected=True,reaction_presented_ts=None,sfx=self._last_sfx,
                diagnostic_assist=False,physical_truth=False)
        else:
            print('[CAN-MOUSE-DEBUG] '+json.dumps(dict(simulated=True,accepted=bool(interactions))))
        self.phase = 'result'
        self.phase_until = now + SHOT_RESULT_SECONDS

    def _hit_exclamation(self, spec: TargetSpec) -> str:
        if spec.target_id == "rubber_duck":
            return "NALLETRÄFF!"
        if spec.target_id == "toilet_roll":
            return "GLASKROSS!"
        if spec.target_id == "beans_xxl":
            return "BÖNOR ÖVERALLT!"
        if spec.target_id == "sardines":
            return "SARDINTRÄFF!"
        if spec.target_id == "gold_can":
            return "GULD!"
        return self.rng.choice(("KLONK!", "TRÄFF!", "PANG!", "SNYGGT!"))

    # ------------------------------------------------------------------
    # Update / animations
    # ------------------------------------------------------------------

    def update(self, dt: float):
        now = time.monotonic()
        dt = max(0.0, min(0.05, float(dt)))
        self._update_animations(dt, now)

        if self.phase == "intro" and now >= self.phase_until:
            self.phase = "live"
            self.overlay_title = ""
            self.overlay_subtitle = ""
            self._clear_transient_projection()
            return None

        if self.phase == "result" and now >= self.phase_until:
            if self.shots_used[self.player] >= SHOTS_PER_PLAYER:
                self._finalize_current_player()
            else:
                self.phase = "live"
                self.overlay_title = ""
                self.overlay_subtitle = ""
                self._clear_transient_projection()
            return None

        if self.phase == "player_result" and now >= self.phase_until:
            self._advance_after_player_result()

        return None

    def _clear_transient_projection(self):
        # A new live round needs a static projected baseline. render() uses wall
        # time for marker/score animation even when scene updates are frozen.
        self.markers.clear();self.score_pops.clear();self.particles.clear();self.knocked_targets.clear()
        self._live_presented_ts=None

    def _spawn_knock_animation(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        spec_index: int,
        hit_x: float,
        hit_y: float,
    ) -> None:
        # The physical verdict has closed at the existing reaction boundary.
        # Shared engine physics owns these pieces; there is no second can-game
        # gravity/rotation implementation.
        self._prop_effects.flush()
        self.knocked_targets[:]=list(self._prop_effects.physics.bodies.values())

    def _spawn_miss_particles(self, x: float, y: float) -> None:
        for _ in range(8):
            angle = self.rng.uniform(0.0, math.tau)
            speed = self.rng.uniform(25.0, 70.0)
            self.particles.append(
                Particle(
                    x,
                    y,
                    math.cos(angle) * speed,
                    math.sin(angle) * speed,
                    self.rng.uniform(1.0, 2.2),
                    self.rng.uniform(0.25, 0.55),
                    0.55,
                    "dust",
                )
            )

    def _spawn_celebration_particle(self) -> None:
        self.particles.append(
            Particle(
                self.rng.uniform(0, self.viewport.w),
                self.rng.uniform(-40, self.viewport.h * 0.25),
                self.rng.uniform(-45, 45),
                self.rng.uniform(60, 180),
                self.rng.uniform(2.0, 5.0),
                self.rng.uniform(1.0, 2.3),
                2.3,
                "confetti",
            )
        )

    def _update_animations(self, dt: float, now: float) -> None:
        # Keep the next shot's projected baseline static. Debris remains where
        # it settled, but never animates during a live/processing query window.
        if self.phase not in ('live','processing') and not self._pending_object_shots:
            self._prop_effects.physics.update(dt)

        for p in self.particles:
            p.x += p.vx * dt
            p.y += p.vy * dt
            if p.kind != "confetti":
                p.vy += 160.0 * dt
            p.life -= dt
        self.particles = [p for p in self.particles if p.life > 0.0]

        self.markers = [m for m in self.markers if now - m.created <= m.lifetime]
        self.score_pops = [p for p in self.score_pops if now - p.created <= p.lifetime]

    # ------------------------------------------------------------------
    # Procedural range background
    # ------------------------------------------------------------------

    def _rebuild_visual_world(self) -> None:
        self._shelf_y = self._projected_shelf_y()
        self._build_background()

    def _detection_brighten(self, surf):
        """Brighten the background for hole visibility (2026-11-22 hole lab: gamma 0.5 turned 786 false
        blobs on this background into 10 with the same recall).  SKJUTBANA_CAN_BG_GAMMA=1 restores the old look."""
        try:
            gamma = float(os.environ.get("SKJUTBANA_CAN_BG_GAMMA", BG_GAMMA))
        except ValueError:
            gamma = BG_GAMMA
        if not math.isfinite(gamma) or not 0.2 <= gamma <= 3.0:   # invalid override -> safe default
            gamma = BG_GAMMA
        if abs(gamma - 1.0) < 1e-3:
            return surf
        lut = (255.0 * (np.arange(256) / 255.0) ** gamma).round().astype(np.uint8)
        arr = pygame.surfarray.pixels3d(surf)
        arr[...] = lut[arr]
        del arr
        return surf

    def _build_background(self) -> None:
        surf = pygame.Surface((self.viewport.w, self.viewport.h)).convert()
        w, h = surf.get_size()
        horizon = int(h * HORIZON_Y_NORM)

        self._vertical_gradient(surf, pygame.Rect(0, 0, w, horizon + 1), SKY_TOP, SKY_BOTTOM)
        self._vertical_gradient(
            surf,
            pygame.Rect(0, horizon, w, h - horizon),
            GROUND_TOP,
            GROUND_BOTTOM,
        )

        hill_y = int(horizon * 0.88)
        pygame.draw.polygon(
            surf,
            (85, 115, 102),
            [
                (0, horizon),
                (0, hill_y + 30),
                (int(w * 0.13), hill_y - 20),
                (int(w * 0.27), hill_y + 10),
                (int(w * 0.43), hill_y - 34),
                (int(w * 0.58), hill_y + 5),
                (int(w * 0.74), hill_y - 27),
                (w, hill_y + 12),
                (w, horizon),
            ],
        )

        for x in range(-10, w + 20, max(18, w // 70)):
            tw = self.rng.randint(12, 25)
            th = self.rng.randint(28, 55)
            pygame.draw.polygon(
                surf,
                (43, 76, 55),
                [(x, horizon + 6), (x + tw // 2, horizon - th), (x + tw, horizon + 6)],
            )

        lane_color = (190, 186, 146)
        center_x = w // 2
        for spread in (0.16, 0.31, 0.46):
            pygame.draw.line(
                surf, lane_color,
                (center_x, horizon),
                (int(center_x - w * spread), h),
                2,
            )
            pygame.draw.line(
                surf, lane_color,
                (center_x, horizon),
                (int(center_x + w * spread), h),
                2,
            )

        # Distance board changes with the configured virtual distance.
        sign_w = max(180, int(w * 0.23))
        sign_h = max(58, int(h * 0.08))
        sign_rect = pygame.Rect(
            center_x - sign_w // 2,
            int(self._shelf_y - max(self._projected_size_px(s)[1] for s in TARGET_SPECS) - sign_h - 34),
            sign_w,
            sign_h,
        )
        pygame.draw.rect(surf, (63, 74, 68), sign_rect, border_radius=8)
        pygame.draw.rect(surf, (182, 184, 166), sign_rect, 2, border_radius=8)
        if self.font_big is not None:
            txt = self.font_big.render(f"{self.distance_m:.0f} m", True, (231, 226, 202))
            surf.blit(txt, txt.get_rect(center=sign_rect.center))

        shelf_rect = pygame.Rect(
            int(w * 0.08 + self._target_center_x(0.0) - self._target_center_x(0.0, raw=True)),
            int(self._shelf_y),
            int(w * 0.84),
            16,
        )
        pygame.draw.rect(surf, WOOD_DARK, shelf_rect.move(0, 6), border_radius=4)
        pygame.draw.rect(surf, WOOD, shelf_rect, border_radius=4)
        pygame.draw.line(
            surf,
            WOOD_LIGHT,
            (shelf_rect.left + 5, shelf_rect.top + 3),
            (shelf_rect.right - 5, shelf_rect.top + 3),
            2,
        )

        for leg_x in (shelf_rect.left + 35, shelf_rect.right - 50):
            pygame.draw.polygon(
                surf,
                WOOD_DARK,
                [
                    (leg_x, shelf_rect.bottom),
                    (leg_x + 18, shelf_rect.bottom),
                    (leg_x + 34, h),
                    (leg_x + 12, h),
                ],
            )

        if self.font_tiny is not None:
            joke = self.font_tiny.render(
                "SKJUTBANA • burkar bucklas, glas krossas",
                True,
                (225, 218, 192),
            )
            surf.blit(joke, joke.get_rect(center=(w // 2, h - 18)))

        self._background_cache = self._detection_brighten(surf)

    @staticmethod
    def _vertical_gradient(surface, rect, top, bottom) -> None:
        height = max(1, rect.height)
        for i in range(height):
            t = i / max(1, height - 1)
            color = tuple(
                int(round(top[c] + (bottom[c] - top[c]) * t))
                for c in range(3)
            )
            pygame.draw.line(
                surface,
                color,
                (rect.left, rect.top + i),
                (rect.right - 1, rect.top + i),
            )

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def render(self, screen: pygame.Surface) -> None:
        self._last_render_was_live=False
        for sid,peak in tuple(self._pending_object_shots.items()):
            snap=hit_context_snapshot_for_shot(sid)
            if (snap is not None and snap.object_query is not None and snap.object_query.final) or time.time()-peak>.35:
                self._pending_object_shots.pop(sid,None)
        if self._pending_object_shots and self._frozen_query_frame is not None:
            screen.blit(self._frozen_query_frame,self.viewport.topleft)
            return
        self._frozen_query_frame=None
        if self._comparison_shot is not None:
            snap = hit_context_snapshot_for_shot(self._comparison_shot)
            if snap is not None and not snap.object_current.get('state') and time.time()-snap.peak_ts < 3.:
                if self._comparison_frame is not None:
                    screen.blit(self._comparison_frame,self.viewport.topleft)
                    return
            self._comparison_shot = None
        surf = pygame.Surface((self.viewport.w, self.viewport.h)).convert_alpha()
        if self._background_cache is not None:
            surf.blit(self._background_cache, (0, 0))
        else:
            surf.fill((55, 80, 60))

        self._draw_targets(surf)
        self._draw_knocked_targets(surf)
        self._draw_particles(surf)
        self._draw_markers(surf)
        self._draw_score_pops(surf)
        self._draw_hud(surf)

        if self.phase in {"intro", "result", "player_result"}:
            self._draw_overlay(surf)
        elif self.phase == "game_over":
            self._draw_game_over(surf)

        self._last_render = surf
        self._last_render_was_live=self.phase=='live'
        screen.blit(surf, self.viewport.topleft)

    def _draw_targets(self, surf: pygame.Surface) -> None:
        draw_prop_parts(surf,self.manager.objects)
        shown=set()
        for obj in self.manager.objects:
            if obj.entity_id in shown:continue
            shown.add(obj.entity_id)
            spec=TARGET_SPECS[int(obj.metadata['spec_index'])];g=obj.geometry
            if self.font_tiny is not None:
                points=self.font_tiny.render(str(spec.points),True,(70,60,45))
                plate=pygame.Rect(round(g.center[0]-max(24,points.get_width()+8)/2),
                    round(self._shelf_y+6),max(24,points.get_width()+8),max(17,points.get_height()+3))
                pygame.draw.rect(surf,(238,232,210),plate,border_radius=3)
                surf.blit(points,points.get_rect(center=plate.center))

    def _draw_target(self,surf,rect,spec):
        kind=self._prop_kind(spec)
        draw_prop_preview(surf,kind,rect,spec.primary if kind=='drink_can' else None)

    def _draw_knocked_targets(self, surf) -> None:
        draw_prop_debris(surf,self._prop_effects.physics)

    def _draw_particles(self, surf) -> None:
        for p in self.particles:
            alpha = max(0, min(255, int(255 * (p.life / max(0.001, p.max_life)))))
            if p.kind == "spark":
                color = (255, 224, 112, alpha)
            elif p.kind == "confetti":
                choices = ((255, 88, 80), (95, 220, 255), (255, 210, 65), (130, 240, 145))
                rgb = choices[int(abs(p.x + p.y)) % len(choices)]
                color = (*rgb, alpha)
            else:
                color = (194, 178, 148, alpha)
            r = max(1, int(p.radius))
            particle_surf = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
            pygame.draw.circle(particle_surf, color, (r + 1, r + 1), r)
            surf.blit(particle_surf, (int(p.x - r), int(p.y - r)))

    def _draw_markers(self, surf) -> None:
        now = time.monotonic()
        for marker in self.markers:
            age = now - marker.created
            t = max(0.0, min(1.0, age / marker.lifetime))
            color = GOOD if marker.hit else BAD
            radius = int(10 + 16 * t)
            x, y = int(round(marker.x)), int(round(marker.y))
            pygame.draw.circle(surf, color, (x, y), radius, 2)
            pygame.draw.line(surf, color, (x - 8, y), (x + 8, y), 2)
            pygame.draw.line(surf, color, (x, y - 8), (x, y + 8), 2)
            if self.font_tiny is not None:
                txt = self.font_tiny.render(marker.label, True, color)
                surf.blit(txt, (x + 12, y - txt.get_height() - 5))

    def _draw_score_pops(self, surf) -> None:
        if self.font_medium is None:
            return
        now = time.monotonic()
        for pop in self.score_pops:
            age = now - pop.created
            t = max(0.0, min(1.0, age / pop.lifetime))
            txt = self.font_medium.render(pop.text, True, AMBER)
            surf.blit(
                txt,
                txt.get_rect(center=(int(pop.x), int(pop.y - 38.0 * t))),
            )

    def _draw_hud(self, surf) -> None:
        if self.font_medium is None or self.font_small is None or self.font_tiny is None:
            return

        panel = pygame.Surface((surf.get_width(), HUD_HEIGHT), pygame.SRCALPHA)
        panel.fill((*PANEL, 235))
        surf.blit(panel, (0, 0))

        left_w = int(surf.get_width() * 0.30)
        right_x = int(surf.get_width() * 0.70)

        self._draw_player_hud(surf, 1, pygame.Rect(10, 9, left_w - 18, HUD_HEIGHT - 18))
        self._draw_player_hud(
            surf,
            2,
            pygame.Rect(right_x + 8, 9, surf.get_width() - right_x - 18, HUD_HEIGHT - 18),
        )

        center_rect = pygame.Rect(left_w, 8, right_x - left_w, HUD_HEIGHT - 16)
        pygame.draw.rect(surf, PANEL_2, center_rect, border_radius=10)

        title = self.font_medium.render(
            f"SKJUTPRYLAR • {self.distance_m:.0f} m",
            True,
            TEXT,
        )
        surf.blit(title, title.get_rect(center=(center_rect.centerx, center_rect.y + 20)))

        if self.phase == "live":
            shot_no = self.shots_used[self.player] + 1
            status = f"SPELARE {self.player} • SKOTT {shot_no}/5 • SKJUT!"
            status_color = GOOD
        elif self.phase == "game_over":
            status = "MATCH KLAR"
            status_color = AMBER
        else:
            status = f"SPELARE {self.player}"
            status_color = CYAN if self.player == 1 else AMBER

        status_surf = self.font_small.render(status, True, status_color)
        surf.blit(status_surf, status_surf.get_rect(center=(center_rect.centerx, center_rect.y + 47)))

        controls = self.font_tiny.render(
            "- / + = 5 m   •   7 mål / 5 skott   •   R = ny match",
            True,
            AMBER,
        )
        surf.blit(controls, controls.get_rect(center=(center_rect.centerx, center_rect.y + 70)))

        auto_color = GOOD if self._last_resolution_line.startswith("TRÄFF") else MUTED
        auto = self._last_resolution_line or "Automarkering: väntar på första registrerade träffen"
        auto_surf = self.font_tiny.render(auto[:100], True, auto_color)
        surf.blit(auto_surf, auto_surf.get_rect(center=(center_rect.centerx, center_rect.y + 94)))

    def _draw_player_hud(self, surf, player, rect) -> None:
        active = player == self.player and self.phase != "game_over"
        color = CYAN if player == 1 else AMBER
        pygame.draw.rect(surf, PANEL_2, rect, border_radius=10)
        if active:
            pygame.draw.rect(surf, color, rect, 3, border_radius=10)

        name = self.font_medium.render(f"SPELARE {player}", True, color)
        surf.blit(name, (rect.x + 10, rect.y + 7))

        score = self.font_big.render(str(self.score[player]), True, TEXT)
        surf.blit(score, (rect.x + 10, rect.y + 34))

        info = self.font_tiny.render(
            f"Skott {self.shots_used[player]}/5   Träff {self.hits[player]}/5   Svit {self.streak[player]}",
            True,
            MUTED,
        )
        surf.blit(info, (rect.x + 10, rect.bottom - 21))

    def _draw_overlay(self, surf) -> None:
        if not self.overlay_title or self.font_huge is None or self.font_medium is None:
            return
        shade = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 92))
        surf.blit(shade, (0, 0))
        y = max(HUD_HEIGHT + 100, surf.get_height() // 2 - 10)
        title = self.font_huge.render(self.overlay_title, True, self.overlay_color)
        surf.blit(title, title.get_rect(center=(surf.get_width() // 2, y)))
        if self.overlay_subtitle:
            sub = self.font_medium.render(self.overlay_subtitle, True, TEXT)
            surf.blit(sub, sub.get_rect(center=(surf.get_width() // 2, y + 62)))

    def _draw_game_over(self, surf) -> None:
        if self.font_huge is None or self.font_big is None or self.font_medium is None:
            return
        shade = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 205))
        surf.blit(shade, (0, 0))
        center_y = surf.get_height() // 2 - 70

        title = self.font_huge.render(self.overlay_title, True, self.overlay_color)
        surf.blit(title, title.get_rect(center=(surf.get_width() // 2, center_y)))

        score = self.font_big.render(self.overlay_subtitle, True, TEXT)
        surf.blit(score, score.get_rect(center=(surf.get_width() // 2, center_y + 72)))

        result = self.font_medium.render(
            f"Träffar {self.hits[1]}/5  -  {self.hits[2]}/5",
            True,
            MUTED,
        )
        surf.blit(result, result.get_rect(center=(surf.get_width() // 2, center_y + 122)))

        hint = self.font_small.render(
            "- / + = ändra avstånd och börja om    R = ny match    ESC = tillbaka",
            True,
            MUTED,
        )
        surf.blit(hint, hint.get_rect(center=(surf.get_width() // 2, center_y + 175)))


def create_game(game_root: str, viewport: pygame.Rect):
    return ShootStuffGame(game_root=game_root, viewport=viewport)
