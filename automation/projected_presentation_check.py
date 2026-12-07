"""Verify room photos, pastel palettes and light animations using the projector and camera.

Run from the repo root with the game closed:
    python3 -m automation.projected_presentation_check NEW_DIRECTORY
Repeat the scoring offline with --replay EXISTING_DIRECTORY.
"""
import argparse
import hashlib
import json
import math
import random
import time
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np

MIN_SWEEP_CHANGE_DN = 3.0


def static_choice(image, references):
    """Compare coarse camera colours against independently acquired reference views."""
    sample = image.astype(np.int16)
    distances = {name: int(np.abs(sample - ref).sum()) for name, ref in references.items()}
    minimum = min(distances.values())
    nearest = [label for label, distance in distances.items() if distance == minimum]
    return nearest[0] if len(nearest) == 1 else None


def sweep_readout(images, background, times, radial):
    height, width = background.shape[:2]
    yy, xx = np.mgrid[:height, :width]
    position = (yy + 0.5) / height
    if radial:
        position = np.hypot((xx + 0.5 - width / 2) / width, (yy + 0.5 - height / 2) / height) / math.sqrt(0.5)
    difference = np.abs(images.astype(np.float32) - background).mean(axis=-1)
    peaks, changes = [], []
    for level in (.2, .5, .8):
        samples = difference[:, np.abs(position - level) < .045].mean(axis=1)
        amplitude = float(samples.max())
        changes.append(amplitude)
        peaks.append(float(np.median(times[samples >= .8 * amplitude])))
    ordered = min(changes) >= MIN_SWEEP_CHANGE_DN and peaks[0] < peaks[1] < peaks[2]
    return dict(ordered=bool(ordered), peak_seconds=peaks, peak_change_dn=changes)


def replay(root):
    plan = json.loads((root / 'plan.json').read_text())
    refs = plan['references']
    if not refs or len(set(refs)) != len(refs) or Counter(plan['tests']) != {label: 2 for label in refs}:
        raise ValueError('Expected two trials per unique reference')
    expected_sweeps = {(direction, active): 2 if active else 1
                       for direction in ('vertical', 'ring') for active in (True, False)}
    if Counter(map(tuple, plan['sweeps'])) != expected_sweeps:
        raise ValueError('Sweep trials or quiet controls are missing')
    captures = json.loads((root / 'frame_sequences.json').read_text())
    sequences = [seq for group in captures.values() for seq in group]
    if len(sequences) != len(set(sequences)):
        raise ValueError('A camera frame was reused')
    with np.load(root / 'camera.npz') as data:
        for key in data.files:
            if key.endswith('_times'):
                continue
            expected_frames = len(data[key]) if data[key].ndim == 4 else 5
            if len(captures.get(key, ())) != expected_frames:
                raise ValueError(f'{key}: incomplete frame sequence')
        references = {label: data[f'ref_{i}'] for i, label in enumerate(plan['references'])}
        static = []
        for i, label in enumerate(plan['tests']):
            observed = static_choice(data[f'test_{i}'], references)
            static.append(dict(expected=label, observed=observed, passed=observed == label))
        sweeps = []
        for i, (direction, active) in enumerate(plan['sweeps']):
            key = f'sweep_{i}'
            result = sweep_readout(data[key], data[key+'_base'], data[key+'_times'], direction == 'ring')
            passed = result['ordered'] if active else max(result['peak_change_dn']) < MIN_SWEEP_CHANGE_DN
            sweeps.append(dict(direction=direction, active=active, passed=passed, **result))
    return dict(static=static, sweeps=sweeps, passed=all(r['passed'] for r in static + sweeps))


def collect(root, backdrop, seed):
    import pygame
    from config import SCREEN_WIDTH, SCREEN_HEIGHT
    from automation.physical_optical_lab import qualified_frame
    from src.engine.camera.camera_manager import camera_manager
    from src.engine.display_guard import projector_display_index
    from src.engine.display_window import display_window
    from src.engine.illum_assist import IllumAssist, CIRCLE_FADE_S, SCAN_S, LEVEL
    from src.engine.input.hit_regions import game_to_camera_point
    from src.engine.scenes.ai_training_content import AITrainingContent, PASTEL_TINTS
    from src.engine.scenes.image import ImageScene
    from src.engine.settings import load_viewport_rect, load_camera_calibration

    root.mkdir(parents=True, exist_ok=False)
    data = {}
    captures = {}
    pygame.display.init()
    try:
        target = projector_display_index()
        if target is None:
            raise RuntimeError('Calibrated projector display unavailable')
        screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), display=target)
        window = display_window()
        calibration = load_camera_calibration()
        pos = tuple(calibration['setup_at_calibration']['window']['sdl_desktop_position'])
        window.position = pos
        time.sleep(.25)
        pygame.event.pump()
        if tuple(window.position) != pos:
            raise RuntimeError('Projector window placement differs from calibration')
        vp = load_viewport_rect()
        corners = [(0, 0), (vp.w-1, 0), (vp.w-1, vp.h-1), (0, vp.h-1)]
        source = [game_to_camera_point(x, y) for x, y in corners]
        if any(p is None for p in source) or not np.isfinite(source).all():
            raise RuntimeError('Missing viewport mapping')
        warp = cv2.getPerspectiveTransform(np.float32(source), np.float32([(0,0),(191,0),(191,143),(0,143)]))
        if not camera_manager.start():
            raise RuntimeError(camera_manager.last_error)

        def thumbnail(frame):
            image = cv2.warpPerspective(frame.frame_bgr, warp, (192, 144))
            return cv2.resize(image, (48, 36), interpolation=cv2.INTER_AREA)

        def present():
            for event in pygame.event.get():
                if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                    raise KeyboardInterrupt
            pygame.display.flip()
            return time.monotonic()

        def settled(key):
            stamp = present()
            until = stamp + 4
            while time.monotonic() < until:
                pygame.event.pump()
                frames = [f for f in camera_manager.get_ring_snapshot()
                          if qualified_frame(f, {'presented_monotonic': stamp}, .45)]
                if len(frames) >= 5:
                    frames = frames[:5]
                    captures[key] = [f.acquisition['sequence'] for f in frames]
                    return np.median([thumbnail(f) for f in frames], axis=0).astype(np.uint8)
                time.sleep(.015)
            raise RuntimeError(f'{key}: too few fresh camera frames')

        assets = Path('assets/props/home_rooms')
        paths = [assets / 'photo_kitchen.png', assets / 'photo_living.png']
        photos = [ImageScene(str(path)) for path in paths]
        for photo in photos:
            photo.on_enter()
        content = AITrainingContent(assets)
        backdrop_index = ['kitchen', 'living'].index(backdrop)
        content.image_paths = [paths[backdrop_index]]
        renderer = IllumAssist()
        renderer.t0 = 0.
        shapes = []
        for kind, x, y in [('ellipse', .16, .26), ('rect', .63, .55)]:
            box = [int(x*vp.w), int(y*vp.h), int(.18*vp.w), int(.17*vp.h)]
            shapes.append(dict(aabb=box, shape=dict(zip(('x','y','width','height'),box), kind=kind)))
        discs = [(vp.x + vp.w*.25, vp.y + vp.h*.34), (vp.x + vp.w*.72, vp.y + vp.h*.64)]

        def draw_static(label):
            photo = photos[int(label == 'living')] if label in ('kitchen', 'living') else photos[backdrop_index]
            photo.render(screen)
            if label.startswith('pastel_'):
                content.render_background(SimpleNamespace(auto_iteration=int(label.split('_')[1])),
                                          screen, 'pastel_images', vp)
            elif label in ('objects', 'circles'):
                renderer.t0 = 0.
                renderer.pass_info = dict(mode=label, shapes=shapes if label == 'objects' else [], discs=discs)
                renderer._draw(screen, tuple(vp), CIRCLE_FADE_S + .1)

        labels = ['kitchen', 'living', 'objects', 'circles'] + [f'pastel_{i}' for i in range(len(PASTEL_TINTS))]
        rng = random.Random(seed)
        tests = rng.sample(labels, len(labels)) + rng.sample(labels, len(labels))
        sweeps = [(direction, active) for active in (False, True, True) for direction in ('vertical', 'ring')]
        rng.shuffle(sweeps)
        plan = dict(references=labels, tests=tests, sweeps=sweeps, viewport=list(vp), camera_corners=source,
                    assets={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
                    calibration_sha256=hashlib.sha256(json.dumps(calibration,sort_keys=True).encode()).hexdigest(),
                    settle_s=.45, minimum_sweep_change_dn=MIN_SWEEP_CHANGE_DN, sample_size=[48,36],
                    backdrop=backdrop, seed=seed)
        (root/'plan.json').write_text(json.dumps(plan, indent=2))
        for prefix, cases in [('ref', labels), ('test', tests)]:
            for i, label in enumerate(cases):
                draw_static(label)
                key = f'{prefix}_{i}'
                data[key] = settled(key)

        clock = pygame.time.Clock()
        for i, (direction, active) in enumerate(sweeps):
            key = f'sweep_{i}'
            photos[backdrop_index].render(screen)
            data[key+'_base'] = settled(key+'_base')
            info = dict(mode='scan', scan_s=SCAN_S)
            if direction == 'ring':
                surface = pygame.Surface(vp.size, pygame.SRCALPHA)
                surface.fill((LEVEL, LEVEL, LEVEL, 255))
                info.update(surface=surface, rect=(0, 0, vp.w, vp.h),
                            focus=(vp.w/2, vp.h/2, vp.w, vp.h, math.sqrt(.5)))
            start = renderer.t0 = time.monotonic()
            renderer.pass_info = info
            while time.monotonic() - start < SCAN_S + .35:
                photos[backdrop_index].render(screen)
                if active:
                    renderer._draw(screen, tuple(vp), time.monotonic())
                present()
                clock.tick(60)
            frames = [f for f in camera_manager.get_ring_snapshot()
                      if qualified_frame(f, {'presented_monotonic': start}, 0)]
            times = np.array([f.acquisition['read_start_monotonic'] - start for f in frames])
            if len(times) < 3 or times[0] > .2 or times[-1] < SCAN_S or max(np.diff(times)) > .2:
                raise RuntimeError(f'{key}: insufficient temporal coverage')
            data[key] = np.stack([thumbnail(f) for f in frames])
            data[key+'_times'] = times
            captures[key] = [f.acquisition['sequence'] for f in frames]
    finally:
        camera_manager.stop()
        pygame.quit()
        if data:
            (root/'frame_sequences.json').write_text(json.dumps(captures))
            np.savez_compressed(root/'camera.npz', **data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--replay', action='store_true')
    parser.add_argument('--backdrop', choices=['kitchen', 'living'], default='kitchen')
    parser.add_argument('--seed', type=int, default=20261206)
    args = parser.parse_args()
    if not args.replay:
        collect(args.directory, args.backdrop, args.seed)
    report = replay(args.directory)
    if not args.replay:
        (args.directory/'report.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
