# Codex task H (prepared 2026-11-25 night by Claude, for 2026-11-26)

Repo /home/jw/skjutbana/skjutbana, branch `claude/hitdetect-push-20261125`. Read AGENTS.md,
docs/HITDETECT_PUSH_2026-11-25.md, /data/skjutbana/evaluation_runs/evidence_fusion_20261125_01/ (fusion.py + this note).
Offline only unless Claude/Jimmy says otherwise. Do not commit; never delete data.

## Finding (Claude)
29 candidate evidences exist (s, core, bipolar, rank, ratio_next, radial profile prof0..8 and z, pre/post temporal
std, consist, edge, local_level, is_bright). On synthetic DEV the radial profile is the strongest single evidence
(prof2 AUC 0.990, prof1 0.989; core 0.965, s 0.940). A logistic fusion trained on DEV, operating point chosen on VAL
for 0 wrong/false: VAL 706/822 vs rule 596, TEST 183/206 vs 180, real Can 13/17 vs 12 - but the 26 board-verified
PANG/Ljusjakten shots (dense_real real_train) collapse to 1/26 (rule 25/26).
Cause: the evidences are computed differently in the two extractions. Positives' medians: s 14 vs 27, post_tstd 1.7
vs 0.42, edge 6.8 vs 0.26, local_level 93 vs 162, consist -20 vs -39 (DEV v6aug vs dense_real real_train).

## Task
1. Inventory every place candidate evidences are computed (live ObjectPhysicalQuery dense branch, automation/bench
   dense_real, can_peak_dataset / v6aug extraction, loss_taxonomy). Make ONE shared feature function used by all,
   with identical PRE/POST frame selection, crop, normalisation and units. Prove parity: live-code features ==
   offline features for the same recorded shot (tests).
2. Re-extract DEV/VAL/TEST (synthetic) and the real sets with that function into a NEW evaluation dir.
3. Re-run evidence inventory (per-feature AUC) and refine individual evidences where cheap (e.g. radial profile with
   sub-pixel centre, multi-POST median), each kept only if it improves real AND synthetic with 0 wrong/false.
4. Re-fit the fusion (logistic first; keep the model SHADOW). Evaluate with session-level splits; real sessions must
   be in evaluation (leave-one-session-out), never tuned on alone. Report correct/wrong/false per set.
Swedish summary for Jimmy at the end.
