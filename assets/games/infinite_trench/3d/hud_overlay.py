"""Top 2D layer of the Skjutbana 3D bridge: projected test holes and the muzzle flash.

Both are soft-edged discs in window pixels (top-left origin), drawn after the 3D scene:

* test holes - persistent black dots exactly where Skjutbana's testShot put them (game coordinates; the 3D
  window covers the calibrated game viewport, so game xy = window xy).  Drawn last, like paper holes.
* muzzle flash - Skyttegraven auto-detect plan step 2 (2026-11-29): the PLAYER's muzzle flash (Jimmy: not the
  enemy's; like the darts scan sweep but a light-yellow flame) - during the shot freeze a transparent flame grows
  from the bottom centre (the gun) over almost the whole screen in ~1 s, holds, and fades; once per shot, no
  blinking.  Every point is lit once, like the darts scan band (draw_flame; the older beam field draw_flash is
  kept for comparison).  The picture
  under it is frozen, so every camera change in that window comes from the glow: paper brightens with it, a hole
  does not.  Timeline is logged per shot for the detector.
"""
from __future__ import annotations

import os

import numpy as np

FLASH_ENABLED = os.environ.get("SKYTTEGRAV_FLASH", "1") != "0"
FLASH_DELAY_S = float(os.environ.get("SKYTTEGRAV_FLASH_DELAY_S", "0.05"))  # frozen, unlit first
# Real muzzle flashes last milliseconds (star-shaped, white-yellow core, orange tips); games show them 1-2 frames.
# The camera (25 fps) needs a few lit frames, so: a fast star FLASH, then a transparent MUZZLE LIGHT over the
# whole screen that the hole is measured in.
STAR_GROW_S = float(os.environ.get("SKYTTEGRAV_STAR_GROW_S", "0.12"))
STAR_FADE_S = float(os.environ.get("SKYTTEGRAV_STAR_FADE_S", "0.15"))
STAR_ALPHA = float(os.environ.get("SKYTTEGRAV_STAR_ALPHA", "0.55"))
FILL_ALPHA = float(os.environ.get("SKYTTEGRAV_FILL_ALPHA", "0.45"))
FLASH_RAMP_S = float(os.environ.get("SKYTTEGRAV_FLASH_RAMP_S", "0.12"))   # flame front grows over the screen
FLASH_FULL_S = float(os.environ.get("SKYTTEGRAV_FLASH_FULL_S", "0.25"))
FLASH_FADE_S = float(os.environ.get("SKYTTEGRAV_FLASH_FADE_S", "0.20"))
FLASH_ALPHA = float(os.environ.get("SKYTTEGRAV_FLASH_ALPHA", "0.50"))   # transparent: scene shows through
FLASH_REACH = 0.95                     # star flash length / window height
FLASH_COLOR = (1.0, 0.92, 0.76)        # bright warm muzzle light
FLASH_MARGIN = 1.6                     # glow radius / enemy bounding radius
FLASH_MIN_R = 45.0                     # px
HOLE_RADIUS = 2.4                      # px, same as src/engine/test_shots.py

_VS = """
#version 330
in vec2 corner;
in vec4 disc;      // cx, cy, radius, soft
in vec4 color;
uniform vec2 size;
out vec2 local;
out vec4 v_color;
out float v_soft;
void main(){
    vec2 p = disc.xy + corner * (disc.z + disc.w);
    local = corner * (disc.z + disc.w) / max(disc.z, 1e-3);
    v_color = color;
    v_soft = disc.w / max(disc.z, 1e-3);
    gl_Position = vec4(p.x / size.x * 2.0 - 1.0, 1.0 - p.y / size.y * 2.0, 0.0, 1.0);
}
"""
_FS = """
#version 330
in vec2 local;
in vec4 v_color;
in float v_soft;
out vec4 frag;
void main(){
    float d = length(local);
    float a = 1.0 - smoothstep(1.0 - v_soft, 1.0 + v_soft, d);
    frag = vec4(v_color.rgb, v_color.a * a);
}
"""


def star_state(age):
    """(growth 0..1, opacity factor 0..1) of the star flash: fast ease-out burst, then a quick fade."""
    t = age - FLASH_DELAY_S
    if t <= 0.0:
        return 0.0, 0.0
    if t < STAR_GROW_S:
        x = t / STAR_GROW_S
        return 1.0 - (1.0 - x) ** 2, 1.0
    t -= STAR_GROW_S
    if t < STAR_FADE_S:
        return 1.0, 1.0 - t / STAR_FADE_S
    return 1.0, 0.0


def flash_growth(age):
    """0..1 flame radius fraction: ease-out growth from the muzzle during the ramp, then full."""
    t = age - FLASH_DELAY_S
    if t <= 0.0:
        return 0.0
    if t >= FLASH_RAMP_S:
        return 1.0
    x = t / FLASH_RAMP_S
    return 1.0 - (1.0 - x) ** 2.2


def flash_level(age):
    """0..1 opacity factor `age` seconds after the freeze started: full while the flame grows and holds, then a
    smooth fade (one cycle, no blinking)."""
    t = age - FLASH_DELAY_S
    if t <= 0.0:
        return 0.0
    if t < FLASH_RAMP_S:
        return 1.0
    t -= FLASH_RAMP_S
    if t < FLASH_FULL_S:
        return 1.0
    t -= FLASH_FULL_S
    if t < FLASH_FADE_S:
        x = 1.0 - t / FLASH_FADE_S
        return x * x * (3 - 2 * x)
    return 0.0


def flash_total_s():
    return FLASH_DELAY_S + FLASH_RAMP_S + FLASH_FULL_S + FLASH_FADE_S


def flash_regions(enemies, width, height):
    """One glow disc per enemy shown on screen: (cx, cy, radius) from its projected hit-sphere circles."""
    out = []
    for parts in enemies.values():
        on = [p for p in parts if -p["r"] <= p["x"] <= width + p["r"] and -p["r"] <= p["y"] <= height + p["r"]]
        if not on:
            continue
        cx = sum(p["x"] for p in on) / len(on)
        cy = sum(p["y"] for p in on) / len(on)
        r = max(((p["x"] - cx) ** 2 + (p["y"] - cy) ** 2) ** 0.5 + p["r"] for p in on)
        out.append((round(cx, 1), round(cy, 1), round(max(FLASH_MIN_R, r * FLASH_MARGIN), 1)))
    return out


BEAM_STEPS = 12
FAN_STEPS = 6


def flash_discs(regions, w, h, alpha):
    """Light field = soft discs along beams from the bottom centre to the screen centre and to each enemy
    region, widening toward the end, plus the end glow itself."""
    src = (w * 0.5, float(h))
    centre = (w * 0.5, h * 0.5, max(FLASH_MIN_R, 0.14 * h))
    ends = [centre]
    for ex, ey, er in regions:              # fan from the centre over to each enemy: one continuous field
        for k in range(1, FAN_STEPS + 1):
            f = k / FAN_STEPS
            ends.append((centre[0] + (ex - centre[0]) * f, centre[1] + (ey - centre[1]) * f,
                         centre[2] + (er - centre[2]) * f))
    out = []
    for ex, ey, er in ends:
        r0 = 0.06 * h
        for i in range(BEAM_STEPS + 1):
            f = i / BEAM_STEPS
            r = r0 + (er - r0) * f
            out.append((src[0] + (ex - src[0]) * f, src[1] + (ey - src[1]) * f, r * 0.7, r * 0.3, *FLASH_COLOR, alpha))
        out.append((ex, ey, er * 0.75, er * 0.25, *FLASH_COLOR, alpha))
    return out


_COMP_VS = """
#version 330
in vec2 corner;
out vec2 uv;
void main(){ uv = corner * 0.5 + 0.5; gl_Position = vec4(corner, 0.0, 1.0); }
"""
_COMP_FS = """
#version 330
uniform sampler2D mask;
uniform vec4 tint;      // rgb, alpha at full coverage
in vec2 uv;
out vec4 frag;
void main(){ frag = vec4(tint.rgb, tint.a * texture(mask, uv).a); }
"""


_FLAME_FS = """
#version 330
uniform vec2 size;
uniform vec2 muzzle;      // px, top-left origin
uniform float reach;      // px, full flame length
uniform float burst;      // 0..1 flame growth
uniform float star_a;     // flame opacity (core), 0 when gone
uniform float fill_a;     // muzzle-light opacity over the whole screen
uniform float seed;
out vec4 frag;
void main(){
    vec2 p = vec2(gl_FragCoord.x, size.y - gl_FragCoord.y);
    vec2 d = p - muzzle;
    float r = length(d);
    float a = atan(d.x, -d.y);                                   // 0 = straight up
    // star flash: petals (6 lobes + a finer ragged set), strongest in the upward cone
    float petal = pow(abs(cos(a*3.0 + seed)), 5.0) * 0.75 + pow(abs(cos(a*7.0 + seed*2.3)), 9.0) * 0.35;
    float cone = smoothstep(1.5, 0.15, abs(a));
    float len = reach * burst * (0.58 + 0.55*petal*cone + 0.10*cone);   // fire ball to ~half the screen (covers the figure), petals beyond
    float star = 1.0 - smoothstep(len*0.65, len, r);
    float k = clamp(r / max(len, 1.0), 0.0, 1.0);
    vec3 col = mix(vec3(1.0, 1.0, 0.94), vec3(1.0, 0.90, 0.50), smoothstep(0.0, 0.40, k));   // white core -> yellow
    col = mix(col, vec3(1.0, 0.55, 0.15), smoothstep(0.62, 1.0, k));                       // orange tips
    float aStar = star * star_a * mix(1.0, 0.45, k);
    // muzzle light: pale yellow, whole screen, slightly stronger near the gun
    float fall = 1.0 - 0.30 * clamp(r / (reach * 1.2), 0.0, 1.0);
    float aFill = fill_a * fall;
    vec3 fillc = vec3(1.0, 0.96, 0.78);
    float A = aStar + aFill * (1.0 - aStar);
    vec3 C = (col * aStar + fillc * aFill * (1.0 - aStar)) / max(A, 1e-4);
    frag = vec4(C, A);
}
"""


SCAN_S = float(os.environ.get("SKYTTEGRAV_SCAN_S", "1.5"))       # reference scan: top -> bottom (darts style)
SCAN_ALPHA = float(os.environ.get("SKYTTEGRAV_SCAN_ALPHA", "0.60"))
SCAN_BAND = 0.35                                                    # band height / window height

_SCAN_FS = """
#version 330
uniform vec2 size;
uniform float band_y;   // px, band centre (top-left origin)
uniform float band_h;   // px
uniform float alpha;
out vec4 frag;
void main(){
    float y = size.y - gl_FragCoord.y;
    float d = abs(y - band_y) / (0.5 * band_h);
    float a = 1.0 - smoothstep(0.55, 1.0, d);        // soft edges, one smooth band, no blinking
    frag = vec4(1.0, 0.96, 0.80, alpha * a);
}
"""


class HudOverlay:
    def __init__(self, ctx):
        import moderngl
        self.ctx = ctx
        self.moderngl = moderngl
        self.prog = ctx.program(vertex_shader=_VS, fragment_shader=_FS)
        quad = np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4")
        self.quad = ctx.buffer(quad.tobytes())
        self.inst = ctx.buffer(reserve=16 * 4 * 2 * 64, dynamic=True)
        self.vao = ctx.vertex_array(self.prog, [(self.quad, "2f", "corner"),
                                                (self.inst, "4f 4f/i", "disc", "color")])
        self.comp = ctx.program(vertex_shader=_COMP_VS, fragment_shader=_COMP_FS)
        self.comp_vao = ctx.vertex_array(self.comp, [(self.quad, "2f", "corner")])
        self.mask_tex = self.mask_fbo = None
        self.scan = ctx.program(vertex_shader=_COMP_VS, fragment_shader=_SCAN_FS)
        self.scan_vao = ctx.vertex_array(self.scan, [(self.quad, "2f", "corner")])
        self.flame = ctx.program(vertex_shader=_COMP_VS, fragment_shader=_FLAME_FS)
        self.flame_vao = ctx.vertex_array(self.flame, [(self.quad, "2f", "corner")])

    def draw_scan(self, age, w, h):
        """Reference read of the board (no shot): one soft pale band moves once from top to bottom in SCAN_S;
        every point is lit once (per-pixel brightest frames = the board lit evenly)."""
        if age < 0.0 or age > SCAN_S:
            return
        mgl = self.moderngl
        band = SCAN_BAND * h
        self.ctx.viewport = (0, 0, w, h)
        self.ctx.disable(mgl.DEPTH_TEST | mgl.CULL_FACE)
        self.ctx.enable(mgl.BLEND)
        self.ctx.blend_func = mgl.SRC_ALPHA, mgl.ONE_MINUS_SRC_ALPHA
        self.scan["size"].value = (float(w), float(h))
        self.scan["band_y"].value = float(-band / 2 + (h + band) * age / SCAN_S)
        self.scan["band_h"].value = float(band)
        self.scan["alpha"].value = float(SCAN_ALPHA)
        self.scan_vao.render(mgl.TRIANGLE_STRIP)
        self.ctx.disable(mgl.BLEND)

    def draw_flame(self, age, w, h, seed=0.0):
        """Player muzzle flash at `age` s into the freeze: star flash from the bottom centre (the gun) plus the
        transparent muzzle light over the whole screen (flash_level); one cycle, no blinking."""
        if not FLASH_ENABLED:
            return
        growth, star = star_state(age)
        fill = flash_level(age)
        if growth <= 0.0 and fill <= 0.0:
            return
        mgl = self.moderngl
        mx, my = w * 0.5, float(h)
        self.ctx.viewport = (0, 0, w, h)
        self.ctx.disable(mgl.DEPTH_TEST | mgl.CULL_FACE)
        self.ctx.enable(mgl.BLEND)
        self.ctx.blend_func = mgl.SRC_ALPHA, mgl.ONE_MINUS_SRC_ALPHA
        self.flame["size"].value = (float(w), float(h))
        self.flame["muzzle"].value = (mx, my)
        self.flame["reach"].value = float(FLASH_REACH * h)
        self.flame["burst"].value = float(growth)
        self.flame["star_a"].value = float(STAR_ALPHA * star)
        self.flame["fill_a"].value = float(FILL_ALPHA * fill)
        self.flame["seed"].value = float(seed)
        self.flame_vao.render(mgl.TRIANGLE_STRIP)
        self.ctx.disable(mgl.BLEND)

    def _draw(self, discs, w, h):
        if not discs:
            return
        data = np.asarray(discs[:4096], dtype="f4")
        self.inst.orphan(max(data.nbytes, 32))
        self.inst.write(data.tobytes())
        mgl = self.moderngl
        self.ctx.viewport = (0, 0, w, h)
        self.ctx.disable(mgl.DEPTH_TEST | mgl.CULL_FACE)
        self.ctx.enable(mgl.BLEND)
        self.ctx.blend_func = mgl.SRC_ALPHA, mgl.ONE_MINUS_SRC_ALPHA
        self.prog["size"].value = (float(w), float(h))
        self.vao.render(mgl.TRIANGLE_STRIP, instances=len(data))
        self.ctx.disable(mgl.BLEND)

    def draw_flash(self, regions, level, w, h):
        """Shape coverage into a mask (MAX blend: overlapping discs never add up), then ONE transparent layer."""
        if not FLASH_ENABLED or level <= 0.0:
            return
        mgl = self.moderngl
        if self.mask_tex is None or self.mask_tex.size != (w, h):
            if self.mask_tex is not None:
                self.mask_fbo.release(); self.mask_tex.release()
            self.mask_tex = self.ctx.texture((w, h), 4)
            self.mask_fbo = self.ctx.framebuffer(color_attachments=[self.mask_tex])
        target = self.ctx.fbo
        self.mask_fbo.use()
        self.mask_fbo.clear(0.0, 0.0, 0.0, 0.0)
        data = np.asarray(flash_discs(regions, w, h, 1.0)[:4096], dtype="f4")
        self.inst.orphan(max(data.nbytes, 32))
        self.inst.write(data.tobytes())
        self.ctx.viewport = (0, 0, w, h)
        self.ctx.disable(mgl.DEPTH_TEST | mgl.CULL_FACE)
        self.ctx.enable(mgl.BLEND)
        self.ctx.blend_equation = mgl.MAX
        self.prog["size"].value = (float(w), float(h))
        self.vao.render(mgl.TRIANGLE_STRIP, instances=len(data))
        self.ctx.blend_equation = mgl.FUNC_ADD
        target.use()
        self.ctx.viewport = (0, 0, w, h)
        self.ctx.blend_func = mgl.SRC_ALPHA, mgl.ONE_MINUS_SRC_ALPHA
        self.mask_tex.use(location=0)
        self.comp["mask"].value = 0
        self.comp["tint"].value = (*FLASH_COLOR, FLASH_ALPHA * level)
        self.comp_vao.render(mgl.TRIANGLE_STRIP)
        self.ctx.disable(mgl.BLEND)

    def draw_holes(self, holes, w, h):
        self._draw([(x, y, HOLE_RADIUS, 0.6, 0.03, 0.03, 0.03, 1.0) for x, y in holes], w, h)

    def release(self):
        for o in (self.scan_vao, self.scan, self.flame_vao, self.flame, self.comp_vao, self.comp, self.vao, self.inst, self.quad, self.prog, self.mask_fbo, self.mask_tex):
            if o is not None:
                o.release()
