"""Physical 1:1 dartboard renderer for the DART game.

Geometry (WDF, mm from the centre) is IMPORTED from ``rules.py`` (the
scoring source of truth) and re-exported here as BULL_R_MM, OUTER_BULL_R_MM,
TREBLE_IN_MM, TREBLE_OUT_MM, DOUBLE_IN_MM, DOUBLE_OUT_MM, BOARD_R_MM,
SECTORS, so what is drawn is exactly what is scored.

Wires are WIRE_MM = 2.25 mm (half the pellet diameter) wide and centred on every
field boundary, so a hole that touches a field's colour is never scored as
another field (hole-centre scoring, boundary at the wire midline).

Coordinate conventions
----------------------
* mm space: origin at the board centre, +x right, +y DOWN (screen direction).
  Sector angle is measured clockwise from straight up; sector 20 is centred
  at 0 deg, each sector spans 18 deg.
* game px: ``x_px = cx + x_mm * px_per_mm[0]``, ``y_px = cy + y_mm * px_per_mm[1]``.
  The scale is anisotropic, so the physically round board is an ellipse in
  game px.
* pixel-centre convention: coordinate ``x`` is the CENTRE of pixel column
  ``x`` (same as ``pygame.draw.circle`` and integer blits).  Pixel ``i``
  covers ``[i - 0.5, i + 0.5)``.

Rendering is analytic: every field/wire is evaluated per sub-sample on a
4x4 (default) grid and box-filtered down, so anti-aliased edges sit exactly
where the maths says (sub-pixel).  ``BoardRenderer.blit`` honours fractional
centres (quantised to 1/8 px, cached per offset).

API
---
    board_geometry() -> dict
    classify_mm(x_mm, y_mm) -> (ring, sector_number)   # scalars or numpy arrays
    score_label(ring, sector) -> (label, points, multiplier)

    r = BoardRenderer(px_per_mm=(0.844, 0.829), palette=None)   # None -> palettes.DEFAULT_PALETTE ("farg")
    r.surface            # cached SRCALPHA surface for an integer centre
    r.size               # (w, h) of the surface
    r.radius_px          # (rx, ry) of the board edge in game px
    r.blit(screen, (cx, cy))          # cx, cy may be float
    r.surface_rect((cx, cy))          # screen rect that blit covers
    r.bbox, r.center_offset           # (w, h); board centre inside the surface

    Lit ("upplyst") board for the camera measurement sweep:
    r.lit_surface                     # same size/placement as .surface, alpha 255
                                      # inside the disc, 0 outside, every opaque
                                      # pixel min(G,B) >= 150 and luma >= 170
    r.lit_surface_for((cx, cy)) -> (surface, screen_rect)   # fractional centre
    r.field_surface(number, mult, center_xy=None) -> (surface|None, (dx, dy))
        lit look of ONE scoring field, offset relative to the surface top-left
        (25/1 = outer bull, 25/2 = bull, mult 0 -> None)
    r.blit_field(screen, (cx, cy), number, mult)
    r.mm_to_px((cx, cy), (x_mm, y_mm)) / r.px_to_mm((cx, cy), (x_px, y_px))

    draw_dart_marker(screen, xy, kind="dart"|"hole", color=None, angle_deg=None,
                     seed=0, scale=1.0)
    draw_hit_label(screen, xy, text, age_s, font=None, color=None)
        Non-flashing label pop: eases in over 0.25 s, holds, fades out slowly.

The renderer itself never animates; markers/labels are static or use slow
monotone fades only (epilepsy rule: no flashing).
"""

from __future__ import annotations

import importlib
import importlib.util
import math
import os
from functools import lru_cache
from typing import Dict, Optional, Sequence, Tuple

import numpy as np
import pygame

# ---------------------------------------------------------------------------
# Geometry constants (mm from centre, WDF)
# ---------------------------------------------------------------------------

# Imported from rules.py (pure python, the scoring source of truth) so that
# render and scoring can never drift.  Fallback values only if it is missing.
def _import_rules():
    here = os.path.dirname(os.path.abspath(__file__))
    if __package__:
        try:
            return importlib.import_module(f"{__package__}.rules")
        except Exception:
            pass
    path = os.path.join(here, "rules.py")
    if os.path.exists(path):
        import sys
        name = "_dart_rules_geom"
        if name in sys.modules:
            return sys.modules[name]
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod  # dataclasses need the module registered
        spec.loader.exec_module(mod)
        return mod
    return None


_rules = _import_rules()
if _rules is not None:
    from_rules = True
    BULL_R_MM = float(_rules.BULL_R_MM)
    OUTER_BULL_R_MM = float(_rules.OUTER_BULL_R_MM)
    TREBLE_IN_MM = float(_rules.TREBLE_IN_MM)
    TREBLE_OUT_MM = float(_rules.TREBLE_OUT_MM)
    DOUBLE_IN_MM = float(_rules.DOUBLE_IN_MM)
    DOUBLE_OUT_MM = float(_rules.DOUBLE_OUT_MM)
    BOARD_R_MM = float(_rules.BOARD_R_MM)
    SECTORS = tuple(_rules.SECTORS)
else:  # pragma: no cover - rules.py is part of the game
    from_rules = False
    BULL_R_MM = 6.35
    OUTER_BULL_R_MM = 15.9
    TREBLE_IN_MM = 99.0
    TREBLE_OUT_MM = 107.0
    DOUBLE_IN_MM = 162.0
    DOUBLE_OUT_MM = 170.0
    BOARD_R_MM = 225.5
    SECTORS = (20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5)
NUMBER_RING_IN_MM = DOUBLE_OUT_MM
NUMBER_RING_OUT_MM = 215.0  # nominal outer edge of the number ring area
SECTOR_DEG = 18.0

# Spider wires: WIRE_MM wide (half the pellet diameter), CENTRED on every field
# boundary (rings at the six radii, 20 radials from OUTER_BULL_R_MM to
# DOUBLE_OUT_MM).  With hole-centre scoring and zero-width boundaries at the
# wire midlines this equals "the field the hole touches": a hole that touches
# a field's visible colour is never scored as a neighbour.
WIRE_MM = 2.25          # Jimmy 2026-11-26: half the pellet; a hole always breaks into a coloured field
NUMBER_R_MM = 194.0       # radius of the number centres
NUMBER_H_MM = 27.0        # cap height of the numbers

# Ring identifiers returned by classify_mm
RING_MISS = "miss"            # outside the board edge
RING_BULL = "bull"            # 50
RING_OUTER_BULL = "outer_bull"  # 25
RING_SINGLE_INNER = "single_inner"
RING_TREBLE = "treble"
RING_SINGLE_OUTER = "single_outer"
RING_DOUBLE = "double"
RING_NUMBER = "number_ring"   # on the board, but no score (170..225.5)

_RING_CODES = (RING_MISS, RING_BULL, RING_OUTER_BULL, RING_SINGLE_INNER,
               RING_TREBLE, RING_SINGLE_OUTER, RING_DOUBLE, RING_NUMBER)

DEFAULT_PX_PER_MM = (0.844, 0.829)


def board_geometry() -> dict:
    """Pure description of the board geometry (mm, degrees)."""
    return {
        "bull_r_mm": BULL_R_MM,
        "outer_bull_r_mm": OUTER_BULL_R_MM,
        "treble_in_mm": TREBLE_IN_MM,
        "treble_out_mm": TREBLE_OUT_MM,
        "double_in_mm": DOUBLE_IN_MM,
        "double_out_mm": DOUBLE_OUT_MM,
        "number_ring_out_mm": NUMBER_RING_OUT_MM,
        "board_r_mm": BOARD_R_MM,
        "sectors": SECTORS,
        "sector_deg": SECTOR_DEG,
        "sector_20_centre_deg": 0.0,
        "angle_convention": "clockwise from up, mm +y is down",
    }


def _ring_code(r):
    """Vectorised ring code (index into _RING_CODES).

    Same closed/open convention as rules.classify: r <= BULL -> bull,
    <= OUTER_BULL -> 25, <= TREBLE_IN -> single, <= TREBLE_OUT -> treble,
    <= DOUBLE_IN -> single, <= DOUBLE_OUT -> double.
    """
    r = np.asarray(r, dtype=np.float64)
    code = np.full(r.shape, 7, dtype=np.int8)        # number ring
    code[r > BOARD_R_MM] = 0
    code[r <= DOUBLE_OUT_MM] = 6
    code[r <= DOUBLE_IN_MM] = 5
    code[r <= TREBLE_OUT_MM] = 4
    code[r <= TREBLE_IN_MM] = 3
    code[r <= OUTER_BULL_R_MM] = 2
    code[r <= BULL_R_MM] = 1
    return code


def _sector_index(x_mm, y_mm):
    ang = np.degrees(np.arctan2(np.asarray(x_mm, dtype=np.float64),
                                -np.asarray(y_mm, dtype=np.float64)))
    return (np.floor((ang + SECTOR_DEG / 2.0) / SECTOR_DEG).astype(np.int64)) % 20


def classify_mm(x_mm, y_mm):
    """Classify a point (or numpy arrays of points) in board mm.

    Returns ``(ring, sector_number)``.  For scalars ``ring`` is one of the
    RING_* strings; for arrays it is an array of ring codes (index into
    ``RING_NAMES``) and sector numbers.  Boundary rule identical to
    ``rules.classify`` (a point exactly on a radius belongs to the inner
    field).  For SCORING use ``rules.classify``; this vectorised helper is
    what the renderer uses to colour the fields.
    """
    x = np.asarray(x_mm, dtype=np.float64)
    y = np.asarray(y_mm, dtype=np.float64)
    r = np.hypot(x, y)
    code = _ring_code(r)
    sec = np.asarray(SECTORS)[_sector_index(x, y)]
    if code.ndim == 0:
        return _RING_CODES[int(code)], int(sec)
    return code, sec


RING_NAMES = _RING_CODES


def score_label(ring: str, sector: int) -> Tuple[str, int, int]:
    """(label, points, multiplier) for a classified hit, e.g. ("T20", 60, 3)."""
    if ring == RING_BULL:
        return "BULL", 50, 2
    if ring == RING_OUTER_BULL:
        return "25", 25, 1
    if ring == RING_TREBLE:
        return f"T{sector}", 3 * sector, 3
    if ring == RING_DOUBLE:
        return f"D{sector}", 2 * sector, 2
    if ring in (RING_SINGLE_INNER, RING_SINGLE_OUTER):
        return f"S{sector}", sector, 1
    return "MISS", 0, 0


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_HERE = os.path.dirname(os.path.abspath(__file__))


def _load_sibling(name: str):
    if __package__:  # package import (content.games.dart.*)
        try:
            return importlib.import_module(f"{__package__}.{name}")
        except Exception:
            pass
    spec = importlib.util.spec_from_file_location(f"_dart_{name}", os.path.join(_HERE, f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_pal_mod = None


def _palettes():
    global _pal_mod
    if _pal_mod is None:
        _pal_mod = _load_sibling("palettes")
    return _pal_mod


_NUMBER_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
)


def find_number_font() -> Optional[str]:
    for p in _NUMBER_FONT_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


def _blur(arr: np.ndarray, passes: int = 2) -> np.ndarray:
    """Cheap separable box blur (3-tap) for float arrays (H, W)."""
    a = arr
    for _ in range(passes):
        a = (np.roll(a, 1, 0) + a + np.roll(a, -1, 0)) / 3.0
        a = (np.roll(a, 1, 1) + a + np.roll(a, -1, 1)) / 3.0
    return a


def _value_noise(h: int, w: int, cell: float, rng: np.random.Generator) -> np.ndarray:
    """Smooth value noise in [-1, 1], shape (h, w), feature size ~cell px."""
    gh = int(math.ceil(h / cell)) + 2
    gw = int(math.ceil(w / cell)) + 2
    g = rng.random((gh, gw)) * 2.0 - 1.0
    ys = np.arange(h) / cell
    xs = np.arange(w) / cell
    y0 = np.floor(ys).astype(int)
    x0 = np.floor(xs).astype(int)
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


def _downsample(arr: np.ndarray, k: int) -> np.ndarray:
    h, w = arr.shape[:2]
    return arr.reshape(h // k, k, w // k, k, *arr.shape[2:]).mean(axis=(1, 3))


def _rgb_surface(rgb: np.ndarray, alpha: Optional[np.ndarray] = None) -> pygame.Surface:
    """(H, W, 3) float/uint8 + optional (H, W) alpha -> pygame Surface."""
    rgb8 = np.clip(rgb + 0.5, 0, 255).astype(np.uint8)
    h, w = rgb8.shape[:2]
    if alpha is None:
        surf = pygame.Surface((w, h), 0, 32)
        pygame.surfarray.blit_array(surf, rgb8.transpose(1, 0, 2))
        return surf
    surf = pygame.Surface((w, h), pygame.SRCALPHA, 32)
    px = pygame.surfarray.pixels3d(surf)
    px[:] = rgb8.transpose(1, 0, 2)
    del px
    pa = pygame.surfarray.pixels_alpha(surf)
    pa[:] = np.clip(alpha + 0.5, 0, 255).astype(np.uint8).T
    del pa
    return surf


# ---------------------------------------------------------------------------
# Lit ("upplyst") colours for the measurement sweep / field highlight
# ---------------------------------------------------------------------------

LIT_MIN_GB = 150.0     # every lit pixel: min(G, B) >= this
LIT_MIN_LUMA = 170.0   # every lit pixel: Rec.601 luma >= this
LIT_AMOUNT = {         # how far each field moves towards white
    "single_dark": 0.50, "single_light": 0.35, "red": 0.42, "green": 0.42,
    "bull": 0.42, "outer_bull": 0.42, "number_ring": 0.55, "rim": 0.55,
    "wire": 0.65, "number_text": 0.9,
}


def lit_color(rgb, amount: float = 0.5) -> Tuple[float, float, float]:
    """Lighten towards white, then lift until camera-bright (keeps the hue)."""
    c = np.asarray(rgb[:3], dtype=np.float64)
    c = c + (255.0 - c) * amount
    for _ in range(40):
        lu = 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]
        if min(c[1], c[2]) >= LIT_MIN_GB + 4 and lu >= LIT_MIN_LUMA + 6:
            break
        c = c + (255.0 - c) * 0.05
    return tuple(float(v) for v in c)


def _field_codes(number: int, mult: int):
    """Field ids (ring_code*20 + sector index) for a (number, mult) dart."""
    if mult <= 0:
        return []
    if number == 25:
        code = {1: 2, 2: 1}.get(mult)
        return [code * 20 + i for i in range(20)] if code else []
    if number not in SECTORS:
        return []
    si = SECTORS.index(number)
    codes = {1: (3, 5), 2: (6,), 3: (4,)}.get(mult, ())
    return [c * 20 + si for c in codes]


# ---------------------------------------------------------------------------
# Board renderer
# ---------------------------------------------------------------------------

class BoardRenderer:
    """Pre-renders the dartboard for a given anisotropic scale and palette.

    ``px_per_mm`` is ``(sx, sy)`` game px per mm.  ``supersample`` sets the
    analytic sub-sample grid (4 -> 16 samples per pixel).  ``shadow`` adds a
    soft, light drop shadow onto the wall (max ~18 % darkening).
    """

    SUBPIXEL_STEPS = 8
    WIRE_SHADOW = 0.88   # multiplier under the wire shadow (1.0 = off)
    WIRE_SPEC = 34.0     # metallic highlight strength (0 = flat wire)

    def __init__(self, px_per_mm: Sequence[float] = DEFAULT_PX_PER_MM, palette=None,
                 supersample: int = 4, shadow: bool = True, seed: int = 7,
                 number_font: Optional[str] = None):
        self.px_per_mm = (float(px_per_mm[0]), float(px_per_mm[1]))
        self.palette = _palettes().get_palette(palette)
        self.k = int(supersample)
        self.shadow = bool(shadow)
        self.seed = int(seed)
        self.number_font = number_font or find_number_font()
        sx, sy = self.px_per_mm
        self.radius_px = (BOARD_R_MM * sx, BOARD_R_MM * sy)
        margin = 9 if self.shadow else 2
        self._hw = int(math.ceil(self.radius_px[0])) + margin
        self._hh = int(math.ceil(self.radius_px[1])) + margin
        self.size = (2 * self._hw + 1, 2 * self._hh + 1)
        self._cache: Dict[Tuple[int, int], dict] = {}
        self.field_masks: Dict[Tuple[int, int], dict] = {}

    # -- public ------------------------------------------------------------

    @property
    def surface(self) -> pygame.Surface:
        """Surface for an integer centre (board centre at pixel (size//2))."""
        return self._surface_for(0, 0)

    def blit(self, screen: pygame.Surface, center_xy) -> pygame.Rect:
        """Blit the board with its centre at ``center_xy`` (floats allowed)."""
        ix, fx = self._split(center_xy[0])
        iy, fy = self._split(center_xy[1])
        surf = self._surface_for(fx, fy)
        return screen.blit(surf, (ix - self._hw, iy - self._hh))

    def mm_to_px(self, center_xy, mm_xy):
        return (center_xy[0] + mm_xy[0] * self.px_per_mm[0],
                center_xy[1] + mm_xy[1] * self.px_per_mm[1])

    def px_to_mm(self, center_xy, px_xy):
        return ((px_xy[0] - center_xy[0]) / self.px_per_mm[0],
                (px_xy[1] - center_xy[1]) / self.px_per_mm[1])

    def classify_px(self, center_xy, px_xy):
        """Classify a game-px point against a board centred at center_xy."""
        return classify_mm(*self.px_to_mm(center_xy, px_xy))

    # -- internals -----------------------------------------------------------

    def _split(self, v: float):
        n = self.SUBPIXEL_STEPS
        q = round(float(v) * n)
        i = q // n
        return int(i), int(q - i * n)

    def _surface_for(self, fx: int, fy: int) -> pygame.Surface:
        return self._entry(fx, fy)["normal"]

    def _entry(self, fx: int, fy: int) -> dict:
        key = (fx, fy)
        if key not in self._cache:
            self._cache[key] = self._render(fx / self.SUBPIXEL_STEPS, fy / self.SUBPIXEL_STEPS)
        return self._cache[key]

    def _render(self, fx: float, fy: float) -> dict:
        """Render normal + lit versions for one sub-pixel centre offset."""
        pal = self.palette
        k = self.k
        sx, sy = self.px_per_mm
        W, H = self.size
        ox, oy = self._hw + fx, self._hh + fy  # board centre in local px

        # Sub-sample centres in local px (pixel i covers [i-0.5, i+0.5)).
        xs = (np.arange(W * k, dtype=np.float32) + 0.5) / k - 0.5
        ys = (np.arange(H * k, dtype=np.float32) + 0.5) / k - 0.5
        xmm = ((xs - ox) / np.float32(sx))[None, :].astype(np.float32)
        ymm = ((ys - oy) / np.float32(sy))[:, None].astype(np.float32)
        r = np.hypot(xmm, ymm)
        ang = np.degrees(np.arctan2(np.broadcast_to(xmm, r.shape), -np.broadcast_to(ymm, r.shape)))
        sidx = (np.floor((ang + 9.0) / 18.0).astype(np.int16)) % 20
        even = (sidx % 2) == 0
        code = _ring_code(r)
        single = (code == 3) | (code == 5)
        dt = (code == 4) | (code == 6)
        light = (-xmm * 0.6 - ymm * 0.8) / np.maximum(r, 1e-6)
        wire, wshade, wspec = self._wire_mask(xmm, ymm, r, ang, light)
        inside = (r <= BOARD_R_MM)
        alpha = inside.astype(np.float32) * 255.0
        a_ds = _downsample(alpha, k)

        def paint(cols: dict) -> np.ndarray:
            img = np.zeros(r.shape + (3,), dtype=np.float32)
            img[single & even] = cols["single_dark"]
            img[single & ~even] = cols["single_light"]
            img[dt & even] = cols["red"]
            img[dt & ~even] = cols["green"]
            img[code == 1] = cols["bull"]
            img[code == 2] = cols["outer_bull"]
            img[(code == 7) | (code == 0)] = cols["number_ring"]
            return img

        def finish(img: np.ndarray) -> np.ndarray:
            rgb = _downsample(img * alpha[..., None], k)
            with np.errstate(invalid="ignore", divide="ignore"):
                return np.where(a_ds[..., None] > 0, rgb / np.maximum(a_ds[..., None], 1e-6), 0)

        # ---------------- normal board ----------------
        base = {n: np.asarray(pal[n], dtype=np.float32) for n in
                ("single_dark", "single_light", "red", "green", "bull", "outer_bull",
                 "number_ring", "rim", "wire", "number_text")}
        img = paint(base)
        rng = np.random.default_rng(self.seed)
        ring = (r > DOUBLE_OUT_MM)
        t = np.clip((r - 212.0) / (BOARD_R_MM - 212.0), 0, 1)
        bevel = (t * t * (light * 14.0 - 4.0))[..., None]
        img += np.where(ring[..., None], bevel, 0)
        img[(r > BOARD_R_MM - 1.2) & inside] = base["rim"]
        # wires with a faint shadow to the lower right
        dxi = int(round(0.8 * sx * k))
        dyi = int(round(1.0 * sy * k))
        wire_sh = np.roll(np.roll(wire, dyi, axis=0), dxi, axis=1) & ~wire
        img[wire_sh] *= self.WIRE_SHADOW
        img[wire] = base["wire"][None, :] * wshade[wire][:, None] + wspec[wire][:, None]
        img = self._draw_numbers(img, ox, oy, k, tuple(pal["number_text"]))
        rgb_ds = finish(img)
        del img
        # sisal texture at output resolution: fibre speckle + soft mottling
        tex = float(pal.get("texture", 4.0))
        r_ds = _downsample(r, k)
        if tex > 0:
            hh, ww = a_ds.shape
            fine = rng.standard_normal((hh, ww)).astype(np.float32)
            fine = (fine * 2 + np.roll(fine, 1, 1) + np.roll(fine, 1, 0)) / 2.45
            mott = _value_noise(hh, ww, 9.0, rng).astype(np.float32)
            n = (fine * 0.8 + mott * 0.9) * tex
            n = np.where(r_ds <= DOUBLE_OUT_MM, n, n * 0.45)
            rgb_ds = rgb_ds + n[..., None]
        # camera floor (palette "camera_floor"): texture/bevel may never push a
        # board pixel below the palette's luma / G,B floor (never black).
        floor = pal.get("camera_floor")
        if floor:
            lu = rgb_ds[..., 0] * 0.299 + rgb_ds[..., 1] * 0.587 + rgb_ds[..., 2] * 0.114
            lift = np.maximum(1.0, floor.get("min_luma", 0.0) / np.maximum(lu, 1.0))
            rgb_ds = rgb_ds * lift[..., None]
            gb_floor = floor.get("min_gb", 0.0)
            rgb_ds[..., 1:] = np.maximum(rgb_ds[..., 1:], gb_floor)
            rgb_ds = np.where(a_ds[..., None] > 0, rgb_ds, 0)
        self.field_masks[(int(round(fx * 8)), int(round(fy * 8)))] = self._pure_masks(code, even, wire, k)
        a_norm = a_ds
        if self.shadow:
            sh = _downsample((r <= BOARD_R_MM + 1.0).astype(np.float32), k)
            sh = np.roll(np.roll(sh, 3, axis=0), 2, axis=1)
            sh = _blur(sh, 4)
            sh_a = sh * 46.0  # max ~18 % darkening of the wall
            out_a = a_ds + sh_a * (1 - a_ds / 255.0)
            with np.errstate(invalid="ignore", divide="ignore"):
                rgb_ds = np.where(out_a[..., None] > 0,
                                  rgb_ds * (a_ds / np.maximum(out_a, 1e-6))[..., None], 0)
            a_norm = out_a
        normal = _rgb_surface(rgb_ds, a_norm)

        # ---------------- lit ("upplyst") board ----------------
        lit = {n: np.asarray(lit_color(pal[n], LIT_AMOUNT.get(n, 0.55)), dtype=np.float32) for n in base}
        img = paint(lit)
        # calm inner glow: a touch brighter towards the centre, no texture
        glow = (1.0 + 0.035 * np.clip(1.0 - r / BOARD_R_MM, 0, 1))[..., None]
        img *= glow
        img[wire] = lit["wire"][None, :] * (0.95 + 0.05 * (wshade[wire] - 0.86) / 0.14)[:, None]
        img = self._draw_numbers(img, ox, oy, k, (255, 255, 252), emboss=lit["number_ring"] * 0.93)
        lit_rgb = np.clip(finish(img), 0, 255)
        del img
        lit_surf = _rgb_surface(lit_rgb, a_ds)

        # field highlight look: uniform lit field colour over the WHOLE scoring
        # area (wires painted in the field colour, so the region up to the
        # wire midlines reads as one bright patch)
        img = paint(lit) * glow
        lit_field_rgb = np.clip(finish(img), 0, 255)
        del img
        fid = np.where(inside, code.astype(np.int16) * 20 + sidx, -1).astype(np.int16)
        return {"normal": normal, "lit": lit_surf, "lit_rgb": lit_rgb, "lit_field_rgb": lit_field_rgb, "fid": fid, "fields": {}}

    # -- lit API ---------------------------------------------------------------

    @property
    def lit_surface(self) -> pygame.Surface:
        """Bright version of the board, same size/placement as ``surface``.

        Alpha 255 inside the board disc (anti-aliased edge), 0 outside; every
        opaque pixel camera-bright (see ``LIT_MIN_GB`` / ``LIT_MIN_LUMA``).
        Deterministic (no noise)."""
        return self._entry(0, 0)["lit"]

    def lit_surface_for(self, center_xy) -> Tuple[pygame.Surface, pygame.Rect]:
        """(lit surface, screen rect) matching ``blit(screen, center_xy)``."""
        ix, fx = self._split(center_xy[0])
        iy, fy = self._split(center_xy[1])
        s = self._entry(fx, fy)["lit"]
        return s, pygame.Rect(ix - self._hw, iy - self._hh, *self.size)

    def surface_rect(self, center_xy) -> pygame.Rect:
        """Screen rect that ``blit(screen, center_xy)`` covers."""
        ix, _ = self._split(center_xy[0])
        iy, _ = self._split(center_xy[1])
        return pygame.Rect(ix - self._hw, iy - self._hh, *self.size)

    @property
    def bbox(self) -> Tuple[int, int]:
        """(w, h) of ``surface`` / ``lit_surface``."""
        return self.size

    @property
    def center_offset(self) -> Tuple[int, int]:
        """Board centre inside the surface (pixel-centre convention), integer centre."""
        return (self._hw, self._hh)

    def field_surface(self, number: int, mult: int, center_xy=None):
        """Lit look of ONE scoring field (alpha 0 elsewhere).

        Returns ``(surface, (x, y))`` where (x, y) is the offset relative to the
        board surface's top-left (for ``center_xy`` if given, else the integer
        centre).  number 25: mult 1 = outer bull, mult 2 = bull.  mult 0 (or an
        unknown field) -> ``(None, (0, 0))``.  The region is the field's exact
        scoring area (up to the wire midlines), painted uniformly in the field's
        lit colour, so the highlight also shows how far the field reaches under
        the wires.  Cached; static, never animated.
        """
        if center_xy is None:
            fx = fy = 0
        else:
            fx = self._split(center_xy[0])[1]
            fy = self._split(center_xy[1])[1]
        e = self._entry(fx, fy)
        key = (int(number), int(mult))
        if key in e["fields"]:
            return e["fields"][key]
        codes = _field_codes(int(number), int(mult))
        if not codes:
            e["fields"][key] = (None, (0, 0))
            return e["fields"][key]
        m = np.isin(e["fid"], codes).astype(np.float32)
        cov = _downsample(m, self.k)
        ys, xs = np.nonzero(cov > 0)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        surf = _rgb_surface(e["lit_field_rgb"][y0:y1, x0:x1], cov[y0:y1, x0:x1] * 255.0)
        e["fields"][key] = (surf, (int(x0), int(y0)))
        return e["fields"][key]

    def blit_field(self, screen: pygame.Surface, center_xy, number: int, mult: int):
        """Convenience: highlight one field on a board centred at center_xy."""
        surf, (dx, dy) = self.field_surface(number, mult, center_xy)
        if surf is not None:
            rect = self.surface_rect(center_xy)
            screen.blit(surf, (rect.x + dx, rect.y + dy))

    def _wire_mask(self, xmm, ymm, r, ang, light):
        """Wire coverage + shading.

        Returns (mask, shade, spec): shade in [0.86, 1] (round-wire falloff
        across the wire), spec = additive highlight on the side facing the
        light (top-left).  Wire luma never drops below 0.86 x wire colour.
        """
        hw = WIRE_MM / 2.0
        radii = np.array([BULL_R_MM, OUTER_BULL_R_MM, TREBLE_IN_MM, TREBLE_OUT_MM,
                          DOUBLE_IN_MM, DOUBLE_OUT_MM], dtype=np.float32)
        rf = r.astype(np.float32)
        idx = np.clip(np.searchsorted(radii, rf), 1, len(radii) - 1)
        d_hi = rf - radii[idx]
        d_lo = rf - radii[idx - 1]
        dr = np.where(np.abs(d_hi) < np.abs(d_lo), d_hi, d_lo)     # signed, + outward
        ring_m = np.abs(dr) <= hw
        # radials: signed distance to the nearest sector boundary line
        thb = np.radians(9.0 + 18.0 * np.round((ang.astype(np.float32) - 9.0) / 18.0))
        cb, sb = np.cos(thb), np.sin(thb)
        x = np.broadcast_to(xmm, rf.shape)
        y = np.broadcast_to(ymm, rf.shape)
        dp = x * cb + y * sb                                       # signed, + = clockwise side
        along = x * sb - y * cb                                    # >0 on the boundary's own ray
        rad_m = (np.abs(dp) <= hw) & (rf >= OUTER_BULL_R_MM) & (rf <= DOUBLE_OUT_MM) & (along > 0)
        use_rad = rad_m & (~ring_m | (np.abs(dp) < np.abs(dr)))
        t = np.where(use_rad, dp, dr) / hw
        n_dot_l = np.where(use_rad, -0.6 * cb - 0.8 * sb, light)
        t = np.clip(t, -1.0, 1.0)
        shade = 0.86 + 0.14 * np.sqrt(np.maximum(0.0, 1.0 - t * t))
        spec = self.WIRE_SPEC * np.exp(-((t - 0.5 * n_dot_l) / 0.30) ** 2) * (0.55 + 0.45 * np.abs(n_dot_l))
        return ring_m | rad_m, shade.astype(np.float32), spec.astype(np.float32)

    def _draw_numbers(self, img: np.ndarray, ox: float, oy: float, k: int, col,
                      emboss: Optional[np.ndarray] = None) -> np.ndarray:
        pygame.font.init()
        sx, sy = self.px_per_mm
        cap_px = NUMBER_H_MM * sy * k
        font = pygame.font.Font(self.number_font, max(8, int(round(cap_px / 0.72))))
        H, W = img.shape[:2]
        layer = pygame.Surface((W, H), pygame.SRCALPHA, 32)
        # hi-res index whose pixel centre coincides with the board centre
        ox_hr = (ox + 0.5) * k - 0.5
        oy_hr = (oy + 0.5) * k - 0.5
        for i, num in enumerate(SECTORS):
            th = math.radians(i * SECTOR_DEG)
            g = font.render(str(num), True, col)
            # tighten to glyph ink box so centring is optical
            bb = g.get_bounding_rect()
            g = g.subsurface(bb).copy()
            gh_scale = cap_px / max(1, bb.height)
            gw = max(1, int(round(bb.width * gh_scale * sx / sy)))
            ghh = max(1, int(round(bb.height * gh_scale)))
            g = pygame.transform.smoothscale(g, (gw, ghh))
            cxh = ox_hr + NUMBER_R_MM * math.sin(th) * sx * k
            cyh = oy_hr - NUMBER_R_MM * math.cos(th) * sy * k
            layer.blit(g, (round(cxh - (gw - 1) / 2.0), round(cyh - (ghh - 1) / 2.0)))
        a = pygame.surfarray.array_alpha(layer).T.astype(np.float32)[..., None] / 255.0
        if emboss is not None:
            # light-on-light emboss: a soft, only slightly darker offset copy
            sh = np.roll(np.roll(a, k, axis=0), k, axis=1) * 0.7
            img = img * (1 - sh) + np.asarray(emboss, dtype=np.float32) * sh
        return img * (1 - a) + np.asarray(col, dtype=np.float32) * a

    def _pure_masks(self, code, even, wire, k) -> dict:
        def pure(mask):
            return _downsample((mask & ~wire).astype(np.float32), k) >= 0.999
        return {
            "single_dark": pure(((code == 3) | (code == 5)) & even),
            "single_light": pure(((code == 3) | (code == 5)) & ~even),
            "red": pure(((code == 4) | (code == 6)) & even),
            "green": pure(((code == 4) | (code == 6)) & ~even),
            "bull": pure(code == 1),
            "outer_bull": pure(code == 2),
            "number_ring": pure(code == 7),
            "wire": _downsample(wire.astype(np.float32), k) >= 0.999,
        }


# ---------------------------------------------------------------------------
# Hit markers and label pops
# ---------------------------------------------------------------------------

_FLIGHT_COLORS = (
    (120, 200, 250), (250, 200, 90), (240, 150, 200), (160, 230, 150),
    (250, 160, 110), (200, 170, 250),
)


@lru_cache(maxsize=64)
def _dart_sprite(color: Tuple[int, int, int], angle_deg: float, scale: float):
    """Pre-rendered light-coloured dart, tip at the returned anchor.

    Drawn at 4x and smoothscaled.  Kept light (silver barrel, pastel flight)
    so it does not black out the board for the camera.
    """
    k = 4
    L = 46.0 * scale            # visible length tip->flight end (px)
    size = int((L + 22 * scale) * 2 * k)
    s = pygame.Surface((size, size), pygame.SRCALPHA, 32)
    c0 = size / 2.0
    a = math.radians(angle_deg)
    ux, uy = math.cos(a), math.sin(a)     # direction tip -> tail
    px, py = -uy, ux                      # perpendicular

    def P(t, w):  # point along dart at t px from tip, offset w px sideways
        return (c0 + (ux * t + px * w) * k, c0 + (uy * t + py * w) * k)

    # soft shadow on the board (down-right), light
    sh = pygame.Surface((size, size), pygame.SRCALPHA, 32)
    off = (3.0 * k * scale, 4.0 * k * scale)
    poly = [P(2, -1.2), P(L * 0.72, -2.6), P(L, -7.5), P(L, 7.5), P(L * 0.72, 2.6), P(2, 1.2)]
    pygame.draw.polygon(sh, (0, 0, 0, 36), [(x + off[0], y + off[1]) for x, y in poly])
    s.blit(sh, (0, 0))

    # steel point
    pygame.draw.polygon(s, (205, 210, 216), [P(0, 0), P(9 * scale, -1.0 * scale), P(9 * scale, 1.0 * scale)])
    # barrel (tungsten, knurled)
    b0, b1 = 9 * scale, 22 * scale
    pygame.draw.polygon(s, (176, 182, 190), [P(b0, -2.3 * scale), P(b1, -2.6 * scale),
                                              P(b1, 2.6 * scale), P(b0, 2.3 * scale)])
    pygame.draw.polygon(s, (232, 236, 240), [P(b0, -1.4 * scale), P(b1, -1.6 * scale),
                                              P(b1, -0.5 * scale), P(b0, -0.4 * scale)])
    for t in np.arange(b0 + 1.5 * scale, b1, 2.2 * scale):
        pygame.draw.line(s, (150, 156, 166), P(t, -2.4 * scale), P(t + 0.8 * scale, 2.4 * scale), max(1, int(k * 0.5)))
    # shaft
    s0, s1 = b1, 33 * scale
    sc = tuple(int(v * 0.75 + 255 * 0.25) for v in color)
    pygame.draw.polygon(s, sc, [P(s0, -1.4 * scale), P(s1, -1.2 * scale), P(s1, 1.2 * scale), P(s0, 1.4 * scale)])
    # flights (two visible wings, kite shapes)
    f0, f1 = 30 * scale, L
    for side in (-1, 1):
        wing = [P(f0, 0), P(f0 + 5 * scale, side * 6.5 * scale), P(f1, side * 7.5 * scale), P(f1, 0)]
        shade = tuple(min(255, int(v * (1.0 if side < 0 else 0.86))) for v in color)
        pygame.draw.polygon(s, shade, wing)
        pygame.draw.lines(s, (250, 250, 250), False, wing[1:3], max(1, k // 2))
    pygame.draw.line(s, (240, 240, 240), P(f0, 0), P(f1, 0), max(1, k // 2))

    out = pygame.transform.smoothscale(s, (size // k, size // k))
    return out, (size // k / 2.0, size // k / 2.0)


def draw_dart_marker(screen: pygame.Surface, xy, kind: str = "dart", color=None,
                     angle_deg: Optional[float] = None, seed: int = 0, scale: float = 1.0):
    """Draw a static hit marker.

    kind="dart": light dart whose steel point is exactly at ``xy`` and whose
                 body leans up-right (angle varies per ``seed``).
    kind="hole": thin two-tone ring around the hole, centre left open so a
                 later pellet in the same spot stays visible to the camera.
    """
    x, y = float(xy[0]), float(xy[1])
    if kind == "hole":
        col = color or (255, 236, 120)
        r = 6.0 * scale
        _aa_ring(screen, (x, y), r, 2.0 * scale, (40, 40, 40, 90))
        _aa_ring(screen, (x, y), r, 1.3 * scale, col + (255,))
        return
    rnd = (seed * 2654435761) & 0xFFFFFFFF
    if angle_deg is None:
        angle_deg = -58.0 + ((rnd >> 8) % 23) - 11.0
    col = tuple(color) if color else _FLIGHT_COLORS[seed % len(_FLIGHT_COLORS)]
    spr, (ax, ay) = _dart_sprite(col, round(float(angle_deg)), round(float(scale), 2))
    screen.blit(spr, (round(x - ax), round(y - ay)))


@lru_cache(maxsize=32)
def _ring_sprite(r4: int, w4: int, rgba: Tuple[int, int, int, int]):
    k = 4
    size = (r4 + w4) * 2 + 8
    s = pygame.Surface((size, size), pygame.SRCALPHA, 32)
    pygame.draw.circle(s, rgba, (size // 2, size // 2), r4 + w4 // 2, max(1, w4))
    out = pygame.transform.smoothscale(s, (size // k, size // k))
    return out


def _aa_ring(screen, xy, r, w, rgba):
    spr = _ring_sprite(int(r * 4), int(w * 4), tuple(rgba))
    screen.blit(spr, (round(xy[0] - spr.get_width() / 2.0), round(xy[1] - spr.get_height() / 2.0)))


_label_font_cache: Dict[int, pygame.font.Font] = {}


def _label_font(size: int) -> pygame.font.Font:
    if size not in _label_font_cache:
        pygame.font.init()
        _label_font_cache[size] = pygame.font.Font(find_number_font(), size)
    return _label_font_cache[size]


@lru_cache(maxsize=64)
def _label_sprite(text: str, size: int, color: Tuple[int, int, int]):
    font = _label_font(size)
    t = font.render(text, True, (36, 40, 46))
    pad_x, pad_y = 9, 3
    w, h = t.get_width() + pad_x * 2, t.get_height() + pad_y * 2
    k = 3
    big = pygame.Surface((w * k, h * k), pygame.SRCALPHA, 32)
    pygame.draw.rect(big, (0, 0, 0, 50), (2 * k, 3 * k, (w - 2) * k, (h - 2) * k), border_radius=h * k // 2)
    pygame.draw.rect(big, color + (245,), (0, 0, (w - 2) * k, (h - 2) * k), border_radius=h * k // 2)
    pygame.draw.rect(big, (255, 255, 255, 200), (0, 0, (w - 2) * k, (h - 2) * k), width=k, border_radius=h * k // 2)
    s = pygame.transform.smoothscale(big, (w, h))
    s.blit(t, (pad_x - 1, pad_y - 1))
    return s


def draw_hit_label(screen: pygame.Surface, xy, text: str, age_s: float, font_size: int = 20,
                   color=(252, 246, 222), hold_s: float = 1.6, fade_s: float = 0.9,
                   rise_px: float = 16.0) -> bool:
    """Non-flashing score label ("T20", "BULL", ...) above a hit.

    Eases in (alpha + small rise) over 0.25 s, holds ``hold_s``, then fades
    out over ``fade_s``.  Returns False once fully faded (caller may drop it).
    Monotone alpha only: never blinks.
    """
    if age_s < 0:
        return True
    t_in = 0.25
    if age_s < t_in:
        p = age_s / t_in
        p = 1 - (1 - p) ** 3
        alpha = p
    elif age_s < t_in + hold_s:
        p, alpha = 1.0, 1.0
    elif age_s < t_in + hold_s + fade_s:
        p = 1.0
        alpha = 1.0 - (age_s - t_in - hold_s) / fade_s
    else:
        return False
    spr = _label_sprite(text, int(font_size), tuple(color))
    x = xy[0] - spr.get_width() / 2.0
    y = xy[1] - 22 - spr.get_height() - rise_px * p
    if alpha < 0.999:
        spr = spr.copy()
        spr.set_alpha(int(255 * alpha))
    screen.blit(spr, (round(x), round(y)))
    return True
