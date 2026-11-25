# Codex tasks 2026-11-25 (from Claude; self-contained – you have no memory of earlier sessions)

Repo: /home/jw/skjutbana/skjutbana, branch `dev` (the ONLY working branch; commit locally, never push – Jimmy pushes).
Read first: CURRENT_STATE.md (top), CLAUDE_HANDOFF_2026-11-25.md, docs/COLOR_GUIDE.md,
/data/skjutbana/evaluation_runs/can_real_20261122/README.md (real-shot results), /data/skjutbana/evaluation_runs/hole_lab_20261122/README.md.
Rules: never stage content/ai/settings.json, generated packs/traces or evaluation artifacts; never delete data under /data;
camera/projector only when Jimmy says it is free (one process owns the camera); no rapid flash series (epilepsy); run
relevant selftests; measurements before claims; Swedish summary for Jimmy.

## Task A (highest value): make nightly learn/evaluate on what decides real shots – the OBJECT dense path
Finding (Claude, commit 2667892): nightly trains/evaluates the GENERIC candidate pipeline (bench replay
--export-candidates). On 28 real air-rifle shots with board-verified camera XY (ground_truth.jsonl in
source_sessions 20261122T135436Z_7c511b31, 20261122T151030Z_e3f0e267, 20261122T161620Z_4b470454; exports in
/data/skjutbana/nightly/dataset/physical/*_cd015) it has NO candidate within 8 px of any real hole (nearest 12-75 px;
it measures before the hole is visible). The live OBJECT dense path (src/engine/camera/object_physical_query.py dense
branch, offline replay automation/can_dense_offline.py, peak model src/engine/camera/dense_peak_model.py + v6 model
/data/skjutbana/evaluation_runs/can_peak_model_20261121/v6aug/model.json) found 26/28 within 2 px with 0 wrong.
Replays of real sessions must use the live audio cooldown SKJUTBANA_AUDIO_COOLDOWN_S=0.15 (every shot has a 65-97 ms
follower peak).
Do: add a nightly stage that replays registered REAL sessions through the dense OBJECT path (can_dense_offline-style,
frozen regions from the game log) and reports per-session correct/wrong/false/uncertain vs ground_truth.jsonl + object
truth; feed the dense peak-model training (automation/can_peak_dataset.py / can_peak_model.py) with real-shot candidates
as a separate, never-in-test split; keep the synthetic holdout as is.  automation/board_shot_check.py writes
ground_truth.jsonl for new rounds.  0 wrong / 0 false is the hard constraint; report, never auto-promote.

## Task B: engine logs presented frames -> render-change mask for animated games
Hole lab (README item 7): knowing which projector pixels changed between PRE and POST (render-change mask, mapped to
camera via a projector->camera map) cut false blobs ~4x on moving content (759 -> 198); camera noise in dark areas is
the remaining limit.  Do: opt-in engine logging of presented frames (or per-frame dirty rects) with presentation time,
and an opt-in mask in the dense/object path that ignores pixels whose projected content changed during the shot window.
Projector->camera mapping: the lab fitted a cubic camera->projector polynomial on a 192-dot grid (0.42 px median,
/data/skjutbana/evaluation_runs/hole_lab_20261122/cam_to_proj_poly3.npy); the game viewport origin on the projector
is ~(232,112), not viewport_rect (20,10) – verify against the live window placement.  Default off; selftests.

## Not for you now
Colour changes in games other than PANG/Can Shootout need Jimmy's approval (docs/COLOR_GUIDE.md shows most games are
dark where shots land).  Physical validation (PANG highlight, mic gain -6 dB test) needs Jimmy shooting.
