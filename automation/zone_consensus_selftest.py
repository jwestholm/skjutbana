"""Selftest: zone-consensus candidate evidence (ObjectPhysicalQuery._zone_candidates); CPU only."""
from types import SimpleNamespace as S
from src.engine.camera.object_physical_query import ObjectPhysicalQuery as Q


def fake(inside_by_x):
    f = S()
    f._dense_game = lambda cx, cy: (cx, cy)
    f._inside_objects = lambda g: inside_by_x.get(g[0], [])
    return f


def zc(peaks, inside):
    return Q._zone_candidates(fake(inside), peaks, min_core=0.06, s_min=11)


def p(x, s, core, bip=0.5, bright=False):
    return dict(cx=x, cy=0, s=s, core=core, bipolar=bip, bright=bright)


def main():
    # two hole-like candidates in the same object -> consensus
    r = zc([p(1, 20, .12), p(2, 15, .09), p(3, 6, .01)], {1: ['can'], 2: ['can']})
    assert r['consensus_object'] == 'can' and r['rank1_plausible'], r
    # plausible second candidate in ANOTHER object -> none
    r = zc([p(1, 20, .12), p(2, 15, .09)], {1: ['can'], 2: ['duck']})
    assert r['consensus_object'] is None, r
    # rank-1 outside every object (a weaker one inside) -> none (the false-award pattern)
    r = zc([p(1, 20, .12), p(2, 15, .09)], {2: ['can']})
    assert r['consensus_object'] is None and not r['rank1_plausible'], r
    # rank-1 not hole-like (core below floor) -> none
    r = zc([p(1, 20, .03), p(2, 15, .09)], {1: ['can'], 2: ['can']})
    assert r['consensus_object'] is None, r
    # weak non-plausible candidate elsewhere does not break consensus
    r = zc([p(1, 20, .12), p(2, 8, .2)], {1: ['can'], 2: ['duck']})
    assert r['consensus_object'] == 'can', r
    # game-side helper: classify by zone
    from src.engine.candidate_consensus import candidate_consensus
    zone = lambda g: 5 if g[0] < 10 else 4
    cands = [dict(game_xy=[1, 0], s=20, core=.12, bipolar=.5), dict(game_xy=[3, 0], s=16, core=.09, bipolar=.5)]
    assert candidate_consensus(cands, zone)[0] == 5
    cands[1]["game_xy"] = [12, 0]
    v, d = candidate_consensus(cands, zone); assert v is None and d["reason"] == "candidates_disagree", d
    cands[0]["core"] = .03
    v, d = candidate_consensus(cands, zone); assert v is None and d["reason"] == "strongest_not_a_plausible_hole", d
    v, d = candidate_consensus([dict(game_xy=[1, 0], s=20, core=.2, bipolar=.5)], lambda g: None)
    assert v is None and d["reason"] == "strongest_classified_as_miss"
    print("zone_consensus selftest: 9/9 OK")


if __name__ == "__main__":
    main()
