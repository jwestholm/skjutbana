"""PANG! crash sounds per material ("krach och kras"), built from CC0 recorded impacts.

Kenney "Impact Sounds" (CC0, assets/sounds/kenney_impact) are layered with random delays and a little
synthesis (electric fizz, water, plaster crumble, paper rip) into a few variants per material. Game
presentation only: the game plays them through audio_peak_detector.play_feedback(..., holdoff_s=...), so
its own sound can never be queued as a shot, and only while shots are not accepted (reaction phase).
"""
from __future__ import annotations

from pathlib import Path
import random

import numpy as np
import pygame

ROOT = Path(__file__).resolve().parents[2] / 'assets/sounds/kenney_impact'
VARIANTS = 3
LEVEL = .5          # peak of the mixed sound (old cues were .16; the input holdoff makes louder safe)

# layer: (sample family, count, delay spread s, gain)
RECIPES = {
    'glass': [('impactGlass_heavy', 1, 0., 1.), ('impactGlass_medium', 2, .12, .7), ('impactGlass_light', 4, .45, .55)],
    'ceramic': [('impactPlate_heavy', 1, 0., 1.), ('impactPlate_medium', 2, .1, .7), ('impactPlate_light', 3, .35, .5)],
    'wood': [('impactWood_heavy', 1, 0., 1.), ('impactPlank_medium', 1, .05, .8), ('impactWood_light', 3, .3, .45)],
    'metal': [('impactMetal_heavy', 1, 0., 1.), ('impactMetal_medium', 1, .08, .6), ('impactTin_medium', 1, .2, .4)],
    'metal_dent': [('impactMetal_medium', 1, 0., 1.), ('impactTin_medium', 1, .03, .5)],
    'plastic': [('impactGeneric_light', 2, .06, .9), ('impactTin_medium', 1, .08, .45), ('impactPlate_light', 1, .2, .3)],
    'fabric': [('impactSoft_heavy', 1, 0., 1.), ('impactPunch_medium', 1, .04, .6), ('impactSoft_medium', 1, .15, .5)],
    'paper': [('impactSoft_medium', 1, 0., .8), ('impactGeneric_light', 1, .05, .4)],
    'screen': [('impactGlass_heavy', 1, 0., 1.), ('impactGlass_light', 3, .3, .5), ('impactMetal_light', 1, .05, .4)],
    'aquarium': [('impactGlass_heavy', 2, .05, 1.), ('impactGlass_medium', 2, .2, .7), ('impactGlass_light', 3, .5, .5)],
    'wall': [('impactMining', 1, 0., 1.), ('impactPunch_heavy', 1, .01, .5)],
    'tile': [('impactMining', 1, 0., .8), ('impactPlate_light', 2, .12, .55)],
    'floor_wood': [('impactPlank_medium', 1, 0., 1.), ('impactWood_light', 1, .04, .5)],
    'thud': [('impactPunch_medium', 1, 0., .9), ('impactWood_light', 1, .03, .4)],
}
# Extra synthesized layer per material key.
EXTRA = {'screen': 'fizz', 'aquarium': 'splash', 'wall': 'crumble', 'tile': 'crumble', 'paper': 'rip'}


def _load_family(rate):
    families = {}
    for path in sorted(ROOT.glob('impact*.ogg')):
        family = path.stem.rsplit('_', 1)[0]
        snd = pygame.sndarray.array(pygame.mixer.Sound(str(path))).astype(np.float32)
        mono = snd.mean(axis=1) if snd.ndim == 2 else snd
        families.setdefault(family, []).append(mono / 32768.)
    return families


def _synth(kind, rate, rng):
    t = np.arange(int(rate * {'fizz': .55, 'splash': .7, 'crumble': .5, 'rip': .35}[kind])) / rate
    noise = rng.standard_normal(len(t)).astype(np.float32)
    if kind == 'fizz':        # electric crackle + 100 Hz buzz dying out
        crackle = noise * (rng.random(len(t)) < .02) * 3.
        buzz = np.sign(np.sin(2 * np.pi * 100 * t)) * .25
        return (crackle + buzz) * np.exp(-6 * t) * .5
    if kind == 'splash':      # low washy noise and a few bubbles
        low = np.convolve(noise, np.ones(40) / 40, mode='same') * 6
        bubbles = sum(np.where(t > d, np.sin(2 * np.pi * f * (t - d) * (1 + 3 * (t - d))) * np.exp(-25 * (t - d)), 0)
                      for d, f in zip(rng.uniform(.05, .5, 5), rng.uniform(300, 900, 5)))
        return (low * np.exp(-4 * t) + .3 * bubbles) * .6
    if kind == 'crumble':     # plaster/tile grains trickling down
        grains = noise * (rng.random(len(t)) < .015) * 2.
        return np.convolve(grains, np.ones(6) / 6, mode='same') * np.exp(-5 * t)
    rip = np.convolve(noise, np.ones(3) / 3, mode='same') * (.6 + .4 * np.sin(2 * np.pi * 37 * t))
    return rip * np.minimum(1, t / .02) * np.exp(-7 * t) * .5


class PangSounds:
    def __init__(self):
        config = pygame.mixer.get_init()
        self.sounds = {}
        if not config or not ROOT.is_dir():
            return
        rate, _, channels = config
        families = _load_family(rate)
        for key, layers in RECIPES.items():
            variants = []
            for v in range(VARIANTS):
                seed = sum(map(ord, key)) * 31 + v; rng = np.random.default_rng(seed); r = random.Random(seed)
                parts = []
                for family, count, spread, gain in layers:
                    clips = families.get(family)
                    if not clips:
                        continue
                    for i in range(count):
                        delay = 0. if i == 0 and spread == 0 else r.uniform(0, spread)
                        parts.append((int(delay * rate), r.choice(clips) * gain * r.uniform(.8, 1.)))
                if key in EXTRA:
                    parts.append((int(.02 * rate), _synth(EXTRA[key], rate, rng)))
                if not parts:
                    continue
                length = max(d + len(c) for d, c in parts)
                mix = np.zeros(length, np.float32)
                for d, c in parts:
                    mix[d:d + len(c)] += c
                mix *= LEVEL / max(float(np.abs(mix).max()), 1e-6)
                mix *= np.minimum(1, (length - np.arange(length)) / (.02 * rate))   # no click at the end
                wave = (mix * 32767).astype(np.int16)
                if channels == 2:
                    wave = np.repeat(wave[:, None], 2, axis=1)
                variants.append(pygame.sndarray.make_sound(np.ascontiguousarray(wave)))
            if variants:
                self.sounds[key] = variants

    def get(self, key, rng=random):
        variants = self.sounds.get(key)
        return rng.choice(variants) if variants else None


def material_key(kind, part, material, destroyed, surface=None, template=None):
    """Which crash sound a hit/breakage makes."""
    if surface:
        if surface == 'floor':
            return 'tile' if template in ('kitchen', 'bathroom', 'utility') else 'floor_wood'
        if surface == 'wall' and template == 'bathroom':
            return 'tile'
        return 'wall'
    kind = kind or ''
    if 'aquarium' in kind and part in ('glass', 'water'):
        return 'aquarium'
    if part == 'screen' or (kind.endswith(('_tv', '_monitor', '_laptop', '_tablet')) and material == 'glass'):
        return 'screen'
    if material == 'metal':
        return 'metal' if destroyed else 'metal_dent'
    if not destroyed and material in ('wood', 'fabric', 'plastic'):
        return 'thud'
    return {'glass': 'glass', 'ceramic': 'ceramic', 'wood': 'wood', 'plastic': 'plastic', 'fabric': 'fabric',
            'paper': 'paper'}.get(material, 'thud')
