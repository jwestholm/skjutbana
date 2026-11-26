# Dense candidate feature contract — Task H, 2026-11-26

This is measurement and SHADOW research. No acceptance threshold, active model,
game rule, coordinate mapper or live camera owner is changed.

## Inventory and reuse

Git history already contains the shared feature implementation: `9c8bb62`
introduced `camera/dense_peak_model.py`, `fe5539b` added bright candidates, and
`e82c7b5` connected dense REAL through `can_peak_dataset.shot_rows`. Thus different
positive-feature medians across projected and real sessions do **not** establish
that their feature equations differed. Task H checks same-input parity instead.

| Consumer | Feature computation and input ownership |
|---|---|
| `ObjectPhysicalQuery._model_prepare/_model_observe/_model_shadow` | Live SHADOW: frozen per-region camera AABB plus 36 px; retained PRE and eligible POST; shared crop and `feature_tiles` |
| `can_peak_dataset.shot_rows` | Recorded adapter: shared frame indices, crop and `feature_tiles`; mapping only after camera features |
| `can_peak_augment` and historical v6aug | `AugFrames` modifies grayscale POST pixels with multiplicative stamps; then calls `shot_rows` |
| `bench/dense_real.run` | Calls `shot_rows`, using frozen session calibration and exact camera labels; no independent feature equations |
| `loss_taxonomy.run` | Candidate vectors come from `shot_rows`; exact-truth diagnostic signal/time-series has its own named 101 px crop; initial PRE/POST selection now uses the shared selector |
| `can_dense_offline.decide` | Older rule approximation: shares `dense_top` and `_core_bipolar`, but its **legacy** 3x3/11x11 `consist` and 9x9 gradient are different diagnostic quantities; these are not FEATURES_V2 and must not be mixed into it |
| `global_peak_dataset` | Shares `tile_peaks`, but uses separate truth-bounded 240 px global tiles, PRE policy and 5/12 camera-pixel labels; not the OBJECT dataset or a parity claim |
| Live dense gameplay branch | Merged masked query crops and `dense_top/_core_bipolar`; separate proposal/acceptance scope from per-region SHADOW. This task does not replace gameplay with the offline tile approximation. |

No new verifier/subsystem is needed. Existing EvidenceBundle/physical ownership
plans remain intact. `feature_tiles` consolidates vector assembly and per-polarity
deduplication around the existing `tile_peaks` equations.

## Inputs, units and missingness

- Raw BGR camera crops use pointwise `detector_gray`, then float32 in 0–255
  detector units. Recorded `Frames.gray` is already converted; it is marked as
  such to avoid applying optional L* twice. Camera rotation/mirrors come from the
  recording. No registration, photometric fitting or per-dataset normalization
  enters these SHADOW vectors.
- PRE is the retained last three exact recorded references, with 2 ms log-match
  tolerance, ordered/distinct, before peak, latest no more than 500 ms old.
  Incomplete historical PRE counts are retained when live OBJECT would allow
  them; the stricter viewport request still has its existing three-safe-PRE gate.
  Missing requested references abstain; no nearest-frame fallback.
- POST uses the first three distinct eligible observations, `ts - peak >= .35`,
  through the inclusive 1.2 s deadline and strictly before the next accepted
  audio event. Configurable counts/ages retain the existing OBJECT overrides.
  Receipt/publication and ring delivery are not exposure timestamps. Recorded
  source availability does not reconstruct live delivery/ring eviction.
- Bounds use the same integer truncation/ceil plus 36 px margin, clipped by NumPy
  at image edges. Each polarity has six peaks per tile and 3 px deduplication.
- `s` is the H15 dimensionless matched-filter/local-RMS score. `core` is fractional
  darkening with annulus baseline removed; `bipolar` is bright/core ratio.
  `rank` is zero-based per tile; `ratio_next` and `s_over_tile_median` are ratios.
- Raw profiles subtract the mean PRE-minus-POST difference at r=9..12.5 from
  r=[0,1,2,3,4,6,8] unit-width rings, in detector units. `_z` divides by PRE MAD
  mean plus 0.5. Radial calculations support fractional centres, but current
  `dense_top` nominations are integer pixels. Multi-POST medians already existed.
- `pre_tstd` and `post_tstd` are historical names for mean absolute deviations
  around temporal medians, **not standard deviations**. Only PRE includes +0.5.
  Temporal darkening features retain their historical signed ring-minus-centre
  extrema, including `consist = pre_min - post_max`. They are not the legacy
  `can_dense_offline.consist` quantity. `edge` is PRE gradient magnitude and
  `local_level` is the PRE 25x25 patch mean, both in detector units.
- Bright vectors swap PRE/POST before those equations; `is_bright` records that
  polarity. No label, game outcome, truth coordinate or session ID is a feature.

## Verification and reproduction

From the repository root:

```bash
python3 -m automation.dense_feature_selftest
DENSE_FEATURE_SESSION=/data/skjutbana/source_sessions/20261122T161620Z_4b470454 \
DENSE_FEATURE_LOG=/data/skjutbana/evaluation_runs/can_real_20261122/live_pang2.log \
python3 -m automation.dense_feature_selftest
python3 -m automation.dense_feature_fusion_selftest
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m automation.dense_feature_extract --output NEW_DIR --jobs 3 --registration /data/skjutbana/evaluation_runs/evidence_unified_20261126_h_02/registration.json
python3 -m automation.dense_feature_audit NEW_DIR
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m automation.dense_feature_fusion NEW_DIR --output NEW_DIR/fusion
```

The recorded test executes the actual live SHADOW preparation, collection and
scoring methods with a capture scorer and compares **all** float features exactly
against `shot_rows` for the same decoded recorded images. Synthetic checks cover
BGR versus preconverted gray, overlapping-region deduplication, both polarities,
missing PRE, stale/noncausal/unordered references and next-shot boundaries.
This is feature parity, not live-path-equivalent scheduling replay or physical
validation. Relevant object query/readiness, dense REAL, loss taxonomy, H15 and
pair selftests also apply.

The extraction preserves v6aug's DEV/VAL/TEST session membership and every attempt,
including shots with zero candidates. Synthetic DEV augmentation is regenerated
with a stable per-session/attempt SHA256 seed, depth .3–1 and scale .8–1.2 using
the existing stamp library; the unrecorded historical draw order is not claimed
reconstructed. The prior `aug_heldout` auxiliary dataset is not used for fitting
or selection in Task H. Original inputs/results remain untouched.

Fusion fits preprocessing and logistic coefficients on synthetic DEV plus exact
real labels from the other sessions. Each real session is evaluated by leaving
it out entirely. Threshold/margin use synthetic VAL only. Object-only truth
never becomes coordinate training truth. TEST never chooses features or an
operating point. The one refinement experiment divides raw radial profiles by
PRE local level; retain only if VAL and real LOSO both improve without errors,
then report TEST separately. This is a development comparison across known real
sessions, not a new independent physical holdout.

Exact labels require the right object and <=2 camera px for real holes or <=3
game px for synthetic targets. Object-only successes are separately counted;
UNKNOWN/excluded labels never become misses. Wrong coordinates on the right
object count as wrong. This is stricter than the historical object-only fusion
score and its numbers must not be compared as the same accuracy metric.

Generated models have `status: SHADOW_ONLY`, explicit hashes, fold lineage and
`runtime_compatible: false`: clipping, probability-margin decisions and the
optional relative-profile transform belong to this offline evaluator. They are
not installation artifacts for the existing live `PeakModel` loader.

## Completed result

`/data/skjutbana/evaluation_runs/evidence_unified_20261126_h_02/REPORT.md` contains
all set metrics, 29-feature AUCs, exact historical-vector comparisons and model
hashes. 208,800 old non-augmented vectors reproduce exactly; 20 recorded shots
match the live SHADOW adapters. New relative-profile fusion yields VAL 55/822,
TEST 15/206 and REAL LOSO 2/63 with no wrong/false on those evaluation sets, but
DEV retains one coordinate error. REAL LOSO includes only one exact-coordinate
success and one object-only success. No useful live improvement or all-set
zero-error result is established; no feature/model is installed. Existing dense
v6aug stays SHADOW with its original hash. The research variant and all folds
remain separately hash-pinned, runtime-incompatible SHADOW artifacts.

## Automatic REAL retraining — Task I

`automation.nightly_real` labels new rounds before replay, then runs the `model`
stage via `automation.real_fusion`. It extracts every session returned by
`loss_taxonomy.discover()` using this same `extract`/`shot_rows` feature path.
REAL-only logistic regression is the declared primary arm; the existing NumPy
MLP is a second arm. No synthetic prior is used. Both use only outer real LOSO
for evaluation. Within each outer training pool, sorted labelled sessions at
indices 0,3,6,... supply calibration, with all remaining sessions fitting the
scaler and coefficients. No held-out session chooses preprocessing or thresholds.
The saved full-pool model follows the same separate fit/calibration protocol.
This intentionally sacrifices some fitting volume to keep calibration independent.

Verified object misses supply negative candidates without invented XY.
Object-only hits and UNKNOWN never supply coordinate candidate labels. Exact
positives require the correct frozen object and <=2 camera px; the existing
2..6 px ignore buffer is retained. Reports separate wrong object, coordinate
error and awards on verified misses, and retain all zero-candidate/UNKNOWN shots.
This remains recorded tile/candidate evaluation, not scheduling-equivalent replay
or independent physical validation.

Every night writes both arms, fold lineage, counts, input/source/artifact hashes,
features and decisions into its `model/` directory, copied without overwrite into
`/data/skjutbana/models/real_fusion/<date>/<night>/`. `LATEST.md` displays the
primary verdict. Recommendation requires >=200 labelled real hits from >=8
hit-bearing sessions, strictly more LOSO correct than the identical-shot rule,
zero model wrong-object/coordinate/false outcomes on every fold, and no fold
losing more than one correct shot. Unavailable fits/calibration also fail closed.
All artifacts stay SHADOW_ONLY and runtime-incompatible; no installer, live
setting, hit owner or game rule is changed, even when a future gate passes.

Tests: `OPENBLAS_NUM_THREADS=1 python3 -m automation.real_fusion_selftest`.
