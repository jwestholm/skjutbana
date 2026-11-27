"""Glue between DartGame state and the graphics modules (render_board / render_cabinet).

Render discipline (detection): nothing in the picture may change between a shot and the end of the dense decision
window.  The scoreboard model and the hint glow are therefore frozen while a dart is pending and its dense result is not
in yet; hit labels are static (no fade) and are removed only together with a decision.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pygame

_HERE = Path(__file__).resolve().parent


def _load(name):
    key = f"dart_{name}"
    if key in sys.modules:
        return sys.modules[key]
    spec = importlib.util.spec_from_file_location(key, _HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[key] = mod
    spec.loader.exec_module(mod)
    return mod


RB = _load("render_board")
RC = _load("render_cabinet")

PALETTES = [("Klassisk ljus", "klassisk_ljus"), ("Kontrast", "tavla_kontrast"), ("Pastell", "pastell")]
HINT_ALPHA = 150


class Graphics:
    def __init__(self, viewport: pygame.Rect, ppm):
        self.vp = viewport.copy()
        self.ppm = ppm
        self.bg = RC.render_background(self.vp.size, seed=3)
        self.board = None
        self.board_key = None
        self.cab = None
        self.cab_key = None
        self._frozen_model = None
        self._hint_tgt = None
        self._hint_surf = None

    # ------------------------------------------------------------------ preparation (called at game start)
    def prepare(self, game):
        key = (game.palette, self.ppm)
        if key != self.board_key:
            self.board = RB.BoardRenderer(self.ppm, palette=game.palette)
            self.board_key = key
        c = self.center(game)
        self.board.blit(pygame.Surface((1, 1)), c)          # builds the cached surfaces for this sub-pixel centre
        lit, rect = self.board.lit_surface_for(c)
        game.illum_assist_surface = lit
        game.illum_assist_rect = (rect.x - self.vp.x, rect.y - self.vp.y, rect.w, rect.h)
        side = game.cab_side
        cab_rect = (pygame.Rect(self.vp.x, self.vp.y, game.CABINET_W, self.vp.h) if side == "left"
                    else pygame.Rect(self.vp.right - game.CABINET_W, self.vp.y, game.CABINET_W, self.vp.h))
        if (side, tuple(cab_rect)) != self.cab_key:
            self.cab = RC.Cabinet(cab_rect, side=side, seed=5)
            self.cab_key = (side, tuple(cab_rect))
        self._frozen_model = None
        self._hint_tgt = None

    # Game coordinates follow the calibration convention: game c = the centroid of a pygame circle drawn at pixel c,
    # which lies at pixel-index position c - 0.5 (pygame circles cover c-r .. c+r-1).  The board renderer puts its
    # centre exactly on pixel-index position c, so it is drawn half a pixel up-left to sit on game board_c
    # (2026-11-26: otherwise every real hole would be scored 0.5 px = 0.44-0.56 mm off).
    PIXEL_CONVENTION = -0.5

    def center(self, game):
        return (self.vp.x + game.board_c[0] + self.PIXEL_CONVENTION, self.vp.y + game.board_c[1] + self.PIXEL_CONVENTION)

    # ------------------------------------------------------------------ frame
    def draw(self, screen, game):
        if getattr(game, "show_rules", False):
            return self._draw_rules(screen, game)
        if game.phase == "setup":
            return self._draw_setup(screen, game)
        screen.blit(self.bg, self.vp.topleft)
        if self.board is None:
            self.prepare(game)
        c = self.center(game)
        self.board.blit(screen, c)
        frozen = game.pending is not None and not game.pending.get("dense_done")
        if not frozen:
            self._frozen_model = game.scoreboard()
            tgt = self._frozen_model.get("hint_target") if (game.pending is None and game.confirm is None) else self._hint_tgt
            if game.pending is None and game.confirm is None:
                self._hint_tgt = tgt
        model = self._frozen_model or game.scoreboard()
        if self._hint_tgt and game.confirm is None:
            surf = self._hint(c, *self._hint_tgt)
            if surf is not None:
                rect = self.board.surface_rect(c)
                screen.blit(surf[0], (rect.x + surf[1][0], rect.y + surf[1][1]))
        hold, fade = getattr(game, "MARK_HOLD_S", 10.0), getattr(game, "MARK_FADE_S", 1.0)
        marks = [m for m in game.review_marks if m[0] is not None]          # only after the turn (Jimmy)
        for i, (gxy, label, t_placed, _pts) in enumerate(marks):
            age = game.vclock - t_placed
            a = 1.0 if age < hold else max(0.0, 1.0 - (age - hold) / fade)
            if a <= 0:
                continue
            p = (self.vp.x + gxy[0] + self.PIXEL_CONVENTION, self.vp.y + gxy[1] + self.PIXEL_CONVENTION)
            last = False      # no labels on the board: close darts made labels look attached to the wrong dart
            if a >= 1.0:
                RB.draw_dart_marker(screen, p, kind="dart", seed=i + 1)
                if last:
                    RB.draw_hit_label(screen, p, label, age_s=1.0, hold_s=1e9)
                continue
            tmp = pygame.Surface((240, 240), pygame.SRCALPHA)
            q = (120 + p[0] % 1, 120 + p[1] % 1)
            RB.draw_dart_marker(tmp, q, kind="dart", seed=i + 1)
            if last:
                RB.draw_hit_label(tmp, q, label, age_s=1.0, hold_s=1e9)
            tmp.set_alpha(int(255 * a))
            screen.blit(tmp, (int(p[0]) - 120, int(p[1]) - 120))
        ref = os.environ.get("SKJUTBANA_DART_REF_RING")          # diagnostics: pygame ring at board offset (mm)
        if ref and game.phase == "play":
            dx, dy = (float(v) for v in ref.split(","))
            gx = game.board_c[0] + dx * game.ppm[0]
            gy = game.board_c[1] + dy * game.ppm[1]
            rx, ry = 15.9 * game.ppm[0], 15.9 * game.ppm[1]
            cx, cy = int(round(self.vp.x + gx)), int(round(self.vp.y + gy))
            for rr, col in ((1.0, (34, 150, 76)), (0.6, (238, 224, 190))):
                w, h = 2 * int(round(rx * rr)), 2 * int(round(ry * rr))      # even: centroid at pixel c-0.5 = game c
                pygame.draw.ellipse(screen, col, pygame.Rect(cx - w // 2, cy - h // 2, w, h))
        if self.cab is not None:
            self.cab.draw(screen, self._cab_model(model))
        if game.phase == "between":
            if game.show is not None:
                self._banner(screen, game.show["text"], game.show.get("sub", ""), at_top=True)
            nm = getattr(game, "between_text", "")
            if getattr(game, "_mark_required", False):
                self._banner(screen, "Markera tavlan", nm.split(". ", 1)[1] if ". " in nm else "",
                             over_board=True, big=True)
            else:
                self._banner(screen, nm.split(". ")[0] if ". " in nm else nm,
                             nm.split(". ", 1)[1] + "  (Enter = klar)" if ". " in nm else "Enter = vidare",
                             over_board=True, big=True)
        elif game.confirm is not None:
            self._draw_confirm(screen, game)              # K / Backspace also work while the board re-references
        elif game.phase == "prepare":
            # on the chalkboard (top), never over the board: the reference sweep is drawn over the board
            why = getattr(game, "prepare_reason", "")
            # Jimmy 2026-11-27: it must be unmistakable that you have to wait (shots during this pause are lost)
            self._banner(screen, "VÄNTA", ("markera tavlan" if why == "markera" else
                                           "tavlan flyttas" if why == "flytt" else "tavlan förbereds")
                         + (f" – sedan {game.game.player.name}" if game.game else ""), at_top=True, big=True)
            if game.show is not None:
                self._banner(screen, game.show["text"], game.show.get("sub", ""), big=bool(game.show.get("big")))
        elif game.confirm is not None:
            self._draw_confirm(screen, game)
        else:
            if game.phase == "play" and game.game is not None and not game.game.finished:
                # always say whether a dart may be thrown now (chalkboard top, never over the board)
                if game.accepting():
                    self._banner(screen, game.game.player.name, "kan skjuta", at_top=True, big=True)
                else:
                    cpu = game._cpu_turn() if hasattr(game, "_cpu_turn") else False
                    self._banner(screen, "VÄNTA", f"{game.game.player.name} kastar" if cpu else
                                 ("mäter skottet" if game.pending is not None else "inte klar än"),
                                 at_top=True, big=True)
            if game.show is not None:
                self._banner(screen, game.show["text"], game.show.get("sub", ""), big=bool(game.show.get("big")))
        if game.phase == "over":
            # the winner over the board, big (2026-11-27: the small chalkboard banner cut its help line)
            self._banner(screen, model.get("message", ""), "Enter: ny omgång · Backspace: ångra sista pilen",
                         over_board=True, big=True)

    def _hint(self, c, number, mult):
        key = (number, mult, round(c[0] * 8), round(c[1] * 8))
        if self._hint_surf is None or self._hint_surf[0] != key:
            surf, off = self.board.field_surface(number, mult, c)
            if surf is None:
                self._hint_surf = (key, None)
            else:
                s = surf.copy()
                s.set_alpha(HINT_ALPHA)
                self._hint_surf = (key, (s, off))
        return self._hint_surf[1]

    def _cab_model(self, m):
        players = [dict(name=p["name"], score=p["score"], legs=p["legs"], active=p["active"],
                        darts_this_turn=p["darts_this_turn"], avg=p["avg"], marks=p.get("marks"))
                   for p in m["players"]]
        return dict(title=m["title"], players=players, hint=m.get("hint", ""), message=m.get("message", ""),
                    mode=m.get("mode"), legs_to_win=m.get("legs_to_win", 0))

    # ------------------------------------------------------------------ overlays (drawn only after a decision)
    def _panel(self, screen, w, h, center=None):
        r = pygame.Rect(0, 0, w, h)
        r.center = center or self.vp.center
        s = pygame.Surface(r.size, pygame.SRCALPHA)
        s.fill((20, 26, 22, 225))
        pygame.draw.rect(s, (236, 226, 190), s.get_rect(), 2, border_radius=10)
        screen.blit(s, r.topleft)
        return r

    def _font(self, size):
        if not hasattr(self, "_fonts"):
            self._fonts = {}
        if size not in self._fonts:
            path = RC.find_print_font() if hasattr(RC, "find_print_font") else None
            self._fonts[size] = pygame.font.Font(path, size)
        return self._fonts[size]

    def _banner(self, screen, text, sub="", over_board=False, big=False, at_top=False):
        f, fs = self._font(96 if big else 40), self._font(26 if big else 20)
        t = f.render(text, True, (252, 246, 222))
        on_cab = self.cab is not None and not over_board
        if True:                                            # all text must be visible (Jimmy 2026-11-27)
            room = self.cab.rect.w - 56 if on_cab else self.vp.w - 60
            size = 26 if big else 20
            while size > 20 and fs.size(sub)[0] > room:
                size -= 1
                fs = self._font(size)
            tsize = 96 if big else 40
            while t.get_width() > room and tsize > (26 if on_cab else 18):
                tsize = max(26 if on_cab else 18, int(tsize * 0.9))
                f = self._font(tsize)
                t = f.render(text, True, (252, 246, 222))
        def wrapped(value, font):
            lines, line = [], ""
            for word in value.split():
                trial = (line + " " + word).strip()
                if line and font.size(trial)[0] > room:
                    lines.append(line)
                    line = word
                else:
                    line = trial
            return lines + ([line] if line else [])
        titles = [f.render(ln, True, (252, 246, 222)) for ln in wrapped(text, f)]
        subs = [fs.render(ln, True, (220, 214, 190)) for ln in wrapped(sub, fs)]
        w = max([s.get_width() for s in titles + subs] or [0]) + 48
        if self.cab is not None and not over_board:
            w = min(w, self.cab.rect.w - 8)
        th = sum(s.get_height() + 2 for s in titles)
        h = th + 24 + sum(s.get_height() + 4 for s in subs)
        centre = None if over_board or self.cab is None else self.cab.rect.center
        if at_top and self.cab is not None:
            centre = (self.cab.rect.centerx, self.cab.rect.top + 16 + h // 2)
        r = self._panel(screen, w, h, centre)
        y = r.y + 10
        for line in titles:
            screen.blit(line, line.get_rect(midtop=(r.centerx, y)))
            y += line.get_height() + 2
        y += 4
        for line in subs:
            screen.blit(line, line.get_rect(midtop=(r.centerx, y)))
            y += line.get_height() + 4

    def _draw_confirm(self, screen, game):
        c = game.confirm
        f, fs = self._font(30), self._font(19)
        r = self._panel(screen, 420, 190)
        rec = c.get("rec") or {}
        head = rec.get("title") or (f"Kontrollera pilen: {rec.get('reason')}" if rec.get("reason") else "Kontrollera pilen")
        title = f.render(head, True, (252, 246, 222))
        if title.get_width() > r.w - 20:
            title = fs.render(head, True, (252, 246, 222))
        screen.blit(title, title.get_rect(midtop=(r.centerx, r.y + 12)))
        x = r.x + 20
        y = r.y + 64
        for i, d in enumerate(c["cands"][:8]):
            sel = c["idx"] == i
            lab = f.render(d.label, True, (40, 34, 20) if sel else (252, 246, 222))
            box = lab.get_rect(topleft=(x, y)).inflate(16, 8)
            if sel:
                pygame.draw.rect(screen, (246, 214, 92), box, border_radius=6)
            else:
                pygame.draw.rect(screen, (236, 226, 190), box, 1, border_radius=6)
            screen.blit(lab, (x, y))
            x = box.right + 10
        for k, line in enumerate(["Vänster/höger: välj fält · Enter: räkna valt fält",
                                  "M = miss   ·   R = räknas inte, skjut igen"]):
            t = fs.render(line, True, (220, 214, 190))
            screen.blit(t, t.get_rect(midtop=(r.centerx, r.y + 118 + 26 * k)))
        if c.get("xy") is not None:
            p = (self.vp.x + c["xy"][0], self.vp.y + c["xy"][1])
            pygame.draw.circle(screen, (246, 214, 92), (round(p[0]), round(p[1])), 9, 2)

    # ------------------------------------------------------------------ rules page
    def _draw_rules(self, screen, game):
        """How to play the chosen game; every line wrapped and fitted so all text is visible."""
        R = sys.modules[type(game).__module__].R            # the game's own rules module
        title, lines = R.rules_text(game.options())
        screen.fill((16, 22, 18), self.vp)
        box = self.vp.inflate(-40, -30)
        foot = "Valfri tangent: tillbaka"
        for size in range(30, 13, -1):
            f, ft = self._font(size), self._font(int(size * 1.5))
            wrapped = []
            for ln in lines:
                if not ln:
                    wrapped.append("")
                    continue
                cur = ""
                for w in ln.split(" "):
                    t = (cur + " " + w).strip()
                    if f.size(t)[0] <= box.w - 20:
                        cur = t
                    else:
                        wrapped.append(cur)
                        cur = w
                wrapped.append(cur)
            lh = int(f.get_linesize() * 1.08)
            need = ft.get_linesize() + 16 + lh * len(wrapped) + 12 + f.get_linesize()
            if need <= box.h and ft.size(title)[0] <= box.w:
                break
        y = box.y
        t = ft.render(title, True, (252, 246, 222))
        screen.blit(t, t.get_rect(midtop=(box.centerx, y)))
        y += ft.get_linesize() + 16
        for ln in wrapped:
            if ln:
                screen.blit(f.render(ln, True, (232, 226, 204)), (box.x + 10, y))
            y += lh
        ff = self._font(max(14, size - 6))
        st = ff.render(foot, True, (190, 184, 160))
        screen.blit(st, st.get_rect(midbottom=(box.centerx, box.bottom)))

    # ------------------------------------------------------------------ setup
    def _draw_setup(self, screen, game):
        rows = game.setup_rows()
        sel = game.setup_row % len(rows)
        title = game.SETUP_TITLES[getattr(game, "setup_page", 0) % 3]
        RC.draw_setup(screen, self.vp, title, [(a, b if b != "" else None, i == sel) for i, (a, b, _k) in enumerate(rows)],
                      footer="Upp/ner: välj · Vänster/höger: ändra · Enter: starta\nTab: fler val · R: regler · Esc: meny")
