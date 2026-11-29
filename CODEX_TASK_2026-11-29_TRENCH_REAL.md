# Codex task 2026-11-29 evening: Skyttegraven REAL-shot recall (offline only)
Rules: AGENTS.md (no commit/push, don't touch content/ai/settings.json, new eval dirs, measure, one hypothesis at a time).
Baseline: dev HEAD. Previous task/notes: CODEX_TASK_2026-11-29_TRENCH.md, /data/skjutbana/evaluation_runs/trench_polish_20261129/.

First real airgun session: /data/skjutbana/source_sessions/20261129T145746Z_c1b8d6a0, app log + probe + notes in
/data/skjutbana/evaluation_runs/trench_real_20261129/ (real1.log has every [SKYTTEGRAV-DETECT] incl. reference
flashes; shots.jsonl has 3D shot/VERDICT lines). Live: 5/~12 HOLE, 7 NO_HOLE; real holes score ~11-15 vs MIN_SCORE 20.
No board photo yet.

1. Build a truth proxy from the recording itself: compare lit composites of reference flashes / later flashes (same
   frozen-flash method) to list every new physical hole and the flash in which it first appears; report confidence.
   Inspect images yourself; save crops.
2. With automation/trench_hole_replay.py (extend if needed) measure per-shot recall/wrong on this real session AND
   keep the synthetic sessions (app16/17/18, 0 wrong) as guard. Find why real holes score low (size, contrast,
   neighbouring old holes, NMS 14 px, q normalisation, lit-window frames) and propose the smallest change that
   raises real recall without new wrong emissions on any session. Do not tune on one shot.
3. Write results to /tmp/trench_real_recall_20261129/NOTES.md (we copy to /data). Code changes uncommitted, py_compile +
   automation.trench_polish_selftest green. Note what needs a projector/real-shot check (projector is on; you cannot
   use camera/TCP from the sandbox).
