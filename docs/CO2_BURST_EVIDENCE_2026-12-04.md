# CO2 and burst evidence follow-up — 2026-12-04

## Per-game burst rule

Burst resolution is a per-game setting, separate from `hit_aggregation`.
Skyttegrav can stop searching for further target hits once one verified enemy hit
is found; a miss may still be checked for a breakable prop. A future Wild Gunman
round can use the same fastest-valid-hit rule. Balloon, PANG, Shoot Don't Shoot /
hostage, and Kompetensprov AK must inspect and resolve every shot. Preserve all
raw audio shot IDs/times under either policy. Do not invent which shot or shooter
made an unordered hole. The setting is specified in ROADMAP but the shadow burst
pipeline is not connected to gameplay yet.

## Frozen weak-core screen

The screen was held fixed at `s >= 19`, strongest/next ratio `>= 1.3`, core
`0.03..0.75`, bipolar `<= 1.8`, and pre-image level `>= 35`. It remains a
shadow diagnostic; no live acceptance thresholds changed.

- Historical CO2 singles: 4/13 baseline correct versus 7/13 screen candidates;
  no additional wrong assignments in these 13. These examples had already been
  inspected during earlier exploration, so this is not independent validation.
- New null/reaction controls: 0 proposals in 56 logged screen evaluations;
  only 31 of 35 requested windows had complete coverage. The controls include
  animation/passages and old marks, rather than only silent empty scenes.
- Calibrated live projector contrast: five weak projected singles that the normal
  hit path missed were proposed by the screen. Independent live camera-to-game
  mapping put all five within 0.91 game pixels of the requested point. The marks
  were generated test graphics, not paper or CO2 impacts.

The original uncalibrated contrast run failed the geometry preflight and was
excluded. The accepted run had 20/20 geometry points, median 0.14 px, p90 0.292
px, and maximum 0.541 px. A separate weaker-burst run had 20/20 points and max
0.336 px.

## Burst replay

Input is the recorded live camera stream from the six burst groups in
`live_weak_bursts`; no baseline was overwritten. The exact raw frames named by
the live log were decoded and passed through the shared `burst_hits.evaluate`
function. The logged baseline config and all six baseline hole coordinates were
reproduced exactly (6/6 groups, A and A+B checks).

The preregistered candidate changed only `min_s` from 11 to 19 and `min_core`
from 0.09 to 0.03. All other gates stayed at their logged baseline values. It
found all nine projected marks in three groups of three weak marks and found no
holes in three two-peak control groups with old marks only. Baseline found no
holes in these groups. A game using `all_shots` must resolve every shot; a game
using `stop_after_target_hit` may end target search after a verified hit. Evidence
retains all three coordinates regardless of the game's scoring policy.

These are encouraging tests of rendered marks and exact shared-code replay. They
do not establish recall or false-positive rates on physical CO2 holes, and the
candidate remains offline/shadow-only. Replay script and JSON are in the
evaluation directory as `replay_burst_stage2.py` and `burst_stage2_replay.json`.

## Follow-up probe: threshold and burst-boundary losses

Read-only replay of the exact 18 Nov camera frames compared the frozen burst
config against one-factor alternatives (`min_core=.03` alone, `min_s=19` alone)
and the combined setting. With the default 1.0s join window, the first AR15
session had five evaluated multi-peak groups covering 7 of the 15 labelled
positions: all four variants matched 4/7 within 6 camera px, with one unmatched
candidate 19 px from a label already marked as a possible same-hole duplicate,
and three positions missed. The second recording supplied a clean empty-magazine
control but no labelled impacts in an evaluated multi-member group.

A separate acquisition probe added an experimental A35-only close once the join
horizon elapsed, with `JOIN_S=.70`. This lets A35 be measured before a later
shot arrives, without waiting for B35; it is available only through the
`BurstShadow(allow_a_only_close=True)` experiment setting and is off by default.
It split a previously unresolved late group into additional complete windows,
covering 10 of the 15 labelled positions. With A35-only close enabled, baseline
matched 4/10, `min_core=.03` alone matched 5/10, `min_s=19` alone stayed at 4/10,
and the combined setting matched 5/10. The extra candidate remained ambiguous
and lower-core variants missed five positions. The other recording's empty-only
control stayed clean. The one additional match came from the three-peak group
16–18: its candidate had `core=.097`, just below the production `.09` floor.
This is a small, operator/photo-labelled exploratory gain; it does not justify
changing live defaults or awarding A35-only results.

Raw replay inputs, per-burst reports and SHA-256 provenance are preserved under
`/data/skjutbana/evaluation_runs/co2_burst_probe_20261204_v2/` and
`/data/skjutbana/evaluation_runs/co2_burst_join070_Aonly_20261204_v2/`. The v2
reports use the corrected denominator: all labelled positions in the session
are reported separately from unique positions that fall inside evaluated bursts.
The replay script SHA-256 is `0c645c28c391c7ce9af84e0602f0ee8894fb4e20c09739ee838fa5d915cf81b7`.

## Candidate-pool and pair-support diagnosis

An exact-frame diagnostic inspected the top 512 dense maxima at each labelled
position. In the 12/13 group, one weak mark was already present at rank 120
(`s=10.649`, `core=.0493`) and had 8/9 PRE-to-POST pair checks pass with a `.03`
core floor. A second mark was rank 1 (`s=14.761`, `core=.0384`) but passed only
5/9 pair checks at that floor. In the 14/15 group, the nearest proposal was rank
367 (`s=8.668`, `core=.0169`, bipolar `4.285`), indicating a weak, non-compact
change. These are different failure modes; simply increasing candidate count
does not fix the second group.

A read-only 2×2×2×2 exact-frame ablation found that the composite setting
`top_n=128`, `min_s=10`, `min_core=.03`, and 8/9 pair support matched 6/10
labelled positions, with one ambiguous extra candidate and four misses. A
subsequent support sweep with the other three factors held fixed gave:

| PRE/POST pair support | Matched | Extra candidates | Missed |
| --- | ---: | ---: | ---: |
| 9/9 | 5/10 | 1 | 5 |
| 8/9 | 6/10 | 1 | 4 |
| 7/9 | 6/10 | 1 | 4 |
| 6/9 | 6/10 | 1 | 4 |
| 5/9 | 7/10 | 1 | 3 |

There were no proposals in the three evaluated groups without coordinate labels.
The paired source set is small and operator/photo-labelled; the false candidate
remains ambiguous and the loosened pair rule may be fragile under other camera
changes. The 7/10 result is an offline exploratory candidate only. Nothing was
changed in the production `burst_hits` gates or game scoring. Visual PRE/POST
crops are saved as `labelled_truth_crops.png` and
`labelled_truth_crops_support5.png` beside the reports. Scripts and hashes are
preserved in the same evaluation directory; this does not establish a physical
holdout result.

A polarity-swapped dark-template probe on the same recorded bursts proposed one
additional position in group 14/15 (`[1772,1579]`, rank 43, score 11.849,
core .0361, 7/9 pair support), within 4.1 camera px of one operator/photo label.
Combining that bright candidate with the dark support-5/9 set yielded 8/10
matched positions, one ambiguous extra, and two misses; none of the three
no-coordinate groups produced a candidate. The focused crop shows a weak local
positive change rather than a crisp isolated mark. The union is not independent
evidence: it reuses the same small labelled sessions and loose gates. It is a
candidate direction for a new labelled CO2 capture, not a production rule.
Artifacts: `bright_polarity_probe.json`, `fused_dark_bright_candidate_union.json`,
and `bright_group14_15_review.png`.

## Projected negative-control regression of the loose union

The 8/10 historical CO2 result was then checked on exact raw frames from three
weak projected triple-mark groups and three old-mark-only control groups. The
frozen weak-core challenger retained its prior result: 9/9 projected marks and
0 proposals in the controls. The loose dark/bright union (`top_n=128`, `s>=10`,
`core>=.03`, 5/9 pair support) emitted 20 candidates in the three mark groups:
9 matched, 11 extra. It also emitted 13 candidates across the three controls.
That union is rejected as a detector hypothesis: the apparent historical-label
recall gain comes with an unacceptable false-candidate increase. The stricter
8/9 pair setting also missed the weak positive candidate from the historical
CO2 group; 7/9 admitted projected-control false candidates. Nothing from this
loose union was installed. Raw exact-frame report and replay script:
`projected_weak_burst_fused_regression.json` and
`projected_weak_burst_fused_regression.py` in the same evaluation directory.

## Available labelled-data inventory

Read-only inventory of source recordings found 3,416 camera-XY labels, but 2,642
are explicitly projected synthetic holes and 724 are calibration projected dots.
Only 22 are weapon-tagged physical CO2 AR15 labels, from the two 18 Nov sessions
used above (15 plus 7). Another 28 physical board-capture labels have source
fields `board_capture_matched_dot` / `board_capture_recording_diff`, but no
weapon tag; they cannot be counted as CO2 or air-rifle holdout. Eleven
`real_rounds/truth_merged.jsonl` files contain 80 rows without weapon metadata.
All 11 truth directories have matching `source_sessions/<session>` counterparts
with `camera.bin` and `camera_index.jsonl`, so the rows can be replayed as generic
physical regression data. They cannot be attributed to CO2 or air rifle. Inventory
JSON and its script are `source_data_inventory.json` and `source_data_inventory.py`.
This confirms there is no hidden independent, weapon-labelled CO2 recording in the
current source-session library to validate on.
The probe is exploratory, not a held-out test. Current best next step is new
independent CO2 labels that include weak single marks, separated and overlapping
double/triple marks, and empty-magazine/audio controls. Bright-only/folded marks
need a separately calibrated signed-change candidate; lowering a dark-core gate
cannot recover a mark with no compact dark core.

## Next physical evidence

Run a newly labelled CO2 series on fresh paper: singles and short bursts, empty
audio controls, target and near-target locations, and before/after board photos.
Record geometry and capture coverage. Evaluate the frozen rules unchanged first;
keep candidate exploration separate from held-out validation. Do not infer a
general accuracy gain from the projected-dot counts above.

## Generic physical exact-XY replay and core-floor probe — 2026-12-04

A read-only per-shot replay was run on the 12 `real_rounds` recordings with
matching `camera.bin` and frame index. For 3 Dec, the updated 17-row
group-step-supported truth is preserved under the new evaluation directory and
used for replay; the prior 13-row merged truth was reconstructed from the
preserved superseded round labels and restored in `real_rounds`. The updated
snapshot has 84 rows, 80 exact XY positions, 54 positions inside a game object,
28 verified off-object misses and two ambiguous overlaps. Weapon metadata is
absent.

The current 0.09 core floor produced 46/54 correct labels, 8 uncertain hit
labels, and no false awards on the 28 miss controls. Replaying the same stored
candidate pool with only its minimum core changed produced 48/54 at 0.03 and
47/54 at 0.06; 0.15 produced 43/54. No variant produced a false award or wrong
object on this data. The two 0.03 recoveries (2 Dec canvas and 3 Dec mirror)
pass the existing weak-core screen's `s>=19`, ratio `>=1.3`, core and bipolar
gates, plus exact PRE/POST support (`level` 166/149; minimum pair core
0.081/0.044). This is same-data exploratory evidence, offline tile replay, not a
held-out or live-path validation, and cannot be attributed to CO2.

On the three cached, physically annotated 21/22 Nov air-rifle rounds, the 0.09
and 0.03 candidate replays are identical: 24 correct, two known coordinate
errors and two uncertain, with no false awards. Row-level weapon metadata is
absent; session/operator documentation identifies these as air-rifle rounds.
This is a regression check, not new physical validation. All 84 updated truth
timestamps are separated by at least 11.012 seconds within their sessions, so
this corpus cannot measure burst behavior.

No production code or gate changed. Full replay results, threshold reports,
four-row truth-version preservation and SHA-256 provenance are in
`/data/skjutbana/evaluation_runs/real_rounds_generic_livegate_20261204_codex_fast_v2/`.

## Codex follow-up — ratio and image-shape probe, live projector check (2026-12-04)

A one-factor offline probe lowered only the weak candidate's rank-1/next ratio from
1.30 to 1.25. It recovered one additional exact CO2 candidate (3 -> 4 weak proposals,
all within 3 camera px), but a game reaction control also passed (0 -> 1 across 438
null windows). At ratio 1.20, two game controls passed. No threshold was promoted.

For those selected candidates, a 49x49 PRE-median minus POST-median crop was measured
at fixed >4 grey-level darkening with 8-connected components. The four CO2 proposals
at ratio 1.25 had largest component areas 14–45 px; the one game false had 217 px.
An exploratory `largest_component <= 100` gate would keep the four CO2 candidates and
reject this false on the selected sample. This is same-session exploratory evidence,
with one relevant false, and does not justify changing production behavior. The full
report and source/frame hashes are at
`/data/skjutbana/evaluation_runs/co2_ratio_probe_20261204_codex/`.

Two fresh projected-dot live sessions both passed camera/projector geometry preflight
(20/20 points; max mapping error 0.308 / 0.340 game px). Outcomes at 0.20 darkening
were inconsistent: a single mark was found in the first session; its later triple
included an old mark because the target had not been cleared. After clearing between
trials, a second isolated triple yielded no accepted hits. Audio-only controls
abstained. This does not validate live burst recall; no detector or scoring gate
changed.

A static `physical_capture_target` session was then left running on the projector,
with `co2_ar15` sequence 1 selected. The brief audio cue was marked as a no-impact
control. At the last check, the source recorder was live and had recorded heartbeat
frames only; no physical CO2 shots had arrived yet. Session files are under
`/data/skjutbana/evaluation_runs/co2_ratio_probe_20261204_codex/capture_live/physical_capture_co2_ar15/`.

The five remaining misses in the 13 labelled CO2 candidate windows were also
reviewed at true XY. Two are `weak_4grey` (one nearly invisible, one weak mixed
change), one is an overlapping mixed dark/bright impact, and two are bright-only
impacts from double/triple strings. This supports testing signed bright-flap
features and burst timing separately; lowering the dark-core floor alone cannot
recover these classes. Crops: `/data/skjutbana/evaluation_runs/co2_ratio_probe_20261204_codex/co2_truth_misses.png`.


## Broader check of the candidate-shape veto

The saved `co2_ratio_probe_20261204_codex/shape_probe.json` contains 8 weak-core
CO2 positive candidates, 1 CO2 quiet-control candidate and 12 game-null
candidates. A largest connected component of at most 100 pixels at fixed
4-level darkening retains all 8 CO2 positives, but also accepts 5/12 game-null
candidates and the single CO2-null candidate. Thus the shape threshold that
rejected one selected large game reaction does not generalize across the
available controls and must not be used as a gate. The earlier CO2 positives
come from the same two labelled 18 Nov recordings, so they are exploratory,
not an independent holdout. No production rule changed.

## Next-burst persistence probe — 2026-12-06

Tested the proposed rule that a real impact should remain visible in the next
burst's PRE frames. The read-only probe uses the exact indexed camera frames for
PRE, A35 and the following burst's PRE, and measures signed pixel agreement and
spatial change-map cosine in a fixed 15x15 patch around each current A35
candidate. It does not choose a threshold or alter detector behavior.

On the 18 Nov 15:53 AR15 session, all four candidates matched to labelled
positions (1.0, 0.0, 1.0 and 1.0 px away) were strongly persistent: spatial
cosines 0.972–0.983. The one unmatched candidate in the same sample, 19.24 px
from the nearest label and already considered potentially ambiguous, was also
strongly persistent (cosine 0.967; sign agreement 0.858). Mean PRE-to-next-PRE
darkening was -3.422 levels at that candidate versus -2.809 to -3.791 at the
four matched candidates. Therefore persistence alone does not distinguish it;
no veto is justified. The sample is still one of the previously explored
sessions, not holdout validation.

Reproduce with:

```sh
python3 -m automation.co2_burst_persistence_probe \
  /data/skjutbana/source_sessions/20261118T155321Z_04f1be81 \
  /data/skjutbana/evaluation_runs/co2_burst_probe_20261204_v2/20261118T155321Z_04f1be81_baseline.json
python3 -m automation.co2_burst_persistence_probe_selftest
```

The probe script SHA-256 is `e4ceb3920599c6efd8843b9e8d1e70493e68396e624ac5d48c0473c87492aeaa`.
Input hashes and row-level values are emitted in the command output. No live
gates or game rules changed.

## Per-channel local-change diagnostic — 2026-12-06

Added `automation/co2_channel_signal_probe.py` as a read-only diagnostic. At
each labelled XY it measures the per-channel BGR change in a radius-5 px patch
relative to a radius-10..20 px annulus, using the median of three indexed
frames near `shot−0.10s` and `shot+0.72s`. At each recorded no-impact audio
event it samples six fixed board points, excluding points within 30 px of a
label. The probe does not run the detector, choose a gate, or alter live code.

On the two existing operator/photo-labelled CO2 AR15 sessions (15 and 7 shot
rows), at least one channel showed >=3 levels of local darkening for 11/15 and
7/7 rows respectively (18/22 total). No such point crossed 3 levels in the 42
and 36 sampled no-impact windows (0/78). This is only an exploratory contrast
measurement: rows include closely spaced and repeated impacts, POST can include
later impacts, control points are a small fixed spatial sample, and these are
the same sessions already used in earlier exploration. Four of the first
session's rows remained below 3 levels in every channel. It is not detector
recall, false-positive rate, independent holdout, or physical acceptance, and
does not support installing a per-channel gate. It suggests that channel-wise
local differences may be worth testing prospectively on a fresh session, with
independent per-shot labels and broader no-shot/control coverage.

The probe selftest passes 3/3; a second run emitted a byte-identical JSON
report. Reproduce with:

```sh
python3 -m automation.co2_channel_signal_probe \
  --output /tmp/co2_channel_signal_probe.json
python3 -m automation.co2_channel_signal_probe_selftest
```

Input hashes and row-level measurements are in that JSON report. Script
SHA-256: `1c190a3c928564bf34d12830bb5d78682434e70e9a0a63ddc6388c0e68badf66`.
The compressed camera blobs are bound by SHA-256:
`20261118T155321Z_04f1be81` = `0d57902a16bf25fe7db3843d6edae26c5462f256ccd8e9d4801b780e459e33b1`;
`20261118T135339Z_da06f87a_ar15cut` = `e18dc42a0c0fb0e25864301f02ec2bde7200810c1b475d1fbf632334f7b30747`.
No detector thresholds, gameplay, or settings changed.
