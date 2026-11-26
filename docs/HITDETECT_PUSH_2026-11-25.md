# Hit-detection push — branch `claude/hitdetect-push-20261125` (2026-11-25 evening)

Goal from Jimmy: push real detection (no cheating) as far as possible; research focus with the other AI agents first
(docs/HIT_DETECTION_FOCUS_2026-11-25.md). Everything below is measured; "projected" = projected test dots on the
real board/camera (geometry and pipeline, not paper-hole physics).

## Commits (newest last)
| Commit | What | Evidence |
|---|---|---|
| 4da68ad (dev) | Research round: Codex, agy, Grok, Claude agree on priorities | docs/HIT_DETECTION_FOCUS_2026-11-25.md |
| 6286605 | Rejected calibration no longer crashes (event drain) | forced rejection 8/8 crash -> 0/3 |
| 43eb172 | Codex E: real-shot loss taxonomy, paired MIN_CORE replay | loss_taxonomy_20261125_03 |
| fd7d9b6 | Board audit (white board photo -> new holes vs engine decisions), F9, start_real_session.sh | live 10/10 holes, 8/8 awards confirmed |
| 0dbd773 | 17 selftest regressions from the can dense opt-in fixed | query 43/43, readiness 43/43 |
| 885bdd6 | Dense OBJECT MIN_CORE 0.15 -> 0.10 | offline +48 VAL, +4 TEST, +3 real, 0 wrong/false |
| 9cbdb49 | Startup segfault ROOT CAUSE: pygame temporary Window wrapper (dangling pg_window pointer) | old crash path 0/3 (was 8/8) |
| dbf553a | Calibration: robust ArUco + dense dot-grid refinement | mapping error max 9.58 -> 0.59-0.71 game px (held-out, live) |
| 5c46360 | Codex F: audit holes -> shot ids by recorded onset | PANG 10/10; live recording 9/9 + 1 review |
| 0528873 | Precision flash abstains instead of releasing unverified generic hits | flash selftests 21/21 |
| 2c944f0 | Snögubbar logs layout + canopy colours | |
| fbd67e7 | Display guard: window back to projector + recalibrate when the projector display returns | selftest; real input switch not yet tried |
| 34ec900 / 0cafa14 | SHOT_DENSE viewport adapter default on, also for search-context regions + series-flash ZONE | see tables below |
| de9c8d5 / 451680b | Render-change mask on the live calibration (Codex G) + live fixes | mechanically live; no measured gain -> default off |
| 12ffe78 | False-award gates from audio-only controls (peak_only test mode) | 0/135 false awards |
| 09a007b | Adapter keeps the game's own regions in the shot snapshot | v240 regression fixed; 33/33 suites |
| 33b7262 | Snögubbar: ordinary yellow parasol -> lilac (gold stands out) | 15/15 region shots |
| 630b167 | Codex review fixes (audit never overlaps a shot, delivered-award accounting, 1 hole = 1 award, ...) | board_audit 7/7; live audit 8/8; peak_only 40/40 abstain |
| (latest) | start_real_session.sh idle heartbeat 10 s (2 s = ~4 GB/hour) | |

## Independent review (Codex, read-only, whole branch diff)
6 findings, all in the measurement tools (board audit, audit_truth, test-shot verdicts) - all fixed in 630b167.
No serious issue found in calibration/refinement, camera<->screen mapping, lens residual inverse, display wrapper/guard,
precision flash or render-history mapping (static review, not physical validation).

## Known limits
- Region-less games on dark backgrounds: projected dots under green ~80 are rarely seen (2/17); >=128: 74 %. Physics
  for real holes too; brighter backgrounds (colour-safe) would need Jimmy's approval per game.
- Misses on bright areas are mostly the adapter's same-XY-in-every-frame-pair consensus; not relaxed tonight
  (would be tuning on projected dots).
- Can Shootout: a shot fired during the player/table transition has no active targets and counts as nothing (game flow).
- audit_truth on an animated game: projected content moving onto a hole spot can mimic an onset -> sent to review.

## Every game, projected test shots on the live rig (8 per game; "far" = award > 6 px from the dot = wrong award)
| Game | generic path (before) | branch default now |
|---|---|---|
| ShootDontShoot | 1 ok / 7 far | 1-4 ok / 0 far |
| Range target | 2 ok / 6 far | 5 ok / 0 far |
| Kompetensprov | 4 ok / 4 far | 4 ok / 0 far |
| Balloons | 0 ok / 8 far | 0 ok / 0 far (abstains: dark background, red balloons, motion) |
| Physical capture | 4 ok / 4 far | 7 ok / 0 far |
| GameObjectsTest | 4 ok / 4 far | 0 ok / 0 far (dark background) |
| Light targets / Can / Snögubbar (OBJECT dense) | 0 far before | 0 far; error median ~0.6, max 1.1 px |
Snögubbar volume test: 30/30 region shots correct (median 0.39-0.64 px, max 1.11), 0 wrong.

## Audio peak WITHOUT a hole (clap / rattle control, 10 per game, `testShot {"mode":"peak_only"}`)
| Path | false awards |
|---|---|
| generic path (SHOT_DENSE=0), 4 region-less games | **40 / 40** |
| branch adapter, all 9 games | 2 / 90 (both balloons: animation, core 0.92-1.0) |
| adapter + render mask | 1 / 40 (balloons) |
| **with the two gates (12ffe78), all 9 games** | **0 / 135** (balloons 10/10 abstain; OBJECT games 0/45 awards) |
Gates: viewport search rejects core > 0.75 (animation; real holes 0.098-0.482 on 26 board-verified shots); the
OBJECT isolated arm needs core >= 0.06 (a light-targets award on a control had core 0.03). Real-shot replay with the
gates: 42 correct / 0 wrong / 0 false, unchanged. Projected test shots unchanged (0 far).
(The test tool also lists generic HitEvents in OBJECT games; those games ignore them - not awards.)

## Biggest measured wins
1. **Calibration mapping** (affects every game): an independent projected dot grid showed the saved calibration was
   off by median 1.58 / p90 3.99 / max 9.58 game px (worst bottom right: bottom ArUco rows did not decode). Now on a
   held-out grid, live after restart: median 0.23 / p90 0.38-0.44 / max 0.59-0.71.
2. **Stability**: the random segfaults (also during the film tonight) were a pygame use-after-free; fixed at the root.
3. **Self-labelling real sessions**: `./start_real_session.sh` records shot windows and audits the board before/after
   (Snögubbar automatic, F9 anywhere); `automation/audit_truth.py` turns that into ground truth per shot.

## Today's real round re-checked
8 awards, all real holes (0 wrong/false). With exact shapes (not boxes): shots 26/30/47 were correct misses just above
the canopy (rifle shot high); 1 confirmed missed hit (gold parasol, faint slit) + 1 possible.
/data/skjutbana/evaluation_runs/snowmen_realshots_20261125/README.md

## Needs Jimmy
- Real shots with `./start_real_session.sh` (Snögubbar): validates MIN_CORE 0.10 + new calibration physically and
  produces replayable, self-labelled data.
- /data is 96 % full (19 GB): recording ~35 MB/shot.
- Merge decision branch -> dev.

## Decision aid for Jimmy: how much of each game is too dark for holes to show
Projected green channel over the game viewport (tonight's screenshots). Holes/dots under ~80 were seen 2/17,
80-128 about half, >=128 about 3/4 (projected test shots tonight; hole lab 11-22 agrees).
| Game | dark <80 | mid 80-128 | bright >=128 |
|---|---|---|---|
| GameObjectsTest | 88 % | 1 % | 12 % |
| Balloons | 85 % | 3 % | 13 % |
| ShootDontShoot | 51 % | 27 % | 22 % |
| Can Shootout | 35 % | 54 % | 11 % |
| Kompetensprov | 28 % | 41 % | 31 % |
| Range target | 28 % | 34 % | 38 % |
| Light targets | 12 % | 14 % | 74 % |
| Snögubbar | 7 % | 1 % | 92 % |
| Physical capture | 0 % | 0 % | 100 % |
Colour changes need Jimmy's approval: brighter backgrounds or `colorsafe = "medium"/"strong"` (docs/COLORSAFE.md) for
Balloons, ShootDontShoot and Can Shootout would raise what the camera can see the most.

## Measured option for the dark animated games (needs Jimmy's OK: colour-safe changes the look)
`SKJUTBANA_COLORSAFE=strong` + `SKJUTBANA_OBJECT_RENDER_MASK=1 SKJUTBANA_RENDER_MASK_CONFIG=live` (projected tests):
| Game | branch default | colorsafe strong only | strong + live render mask |
|---|---|---|---|
| Balloons | 0/8 ok | 1/8 ok, **1/8 false award on audio-only controls** | 3/8 and 5/16 ok, 0/32 false |
| ShootDontShoot | 5/8 ok | 6/8 ok | 8/8 and 9/16 ok, 0/16 false |
| Range target | 5/8 ok | - | 12/16 ok, 0/16 false |
0 far awards in every configuration. Colour-safe without the mask let animated balloon edges look like a hole once;
with the mask: 0 false awards in 48 audio-only controls. Recommendation: if Jimmy approves the brighter look, enable
both per session for these games (env today; a per-game switch is a small follow-up).


## Late evening (after "where are we")
- Status given to Jimmy: real board-verified shots ~64 % (49/76) correctly awarded, ~67 % offline with tonight's
  detector, bright games ~83-86 %, dark targets ~40 %; 0 wrong/false throughout. Goal 95 %.
- Calibration 16x12 grid + degree-4 residual (projection skew): independent 13x9 check median 0.13-0.15 / max
  0.53-0.56 game px (was 0.25 / 0.72-0.88 with 11x8 deg 3).
- Candidate array + zone consensus (Jimmy's idea): `zone_candidates` in every result, `physical.candidates` event,
  `candidate_consensus(candidates, classify)` for games; OBJECT award opt-in. Offline +3/63 real hits, 0 wrong/false.
- Colour model of projector->camera (2.4 % median error); predicted-camera-image study: first attempt negative
  (timing/geometry of moving content), documented.
- Render-change mask: bucketed history; still loses recall (incomplete windows) -> stays opt-in.
- Viewport search: light floor (PRE level >= 35) + local render-motion veto; 0 far, 50/50 audio-only abstain.
- Cleanup: 2.8 GB scratch test data, 47 empty trace sessions, 1.7 GB rehearsal recording. Kept (needs Jimmy): F2
  projected-stamp trace session_20261125_095936 (16.5 GB, possibly training data), lab sessions for Task C (7.5 GB, /tmp).

- Global brightness (display gamma, 3e72460): gamma 0.7 vs 1.0 on dark games (12 projected shots each):
  ShootDontShoot 5->8, Range 4->9, Kompetensprov 8->9, balloons 0->1, Can 6/12; 0 far; 50/50 audio-only abstain.
  Default stays 1.0 (look); set content/settings.json "display": {"gamma": 0.7} to use it.
- Evidence inventory/fusion: radial profile is the strongest evidence (AUC 0.99); a fusion gains +13 pp on synthetic
  VAL but collapses on real PANG/Ljusjakten (1/26) because evidences are extracted differently per pipeline ->
  CODEX_TASK_2026-11-26_H.md (one shared feature function, then refine + re-weight).
- Nightly: needs 21 GB free on /data (has ~18); will refuse tonight unless ~3 GB more is freed (F2 trace session
  16.5 GB awaits Jimmy). The app must not run at 02:30.

- latencyCheck (58be590): render -> camera receipt 0.108 s steady (p10 0.101, p90 ~0.12); 0.22 s right after start.
- Final consolidated check, branch defaults, 10 projected shots + 10 audio-only controls per game (22:18):
  far awards 0 in all 9 games (branch start: 33 far); PhysicalCapture 10/10, Can 5/10, Kompetensprov 5/10,
  ShootDontShoot 4/10, Range 4/10, Snögubbar 4/10 (random shots off targets abstain correctly), balloons and
  GameObjectsTest abstain (dark); audio-only controls: no game award (Light-targets rows with no object query are
  generic HitEvents the game ignores). 36/36 selftest suites pass.

## Nightly (22:40)
- Space freed: F2 autocal trace session (16.5 GB) moved to /home/jw/skjutbana_offload (symlink at the old path);
  /data 34 GB free. Precheck of the 'defaults' regression on this branch: 18/39 = baseline, NO_SIGNIFICANT_DIFFERENCE.
- Is it needed? It has produced the same numbers every night (defaults 18/39, pilot 35/39) and trains a SHADOW model
  that is never installed; it only guards the old generic path, which the branch has replaced in region-less games.
  Proposal (needs Jimmy): keep the slot but change what it measures - (1) all selftest suites, (2) replay of every
  board-verified REAL session (dense_real + loss_taxonomy) on current code, (3) audit_truth for new real sessions with
  board audits, (4) synthetic training paused until evidence extraction is unified (task H).
- 2026-11-26 00:00: nightly cron entry DISABLED on Jimmy's word (commented out, backup
  /data/skjutbana/backups/crontab_backup_20261126.txt); code and /data/skjutbana/nightly data kept. A replacement
  that replays real board-verified sessions + selftests is proposed above.
