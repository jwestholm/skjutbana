# Projector burst frontier and matched shadow cost — 2026-12-04

## Scope and safeguards

Live-path measurements with the projector and camera, using generated projected marks only. These marks are not physical bullet holes. No detector thresholds, game score rules, training labels, or production settings were changed. Each run has its own output under:

`/data/skjutbana/evaluation_runs/projector_burst_frontier_20261204/`

The diagnostic candidate was frozen for all replays (`min_s=19`, `min_core=0.03`; remaining gates unchanged). Exact recorded camera frames reproduced the burst baseline and all replayed candidate points were checked against generated-dot coordinates. No detector claim here is physical CO2 accuracy.

## Contrast and spatial coverage

A fixed-position contrast/cadence matrix used 18 groups of three dots, plus one two-dot and one five-dot group. At the same screen location, the frozen candidate recovered 43/43 marks at darkening >=0.20 in that matrix. It found none at 0.12, and only 4/9 and 3/9 at 0.16 for A35/A35B. Audio-only and old-mark-only controls produced no candidates.

Spatial tests used eight screen positions at darkening 0.20, then repeated the full randomized position set, and finally repeated once at 0.30:

| Live pass | Projected marks | A35 exact union (baseline + candidate) | Wrong/off-target | Controls with proposal |
|---|---:|---:|---:|---:|
| 0.20 spatial pass 1 | 24 | 15 | 0 | 0/7 |
| 0.20 spatial pass 2 | 48 | 25 | 0 | 0/9 |
| 0.30 spatial pass | 24 | 22 | 0 | 0/7 |
| 0.40 spatial pass (corrected) | 24 | 23 | 0 | 0/7 |

Position-level response varied substantially at 0.20, including positions with no proposal in one or both repeats. At 0.30 coverage improved to 22/24; at 0.40 the corrected pass reached 23/24. The fixed-point contrast result still does not generalize perfectly to all screen positions. One initial 0.40 acquisition (`spatial_x04/live_x04`) mistakenly placed all three marks at the same coordinate; it is retained for audit but invalid and excluded. The corrected pass uses three distinct marks 16 pixels apart. Baseline replay matched exactly in all groups, and mapped points were within 2.16 game pixels (typically about 1 pixel in later passes).

Replay scripts, detailed gate rejection counts, and contact sheets are alongside the raw runs (`replay_*.py`, `replay_*.json`, `contact_sheet.png`, `contact_diff_x8.png`). The corrected .40 run and plan are under `spatial_x04_v2/`.

## Shadow on/off performance check

Ran four fresh calibrated `range_target_game` instances in ABBA order (shadow on, off, off, on), each with an 8-second quiet period, the same three projected test shots at 0.30-second spacing, a three-peak audio-only control, and quiet post-periods. Geometry preflight was 20/20 each time; maximum mapping error was 0.325–0.369 game pixels. The two shadow-on runs each published the three projected marks and none for the audio-only group; shadow-off runs emitted no burst records, as configured.

Camera statistics stayed between 24.8 and 25.0 fps. During the positive burst windows, maximum camera gaps were 85.6–90.3 ms. Source recording reported zero dropped camera or audio frames in every run. Sampled resident memory peaked around 7.85–8.01 GiB in both modes; this short run does not establish a memory difference.

The stall probe recorded roughly 5–7 events >=100 ms per run. Each process had two startup `pre_step` stalls of about 7.6–9.0 seconds during auto-calibration, followed by a 1.9–2.2-second `sp_hit_scanner_update` event in both modes. The long scanner event's samples show the main thread ingesting/converting camera frames (`detector_gray`); this is consistent with catch-up after startup, but the experiment does not prove that causal chain. Additional 0.19–0.84-second scanner events also appeared in both modes. Because the stall pattern and camera rate were similar on/off, this test found no evidence that the burst shadow caused the stalls. It also does not certify normal-play latency under a physical firing session.

Per-run logs are `co2_evidence_followup_20261204/perf_abba_*` (including `stall.jsonl`, `intervals.json`, `rss.json`, `app.log`); all four apps exited cleanly.

## Follow-up

- Investigate startup calibration blocking the main loop and the subsequent camera-frame backlog separately, with phase-aware logging and a warmed-up steady-state capture.
- Repeat spatial tests at several controlled dot contrasts and include fresh physical holes before considering any gate change.
- Burst results remain SHADOW-only and are not connected to scoring; the per-game all-shots/stop-after-target-hit policy remains a design requirement, not an implementation.
