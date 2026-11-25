"""CPU selftest for src/engine/board_audit.py (no camera/projector).

    SDL_VIDEODRIVER=dummy python3 -m automation.board_audit_selftest
"""
from __future__ import annotations

import numpy as np

from src.engine import board_audit as ba


def _board(holes, size=(900, 1400), level=200, seed=0):
    rng = np.random.default_rng(seed)
    img = np.full(size, level, np.float32) + rng.normal(0, 2.0, size)
    yy, xx = np.mgrid[0:size[0], 0:size[1]]
    for x, y, depth, kind in holes:
        if kind == "disc":
            m = (xx - x) ** 2 + (yy - y) ** 2 <= 2.5 ** 2
        else:                      # slit 2 x 8 px
            m = (abs(xx - x) <= 1) & (abs(yy - y) <= 4)
        img[m] -= depth
    return np.clip(img, 0, 255).astype(np.uint8)


def test_new_holes_only():
    old = [(300, 300, 60, "disc"), (700, 450, 50, "disc")]
    new = old + [(500, 600, 45, "disc"), (1000, 300, 30, "slit")]
    prev = _board(old, seed=1)
    cur = _board(new, seed=2)
    got = ba.find_dark(cur, prev)
    xy = sorted((round(h["camera_xy"][0]), round(h["camera_xy"][1])) for h in got)
    assert xy == [(500, 600), (1000, 300)], xy
    slit = next(h for h in got if round(h["camera_xy"][0]) == 1000)
    assert slit["elongation"] >= 2.0, slit
    base = ba.find_dark(cur, None)
    assert len(base) == 4, base


def test_no_false_holes_on_noise():
    assert ba.find_dark(_board([], seed=3), _board([], seed=4)) == []


def test_match_verdicts():
    holes = [dict(camera_xy=[100.0, 100.0], game_xy=[10.0, 10.0]),      # awarded shot
             dict(camera_xy=[300.0, 300.0], game_xy=[30.0, 30.0]),      # inside target, not awarded
             dict(camera_xy=[900.0, 900.0], game_xy=[90.0, 90.0])]      # outside targets
    target = dict(object_id="t1", camera_aabb=[280, 280, 40, 40], game_aabb=[28, 28, 4, 4], shape=None)
    records = [
        dict(kind="object", shot_id=1, status="OBJECT_HIT", camera_xy=[102.0, 99.0], regions=[]),
        dict(kind="object", shot_id=2, status="OBJECT_HIT", camera_xy=[102.0, 99.0], gameplay_owner=False),
        dict(kind="object", shot_id=3, status="UNKNOWN", camera_xy=None, regions=[target]),
        dict(kind="object", shot_id=4, status="OBJECT_HIT", camera_xy=[600.0, 600.0], regions=[]),
        dict(kind="hit", simulated=True, camera_xy=[900.0, 900.0]),
    ]
    shots, holes, s, legacy = ba.match(holes, records)
    assert [x["shot_id"] for x in shots] == [1, 3, 4], shots          # follower + mouse dropped
    v = {x["shot_id"]: x["verdict"] for x in shots}
    assert v == {1: "award_confirmed", 3: "no_award", 4: "award_without_new_hole"}, v
    hv = [h["verdict"] for h in holes]
    assert hv == ["matched", "possible_missed_hit", "outside_targets"], hv
    assert holes[1]["inside_targets"][0]["shot_id"] == 3
    assert s == dict(new_holes=3, shots=3, awards=2, award_confirmed=1, award_without_new_hole=1,
                     award_duplicate_hole=0, possible_missed_hit=1, outside_targets=1), s


def test_legacy_hits_are_diagnostic_in_object_games():
    holes = [dict(camera_xy=[100.0, 100.0], game_xy=[10.0, 10.0])]
    records = [dict(kind="object", shot_id=1, status="OBJECT_HIT", camera_xy=[101.0, 100.0], regions=[]),
               dict(kind="hit", camera_xy=[100.5, 100.0]),            # same hole, generic path
               dict(kind="hit", camera_xy=[700.0, 700.0])]            # far generic hit
    shots, holes, s, legacy = ba.match(holes, records)
    assert [x["shot_id"] for x in shots] == [1] and len(legacy) == 2
    assert holes[0]["verdict"] == "matched" and holes[0]["matched_shots"] == [1]
    assert s["awards"] == 1 and s["award_without_new_hole"] == 0 and s["legacy_hits_on_new_hole"] == 1
    # region-less game: HitEvents ARE the awards
    shots, holes, s, legacy = ba.match([dict(camera_xy=[100.0, 100.0])], [dict(kind="hit", camera_xy=[100.5, 100.0])])
    assert s["award_confirmed"] == 1 and legacy == []


def test_awarded_shot_cannot_explain_a_second_hole():
    target = dict(object_id="p15", camera_aabb=[280, 280, 40, 40], shape=None)
    holes = [dict(camera_xy=[100.0, 100.0]), dict(camera_xy=[300.0, 300.0])]
    recs = [dict(kind="object", shot_id=4, status="UNKNOWN", regions=[]),             # earlier miss, no target there
            dict(kind="object", shot_id=10, status="OBJECT_HIT", camera_xy=[100.0, 101.0], regions=[target])]
    _, holes, s, _ = ba.match(holes, recs)
    assert holes[1]["verdict"] == "outside_targets", holes
    assert s["possible_missed_hit"] == 0 and s["award_confirmed"] == 1


def test_dense_delivery_duplicates_and_blocking():
    holes = [dict(camera_xy=[100.0, 100.0])]
    recs = [dict(kind="object", shot_id=1, t=10.0, status="OBJECT_HIT", camera_xy=[100.0, 100.0],
                 dense_viewport=True, dense_emitted=False),                # supported but NOT delivered
            dict(kind="object", shot_id=2, t=20.0, status="OBJECT_HIT", camera_xy=[101.0, 100.0],
                 dense_viewport=True, dense_emitted=True),
            dict(kind="hit", t=20.1, camera_xy=[101.0, 100.0]),           # that delivery's HitEvent: same shot
            dict(kind="object", shot_id=3, t=30.0, status="OBJECT_HIT", camera_xy=[100.5, 100.0]),
            dict(kind="hit", t=50.0, camera_xy=[400.0, 400.0])]           # ordinary game, no object result
    shots, holes, s, legacy = ba.match(holes, recs)
    v = {x.get("shot_id", "hit"): x["verdict"] for x in shots}
    assert v[1] == "coordinate_on_new_hole_no_award" and v[2] == "award_confirmed", v
    assert v[3] == "award_duplicate_hole", v                              # one hole cannot confirm two awards
    assert v["hit"] == "award_without_new_hole" and len(legacy) == 1, (v, legacy)
    b = ba.BoardAudit()
    assert not b.blocks(0.5)                                              # never audited: never blocks
    b.t0, b.t_end = 100.0, 101.5
    assert b.blocks(100.2) and b.blocks(102.4) and not b.blocks(103.0) and not b.blocks(99.0)


def test_hit_attribution_by_shot_id():
    # an ordinary hit 1 s after an OBJECT shot but with ANOTHER shot id stays an award
    recs = [dict(kind="object", shot_id=5, t=10.0, status="UNKNOWN", camera_xy=None),
            dict(kind="hit", shot_id=6, t=11.0, camera_xy=[50.0, 50.0]),
            dict(kind="hit", shot_id=5, t=10.5, camera_xy=[60.0, 60.0])]
    shots, _, s, legacy = ba.match([], recs)
    assert [x.get("shot_id") for x in shots] == [5, 6] and len(legacy) == 1, (shots, legacy)
    assert s["award_without_new_hole"] == 1


def test_exact_shape_excludes_aabb_corner():
    shape = {"kind": "polygon", "points": [[30, 29], [31, 30], [30, 31], [29, 30]]}
    target = dict(object_id="t1", camera_aabb=[280, 280, 40, 40], shape=shape)
    holes = [dict(camera_xy=[282.0, 282.0], game_xy=[28.1, 28.1])]
    _, holes, _, _ = ba.match(holes, [dict(kind="object", shot_id=1, status="UNKNOWN", regions=[target])])
    from src.engine.game_objects.geometry import shape_contains
    assert shape_contains(shape, 30, 30) and not shape_contains(shape, 28.1, 28.1)
    assert holes[0]["verdict"] == "outside_targets", holes
    holes = [dict(camera_xy=[300.0, 300.0], game_xy=[30.0, 30.2])]
    _, holes, _, _ = ba.match(holes, [dict(kind="object", shot_id=1, status="UNKNOWN", regions=[target])])
    assert holes[0]["verdict"] == "possible_missed_hit" and holes[0]["inside_targets"][0]["exact_shape"] is True


def main():
    tests = [test_new_holes_only, test_no_false_holes_on_noise, test_match_verdicts, test_legacy_hits_are_diagnostic_in_object_games, test_awarded_shot_cannot_explain_a_second_hole, test_dense_delivery_duplicates_and_blocking, test_hit_attribution_by_shot_id, test_exact_shape_excludes_aabb_corner]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"board_audit selftest: {len(tests)}/{len(tests)} OK")


if __name__ == "__main__":
    main()
