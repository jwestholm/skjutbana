# Nightly REAL OBJECT measurement

Task A, 2026-11-25. `automation.bench.nightly` now runs an explicitly registered
`dense_real` stage before generic training. This stage does not change the
existing synthetic holdout or live detector. Models remain SHADOW only.

The active `/data/skjutbana/nightly/dataset_manifest.json` registers three real
sessions, their game logs, `ground_truth.jsonl`, saved session metadata, camera
indices and the v6aug model, with SHA-256 pins. A preserved pre-change manifest
is `dataset_manifest_before_dense_task_a_20261125.json`. Dense training inputs
are separately pinned copies of the existing v6aug dev/val/real/test files.
No directory discovery or automatic model promotion occurs.

Run independently (new output directory required):

```bash
OPENBLAS_NUM_THREADS=1 python3 -m automation.bench.dense_real \
  --manifest /data/skjutbana/nightly/dataset_manifest.json \
  --output /data/skjutbana/evaluation_runs/NEW_DENSE_RUN
```

The standalone command replays, writes candidate `real_train.npz`, metadata,
shot manifests, decisions and `report.json`, then trains a new peak model under
`peak_model/`. Nightly uses its existing process timeout and log handling.
Training copies the frozen dense splits and adds REAL candidates only to fitting;
tau is still selected on synthetic DEV out-of-fold predictions. Session overlap
with any existing split is rejected, including shots without candidates.
`can_peak_model --real-train DIR` is also usable independently. Missing exact
labels are excluded from fitting rather than becoming negative examples.

Replay uses `shot_rows`, shared `tile_peaks`, frozen log AABBs/shapes and the
session's saved lens/homography calibration. It requires exact recorded PRE
matches, takes three POST frames after 350 ms, stops before the next accepted
shot, and applies 150 ms audio cooldown to ignore follower peaks. It is an
**offline tile approximation**, not a reconstruction of live scheduling or
physical validation. Camera receipt timestamps are not exposure truth. Camera
payload files are read-only but not content-hashed by this registry; the metadata
and camera index are pinned. Preserve raw source recordings separately.

Reports separate strict correctness (right object AND <=2 camera px), object-only
correctness, wrong object, coordinate errors beyond 2 px, false awards, uncertain
and unlabelled. Object truth defaults to exact shape membership of the independent
board XY; it never uses the detector's emitted object as truth. Optional
`object_truth` plus `object_truth_sha256` accepts explicit `kind=shot` rows with
`shot_id` and `truth_object` (null means a verified miss). Missing board holes
are unknown, not misses. The present 28 labelled shots contain no verified miss
controls, so zero false awards is not an estimated false-positive rate.

Measured offline replay: `/data/skjutbana/evaluation_runs/dense_real_task_a_20261125_02`.

| Session suffix | Labelled | Rule <=2 px + object | Rule object only | Wrong object | Uncertain | v6 shadow correct |
|---|---:|---:|---:|---:|---:|---:|
| 135436Z_7c511b31 | 9 | 9 | 9 | 0 | 0 | 0 |
| 151030Z_e3f0e267 | 9 | 5 | 7 | 0 | 2 | 0 |
| 161620Z_4b470454 | 10 | 8 | 8 | 0 | 2 | 0 |

Two additional log shots have no exact board label. Two PANG selections have
correct objects but camera errors 2.24 and 2.83 px, so the strict hard constraint
fails. V6 shadow abstains on all 28 labelled shots. These results do not reproduce
the brief's 26/28 within 2 px and do not establish an accuracy improvement.
No threshold or detector behavior was tuned to this measurement.

Task B is deferred. Existing `physical_render_history` already owns opt-in
presentation provenance; inspect and extend that owner before adding any logging
or camera mask. No camera/projector was used for Task A.

Completed new fitting run: `/data/skjutbana/evaluation_runs/dense_real_task_a_20261125_01/peak_model`.
Model SHA-256: `95ba05ad0229d2f71bec9b8b3b9cda91c0ebf4d2d035cb52102d05e9197ce67b`,
SHADOW only. Fixed synthetic test is 172/206 (previous v6aug 173/206), validation
670/822 (previous 669/822), wrong-object/false zero on both splits. The new model
scores 23/28 strict correct, two coordinate errors beyond 2 px, three uncertain
on its own REAL training development data; see `_02/trained_development.json`.
This is training performance, never an independent physical test. Training input
hashes and registration are preserved in `peak_model/TRAINING_PROVENANCE.json`.
Eight dense selftests, seven bench training selftests, compilation and diff checks
pass. Nightly dry-run passed; the full generic nightly suite was not rerun.
