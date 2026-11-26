"""Headless preview of the DART graphics (no display, no camera, no projector).

Run:
    SDL_VIDEODRIVER=dummy python3 content/games/dart/preview_graphics.py [out_dir]

Writes, per palette:
    scene_<palette>_2p.png    760x580 viewport: wall + board + 2-player 501
    scene_<palette>_6p.png    6-player variant, door on the other side
    zoom_<palette>.png        1:1 crop of bull/treble area, enlarged 4x (nearest)
plus setup.png, board_compare.png and geometry check output on stdout, and a
per-field colour metric table (base colours and measured rendered pixels).
"""

from __future__ import annotations

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
import pygame  # noqa: E402

import palettes  # noqa: E402
import render_board as rb  # noqa: E402
import render_cabinet as rc  # noqa: E402

DEFAULT_OUT = os.environ.get("SKJUTBANA_DART_PREVIEW_DIR", "/tmp/skjutbana_dart_previews")
VIEW = (760, 580)
PX_PER_MM = (0.844, 0.829)
DOOR_W = 214


def model_2p():
    return {
        "title": "501 · Dubbel ut",
        "subtitle": "Bäst av 3 legs",
        "legs_to_win": 2,
        "players": [
            {"name": "Jimmy", "score": 121, "legs": 1, "active": True,
             "darts_this_turn": ["T20", "S1"], "avg": 54.3},
            {"name": "Åsa", "score": 260, "legs": 0, "active": False,
             "darts_this_turn": [], "avg": 48.0},
        ],
        "hint": "Kvar 121: T20 · S11 · D25",
        "message": "Snyggt! 61 hittills",
    }


def model_6p():
    names = ["Jimmy", "Åsa", "Börje", "Maja-Lisa Öberg", "Kalle", "Ingrid"]
    scores = [301, 188, 77, 402, 501, 40]
    avgs = [61.2, 44.9, 70.5, 23.1, None, 55.0]
    players = []
    for i, (n, s, a) in enumerate(zip(names, scores, avgs)):
        players.append({"name": n, "score": s, "legs": [0, 1, 0, 0, 0, 2][i], "active": i == 2,
                        "darts_this_turn": ["S19", "D20"] if i == 2 else [], "avg": a})
    return {
        "title": "501 · Dubbel ut",
        "players": players,
        "hint": "Kvar 77: T19 · D10",
        "message": "Börje: pil 3",
    }


def board_pos(rng, side, board):
    rx, ry = board.radius_px
    if side == "left":
        x_lo, x_hi = DOOR_W + rx + 6, VIEW[0] - rx - 4
    else:
        x_lo, x_hi = rx + 4, VIEW[0] - DOOR_W - rx - 6
    y_lo, y_hi = ry + 4, VIEW[1] - ry - 4
    return (float(rng.uniform(x_lo, x_hi)), float(rng.uniform(y_lo, y_hi)))


def scene(pal_name, model, side, seed, out_path):
    rng = np.random.default_rng(seed)
    board = rb.BoardRenderer(PX_PER_MM, pal_name)
    center = board_pos(rng, side, board)
    screen = pygame.Surface(VIEW)
    bg = rc.render_background(VIEW, seed=seed, light_center=center)
    screen.blit(bg, (0, 0))
    board.blit(screen, center)
    door = pygame.Rect(0, 0, DOOR_W, VIEW[1]) if side == "left" else pygame.Rect(VIEW[0] - DOOR_W, 0, DOOR_W, VIEW[1])
    cab = rc.Cabinet(door, side=side, seed=seed)
    cab.draw(screen, model)
    # some hits on the board
    hits = [(0, -103.0, "T20"), (14, -60.0, "S20"), (-3.5, -165.0, "D20")]
    for i, (xm, ym, lab) in enumerate(hits):
        xy = board.mm_to_px(center, (xm, ym))
        rb.draw_dart_marker(screen, xy, "dart", seed=i + seed)
    lab_xy = board.mm_to_px(center, hits[0][:2])
    rb.draw_hit_label(screen, lab_xy, "T20", 0.8)
    pygame.image.save(screen, out_path)
    return board, center, screen, bg


def zoom(pal_name, out_path):
    board = rb.BoardRenderer(PX_PER_MM, pal_name)
    screen = pygame.Surface((200, 150))
    screen.blit(rc.render_background((200, 150), seed=1), (0, 0))
    c = (100.0, 120.0)
    board.blit(screen, c)
    rb.draw_dart_marker(screen, board.mm_to_px(c, (-20, -101)), "hole")
    big = pygame.transform.scale(screen, (800, 600))
    pygame.image.save(big, out_path)


def lit_metrics(pal_name):
    board = rb.BoardRenderer(PX_PER_MM, pal_name, shadow=False)
    s = board.lit_surface
    rgb = pygame.surfarray.array3d(s).astype(np.float32)
    a = pygame.surfarray.array_alpha(s)
    px = rgb[a == 255]
    lu = palettes.luma(px.T)
    gb = np.minimum(px[:, 1], px[:, 2])
    s2 = rb.BoardRenderer(PX_PER_MM, pal_name, shadow=False).lit_surface
    same = bool((pygame.surfarray.array3d(s2) == pygame.surfarray.array3d(s)).all())
    return (f"  LIT surface (opaque px n={len(px)}): luma min {lu.min():.1f} p5 {np.percentile(lu, 5):.1f}"
            f" mean {lu.mean():.1f} | minGB min {gb.min():.1f} p5 {np.percentile(gb, 5):.1f}"
            f" | deterministic: {same} | bbox {board.bbox} centre {board.center_offset}")


def sweep_frame(pal_name, out_path, highlight_path):
    """Mid-sweep frame (upper part lit, soft band edge) + highlighted T20."""
    board = rb.BoardRenderer(PX_PER_MM, pal_name)
    screen = pygame.Surface(VIEW)
    center = (470.4, 296.7)
    screen.blit(rc.render_background(VIEW, seed=3, light_center=center), (0, 0))
    cab = rc.Cabinet(pygame.Rect(0, 0, DOOR_W, VIEW[1]), "left", seed=3)
    cab.draw(screen, model_2p())
    base = screen.copy()
    board.blit(screen, center)
    lit, rect = board.lit_surface_for(center)
    lit = lit.copy()
    edge = int(rect.h * 0.55)
    feather = 22
    a = pygame.surfarray.pixels_alpha(lit)
    ramp = np.clip((edge - np.arange(rect.h)) / feather, 0, 1)
    a[:] = (a.astype(np.float32) * ramp[None, :]).astype(np.uint8)
    del a
    screen.blit(lit, rect)
    pygame.image.save(screen, out_path)
    scr2 = base
    board.blit(scr2, center)
    board.blit_field(scr2, center, 20, 3)
    xy = board.mm_to_px(center, (4, -103))
    rb.draw_dart_marker(scr2, xy, seed=2)
    rb.draw_hit_label(scr2, xy, "T20", 0.8)
    pygame.image.save(scr2, highlight_path)


def measured_metrics(pal_name):
    board = rb.BoardRenderer(PX_PER_MM, pal_name, shadow=False)
    surf = board.surface
    masks = board.field_masks[(0, 0)]
    rgb = pygame.surfarray.array3d(surf).transpose(1, 0, 2).astype(np.float32)
    out = {}
    for f, m in masks.items():
        px = rgb[m]
        if px.size == 0:
            continue
        lu = palettes.luma(px.T)
        out[f] = {
            "n": int(m.sum()),
            "luma_mean": float(lu.mean()),
            "luma_p5": float(np.percentile(lu, 5)),
            "min_gb_p5": float(np.percentile(np.minimum(px[:, 1], px[:, 2]), 5)),
            "min_gb_min": float(np.minimum(px[:, 1], px[:, 2]).min()),
        }
    return out


def geometry_check():
    """Measure the double band on a rendered board vs. the maths.

    Flat palette: everything black except doubles/trebles (white); wires
    black.  Along the +x, -x, +y, -y axes the pixel coverage between 140 and
    178 mm integrates to the visible double width (8 mm - WIRE_MM) and its
    first moment gives the band centre (166 mm).  Done for an integer and a
    fractional board centre.
    """
    flat = {k: ((0, 0, 0) if isinstance(v, tuple) else v)
            for k, v in palettes.get_palette("klassisk_ljus").items()}
    flat.update(red=(255, 255, 255), green=(255, 255, 255), wire=(0, 0, 0), texture=0.0)
    board = rb.BoardRenderer(PX_PER_MM, flat, shadow=False)
    board.WIRE_SHADOW = 1.0
    board.WIRE_SPEC = 0.0
    # visible double colour = band minus the two half-wires
    exp_w = rb.DOUBLE_OUT_MM - rb.DOUBLE_IN_MM - rb.WIRE_MM
    exp_c = (rb.DOUBLE_OUT_MM + rb.DOUBLE_IN_MM) / 2
    lines = [f"  expected: band width {exp_w:.3f} mm, centre {exp_c:.3f} mm"]
    for frac in ((0, 0), (3, 5)):
        surf = board._surface_for(*frac)
        cx = board._hw + frac[0] / board.SUBPIXEL_STEPS
        cy = board._hh + frac[1] / board.SUBPIXEL_STEPS
        g = pygame.surfarray.array3d(surf)[:, :, 1].astype(np.float64) / 255.0  # [x, y]
        res = []
        for axis, sign in (("x", 1), ("x", -1), ("y", 1), ("y", -1)):
            if axis == "x":
                prof, c0, s = g[:, int(round(cy))], cx, PX_PER_MM[0]
            else:
                prof, c0, s = g[int(round(cx)), :], cy, PX_PER_MM[1]
            idx = np.arange(len(prof), dtype=np.float64)
            d_mm = sign * (idx - c0) / s
            sel = (d_mm > 140) & (d_mm < 178)
            area = prof[sel].sum() / s
            centre = (prof[sel] * d_mm[sel]).sum() / max(prof[sel].sum(), 1e-9)
            res.append(f"{'+' if sign > 0 else '-'}{axis}: w={area:.3f} c={centre:.3f}")
        lines.append(f"  centre frac {frac[0]}/8,{frac[1]}/8 px -> " + "  ".join(res))
    return lines


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_OUT
    os.makedirs(out, exist_ok=True)
    pygame.init()
    print(f"chalk font: {rc.find_chalk_font()}\nnumber font: {rb.find_number_font()}\n")
    for i, name in enumerate(palettes.PALETTE_ORDER):
        print(f"=== {name} ({palettes.PALETTES[name]['label']}) — base colours (Rec.601 luma)")
        print(palettes.format_metrics(name))
        mm = measured_metrics(name)
        print("  rendered pixels (pure field pixels, texture included):")
        for f, m in mm.items():
            print(f"    {f:<13} n={m['n']:>6}  luma mean {m['luma_mean']:6.1f}  p5 {m['luma_p5']:6.1f}"
                  f"  minGB p5 {m['min_gb_p5']:6.1f}  min {m['min_gb_min']:6.1f}")
        scene(name, model_2p(), "left" if i % 2 == 0 else "right", 11 + i,
              os.path.join(out, f"scene_{name}_2p.png"))
        _, _, _, bg = scene(name, model_6p(), "right" if i % 2 == 0 else "left", 21 + i,
                            os.path.join(out, f"scene_{name}_6p.png"))
        zoom(name, os.path.join(out, f"zoom_{name}.png"))
        print(lit_metrics(name))
        sweep_frame(name, os.path.join(out, f"sweep_{name}.png"), os.path.join(out, f"highlight_T20_{name}.png"))
        print()
    bga = pygame.surfarray.array3d(rc.render_background(VIEW, seed=11)).astype(np.float32)
    lu = palettes.luma(bga.transpose(2, 0, 1))
    print(f"background luma: min {lu.min():.1f}  p5 {np.percentile(lu, 5):.1f}  mean {lu.mean():.1f}")
    print("geometry check:")
    for ln in geometry_check():
        print(ln)

    # side-by-side board comparison
    boards = [rb.BoardRenderer(PX_PER_MM, n) for n in palettes.PALETTE_ORDER]
    w = sum(b.size[0] for b in boards) + 40
    cmp_s = pygame.Surface((w, boards[0].size[1] + 40))
    cmp_s.blit(rc.render_background(cmp_s.get_size(), seed=5), (0, 0))
    x = 10
    f = pygame.font.Font(rb.find_number_font(), 18)
    for n, b in zip(palettes.PALETTE_ORDER, boards):
        b.blit(cmp_s, (x + b.size[0] // 2, 10 + b.size[1] // 2))
        t = f.render(palettes.PALETTES[n]["label"], True, (60, 40, 20))
        cmp_s.blit(t, (x + b.size[0] // 2 - t.get_width() // 2, b.size[1] + 12))
        x += b.size[0] + 10
    pygame.image.save(cmp_s, os.path.join(out, "board_compare.png"))

    setup = pygame.Surface(VIEW)
    rc.draw_setup(setup, setup.get_rect(), "Dart – Nytt spel", [
        ("Spel", "501", False),
        ("Utgång", "Dubbel ut", True),
        ("Spelare", "2", False),
        ("Legs", "Bäst av 3", False),
        ("Hjälp", "Visa utgångar", False),
        ("Starta", None, False),
    ], footer="Skjut på pilarna för att ändra · mitten för att starta")
    pygame.image.save(setup, os.path.join(out, "setup.png"))
    print(f"\nwrote PNGs to {out}")


if __name__ == "__main__":
    main()
