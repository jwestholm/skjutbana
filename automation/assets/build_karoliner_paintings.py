"""Build Karolinermålaren's paintings as private PANG props (3D GLB + 2D views via the furniture finalizer).

The artwork images are the artist's copyright (originals owned by Jimmy and Oscar): they are read from
/data/skjutbana/assets/karolinermalaren and the generated pack assets/props/karoliner_private/ is gitignored.
Missing images -> nothing is built and the game simply has no Karoliner paintings.

    python3 -m automation.assets.build_karoliner_paintings
"""
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image

SOURCE = Path('/data/skjutbana/assets/karolinermalaren')
PACK = Path(__file__).resolve().parents[2] / 'assets/props/karoliner_private'
# kind -> (canvas file, width m, height m, frame colour RGBA, metallic, Swedish label)
PAINTINGS = {
    'home_karoliner_bred_kavallerichock': ('bred_kavallerichock_canvas.jpg', 1.00, .30, (.36, .25, .16, 1), 0., 'Bred kavallerichock'),
    'home_karoliner_dricker_ol': ('karoliner_dricker_ol_canvas.jpg', .40, .30, (.36, .25, .16, 1), 0., 'Karoliner dricker öl'),
    'home_karoliner_kronan': ('kronan_canvas.jpg', .50, .70, (.78, .62, .30, 1), .7, 'Kronan'),
    'home_karoliner_ara': ('ara_canvas.jpg', .50, .30, (.78, .62, .30, 1), .7, 'Ära'),
}
FRAME_W, FRAME_D, CANVAS_D = .035, .045, .02
GRID = {'home_karoliner_bred_kavallerichock': (5, 2), 'home_karoliner_kronan': (2, 3)}


def box(x0, x1, y0, y1, z0, z1, uv_rect=None):
    """Axis-aligned box; the +z face samples uv_rect (u0,v0,u1,v1), other faces its edge colour."""
    faces = []
    u0, v0, u1, v1 = uv_rect or (0, 0, 1, 1)
    cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
    def quad(p, n, uv):
        faces.append((p, n, uv))
    quad([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], (0, 0, 1), [(u0, v1), (u1, v1), (u1, v0), (u0, v0)])
    edge = [(cu, cv)] * 4
    quad([(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)], (0, 0, -1), edge)
    quad([(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)], (0, 1, 0), edge)
    quad([(x0, y0, z1), (x0, y0, z0), (x1, y0, z0), (x1, y0, z1)], (0, -1, 0), edge)
    quad([(x1, y0, z1), (x1, y0, z0), (x1, y1, z0), (x1, y1, z1)], (1, 0, 0), edge)
    quad([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], (-1, 0, 0), edge)
    pos, nor, uv, idx = [], [], [], []
    for p, n, t in faces:
        base = len(pos)
        pos += p; nor += [n] * 4; uv += t
        idx += [base, base + 1, base + 2, base, base + 2, base + 3]
    return np.array(pos, 'f4'), np.array(nor, 'f4'), np.array(uv, 'f4'), np.array(idx, 'u4')


def write_glb(path, kind, nodes, image_bytes, frame_color, metallic):
    """nodes: list of (name, part, material index 0=canvas 1=frame, (pos,nor,uv,idx), translation)."""
    blob = bytearray(); views = []; accessors = []; meshes = []; gl_nodes = []
    def view(data, target=None):
        while len(blob) % 4: blob.append(0)
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=len(data), **({'target': target} if target else {})))
        blob.extend(data); return len(views) - 1
    def accessor(arr, kind_, target):
        v = view(arr.tobytes(), target)
        a = dict(bufferView=v, componentType=5126 if arr.dtype == np.float32 else 5125, count=len(arr), type=kind_)
        if kind_ == 'VEC3' and arr.dtype == np.float32:
            a.update(min=arr.min(0).tolist(), max=arr.max(0).tolist())
        accessors.append(a); return len(accessors) - 1
    for name, part, material, (pos, nor, uv, idx), translation in nodes:
        prim = dict(attributes=dict(POSITION=accessor(pos, 'VEC3', 34962), NORMAL=accessor(nor, 'VEC3', 34962),
                                    TEXCOORD_0=accessor(uv, 'VEC2', 34962)), indices=accessor(idx, 'SCALAR', 34963), material=material)
        meshes.append(dict(name=name, primitives=[prim]))
        gl_nodes.append(dict(name=name, mesh=len(meshes) - 1, translation=list(map(float, translation)),
                             extras=dict(prop_kind=kind, prop_part=part)))
    image_view = view(image_bytes)
    gltf = dict(asset=dict(version='2.0', generator='skjutbana build_karoliner_paintings'), scene=0,
                scenes=[dict(nodes=list(range(len(gl_nodes))))], nodes=gl_nodes, meshes=meshes,
                materials=[dict(name='Acrylic on canvas', pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicFactor=0., roughnessFactor=.85)),
                           dict(name='Frame', pbrMetallicRoughness=dict(baseColorFactor=list(frame_color), metallicFactor=metallic, roughnessFactor=.45))],
                textures=[dict(source=0, sampler=0)], samplers=[dict(magFilter=9729, minFilter=9987)],
                images=[dict(bufferView=image_view, mimeType='image/jpeg')],
                accessors=accessors, bufferViews=views, buffers=[dict(byteLength=len(blob))])
    js = json.dumps(gltf, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4); blob += b'\0' * (-len(blob) % 4)
    out = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob))
    out += struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(blob), 0x004E4942) + bytes(blob)
    path.write_bytes(out)


def build():
    if not all((SOURCE / spec[0]).is_file() for spec in PAINTINGS.values()):
        print('Karoliner images missing in', SOURCE, '- nothing built'); return False
    PACK.mkdir(parents=True, exist_ok=True)
    specs = {}
    for kind, (file, w, h, frame_color, metallic, label) in PAINTINGS.items():
        im = Image.open(SOURCE / file).convert('RGB'); im.thumbnail((1024, 1024))
        jpg = io.BytesIO(); im.save(jpg, 'JPEG', quality=90)
        cols, rows = GRID.get(kind, (2, 2))
        nodes = []; x0 = -w / 2
        # Canvas tiles: each tile is a fragment that tears loose; GLB y-up, front faces +z.
        for r in range(rows):
            for c in range(cols):
                tx0, tx1 = x0 + w * c / cols, x0 + w * (c + 1) / cols
                ty0, ty1 = h * r / rows, h * (r + 1) / rows
                center = ((tx0 + tx1) / 2, (ty0 + ty1) / 2, -CANVAS_D / 2)
                uv = (c / cols, 1 - (r + 1) / rows, (c + 1) / cols, 1 - r / rows)
                geo = box(tx0 - center[0], tx1 - center[0], ty0 - center[1], ty1 - center[1], -CANVAS_D / 2, CANVAS_D / 2, uv)
                nodes.append((f'{kind}.canvas.{len(nodes):02d}', 'canvas', 0, geo, center))
        fw = FRAME_W
        bars = [(-w / 2 - fw, w / 2 + fw, -fw, 0), (-w / 2 - fw, w / 2 + fw, h, h + fw), (-w / 2 - fw, -w / 2, 0, h), (w / 2, w / 2 + fw, 0, h)]
        for i, (bx0, bx1, by0, by1) in enumerate(bars):
            center = ((bx0 + bx1) / 2, (by0 + by1) / 2, FRAME_D / 2 - CANVAS_D)
            geo = box(bx0 - center[0], bx1 - center[0], by0 - center[1], by1 - center[1], -FRAME_D / 2, FRAME_D / 2)
            nodes.append((f'{kind}.frame.{i:02d}', 'frame', 1, geo, center))
        folder = PACK / kind; folder.mkdir(exist_ok=True)
        write_glb(folder / f'{kind}.glb', kind, nodes, jpg.getvalue(), frame_color, metallic)
        W, H = w + 2 * fw, h + 2 * fw
        specs[kind] = dict(label=label + ' (Karolinermålaren)', span_m=round(max(W, H) * 1.25, 4), height_m=round(H, 4), fps=10,
                           parts=dict(frame=dict(material='wood', integrity=2, detach=['canvas'], effect='wood_split', fixed=True, terminal_state='split'),
                                      canvas=dict(material='paper', integrity=1, detach=[], effect='paper_tear', terminal_state='torn')),
                           model_3d=f'{kind}/{kind}.glb', room='living', supports=['wall'], footprint_m=[round(W, 4), FRAME_D],
                           # Blender-style bounds [x, depth, height] (finalizer converts to GLB y-up).
                           bounds_m=[[-W / 2, -(FRAME_D - CANVAS_D), -fw], [W / 2, CANVAS_D, h + fw]])
    (PACK / 'authoring_specs.json').write_text(json.dumps(specs, indent=1, ensure_ascii=False))
    (PACK / 'README.txt').write_text('PRIVATE: Karolinermålaren artwork (artist copyright). Built by automation/assets/build_karoliner_paintings.py; gitignored.\n')
    from automation.assets.finalize_room_furniture import main
    main(PACK, None)
    return True


# room template -> (kind, x m, bottom height m): "de kan pryda olika väggar" (Jimmy).
# (kind, x m, bottom height m, scale): enlarged a little so they read on the projected wall.
PLACEMENT = {'living': ('home_karoliner_bred_kavallerichock', -1.0, 1.2, 1.5), 'kitchen': ('home_karoliner_dricker_ol', -0.72, 1.4, 1.8),
             'hall': ('home_karoliner_kronan', 0.85, 0.95, 1.3), 'bedroom': ('home_karoliner_ara', 0.85, 1.3, 1.5)}


def place():
    """Hang each painting on its room's actual back wall (plate depth), write room_items.json."""
    import os
    os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
    import pygame
    from content.games.home_room_art import HomeRoomArt
    from content.games.home_room_projection import camera_matrix
    pygame.init(); pygame.display.set_mode((1000, 750)); art = HomeRoomArt((1000, 750)); out = {}
    try:
        for room in art.rooms:
            if room['template'] not in PLACEMENT:
                continue
            kind, x, z, scale = PLACEMENT[room['template']]
            art.select_room(room); art.authored_layout()
            vertices = art._meshes.vertices(kind) * scale
            vp, eye, forward = camera_matrix(art.distance_m, art.size, art.projection, art.room_spec['camera'])
            best = None
            for y in np.arange(0.5, 4.0, .005):
                world = vertices + np.array([x, z, -y])
                clip = np.column_stack((world, np.ones(len(world)))) @ vp.T
                xy = (clip[:, :2] / clip[:, 3, None] * [1, -1] + 1) * np.asarray(art.size) / 2
                px = np.rint(xy).astype(int); ok = (px[:, 0] >= 0) & (px[:, 0] < art.size[0]) & (px[:, 1] >= 72) & (px[:, 1] < art.size[1])
                if ok.mean() < .98:
                    continue
                d = (world[ok] - eye) @ forward; bg = art._background_depth[px[ok, 1], px[ok, 0]]
                if np.mean(d <= bg + .003) >= .97:
                    best = y
            if best is None:
                print('no wall fit for', room['template']); continue
            y = float(best) - .004
            out[room['template']] = [dict(kind=kind, anchor=dict(id='karoliner_' + kind, support='wall', world=[x, y, z], scale=scale, heading=0., part_tints={}))]
            print(room['template'], kind, 'wall depth %.3f m' % y)
    finally:
        art.close()
    (PACK / 'room_items.json').write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    if build():
        place()
