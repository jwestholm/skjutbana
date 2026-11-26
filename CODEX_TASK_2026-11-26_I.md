# Codex task I, 2026-11-26 (from Claude; self-contained)

Repo /home/jw/skjutbana/skjutbana, branch `claude/hitdetect-push-20261125`. Read AGENTS.md, docs/HITDETECT_PUSH_2026-11-25.md,
docs/DENSE_FEATURE_CONTRACT.md and /data/skjutbana/evaluation_runs/evidence_unified_20261126_h_02/REPORT.md (your task H),
automation/nightly_real.py, automation/loss_taxonomy.py (discover() now includes evaluation_runs/real_rounds/*),
automation/audit_truth.py.

Rules: offline only (no camera/projector/app). Do NOT commit. Never delete data. No live authority change: models stay SHADOW;
nothing here may change a game award. Real detection only. Report measurements, never claim more.

## Why
Real board-verified shots now arrive automatically: `./start_real_session.sh` records each shot window, board audits give
new holes, audit_truth assigns holes to shots (incl. verified misses), and nightly_real copies them into
evaluation_runs/real_rounds/<session>/ which loss_taxonomy replays. Today: 75 labelled real hits, 34 verified misses;
rule (live) 54/75 correct, 0 wrong object, 2 coordinate errors, 0 false. Task H showed a synthetic-trained fusion
fails on real (LOSO 2/63) because real holes look different. A model can only beat the rule by learning from REAL shots.

## Task: an automatic, safe retraining stage
1. Add a `model` stage to automation/nightly_real.py (after `real`): build the REAL candidate dataset with the shared
   feature path (task H) from every session loss_taxonomy discovers (labels: exact XY within 2 camera px when truth XY
   exists; object-only labels never become coordinate labels; UNKNOWN never a miss).
2. Train the fusion (logistic first; the existing NumPy MLP as a second arm if cheap) with REAL leave-one-session-out
   as the ONLY evaluation; synthetic data may be added as a down-weighted prior (report both with/without).
   Calibrate the operating point inside each training fold only (no peeking at the held-out session).
3. Compare per held-out session with the live rule on identical shots: correct / wrong object / coordinate error / false.
4. Write the model + full report into the night directory and into a SHADOW registry
   (/data/skjutbana/models/real_fusion/<date>/), recording sample counts, session list, hashes.
   Mark `recommend_live=true` ONLY if: >= 200 labelled real hits from >= 8 sessions, LOSO correct > rule correct,
   wrong = false = coordinate errors = 0 for the model on every fold, and no fold worse than the rule by > 1 shot.
   Never switch anything live; LATEST.md shows the verdict line for Jimmy.
5. Selftests for the stage (synthetic tiny datasets: gate logic, fold isolation, no leakage, registry writing).
6. Run it once now on the current data (expect recommend_live=false; say why) and give a short Swedish summary for Jimmy.
