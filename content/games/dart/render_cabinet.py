"""Dart cabinet graphics: chalkboard scoreboard door, pub wall, setup screen.

Everything here is static or cached; nothing blinks (epilepsy rule).  All
chalk content gets a fixed grain mask per panel, so redrawing never shimmers.

API
---
    render_background(size, seed=0, light_center=None) -> pygame.Surface
        Light pine panelling, luma >= 112 everywhere (misses that land on the
        wall must stay visible to the camera).  ``light_center`` (x, y) adds a
        soft warm lamp glow (brightens only).

    cab = Cabinet(rect, side="left"|"right", chalk_font=None, number_font=None, seed=0)
    cab.draw(screen, model)          # cheap: re-renders only when model changes
        model = {
            "title": "501 · Dubbel ut",
            "subtitle": "Bäst av 3 legs",           # optional
            "legs_to_win": 2,                        # optional (draws empty rings)
            "players": [
                {"name": "Jimmy", "score": 121, "legs": 1, "active": True,
                 "darts_this_turn": ["T20", "S1"], "avg": 54.3},
                ...                                  # 1..6 players
            ],
            "hint": "Kvar 121: T20 · S11 · D25",     # optional (yellow chalk box)
            "message": "Bra kastat!",                # optional (bottom line)
        }
        ``side`` is where the door sits; the hinges/wooden stile face the board.

    draw_setup(screen, rect, title, rows, footer=None, seed=0)
        Full chalkboard menu.  rows = [(label, value, selected), ...];
        ``value`` None -> plain action row (no arrows).

    find_chalk_font() -> path | None
"""

from __future__ import annotations

import math
import os
import zlib
from functools import lru_cache
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pygame

RGB = Tuple[int, int, int]

# ---------------------------------------------------------------------------
# Fonts / colours
# ---------------------------------------------------------------------------

_CHALK_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/tlwg/Purisa-Bold.ttf",
    "/usr/share/fonts/opentype/malayalam/Chilanka-Regular.otf",
    "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
)
_PRINT_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
)

CHALK_WHITE = (240, 240, 230)
CHALK_YELLOW = (252, 228, 124)
CHALK_PINK = (248, 168, 176)
CHALK_BLUE = (158, 206, 244)
CHALK_GREEN = (170, 230, 170)
CHALK_DIM = (196, 204, 198)

SLATE_BASE = (40, 60, 52)     # classic green-black chalkboard
MIN_WALL_LUMA = 112.0


def _first_existing(paths) -> Optional[str]:
    for p in paths:
        if os.path.exists(p):
            return p
    return None


def find_chalk_font() -> Optional[str]:
    """Best installed hand-written font (Purisa Bold -> Chilanka -> Ubuntu B)."""
    return _first_existing(_CHALK_FONT_CANDIDATES)


def find_print_font() -> Optional[str]:
    return _first_existing(_PRINT_FONT_CANDIDATES)


_font_cache: Dict[Tuple[Optional[str], int], pygame.font.Font] = {}


def _font(path: Optional[str], size: int) -> pygame.font.Font:
    key = (path, int(size))
    if key not in _font_cache:
        if not pygame.font.get_init():
            pygame.font.init()
        _font_cache[key] = pygame.font.Font(path, int(size))
    return _font_cache[key]


def _h(*parts) -> int:
    return zlib.crc32(repr(parts).encode("utf-8")) & 0xFFFFFFFF


# ---------------------------------------------------------------------------
# Noise helpers (numpy only)
# ---------------------------------------------------------------------------

def _value_noise(h: int, w: int, cell_y: float, cell_x: float, rng) -> np.ndarray:
    """Smooth value noise in [-1, 1] with anisotropic feature size."""
    gh = int(math.ceil(h / cell_y)) + 2
    gw = int(math.ceil(w / cell_x)) + 2
    g = rng.random((gh, gw)).astype(np.float32) * 2 - 1
    ys = np.arange(h, dtype=np.float32) / cell_y
    xs = np.arange(w, dtype=np.float32) / cell_x
    y0 = ys.astype(int)
    x0 = xs.astype(int)
    ty = ys - y0
    tx = xs - x0
    ty = ty * ty * (3 - 2 * ty)
    tx = tx * tx * (3 - 2 * tx)
    a = g[y0][:, x0]
    b = g[y0][:, x0 + 1]
    c = g[y0 + 1][:, x0]
    d = g[y0 + 1][:, x0 + 1]
    top = a + (b - a) * tx[None, :]
    bot = c + (d - c) * tx[None, :]
    return top + (bot - top) * ty[:, None]


def _fbm(h, w, cell_y, cell_x, rng, octaves=4):
    out = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for _ in range(octaves):
        out += amp * _value_noise(h, w, max(1.0, cell_y), max(1.0, cell_x), rng)
        tot += amp
        amp *= 0.5
        cell_y /= 2.0
        cell_x /= 2.0
    return out / tot


def _surf_from_rgb(rgb: np.ndarray) -> pygame.Surface:
    rgb8 = np.clip(rgb + 0.5, 0, 255).astype(np.uint8)
    s = pygame.Surface((rgb8.shape[1], rgb8.shape[0]), 0, 32)
    pygame.surfarray.blit_array(s, rgb8.transpose(1, 0, 2))
    return s


def _luma(rgb: np.ndarray) -> np.ndarray:
    return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114


# ---------------------------------------------------------------------------
# Wood
# ---------------------------------------------------------------------------

def _wood(h: int, w: int, rng, base: RGB, vertical=True, grain=26.0, ring_scale=1.0) -> np.ndarray:
    """Procedural wood grain (H, W, 3) float.  ``vertical``: grain runs along y."""
    if not vertical:
        return _wood(w, h, rng, base, True, grain, ring_scale).transpose(1, 0, 2)
    warp = _fbm(h, w, 70, 40, rng, 3) * 9.0
    xs = np.arange(w, dtype=np.float32)[None, :] + warp
    rings = np.sin(xs * (0.55 / ring_scale) + _fbm(h, w, 160, 30, rng, 2) * 5.0)
    streak = _fbm(h, w, 90, 1.6, rng, 3)
    fine = _value_noise(h, w, 24, 0.9, rng)
    v = rings * 0.35 + streak * 0.85 + fine * 0.25
    base_a = np.asarray(base, np.float32)
    dark = base_a * np.array([0.80, 0.74, 0.68], np.float32)  # latewood is warmer/darker
    t = np.clip(0.5 + 0.5 * v, 0, 1)[..., None]
    img = base_a * (1 - t) + dark * t
    img += (fine[..., None] * grain * 0.15)
    return img


# ---------------------------------------------------------------------------
# Background (pub wall)
# ---------------------------------------------------------------------------

def render_background(size: Sequence[int], seed: int = 0, light_center=None,
                      base: RGB = (222, 190, 146)) -> pygame.Surface:
    """Light vertical pine panelling, camera-safe (luma >= 112 everywhere)."""
    w, h = int(size[0]), int(size[1])
    rng = np.random.default_rng(1000 + seed)
    img = np.zeros((h, w, 3), np.float32)
    x = 0
    plank_w_choices = (92, 104, 118)
    while x < w + 1:
        pw = int(plank_w_choices[rng.integers(0, 3)])
        x0 = max(0, x - int(rng.integers(0, 40)) if x == 0 else x)
        x1 = min(w, x + pw)
        if x1 > x0:
            tone = 1.0 + rng.uniform(-0.05, 0.04)
            b = tuple(min(255, c * tone) for c in base)
            img[:, x0:x1] = _wood(h, x1 - x0, rng, b, True, ring_scale=rng.uniform(0.8, 1.4))
            # tongue & groove seam: soft groove + highlight
            if x0 > 0:
                img[:, x0 - 1] *= 0.80
                img[:, x0] *= 0.88
                if x0 + 1 < w:
                    img[:, x0 + 1] = np.minimum(255, img[:, x0 + 1] * 1.05)
        x += pw
    # occasional knots (darker, small)
    for _ in range(int(w * h / 90000) + 1):
        kx, ky = rng.uniform(0, w), rng.uniform(0, h)
        rx, ry = rng.uniform(3, 6), rng.uniform(6, 11)
        yy, xx = np.ogrid[:h, :w]
        d = ((xx - kx) / rx) ** 2 + ((yy - ky) / ry) ** 2
        img *= (1 - 0.16 * np.exp(-d * 1.2))[..., None]
    # soft top/bottom vignette, optional lamp glow
    yy = np.linspace(-1, 1, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1, 1, w, dtype=np.float32)[None, :]
    img *= (1 - 0.07 * (yy ** 2) - 0.04 * (xx ** 2))[..., None]
    if light_center is not None:
        lx, ly = light_center
        gy, gx = np.ogrid[:h, :w]
        d2 = ((gx - lx) ** 2 + (gy - ly) ** 2) / float((0.55 * max(w, h)) ** 2)
        img *= (1 + 0.10 * np.exp(-d2 * 2.5))[..., None]
    # camera safety: lift any pixel below the luma floor
    lu = _luma(img)
    lift = np.maximum(1.0, MIN_WALL_LUMA / np.maximum(lu, 1.0))
    img = np.clip(img * lift[..., None], 0, 255)
    return _surf_from_rgb(img)


# ---------------------------------------------------------------------------
# Chalkboard surface
# ---------------------------------------------------------------------------

def _chalkboard(w: int, h: int, rng, base: RGB = SLATE_BASE) -> np.ndarray:
    img = np.empty((h, w, 3), np.float32)
    img[:] = np.asarray(base, np.float32)
    # slate grain
    img += (rng.standard_normal((h, w)).astype(np.float32) * 2.2)[..., None]
    img += (_fbm(h, w, 60, 60, rng, 4) * 4.0)[..., None]
    # eraser smudges: broad horizontal swipes of chalk dust
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    dust = np.zeros((h, w), np.float32)
    for _ in range(max(3, int(w * h / 18000))):
        cx, cy = rng.uniform(0, w), rng.uniform(0, h)
        ang = rng.uniform(-0.35, 0.35)
        lx, ly = rng.uniform(40, 120), rng.uniform(10, 26)
        u = (xx - cx) * math.cos(ang) + (yy - cy) * math.sin(ang)
        v = -(xx - cx) * math.sin(ang) + (yy - cy) * math.cos(ang)
        swipe = np.exp(-(u / lx) ** 2 - (v / ly) ** 2)
        streak = 0.6 + 0.4 * _value_noise(h, w, 3.0, 40.0, rng)
        dust += swipe * streak * rng.uniform(0.4, 1.0)
    dust = np.clip(dust, 0, 1.4)
    img += (dust * 13.0)[..., None] * np.array([1.0, 1.02, 1.0], np.float32)
    # darker towards the frame (ambient occlusion)
    ex = np.minimum(xx, w - 1 - xx)
    ey = np.minimum(yy, h - 1 - yy)
    e = np.minimum(ex, ey)
    img *= (1 - 0.28 * np.exp(-e / 5.0))[..., None]
    return np.clip(img, 0, 255)


def _grain_mask(w: int, h: int, seed: int) -> np.ndarray:
    """Fixed chalk grain multiplier (H, W) in [0.3, 1]."""
    rng = np.random.default_rng(5000 + seed)
    fine = rng.random((h, w)).astype(np.float32)
    streak = _value_noise(h, w, 1.2, 5.0, rng)
    blot = _value_noise(h, w, 9, 9, rng)
    m = 0.70 + 0.30 * (fine - 0.5) * 2 * 0.9 + 0.12 * streak + 0.10 * blot
    m[fine < 0.07] *= 0.35  # pits where the slate shows through
    return np.clip(m, 0.30, 1.0)


class ChalkLayer:
    """Transparent layer that you draw chalk onto; ``finish`` applies grain."""

    def __init__(self, size, chalk_font: Optional[str], seed: int = 0):
        self.w, self.h = int(size[0]), int(size[1])
        self.surf = pygame.Surface((self.w, self.h), pygame.SRCALPHA, 32)
        self.font_path = chalk_font
        self.seed = seed

    # text ---------------------------------------------------------------
    def text_size(self, text: str, size: int) -> Tuple[int, int]:
        return _font(self.font_path, size).size(text)

    def fit_size(self, text: str, size: int, max_w: int, min_size: int = 10) -> int:
        s = int(size)
        while s > min_size and self.text_size(text, s)[0] > max_w:
            s -= 1
        return s

    def text(self, text: str, pos, size: int, color: RGB = CHALK_WHITE, anchor: str = "topleft",
             alpha: float = 1.0, tilt: bool = True, max_w: Optional[int] = None) -> pygame.Rect:
        if not text:
            return pygame.Rect(pos[0], pos[1], 0, 0)
        if max_w is not None:
            size = self.fit_size(text, size, max_w)
        spr = _chalk_text_sprite(self.font_path, text, int(size), tuple(color),
                                 (_h(text, self.seed) % 1000) / 1000.0 if tilt else 0.5)
        r = spr.get_rect(**{anchor: (int(round(pos[0])), int(round(pos[1])))})
        if alpha < 1.0:
            spr = spr.copy()
            spr.set_alpha(int(255 * alpha))
        self.surf.blit(spr, r)
        return r

    # strokes --------------------------------------------------------------
    def stroke(self, pts: Sequence[Tuple[float, float]], width: float = 2.0,
               color: RGB = CHALK_WHITE, alpha: float = 0.9, wobble: float = 0.7, seed: int = 0):
        rng = np.random.default_rng(_h(seed, self.seed, len(pts), pts[0]))
        pts = [tuple(map(float, p)) for p in pts]
        dense: List[Tuple[float, float]] = []
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            n = max(2, int(math.hypot(x1 - x0, y1 - y0) / 6))
            for i in range(n):
                t = i / n
                dense.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
        dense.append(pts[-1])
        for pas in range(2):
            jit = [(x + rng.normal(0, wobble * 0.5), y + rng.normal(0, wobble * 0.5)) for x, y in dense]
            a = int(255 * alpha * (0.85 if pas == 0 else 0.55))
            col = tuple(color) + (a,)
            if width >= 2:
                pygame.draw.lines(self.surf, col, False, jit, max(1, int(round(width - pas))))
            pygame.draw.aalines(self.surf, col, False, jit)

    def arrow(self, tip, length=16, color: RGB = CHALK_YELLOW, width=3, seed=0):
        x, y = tip
        self.stroke([(x - length, y), (x, y)], width, color, seed=seed)
        self.stroke([(x - length * 0.45, y - length * 0.4), (x, y), (x - length * 0.45, y + length * 0.4)],
                    width, color, seed=seed + 1)

    def underline(self, x0, x1, y, color: RGB = CHALK_WHITE, width=2, alpha=0.85, seed=0):
        mid = (x0 + x1) / 2
        self.stroke([(x0, y + 1), (mid, y - 1), (x1, y + 0.5)], width, color, alpha=alpha, seed=seed)

    def box(self, rect: pygame.Rect, color: RGB = CHALK_YELLOW, width=2, alpha=0.9, seed=0):
        r = pygame.Rect(rect)
        o = 2
        self.stroke([(r.left - o, r.top + 1), (r.right + o, r.top - 1)], width, color, alpha, seed=seed)
        self.stroke([(r.right + 1, r.top - o), (r.right - 1, r.bottom + o)], width, color, alpha, seed=seed + 1)
        self.stroke([(r.right + o, r.bottom), (r.left - o, r.bottom + 1)], width, color, alpha, seed=seed + 2)
        self.stroke([(r.left, r.bottom + o), (r.left + 1, r.top - o)], width, color, alpha, seed=seed + 3)

    def dot(self, center, radius, color: RGB = CHALK_WHITE, filled=True, alpha=0.95):
        k = 4
        size = int((radius + 2) * 2 * k)
        s = pygame.Surface((size, size), pygame.SRCALPHA, 32)
        pygame.draw.circle(s, tuple(color) + (int(255 * alpha),), (size // 2, size // 2), int(radius * k),
                           0 if filled else max(1, int(1.6 * k)))
        s = pygame.transform.smoothscale(s, (size // k, size // k))
        self.surf.blit(s, s.get_rect(center=(int(round(center[0])), int(round(center[1])))))

    def triangle(self, center, size, direction, color: RGB = CHALK_WHITE, alpha=0.9, seed=0):
        x, y = center
        d = 1 if direction > 0 else -1
        pts = [(x - d * size * 0.45, y - size * 0.6), (x + d * size * 0.55, y), (x - d * size * 0.45, y + size * 0.6)]
        self.stroke(pts + [pts[0]], 2.4, color, alpha, seed=seed)

    # finish ---------------------------------------------------------------
    def finish(self, grain: Optional[np.ndarray] = None) -> pygame.Surface:
        if grain is None:
            grain = _grain_mask(self.w, self.h, self.seed)
        a = pygame.surfarray.pixels_alpha(self.surf)
        a[:] = (a.astype(np.float32) * grain.T).astype(np.uint8)
        del a
        return self.surf


@lru_cache(maxsize=256)
def _chalk_text_sprite(font_path, text: str, size: int, color: RGB, jitter: float) -> pygame.Surface:
    """Chalk text: soft dust halo + slightly tilted glyphs (deterministic)."""
    f = _font(font_path, size)
    base = f.render(text, True, color)
    tilt = (jitter - 0.5) * 2.0  # degrees, +-1
    base = pygame.transform.rotozoom(base, tilt, 1.0)
    w, h = base.get_width() + 4, base.get_height() + 4
    out = pygame.Surface((w, h), pygame.SRCALPHA, 32)
    # dust halo: blurred copy at low alpha
    halo = pygame.transform.smoothscale(base, (max(1, base.get_width() // 3), max(1, base.get_height() // 3)))
    halo = pygame.transform.smoothscale(halo, (base.get_width(), base.get_height()))
    halo.set_alpha(70)
    out.blit(halo, (2, 2))
    # second pass slightly offset = thick, rough chalk edge
    ghost = base.copy()
    ghost.set_alpha(110)
    out.blit(ghost, (3, 2))
    out.blit(base, (2, 2))
    ink = out.get_bounding_rect(min_alpha=24)
    if ink.w and ink.h:
        out = out.subsurface(ink.inflate(2, 2).clip(out.get_rect())).copy()
    return out


# ---------------------------------------------------------------------------
# Frame, hinges, tray
# ---------------------------------------------------------------------------

FRAME_WOOD = (150, 96, 56)


def _bevel_frame(surf: pygame.Surface, rect: pygame.Rect, inner: pygame.Rect, rng):
    """Paint a wooden frame (grain runs along each member) with bevels."""
    w, h = rect.size
    vert = _wood(h, w, rng, FRAME_WOOD, True, ring_scale=0.7)
    hori = _wood(h, w, rng, FRAME_WOOD, False, ring_scale=0.7)
    img = vert.copy()
    ix0, iy0 = inner.left - rect.left, inner.top - rect.top
    ix1, iy1 = inner.right - rect.left, inner.bottom - rect.top
    yy, xx = np.mgrid[:h, :w]
    # top/bottom members use horizontal grain (mitred corners)
    top = (yy < iy0) & (xx - 0 >= yy) & ((w - 1 - xx) >= yy)
    bot = (yy >= iy1) & (xx >= (h - 1 - yy)) & ((w - 1 - xx) >= (h - 1 - yy))
    img[top | bot] = hori[top | bot]
    # bevel: light on top/left outer edges, dark at inner edge
    d_out = np.minimum.reduce([xx, yy, w - 1 - xx, h - 1 - yy]).astype(np.float32)
    lit = np.where((xx < w / 2) & (yy < h / 2), 1.0, 0.6)
    img *= (1 + 0.18 * np.exp(-d_out / 1.6) * lit)[..., None]
    di = np.maximum.reduce([ix0 - xx, xx - (ix1 - 1), iy0 - yy, yy - (iy1 - 1)]).astype(np.float32)
    img *= (1 - 0.35 * np.exp(-np.maximum(di, 0) / 1.8))[..., None]
    # mitre lines
    mitre = ((np.abs(xx - yy) < 0.8) | (np.abs((w - 1 - xx) - yy) < 0.8) |
             (np.abs(xx - (h - 1 - yy)) < 0.8) | (np.abs((w - 1 - xx) - (h - 1 - yy)) < 0.8))
    frame_zone = (xx < ix0) | (xx >= ix1) | (yy < iy0) | (yy >= iy1)
    img[mitre & frame_zone] *= 0.78
    return np.clip(img, 0, 255), frame_zone


def _draw_hinge(surf: pygame.Surface, x: int, y: int, h: int, knuckle_right: bool):
    """Brass butt hinge: leaf on the frame + knuckle on the edge."""
    leaf = pygame.Rect(0, 0, 9, h)
    if knuckle_right:
        leaf.topright = (x - 1, y)
    else:
        leaf.topleft = (x + 2, y)
    pygame.draw.rect(surf, (178, 140, 62), leaf, border_radius=2)
    pygame.draw.rect(surf, (214, 182, 98), leaf.inflate(-3, -3), border_radius=2)
    pygame.draw.line(surf, (236, 210, 140), leaf.topleft, (leaf.left, leaf.bottom - 1))
    for sy in (leaf.top + 6, leaf.centery, leaf.bottom - 7):
        cx = leaf.centerx
        pygame.draw.circle(surf, (150, 118, 52), (cx, sy), 2)
        pygame.draw.line(surf, (110, 86, 40), (cx - 1, sy), (cx + 1, sy))
    # knuckle: cylinder with highlight
    kx = x - 1 if knuckle_right else x - 2
    kn = pygame.Rect(kx, y - 2, 4, h + 4)
    pygame.draw.rect(surf, (160, 124, 52), kn, border_radius=2)
    pygame.draw.line(surf, (246, 224, 156), (kn.left + 1, kn.top + 1), (kn.left + 1, kn.bottom - 2))
    for seg in range(1, 4):
        yy = kn.top + seg * kn.height // 4
        pygame.draw.line(surf, (120, 92, 40), (kn.left, yy), (kn.right - 1, yy))


def _draw_tray(surf: pygame.Surface, rect: pygame.Rect, rng):
    """Chalk ledge with a chalk stick and a felt eraser."""
    tray = _surf_from_rgb(_wood(rect.h, rect.w, rng, (170, 112, 66), False, ring_scale=0.6))
    surf.blit(tray, rect)
    pygame.draw.line(surf, (214, 160, 108), rect.topleft, (rect.right - 1, rect.top))
    pygame.draw.line(surf, (96, 60, 34), (rect.left, rect.bottom - 1), (rect.right - 1, rect.bottom - 1))
    # chalk stick
    cs = pygame.Rect(rect.left + rect.w * 0.18, rect.top - 3, 26, 6)
    pygame.draw.rect(surf, (210, 210, 200), cs.move(1, 1), border_radius=3)
    pygame.draw.rect(surf, (246, 246, 238), cs, border_radius=3)
    pygame.draw.line(surf, (255, 255, 255), (cs.left + 3, cs.top + 1), (cs.right - 4, cs.top + 1))
    # eraser: wooden back + grey felt
    er = pygame.Rect(rect.right - rect.w * 0.18 - 44, rect.top - 9, 44, 12)
    pygame.draw.rect(surf, (88, 70, 52), er.move(1, 2), border_radius=2)
    pygame.draw.rect(surf, (196, 150, 96), er, border_radius=2)
    pygame.draw.rect(surf, (226, 186, 130), er.inflate(-4, -6).move(0, -2), border_radius=2)
    felt = pygame.Rect(er.left, er.bottom - 4, er.w, 4)
    pygame.draw.rect(surf, (138, 138, 136), felt)
    pygame.draw.line(surf, (200, 200, 196), (felt.left, felt.bottom), (felt.right - 1, felt.bottom))


# ---------------------------------------------------------------------------
# Cabinet door (scoreboard)
# ---------------------------------------------------------------------------

def _fmt_avg(v) -> str:
    if v is None:
        return ""
    return f"Snitt {float(v):.1f}".replace(".", ",")


class Cabinet:
    """One open cabinet door with a chalkboard scoreboard.

    rect: screen rect of the door (e.g. 215 x 580).  side: 'left' or 'right'
    (where the door is); the hinge stile faces the board.
    """

    FRAME = 12
    STILE = 16  # hinge-side member is a bit wider

    def __init__(self, rect, side: str = "left", chalk_font: Optional[str] = None,
                 number_font: Optional[str] = None, seed: int = 0,
                 slate: RGB = SLATE_BASE):
        self.rect = pygame.Rect(rect)
        assert side in ("left", "right")
        self.side = side
        self.chalk_font = chalk_font or find_chalk_font()
        self.number_font = number_font or self.chalk_font
        self.seed = seed
        self.slate = slate
        self._static: Optional[pygame.Surface] = None
        self._shadow: Optional[pygame.Surface] = None
        self._content_key = None
        self._content: Optional[pygame.Surface] = None
        self._ghosts: Dict[str, List[str]] = {}
        self._last_scores: Dict[str, str] = {}
        w, h = self.rect.size
        f, st = self.FRAME, self.STILE
        if side == "left":   # hinge stile on the right (towards the board)
            self.inner = pygame.Rect(f, f, w - f - st, h - 2 * f - 14)
        else:
            self.inner = pygame.Rect(st, f, w - f - st, h - 2 * f - 14)
        self.tray = pygame.Rect(self.inner.left - 3, self.inner.bottom, self.inner.w + 6, 14)
        self._grain = _grain_mask(self.inner.w, self.inner.h, seed)

    # static door ---------------------------------------------------------
    def _build_static(self):
        rng = np.random.default_rng(300 + self.seed)
        w, h = self.rect.size
        frame_img, zone = _bevel_frame(None, pygame.Rect(0, 0, w, h), self.inner.union(self.tray), rng)
        board = _chalkboard(self.inner.w, self.inner.h, rng, self.slate)
        img = frame_img.copy()
        img[self.inner.top:self.inner.bottom, self.inner.left:self.inner.right] = board
        s = _surf_from_rgb(img)
        _draw_tray(s, self.tray, rng)
        # faint old chalk ghosts (erased tallies / numbers) for realism
        ghost = ChalkLayer(self.inner.size, self.chalk_font, self.seed + 99)
        grng = np.random.default_rng(77 + self.seed)
        for _ in range(7):
            txt = str(int(grng.integers(2, 501)))
            ghost.text(txt, (grng.uniform(0, self.inner.w - 40), grng.uniform(0, self.inner.h - 40)),
                       int(grng.integers(22, 44)), CHALK_WHITE, alpha=0.035)
        s.blit(ghost.finish(self._grain), self.inner.topleft)
        # hinges on the board-facing edge
        hx = w if self.side == "left" else 0
        for fy in (0.16, 0.80):
            _draw_hinge(s, hx if self.side == "left" else 2, int(h * fy), 40, self.side == "left")
        self._static = s.convert() if pygame.display.get_init() and pygame.display.get_surface() else s
        # soft shadow cast onto the wall on the board side (light, <= 16 %)
        sw = 10
        sh = pygame.Surface((sw, h), pygame.SRCALPHA, 32)
        for i in range(sw):
            a = int(40 * (1 - i / sw) ** 2)
            x = i if self.side == "left" else sw - 1 - i
            pygame.draw.line(sh, (0, 0, 0, a), (x, 0), (x, h - 1))
        self._shadow = sh

    # content ---------------------------------------------------------------
    def _track_ghosts(self, players):
        for p in players:
            name = str(p.get("name", ""))
            sc = str(p.get("score", ""))
            prev = self._last_scores.get(name)
            if prev is not None and prev != sc:
                g = self._ghosts.setdefault(name, [])
                g.append(prev)
                del g[:-1]
            self._last_scores[name] = sc

    def _build_content(self, model: dict) -> pygame.Surface:
        L = ChalkLayer(self.inner.size, self.chalk_font, self.seed)
        W, H = self.inner.size
        pad = 9
        y = 6
        title = str(model.get("title", ""))
        if title:
            r = L.text(title, (W // 2, y), 28, CHALK_WHITE, anchor="midtop", max_w=W - 2 * pad)
            L.underline(pad + 6, W - pad - 6, r.bottom + 4, CHALK_WHITE, 2, 0.75, seed=1)
            y = r.bottom + 10
        sub = model.get("subtitle")
        if sub:
            r = L.text(str(sub), (W // 2, y + 2), 19, CHALK_DIM, anchor="midtop", max_w=W - 2 * pad)
            y = r.bottom + 4
        y += 4

        hint = model.get("hint")
        msg = model.get("message")
        bottom = H - 24  # keep clear of the chalk/eraser on the tray (text was cut on the wall, 2026-11-26)
        if msg:
            # all text must be visible (Jimmy 2026-11-27): a message too wide even at the minimum size wraps to
            # two lines instead of being cut at the chalkboard edges ("Markera tavlan. Därefter Spelare 1")
            msg, mw = str(msg), W - 2 * pad - 8
            lines = [msg]
            if L.text_size(msg, 16)[0] > mw and " " in msg:
                words = msg.split(" ")
                cut = min(range(1, len(words)), key=lambda i: max(L.text_size(" ".join(words[:i]), 16)[0],
                                                                  L.text_size(" ".join(words[i:]), 16)[0]))
                lines = [" ".join(words[:cut]), " ".join(words[cut:])]
            ms = min(L.fit_size(ln, 24, mw, 11) for ln in lines)
            for ln in reversed(lines):
                r = L.text(ln, (W // 2, bottom), ms, CHALK_PINK, anchor="midbottom")
                bottom = r.top - 2
        if hint:
            lines = _wrap_hint(str(hint))
            hs = min(L.fit_size(ln, 25, W - 2 * pad - 10, 14) for ln in lines)
            lh = int(hs * 1.35)
            box_h = lh * len(lines) + 10
            box = pygame.Rect(pad, bottom - box_h - 2, W - 2 * pad, box_h)
            L.box(box, CHALK_YELLOW, 2, 0.8, seed=11)
            for i, ln in enumerate(lines):
                L.text(ln, (box.centerx, box.top + 4 + i * lh), hs, CHALK_YELLOW, anchor="midtop")
            bottom = box.top - 8

        players = list(model.get("players", []))[:6]
        if model.get("mode") == "cricket" and players and players[0].get("marks") is not None:
            bottom = self._draw_cricket(L, players, pad, W, bottom)
            if (bottom - y) / len(players) < 50:
                active = next((p for p in players if p.get("active")), None)
                if active:
                    darts = (list(active.get("darts_this_turn") or []) + ["–"] * 3)[:3]
                    r = L.text(" · ".join(darts), (W // 2, bottom), 18, CHALK_YELLOW,
                               anchor="midbottom", max_w=W - 2 * pad)
                    bottom = r.top - 6
        n = max(1, len(players))
        avail = bottom - y
        row_h = avail / n
        legs_to_win = model.get("legs_to_win")
        for i, p in enumerate(players):
            top = y + i * row_h
            self._draw_player(L, p, pygame.Rect(0, int(top), W, int(row_h)), pad, legs_to_win, n, i)
            if i < n - 1:
                yy = int(top + row_h) - 1
                L.stroke([(pad + 4, yy), (W - pad - 4, yy + 0.5)], 1.5, CHALK_WHITE, alpha=0.30, seed=40 + i)
        return L.finish(self._grain)

    def _draw_cricket(self, L: ChalkLayer, players, pad: int, W: int, bottom: int) -> int:
        """Cricket marks table (2026-11-27: the marks were scored but never shown): rows 20..15 and B, one column
        per player, chalk / X and circled X; the active player's column in yellow, numbers closed by all dimmed."""
        nums = (20, 19, 18, 17, 16, 15, 25)
        n = len(players)
        lab_w = 34
        col_w = min(40.0, (W - 2 * pad - lab_w) / n)
        rh = 19 if n <= 4 else 17
        top = bottom - rh * (len(nums) + 1) - 4
        x_lab = pad + 4
        x_col0 = pad + lab_w + (W - 2 * pad - lab_w - col_w * n) / 2
        for j, p in enumerate(players):
            cx = x_col0 + (j + 0.5) * col_w
            act = bool(p.get("active"))
            L.text(str(j + 1), (cx, top + rh / 2), 17, CHALK_YELLOW if act else CHALK_DIM, anchor="center")
        for i, num in enumerate(nums):
            cy = top + (i + 1.5) * rh
            marks = [min(3, int((p.get("marks") or {}).get(num, (p.get("marks") or {}).get(str(num), 0)) or 0))
                     for p in players]
            closed_all = all(m >= 3 for m in marks)
            L.text("B" if num == 25 else str(num), (x_lab, cy), 18, CHALK_DIM if closed_all else CHALK_WHITE,
                   anchor="midleft", alpha=0.5 if closed_all else 0.95)
            for j, (p, m) in enumerate(zip(players, marks)):
                cx = x_col0 + (j + 0.5) * col_w
                col = CHALK_YELLOW if p.get("active") else CHALK_WHITE
                a = 0.5 if closed_all else 0.95
                cell = min(rh, col_w)
                h = cell * 0.30
                if m >= 1:
                    L.stroke([(cx - h, cy + h), (cx + h, cy - h)], 2.2, col, a, seed=200 + i * 7 + j)
                if m >= 2:
                    L.stroke([(cx - h, cy - h), (cx + h, cy + h)], 2.2, col, a, seed=300 + i * 7 + j)
                if m >= 3:
                    L.dot((cx, cy), cell * 0.46, col, filled=False, alpha=a)
        L.stroke([(pad + 4, top - 3), (W - pad - 4, top - 2.5)], 1.5, CHALK_WHITE, alpha=0.30, seed=99)
        return int(top - 8)

    def _draw_player(self, L: ChalkLayer, p: dict, row: pygame.Rect, pad: int, legs_to_win, n: int, idx: int):
        """One scoreboard row.  Text sprites are ink-cropped, so anchors are optical."""
        W = row.w
        active = bool(p.get("active"))
        name = str(p.get("name", f"Spelare {idx + 1}"))
        score = str(p.get("score", ""))
        darts = [str(d) for d in (p.get("darts_this_turn") or [])]
        avg = _fmt_avg(p.get("avg"))
        legs = int(p.get("legs", 0) or 0)
        total_legs = min(5, max(legs, int(legs_to_win or 0)))
        col_name = CHALK_YELLOW if active else CHALK_WHITE
        a = 1.0 if active else 0.80
        x0 = pad + 16                     # room for the active arrow
        x1 = W - pad
        big = row.h >= 150          # 2026-11-26: 3 players (~133 px rows) overlapped "Snitt" with the next name
        ghosts = self._ghosts.get(name, [])

        def legs_dots(x_right, cy):
            x = x_right - 4
            for li in range(total_legs - 1, -1, -1):
                won = li < legs
                L.dot((x, cy), 4.2 if won else 3.8, CHALK_GREEN if won else CHALK_DIM, filled=won, alpha=0.9 * a)
                x -= 11
            return x + 4

        if big:
            ns = 26
            legs_w = total_legs * 11 + 6 if total_legs else 0
            name_max = x1 - x0 - legs_w
            ns = L.fit_size(name, ns, name_max, 14)
            nm = name if L.text_size(name, ns)[0] <= name_max else _ellipsize(L, name, ns, name_max)
            nr = L.text(nm, (x0, row.top + 8), ns, col_name, alpha=a)
            if total_legs:
                legs_dots(x1, nr.centery)
            ss = int(min(84, row.h * 0.46))
            ss = L.fit_size(score, ss, x1 - x0 - 6, 28)          # 3-digit scores must not run into the frame
            sy = nr.bottom + 10
            for g in ghosts:
                L.text(g, (x0 + 4, sy + 3), ss, CHALK_WHITE, alpha=0.09, tilt=False)
            sr = L.text(score, (x0, sy), ss, CHALK_WHITE, alpha=a)
            if active:
                L.arrow((x0 - 5, nr.centery), 13, CHALK_YELLOW, 3, seed=idx * 7)
                L.underline(x0, nr.right, nr.bottom + 4, CHALK_YELLOW, 2, 0.85, seed=idx * 3 + 1)
            ty = sr.bottom + 12
            if active:
                # three chalk-drawn slots for this turn's darts
                slot_w = (x1 - x0) / 3.0
                for si in range(3):
                    sx = x0 + si * slot_w
                    box = pygame.Rect(int(sx + 2), int(ty), int(slot_w - 6), 30)
                    L.stroke([(box.left, box.bottom), (box.right, box.bottom + 0.5)], 1.6, CHALK_WHITE, 0.45,
                             seed=60 + si)
                    if si < len(darts):
                        L.text(darts[si], (box.centerx, box.bottom - 4), 27, CHALK_YELLOW, anchor="midbottom",
                               max_w=box.w)
                ty += 36
            elif darts:
                r = L.text("  ".join(darts), (x0, ty), 24, CHALK_YELLOW, alpha=0.85)
                ty = r.bottom + 6
            if avg:
                L.text(avg, (x0, ty), 20, CHALK_WHITE, alpha=0.8 * a)
            return

        # compact row: [arrow] name ........ score
        #              darts / legs ........ avg
        ss = int(max(24, min(46, row.h * 0.50)))
        ns = int(max(15, min(22, row.h * 0.30)))
        # the whole name must fit at a readable size: shrink the score first (3-4 players showed "Spelare..")
        while ss > 26 and L.text_size(name, 17)[0] > (x1 - L.text_size(score, ss)[0]) - x0 - 10:
            ss -= 2
        single_line = row.h < 50
        cy1 = row.top + row.h * (0.50 if single_line else 0.38)
        sw = L.text_size(score, ss)[0]
        for g in ghosts:
            L.text(g, (x1 + 3, cy1 + 3), ss, CHALK_WHITE, anchor="midright", alpha=0.09, tilt=False)
        sr = L.text(score, (x1, cy1), ss, CHALK_WHITE, anchor="midright", alpha=a)
        name_max = sr.left - x0 - 8
        ns = L.fit_size(name, ns, name_max, 15)
        nm = name if L.text_size(name, ns)[0] <= name_max else _ellipsize(L, name, ns, name_max)
        nr = L.text(nm, (x0, cy1), ns, col_name, anchor="midleft", alpha=a)
        if active:
            L.arrow((x0 - 5, nr.centery), 11, CHALK_YELLOW, 3, seed=idx * 7)
            L.underline(x0, nr.right, nr.bottom + 3, CHALK_YELLOW, 2, 0.85, seed=idx * 3 + 1)
        if single_line:
            return
        cy2 = row.top + row.h * 0.80
        small = max(16, min(20, int(row.h * 0.26)))
        x = x0
        if active:
            slots = (darts + ["–"] * 3)[:3]
            for d in slots:
                r = L.text(d, (x, cy2), small, CHALK_YELLOW if d != "–" else CHALK_DIM, anchor="midleft")
                x = r.right + 7
        elif darts:
            r = L.text(" ".join(darts), (x, cy2), small, CHALK_BLUE, anchor="midleft", alpha=0.7)
            x = r.right + 7
        if total_legs:
            right = x + total_legs * 11
            legs_dots(right, cy2)
            x = right + 6
        if avg and L.text_size(avg, small - 1)[0] < x1 - x - 4:
            L.text(avg, (x1, cy2), small - 1, CHALK_DIM, anchor="midright", alpha=0.85 * a)

    # public ----------------------------------------------------------------
    def draw(self, screen: pygame.Surface, model: dict):
        if self._static is None:
            self._build_static()
        key = repr(model)
        if key != self._content_key:
            self._track_ghosts(model.get("players", []))
            self._content = self._build_content(model)
            self._content_key = key
        if self.side == "left":
            screen.blit(self._shadow, (self.rect.right, self.rect.top))
        else:
            screen.blit(self._shadow, (self.rect.left - self._shadow.get_width(), self.rect.top))
        screen.blit(self._static, self.rect.topleft)
        screen.blit(self._content, (self.rect.left + self.inner.left, self.rect.top + self.inner.top))


def _wrap_hint(text: str) -> List[str]:
    """Split 'Kvar 121: T20 · S11 · D25' into a heading and a route line."""
    if ":" in text:
        a, b = text.split(":", 1)
        b = b.strip()
        if b:
            return [a.strip() + ":", b]
    return [text]


def _ellipsize(L: ChalkLayer, text: str, size: int, max_w: int) -> str:
    t = text
    while t and L.text_size(t + "…", size)[0] > max_w:
        t = t[:-1]
    return t + "…"


# ---------------------------------------------------------------------------
# Setup screen (whole viewport chalkboard)
# ---------------------------------------------------------------------------

_setup_static: Dict[Tuple[int, int, int], pygame.Surface] = {}
_setup_cache: Dict[Tuple, pygame.Surface] = {}


def _setup_background(w: int, h: int, seed: int) -> pygame.Surface:
    key = (w, h, seed)
    if key not in _setup_static:
        rng = np.random.default_rng(900 + seed)
        f = 16
        inner = pygame.Rect(f, f, w - 2 * f, h - 2 * f - 14)
        tray = pygame.Rect(inner.left - 3, inner.bottom, inner.w + 6, 14)
        frame_img, _ = _bevel_frame(None, pygame.Rect(0, 0, w, h), inner.union(tray), rng)
        frame_img[inner.top:inner.bottom, inner.left:inner.right] = _chalkboard(inner.w, inner.h, rng)
        s = _surf_from_rgb(frame_img)
        _draw_tray(s, tray, rng)
        _setup_static[key] = s
    return _setup_static[key]


def draw_setup(screen: pygame.Surface, rect, title: str, rows: Sequence[Tuple[str, object, bool]],
               footer: Optional[str] = None, seed: int = 0, chalk_font: Optional[str] = None):
    """Chalkboard setup menu.  Cached per (rect, title, rows, footer)."""
    rect = pygame.Rect(rect)
    chalk_font = chalk_font or find_chalk_font()
    key = (tuple(rect), title, tuple((str(a), None if b is None else str(b), bool(c)) for a, b, c in rows),
           footer, seed, chalk_font)
    surf = _setup_cache.get(key)
    if surf is None:
        if len(_setup_cache) > 64:
            _setup_cache.clear()
        bg = _setup_background(rect.w, rect.h, seed).copy()
        f = 16
        inner = pygame.Rect(f, f, rect.w - 2 * f, rect.h - 2 * f - 14)
        L = ChalkLayer(inner.size, chalk_font, seed)
        W, H = inner.size
        r = L.text(title, (W // 2, 24), 40, CHALK_WHITE, anchor="midtop", max_w=W - 60)
        L.underline(W // 2 - r.w // 2 - 10, W // 2 + r.w // 2 + 10, r.bottom + 6, CHALK_WHITE, 3, 0.8, seed=2)
        L.underline(W // 2 - r.w // 2 + 10, W // 2 + r.w // 2 - 10, r.bottom + 12, CHALK_WHITE, 2, 0.5, seed=3)
        top = r.bottom + 26
        footer_lines = str(footer).splitlines() if footer else []
        bottom = H - (18 + 38 * len(footer_lines) if footer else 16)
        n = max(1, len(rows))
        rh = min(66, (bottom - top) / n)
        fs = int(max(20, min(36, rh * 0.62)))          # 2026-11-27: readable on the wall (was 18-30)
        lx, rx = 70, W - 70
        # one label size for the whole page (the largest that fits every label) - even, calm rows
        lab_w, val_w = int((rx - lx) * 0.58), int((rx - lx) * 0.42)
        lab_fs = min([fs] + [L.fit_size(str(r[0]), fs, lab_w - 10, 14) for r in rows])
        val_fs = min([fs] + [L.fit_size(str(r[1]), fs, val_w - 50, 14) for r in rows if r[1] is not None])
        for i, (label, value, sel) in enumerate(rows):
            cy = top + rh * i + rh / 2
            col = CHALK_YELLOW if sel else CHALK_WHITE
            a = 1.0 if sel else 0.95
            if sel:
                L.box(pygame.Rect(lx - 30, int(cy - rh / 2 + 5), rx - lx + 60, int(rh - 10)), CHALK_YELLOW, 2, 0.75, seed=20 + i)
                L.arrow((lx - 12, cy), 18, CHALK_YELLOW, 3, seed=30 + i)
            half = (rx - lx) // 2
            L.text(str(label), (lx, cy), lab_fs, col, anchor="midleft", alpha=a, max_w=lab_w - 10)
            if value is not None:
                vs = str(value)
                vfs = val_fs                                      # the value never runs into the label
                vw = L.text_size(vs, vfs)[0]
                vx = rx - 22
                L.text(vs, (vx - 4, cy), vfs, col, anchor="midright", alpha=a)
                L.triangle((vx + 8, cy), vfs * 0.5, +1, col, alpha=0.9 * a, seed=40 + i)
                L.triangle((vx - vw - 20, cy), vfs * 0.5, -1, col, alpha=0.9 * a, seed=50 + i)
        if footer:
            for i, line in enumerate(footer_lines):
                L.text(line, (W // 2, H - 12 - 38 * (len(footer_lines) - i - 1)), 22, CHALK_WHITE,
                       anchor="midbottom", max_w=W - 40, alpha=0.85)
        bg.blit(L.finish(), inner.topleft)
        surf = bg
        _setup_cache[key] = surf
    screen.blit(surf, rect.topleft)
