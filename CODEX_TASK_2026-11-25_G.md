# Codex task G, 2026-11-25 evening (from Claude; self-contained)

Repo /home/jw/skjutbana/skjutbana, branch `claude/hitdetect-push-20261125`. Read AGENTS.md, docs/RENDER_CHANGE_MASK.md,
docs/HITDETECT_PUSH_2026-11-25.md, src/engine/lens_model.py (new optional screen_residual_poly; map_camera_points),
src/engine/calibration_refine.py, and the render-mask implementation (automation/physical_render_history.py
start_mask_history and the dense OBJECT consumer in src/engine/camera/object_physical_query.py).

Rules: offline only (Claude owns camera/projector/app). Do NOT commit; leave changes in the working tree. Never delete
data; never stage content/ai/settings.json or evaluation artifacts. Default behaviour unchanged unless stated.
Do not edit src/engine/board_audit.py, src/engine/startup_calibration.py, src/engine/shot_dense_hit.py,
content/games/* (Claude is editing). Real detection only.

## Why
The render-change mask (SKJUTBANA_OBJECT_RENDER_MASK=1) needs a camera->projector-client mapping. Today it requires a
hand-verified config with the 11-22 lab cubic polynomial + SDL placement, so it was never usable live. Since tonight the
live calibration itself maps raw camera px -> pygame CLIENT px with measured error median 0.23 / max 0.7 px
(lens model + residual polynomial, dot-grid fit; see docs/HITDETECT_PUSH_2026-11-25.md). Animated games (balloons,
moving targets) abstain or need masking.

## Task
1. Add a mapping source "live_calibration" for the mask: when `SKJUTBANA_RENDER_MASK_CONFIG=live` (or a config with
   `"mapping": "live_calibration"`), sample camera pixel centres -> client px through the CURRENT calibration
   (hit_input's lens-aware mapper: lens_model.map_camera_points on the parsed calibration; plain homography if no lens).
   Freeze the mapping (hash it) per query like the existing code; recompute only when the calibration changes.
   Placement checks: the calibration's setup_at_calibration window (client size, SDL position, display index) must match
   the live SDL window; mismatch -> UNCERTAIN/render_mask_unavailable as today. No lab polynomial needed in this mode.
2. Keep the existing polynomial mode working unchanged.
3. Selftests (synthetic calibration with lens+poly; mapping parity with lens_model; placement mismatch fails closed;
   cost bound). Reuse automation/render_change_mask_selftest.py patterns.
4. Short doc update in docs/RENDER_CHANGE_MASK.md and a Swedish summary for Jimmy at the end of your answer. Report what
   you measured; no accuracy claims.
