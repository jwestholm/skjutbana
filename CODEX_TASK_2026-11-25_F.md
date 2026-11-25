# Codex task F, 2026-11-25 evening (from Claude; self-contained)

Repo /home/jw/skjutbana/skjutbana, branch `claude/hitdetect-push-20261125`. Read AGENTS.md,
docs/HIT_DETECTION_FOCUS_2026-11-25.md, src/engine/board_audit.py (new, Claude), automation/board_audit_selftest.py,
src/engine/source_recording.py, automation/bench/dense_real.py, automation/loss_taxonomy.py (your Task E),
/data/skjutbana/evaluation_runs/loss_taxonomy_20261125_03/README.md.

Rules: offline only (Claude owns camera/projector/app). Never delete or overwrite data under /data; never write into an
existing source session except NEW files with a new name; never stage content/ai/settings.json or evaluation artifacts.
No detector behaviour change. Do NOT commit; leave changes in the working tree. Do not edit: src/engine/board_audit.py,
src/engine/app.py, src/engine/shot_async_v2224.py, content/games/snowmen_charter_game.py, src/engine/startup_calibration.py
(Claude is editing them). Real detection only: truth must come from the board/camera, never from detector output alone.

## Goal: self-labelling real sessions
A real session = source recording (SKJUTBANA_SOURCE_RECORD=1 + SKJUTBANA_SOURCE_RECORD_WINDOW=1, camera MJPG + audio +
events) plus board audits (white board photo before/after a round; `/data/skjutbana/board_audits/<day>/<time>_<label>/`
with board_g.png + audit.json listing NEW holes since the previous audit, each with camera_xy, and the engine records).

Write `automation/audit_truth.py SESSION_DIR AUDIT_DIR [--out FILE]` that produces a ground-truth JSONL in the format the
existing tools read (see ground_truth.jsonl in /data/skjutbana/source_sessions/20261122T161620Z_4b470454: wall_ts,
camera_x, camera_y, shot_id, source) plus extra fields (assignment method, confidence, needs_review, onset evidence).
Default output: SESSION_DIR/ground_truth_audit.jsonl (new name; refuse to overwrite).

Assign each new audit hole to ONE shot (audio peak / scanner shot id in the session) by **temporal onset**: in the recorded
camera frames, measure darkening at the hole XY (small disc vs annulus, same kind of measure as H15 core) frame by frame and
find the peak after which the darkening appears and persists. Use only causal frames; handle gaps of the shot-window
recording (heartbeat frames between windows). If onset is ambiguous (two peaks within the gap, no recorded frames, signal
too weak) mark needs_review and give the candidates. Holes that appear without any shot = flag. Shots without a new hole =
list as "no_new_hole" (re-hit or miss off-board or not visible) — never invent a miss.
Also emit per-shot rows for shots whose hole is assigned so dense_real/loss_taxonomy can consume them, and a short summary.

Test it: (1) selftests with synthetic frames; (2) on the existing real session 20261122T161620Z_4b470454 (PANG round with
board-verified truth): simulate an "audit" from its existing ground_truth.jsonl hole XYs and check that onset assignment
reproduces the known shot ids; report agreement. Note whether that session is a full or a window recording.
Write a short README section in docs/BOARD_AUDIT.md (create; describe board_audit + audit_truth workflow, limits) and a
short Swedish summary for Jimmy at the end of your answer.
