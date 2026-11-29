# Codex task 2026-11-29: Skyttegraven live hole detection — polish before tonight's REAL shots

Read AGENTS.md rules first (no commit/push, never touch content/ai/settings.json, new eval dirs, measure don't guess).
Committed baseline: `cf7523c` on `dev`. Plan/status: TODO.md section "Skyttegraven: automatisk träffdetektering".

## How it works now
- `content/games/infinite_trench_game.py` (Skjutbana adapter, main process): audio peak -> `SHOT t` to the 3D process
  (stdin), queues a detection; ~1.2 s later `FlashHoleFinder.find()` (in `content/games/infinite_trench_holes.py`)
  reads camera ring frames (PRE -0.25..-0.03 s, lit 0.15..1.10 s, `read_complete_monotonic`), finds the new hole and
  sends `DETECT x y score t` / `DETECT NONE ...`. A reference flash (`REFLASH`) at game start (retried until lit) gives
  `q_ref`; each shot's q becomes the next reference. NO_FLASH result -> new reference request.
- `assets/games/infinite_trench/3d/skjutbana_bridge.py` (3D process): freeze with 0.28 s rewind, muzzle flash
  (`hud_overlay.py`), `_step_verdict` resolves DETECT xy against the frozen shot frame (`_frozen_lookup`), logs
  `VERDICT` json to the shot log. MARKERA (game paused) waits for DETECT (timeout 2.5 s after the hold).
- Detector: q=(lit-pre)/(Lfull-pre); dip = min(local q dot, novelty vs q_ref); filters lit_dip>=12, pre_bright<=8.

## Evidence (synthetic projected holes = known truth)
/data/skjutbana/evaluation_runs/trench_live_20261129/: app16/17/18.log (`[SKYTTEGRAV-DETECT] {...}` with
`test_hole` truth, status, candidates), shots.jsonl (3D shot log: freeze/flash timeline, frozen enemy screen
silhouettes `enemies`, `VERDICT` lines), bridge_last.log, parts_intent.json (aimed body part per shot of last run).
Source recordings (camera, `SourceSessionReader` in src/engine/source_recording.py, frames carry
`acquisition.read_complete_monotonic`): app16 -> /data/skjutbana/source_sessions/20261129T140230Z_1be9e6b3,
app17 -> 20261129T140447Z_9dc3a7a2, app18 -> 20261129T140911Z_1dacd8a3 (last part-aimed run: 6/10 found, 1 wrong).
Earlier offline study: /data/skjutbana/evaluation_runs/trench_flash_20261129/ (offline_flash.py).

## Fix, in this order (one at a time, measure each with an offline replay)
1. NO_HOLE after a kill / scene change (app18 last run: 4 NO_HOLE after a TRÄFF). Find why from the recording
   (reference too different? q_ref replaced by a bad flash? hole hidden by the corpse?) and fix.
2. Old unlit holes after a restart (R) / death screen look new (app18 first shot after R: err 235 px).
   Take a reference flash right after the game becomes shootable again, or otherwise prevent it.
3. Head/leg BOM although the hole was found within 0.8 px (app18). Check whether the frozen shot frame (rewind
   0.28 s) matches where the hole was aimed, i.e. enemy motion during the rewind, or `_frozen_lookup`/occlusion.
   Report numbers; change REWIND_S only with evidence (the frozen picture must still equal camera PRE).
4. ~1 s extra wait after the freeze before the verdict. Propose/implement the smallest safe improvement.
Build an offline replay (script under automation/ or the eval dir) that runs FlashHoleFinder on the recordings with
the logged shot times + truths and reproduces the live numbers before changing behaviour; report before/after.
Do not loosen thresholds without the replay. Keep changes minimal; no new architecture.

## Deliver
- Code changes (uncommitted) + `/data/skjutbana/evaluation_runs/trench_polish_20261129/NOTES.md` with before/after
  numbers per fix, and anything that needs a live projector test (Claude/Jimmy will run it).
- Run `python3 -m py_compile` on changed files. You cannot open the camera/projector or the app TCP API.
