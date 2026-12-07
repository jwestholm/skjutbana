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


def test_manual_waits_without_replacing_automatic_audit():
    from unittest.mock import Mock
    import time
    audit=ba.BoardAudit();audit._subscribe=Mock();audit.pending=('round_end',(760,580),time.time())
    audit.request=Mock(return_value={'started':True})
    result=audit.request_manual(viewport=(760,580))
    assert result['queued'] and not result['started']
    audit._subscribe.assert_called_once()
    audit.request.assert_not_called()
    audit._try_pending()
    audit.request.assert_called_once_with('round_end',viewport=(760,580))
    assert audit.pending is None and audit.manual_pending is not None
    audit.request.reset_mock();audit._try_pending()
    audit.request.assert_called_once_with('manual',viewport=(760,580))
    assert audit.manual_pending is None


def test_manual_busy_press_retries_and_coalesces():
    from unittest.mock import Mock
    audit=ba.BoardAudit();audit._subscribe=Mock();audit.request=Mock(return_value={'started':False,'reason':'unresolved_object_query'})
    assert audit.request_manual((760,580))['queued']
    original=audit.manual_pending
    assert audit.request_manual((760,580))['reason']=='manual_already_pending'
    assert audit.manual_pending==original and audit.request.call_count==1
    audit.request.return_value={'started':True};audit._try_pending()
    assert audit.manual_pending is None and audit.request.call_count==2


def test_manual_expiry_is_bounded_and_direct_busy_contract_is_unchanged():
    from unittest.mock import Mock
    import time
    audit=ba.BoardAudit();audit.manual_pending=((760,580),time.time()-31)
    audit.request=Mock();audit._try_pending()
    assert audit.manual_pending is None; audit.request.assert_not_called()
    direct=ba.BoardAudit();direct.state='processing';direct._subscribe=lambda:None
    assert direct.request('manual')=={'started':False,'reason':'busy:processing'}
    assert direct.manual_pending is None


def test_geometry_patterns_keep_blanks_origin_and_accepted_request():
    from unittest.mock import patch
    import pygame

    audit = ba.BoardAudit()
    options = dict(viewport=(60, 40), origin=(7, 9), pattern="dots")
    points = [[12, 14], [25, 16]]
    screen = pygame.Surface((80, 60))
    with patch.object(ba, "_unresolved_shot", return_value=None), patch.object(ba, "_last_peak_ts", return_value=0):
        assert audit.request("pair", game_points=points, **options)["started"]
        points[0][0] = 4
        assert not audit.request("overlap", grid=(1, 1, 0.5), **options)["started"]
        with patch.object(audit, "_collect"):
            audit.render(screen)
        expected = ((19, 23), (32, 25))
        assert all(screen.get_at(p)[:3] == (8, 8, 8) for p in expected)
        assert screen.get_at((11, 23))[:3] == ba.WHITE
        with patch.object(ba, "save_geometry", return_value={}) as save:
            audit._process([], [], "pair", options["viewport"])
        assert save.call_args.args[2] == expected

        assert audit.request("blank", game_points=[], **options)["started"]
        with patch.object(audit, "_collect"):
            audit.render(screen)
        assert np.all(pygame.surfarray.array3d(screen) == ba.WHITE)
        with patch.object(ba, "save_geometry", return_value={}):
            audit._process([], [], "blank", options["viewport"])

        for invalid in ([[60, 0]], [[0, -1]], [[0.5, 0]], [1], "pixels"):
            with np.testing.assert_raises(ValueError):
                audit.request("invalid", game_points=invalid, **options)
            assert audit.state == "idle"
        audit.check_grid = (2, 1, 0.5)  # Existing Dart caller
        assert audit.request("grid", **options)["started"]
        assert audit.geometry_centres == ((25, 29), (49, 29))


def test_geometry_report_rejects_reused_observation():
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from types import SimpleNamespace
    from unittest.mock import patch
    import cv2

    image = np.full((120, 250, 3), 235, np.uint8)
    for point in [(31, 56), (166, 76)]:
        cv2.circle(image, point, 3, (8, 8, 8), -1)
    frames = [SimpleNamespace(frame_bgr=image, timestamp=t) for t in (1, 2, 3)]
    grid = [(30, 56), (34, 56), (138, 76), (230, 40)]
    with TemporaryDirectory() as tmp, patch.object(ba, "ROOT", Path(tmp) / "audits"), \
            patch("src.engine.input.hit_regions.game_to_camera_point", side_effect=lambda x, y: (x, y)), \
            patch.object(ba, "_camera_to_game", side_effect=lambda x, y: (x, y)):
        report = ba.save_geometry(frames, "geometry", grid, (0, 0), (250, 120))
    assert report["summary"]["observed"] == 1
    assert [r["observed_camera_xy"] for r in report["dots"]] == [None, None, [166, 76], None]


def main():
    tests = [
        test_new_holes_only, test_no_false_holes_on_noise, test_match_verdicts,
        test_legacy_hits_are_diagnostic_in_object_games, test_awarded_shot_cannot_explain_a_second_hole,
        test_dense_delivery_duplicates_and_blocking, test_hit_attribution_by_shot_id,
        test_exact_shape_excludes_aabb_corner, test_manual_waits_without_replacing_automatic_audit,
        test_manual_busy_press_retries_and_coalesces, test_manual_expiry_is_bounded_and_direct_busy_contract_is_unchanged,
        test_geometry_patterns_keep_blanks_origin_and_accepted_request, test_geometry_report_rejects_reused_observation,
    ]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"board_audit selftest: {len(tests)}/{len(tests)} OK")


if __name__ == "__main__":
    main()
