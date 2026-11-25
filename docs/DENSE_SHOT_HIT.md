# Dense SHOT/HIT viewport path (Task C, 2026-11-25)

`SKJUTBANA_SHOT_DENSE=1` enables a default-off adapter for in-process game
scenes with no enabled hit regions, or one exact whole-viewport rectangle
without an existing physical-query owner. Explicit OBJECT, ZONE, EXACT and
`shot_only` precision, SHOT_ONLY input and enabled precision flash retain their owners. No game attributes/defaults change.

The existing ObjectHitRegistry freezes the viewport and canonical mapper before
audio dispatch. Its ObjectPhysicalQuery owns the work; no second camera reader,
tracker, model, or game collision owner is introduced. The synthetic viewport
region is a search boundary, never a target award. Games receive physical XY
and apply their own rules. The dense peak model remains SHADOW; this change
neither replaces nor promotes it.

The adapter reserves each scanner event as `dense_pending` before scanner
update, preventing ordinary-selector fallback. Controller completion waits for
the result. It keeps the last three exact camera-ring PRE frames in
`[max(peak-400 ms, previous peak+350 ms), peak-80 ms]`. Missing, stale or unordered
history abstains. It uses at least three distinct POST frames from +350 ms,
bounded by the existing dense deadline and next independent peak. Existing dense
pair ownership prevents a follower peak from producing another HitEvent.

H15 `dense_top` and the OBJECT dense branch supply candidates and measurements.
For the viewport adapter only, acceptance additionally requires the raw rank-one
peak, separation against the next raw peak, and sufficient darkening/core and
bipolar support at the **same camera XY in every PRE/POST pair**. It cannot use
the OBJECT rule's lower-ranked hole-like winner or isolated/core-free arm.
Existing OBJECT threshold environment variables apply; no thresholds were
changed for existing OBJECT queries. Viewport work has a 4,000,000 crop-pixel
budget; OBJECT retains 1,000,000. PRE-envelope registration is unnecessary for
this median/consensus path and is skipped only here. Full-resolution work runs
on the same main-thread query boundary as OBJECT; live overhead is unmeasured.

One accepted result produces one existing HitEvent, annotated with shot ID
before subscribers run. Delivery verifies the current mapping against the
frozen coordinate; scene changes, scanner disable, mapping changes, missing
history, competing candidates and deadlines produce no HitEvent. No coordinate
correction from `SKJUTBANA_OBJECT_DENSE_GAME_DX` applies here. Diagnostic
`physical.object_result` and `[OBJECT-HIT]` records still come from the existing
query owner; they are not themselves game awards. Animation is not newly frozen.

For animated games, optionally also enable `SKJUTBANA_OBJECT_RENDER_MASK=1`
with the verified configuration in [RENDER_CHANGE_MASK.md](RENDER_CHANGE_MASK.md).
It is the same presented-frame history and dense mask consumer. Missing mask
provenance fails closed. These lab source sessions do not contain the required
immutable presentation transitions/verified placement, so a recorded mask
comparison is unavailable. No mask was reconstructed from camera pixels or GT.

## Offline measurement

```
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python3 -m automation.shot_dense_offline \
  --lab /absolute/path/to/scratchpad/lab \
  --out /data/skjutbana/evaluation_runs/NEW_UNIQUE_DIRECTORY
```

The evaluator uses session.json calibration/viewport, decoded recorded camera
buffers with their saved orientation, exact indexed PRE frames, and the actual
ObjectPhysicalQuery branch. It is **offline candidate evaluation**, not
live-path-equivalent scheduling/replay or physical-hole validation. It evaluates
all recorded games as whole-viewport counterfactuals, including OBJECT/ZONE games
that would not route here live. It does not replay game scoring or HitEvent
mapping/delivery. CPU selftests cover that handoff separately.

Logs and camera indices are frozen into `inputs/` because collection may still
be running. Camera data stays in place through read-only use of a symlink;
the exact indexed byte prefix is SHA-256 pinned. Complete truth rows from logs
and results JSONL are deduplicated. Source code hashes and environment knobs
are recorded. Preserve the original camera source. Repeat a frozen evaluation
with `--lab PREVIOUS_RUN/inputs --out NEW_UNIQUE_DIRECTORY`; compare per-shot
verdicts and coordinates. Source hashes allow checking the detector version.

`correct` means <=6 game px; `far` means >6 px; `uncertain` means no accepted
coordinate. `false` is an explicit alias of `far` for the requested distance-only
report and must not be added again to totals. `false_on_verified_miss` is null:
there is no negative/miss truth, and random shots may land on game content.
Zero distance errors therefore does **not** establish zero false game awards.

Development run `_01` reused the OBJECT acceptance unchanged: 3 far coordinates
among 23 available shots (two games plus a partial third). That arm was rejected.
The separate consensus hypothesis was then frozen; `_02`/`_03` preserve its
intermediate evaluations as recordings grew. No subsequent threshold tuning
was performed. These are development recordings, not an independent holdout.


Frozen report: `/data/skjutbana/evaluation_runs/dense_shot_task_c_20261125_05/report.json`.
Replaying the `_04/inputs` snapshot reproduces all 72 per-shot coordinates,
verdicts and selected timestamps exactly. Only completed truth records available
at that snapshot are included; later matrix recordings are not claimed.

| Config | Game | Correct <=6 px | Far | Uncertain | False (distance alias) |
|---|---|---:|---:|---:|---:|
| base_noflash | ShootDontShootGame | 2 | 0 | 6 | 0 |
| base_noflash | RangeTargetGame | 2 | 0 | 6 | 0 |
| base_noflash | KompetensprovAKGame | 3 | 0 | 5 | 0 |
| base_noflash | LightTargetsGame | 3 | 0 | 5 | 0 |
| base_noflash | ShootStuffGame | 2 | 0 | 6 | 0 |
| base_noflash | PopTheBalloonGame | 0 | 0 | 8 | 0 |
| base_noflash | PhysicalCaptureTarget | 3 | 0 | 5 | 0 |
| base_noflash | GameObjectsTestV250 | 0 | 0 | 8 | 0 |
| dense_noflash | ShootDontShootGame | 3 | 0 | 5 | 0 |

Total: 18 correct, 0 far, 54 uncertain. No verified miss denominator, no
physical validation, and no accuracy gain claimed. PopTheBalloonGame remains
unresolved. Live-eligible named legacy games in the base config alone give
7 correct / 0 far / 25 uncertain across 32 shots (ShootDontShoot, RangeTarget,
PopTheBalloon, PhysicalCaptureTarget). OBJECT/ZONE rows are diagnostic only.

Validation: new adapter selftests 14/14; object query 43/43; object readiness
43/43; render history 27/27; render mask 9/9; dense REAL 8/8; H15 6/6; dense
pair, shot-critical reliability and 93-method runtime fidelity checks pass.
Compilation and diff checks pass. The broader GT-capture suite cannot run here:
its fixtures require writable /data/skjutbana; private bubblewrap execution was
blocked by NETLINK_ROUTE permissions. No hardware or running application used.
