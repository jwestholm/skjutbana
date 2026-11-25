# Codex task C, 2026-11-25 (from Claude; self-contained, you have no memory of earlier sessions)

Repo: /home/jw/skjutbana/skjutbana, branch `dev` (the only working branch). Commit locally if you can; otherwise
leave the changes in the working tree and Claude commits them. Never push. Read first:
- AGENTS.md
- the top of CURRENT_STATE.md
- docs/COLORSAFE.md
- src/engine/test_shots.py
- /data/skjutbana/evaluation_runs/playtest_20261125/README.md
- /data/skjutbana/evaluation_runs/miss_analysis_20261125/README.md

Rules:
- Do NOT use the camera, the projector or a running app. Claude owns them for this hour; the work is offline only.
- Never delete data under /data, and never stage content/ai/settings.json or evaluation artifacts.
- New detector behaviour must be opt-in (env), with the default unchanged.
- 0 wrong and 0 false awards is the hard constraint. Report measurements; never claim more than they show.
- Write a short summary in Swedish for Jimmy at the end.

## Finding (Claude, today)
There is a new engine tool, `test_shots`. It draws a persistent dark dot ("hole") on the projector at a known game
point and injects one synthetic audio peak 0.085 s later. That timing was measured with a recorded camera: the dot
then appears in camera frames like a real hole, about 55 ms after the peak, and every PRE frame is clean.

Results from the normal menu (`python3 main.py`, 6–8 test shots per game):
- Games that use the dense OBJECT path work. PANG (light_targets) puts all shots within 0.7–2.7 px.
- Games without hit regions use the old generic camera pipeline (logs: `[SHOT #n] DETECT ...`, `HIT ... e2e≈100 ms`,
  `post_frames=1`). These are pop_the_balloon, shootdontshoot, range_target_game and physical_capture_target. They
  deliver hits 30–700 px away from the dot. The pipeline decides on a single POST frame about 50–150 ms after the
  peak, often before the hole is visible. On animated content it picks up moving content instead.
- The can game from the menu runs without `SKJUTBANA_OBJECT_DENSE=1`, so it uses the older OBJECT path. Result:
  `processing_deadline_exceeded` and one false award 183 px from a miss.

## Task
Design and implement an opt-in, default-off "dense SHOT/HIT path" for games with no hit regions (or the whole
viewport as one region). It should:
- reuse the H15/dense machinery (`src/engine/shot_dense_h15.py` dense_top, `src/engine/camera/object_physical_query.py`
  dense branch);
- use exact recorded PRE frames (at least 80 ms before the peak) and POST frames from +350 ms;
- optionally use the presented-frame render-change mask (docs/RENDER_CHANGE_MASK.md) for animated games;
- deliver one HitEvent per shot, or none when uncertain.

Evaluate it offline on Claude's lab recordings (window-mode source sessions):
- /tmp/claude-1000/-home-jw-skjutbana-skjutbana/f898261c-b5ff-40a2-83e5-e20ba899e25b/scratchpad/lab/sessions/<config>/<session>/
- truth: `[TEST-SHOT-RESULT]` lines in .../scratchpad/lab/app_<config>.log (game_xy, drawn, peak_ts) and
  .../scratchpad/lab/results_<config>.jsonl

The game viewport origin and calibration are in each session.json (content/settings.json snapshot).

Report per game and per config:
- correct (≤ 6 game px)
- far
- uncertain
- false (a "random"-mode shot may land on content; there is no miss truth for legacy games, so count by distance only)

Add selftests. Keep the default unchanged.
