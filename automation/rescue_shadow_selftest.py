"""Selftest: rescue-evidence SHADOW (src/engine/camera/rescue_shadow.py); CPU only.

Unit cases for decide(), plus (when the nightly real dataset exists) equivalence with the offline screen
(evaluation_runs/sprof1_validation_20261126/screen.txt): REAL75 base 56 correct; rescues
post_tstd 59 / s_over_tile_median 58 / ratio_next 58 correct, all with 0 wrong and 0 false."""
import collections
import json
from pathlib import Path

import numpy as np

from src.engine.camera import rescue_shadow as rs
from src.engine.camera.dense_peak_model import FEATURES


def c(s, core=.2, bip=.5, post_tstd=2., som=2., rn=2.):
    return dict(s=s, core=core, bipolar=bip, post_tstd=post_tstd, s_over_tile_median=som, ratio_next=rn, cx=0, cy=0)


def units():
    b, w, r = rs.decide([c(20), c(10)])
    assert b is not None and w is None and all(v is None for v in r.values())
    b, w, r = rs.decide([c(9.5), c(5)])                      # weak, every rescue passes
    assert b is None and w is not None and all(r[f] is w for f in rs.RESCUES), r
    b, w, r = rs.decide([c(9.5, post_tstd=1.0, som=1.2, rn=1.2), c(5)])
    assert w is not None and all(r[f] is None for f in rs.RESCUES), r
    b, w, r = rs.decide([c(9.5), c(9.0)])                    # ratio 1.06 < 1.15 -> no weak candidate
    assert b is None and w is None
    b, w, r = rs.decide([c(7.5), c(3)])                      # below weak floor
    assert w is None
    b, w, r = rs.decide([c(20, core=.07, bip=5), c(5)])     # isolated arm (core floor .06)
    assert b is not None
    cfg = rs.weak_core_config()
    assert (cfg['min_s'], cfg['min_ratio'], cfg['min_core']) == (19.0, 1.3, 0.03), cfg
    wc = rs.weak_core_screen([c(21, core=.04, bip=.3), c(15, core=.01)], cfg)   # CO2 weak core: strong, isolated
    assert wc is not None and wc['s'] == 21 and abs(wc['ratio'] - 1.4) < 1e-9, wc
    assert rs.weak_core_screen([c(21, core=.04, bip=.3), c(17, core=.01)], cfg) is None   # ratio 1.24 < 1.3
    assert rs.weak_core_screen([c(21, core=.02, bip=.3), c(10, core=.01)], cfg) is None   # core below the floor
    assert rs.weak_core_screen([c(21, core=.04, bip=2.5), c(10, core=.01)], cfg) is None  # bipolar edge
    assert rs.weak_core_screen([c(21, core=.2, bip=.3), c(10)], cfg) is not None          # independent of base
    assert rs.weak_core_screen([], cfg) is None
    return 10


def equivalence():
    root = Path('/data/skjutbana/nightly_real/2026-11-26_095509/model')
    if not (root / 'real.npz').exists():
        print('equivalence: dataset absent, skipped')
        return 0
    z = np.load(root / 'real.npz', allow_pickle=True)
    X, F = z['X'], [str(f) for f in z['features']]
    assert F[:len(FEATURES)] == list(FEATURES), 'feature order changed'
    M = [json.loads(line) for line in open(root / 'meta.jsonl')]
    G = collections.defaultdict(list)
    for f, m in zip(X, M):
        G[(m['session'], m['sid'])].append((f, m))
    counts = {k: collections.Counter() for k in ('base', *rs.RESCUES, 'weak_core')}
    wcfg = rs.weak_core_config()
    for rows in G.values():
        t = rows[0][1].get('truth')
        if t == 'UNKNOWN' or not rows[0][1].get('label_valid', True):
            continue
        t = None if t is None else t.replace('EDGE:', '').split(':')[0]
        dark = [(f, m) for f, m in rows if f[F.index('is_bright')] <= .5]
        cands = rs.candidates_from_rows([(m['camera_xy'][0], m['camera_xy'][1], float(f[0]), list(f)) for f, m in dark])
        for cand, (_f, m) in zip(cands, dark):
            cand['inside'] = m.get('inside') or []
        base, weak, rescued = rs.decide(cands)

        def out(p):
            ins = (p or {}).get('inside') or []
            if t is None:
                return 'false' if ins else 'abst'
            if not ins:
                return 'abst'
            return 'correct' if any(t in x or x in t for x in ins) else 'wrong'
        counts['base'][out(base)] += 1
        for f, p in rescued.items():
            counts[f][out(base if base is not None else p)] += 1
        counts['weak_core'][out(base if base is not None else rs.weak_core_screen(cands, wcfg))] += 1
    print('equivalence', {k: dict(v) for k, v in counts.items()})
    expect = dict(base=56, post_tstd=59, s_over_tile_median=58, ratio_next=58)
    for k, n in expect.items():
        assert counts[k]['correct'] == n and not counts[k]['wrong'] and not counts[k]['false'], (k, counts[k])
    return 1


def live_hook():
    """The live adapter (_model_prepare/_model_observe/_rescue_shadow) logs a line without any model installed."""
    import contextlib
    import io
    from types import SimpleNamespace
    import cv2
    from src.engine.camera.object_physical_query import ObjectPhysicalQuery as Q
    rng = np.random.default_rng(3)
    px = rng.integers(140, 150, (6, 120, 160, 3), dtype=np.uint8)
    for p in px[3:]:
        cv2.circle(p, (75, 65), 2, (60, 60, 60), -1)
    regions = [SimpleNamespace(x=35, y=30, width=80, height=60)]
    q = SimpleNamespace(shot_id=7, final=False, dense_enabled=True, object_hit_requested=True, regions=regions,
                        game_regions=[], _dense_game=lambda x, y: (x, y),
                        _inside_objects=lambda g: ['can'] if g and 35 <= g[0] < 115 and 30 <= g[1] < 90 else [],
                        result=dict(status='UNCERTAIN', reason='dense_no_accepted_dot'))
    Q._model_prepare(q, [SimpleNamespace(frame_bgr=px[i]) for i in range(3)])
    assert q.model_tiles, 'tiles must be prepared without a model'
    for i in range(3, 6):
        Q._model_observe(q, SimpleNamespace(frame_bgr=px[i]), 3)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        Q._rescue_shadow(q, q.model_tiles)
    line = [x for x in buf.getvalue().splitlines() if x.startswith('[OBJECT-RESCUE-SHADOW]')]
    assert len(line) == 1, buf.getvalue()
    d = json.loads(line[0].split(' ', 1)[1])
    assert 'error' not in d and d['shot'] == 7 and set(d['would']) == set(rs.RESCUES) and 'weak_core_screen' in d and 'bright_top' in d \
        and d['weak_core_config']['contract'] == rs.WEAK_CORE_CONTRACT, d
    print('live_hook', d)
    return 1


if __name__ == '__main__':
    n = units() + equivalence() + live_hook()
    print(f'rescue_shadow_selftest: {n} checks passed')
