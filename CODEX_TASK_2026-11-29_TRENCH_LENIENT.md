# Codex task: Skyttegraven "lenient hit" for hole-in-hole / folding tape (offline, opt-in)
Rules: AGENTS.md; no commit; don't touch content/ai/settings.json; measure with automation/trench_hole_replay.py.
Jimmy 2026-11-29: be kinder when a shot makes hole-in-hole or folds tape: if a CHANGE happened inside the figure
(enemy hit parts of the frozen shot frame, see `targets` in content/games/infinite_trench_holes.py), count it as a
hit even when no new hole-like dot passes the thresholds. Board centre is worn and taped.
Risk to measure: the enemy stands elsewhere in the reference than in the shot frame, so its own silhouette makes
q-novelty inside the figure on every shot. A lenient rule must NOT fire on shots without a physical change there.
Data: real sessions 20261129T145746Z_c1b8d6a0 (real1.log), 20261129T163322Z_8e251d93 (real2.log) in
/data/skjutbana/evaluation_runs/trench_real_20261129/ + scratchpad copies (real2/real3 logs are in
/tmp/claude-1000/-home-jw-skjutbana-skjutbana/5533fe61-371b-44b9-85f9-9363e3f35eac/scratchpad/real2.log, real3.log);
3D shot logs with enemy parts: /data/skjutbana/skyttegrav_shots.jsonl. Jimmy's info: real2 first two shots were a
red-dot rifle that hits ~80 px HIGH (holes at game (376,138),(240,159) = real misses); later shots open sights,
1 TRÄFF found at (412,244); two later shots likely hits on the figure scored 13-17 (enemy at (286,253..313) and
(261,251..315)). Synthetic sessions app16/17/18 + far-shot runs are negatives for "no change in figure".
Design idea to test (one at a time): change measured in a way insensitive to the enemy moving, e.g. compare only
pixels that are paper in BOTH frozen frames, or require a compact change, or use the reference scan.
Deliver opt-in flag (default OFF) + /tmp/trench_lenient_20261129/NOTES.md with per-shot before/after on all sessions,
false-fire count on negatives. py_compile + automation.trench_polish_selftest green.

## Addendum (Jimmy, while running): ambiguity rule
If there are 2-3 suspected holes/changes INSIDE the figure and one OUTSIDE (the outside one not certain), be kind:
count it as a hit. I.e. when candidates disagree, prefer inside-figure evidence unless the outside candidate is
clearly stronger/certain. Measure how often this flips verdicts and that it adds no hits on negative shots.

## Addendum 2 (Jimmy): verify against recordings — physical change, not the figure moving
A lenient hit must be backed by a PHYSICAL change on the paper (hole, hole-in-hole, folding tape), never by the
figure moving (an arm, the body shifting) between the reference and the shot frame. Check every lenient candidate
visually in the recordings (save crops: pre / lit / reference at the candidate). Two discriminators to evaluate:
1. Render-change mask: the 3D game knows both frozen pictures (reference and shot). Pixels where the RENDER changed
   between them (figure moved) cannot be evidence; only pixels whose rendered picture is the same may count. This
   needs the bridge to export the frozen pictures or a changed-pixel mask (small extension of the shot log / a file
   per shot) - propose the smallest way.
2. Persistence: a physical change is still there in the NEXT flash/reference at the same camera XY; figure motion
   is not. Usable offline as truth, live only delayed.
Report per lenient candidate: physical or render-motion, with crops.
