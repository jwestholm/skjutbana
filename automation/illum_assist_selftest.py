"""Selftest: gentle illumination assist (src/engine/illum_assist.py); CPU only, synthetic frames.

Synthetic camera = game coordinates (patched y map).  The scan band is drawn exactly where illum_assist puts it at
each render time; outside the band the "game" may be animated and BRIGHTER than the band (the 2026-11-26 live
failure: balloon background ~220 vs band 150 produced false holes with a brightest-frames composite)."""
from types import SimpleNamespace as S
from unittest.mock import patch

import cv2
import numpy as np

import src.engine.illum_assist as ia

H, W = 300, 400
VP = (0, 0, W, H)


def scan_frames(rng, t0, dots=(), animated=False, fps=25):
    out = []
    band = ia.SCAN_BAND * H
    n = int((ia.SCAN_S + 0.1) * fps)
    for k in range(n):
        rt = k / fps
        c = -band / 2 + (H + band) * min(1.0, rt / ia.SCAN_S)
        g = (rng.uniform(150, 240, (H, W)) if animated else np.full((H, W), 40.0)).astype(np.float32)
        yy = np.arange(H)[:, None]
        g = np.where(np.abs(yy - c) <= band / 2, 150.0, g)
        g = (g + rng.normal(0, 2, g.shape)).clip(0, 255).astype(np.uint8)
        cv2.circle(g, (100, 100), 2, 10, -1)                       # old hole: dark in every pass
        for d in dots:
            cv2.circle(g, d, 2, 20, -1)
        out.append(S(frame_bgr=np.dstack([g, g, g]), timestamp=t0 + rt + ia.LATENCY_S))
    return out


def rect_frames(rng, t0, rect, tex, alpha, dots=(), fps=25):
    """Band shows the game's own lit surface (tex) only inside rect; everything else is bright animated content."""
    rx, ry, rw, rh = rect
    band = ia.SCAN_BAND * rh
    out = []
    for k in range(int((ia.SCAN_S + 0.1) * fps)):
        rt = k / fps
        c = ry - band / 2 + (rh + band) * min(1.0, rt / ia.SCAN_S)
        g = rng.uniform(150, 240, (H, W)).astype(np.float32)
        yy, xx = np.mgrid[0:H, 0:W]
        inside = (xx >= rx) & (xx < rx + rw) & (yy >= ry) & (yy < ry + rh) & (np.abs(yy - c) <= band / 2)
        sub = np.zeros((H, W), np.float32)
        sub[ry:ry + rh, rx:rx + rw] = tex
        al = np.zeros((H, W), np.float32)
        al[ry:ry + rh, rx:rx + rw] = alpha
        g = np.where(inside & (al > 250), sub, g)
        g = (g + rng.normal(0, 2, g.shape)).clip(0, 255).astype(np.uint8)
        for d in dots:
            cv2.circle(g, d, 2, 20, -1)
        out.append(S(frame_bgr=np.dstack([g, g, g]), timestamp=t0 + rt + ia.LATENCY_S))
    return out


def rect_case():
    rect = (100, 60, 200, 160)
    rng = np.random.default_rng(5)
    tex = rng.uniform(140, 230, (160, 200)).astype(np.float32)        # fixed textured "board"
    yy, xx = np.mgrid[0:160, 0:200]
    alpha = np.where(((xx - 100) / 100) ** 2 + ((yy - 80) / 80) ** 2 <= 1, 255, 0).astype(np.uint8)
    a = ia.IllumAssist()
    a.ref_crop = (0, 0, W, H)
    info = lambda kind, t0: dict(kind=kind, mode="scan", vp=VP, t0=t0, peak_ts=t0, rect=rect, alpha=alpha)
    for kind, t0, dots in (("reference", 10.0, ()), ("reference_check", 20.0, ()),
                           ("measure", 30.0, [(200, 140), (30, 30)])):      # one inside the board, one outside the rect
        a._process(info(kind, t0), rect_frames(np.random.default_rng(int(t0)), t0, rect, tex, alpha, dots))
    r = a.results[-1]
    assert a.ref_checked and r["n_holes"] == 1 and r["valid"], r
    h = r["holes"][0]
    assert abs(h["x"] - 200) < 1 and abs(h["y"] - 140) < 1, r


def ring_frames(rng, t0, rect, tex, alpha, focus, dots=(), fps=25, scan_s=2.0):
    """Ring sweep: lit content where |dist(focus) - c(t)| <= band/2 inside rect; animated bright content elsewhere."""
    rx, ry, rw, rh = rect
    fx, fy, sx, sy, rmax = focus
    band = ia.SCAN_BAND * rmax
    yy, xx = np.mgrid[0:H, 0:W]
    dist = np.hypot((xx - fx) / sx, (yy - fy) / sy)
    sub = np.zeros((H, W), np.float32)
    sub[ry:ry + rh, rx:rx + rw] = tex
    al = np.zeros((H, W), np.float32)
    al[ry:ry + rh, rx:rx + rw] = alpha
    out = []
    for k in range(int((scan_s + 0.1) * fps)):
        rt = k / fps
        c = -band / 2 + (rmax + band) * min(1.0, rt / scan_s)
        g = rng.uniform(150, 240, (H, W)).astype(np.float32)
        on = (np.abs(dist - c) <= band / 2) & (al > 250)
        g = np.where(on, sub, g)
        g = (g + rng.normal(0, 2, g.shape)).clip(0, 255).astype(np.uint8)
        for d in dots:
            cv2.circle(g, d, 2, 20, -1)
        out.append(S(frame_bgr=np.dstack([g, g, g]), timestamp=t0 + rt + ia.LATENCY_S))
    return out


def ring_case():
    rect = (100, 60, 200, 160)
    rng = np.random.default_rng(6)
    tex = rng.uniform(140, 230, (160, 200)).astype(np.float32)
    yy, xx = np.mgrid[0:160, 0:200]
    alpha = np.where(((xx - 100) / 100) ** 2 + ((yy - 80) / 80) ** 2 <= 1, 255, 0).astype(np.uint8)
    focus = (230.0, 120.0, 1.0, 1.0, 230.0)          # off-centre focus, units = px
    a = ia.IllumAssist()
    a.ref_crop = (0, 0, W, H)
    info = lambda kind, t0: dict(kind=kind, mode="scan", vp=VP, t0=t0, peak_ts=t0, rect=rect, alpha=alpha,
                                 focus=focus, scan_s=2.0)
    for kind, t0, dots in (("reference", 10.0, ()), ("reference_check", 20.0, ()),
                           ("measure", 30.0, [(180, 160), (30, 30)])):
        a._process(info(kind, t0), ring_frames(np.random.default_rng(int(t0)), t0, rect, tex, alpha, focus, dots))
    r = a.results[-1]
    assert a.ref_checked and r["n_holes"] == 1 and r["valid"], r
    h = r["holes"][0]
    assert abs(h["x"] - 180) < 1 and abs(h["y"] - 160) < 1, r


def object_frames(rng, t0, lit_mask, dots=(), fps=25):
    """Objects mode: flat LEVEL grey inside the lit object mask during the hold, bright animation elsewhere."""
    f, hold = ia.CIRCLE_FADE_S, ia.CIRCLE_HOLD_S
    out = []
    for k in range(int((2 * f + hold + 0.1) * fps)):
        rt = k / fps
        g = rng.uniform(150, 240, (H, W)).astype(np.float32)
        if f <= rt <= f + hold:
            g = np.where(lit_mask, float(ia.LEVEL), g)
        g = (g + rng.normal(0, 2, g.shape)).clip(0, 255).astype(np.uint8)
        for d in dots:
            cv2.circle(g, d, 2, 20, -1)
        out.append(S(frame_bgr=np.dstack([g, g, g]), timestamp=t0 + rt + ia.LATENCY_S))
    return out


def objects_case():
    import contextlib, io, json as _json
    a = ia.IllumAssist()
    a.ref_crop = (0, 0, W, H)
    run(a, "reference", 10.0)                                   # full scan reference (static dark game)
    run(a, "reference_check", 20.0)
    shapes = [dict(object_id="can", aabb=[200, 120, 40, 60], shape=None),
              dict(object_id="duck", aabb=[300, 120, 50, 40], shape=None)]
    lit = ia._shapes_mask(shapes, (W, H), ia.OBJECT_MARGIN)
    info = dict(kind="measure", mode="objects", vp=VP, t0=30.0, peak_ts=30.0, shapes=shapes,
                rule=dict(status="UNCERTAIN", object_id=None, shot_id=7))
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), patch.object(ia, "_camera_to_game", lambda x, y: (x, y)):
        a._process(info, object_frames(np.random.default_rng(30), 30.0, lit, dots=[(220, 150), (60, 60)]))
    line = [l for l in buf.getvalue().splitlines() if l.startswith("[OBJECT-LIGHT]")]
    assert line, buf.getvalue()
    d = _json.loads(line[0].split(" ", 1)[1])
    assert d["would_award"] == "can" and d["valid"] and d["n_holes"] == 1, d     # the dot outside both objects is ignored


def run(a, kind, t0, **kw):
    a._process(dict(kind=kind, mode="scan", vp=VP, t0=t0, peak_ts=t0), scan_frames(np.random.default_rng(int(t0)), t0, **kw))
    return a.results[-1]


def main():
    gy = np.repeat(np.arange(H, dtype=np.float32)[:, None], W, axis=1)
    gx = np.repeat(np.arange(W, dtype=np.float32)[None, :], H, axis=0)
    with patch.object(ia, "_game_y_map", return_value=gy), patch.object(ia, "_game_x_map", return_value=gx):
        rect_case()
        ring_case()
        objects_case()
        for animated in (False, True):
            a = ia.IllumAssist()
            a.ref_crop = (0, 0, W, H)
            run(a, "reference", 10.0, animated=animated)
            r = run(a, "reference_check", 20.0, animated=animated)
            assert a.ref_checked and not r["holes"], (animated, r)          # no shot -> nothing new
            assert r["min_lit_frames"] >= 3, r
            r = run(a, "measure", 30.0, dots=[(250, 180)], animated=animated)
            h = r["holes"]
            assert len(h) == 1 and abs(h[0]["x"] - 250) < 1 and abs(h[0]["y"] - 180) < 1, (animated, r)
            r = run(a, "measure", 40.0, dots=[(250, 180)], animated=animated)
            assert not r["holes"], (animated, r)                             # reference updated
        # a null control that finds a new blob must NOT validate the reference (Codex 2026-11-26)
        a = ia.IllumAssist()
        a.ref_crop = (0, 0, W, H)
        run(a, "reference", 50.0)
        r = run(a, "reference_check", 60.0, dots=[(200, 150)])
        assert r["n_holes"] == 1 and not a.ref_checked, r
        r = run(a, "reference_check", 70.0, dots=[(200, 150)])
        assert r["n_holes"] == 0 and a.ref_checked and r["valid"], r
        # tape fold: a dark pellet core with a darkened flap streak and a bright lifted lobe beside it -> the
        # reported position is the darkest core (2026-11-27 real dart: centroid 10 mm off, core in the right field)
        a = ia.IllumAssist()
        a.ref_crop = (0, 0, W, H)
        run(a, "reference", 80.0)
        run(a, "reference_check", 90.0)
        def fold_frames(rng, t0):
            fr = scan_frames(rng, t0, dots=[])
            for f in fr:
                g = f.frame_bgr[:, :, 0].copy()
                lit = g > 100
                cv2.line(g, (200, 150), (216, 150), 95, 3)           # darkened flap streak (shadow of the fold)
                cv2.circle(g, (212, 158), 4, 255, -1)               # bright lifted tape
                cv2.circle(g, (200, 150), 2, 15, -1)                # the pellet hole (darkest)
                g = np.where(lit, g, f.frame_bgr[:, :, 0])
                f.frame_bgr = np.dstack([g, g, g])
            return fr
        a._process(dict(kind="measure", mode="scan", vp=VP, t0=100.0, peak_ts=100.0), fold_frames(np.random.default_rng(100), 100.0))
        r = a.results[-1]
        hh = r["holes"][0]
        assert hh.get("bipolar_change") and hh.get("refined") == "core", r
        assert abs(hh["x"] - 200) <= 1.5 and abs(hh["y"] - 150) <= 1.5, hh
        # lit photos of known holes: an old hole that got bigger (pellet through it) vs one that did not change
        a = ia.IllumAssist()
        a.ref_crop = (0, 0, W, H)
        def holes_frames(rng, t0, big):
            fr = scan_frames(rng, t0, dots=[])
            for f in fr:
                g = f.frame_bgr[:, :, 0].copy()
                lit = g > 100
                cv2.circle(g, (150, 150), 2, 20, -1)                    # old hole A
                cv2.circle(g, (250, 150), 4 if big else 2, 20, -1)      # old hole B: enlarged by the new shot
                g = np.where(lit, g, f.frame_bgr[:, :, 0])
                f.frame_bgr = np.dstack([g, g, g])
            return fr
        watch = [(150.0, 150.0), (250.0, 150.0)]
        with patch.object(ia, "_game_to_camera", lambda x, y: (x, y)):
            for kind, t0, big in (("reference", 200.0, False), ("reference_check", 210.0, False), ("measure", 220.0, True)):
                a._process(dict(kind=kind, mode="scan", vp=VP, t0=t0, peak_ts=t0, watch=watch), holes_frames(np.random.default_rng(int(t0)), t0, big))
        wm = {tuple(w["game_xy"]): w for w in a.results[-1]["watch"]}
        assert wm[(250.0, 150.0)]["mass"] > 5 * max(wm[(150.0, 150.0)]["mass"], 0.05), wm
        assert wm[(150.0, 150.0)]["peak"] < 0.1 <= wm[(250.0, 150.0)]["peak"], wm
        nul = {tuple(w["game_xy"]): w for w in a.results[-2]["watch"]}          # the null control (no shot)
        assert all(w["peak"] < 0.1 for w in nul.values()), nul
        # Shots a game decided without a pass (illum_wants_measure False) leave their holes out of the reference.
        # Live 2026-12-02: four skipped object hits + one new hole -> the capped list (3) held only old holes and
        # a real hit became MISS. Their object-path positions are remembered and dropped until a full pass.
        a = ia.IllumAssist()
        a.ref_crop = (0, 0, W, H)
        run(a, "reference", 300.0)
        run(a, "reference_check", 310.0)
        old = [(60, 60), (120, 220), (300, 60), (340, 240)]
        game = S(illum_wants_measure=lambda peak: False, illum_settle_s=0.01)
        with patch.object(ia, "_game", return_value=game), patch("src.engine.board_audit._unresolved_shot", return_value=False):
            for k, (x, y) in enumerate(old):
                peak = 320.0 + k
                a.objects[round(peak, 3)] = dict(shapes=[], status="PHYSICAL_HIT", object_id="o", shot_id=k, hole=[x + 0.4, y - 0.3])
                a.pending.append(dict(peak_ts=peak))
                a._maybe_start("scan", VP, peak + 1.0)
                assert a.results[-1]["kind"] == "skipped" and a.state == "idle", a.results[-1]
        assert len(a.decided_holes) == 4, a.decided_holes
        r = run(a, "measure", 330.0, dots=old + [(250, 180)])
        assert r["decided_dropped"] == 4 and r["n_holes"] == 1, r
        assert abs(r["holes"][0]["x"] - 250) < 1 and abs(r["holes"][0]["y"] - 180) < 1, r
        assert not a.decided_holes, a.decided_holes                           # absorbed by the full pass
        r = run(a, "measure", 340.0, dots=old + [(250, 180)])
        assert r["n_holes"] == 0 and "decided_dropped" not in r, r
        # An invalid pass (too few lit frames, e.g. camera frames dropped under load) must not overwrite the
        # reference: live 2026-12-02 the next pass then reported 7 false holes.
        a = ia.IllumAssist()
        a.ref_crop = (0, 0, W, H)
        run(a, "reference", 400.0)
        run(a, "reference_check", 410.0)
        ref_before = a.ref.copy()
        a._process(dict(kind="measure", mode="scan", vp=VP, t0=420.0, peak_ts=420.0),
                   scan_frames(np.random.default_rng(420), 420.0, dots=[(250, 180)])[::5])
        r = a.results[-1]
        assert not r["valid"] and r["min_lit_frames"] < ia.MIN_LIT_FRAMES, r
        assert np.array_equal(a.ref, ref_before), "invalid pass changed the reference"
        r = run(a, "measure", 430.0, dots=[(250, 180)])
        assert r["valid"] and r["n_holes"] == 1 and abs(r["holes"][0]["x"] - 250) < 1, r   # still new, still found
        # A reference with too few lit frames is not accepted (live 2026-12-02: 1 lit frame at game start made every
        # later check invalid and the scan never got ready); a well-lit check repairs a noisy reference.
        a = ia.IllumAssist()
        a.ref_crop = (0, 0, W, H)
        a._process(dict(kind="reference", mode="scan", vp=VP, t0=500.0), scan_frames(np.random.default_rng(500), 500.0)[::6])
        assert a.ref is None and "error" in a.results[-1] and a._ref_retry_at > 0, a.results[-1]
        bad, _ = ia._composite(dict(kind="reference", mode="scan", vp=VP, t0=510.0),
                               scan_frames(np.random.default_rng(510), 510.0)[::6], (0, 0, W, H))
        a.ref = bad.astype(np.float32)                    # as an older build accepted it (frames dropped at start)
        checks = [run(a, "reference_check", 520.0 + 10 * k) for k in range(3)]
        assert a.ref_checked and checks[-1]["valid"] and checks[-1]["n_holes"] == 0, checks     # repaired, ready
        # A stalled main loop: the band stays drawn where it was for 0.5 s while the schedule moves on (live
        # 2026-12-02, memory pressure, main_ack up to 1.4 s -> a row of false holes). The draw log keeps it right.
        content = np.full((H, W), 200.0, np.float32)
        for cy in range(15, H, 30):
            for cx in range(15, W, 30):
                cv2.circle(content, (cx, cy), 2, 20.0, -1)
        def stalled_frames(rng, t0, fps=25, stall=(0.4, 0.9)):
            out, draws = [], []
            band = ia.SCAN_BAND * H
            for k in range(int((ia.SCAN_S + 0.1) * fps)):
                rt = k / fps
                drawn = stall[0] if stall[0] <= rt < stall[1] else rt
                u = min(1.0, drawn / ia.SCAN_S)
                draws.append((t0 + rt, u))
                c = -band / 2 + (H + band) * u
                g = content.copy()                              # bright game content with text-like dark marks
                yy = np.arange(H)[:, None]
                g = np.where(np.abs(yy - c) <= band / 2, 150.0, g)
                g = (g + rng.normal(0, 2, g.shape)).clip(0, 255).astype(np.uint8)
                cv2.circle(g, (100, 100), 2, 10, -1)
                out.append(S(frame_bgr=np.dstack([g, g, g]), timestamp=t0 + rt + ia.LATENCY_S))
            return out, draws
        a = ia.IllumAssist()
        a.ref_crop = (0, 0, W, H)
        run(a, "reference", 600.0)
        run(a, "reference_check", 610.0)
        fr, draws = stalled_frames(np.random.default_rng(620), 620.0)
        a._process(dict(kind="measure", mode="scan", vp=VP, t0=620.0, peak_ts=620.0, _draws=draws), fr)
        r = a.results[-1]
        assert r["n_holes"] == 0 and r["max_draw_gap_ms"] < 100, r     # no false holes (rows the band skipped
        assert not r["valid"] and a._fresh_ref_needed == a.gen, r        # invalid -> fresh reference before SKJUT!
        #                                                                after the stall make it invalid -> UNKNOWN)
        b = ia.IllumAssist()
        b.ref_crop = (0, 0, W, H)
        run(b, "reference", 600.0)
        run(b, "reference_check", 610.0)
        fr, _ = stalled_frames(np.random.default_rng(620), 620.0)
        b._process(dict(kind="measure", mode="scan", vp=VP, t0=620.0, peak_ts=620.0), fr)
        assert b.results[-1]["n_holes"] > 0, b.results[-1]               # the schedule alone: false holes
        # bounded progression (Jimmy 2026-12-03): the band PAUSES during the stall and continues where it was ->
        # every row lit, the pass runs 0.5 s longer and stays valid; a new hole is still found exactly
        def paused_frames(rng, t0, dots=(), fps=25, stall=(0.4, 0.9)):
            out, draws = [], []
            band = ia.SCAN_BAND * H
            pause = stall[1] - stall[0]
            for k in range(int((ia.SCAN_S + pause + 0.1) * fps)):
                rt = k / fps
                drawn = rt if rt < stall[0] else stall[0] if rt < stall[1] else rt - pause
                u = min(1.0, drawn / ia.SCAN_S)
                draws.append((t0 + rt, u))
                c = -band / 2 + (H + band) * u
                g = content.copy()
                yy = np.arange(H)[:, None]
                g = np.where(np.abs(yy - c) <= band / 2, 150.0, g)
                g = (g + rng.normal(0, 2, g.shape)).clip(0, 255).astype(np.uint8)
                cv2.circle(g, (100, 100), 2, 10, -1)
                for d in dots:
                    cv2.circle(g, d, 2, 20, -1)
                out.append(S(frame_bgr=np.dstack([g, g, g]), timestamp=t0 + rt + ia.LATENCY_S))
            return out, draws
        p = ia.IllumAssist()
        p.ref_crop = (0, 0, W, H)
        run(p, "reference", 600.0)
        run(p, "reference_check", 610.0)
        span = ia.SCAN_S + 0.5
        fr, draws = paused_frames(np.random.default_rng(630), 630.0)
        p._process(dict(kind="measure", mode="scan", vp=VP, t0=630.0, peak_ts=630.0, _draws=draws, span_s=span), fr)
        r = p.results[-1]
        assert r["valid"] and r["n_holes"] == 0 and r["min_lit_frames"] >= 3, r
        fr, draws = paused_frames(np.random.default_rng(640), 640.0, dots=[(250, 180)])
        p._process(dict(kind="measure", mode="scan", vp=VP, t0=640.0, peak_ts=640.0, _draws=draws, span_s=span), fr)
        r = p.results[-1]
        h = r["holes"]
        assert r["valid"] and len(h) == 1 and abs(h[0]["x"] - 250) < 1 and abs(h[0]["y"] - 180) < 1, r
        # the drawing side: a 0.5 s gap between two draws moves the band by one step, not by the schedule
        q = ia.IllumAssist()
        q.t0 = 0.0
        q.pass_info = dict(mode="scan", scan_s=ia.SCAN_S, band=ia.SCAN_BAND, level=ia.LEVEL, kind="measure")
        import pygame
        scr = pygame.Surface((W, H))
        q._draw(scr, (0, 0, W, H), 0.30)
        q._draw(scr, (0, 0, W, H), 0.80)                                  # 0.5 s stall
        u0, u1 = q.pass_info["_draws"][0][1], q.pass_info["_draws"][1][1]
        assert abs(u1 - u0 - ia.MAX_DRAW_STEP_S / ia.SCAN_S) < 1e-9, (u0, u1)
        # too few frames -> error, never a hole
        a._process(dict(kind="measure", mode="circles", vp=VP, t0=0.0, discs=[(50, 50)], peak_ts=1.0),
                   [S(frame_bgr=np.zeros((H, W, 3), np.uint8), timestamp=0.0)] * 3)
        assert "error" in a.results[-1] and not a.results[-1].get("holes"), a.results[-1]
        c = ia.IllumAssist()
        c.ref_crop = (0, 0, W, H)
        run(c, "reference", 700.0)
        run(c, "reference_check", 710.0)
        assert getattr(c, "_fresh_ref_needed", None) is None
        c._process(dict(kind="measure", mode="scan", vp=VP, t0=720.0, peak_ts=720.0),
                   [S(frame_bgr=np.zeros((H, W, 3), np.uint8), timestamp=720.0)] * 2)       # too few frames -> error
        assert "error" in c.results[-1] and c._fresh_ref_needed == c.gen, c.results[-1]
        # coverage (Codex 2026-12-03): upper half well lit, lower half never lit -> NOT valid (no MISS from it)
        d = ia.IllumAssist()
        d.ref_crop = (0, 0, W, H)
        run(d, "reference", 800.0)
        run(d, "reference_check", 810.0)
        half = paused_frames(np.random.default_rng(820), 820.0)[0][:int(0.5 * ia.SCAN_S * 25)]
        hd = [(820.0 + k / 25, min(0.5, (k / 25) / ia.SCAN_S)) for k in range(len(half))]
        d._process(dict(kind="measure", mode="scan", vp=VP, t0=820.0, peak_ts=820.0, _draws=hd), half * 2)
        r = d.results[-1]
        assert not r.get("valid") and r.get("min_lit_frames", 0) < 3, r
        # a capped (incomplete) band is never valid
        fr, draws = paused_frames(np.random.default_rng(830), 830.0)
        d._process(dict(kind="measure", mode="scan", vp=VP, t0=830.0, peak_ts=830.0, _draws=draws, span_s=ia.SCAN_S + 0.5,
                        band_incomplete=True), fr)
        assert not d.results[-1]["valid"], d.results[-1]
        # generation race (Codex 2026-12-03): a reset while a pass is analysed -> nothing from the old pass is kept
        e = ia.IllumAssist()
        e.ref_crop = (0, 0, W, H)
        run(e, "reference", 900.0)
        run(e, "reference_check", 910.0)
        old_gen = e.gen
        real = ia._composite
        def reset_midway(*args, **kw):
            out = real(*args, **kw)
            e.reset()                                    # the main thread resets during the analysis
            return out
        with patch.object(ia, "_composite", side_effect=reset_midway):
            e._process(dict(kind="reference_check", mode="scan", vp=VP, t0=920.0, peak_ts=920.0, gen=old_gen),
                       scan_frames(np.random.default_rng(920), 920.0))
        assert e.ref is None and not e.ref_checked and "discarded" in e.results[-1].get("error", ""), e.results[-1]
    a = ia.IllumAssist()
    a.state, a.t0 = "pass", 100.0
    assert a.blocks(100.5) and not a.blocks(99.0)
    a.state, a.t_end = "idle", 102.0
    assert a.blocks(102.3) and not a.blocks(103.0)
    assert ia.mode() is None                                                 # default off
    print("illum_assist_selftest: OK")


if __name__ == "__main__":
    main()
