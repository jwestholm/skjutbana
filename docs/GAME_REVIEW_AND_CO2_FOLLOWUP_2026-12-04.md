# CO2 detector follow-up and game review — 2026-12-04

## Detector evidence

No detector acceptance thresholds, game scoring, or model defaults were changed.
The existing H11 ranker remains opt-in; its paired result here does not support
turning it on.

- Measured AR15 stamp profile through the synthetic live shot path (2 seeds each,
  singles/doubles/three-shot strings, 18 scored cases): baseline 7/18 versus H11
  4/18, 0 fixed and 3 broken, p=0.25. This is too small to establish a general
  regression, but the direction is unfavorable.
- Measured air-rifle stamp profile under the same paired design: baseline 6/18
  versus H11 1/18, 0 fixed and 5 broken, p=0.0625. Again, this is synthetic
  live-path evidence, not physical accuracy. H11 was not promoted.
- Projected, reduced-gain half-size air-rifle stamps (CO2 proxy), replayed through
  the recorded live path: 10/15 positions within 6 camera pixels; four emissions
  did not match a requested mark. A second projection with measured AR15 stamps
  gave 8/12 within 6 px, three unmatched emissions and one missing position.
  Captures contained 626 and 483 camera frames respectively, with no dropped
  camera/audio writes. These are projected marks, not impacts on paper.
- Current-code replay of the 18 Nov AR15 recording reproduces four hits within
  6 px in five multi-shot groups plus one additional candidate 19 px from a
  ground-truth location already marked ambiguous. An AR15 cut recording's
  multi-event empty-magazine group produced no candidate. The archived physical
  burst evidence remains operator/photo-labelled, not independent camera truth.

The experiment is preserved under
`/data/skjutbana/evaluation_runs/co2_detector_lab_20261204/`. It includes paired
AB results, camera recordings, truth coordinates and replay outputs. The reduced
stamp profile is available only in the optical test tool as
`stamps_airgun_co2proxy`; production behavior is unchanged.

Conclusion: the frozen weak-core screen remains diagnostic-only. It has not been
validated on a new independently labelled physical CO2 session. The current
evidence does not justify a general core-gate reduction or H11 promotion.

## Game review and fixes

- The game-menu preview occupied 42% of the screen height and pushed the
  description below the footer at 800x600. Preview and fallback sizes are now
  capped at 27% height and 38% width.
- Can Shootout, Pop the Balloon, Snowmen Charter, Dart board placement/nudging,
  and the physical capture target now use named engine RNG streams. Explicit
  `SKJUTBANA_SEED` makes their randomized layouts repeatable; unseeded play keeps
  random layouts.
- PANG tests carried stale expectations for hand-authored rooms and the current
  `UNKNOWN` retry rule. Contracts now allow authored layouts to contain more
  props and use their full viewport, and verify that an unconfirmed shot waits
  for scan evidence without consuming a try. Game behavior was not changed for
  these test corrections.
- A read-only audit found no other confirmed scoring or animation regression.
  Can Shootout still returns hit regions outside its live phase even though its
  callback ignores hits then; this may add scanning work but has not been
  measured as a user-visible issue, so it remains an investigation item.
- `automation.light_room_selftest` now explicitly constructs the legacy
  `LightRoomArt` adapter that its sprite/manifest assertions exercise and stubs
  the engine scan-ready gate in its simulated live setup. Shared `HomeRoomArt`
  layouts and current room gameplay remain covered by `pang_gamefeel_selftest`.
  Removed an obsolete clear-room bonus assertion; the current contract refills
  the room when no active items remain. Legacy suite: 14 passed.

## Verification

- `automation.light_targets_selftest`: 9 passed.
- `automation.snowmen_charter_selftest`: 5 passed.
- `automation.pang_gamefeel_selftest`: 35 passed.
- `automation.dart_game_selftest`: 34 passed.
- `automation.trench_scene_hit_selftest`: 5 passed.
- `automation.menu_scroll_selftest`: 7 passed.
- `automation.game_seed_selftest`: passed for all five named game/tool streams.
- `automation.kompetensprov_physical_selftest`: 16 passed after updating its
  fixture to expect both the target region and the engine viewport search region.
- `automation.object_readiness_selftest`: 43 passed.
- `automation.light_room_selftest`: 14 passed with the legacy adapter explicitly
  selected; current shared room behavior remains covered by the PANG suite.
- `automation.optical_holes_selftest`: 3 passed.
- Modified game/test modules compile; `git diff --check` passes.

No changes were committed. Existing user and Claude workspace edits, including
`content/ai/settings.json`, remain untouched and unstaged.
