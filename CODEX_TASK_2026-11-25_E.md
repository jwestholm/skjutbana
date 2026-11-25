# Codex task E, 2026-11-25 evening (from Claude; self-contained)

Repo: /home/jw/skjutbana/skjutbana, branch `claude/hitdetect-push-20261125` (Jimmy asked for a new branch to push
hit detection hard tonight). Read AGENTS.md, docs/HIT_DETECTION_FOCUS_2026-11-25.md (today's research consensus),
/data/skjutbana/evaluation_runs/miss_analysis_20261125/README.md, docs/NIGHTLY_DENSE_REAL.md,
/data/skjutbana/evaluation_runs/can_real_20261122/README.md.

Rules: offline only (Claude owns camera/projector/app). Never delete data under /data; never stage
content/ai/settings.json or evaluation artifacts. Detector changes must be opt-in (env), default unchanged.
0 wrong / 0 false awards is the hard constraint. No "cheating": no use of truth or game layout knowledge
inside the detector; real detection only. Do NOT commit; leave changes in the working tree, Claude commits.
Claude is concurrently editing these files — do not touch them: src/engine/board_audit.py, src/engine/app.py,
src/engine/display_floor.py, src/engine/test_shots.py, content/games/snowmen_charter_game.py.
Write new evaluation output to a NEW dir /data/skjutbana/evaluation_runs/loss_taxonomy_20261125_NN.

## Task
Use every recorded REAL-shot source session with board truth you can find (dense_real registry in
/data/skjutbana/nightly/dataset_manifest.json; can_real_20261121/22 sessions and truth_*.jsonl where camera data
exists — note packed camera.bin.zc sessions; reuse existing readers in automation/bench).

1. **Loss taxonomy.** For each on-target truth hit that the live/offline rule did not award correctly, classify:
   (a) invisible: no measurable POST-PRE darkening at the truth XY (give the numbers: core, matched-filter score,
       local noise), (b) visible but not proposed (not in the dense top-k), (c) proposed but rejected (which gate:
       MIN_CORE, isolation, bipolar, rank/separation, shape), (d) mapping/shape boundary, (e) timing/audio/delivery.
   Also measure for every truth hole (hit or not) the signal vs time: residual at the truth XY for every camera
   frame from peak-0.4 s to the end of the recording (does +350 ms suffice? does later POST help?).
   Save hole crops (PRE median, POST median, diff) as a contact sheet per session.
2. **Paired replay of the complete acceptance rule at MIN_CORE 0.15 vs 0.10** on all those real sessions
   (including true-miss shots and every non-shot audio event if available): list each newly accepted
   coordinate with its distance to the nearest truth hole and whether it is a new hole.
3. **Slit-compatible evidence (opt-in env only, e.g. SKJUTBANA_OBJECT_DENSE_SLIT=1).** Only if (1) shows
   visible-but-unproposed/rejected elongated holes: add an oriented/elongated matched-filter term to the dense
   evidence (reuse src/engine/shot_dense_h15.py / object_physical_query dense branch), evaluate it paired on the
   same real sessions AND on the existing synthetic VAL/TEST candidate sets (miss_analysis scripts show how),
   report correct/wrong/false. Kill it if any wrong/false appears.
4. Selftests for any new code. Short README in the eval dir + a short Swedish summary for Jimmy at the end of
   your answer. Report measurements; never claim more than they show.
