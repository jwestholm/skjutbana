"""Menu screensaver (Jimmy 2026-12-02): framed pictures on black, one at a time, cross-faded.

After `idle_s` seconds without input in a menu (or the start screen), each picture is shown for `show_s`
seconds and cross-faded to the next over `fade_s` seconds. Any input wakes the menu; that input is swallowed
so it does not also choose a menu entry. Presentation only: drawn after the display brightness step (true
colours), never in games, calibration or board audits.

Everything is in a LOCAL json file (not in git; anyone can add their own pictures):
    SKJUTBANA_SCREENSAVER_CONFIG, default /data/skjutbana/screensaver/screensaver.json
    see content/screensaver.example.json for the format. Image paths are absolute or relative to the json.
No config / no readable pictures -> no screensaver. The file is re-read when it changes (no restart).
Settings: Inställningar > Skärmsläckare (on/off, wait, show time, "visa nu").
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pygame

CONFIG = Path(os.environ.get("SKJUTBANA_SCREENSAVER_CONFIG", "/data/skjutbana/screensaver/screensaver.json"))
DEFAULTS = dict(enabled=True, idle_s=60.0, show_s=20.0, fade_s=5.0, background=[0, 0, 0],
                margin=0.05, frame_width=0.075, show_titles=False, images=[])
FRAMES = {"gold": (200, 158, 76), "wood": (92, 63, 40), "black": (28, 26, 24), "white": (232, 228, 218),
          "silver": (176, 178, 182)}
MENU_SCENES = ("MenuScene", "LoadingScene")


def load_config(path: Path | None = None) -> dict:
    path = Path(path or CONFIG)
    cfg = dict(DEFAULTS)
    try:
        data = json.loads(path.read_text())
        cfg.update({k: v for k, v in data.items() if k in DEFAULTS})
    except FileNotFoundError:
        cfg["enabled"] = False
    except Exception as exc:
        print(f"[SCREENSAVER] {path}: {exc}", flush=True)
        cfg["enabled"] = False
    env = os.environ.get("SKJUTBANA_SCREENSAVER_S")
    if env:
        try:
            cfg["idle_s"] = float(env)
        except ValueError:
            pass
    return cfg


def save_config(cfg: dict, path: Path | None = None) -> None:
    """Write back (settings scene); unknown keys in the file are kept."""
    path = Path(path or CONFIG)
    try:
        data = json.loads(path.read_text())
    except Exception:
        data = {}
    data.update({k: cfg[k] for k in DEFAULTS if k in cfg})
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def image_path(entry: dict, base: Path) -> Path:
    p = Path(str(entry.get("file", "")))
    return p if p.is_absolute() else base / p


def _mix(a, b, t):
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


def _frame_colours(style):
    if isinstance(style, (list, tuple)) and len(style) >= 3:
        base = tuple(int(v) for v in style[:3])
    else:
        base = FRAMES.get(str(style), FRAMES["wood"])
    return base, _mix(base, (255, 248, 230), .45), _mix(base, (0, 0, 0), .5)


def draw_frame(surf: pygame.Surface, canvas: pygame.Rect, fw: int, style) -> None:
    """A bevelled picture frame around `canvas`, lit from the top left."""
    base, light, dark = _frame_colours(style)
    o = canvas.inflate(2 * fw, 2 * fw)
    sides = {
        "top": ((o.left, o.top), (o.right, o.top), (canvas.right, canvas.top), (canvas.left, canvas.top)),
        "left": ((o.left, o.top), (canvas.left, canvas.top), (canvas.left, canvas.bottom), (o.left, o.bottom)),
        "bottom": ((o.left, o.bottom), (canvas.left, canvas.bottom), (canvas.right, canvas.bottom), (o.right, o.bottom)),
        "right": ((o.right, o.top), (o.right, o.bottom), (canvas.right, canvas.bottom), (canvas.right, canvas.top)),
    }
    shade = {"top": _mix(base, light, .45), "left": _mix(base, light, .25),
             "bottom": _mix(base, dark, .45), "right": _mix(base, dark, .3)}
    for name, poly in sides.items():
        pygame.draw.polygon(surf, shade[name], poly)
    for frac, col, width in ((0.0, dark, max(1, fw // 18)), (0.30, _mix(light, base, .2), max(1, fw // 14)),
                             (0.36, _mix(base, dark, .5), max(1, fw // 22)), (0.78, _mix(base, dark, .55), max(1, fw // 9)),
                             (0.93, light, max(1, fw // 28))):
        inset = int(round(frac * fw))
        pygame.draw.rect(surf, col, o.inflate(-2 * inset, -2 * inset), width)
    for a, b in (((o.left, o.top), canvas.topleft), ((o.right - 1, o.top), (canvas.right - 1, canvas.top)),
                 ((o.left, o.bottom - 1), (canvas.left, canvas.bottom - 1)), ((o.right - 1, o.bottom - 1), (canvas.right - 1, canvas.bottom - 1))):
        pygame.draw.line(surf, _mix(base, dark, .5), a, b, max(1, fw // 30))
    depth = max(2, fw // 5)                    # the frame's soft shadow on the canvas (top/left)
    shadow = pygame.Surface((canvas.w, canvas.h), pygame.SRCALPHA)
    for i in range(depth):
        a = int(110 * (1 - i / depth) ** 2)
        pygame.draw.line(shadow, (0, 0, 0, a), (0, i), (canvas.w, i))
        pygame.draw.line(shadow, (0, 0, 0, a), (i, 0), (i, canvas.h))
    surf.blit(shadow, canvas.topleft)


def build_slide(size, image: pygame.Surface, entry: dict, cfg: dict) -> pygame.Surface:
    w, h = size
    iw, ih = image.get_size()
    m = min(iw, ih)
    style = entry.get("frame", "wood")
    fr = 0.0 if style in (None, "none") else float(entry.get("frame_width", cfg["frame_width"]))
    margin = float(cfg["margin"])
    title = entry.get("title") if cfg.get("show_titles") else None
    ah_extra = 0.06 if title else 0.0
    aw, ah = w * (1 - 2 * margin), h * (1 - 2 * margin - ah_extra)
    s = min(aw / (iw + 2 * fr * m), ah / (ih + 2 * fr * m))
    cw, ch, fw = max(1, int(iw * s)), max(1, int(ih * s)), int(fr * m * s)
    slide = pygame.Surface((w, h))
    slide.fill(tuple(cfg["background"])[:3])
    canvas = pygame.Rect(0, 0, cw, ch)
    canvas.center = (w // 2, int(h // 2 - ah_extra * h / 2))
    if pygame.display.get_surface() is not None:
        image = image.convert()
    slide.blit(pygame.transform.smoothscale(image, (cw, ch)), canvas.topleft)
    if fw > 0:
        draw_frame(slide, canvas, max(4, fw), style)
    if title:
        font = pygame.font.SysFont(None, max(18, h // 26))
        text = font.render(str(title), True, (200, 196, 186))
        slide.blit(text, text.get_rect(center=(w // 2, canvas.bottom + fw + int(0.04 * h))))
    return slide


class Screensaver:
    INPUT = {pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN, pygame.MOUSEWHEEL, pygame.MOUSEMOTION,
             getattr(pygame, "JOYBUTTONDOWN", -1), getattr(pygame, "FINGERDOWN", -1)}

    def __init__(self, config: Path | None = None) -> None:
        self.config_path = Path(config or CONFIG)
        self.last_input = time.monotonic()
        self.active = False
        self.t0 = 0.0
        self._slides: dict = {}
        self._cfg = None
        self._cfg_key = None
        self._checked = 0.0

    # ---------------------------------------------------------------- config
    def config(self) -> dict:
        """Current config; re-read (and slides rebuilt) when the json changes, checked at most once a second."""
        now = time.monotonic()
        if self._cfg is None or now - self._checked > 1.0:
            self._checked = now
            try:
                key = self.config_path.stat().st_mtime_ns
            except OSError:
                key = None
            if self._cfg is None or key != self._cfg_key:
                self._cfg, self._cfg_key, self._slides = load_config(self.config_path), key, {}
        return self._cfg

    def save(self, cfg: dict) -> None:
        save_config(cfg, self.config_path)
        self._cfg = None

    # ---------------------------------------------------------------- input
    def poke(self) -> None:
        """Activity (input or automation): back to the menu, restart the idle clock."""
        self.last_input = time.monotonic()
        if self.active:
            print("[SCREENSAVER] off", flush=True)
        self.active = False

    def consume(self, event) -> bool:
        """Call for every pygame event; True = it only woke the screensaver (do not pass it on)."""
        if event.type not in self.INPUT:
            return False
        was = self.active
        self.poke()
        return was

    def start_now(self) -> None:
        """'Visa nu' from the settings: show immediately (until the next input)."""
        self.last_input = -1e9

    # ---------------------------------------------------------------- drawing
    def _eligible(self, scene) -> bool:
        cfg = self.config()
        if not cfg.get("enabled") or float(cfg.get("idle_s", 0)) <= 0:
            return False
        inner = getattr(scene, "inner", None)
        if type(scene).__name__ not in MENU_SCENES and not getattr(scene, "screensaver_ok", False) \
                and not getattr(inner, "screensaver_ok", False):
            return False
        try:
            from src.engine.board_audit import board_audit
            if board_audit.state != "idle":
                return False
        except Exception:
            pass
        return True

    def slides(self, size):
        cfg = self.config()
        if size not in self._slides:
            out = []
            for entry in cfg.get("images") or []:
                entry = entry if isinstance(entry, dict) else {"file": entry}
                path = image_path(entry, self.config_path.parent)
                try:
                    out.append(build_slide(size, pygame.image.load(str(path)), entry, cfg))
                except Exception as exc:
                    print(f"[SCREENSAVER] {path}: {exc}", flush=True)
            self._slides = {size: out}
        return self._slides[size]

    def render(self, screen, scene, now: float | None = None) -> bool:
        """Draw over the finished frame when due. Returns True while the screensaver is shown."""
        now = time.monotonic() if now is None else now
        if screen is None or not self._eligible(scene):
            self.last_input = now              # the idle time only counts in a menu
            self.active = False
            return False
        cfg = self.config()
        if not self.active:
            if now - self.last_input < float(cfg["idle_s"]):
                return False
            if not self.slides(screen.get_size()):
                self.last_input = now          # nothing to show: try again after the next idle period
                return False
            self.active, self.t0 = True, now
            print("[SCREENSAVER] on", flush=True)
        slides = self.slides(screen.get_size())
        if not slides:
            self.active = False
            return False
        show, fade = float(cfg["show_s"]), max(0.0, float(cfg["fade_s"]))
        k, u = divmod(now - self.t0, show + fade)
        k = int(k)
        screen.blit(slides[k % len(slides)], (0, 0))
        if u > show and len(slides) > 1 and fade > 0:
            t = (u - show) / fade
            nxt = slides[(k + 1) % len(slides)]
            nxt.set_alpha(int(255 * t * t * (3 - 2 * t)))
            screen.blit(nxt, (0, 0))
            nxt.set_alpha(None)
        return True


screensaver = Screensaver()
