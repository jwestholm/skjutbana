"""Snögubbar på Charter (2026-11-25) - air rifle, 1-2 players.

Story: a gang of snowmen booked an all-inclusive trip to the Canary Islands and refuse to melt - they hide under
beach parasols.  The Sun has hired you: shoot the parasols away so the sunshine can do its job.  Leave the seagull
Mats (and his ice cream) alone.  (Concept from the agy brainstorm, built by Claude.)

Rules
- Every player has SHOTS_PER_PLAYER shots; with two players the turns alternate shot by shot.
- Parasol size gives points: large 10, medium 20, small 30, golden 50.
- Heat ("VÄRME"): consecutive parasol hits raise the multiplier x1 -> x2 -> x3 (heatwave); a miss cools it to x1.
- Hitting Mats the seagull costs 30 points and cools you down.
- A melted snowman is replaced between shots by a new tourist somewhere else on the beach.

Engine use: GameObjects with exact dome shapes + the engine's dense OBJECT decision (evidence_method='dense'); the
projection is completely static while a shot is evaluated; all animation runs between shots.  Pale palette (no large
dark areas) so holes stay visible to the camera.  Keys: SPACE/ENTER start, 1/2 players, N new game, ESC menu.
"""
from __future__ import annotations

import json
import math
import random
import time
from dataclasses import dataclass, field, replace

import numpy as np
import pygame
import pygame.gfxdraw

from src.engine.seeds import seeded_rng

from src.engine.audio.audio_peak_detector import audio_peak_detector
from src.engine.events import event_bus
from src.engine.game_objects import HitShapeSpec, ObjectGeometry, ObjectManager, ProjectileProfile, make_static_object
from src.engine.input.hit_input import HitEvent, hit_input
from src.engine.input.hit_regions import object_hit_regions
from src.engine.input.object_hit_v2223 import object_hit_registry_v2223

SHOTS_PER_PLAYER = 10
N_SNOWMEN = 5
HUD_H = 58
PROJECTILE_DIAMETER_MM = 4.5
VIEWPORT_WIDTH_MM = 900.0
RESULT_S = 1.9
CLEAR_PX = 30          # free space between targets (game px)
PENDING_TIMEOUT_S = 3.5

PROJECTILE = ProjectileProfile(profile_id="snowmen_charter", damage=1.0, penetration_power=0.0,
                               max_object_hits=1, tags=frozenset({"snowmen_charter"}))

# Pale, camera-friendly palette (green-rich; no large dark or pure-red areas)
SKY_TOP = (176, 222, 246)
SKY_LOW = (214, 238, 250)
SEA = (126, 214, 216)
SEA_LIGHT = (170, 232, 228)
SAND = (246, 228, 176)
SAND_DARK = (236, 212, 156)
INK = (70, 82, 104)
WHITE = (252, 253, 255)
SNOW_SHADE = (214, 230, 246)
CARROT = (250, 150, 70)
HUD_BG = (250, 246, 232)
GOLD = (250, 210, 80)
CANOPY_COLOURS = [((250, 150, 130), (255, 236, 214)), ((120, 200, 240), (236, 248, 255)),
                  ((130, 220, 160), (240, 255, 236)), ((245, 160, 210), (255, 238, 248)),
                  ((200, 180, 250), (246, 240, 255))]   # lilac (was yellow 250,205,90: too close to GOLD); G>=160
SIZES = {"L": (124, 10), "M": (94, 20), "S": (66, 30)}
MISS_LINES = ["Snögubbarna fnissar i skuggan", "Pang i sanden! Krabban blev rädd", "Ett moln! Det svalnade",
              "Missen hördes ända till Malmö", "Snögubbarna beställer en till drink"]
HIT_LINES = ["POFF! Parasollet flög iväg", "Solen säger tack!", "Det droppar, det droppar...",
             "Hejdå, kära vinter", "Smält som smör"]


@dataclass
class Snowman:
    sid: int
    x: float              # centre x (game px)
    ground: float         # feet y
    size: str
    colours: tuple
    golden: bool = False
    hat: int = 0
    in_sea: bool = False
    state: str = "shade"  # shade | melting | gone | arriving
    t0: float = 0.0

    @property
    def canopy_w(self) -> float:
        return SIZES[self.size][0]

    @property
    def points(self) -> int:
        return 50 if self.golden else SIZES[self.size][1]

    def canopy_rect(self):
        w = self.canopy_w
        h = w * 0.46
        body = w * 0.78
        top = self.ground - body - w * 0.32 - h
        return (self.x - w / 2, top, w, h)


@dataclass
class Pop:
    x: float
    y: float
    text: str
    colour: tuple
    t0: float


@dataclass
class Flyer:  # parasol canopy flying away after a hit
    x: float
    y: float
    w: float
    colours: tuple
    golden: bool
    vx: float
    vy: float
    spin: float
    t0: float


@dataclass
class Player:
    score: int = 0
    shots: int = 0
    heat: int = 1
    melted: int = 0
    best_heat: int = 1
    gull_hits: int = 0


def _dome_points(n=14):
    return [(0.5 + 0.5 * math.cos(a), 1.0 - math.sin(a)) for a in np.linspace(math.pi, 0.0, n)]


def _tone(freqs, dur, rate, vol=0.22, decay=6.0, noise=0.0):
    t = np.arange(int(rate * dur)) / rate
    w = sum(np.sin(2 * math.pi * f * t) for f in freqs) / max(1, len(freqs))
    if noise:
        w = (1 - noise) * w + noise * np.random.default_rng(3).uniform(-1, 1, len(t))
    w *= np.exp(-decay * t) * vol
    return (w * 32767).astype(np.int16)


def build_sounds():
    try:
        cfg = pygame.mixer.get_init()
        if not cfg or cfg[1] != -16:
            return {}
        rate, _, ch = cfg
        waves = {
            "poff": _tone([180, 90], 0.25, rate, vol=0.30, decay=14, noise=0.65),
            "sizzle": _tone([2400, 3100], 0.9, rate, vol=0.10, decay=3, noise=0.9),
            "heat": np.concatenate([_tone([f], 0.09, rate, vol=0.18, decay=8) for f in (523, 659, 784, 1046)]),
            "gull": np.concatenate([_tone([f], 0.12, rate, vol=0.22, decay=4, noise=0.2) for f in (1400, 1100, 1500)]),
            "miss": _tone([300, 240], 0.3, rate, vol=0.14, decay=7),
        }
        out = {}
        for k, w in waves.items():
            if ch == 2:
                w = np.repeat(w[:, None], 2, axis=1)
            out[k] = pygame.sndarray.make_sound(np.ascontiguousarray(w))
        return out
    except (pygame.error, RuntimeError, ValueError):
        return {}


class SnowmenCharterGame:
    # One shot at a time: an echo/impact report up to 0.45 s after the shot belongs to the same shot
    # (src/engine/detection_needs.py; measured 2026-12-03: with the 0.15 s default every shot with a 0.25 s echo
    # was lost).
    shot_pair_s = 0.45
    owns_hit_presentation = True
    colorsafe = "off"          # own pale palette (docs/COLORSAFE.md)
    board_audit_managed = True # audits before the first and after the last shot (not on scene enter/exit)

    def __init__(self, game_root: str, viewport: pygame.Rect) -> None:
        del game_root
        self.viewport = viewport.copy()
        self.W, self.H = self.viewport.w, self.viewport.h
        self.rng = seeded_rng("snowmen_charter")
        self.manager = ObjectManager()
        self.owner = f"snowmen:{id(self)}"
        self.round_token = 0
        self.players = [Player(), Player()]
        self.n_players = 1
        self.current = 0
        self.phase = "intro"           # intro | audit | live | result | game_over
        self._audit_label = None       # pending board audit label (opt-in SKJUTBANA_BOARD_AUDIT=1)
        self._audit_started = False
        self.phase_until = 0.0
        self.snowmen: list[Snowman] = []
        self.gull = (0.0, 0.0)
        self._next_sid = 1
        self.pops: list[Pop] = []
        self.flyers: list[Flyer] = []
        self.steam: list[list[float]] = []
        self.message = ""
        self.message_colour = INK
        self._bg = None
        self._fonts = {}
        self._sounds = {}
        self._subscribed = False
        self._seen = set()
        self._pending = {}             # shot_id -> peak_ts
        self._live_presented_ts = None
        self._last_render_live = False

    # ------------------------------------------------------------------ lifecycle
    def on_enter(self) -> None:
        f = pygame.font.Font
        self._fonts = dict(huge=f(None, 86), big=f(None, 52), mid=f(None, 32), small=f(None, 24), tiny=f(None, 19))
        self._sounds = build_sounds()
        if not self._subscribed:
            event_bus.subscribe(self._on_object_event)
            hit_input.subscribe(self._on_hit)
            self._subscribed = True
        self._new_game()
        self.phase = "intro"

    def on_exit(self) -> None:
        self._retire("game_exit")
        if self._subscribed:
            event_bus.unsubscribe(self._on_object_event)
            hit_input.unsubscribe(self._on_hit)
            self._subscribed = False

    def _retire(self, reason):
        try:
            object_hit_registry_v2223.cancel_object_queries(self.owner, reason)
        except Exception:
            pass
        self._pending.clear()
        self._live_presented_ts = None

    # ------------------------------------------------------------------ layout
    def _new_game(self):
        self.players = [Player(), Player()]
        self.current = 0
        self.snowmen = []
        self.pops.clear(); self.flyers.clear(); self.steam.clear()
        for _ in range(N_SNOWMEN):
            self._spawn_snowman(arriving=False)
        self._place_gull()
        self._rebuild_objects()
        self.message = ""

    def _touch_radius(self) -> float:
        return 0.5 * PROJECTILE_DIAMETER_MM * self.W / VIEWPORT_WIDTH_MM

    def _free_spot(self, size):
        w = SIZES[size][0]
        for _ in range(400):
            in_sea = self.rng.random() < 0.25
            ground = self.rng.uniform(self.H * 0.43, self.H * 0.47) if in_sea else self.rng.uniform(self.H * 0.62, self.H * 0.97)
            x = self.rng.uniform(w / 2 + 12, self.W - w / 2 - 12)
            probe = Snowman(0, x, ground, size, CANOPY_COLOURS[0])
            cx, cy, cw, ch = probe.canopy_rect()
            if cy < HUD_H + 8:
                continue
            if cx < 175 and cy < HUD_H + 135:      # keep the sun free
                continue
            mine = self._footprint(probe)
            ok = not any(mine.colliderect(self._footprint(s)) for s in self.snowmen if s.state != "gone")
            ok = ok and not mine.colliderect(self._gull_rect().inflate(CLEAR_PX, CLEAR_PX))
            if ok:
                return x, ground, in_sea
        return None

    def _spawn_snowman(self, arriving=True):
        size = self.rng.choice(["L", "M", "M", "S", "S"])
        spot = self._free_spot(size)
        if spot is None:
            size, spot = "S", self._free_spot("S")
        if spot is None:          # beach full: never place overlapping targets
            return
        x, ground, in_sea = spot
        s = Snowman(self._next_sid, x, ground, size, self.rng.choice(CANOPY_COLOURS),
                    golden=self.rng.random() < 0.12, hat=self.rng.randrange(3), in_sea=in_sea,
                    state="arriving" if arriving else "shade", t0=time.monotonic())
        self._next_sid += 1
        self.snowmen.append(s)

    def _footprint(self, s):
        # canopy + body, inflated: OBJECT search crops of two targets must never overlap (else the engine abstains)
        x, y, w, h = s.canopy_rect()
        return pygame.Rect(int(x), int(y), int(w), int(s.ground - y)).inflate(CLEAR_PX, CLEAR_PX)

    def _gull_rect(self, pos=None):
        gx, gy = pos or self.gull
        return pygame.Rect(int(gx - 34), int(gy - 58), 68, 58)

    def _place_gull(self):
        live = [self._footprint(s) for s in self.snowmen if s.state not in ("gone", "melting")]
        for _ in range(300):
            pos = (self.rng.uniform(70, self.W - 70), self.rng.uniform(self.H * 0.62, self.H * 0.94))
            if not any(self._gull_rect(pos).inflate(CLEAR_PX, CLEAR_PX).colliderect(r) for r in live):
                self.gull = pos
                return
        self.gull = (-500.0, -500.0) if live else (self.W - 70, self.H * 0.9)   # no safe spot: Mats takes a break

    def _rebuild_objects(self):
        self.manager = ObjectManager()
        r = self._touch_radius()
        dome = HitShapeSpec.polygon(_dome_points())
        for s in self.snowmen:
            if s.state not in ("shade", "arriving"):
                continue
            x, y, w, h = s.canopy_rect()
            obj = make_static_object(f"parasol_{s.sid}", ObjectGeometry(x, y, w, h), role="target",
                                     shape=replace(dome, touch_radius=r), tags={"parasol"})
            obj.metadata.update(snow_owner=self.owner, snow_round=self.round_token, snowman=s.sid)
            self.manager.add(obj)
        gx, gy = self.gull
        if gx < 0:
            return
        gull = make_static_object("gull_mats", ObjectGeometry(gx - 34, gy - 58, 68, 58), role="target",
                                  shape=replace(HitShapeSpec.ellipse(x=0.05, y=0.05, width=0.9, height=0.9), touch_radius=r),
                                  tags={"gull"})
        gull.metadata.update(snow_owner=self.owner, snow_round=self.round_token, gull=True)
        self.manager.add(gull)
        self._log_layout()

    def _log_layout(self):
        """One line per layout: object id, game rect, canopy colour (analysis of misses by colour later)."""
        try:
            rows = []
            for s in self.snowmen:
                if s.state in ("shade", "arriving"):
                    x, y, w, h = s.canopy_rect()
                    rows.append(dict(id=f"parasol_{s.sid}", rect=[round(x, 1), round(y, 1), round(w, 1), round(h, 1)],
                                     colour=list(GOLD if s.golden else s.colours[0]), golden=bool(s.golden), size=s.size))
            if self.gull[0] >= 0:
                rows.append(dict(id="gull_mats", rect=[round(self.gull[0] - 34, 1), round(self.gull[1] - 58, 1), 68, 58]))
            print("[SNOWMEN-LAYOUT] " + json.dumps(dict(round=self.round_token, objects=rows)), flush=True)
        except Exception:
            pass

    # ------------------------------------------------------------------ engine hooks
    def get_hit_regions(self):
        if self.phase != "live":
            return ()
        regions = self.manager.get_hit_regions()
        return object_hit_regions(regions, top_k=3, owner=self.owner, evidence_method="dense",
                                  surface_after_ts=self._live_presented_ts, require_presented_surface=True)

    def on_object_shot_frozen(self, snapshot):
        if self.phase == "live":
            self._pending[snapshot.shot_id] = time.monotonic()

    def on_frame_presented(self, timestamp):
        if self._last_render_live and self._live_presented_ts is None:
            self._live_presented_ts = timestamp

    @property
    def shot_critical_updates_required(self):
        return self.phase == "result"

    def _on_object_event(self, message):
        if message.get("event") != "physical.object_result":
            return
        d = message.get("data") or {}
        if d.get("final", True) is not True:
            return
        sid = int(d.get("shot_id", 0) or 0)
        if sid in self._seen or sid not in self._pending:
            return
        self._seen.add(sid)
        self._pending.pop(sid, None)
        if self.phase != "live":
            return
        resolution, hypothesis = self.manager.resolve_object_query(d, PROJECTILE)
        hit_ids = [] if resolution is None else [i.object_id for i in resolution.interactions]
        xy = None if hypothesis is None else hypothesis.get("game_xy")
        self._apply(hit_ids, xy, sid)

    def _on_hit(self, hit: HitEvent) -> None:
        # Physical HitEvents are diagnostics here (OBJECT results decide); mouse/simulated hits play directly.
        if not getattr(hit, "is_simulated", False) or self.phase != "live":
            return
        res = self.manager.resolve_hit(hit, PROJECTILE)
        self._apply([i.object_id for i in res.interactions], (hit.game_x, hit.game_y), None)

    # ------------------------------------------------------------------ rules
    def _play(self, key, sid):
        snd = self._sounds.get(key)
        if snd is not None:
            try:
                audio_peak_detector.play_feedback(snd, owner=self.owner, shot_id=int(sid or 0), cue=key)
            except Exception:
                pass

    def _apply(self, hit_ids, xy, sid):
        now = time.monotonic()
        p = self.players[self.current]
        p.shots += 1
        parasol = next((h for h in hit_ids if h.startswith("parasol_")), None)
        gull = "gull_mats" in hit_ids
        px, py = xy if xy else (self.W / 2, self.H / 2)
        if parasol:
            s = next((m for m in self.snowmen if f"parasol_{m.sid}" == parasol), None)
            if s is not None:
                gained = s.points * p.heat
                p.score += gained
                p.melted += 1
                x, y, w, h = s.canopy_rect()
                side = -1 if px > s.x else 1
                self.flyers.append(Flyer(x + w / 2, y + h / 2, w, s.colours, s.golden, side * self.rng.uniform(160, 260),
                                         -self.rng.uniform(260, 360), side * self.rng.uniform(300, 600), now))
                s.state, s.t0 = "melting", now
                self.pops.append(Pop(s.x, y - 10, f"+{gained}" + (f"  x{p.heat}" if p.heat > 1 else ""), (60, 150, 90), now))
                self.message = ("GULDPARASOLL! " if s.golden else "") + self.rng.choice(HIT_LINES)
                self.message_colour = (60, 140, 80)
                self._play("poff", sid); self._play("sizzle", sid)
                if p.heat < 3:
                    p.heat += 1
                    self._play("heat", sid)
                p.best_heat = max(p.best_heat, p.heat)
        elif gull:
            p.score -= 30
            p.heat = 1
            p.gull_hits += 1
            gx, gy = self.gull
            self.pops.append(Pop(gx, gy - 70, "-30 INTE MÅSEN!", (200, 90, 90), now))
            self.message = "Måsen Mats tappade glassen. Alla buar."
            self.message_colour = (190, 90, 90)
            self._play("gull", sid)
        else:
            p.heat = 1
            self.pops.append(Pop(px, py - 20, "miss", (120, 130, 150), now))
            self.message = self.rng.choice(MISS_LINES)
            self.message_colour = (110, 120, 140)
            self._play("miss", sid)
        self.phase = "result"
        self.phase_until = now + RESULT_S
        self._live_presented_ts = None
        print(f"[SNOWMEN] player={self.current + 1} shot={p.shots} sid={sid} hit={hit_ids} xy={xy} "
              f"score={p.score} heat=x{p.heat}", flush=True)

    def _end_result(self):
        # replace melted snowmen, maybe move the gull, rebuild a static baseline for the next shot
        self.snowmen = [s for s in self.snowmen if s.state not in ("melting", "gone")]
        for _ in range(N_SNOWMEN - len(self.snowmen)):
            self._spawn_snowman(arriving=False)
        total = sum(pl.shots for pl in self.players[:self.n_players])
        if total % 3 == 0:
            self._place_gull()
        self.flyers.clear(); self.pops.clear(); self.steam.clear()
        self.round_token += 1
        self._rebuild_objects()
        if all(pl.shots >= SHOTS_PER_PLAYER for pl in self.players[:self.n_players]):
            self.phase = "game_over"
            self.message = ""
            if _audit_enabled():              # white board photo after the last shot -> automatic truth
                self._audit_label = "round_end"
            return
        if self.n_players == 2:
            other = 1 - self.current
            if self.players[other].shots < SHOTS_PER_PLAYER:
                self.current = other
        self.phase = "live"
        self.message = ""

    # ------------------------------------------------------------------ loop
    @property
    def voice_commands(self):
        if self.phase in ("intro", "game_over"):
            return {"starta": "return", "en spelare": "1", "två spelare": "2"}
        return {"börja om": "restart:n"}

    def handle_event(self, event):
        if event.type != pygame.KEYDOWN:
            return None
        if self.phase in ("intro", "game_over"):
            if event.key == pygame.K_1:
                self.n_players = 1
            elif event.key == pygame.K_2:
                self.n_players = 2
            elif event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_n):
                self._retire("new_game")
                self._new_game()
                self.phase = "live"
                if _audit_enabled():          # opt-in real-session mode: white board photo before the 1st shot
                    self.phase = "audit"
                    self._audit_label = "round_start"
        elif event.key == pygame.K_n:
            self._retire("new_game")
            self._new_game()
            self.phase = "intro"
        return None

    def update(self, dt):
        now = time.monotonic()
        if self._audit_label is not None:     # board audit (src/engine/board_audit.py), measurement only
            from src.engine.board_audit import board_audit
            if not self._audit_started:
                if board_audit.request(self._audit_label, viewport=(float(self.viewport.w), float(self.viewport.h))).get("started"):
                    self._audit_started = True
            elif board_audit.state == "idle":
                self._audit_label, self._audit_started = None, False
                if self.phase == "audit":
                    self.phase = "live"
        if self.phase == "live":
            for sid, t in list(self._pending.items()):
                if now - t > PENDING_TIMEOUT_S:       # no object result: count as a miss, never hang
                    self._pending.pop(sid, None)
                    self._seen.add(sid)
                    self._apply([], None, sid)
                    self.message = "Ingen träff hittad - skottet räknas som miss"
        elif self.phase == "result":
            for s in self.snowmen:
                if s.state == "melting" and self.rng.random() < 0.5:
                    x, y, w, h = s.canopy_rect()
                    self.steam.append([s.x + self.rng.uniform(-20, 20), s.ground - 30, now])
            if now >= self.phase_until:
                self._end_result()
        return None

    # ------------------------------------------------------------------ drawing
    def _background(self):
        if self._bg is not None:
            return self._bg
        W, H = self.W, self.H
        bg = pygame.Surface((W, H))
        horizon, shore = int(H * 0.36), int(H * 0.52)
        for y in range(H):
            if y < horizon:
                t = y / horizon
                c = [int(SKY_TOP[i] * (1 - t) + SKY_LOW[i] * t) for i in range(3)]
            elif y < shore:
                t = (y - horizon) / (shore - horizon)
                c = [int(SEA[i] * (1 - t) + SEA_LIGHT[i] * t) for i in range(3)]
            else:
                t = (y - shore) / (H - shore)
                c = [int(SAND[i] * (1 - t * 0.3) + SAND_DARK[i] * t * 0.3) for i in range(3)]
            pygame.draw.line(bg, c, (0, y), (W, y))
        # sun with sunglasses (top left - targets never sit there)
        sx, sy, sr = 92, HUD_H + 70, 48
        for k in range(6):
            a = k / 6 * 2 * math.pi
            pygame.draw.line(bg, (252, 226, 120), (sx + math.cos(a) * (sr + 8), sy + math.sin(a) * (sr + 8)),
                             (sx + math.cos(a) * (sr + 24), sy + math.sin(a) * (sr + 24)), 6)
        pygame.gfxdraw.filled_circle(bg, sx, sy, sr, (252, 222, 110)); pygame.gfxdraw.aacircle(bg, sx, sy, sr, (236, 196, 90))
        pygame.draw.rect(bg, (90, 100, 130), (sx - 32, sy - 10, 26, 14), border_radius=6)
        pygame.draw.rect(bg, (90, 100, 130), (sx + 6, sy - 10, 26, 14), border_radius=6)
        pygame.draw.line(bg, (90, 100, 130), (sx - 6, sy - 5), (sx + 6, sy - 5), 3)
        pygame.draw.arc(bg, (200, 130, 80), (sx - 18, sy + 2, 36, 22), math.pi * 1.1, math.pi * 1.9, 3)
        # clouds, waves, shells
        for cx, cy in ((W * 0.45, HUD_H + 40), (W * 0.78, HUD_H + 70)):
            for dx, r in ((-28, 20), (0, 28), (30, 22)):
                pygame.gfxdraw.filled_circle(bg, int(cx + dx), int(cy), r, (248, 252, 255))
        for y in range(horizon + 14, shore, 22):
            for x in range(-20, W, 64):
                pygame.draw.arc(bg, (205, 245, 240), (x + (y // 22) % 2 * 32, y, 40, 12), 0, math.pi, 2)
        rng = random.Random(7)
        for _ in range(26):
            x, y = rng.uniform(10, W - 10), rng.uniform(shore + 10, H - 6)
            pygame.draw.circle(bg, (236, 210, 160), (int(x), int(y)), rng.randint(2, 4))
        # banner plane (static decoration)
        px, py = int(W * 0.60), HUD_H + 26
        pygame.draw.line(bg, INK, (px - 40, py + 6), (px - 8, py + 6), 1)
        pygame.draw.ellipse(bg, (240, 244, 250), (px - 4, py, 46, 14)); pygame.draw.ellipse(bg, INK, (px - 4, py, 46, 14), 1)
        t = self._fonts["tiny"].render("CHARTER: KANARIEÖARNA ALL INCL.", True, (220, 110, 90))
        ban = pygame.Rect(0, 0, t.get_width() + 16, 22); ban.midright = (px - 40, py + 6)
        pygame.draw.rect(bg, (255, 250, 236), ban); pygame.draw.rect(bg, (240, 170, 120), ban, 2)
        bg.blit(t, t.get_rect(center=ban.center))
        self._bg = bg
        return bg

    def _draw_snowman(self, surf, s: Snowman, now):
        w = s.canopy_w
        scale = w / 124.0
        x, g = s.x, s.ground
        if s.state == "melting":
            k = min(1.0, (now - s.t0) / 1.4)
        else:
            k = 0.0
        if s.state == "arriving":
            s.state = "shade"
        squash = 1.0 - 0.88 * k
        r1, r2, r3 = 30 * scale, 23 * scale, 17 * scale
        if s.in_sea:   # swim ring
            pygame.draw.ellipse(surf, (250, 170, 150), (x - 40 * scale, g - 12 * scale, 80 * scale, 24 * scale))
            pygame.draw.ellipse(surf, (255, 240, 230), (x - 22 * scale, g - 6 * scale, 44 * scale, 12 * scale))
        # puddle grows while melting
        if k > 0:
            pw = (60 + 60 * k) * scale
            pygame.draw.ellipse(surf, (200, 232, 250), (x - pw / 2, g - 8 * scale, pw, 16 * scale))
        c1 = (x, g - r1 * squash)
        c2 = (x, g - (2 * r1 + r2 * 0.9) * squash)
        c3 = (x, g - (2 * r1 + 2 * r2 + r3 * 0.8) * squash)
        for (cx, cy), r in ((c1, r1), (c2, r2), (c3, r3)):
            ry = max(2, int(r * squash + r * 0.25 * k))
            pygame.gfxdraw.filled_ellipse(surf, int(cx), int(cy), int(r * (1 + 0.3 * k)), ry, WHITE)
            pygame.gfxdraw.aaellipse(surf, int(cx), int(cy), int(r * (1 + 0.3 * k)), ry, SNOW_SHADE)
        hx, hy = c3
        # face: sunglasses + carrot (+ sweat)
        pygame.draw.rect(surf, (90, 104, 130), (hx - 12 * scale, hy - 6 * scale, 10 * scale, 7 * scale), border_radius=3)
        pygame.draw.rect(surf, (90, 104, 130), (hx + 2 * scale, hy - 6 * scale, 10 * scale, 7 * scale), border_radius=3)
        pygame.draw.polygon(surf, CARROT, [(hx, hy + 1 * scale), (hx + 15 * scale, hy + 4 * scale), (hx, hy + 6 * scale)])
        pygame.draw.circle(surf, (120, 200, 250), (int(hx - 16 * scale), int(hy - 2 * scale)), max(2, int(3 * scale)))
        # buttons = hawaii flowers
        for dy in (-8, 4):
            pygame.draw.circle(surf, (245, 150, 190), (int(c2[0]), int(c2[1] + dy * scale)), max(2, int(4 * scale)))
        # hats
        if s.hat == 0:   # straw hat
            pygame.draw.ellipse(surf, (240, 210, 130), (hx - 22 * scale, hy - 20 * scale, 44 * scale, 9 * scale))
            pygame.draw.ellipse(surf, (240, 210, 130), (hx - 11 * scale, hy - 30 * scale, 22 * scale, 14 * scale))
            pygame.draw.line(surf, (240, 150, 130), (hx - 11 * scale, hy - 20 * scale), (hx + 11 * scale, hy - 20 * scale), 2)
        elif s.hat == 1:  # knotted handkerchief
            pygame.draw.ellipse(surf, (150, 205, 245), (hx - 16 * scale, hy - 24 * scale, 32 * scale, 14 * scale))
            for dx in (-15, 15):
                pygame.draw.circle(surf, (150, 205, 245), (int(hx + dx * scale), int(hy - 18 * scale)), max(2, int(3 * scale)))
        else:            # tiny party hat
            pygame.draw.polygon(surf, (250, 200, 90), [(hx - 9 * scale, hy - 15 * scale), (hx + 9 * scale, hy - 15 * scale), (hx, hy - 36 * scale)])
        if s.state == "shade":
            top_y = s.canopy_rect()[1] + s.canopy_rect()[3]
            pygame.draw.line(surf, (200, 170, 120), (x + 26 * scale, top_y), (x + 26 * scale, g + 2), max(2, int(4 * scale)))
            self._draw_canopy(surf, *s.canopy_rect(), s.colours, s.golden, angle=0)
            # small drink in hand
            pygame.draw.rect(surf, (255, 200, 120), (x - r2 - 9 * scale, c2[1] - 4 * scale, 8 * scale, 11 * scale), border_radius=2)
            pygame.draw.line(surf, (240, 120, 150), (x - r2 - 5 * scale, c2[1] - 4 * scale), (x - r2 - 1 * scale, c2[1] - 13 * scale), 2)

    def _draw_canopy(self, surf, x, y, w, h, colours, golden, angle=0.0):
        main, alt = colours if not golden else (GOLD, (255, 246, 200))
        pts = [(x + px * w, y + py * h) for px, py in _dome_points(22)]
        if angle:
            cx, cy = x + w / 2, y + h / 2
            ca, sa = math.cos(angle), math.sin(angle)
            pts = [(cx + (px - cx) * ca - (py - cy) * sa, cy + (px - cx) * sa + (py - cy) * ca) for px, py in pts]
        pygame.gfxdraw.filled_polygon(surf, pts, main)
        # stripes: alternate wedges from the top
        top = pts[len(pts) // 2]
        for i in range(0, len(pts) - 1, 4):
            wedge = [top, pts[i], pts[min(i + 2, len(pts) - 1)]]
            pygame.gfxdraw.filled_polygon(surf, wedge, alt)
        pygame.gfxdraw.aapolygon(surf, pts, INK)
        # scalloped edge
        n = 6
        for i in range(n):
            a = pts[0][0] + (pts[-1][0] - pts[0][0]) * (i + 0.5) / n, pts[0][1] + (pts[-1][1] - pts[0][1]) * (i + 0.5) / n
            pygame.gfxdraw.filled_circle(surf, int(a[0]), int(a[1]), max(3, int(w / n / 2 - 1)), main)
        if golden:
            for i in range(5):
                sx = x + w * (0.2 + 0.15 * i); sy = y + h * (0.35 + 0.1 * (i % 2))
                pygame.draw.line(surf, WHITE, (sx - 4, sy), (sx + 4, sy), 2); pygame.draw.line(surf, WHITE, (sx, sy - 4), (sx, sy + 4), 2)

    def _draw_gull(self, surf):
        gx, gy = self.gull
        if gx < 0:
            return
        pygame.draw.rect(surf, (200, 170, 120), (gx - 5, gy - 12, 10, 14))            # post
        pygame.gfxdraw.filled_ellipse(surf, int(gx), int(gy - 30), 24, 16, (246, 248, 252))
        pygame.gfxdraw.aaellipse(surf, int(gx), int(gy - 30), 24, 16, INK)
        pygame.gfxdraw.filled_circle(surf, int(gx + 16), int(gy - 46), 11, (246, 248, 252))
        pygame.gfxdraw.aacircle(surf, int(gx + 16), int(gy - 46), 11, INK)
        pygame.draw.polygon(surf, (250, 200, 80), [(gx + 25, gy - 47), (gx + 40, gy - 44), (gx + 25, gy - 41)])
        pygame.draw.circle(surf, INK, (int(gx + 19), int(gy - 49)), 2)
        pygame.draw.ellipse(surf, (190, 200, 215), (gx - 20, gy - 36, 26, 10))        # wing
        # ice cream cone in the beak
        pygame.draw.polygon(surf, (236, 190, 120), [(gx + 38, gy - 44), (gx + 48, gy - 44), (gx + 43, gy - 30)])
        pygame.gfxdraw.filled_circle(surf, int(gx + 43), int(gy - 48), 6, (250, 190, 220))
        t = self._fonts["tiny"].render("Mats", True, INK)
        surf.blit(t, t.get_rect(center=(gx, gy + 10)))

    def _draw_hud(self, surf):
        pygame.draw.rect(surf, HUD_BG, (0, 0, self.W, HUD_H))
        pygame.draw.line(surf, (230, 210, 170), (0, HUD_H), (self.W, HUD_H), 2)
        f = self._fonts
        for i in range(self.n_players):
            pl = self.players[i]
            x = 14 if i == 0 else self.W - 250
            active = i == self.current and self.phase in ("live", "result")
            col = (230, 110, 90) if active else INK
            surf.blit(f["mid"].render(f"SPELARE {i + 1}: {pl.score} p", True, col), (x, 6))
            surf.blit(f["tiny"].render(f"Skott {pl.shots}/{SHOTS_PER_PLAYER}   smälta {pl.melted}", True, INK), (x, 34))
            # heat thermometer
            tx = x + 175
            pygame.draw.rect(surf, (240, 236, 226), (tx, 34, 62, 14), border_radius=7)
            pygame.draw.rect(surf, (250, 150, 110) if pl.heat > 1 else (160, 200, 240),
                             (tx, 34, int(62 * pl.heat / 3), 14), border_radius=7)
            surf.blit(f["tiny"].render(f"x{pl.heat}", True, INK), (tx + 66, 33))
        title = f["small"].render("SNÖGUBBAR PÅ CHARTER", True, (240, 140, 110))
        surf.blit(title, title.get_rect(center=(self.W / 2, 18)))
        if self.n_players == 2 and self.phase == "live":
            m = f["tiny"].render(f"Spelare {self.current + 1} skjuter", True, (230, 110, 90))
            surf.blit(m, m.get_rect(center=(self.W / 2, 42)))

    def _panel(self, surf, lines, title):
        f = self._fonts
        imgs = [f[size].render(line, True, col) for line, size, col in lines]
        height = 84 + sum(i.get_height() + 8 for i in imgs) + 22
        box = pygame.Rect(self.W * 0.12, self.H * 0.18, self.W * 0.76, height)
        pygame.draw.rect(surf, (255, 251, 238), box, border_radius=18)
        pygame.draw.rect(surf, (240, 170, 120), box, 4, border_radius=18)
        t = f["big"].render(title, True, (235, 120, 90))
        surf.blit(t, t.get_rect(center=(box.centerx, box.y + 42)))
        y = box.y + 84
        for img in imgs:
            surf.blit(img, img.get_rect(midtop=(box.centerx, y)))
            y += img.get_height() + 8

    def render(self, screen):
        now = time.monotonic()
        surf = self._background().copy()
        for s in sorted(self.snowmen, key=lambda m: m.ground):
            self._draw_snowman(surf, s, now)
        self._draw_gull(surf)
        if self.phase == "result":
            beam = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
            for s in self.snowmen:            # the Sun finally reaches the snowman
                if s.state == "melting":
                    a = min(1.0, (now - s.t0) / 0.3)
                    pygame.draw.polygon(beam, (255, 236, 140, int(110 * a)),
                                        [(80, HUD_H + 60), (112, HUD_H + 80), (s.x + 34, s.ground), (s.x - 34, s.ground)])
            surf.blit(beam, (0, 0))
            for fl in self.flyers:
                t = now - fl.t0
                self._draw_canopy(surf, fl.x - fl.w / 2 + fl.vx * t, fl.y - fl.w * 0.23 + fl.vy * t + 420 * t * t,
                                  fl.w, fl.w * 0.46, fl.colours, fl.golden, angle=math.radians(fl.spin * t))
            for x, y, t0 in self.steam:
                a = now - t0
                if a < 1.0:
                    pygame.gfxdraw.filled_circle(surf, int(x), int(y - 60 * a), int(4 + 8 * a), (240, 246, 252))
            if self.message:   # result line in the sky, only between shots
                m = self._fonts["mid"].render(self.message, True, self.message_colour)
                box = m.get_rect(center=(self.W / 2, HUD_H + 128)).inflate(24, 12)
                pygame.draw.rect(surf, (255, 252, 240), box, border_radius=12)
                pygame.draw.rect(surf, self.message_colour, box, 2, border_radius=12)
                surf.blit(m, m.get_rect(center=box.center))
            for p in self.pops:
                a = now - p.t0
                img = self._fonts["big"].render(p.text, True, p.colour)
                surf.blit(img, img.get_rect(center=(p.x, p.y - 40 * min(a, 1.0))))
        self._draw_hud(surf)
        if self.phase == "intro":
            self._panel(surf, [
                ("Ett gäng snögubbar har bokat all inclusive på Kanarieöarna.", "small", INK),
                ("De vägrar smälta och gömmer sig under parasoller!", "small", INK),
                ("Solen har anlitat dig: skjut bort parasollen.", "small", INK),
                ("Stor 10 p  ·  Mellan 20 p  ·  Liten 30 p  ·  Guld 50 p", "small", (60, 140, 80)),
                ("Träffar i rad höjer värmen: x2, x3 VÄRMEBÖLJA", "small", (230, 120, 90)),
                ("Rör inte måsen Mats (-30)", "small", (190, 90, 90)),
                (f"{self.n_players} spelare (tryck 1/2)  ·  SPACE = starta", "mid", INK),
            ], "SNÖGUBBAR PÅ CHARTER")
        elif self.phase == "audit":
            self._panel(surf, [("Tavlan fotograferas - vänta med att skjuta", "mid", INK)], "TAVELKONTROLL")
        elif self.phase == "game_over":
            lines = []
            for i in range(self.n_players):
                pl = self.players[i]
                rank = ("SOLKUNG" if pl.score >= 300 else "VÄRMEBÖLJA" if pl.score >= 180 else
                        "LJUMMEN" if pl.score >= 80 else "KYLSKÅP")
                lines.append((f"Spelare {i + 1}: {pl.score} p  ·  {pl.melted} smälta  ·  {rank}", "mid", INK))
                if pl.gull_hits:
                    lines.append((f"(Mats fick {pl.gull_hits} skott. Han är ledsen.)", "tiny", (190, 90, 90)))
            if self.n_players == 2:
                a, b = self.players[0].score, self.players[1].score
                lines.append(("OAVGJORT!" if a == b else f"SPELARE {1 if a > b else 2} VANN SEMESTERN!", "big", (235, 120, 90)))
            lines.append(("SPACE = ny resa  ·  ESC = meny", "small", INK))
            self._panel(surf, lines, "HEMRESA!")
        screen.blit(surf, self.viewport.topleft)
        live = self.phase == "live"
        if live and not self._last_render_live:
            self._live_presented_ts = None
        self._last_render_live = live


def _audit_enabled() -> bool:
    try:
        from src.engine.board_audit import enabled
        return enabled()
    except Exception:
        return False


def create_game(game_root: str, viewport: pygame.Rect):
    return SnowmenCharterGame(game_root, viewport)
