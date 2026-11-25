# Board audits and offline truth

Record a real round with `SKJUTBANA_SOURCE_RECORD=1` and
`SKJUTBANA_SOURCE_RECORD_WINDOW=1`. Source recording retains raw camera MJPG,
full audio and receipt metadata; between shot windows only heartbeat images
remain. Preserve the session and the application's log.

`src/engine/board_audit.py` provides `boardAudit` / `boardAuditResult` automation
commands. Request a `before` audit, play the round, then request `after` during
an explicit pause. `SKJUTBANA_BOARD_AUDIT=1` enables supported game boundary
requests. The audit refuses requests near an active shot, displays neutral white,
waits for settling and takes a green-channel median. Its directory under
`/data/skjutbana/board_audits/<day>/<time>_<label>/` contains `board_g.png`,
`audit.json`, new-hole camera XY and engine records. A first audit is a baseline,
not proof that its existing holes were created in the next round. Audit spatial
engine matching is diagnostic; it is not temporal assignment.

Run from the repository root, offline:

```bash
python3 automation/audit_truth.py SESSION_DIR AFTER_AUDIT_DIR --shot-log ROUND.log
# optional: --out /data/skjutbana/evaluation_runs/NEW_RUN/truth.jsonl
python3 -m automation.audit_truth_selftest
```

The default is the NEW file `SESSION_DIR/ground_truth_audit.jsonl`. All output
names must be unused. No source pixels, existing truth, audit, detector settings
or engine decisions are modified. The previous audit's saved frame timestamps
bound the round; missing previous metadata is an error. Frames from the first settled final-audit timestamp onward are excluded.
Audits written since 2026-11-25 17:15 also store white_start_ts (projector white requested). For older audits, earlier
white-transition frames can still cause abstention and require review. A baseline audit is refused.

The tool uses scanner peak IDs/timestamps from the saved OBJECT-HIT log or audit
records (also `shots.jsonl` / peak-bearing `events.jsonl` when available). It
ignores their proposed hit coordinates and awards. Without scanner records,
recorded PCM blocks supply threshold opportunities with local `audio_N` IDs,
a 0.28 full-scale threshold (override via audit `audio_peak_threshold`) and
150 ms cooldown. These are audio opportunities, not independently verified gunshots;
provide scanner logs for original numeric shot IDs and dense_real compatibility.

For every supplied NEW hole, the tool follows a radius-3 disc against a radius
7–10 annulus in recorded transformed green-channel pixels. It scans chronological
three-PRE / three-POST changes and requires persistent positive darkening above
0.025 and six times PRE median absolute deviation. Assignment requires one peak
in the onset interval and no comparable separate transition. The interval retains
recording gaps plus a declared 200 ms receipt uncertainty allowance. Acceptance also requires three causal reference frames received at least 80 ms
before the peak, with their timestamps and depth values retained. Persistence
cannot cross another peak. Thresholds and that allowance are measurement
heuristics, not calibrated physical confidence or exposure timing. No frames
from a later shot establish the assigned shot's persistence.

Only unambiguous one-hole/one-shot labels enter truth JSONL, using the existing
`wall_ts`, `camera_x`, `camera_y`, `shot_id`, `source` contract plus assignment,
confidence and onset evidence. Point dense_real/loss_taxonomy's truth input at
this file explicitly; existing labels are never replaced. Confidence is a
qualitative evidence label, not a probability. The `.review.json` sidecar keeps
EVERY hole, candidates, gaps, weak signals, unpaired holes and the summary.
The `.shots.jsonl` sidecar lists every recorded shot/opportunity as `assigned`,
`needs_review` or `no_new_hole`. A `no_new_hole` can be a re-hit, an off-board
impact, invisible damage or non-shot audio; it never means a verified miss.

Board audit hole finding itself needs operator review, especially on paper
movement, faint slits, repairs and lighting changes. Fixed XY assumes unchanged
camera/board geometry. Short persistence cannot prove permanent physical damage;
projected changes can imitate darkening. Ambiguity remains review material.
Offline board XY may come from the final audit; temporal evidence uses recorded
frames, without future-shot persistence or detector-coordinate matching. This
is offline labelling, not live-path-equivalent replay or new physical validation.

The Task F reproducibility run is
`/data/skjutbana/evaluation_runs/audit_truth_20261125_03/`: a simulated audit
containing only the ten board-verified PANG hole XYs, with original IDs/times
withheld from the assignment algorithm. See that run's README for agreement and
limitations; this is a small existing-session check, not a detector accuracy claim.

## Live end-to-end check (Claude, 2026-11-25 17:15)

`start_real_session.sh` session `20261125T154319Z_abe059e6` (window recording), Snögubbar 1 player, 10 projected
test shots with known truth, automatic audits `164345_round_start` / `164434_round_end`:
`audit_truth.py` assigned 9 holes, **9/9 to the correct shot** (0.03-1.82 game px from the drawn dot), and sent the
tenth to review (`hole_without_shot`) instead of guessing. Output:
`/data/skjutbana/evaluation_runs/audit_truth_live_20261125_01/`. Projected dots, not paper holes: this validates the
workflow, not physical hole visibility. audit.json now also stores `white_start_ts`.
