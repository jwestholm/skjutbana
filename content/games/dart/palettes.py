"""Camera-safe dartboard palettes for the DART game.

The board is projected onto paper and pellet holes are only visible to the
camera where enough light is projected behind the paper.  Lab rules:

* projected gray < ~48  -> holes invisible
* ~64                   -> weak
* >= 128                -> good
* saturated red (205,74,62) is BLACK in the camera's G/B channels.

The light palettes below keep every scoring field keeps ``min(G, B) >= ~100`` and luma (Rec.601)
ideally >= 110; the number ring (where misses land) stays >= ~90.  The default "farg"
palette (real-board colours) relies on the dense detector and the bright
``lit_surface`` during the measurement sweep; its own floor is ~55 luma
(``camera_floor`` key), never black.

Each palette is a plain dict of RGB tuples:

    single_dark   singles in the "black" sectors (20, 18, 13, ...)
    single_light  singles in the "white" sectors (1, 4, 6, ...)
    red           doubles/trebles in dark sectors (D20, T20, ...)
    green         doubles/trebles in light sectors (D1, T1, ...)
    bull          inner bull (50)
    outer_bull    outer bull (25)
    number_ring   ring between double wire (170 mm) and board edge (225.5 mm)
    rim           outermost bevel of the board edge
    number_text   the 20 sector numbers
    wire          spider wires (4.5 mm, bright silver; rendered luma >= 170:
                  the renderer shades it down to 0.86x at the wire edges)
    texture       sisal fibre texture amplitude (luma units, 0 = flat)

``metrics(palette)`` returns per-field camera metrics for the base colours;
the preview script additionally measures the rendered (textured) pixels.
"""

from __future__ import annotations

from typing import Dict, Tuple

RGB = Tuple[int, int, int]

# Fields that a pellet can score in (or land in as a miss on the board).
SCORING_FIELDS = (
    "single_dark", "single_light", "red", "green", "bull", "outer_bull",
)
BOARD_FIELDS = SCORING_FIELDS + ("number_ring", "rim", "number_text", "wire")

# Camera thresholds (documented above).
MIN_GB_SCORING = 100
MIN_LUMA_SCORING = 110
MIN_LUMA_NUMBER_RING = 90


PALETTES: Dict[str, dict] = {
    # Real-board look (Jimmy 2026-11-26: the light palettes looked washed out
    # on the projector).  Saturated red/green, charcoal + cream singles.  Uses
    # the dense detector's lower floor: no field below ~55 luma, never black.
    # The measurement sweep uses BoardRenderer.lit_surface, which is lifted to
    # the bright camera limits regardless of this palette.
    "farg": {
        "label": "Färgstark",
        "single_dark": (60, 66, 72),
        "single_light": (238, 224, 190),
        "red": (216, 62, 62),
        "green": (34, 150, 76),
        "bull": (216, 62, 62),
        "outer_bull": (34, 150, 76),
        "number_ring": (58, 62, 68),
        "rim": (56, 60, 66),
        "number_text": (250, 250, 246),
        "wire": (220, 224, 230),
        "texture": 3.0,
        "camera_floor": {"min_luma": 55.0, "min_gb": 55.0, "ring_luma": 55.0},
    },
    # Closest to a real tournament board, lifted into camera-safe light.
    "klassisk_ljus": {
        "label": "Klassisk ljus",
        "single_dark": (104, 116, 124),
        "single_light": (240, 226, 192),
        "red": (240, 122, 112),
        "green": (92, 186, 128),
        "bull": (240, 122, 112),
        "outer_bull": (92, 186, 128),
        "number_ring": (98, 104, 110),
        "rim": (90, 95, 101),
        "number_text": (246, 246, 240),
        "wire": (220, 224, 230),
        "texture": 5.0,
    },
    # Maximum separation between neighbouring fields (best for reading the
    # board from the shooting line), still inside the camera rules.
    "tavla_kontrast": {
        "label": "Tavla kontrast",
        "single_dark": (102, 112, 122),
        "single_light": (250, 242, 214),
        "red": (246, 114, 110),
        "green": (64, 190, 120),
        "bull": (246, 114, 110),
        "outer_bull": (64, 190, 120),
        "number_ring": (92, 98, 106),
        "rim": (86, 91, 98),
        "number_text": (255, 255, 250),
        "wire": (226, 230, 236),
        "texture": 4.0,
    },
    # Softer, brighter: best hole visibility, more "illustrated" look.
    "pastell": {
        "label": "Pastell",
        "single_dark": (128, 138, 148),
        "single_light": (250, 243, 226),
        "red": (246, 146, 134),
        "green": (132, 208, 156),
        "bull": (246, 146, 134),
        "outer_bull": (132, 208, 156),
        "number_ring": (114, 120, 128),
        "rim": (104, 110, 118),
        "number_text": (255, 255, 252),
        "wire": (230, 233, 238),
        "texture": 4.0,
    },
}

DEFAULT_PALETTE = "farg"
PALETTE_ORDER = ("farg", "klassisk_ljus", "tavla_kontrast", "pastell")  # setup-menu order


def get_palette(name_or_dict=None) -> dict:
    """Return a palette dict by name (or pass a dict straight through)."""
    if isinstance(name_or_dict, dict):
        return name_or_dict
    return PALETTES[name_or_dict or DEFAULT_PALETTE]


def luma(rgb) -> float:
    """Rec.601 luma, 0..255."""
    r, g, b = rgb[:3]
    return 0.299 * r + 0.587 * g + 0.114 * b


def metrics(palette) -> Dict[str, dict]:
    """Per-field metrics of the base colours.

    Returns {field: {"rgb", "min_gb", "min_rgb", "luma", "ok"}} where ``ok``
    applies the camera rule for that field type.
    """
    pal = get_palette(palette)
    floor = pal.get("camera_floor", {})
    min_gb_s = floor.get("min_gb", MIN_GB_SCORING)
    min_lu_s = floor.get("min_luma", MIN_LUMA_SCORING - 6)
    min_lu_r = floor.get("ring_luma", MIN_LUMA_NUMBER_RING - 6)
    out: Dict[str, dict] = {}
    for field in BOARD_FIELDS:
        rgb = pal[field]
        lu = luma(rgb)
        min_gb = min(rgb[1], rgb[2])
        if field in SCORING_FIELDS:
            ok = min_gb >= min_gb_s and lu >= min_lu_s
        elif field == "wire":
            ok = lu * 0.86 >= 170
        elif field in ("number_ring", "rim"):
            ok = lu >= min_lu_r
        else:
            ok = lu >= MIN_LUMA_SCORING
        out[field] = {
            "rgb": tuple(rgb), "min_gb": min_gb, "min_rgb": min(rgb),
            "luma": round(lu, 1), "ok": bool(ok),
        }
    return out


def format_metrics(palette) -> str:
    """Human readable metrics table for one palette."""
    rows = metrics(palette)
    lines = [f"{'field':<13} {'rgb':<16} {'minGB':>5} {'minRGB':>6} {'luma':>6}  ok"]
    for field, m in rows.items():
        lines.append(
            f"{field:<13} {str(m['rgb']):<16} {m['min_gb']:>5} {m['min_rgb']:>6} "
            f"{m['luma']:>6}  {'ja' if m['ok'] else 'NEJ'}"
        )
    return "\n".join(lines)
