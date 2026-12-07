## Projektorbilder, färger, svep och PANG:s lägesbyte, 6–7 december 2026

Tre serier använde projektorn på HDMI-0 och kameran på `/dev/video0`.
Köket och vardagsrummet visades som fotografier. Fem pastellfärger, belysta
former, ljuscirklar, ett lodrätt rastersvep och en växande ring renderades
med spelets bild- och ljusfunktioner. Ljuset på formerna provades med två
syntetiska silhuetter. PANG:s rumsläge provades separat i själva spelet.

| Kameramätning | Kök, kväll | Vardagsrum, kväll | Kök, morgon |
|---|---:|---:|---:|
| Rätt bildvariant i slumpad ordning | 18/18 | 18/18 | 18/18 |
| Lodräta svep med rätt tidsordning | 2/2 | 2/2 | 2/2 |
| Ringsvep med rätt tidsordning | 2/2 | 2/2 | 2/2 |
| Stillakontroller under gränsen | 2/2 | 2/2 | 2/2 |
| Distinkta kamerabilder inklusive referenser | 429 | 435 | 426 |

Planen sparades före bildvisningen. Varje statisk observation var medianen av
fem nya kamerabilder efter minst 450 ms. Avläsningen jämförde färgvärden i
48 × 36 bildpunkter med nio separata referensbilder. För svepen kontrollerades
när ljusstyrkan ändrades i tre förvalda zoner. Ett aktivt svep måste synas i
alla tre zoner i rätt ordningsföljd. En stillakontroll måste ligga under tre
intensitetssteg i samtliga zoner. Offlineomräkning gav identiska rapporter.
Även med föregående kvälls frysta köksreferenser klassades morgonens 18
visningar rätt. Dessa försök mäter presentation och optisk geometri.
Det saknas oberoende fysiskt facit för CO₂-träffar och burst i dessa serier.

Kalibreringskontrollen såg 24 markörer vid alla fyra mätningar. Maxfelet på
kvällen var 4,99 kamerapixlar före spelets ordinarie omkalibrering och 1,44
efteråt. På morgonen var motsvarande värden 16,88 och 1,21. Gränsen var
3 kamerapixlar. `automation.bench calibration-check` returnerar nu felkod
när den sparade mappningen underkänns i läsläge. Operatören bekräftade den
7 december att trycket på projektorns strömknapp flyttar projektorn lite vid
av- och påslag. Programmet kalibrerar vid varje vanlig start med projektorn
ansluten. Vid spelstart skiljer sig beteendet åt. Oändlig skyttegrav begär
en ny gemensam kalibrering före 3D-start. Dart har som standard en lokal
prickkontroll vid matchstart. I PANG-körningen följdes programkalibreringen
av en ljusreferens när rummet startade.
Startkalibreringen sparade föregående inställningar
i `/data/skjutbana/backups/settings.backup_20261207T072230_85057_auto.json`.

PANG gav väntat utfall i 6/6 förplanerade fall med simulerade musklick,
inklusive två tysta kontroller. När snabb inmatning fortsatte under
resultatanimationen räknades bara första klicket. I det separata provet av
arbetsrummet (`study_home`) avvisade motorn ljusmasken som för stor. Tidigare
stod spelet kvar i `settling` efter 55 s. Nu visades felmeddelandet på
projektorn efter 1,81 s i omprovet. G återförde spelet till startmenyn och
Enter startade en vanlig runda. Kamerabilden bekräftar meddelandet på duken.

Råunderlag, facit, kamerabilder, omräkningar och loggar ligger i
`/data/skjutbana/evaluation_runs/presentation_sequence_20261206T223129_kiFJ5Y`.
Med spelet stängt kan bildserien upprepas med
`python3 -m automation.projected_presentation_check NY_KATALOG --backdrop kitchen --seed 20261207`.
Använd `--replay BEFINTLIG_KATALOG` för att räkna om en sparad serie.

## Projektor, kamera och syntetiska prickgrupper i PANG — 2026-12-06

Spelet öppnade `/dev/video0` och tog emot bilder på 3840 × 2160. På X-display
`:0` låg spelfönstret på HDMI-0 vid den sparade klientpositionen (2144, 86).
PANG nådde `live` efter vanlig tangentstart. Under tre sekunder i det läget
levererade kameran 74 bilder (24,67 bilder/s).

Två körningar visade samma 27 statiska mönster genom spelets `geometryCheck`.
Varje körning hade 48 prickar, sex tomkontroller och en separat tom referensbild.
Avstånden inom par och tripplar var 8, 24 och 96 spelpixlar. Planen sparades
före bildtagningen och kamerakalibreringen var fryst genom båda körningarna.
Avläsningen sökte över hela kamerans medianbild jämfört med referensen. Först
efter att observationerna sparats matchades de inom spelytan en-till-en mot
facit, med en förvald radie på tre spelpixlar.

Efter 16 minuter gjorde spelet en ny ordinarie kalibrering. En tredje serie
följde samma protokoll på 48 nya positioner med en ny slumpnyckel. Alla sex
tomkontroller ingick även här. Avläsning och matchningsradie var desamma.

| Optiskt mått i spelytan | Första körningen | Upprepning | Nya positioner efter varmkalibrering |
|---|---:|---:|---:|
| Matchade prickar i singlar | 3/3 | 3/3 | 3/3 |
| Matchade prickar i par | 18/18 | 18/18 | 18/18 |
| Matchade prickar i tripplar | 26/27 | 26/27 | 27/27 |
| Extra prickar på mönsterbilder / tomkontroller | 0 / 0 | 0 / 0 | 0 / 0 |
| Positionsfel för matchade prickar, median / max i spelpixlar | 1,68 / 2,22 | 2,20 / 2,61 | 0,34 / 0,85 |

Samma lodräta trippel med 8 pixlars avstånd gav två matchningar av tre i
de första två serierna. Den äldre geometrirapporten räknade ett kamerafynd för
två planerade punkter. `geometryCheck` använder nu kalibreringens befintliga
regel för entydiga associationer och behåller sin sökradie på 30 kamerapixlar.
På den sparade bilden lämnade den korrigerade rapporten båda konkurrerande
associationerna oavgjorda. Den separata avläsningen mot tom referens matchade
två av tre prickar. Omräkning av de övriga 29 bilderna i första körningen
gav samma antal som de ursprungliga geometrirapporterna.

Vid riktat omprov efter varmkalibreringen matchades även den tidigare missade
trippeln 3/3. Den ligger utanför tabellens tredje serie. Ett separat kontrollrutnät
gav 77/77 direkt efter kalibreringen med medianfel 0,19 och maxfel 0,44 spelpixlar.
Den varma kalibreringen sparades. Föregående inställningar finns i
`/data/skjutbana/backups/settings.backup_20261206T131824_38294_auto.json`.
Efter sista mätbilden växlade skärmuppsättningen och två automatiska
kalibreringsförsök saknade markörpassning. Den sparade varmkalibreringen låg
kvar. En skrivskyddad kontroll kl. 21.58 hittade alla 24 markörer och gav
PASS med maxfel 2,18 kamerapixlar mot toleransen 3. Se
`return_calibration_check.log` i körkatalogen.

Det tidigare nattfelet i pygame-fixturen är verifierat åtgärdat med
`physical_render_history_selftest` (27/27). `light_room_selftest` klarade
16/16 och `board_audit_selftest` 13/13, inklusive tom bild och återanvänt fynd.
Mätserierna avser statiska projektormönster. Fysisk CO₂-detektion, tidsmässiga
burstförlopp och slutliga träffbeslut har fortfarande ingen ny acceptansmätning.

Körkatalogen är `/data/skjutbana/evaluation_runs/room_display_check_20261206T130117_irEwwi/`.
Där finns planer, medianbilder, observationer, testloggar och körskript.
`verification.json` sammanfattar separata körningar med totalt 768 unika
bildtidsstämplar. Poängen kan räknas om från repots rot med
`PYGAME_HIDE_SUPPORT_PROMPT=1 PYTHONPATH=. python3 "$run/display_trials.py" score "$run"`,
där `run` är körkatalogen. Använd `"$run/repeat"`, `"$run/warm_check"` eller
`"$run/warm_layout"` som sista argument för respektive serie.

## Authored PANG room selftest and saved capture — 2026-12-04

`python3 -m automation.light_room_selftest` passes 16 checks. The suite now
opens the authored kitchen through the normal game entry, renders it into an
offset viewport, and checks that a simulated input at a visible pane damages
only that glass region. It also checks factory fallback when the shared pack
is missing. The existing legacy room checks use temporary history and log files.

The recorded CO₂ round is preserved under
`/data/skjutbana/backups/co2_ar15_round_20261204T215700/`, with 750 indexed camera
frames, 35,451 indexed audio blocks, the application log, three camera photos,
two F9 audits and a SHA-256 manifest. The operator reported 11 projectiles in
five groups. The runtime logged 28 acoustic events and zero awarded hits.
Twenty events had too few qualifying reference frames, while the other eight
had no accepted change or remained unresolved. The F9 baseline surfaced five
unconfirmed marks. Their correspondence to the reported projectiles is unknown,
so this round does not provide a measured detection rate.

The room suite was rerun on 2026-12-06 against the current authored/shared room
system: `python3 -m automation.light_room_selftest` passed 16/16. Burst shadow
selftest passed 17/17. A new read-only BGR local-change probe measured 18/22
labelled CO2 AR15 shot rows with >=3 local-darkening levels in at least one
channel and 0/78 selected no-impact control points. This is same-session
exploration, not detector recall or a false-positive rate; POST windows can
include subsequent impacts and four CO2 rows remained below the signal level.
The JSON replay was byte-identical on repetition and hashes the compressed
camera files, frame indices, session metadata and labels. Probe selftest passed
3/3. No detector or gameplay gate changed. See
`docs/CO2_BURST_EVIDENCE_2026-12-04.md` and
`automation/co2_channel_signal_probe.py`.

The companion archive `co2_ar15_round_20261204T215700_capture_check/` under
`/data/skjutbana/backups/` contains the preflight photograph and a three-column
comparison of all five F9 candidates. Two locations show a new persistent dark
mark. Two crops overlap the same diffuse change. The fifth mark was already
visible before the series. All 63 frame references recorded by the burst
analysis match archived camera timestamps within 1 ms. The operator log marks
only the start of the session and sequence, so the five groups have no
independent per-group labels in this recording.

## Game audit and CO2 follow-up — 2026-12-04

No detector scoring/defaults changed. A half-size, lower-gain stamp profile was
added to the projector test tool. Live-path-equivalent replay found 10/15 proxy
marks and 8/12 measured AR15 projected marks within 6 camera px, with several
unmatched/missing outputs; neither run used real paper impacts. Paired H11
synthetic runs were directionally worse on measured AR15 stamps (7/18 -> 4/18)
and air-rifle stamps (6/18 -> 1/18), with limited sample sizes; H11 remains
unpromoted. Existing real AR15 burst replay reproduced 4 correct plus 1
ambiguous extra candidate. Weak-core remains diagnostic-only pending independent
physical validation.

Game review fixed clipped menu descriptions by reducing preview size and wired
`SKJUTBANA_SEED` into can, balloon, snowmen, dart and capture-target random
streams. PANG’s stale selftest expectations were updated to reflect authored
room bounds/prop counts and UNKNOWN retry semantics; gameplay code was unchanged
there. The menu, PANG, snowmen, dart, trench hit, RNG and optical-profile checks
passed. Kompetensprov physical (16), object-readiness (43) and legacy light-room
(14) selftests also pass. The light-room suite now selects its intended legacy art
adapter and stubs the live scan-ready gate; current shared room behavior remains
covered by PANG tests. Details and preserved evaluation paths: see
docs/GAME_REVIEW_AND_CO2_FOLLOWUP_2026-12-04.md. No commit was made.

## CO2 burst threshold / window probe — 2026-12-04

Read-only exact-frame replay of two operator/photo-labelled 18 Nov AR15 sessions
tested core floor .03 alone, signal floor 19 alone, and their combination. With
the default 1.0s join window, the first recording evaluated five groups covering
7 of 15 labelled positions: all variants matched 4/7, with one candidate 19px
from a label already noted as possibly the same physical hole and three misses.
The second recording contributed one clean empty-mag control but no labelled
impacts inside an evaluated multi-member group.

Added a default-off `BurstShadow(allow_a_only_close=True)` experiment and replayed
with JOIN_S=.70 and opt-in A35-only close. It evaluated windows covering 10 of
15 labelled positions. Baseline matched 4/10; lowering only `min_core` to .03
matched 5/10, and the combined lower-core/higher-signal setting also matched
5/10. Raising only `min_s` to 19 stayed at 4/10. Each setting had one ambiguous
extra candidate and the lower-core variants missed five positions. The extra
match is a candidate with `core=.097` in three-peak group 16–18, just below the
production `.09` floor. The separate
recording again had a clean empty-mag control but no labelled impacts inside a
multi-member group. This is a small exploratory gain, not enough to promote the
threshold or grouping change: labels are operator/photo-derived, and the extra
candidate remains unresolved. Weak/overlapping dark cores and bright-only changes
need separate evidence work. No live detection or scoring defaults changed.
Selftest: burst shadow 17 passed. See docs/CO2_BURST_EVIDENCE_2026-12-04.md and
raw report/hash inputs under `/data/skjutbana/evaluation_runs/co2_burst_probe_20261204_v2/`
and `co2_burst_join070_Aonly_20261204_v2/`.

## CO2 burst candidate pool / pair support diagnostic — 2026-12-04

Read-only exact-frame diagnostic found two further recoverable weak marks in the
12/13 group: one dense candidate at rank 120 (`s=10.649`, core `.0493`) with 8/9
PRE/POST pairs passing at core `.03`, and one at rank 1 (`s=14.761`, core
`.0384`) with only 5/9 pairs passing. The 14/15 group’s nearest candidate was
rank 367 with weak score `8.668`, core `.0169`, bipolar `4.285`.

An offline 2×2×2×2 ablation followed by a pair-support sweep matched 7/10 labeled
positions at `top_n=128`, `min_s=10`, `min_core=.03`, and 5/9 pair support;
baseline matched 4/10. Both retained one ambiguous extra, and three misses
remain. No candidate appeared in the three evaluated groups without XY labels.
PRE/POST image crops were reviewed and saved with the reports. This is
operator/photo-labelled exploratory evidence, not independent/held-out truth;
no production threshold or score behavior changed. See the candidate pool and
pair sweep JSON, scripts, hashes, and contact sheets in
`/data/skjutbana/evaluation_runs/co2_burst_join070_Aonly_20261204_v2/`.

A polarity-swapped probe found one bright-change candidate in group 14/15, 4.1
camera px from an operator/photo label. Unioning it with dark candidates yielded
8/10 matched positions, 1 ambiguous extra, and 2 misses, with no proposals in
three no-coordinate groups. The crop shows only a weak positive change. This
reuses the same small labelled data and loose gates, so it remains an offline
candidate direction; no production code/gates changed. See
`bright_polarity_probe.json`, `fused_dark_bright_candidate_union.json`, and
`bright_group14_15_review.png` in that evaluation directory.

Negative-control regression rejected that loose union: exact replay on three
weak projected triples yielded 9/9 matched marks plus 11 extra candidates; the
three old-mark-only control groups produced 13 proposals. The frozen weak-core
challenger remained 9/9 with zero control proposals. Thus the apparent 8/10
historical CO2 match cannot be promoted. `projected_weak_burst_fused_regression.json`
records the result; no gameplay or production gates changed.

Source-data inventory confirms only 22 camera-XY labels carry explicit CO2 AR15
weapon tags, split across the two 18 Nov operator/photo-labelled sessions. There
are 28 additional board-capture labels with unknown weapon, plus 80 `real_rounds`
truth rows without weapon metadata. Each of the 11 truth directories has a matching
`source_sessions/<session>` directory with `camera.bin` and `camera_index.jsonl`, so
the rows are replayable as generic physical regression data. They cannot be attributed
to CO2 or air rifle without weapon metadata. The inventory and source hashes are in
`source_data_inventory.json` under the same evaluation directory. An independent
physical CO2 holdout is absent from the current library.

## Projected burst frontier and matched shadow cost — 2026-12-04

Projector/camera lab used generated marks only. The frozen burst candidate recovered
43/43 marks at contrast >=0.20 at one fixed location, but spatial coverage varied:
A35 exact union was 15/24 at 0.20, 25/48 on a randomized repeat, 22/24 at
0.30, and 23/24 at 0.40 across eight positions; zero off-target candidates
appeared in 39 valid audio-only/old-mark controls. An initial 0.40 pass had
overlapping marks and is retained but excluded.
These are projected graphics, not physical bullet holes. Exact frame replay kept
baseline parity. Four calibrated ABBA `range_target_game` runs (shadow on/off/off/on)
stayed at 24.8–25.0 camera fps and 85.6–90.3 ms max camera gap during triple shots;
no dropped source frames. Startup `pre_step` pauses (7.6–9.0 s) and subsequent
1.9–2.2 s `HitScanner` frame-ingest stalls occurred in both modes, so this pass
found no evidence that the burst shadow caused them. The ingest/backlog explanation
is plausible, not proven. Burst remains shadow-only; no gates/scoring changed. See
docs/PROJECTOR_BURST_FRONTIER_2026-12-04.md and raw runs under
`/data/skjutbana/evaluation_runs/projector_burst_frontier_20261204/`, including the
corrected .40 acquisition at `spatial_x04_v2/`.

## F9 real-hole capture verified and protected-window retry — 2026-12-04

Yesterday's PANG session has six round-end photos with28 audit candidate holes,
17 current exact shot labels, plus five distinct manual F9 photos with0 additional
holes because each followed an automatic photo. No once-per-session overwrite.
Latest completed model report still reflects113 labelled real hits (76 exact,
37 object-only); current round labels include four later recovered assignments.
A separate read-only inventory/merge preserves the13-row older cache baseline.

Found a real timing issue: F9 during an unresolved query/white audit was refused
without retry. Keyboard F9 now queues one coalesced manual request, preserves an
existing automatic audit, subscribes to shot records while waiting, and expires
explicitly after30s. Direct boardAudit API retains busy/refusal behavior. Live
before/after checks verify automatic delayed capture and separate saved images;
11/11 board-audit selftests passed. No detector thresholds/XY/scoring changed.
See docs/F9_REAL_HOLES_2026-12-04.md. All projected test audits are isolated from
real training data. Close/stepping burst live investigation is complete; see
docs/CAMERA_INVESTIGATIONS_2026-12-04.md. Separated near/rising groups5/5 in both
static games, touching groups2 candidate locations for5 shots (one connected
rendered mark), no fabricated multiplicity. Reactive candidates remain unsafe
for awards. ABBA comparison has an unseeded-layout limitation; dark-field and
historical-frame sync coverage remain incomplete. 78 focused unittest checks,
11 board-audit checks and source-recording selftests passed. Test apps stopped.

## Weak CO2 single and burst evidence — 2026-12-04

Kept the frozen weak-core screen diagnostic-only. It proposed five extra weak
projected single marks in a calibrated live contrast pass; live camera-to-game
mapping put each within 0.91 px of its requested point. This is not physical CO2
validation. On three groups of three weak projected marks, the frozen burst
candidate (`min_s=19`, `min_core=.03`, other gates unchanged) recovered 9/9
rendered marks; it proposed none on three two-peak old-mark controls. Exact raw
frame replay reproduced the logged burst baseline in all six groups. Historical
CO2 singles remain exploratory at 7/13 versus baseline 4/13; fresh null/reaction
controls had 0 proposals in 56 evaluations with 31/35 window coverage. No live
acceptance gate or game scoring changed. See
docs/CO2_BURST_EVIDENCE_2026-12-04.md and the frozen report/replay under
`/data/skjutbana/evaluation_runs/co2_evidence_followup_20261204/`.

## Generic physical exact-XY replay and core-floor probe — 2026-12-04

Targeted offline replay of 12 `real_rounds` recordings used an archived 3 Dec
group-step truth snapshot (84 rows, 80 exact XY positions). Of the exact
positions, 54 map to a game object, 28 are verified off-object misses, and two
overlap/are ambiguous. At the current 0.09 core floor: 46/54 correct, 8 labelled
hits uncertain, and 0 false awards on the 28 miss controls. Frozen candidate
replay at 0.03 found 48/54 with the same 0 false / 0 wrong-object result; 0.15
found 43/54. The two additional hits (canvas and mirror) also pass the existing
weak-core screen's score/ratio and exact PRE/POST support checks.

This is weapon-unknown physical data and an offline tile/candidate replay, not a
CO2 result, live-path-equivalent validation, or holdout; no gate changed. Three
cached, physically annotated air-rifle rounds were also checked: 0.09 and 0.03
both score 24 correct, 2 known coordinate errors and 2 uncertain, with no false
award. The generic marks are isolated (minimum same-session gap 11.012 s), so
they provide no burst validation. Full provenance, including raw camera hashes,
is under `/data/skjutbana/evaluation_runs/real_rounds_generic_livegate_20261204_codex_fast_v2/`.
The older 13-row merged truth was restored; the 17-row updated 3 Dec truth is
archived separately and was the version used in this replay.

Room-test coverage was also rechecked: `light_room_selftest` exercises the
legacy `LightRoomArt` fallback and passes 14/14; `pang_gamefeel_selftest`
exercises the ready-marker-selected shared `HomeRoomArt` system and passes
35/35. Together they cover the fallback contracts and current production room
path.

Added optional per-test-shot darkening to `test_shots.py` solely for controlled
projected contrast experiments; the default rendering and external 3D solid-hole
path remain pixel-identical. Five focused rendering selftests pass. The per-game
burst setting is in ROADMAP but not yet wired: Skyttegrav may stop target search
after a verified hit; Balloon, PANG, hostage Shoot Don't Shoot and AK must resolve
all shots. Preserve raw audio shot IDs and times under either policy.

## Live games + bursts, black background — 2026-12-04

With projector/camera and allow_black_background=true retained: single projected
shots range6/6, ShootDontShoot5/6, balloons2/6, Kompetensprov6/6, cans6/6, snowmen6/6,
Dart5/6. PANG re-tested only in phase=live with ten-shot round:6/6, controls0/2;
first generic PANG pass had invalid early/after-round attempts. Raw OBJECT log
IDs confirm correct cans/snowmen entities; old harness obj_WRONG was missing-ID
bookkeeping. appStatus now exposes read-only game_phase for test readiness.
Trench aimed pass: camera3/3 dots(0.3–0.8px), controls2/2 NO_HOLE; game1 HIT,
other2 rejected by frozen-sphere/occlusion checks, not certified game errors.

Burst SHADOW A35 correct out of17 projected dots: range17(+0 false), AK14(+0),
ShootDontShoot15(+0), balloons16(+1), cans15(+4), snowmen17(+14 +4 control false).
All42 planned target bursts produced results; one actual peak gap0.9905s means
not all were0.30s triples. No awards or thresholds changed. Existing motion/count
vetoes remain insufficient generally. OBJECT burst extension remains opt-in.
Camera samples exposed load dips(PANG12.8fps), burst main-loop stalls46>150ms;
no matched on/off causal measurement. All test apps stopped,78 selftests passed.
See docs/LIVE_GAMES_BURSTS_BLACK_2026-12-04.md for exact tables and local run paths.
These are projected-dot live-path tests, NOT physical paper-hole accuracy.

## Burst OBJECT shadow takeover — 2026-12-04 (Codex)

Reviewed d97a102a and the three unfinished burst OBJECT changes, preserving local
AI settings. The earlier truth rerun is complete; no new truth assignments or
CO2 detector thresholds were changed. Added read-only candidate scoring with
input hashes, one-to-one matching, coverage accounting and existing count/motion
veto ablations. The historical D projected-dot doubles: raw 15/16 correct +16
false; count only 7/16 +0 false; stationary only 6/16 +0 false; both 0/16.

New live projector/camera E pass (burkspelet + snowmen, projected dots, not paper
holes): doubles raw 16/16 +15 false, controls 11 false; both vetoes leave 0/16
and 0 control false. Planned triples raw 11/18 +7 false with 2/6 no result;
two burk trials had actual peak gaps >1 s, so are not verified 0.3-s triples.
OBJECT snapshots now retain scene identity so scene changes cannot join through
missing mapping. OBJECT expansion is separately opt-in with
SKJUTBANA_BURST_OBJECT_SHADOW=1; original dense shadow default-on is unchanged.
Neither path awards points. Worker median700ms, 62 overall loop stalls >150ms;
no matched OBJECT on/off cost certification was performed. Test app stopped.
See docs/BURST_OBJECT_TAKEOVER_2026-12-04.md for exact tables and local run paths.
65 focused selftests passed (7.350s); compile and whitespace checks passed.
Next prerequisite is a proven unchanged-render contract, not relaxed gates.

## Where real-shot accuracy is lost; CO2 impact morphology — 2026-12-04 morning (Claude)

- Live projected test bursts (evaluation_runs/burst_live_20261204, projector on): per-shot engine decisions found
  1/16 holes of doubles and 1/18 of triples; the burst SHADOW 15/16 and 16/18, 0 false, 0 on audio-only controls;
  shootdontshoot 14/17, balloons 16/17. A live bug (mapping compared by identity -> every burst cancelled) was
  found and fixed; with gameplay identical and no measurable stall/RSS cost the shadow is now default ON (7f67383a).
  OBJECT-region games (cans, snowmen, PANG) are not covered by the shadow yet.
- Exactly located real hits (nightly replay 12-04): 72 of 76 at the right XY. Losses: 3 PANG weak dots (rank 1,
  s 20-22, core 0.05-0.08; weak_core_screen covers 2) and 1 missing frames. The 2 "coordinate errors" are truth:
  every shot of session 20261122T151030 has its truth shifted +2 px in y (mean dy +2.00, n 7); all other sessions
  median 0.4-1.0 px, max 1.4 px.
- CO2 morphology (evaluation_runs/co2_morphology_20261204/README.md, crops of all 22 GT holes of 18 Nov): 6 of 18
  CO2 impacts carry a BRIGHT part (flap / torn edge beside the hole, or only pushed-out paper) vs 2 of 91 air-rifle
  hits; "weak_4grey" impacts are practically invisible under frontal projector light (dent without penetration).
  The 26 Nov large-brightening cases are moving balloons, not tape folds: no confirmed tape fold with exact truth yet.
  Rescue SHADOW now also logs the strongest brightening peak (bright_top, 1654272a). Ideas (not built): flap-tolerant
  bipolar gate, bright-candidate path for pushed-out paper, grazing light (LED strip) for dents/folds in board photos.
- Truth coverage: in the PANG 3 Dec session 12 of 15 unresolved board-audit holes are visible +0.2-0.35 s after
  their shot, but PANG then draws the hit object's NAME over the spot (+0.4-1.9 s); the free onset search picks that
  larger text transition ("hole_without_shot") and peak_step's POST window (+0.35..+1.0 s) is spoiled by it.
  audit_truth gains `group_step_supported`: every shot group (shot + echo peaks <= 0.45 s) tested at its own time
  only (PRE after the previous group, POST from +0.2 s before the next group, no recording gap), assigned only if
  exactly one group steps and >= 2x every other. (A first "late visibility" rule was dropped: crops showed the
  scan band was not the cause, and it could hand an old hole under new text to the wrong shot.) Re-run on all 19
  labelled rounds (evaluation_runs/audit_late_20261204): 76 -> 80 assigned holes, all 4 new ones in the PANG 3 Dec
  rounds and visually checked (clean PRE, new mark +0.25 s after the assigned shot, still there at +1.5 s); 0
  existing assignments changed. The three updated round truths replace the real_rounds files (old ones kept in
  real_rounds/20261203T184046Z_bf09e4e8/superseded_20261204).

## Burst ("semiskott") analysis offline + CO2 weak-core SHADOW — 2026-12-04 night (Claude, reviewed with Codex)

Offline only (projector off). evaluation_runs/burst_mode_20261204 (README.md, design_r2.md, codex_design_r1.md,
codex_r2.md) and evaluation_runs/co2_weak_20261204 (README.md).
- games_verify recordings are shot-windowed (only -1.47..+2.49 s around each test shot is stored); the first
  synthetic burst attempt used unrecorded gaps and is void. Redone on the continuous 4-s clips of V2..V5 (9 games):
  the real projected test dot + 1-2 real hole stamps (air/CO2) per burst, splits 0.15-0.5 s, dot truth from the
  engine's frozen mapping (lens model).
- src/engine/burst_hits.py (b545cb3b): one pure multi-hole evidence function for live and offline (one PRE before
  the first shot, POST A after the last (+ optional B), every candidate verified with the live gates, unordered
  result, fail-closed input contract, explicit config). NOT wired to gameplay.
- Result (score_v2.txt, 1614 scenarios): per-peak finds 31 % of burst holes; burst analysis (A at last+0.35 s)
  67 %, and in static games ~2x with 0 false (range 130 -> 276, kompetensprov 110 -> 266). Games that react or
  animate inside the longer window (dart, cans, snowmen, PANG) give many false holes; a "more holes than shots ->
  abstain" rule removes ~95 % with the true shot count but much less when recorded echo peaks inflate the count.
  B (last+1.0 s) does not help. Real CO2 AR15 18 Nov: 6 (+1 GT-ambiguous) of 14 holes vs 4 per-peak.
- Codex: awards only with a frozen/static scene proven by an identity contract (not hit_freeze peak proximity), an
  audio watermark in one clock domain, immutable PRE arrays, explicit caps/failure, unordered holes published via
  one burst result (no invented shot attribution); count consistency is a veto, not evidence. Skyttegraven needs
  its own integration in its muzzle-flash finder (dense path does not apply there).
- CO2 weak core (e2fc64f2): rescue_shadow.weak_core_screen (rank-1 s >= 19, ratio >= 1.3, core >= 0.03) logged in
  [OBJECT-RESCUE-SHADOW] with light level and PRE x POST pair cores; never decides. Exploratory calibration: 0 of
  438 null windows, +3 of 9 missed real CO2 singles, REAL75 +1, v6aug/real sets unchanged (positives inspected
  first). The shadow's base rule now uses the live core gate 0.09. Next: a new independently labelled CO2 session.
- Burst SHADOW acquisition (e2dd9baf, DEFAULT OFF, SKJUTBANA_BURST_SHADOW=1): the live join/acquisition/publication
  plumbing of design_r2 (timestamp join, generation reset, audio watermark `processed_through_wall_ts` covering the
  last POST frame, scene/mapping epoch, one bounded niced worker) logs [BURST-SHADOW] only. Same code replayed on the
  real 18 Nov CO2 recording: 4 correct + 1 likely-real hole in 5 doubles. Main thread ~0.1 ms/shot, worker ~210 ms
  per burst; enable live only after measuring main-loop/RSS impact (Codex r3).

## All games verified with projected test shots; games declare echo pairing — 2026-12-04 night (Claude)

evaluation_runs/games_verify_20261203 (verify.py; 9 games, 6 target shots + 2 audio-only controls each; README):
- No echo: range 6/6, shootdontshoot 5/6, balloons 3/6, kompetensprov 6/6, cans 6/6 OBJECT_HIT <= 1.2 px,
  snowmen 6/6 <= 1.7 px, PANG 3/3 answered, dart 5/6; 0/18 false. Trench: own shot handling, not measurable here.
- With a synthetic echo 0.25 s after the shot every game except PANG lost every shot (default pairing 0.15 s cuts
  the query before any POST frame). Real logs: 42 close-peak gaps of 0.15-0.45 s (154 < 0.10 s) in 15 sessions.
  New declaration `shot_pair_s` (detection_needs; read by object_hit_v2223 pairing): range, shootdontshoot,
  balloons, cans, snowmen, dart declare 0.45 (PANG already 0.45 via regions); kompetensprov AK keeps 0.15 (rapid
  series). Verified (V5): declared games recover (range 6/6, cans 6/6, snowmen 6/6 ...), 0/18 false.
- The offline real-shot replay excludes follower peaks (cooldown), so it never showed this live loss.
- Stall probe fix (1ce22325): a kept frame held display_floor's screen buffer -> blit crash in measurement runs.
- External round 3 (evaluation_runs/research_95_20261203): Codex - measurement-readiness contract, object-level
  inference (tested: object pooling recovers 0/19 abstained real hits - killed), paper tension; agy - visual
  contract (target luminance floor, micro-freeze, polygon pooling), scar map + clean-paper spawn, idle
  super-reference + persistence gate. Grok hit its usage limit.
- Real replay abstentions: 18 of ~21 are the can-game weekend 21-22 Nov (object truth only; 8 had no hole-like
  candidate at all: dark/red cans + CO2). All other sessions ~94 % (59/63).

## PANG stalls, detector needs and a stall-tolerant scan — 2026-12-03 evening (Claude, reviewed with Codex)

Measured without shooting (evaluation_runs/pang_stall_20261203: app as start_real_session.sh with every output
redirected, loop stall probe, 20+ test shots alternating projected dot + echo / audio-only, SKJUTBANA_SEED=7):

| run | code | invalid scans | scan draw gap p50 | stalls >150 ms | no-hole -> MISS |
|---|---|---|---|---|---|
| S1 | before (legacy + shadows on) | 13/19 | 267 ms | 72 | 0 |
| O1 | perf fixes, legacy+shadows forced on | 11/19 | 202 ms | 47 | 0 |
| N1/N2 | + PANG declares detectors off | 6/16, 7/18 | 45/43 ms | 34/31 | 1/1 |
| P1/P2 | + fresh reference after invalid pass + band pauses during stalls | 1/16, 1/19 | 36/24 ms | 36/25 | 5/3 |
| Q1 | + validity = coverage of the whole domain, generation-safe commits (Codex round 2) | 1/22 | 38 ms | 44 | 8 |

- `src/engine/seeds.py` seeded_rng (SKJUTBANA_SEED): same rooms/layouts per run (PANG uses it).
- `src/engine/detection_needs.py`: games declare `detectors = {"legacy": bool, "shadows": bool}` next to
  hit_precision / illum_assist; undeclared = unchanged. legacy=False keeps shot bookkeeping (object path needs the
  scanner's audio events/shot ids) but converts/detects nothing; events end as state "delegated" (never a legacy
  miss). shadows=False only in shadow-only AI modes. Resolved detectors are logged ([DETECTORS]). PANG: both off.
- perf (bit-identical): median of 3 frames (87376fbf); shape tests prepared once per call/query + bbox (8c52690f,
  0 differences in 441,664 cases, ~10x faster on PANG shapes).
- illum_assist: an invalid/failed measurement forces a fresh reference + null control before the next SKJUT!
  (an UNKNOWN shot's hole can no longer appear as the next shot's hole); PANG never waits for or awards from a scan
  without a confirmed baseline. The band advances at most one normal step per draw, so a stall pauses it instead
  of skipping rows; the pass ends when the band really reached the bottom (max +1.5 s).
- PANG: a valid scan with only faint spots (0.06-0.15) is UNKNOWN, not MISS (3 real hits were MISS live).
- Known limits: a hit within ~6 game px of the viewport edge with no object-path evidence is MISS (scan edge);
  the live token-36 settling hang is not reproduced (SETTLE-STUCK diagnostic logs every gate once after 15 s).
- Scan validity (Codex round 2): min lit frames over the viewport minus 4 game px INCLUDING unlit pixels (a
  half-covered board was "valid"), capped band never valid; reset()/result commits share an RLock + generation
  check, analysis uses an immutable reference snapshot; PANG _scan_ready fails closed.
- CO2 whole-board diagnostic (evaluation_runs/co2_stratum_20261203): 4/15 correct; losses 5 rapid fire (no POST
  before the next peak), 3 weak rank-1 cores 0.03-0.05, 2 invisible; 0/6 empty-mag controls awarded (+1 unadjudicated
  sound, no award) WITH live consensus parity - the offline replay (loss_taxonomy.pick) lacks that step.
- Plan and Codex reviews: evaluation_runs/plan_hitrate_20261203/ (plan.md, codex_r1.md, codex_r2.md). Next (Codex
  order): mode-specific live parity in the offline replay; null calibration incl. real near-misses/old holes; rapid
  fire with a common PRE before the first shot and UNKNOWN attribution unless onsets are distinct; weak-core arm last.
  Open: 12 s SKJUT! fallback is a degraded mode (define OBJECT-only); PANG matches scan results by +-0.5 s (use
  shot id + generation); a no-hole scan should require coverage of every scoring area (edge -> UNKNOWN or overscan).

## Dense core gate 0.09 and PANG board photo per round — 2026-12-03 (Claude)

- **Dense OBJECT core gate `SKJUTBANA_OBJECT_DENSE_MIN_CORE` 0.10 -> 0.09** (object_physical_query; replay tools
  can_peak_compare / can_dense_offline / loss_taxonomy keep parity, loss_taxonomy adds a live arm `0.09`,
  nightly_real reads it). Evidence `/data/skjutbana/evaluation_runs/core_gate_20261203/sweep_core.txt`
  (correct / wrong / false):

  | gate | DEV 1601 | VAL 822 | TEST 206 | real 17 | real_train 26 |
  |---|---|---|---|---|---|
  | 0.10 | 865 w2 f1 | 596 w0 f0 | 180 | 12 | 25 |
  | **0.09** | **867 w2 f1** | **600 w0 f0** | 180 | 13 | 26 |
  | 0.08 | 869 w2 f1 | 595 w0 f0 | 180 | 13 | 26 |
  | 0.07 | 866 w2 f1 | 591 **w1** | 179 | 13 | 26 |

  0.09 is >= 0.10 on every set with the same (pre-existing) DEV errors; 0.07 adds a wrong award. Board-verified
  real replay (`pang_post_age_20261203/age_035`, 100 hits / 43 misses): 77 -> 79 correct, 0 wrong, 0 false.
  Not yet physically validated with new real shots.
- **PANG board audit per round** (real-session mode `SKJUTBANA_BOARD_AUDIT=1` only): white board photo before the
  first shot (SKJUT! waits, give-up 12 s) and after the last shot; `board_audit_managed=True`. Engine: a managed
  game left mid-round (`board_audit_dirty`) still gets `round_end` on exit. Selftests: pang_gamefeel 33/33.

## PANG live play-test, chain reactions, scan robustness — 2026-12-02 evening (Claude)

Claude restarted the app itself (Jimmy allowed it) and played 4 live sessions with synthetic
projected dots (not paper holes): 9 rounds, ~50 shots, kitchen/bathroom/bedroom/hall.
Found and fixed: wall hit UNKNOWN because the scan landed 50 ms after the game deadline
(illum_assist.working_on, PANG waits max +6 s); after skipped object hits the capped scan
list held only old holes (illum_assist remembers skipped shots' holes, decided_dropped);
an invalid pass (2 lit frames) was written into the reference (now only valid passes) and
was called MISS by PANG (now UNKNOWN); selftests wrote to the player's pang.log; chain
feedback text. New chain reactions: falling whole props damage props they pass through
(PropEffects.enable_strikes), pendant lamps fall whole when the mount is shot through.
Final live run (0c70efc9): 15/15 shots correct (object hits, shelf chains, knock-downs,
ceiling holes via scan, 3 no-hole controls abstained), every scan exactly 1 new hole.
Evidence /data/skjutbana/evaluation_runs/pang_live_play3_20261202 (+ play/play2/lamp2).
No real shots.

## PANG kronor, surfaces, scan, crash sounds, falls — 2026-12-02 (Claude)

Score is the damage cost in kronor (content/games/pang_damage.py): repair vs replace per
material, bulb 25 kr + fixture, consequences (water damage), chain reactions, things that
fall ("nedfallen", 35 %) including the rest of a fall-together prop knocked down by a shot;
5 shots, price pop-ups, invoice per player. Walls/floor/ceiling are targets (e.g. tapethål
150 kr) decided by the engine scan (illum_assist), which now runs only when the game must
decide (hook illum_wants_measure); object hits skip it. Material crash sounds play through
play_feedback(..., holdoff_s) so the game's own sound cannot become a shot. Sleeping debris
wakes and falls when its support breaks (DebrisPhysics.wake_unsupported).
Live projector, synthetic dots (not paper holes), 2026-12-02 16:4x: 7 shots, 5 object hits
scan skipped, wall hole scanned -> 150 kr, no-hole control abstained (MISS), shelf collapse
charged as chain; razor hanging + uncharged knock-down found and fixed (73d70f6b, not yet
re-run live). Evidence /data/skjutbana/evaluation_runs/pang_live_verify_20261202/NOTES.md.
No real shots.

## PANG performance, contact shadows, hanging supports, goal — 2026-12-02 (Claude)

Handoff items 1-4. Aquarium reaction (60-frame benchmark, isolated) 61.3/111.2 ms mean/p95
-> 34.9/47.3 ms: support heights are now batched and vectorized per physics step, with
bit-identical trajectories (fuzz 140k points 0 mismatches; 90-frame reaction diff 0.0).
Furniture gets presentation-only contact shadows (shadow map, gap-dependent softness;
ID pass unchanged; ~1-3 ms). Fabric hanging below a destructible prop links to it (study
curtains fall with the rail; plate-architecture rods keep theirs); seat cushions link to
the sofa. Goal = half the shots rounded up, max five (5 shots -> 3), since 50-75 % of
target area breaks per hit. 62 PANG/prop tests pass. Evidence:
/data/skjutbana/evaluation_runs/pang_perf_20261202/NOTES.md. No physical validation.

## PANG furniture migration and handoff — 2026-12-02

PANG now has a short menu title, bounded menu description and a dark start overlay
instead of the cream information card. The default objective counts five distinct
entities with a depleted part, rather than ordinary nonterminal hits. Click/Enter
starts the round. There are 51 new reusable furniture kinds in `home_furniture`
(158 household kinds total), including tables, sofa parts/cushions, cabinet doors,
shelves and curtains. Seven room plates now contain architecture only; furniture
is rendered as real shared props with visible part-ID hit masks.

Shared PropEffects has opt-in support links, whole-object falling/restoration at
the settled pose and fragile fall-impact damage without synthetic measured hits.
Validation: 17 prop/physics + 17 household + 9 gamefeel + 2 extra resource/input
tests passed (45 total). A table-leg cascade/independent-instance regression passes. This development step
is committed for handoff, not a declaration that all gamefeel work is finished:
a short GPU-render smoke benchmark still shows expensive aquarium reactions;
dynamic shadows, hanging support links and full physical projector validation
remain outstanding. See CLAUDE_HANDOFF_2026-12-02.md for details and test evidence.
No detector selection/XY behavior was changed and no physical accuracy measured.

## 2026-12-02 — Bathroom fixture rebuild and quiet PANG console

- Rebuilt only home_toilet and home_ceiling_opal in native Blender. The toilet
  now has a broad floor-level pedestal, recessed bowl/open seat, rear porcelain
  shelf and connected cistern. It measures 40 x 68 x 85 cm. The ceiling fixture
  is a hollow opal diffuser with its bulb enclosed, flush mount and subtle live
  emission. Broken opal remains milky white and loses emission.
- Regenerated both shared GLBs, three 2D views, mesh-derived fragment data and
  depth/contact samples. Authored oval scales are applied before fracture/export
  so visual and physical piece transforms agree. Other 105 catalog/authoring
  definitions are preserved. Native source and three catalog sheets are updated.
  New runtime room review: `/tmp/pang_bathroom_models_review_20261202/`.
- Default PANG console now prints concise room/result summaries. Complete
  [LAMP-*] JSON events retain their existing audit schema in the rotating file
  `$XDG_STATE_HOME/skjutbana/pang.log` (default ~/.local/state; 2 MB plus three
  backups). SKJUTBANA_PANG_LOG overrides the file and SKJUTBANA_PANG_DEBUG=1
  explicitly restores verbose terminal output. Physical detector traces and
  algorithms are unchanged. Existing score audit reads the new file unchanged.
- Five focused asset/log preflight tests and seven-room simulated window/lamp
  hits passed. Regression checks cover floor-base width, bulb enclosure, compact
  stdout, complete JSON preservation and compatibility with the independent
  score parser. This does not certify projector/camera physical accuracy.
- All 121 regressions passed (107.143 s), logged at
  `/tmp/pang_bathroom_final_suite_20261202.log`. A separate simulated bowl hit
  released 24 toilet bodies; after five seconds all slept with no floor
  penetration (`/tmp/pang_toilet_shatter_review_20261202/report.json`).

## 2026-12-02 — Trench lenient evidence requires actual frozen render pairs

- `SKYTTEGRAV_LENIENT_CHANGE` remains OFF by default. Opt-in bridge export binds
  clean frozen PNG/hash/geometry/frame time to each accepted shot. Missing or
  changed render support cannot authorize CHANGE; normal HOLE decisions retain
  priority. Two–three supported inside candidates can outweigh one uncertain
  outside candidate; a clearly stronger outside change retains abstention.
- Replayed all nine Nov29 recordings: 97 shots, 33 negative controls, 14 fallback
  windows, zero added CHANGE false fires. Historical recordings have **no clean
  render pairs**: previous seven unverified CHANGE outputs are now withheld;
  all 42 normal HOLE outputs remain. This is no physical accuracy gain or proof
  of safety for render-supported acceptance. Scan references retain their own
  REF_LIT_WINDOW and reset comparable flame history.
- Reviewed all 27 candidate crops with next-flash evidence kept strictly offline.
  Two real inside candidates look physically persistent; one lacks a next flash.
  Full per-candidate limits/results: `/tmp/trench_lenient_20261129/NOTES.md`,
  `addenda_20261202/CANDIDATE_REVIEW.md`. Need new recorded render pairs and board
  truth before physical certification. No hardware/API used or commit made.
- 30 polish, 8 prop and 5 scene-hit selftests pass; real2 default-OFF results
  match pre-change source for all 9 events excluding runtime. py_compile passes.

## 2026-12-01 — Two PANG play reviews, fairness and continuous mesh animation

- Completed two real-time local X11/GTX 1070 play reviews plus seven-room image
  inspection and simulated window/lamp hits. No live camera/audio workload or
  physical accuracy certification. Baseline: `/tmp/pang_play_before_20261201/`;
  revised runs: `/tmp/pang_play_after_round1_20261201/` and
  `/tmp/pang_play_after_round2_20261201/`; room gallery:
  `/tmp/pang_review_round2c_rooms_20261201/overview.png`.
- Found the remaining 20fps animation cap: the legacy sprite-frame index also
  keyed cached mesh frames. Camera-room animation now follows presentation time.
  Median intervals between changed mesh images improved from 55.1 to 16.3 ms
  (window), 47.3 to 20.4 ms (aquarium), 55.2 to 17.5 ms (ceiling fixture).
  These are animation-update intervals, not a whole-app FPS guarantee. Aquarium
  remains bursty: revised p95 render cost 85.2 ms / changed-image interval 115.2 ms.
- Closed post-decision animation can render colour without rebuilding selectable
  IDs. Surviving bullet scars conservatively retain full ID rendering for correct
  occlusion. The next static settling frame always rebuilds exact IDs before its
  presentation timestamp/reference. Waiting/protected images remain immutable.
  Damaged models, where present, are preloaded before READY.
- Result/ambient transitions now wait for supported, sufficiently quiet debris;
  fish may stop between ground flops. Empty aquarium bases no longer restart
  an ambient hop. Revised runtime rearming gaps were <=1.21 mm in all three
  audited scenes, with zero dropped physics time. Gravity remains 6.5 m/s² at
  time scale .85; a 1.7 m drop contacted the floor after .867 s, slept and never
  penetrated it (`/tmp/pang_gravity_review_20261201.json`). This is the existing
  deliberately softened animation gravity, not a claim of Earth-gravity timing.
- Independent Codex review and a real tools-disabled Grok CLI design consultation
  both identified unattainable clearing, uncertain-shot penalties and unfair
  two-player layouts. Grok was given a written gameplay/measurement summary,
  not repository access; its full response is preserved at
  `/tmp/pang_grok_review_20261201/review.txt`. Neither reviewer claimed to play.
  Accepted: achievable objectives, meaningful variety, uncertainty retries and
  equal starting conditions. Rejected: fixed six-target clearing with five shots
  and replacing shared physics with prerecorded destruction clips.
- PANG now rewards the first verified hit on each new item (+50); five different
  items complete the stated challenge (+500 once). Structural window/frame parts
  need not all be destroyed. UNKNOWN spends no ammunition, grants no points and
  preserves the combo; MISS still costs a shot/resets it. Miss/uncertain result
  dwell is shorter, with physical protected windows unchanged. Nonterminal metal
  damage says BULA rather than KROSSAT; active dented items count as affected.
- Two players receive the same authored room/items/positions, reset into distinct
  identities and clean damage state. The HUD uses separated rows. Optional glow
  context now uses the newly presented shot token and current stable region
  snapshots; old pre-damage silhouettes cannot become a fresh reference.
- Nine new gamefeel regressions passed, including normal P1→P2 handoff, same-item
  scoring, last-attempt UNKNOWN, RGB-only motion, grounded aquarium transition,
  and renewed glow-context snapshots. This is software contract coverage, not
  new projector/camera validation. All 117 gamefeel/household/physics/desktop/
  physical-query/glow/trench-prop tests passed (106.886 s), logged at
  `/tmp/pang_final_review_suite_20261201.log`. The independent final code
  review found no remaining blocker in these changes.

## 2026-12-01 — Smooth PANG prop edges and repair lamp presentation

- Reviewed the seven actual room renders and their broken-ceiling-light states.
  Dynamic GLB props had binary colour edges against Cycles-filtered architecture.
  Their colour pass now resolves up to 4x MSAA using premultiplied RGBA (2x on
  software renderers). The single-sampled R32F part-ID pass remains at actual
  game pixel centres; IDs, physical XY and frozen-query mechanics are not
  derived from blended colours.
- Shade interiors now use the visible face normal. Released parts inherit their
  instance's shade tint (the black living pendant previously became pale when
  detached). Broken bulb/TV/monitor fragments no longer retain emission, and
  intact electrical surfaces lose emission when their required parts fail.
- The shared GLB loader exposes existing roughness/metallic values without
  changing its draw contract or trench shading. PANG uses them for subtle
  material highlights. This is lightweight presentation, not a full PBR renderer.
- Seven-room window/ceiling simulated-hit previews passed at
  `/tmp/pang_aa_materials_final_20261201/`. A real-render regression checks
  fractional edge coverage, a detached black shade retaining its colour and
  a broken bulb's displayed brightness falling. No physical accuracy claim.
- Initial same-size software reaction benchmark (24 frames per case, llvmpipe)
  showed 4x AA added about 7–9 ms per measured frame on average. Software
  rendering therefore uses 2x; hardware rendering retains 4x. Baseline evidence:
  `/tmp/pang_aa_perf_before_20261201/`; initial 4x evidence:
  `/tmp/pang_aa_perf_after_20261201/`. These are presentation-cost checks,
  not whole-application/GPU/projector accuracy/performance certification.
- All 96 household/physics/desktop/physical-query/trench-prop regressions passed
  (83.893 s): `/tmp/pang_aa_final_regressions_20261201.log`. The final software
  AA fallback is also covered by focused lamp and seven-room frozen-frame tests
  in `/tmp/pang_aa2_final_tests_20261201.log`.

## 2026-12-01 — Remove PANG animation stalls

- Profiling twelve forced kitchen reaction frames found 8.207 of 9.176 seconds
  in 888 JSON round-trips of caller-owned prop definitions. RoomMeshes now owns
  one definition copy per kind; the shared catalog/instance state stays separate.
- Keep framebuffer RGBA premultiplied and composite with SDL's matching blend
  mode, and read a single R32F part-ID channel instead of four. Seven-room
  before/after screenshots differed by at most one 8-bit colour step; simulated
  visible window/lamp hits still passed in every room.
- Cache unchanged settled meshes; include actual intact fish animation in the
  cache key, but stop advancing released fish metadata. Fixed/protected frames
  retain ordinary immutable visible-part HitShapes. Detector policy is unchanged.
- Engine contact impulses now avoid repeated tiny vector allocations. All mesh
  samples still determine penetration; at most four well-spaced real contacts
  solve impulses, preventing dense coplanar meshes from multiplying work. The
  fixed 120 Hz step, gravity, time scale, floor/shelf geometry and debris count
  are retained. Dense rotating glass lands without penetration and sleeps.
- New reproducible benchmark: `python3 -m automation.pang_room_performance
  --output /tmp/NEW_RUN --window --frames 120`; optional `--baseline-ref ed573a3e`
  loads the prior presentation code in that benchmark process only. Tests use
  simulated hits and a fixed animation clock, not a physical detector accuracy
  measurement or a full camera/audio workload FPS certification.
- Desktop GTX 1070 run `/tmp/pang_perf_desktop_scalar_final_20261201/` measured
  median frame costs 8.6 ms (window), 28.8 ms (39-piece aquarium), 22.4 ms (lamp).
  Aquarium contact bursts remain heavier (p95 71.6 ms); no constant-60-FPS claim.
  The final support lookup also avoids per-sample dictionary/list construction.
- All 87 asset/game/physics/desktop/physical-query regression tests passed
  (87.076 s), including unchanged warm-render part IDs and protected-frame
  pixel freeze. Log: `/tmp/pang_perf_final2_regression_20261201.log`.
- A final desktop screenshot check could not certify visible presentation: its
  intro capture contained the desktop wallpaper rather than the test window,
  even after requesting focus and explicit X11. Runs are preserved at
  `/tmp/pang_perf_window_x11_final_20261201/`. This is not recorded as a pass;
  the earlier SDL presentation fix remains unchanged. Benchmark window mode
  now records the SDL driver and rejects dummy/offscreen drivers.

## 2026-12-01 — Fix stale PANG intro in the actual SDL window

- Reproduced Enter advancing PANG to live while the real desktop window kept
  showing its intro. The shared EGL mesh renderer conflicted with SDL's hidden
  OpenGL surface presenter; buffer-only/dummy-video tests missed the failure.
- App now selects SDL_FRAMEBUFFER_ACCELERATION=0 before initializing its CPU
  surface window. EGL prop rendering is retained. This is process-local display
  setup, with no change to physical coordinates, calibration or detector policy.
- GameScene respects a game's explicit mouse-hit readiness. PANG accepts mouse
  shots only while live and without an active shot; menus/results do not shoot.
- Added an opt-in real-window regression that posts Enter through the scene
  wrappers, then compares actual desktop pixels with intro/live buffers. It
  passed at `/tmp/pang_sdl_presentation_final_20261201/` with normalized image
  errors below 0.002. This validates desktop presentation, not physical accuracy.

## 2026-12-01 — Photographic camera rooms and shared mesh presentation

- Rebuilt the living room from the previously discussed Hemnet reference: an
  interior camera, floral wallpaper, charcoal sectional, round oak table,
  curtains and pendant. All seven rooms now use native Cycles-rendered
  architectural plates (`photo_*.blend/png`) with axial fixed-scene depth.
  Reference photos informed original geometry; photo pixels are not shipped.
- PANG draws shared GLB props with the existing trench model loader through an
  offscreen EGL renderer. Visible part IDs produce ordinary engine HitShapes;
  fixed scenery and nearer meshes occlude rear surfaces. The existing
  ObjectManager, protected shot windows, PropEffects and DebrisPhysics retain
  damage/measurement authority. Fragments use their real 3D transforms.
- Camera profiles use engine calibrated range projection. The 40–100 m UI is
  explicitly labelled room scale: an apparent-range reference plane, not the
  physical location of the wide-angle architectural camera. Models, supports
  and physics remain metre-scale. Legacy front-view layouts remain available
  as authoring data in layouts.json.
- Layered support contacts prevent lower-shelf fragments from jumping onto an
  upper shelf. Fixed furniture remains intact. Desktop preview bypasses only
  projector gamma brightening; projector rendering retains its saved gamma.
- Validation uses software rendering and simulated game hits, not physical
  camera/projector accuracy measurements. Seven-room simulated window/lamp
  checks passed in `/tmp/photo_rooms_final_20261201_C/`; all 85 regression
  tests passed (88.496 s). Regression output is
  `/tmp/photo_final_85_regressions_20261201.log`.

## 2026-12-01 — Distinct furnished PANG rooms and destructible fixtures

- Replaced the seven near-identical room layouts with room-specific furniture,
  original patterned wallpaper/panelling, kitchen/bathroom tile, curtains, rugs,
  floor joints, skirting and ceiling attachment points. Real interior photographs
  informed the layout/material choices; their images are not shipped. Native
  architecture is saved separately in `assets/props/home_rooms/home_rooms.blend`.
- Furniture tops retain metre-scale support bounds: coffee table 1.50 x 0.70 m
  at 0.42 m; dining table 1.80 x 0.90 m and desk 1.70 x 0.70 m at 0.74 m.
  Floor footprints exclude fixed furniture, and large props have suitable bays.
  Spawn checks use the static scene depth to avoid painting through furniture.
  Optional kinds without a legal on-screen placement are excluded from later
  attempts; backtracking uses actual candidate counts. Real scale is retained.
- Added seven shared props to the original hundred: four ceiling-light designs,
  extractor hood, basin with metal mixer tap and a ceramic toilet. These are
  omitted from the background plates and instantiated by the game. Shade/glass
  damage switches off only that lamp; ceramic fragments and detached metal parts
  use the existing queued engine physics. Toilet bowl failure also releases its
  attached seat/cistern. Large furniture and architecture remain background.
- Debris uses the same finite table/shelf/bed/sofa heights as the furnishing
  manifest. An optional fixed-scenery mask hides rear fragment sprites using
  component-centre depth. This remains a sprite/heightfield approximation, with
  no body/body or wall collision solver and no authority over measured shot XY.
- Software validation: 71 regression tests passed (107 model resources/actual
  GLB bounds, three views, visible shapes, per-instance fixture damage/lights,
  furniture contacts, four layout seeds per room at 50 m, 40/100 m layouts, plus
  existing prop physics and physical-query contracts). Seven real PANG room
  previews with simulated window and ceiling-lamp hits passed; each broken
  lamp lost its light while other room lights stayed unchanged. All 107 regular/damaged GLBs were
  also loaded/drawn through the trench adapter using offscreen llvmpipe; this is
  software rendering, not GPU performance or projector/camera validation.
  Logs and review images: `/tmp/home_room_redesign_20261201_VZYWTh9c/`.
- Original hundred packed prop assets were retained while the seven new fixtures
  were finalized/depth-baked. The build marker is republished after validation.
  Detector behavior, SHADOW policy, saved calibration and local AI settings are
  unchanged. No physical accuracy improvement is claimed.

## 2026-12-01 — Recover from a retained but invisible HDMI projector

- The actual NVIDIA/XRandR desktop still reported HDMI-0 at 1024x768+1920+0
  alongside the primary DP monitor even though startup calibration found no
  projected markers. Display-count availability alone therefore selected an
  invisible window at the saved projector position (2135,95).
- A failed startup projector calibration now enters desktop preview, centres
  the existing SDL window on display zero, shows the pointer and disables
  physical scanning/reference waits. Later automatic window-move calibration
  requests stay skipped in preview, so recovery does not repeat marker screens
  or swallow keyboard/mouse events. The saved calibration is retained. A
  successful projector startup remains on the projector. Explicit
  `SKJUTBANA_DESKTOP_PREVIEW=1` bypasses the projector attempt entirely.
- Validation: 11 desktop regressions plus 127 existing precision/calibration,
  object-readiness and trench tests passed, as did the display-guard assertion
  selftest. The new cases cover retained HDMI + failed calibration, stable
  desktop recovery, successful physical startup and explicit preview override.
  Logs: `/tmp/retained_hdmi_tests_20261201_hox3y55y/`.
- Also exercised normal `python3 main.py` against the real retained two-display
  topology: seven camera frames yielded no marker fit, then desktop fallback
  occurred. XWinInfo confirmed the mapped 800x600 game window at (560,240),
  fully inside the primary 1920x1080 monitor. Runtime PANG logs subsequently
  showed mouse-simulated gameplay. This verifies window/input recovery, not
  physical hit-detection accuracy. The app was left open for the user.
  Runtime log: `/tmp/skjutbana_hdmi_recovery_20261201.log`.

## 2026-12-01 — Manual startup without a projector

- App startup uses the calibrated SDL display slot only when its saved display
  topology is available; otherwise display zero is selected and the kept-alive
  SDL window wrapper centres the window on that screen. No saved projector
  position is restored into a missing desktop area. A calibrated projector-only
  installation remains supported when its sole display geometry matches.
- Desktop preview skips automatic ArUco runs before they move the window or
  drain keyboard/mouse events. It leaves the saved physical calibration intact,
  disables physical scanning and optical reference waits, and keeps normal
  simulated mouse input. Mouse game XY now uses the requested window point
  directly, independent of homography/lens round-trip error; physical XY is
  unchanged. DisplayGuard returns to preview on disconnect and restores the
  projector position/calibration request on reconnect without fighting ordinary
  deliberate window moves.
- The separate trench bridge receives an explicit desktop-preview flag: it starts
  normal mouse/keyboard gameplay instead of waiting for camera adjudication.
  The host ignores microphone shots in that mode and does not prepare optical
  hole detection; projector startup retains the existing physical bridge path.
- Validation: 8 desktop regression tests, the display hotplug assertion selftest,
  and 127 existing precision-flash, physical-foundation, object-readiness and
  trench tests passed. The desktop tests include actual App initialization on an
  SDL dummy display with hardware services mocked, first-display placement and
  keyboard/mouse events surviving the skipped calibration. Hardware projector
  reconnection itself was simulated, not physically exercised.
  Logs: `/tmp/desktop_fallback_20261201_7vknorla/` and
  `/tmp/desktop_app_start_20261201_final.log`.

## 2026-12-01 — 100 household props and calibrated PANG rooms

- Authored two sets of 50 distinct household object types under
  `assets/props/home_rooms/`: native `home_props.blend`, shared metre-scale GLBs,
  three 2D views per kind, per-part sprites, exact GLB-derived view depths and
  mesh-contact vertices. Views/color choices are not counted as new objects.
  Contact sheets show all 100; physical dimensions come from actual rest GLB
  vertices, not rotated object bounding-box corners containing empty space.
- PANG now selects seven furnished room types: living room, kitchen, bathroom,
  bedroom, study, hall and utility room. The existing engine range-projection
  functions use calibrated wall/viewport dimensions and each object's fictional
  depth. Default room distance is 50 m, adjustable 40..100 m in the intro.
  Support bounds reject shelf/table overhang; actual mesh minima put objects on
  surfaces. Static room depth permits reprojection when distance/calibration
  changes. Fixed room structures remain separate from loose breakable targets.
- Reuses GameObject/ObjectManager identity, durability, structural reactions,
  shot snapshots and deferred PropEffects. Surface scars use the supplied 2D XY
  only after the protected query closes. Depth-aware 2D composition keeps hidden
  intact parts available for later reveal. Lights depend on functional parts;
  3D transparent GLB primitives render after opaque geometry without depth writes.
- Window glass has twelve irregular local regions across two panes. A hit releases
  only its region (two/three bounded shard groups), once; other regions remain
  intact. TV/monitor/lamp damage removes the corresponding light/emission.
  Aquarium glass releases 24 planar shards, three fish and twelve spill drops
  (39 bodies). Fish swim only between protected measurement windows, then fall
  and flop briefly; water drops flatten on floor contact. This is a finite visual
  reaction, not a fluid-volume simulation or a repeating particle emitter.
- Mesh contacts and an interior vertex-based centre of mass keep thin fragments
  stable on the actual floor. Box inertia and ground-only collisions remain
  approximations; no debris/debris or wall solver was added. Planar 2D fragments
  now follow their 3D plane and foreshortening, using another authored view when
  the source is edge-on. Volumetric sprite rotation remains an approximation.
  Flat shape unions allow up to 64 visible components, preserving empty gaps
  behind a fan guard rather than replacing them with a filled hit rectangle.
- A manifest-matching `ready.json` selects only a complete pack. Exports invalidate
  that marker; game entry reloads asset caches so a previously cached field-only
  catalog cannot hide newly built household kinds. Legacy PANG art remains the
  fallback while a pack is incomplete. Native recipes preserve other scenes and
  bind each generated scene's own material names when rebuilding in Blender.
- Validation: 159 selftests passed (10 household plus the existing 149 prop,
  trench, scene-hit, object physical-query/readiness and soldier-rig checks).
  Two consecutive raw pack builds produced byte-identical catalogs and retained
  full-size authoring frames. All 100 GLBs drew through the real prop OpenGL
  adapter offscreen using llvmpipe (software rendering, not GPU timing evidence).
  All seven PANG room layouts passed simulated mouse window hits through the
  normal scoring path; the aquarium's 39 bodies reached the floor, settled,
  released only once and stayed unchanged during frozen rendering.
  Artifacts: `/tmp/home_final_validation_20261201_ajn82fi1/`.
  A separate game-entry lifecycle check passed the published factory selection,
  G-mode toggle, 45 m distance change and pixel-identical waiting frames:
  `/tmp/home_game_lifecycle_20261201_8pluguye/`.
  The final furniture-only placement update for TV/aquarium/monitor was rechecked
  with all 10 household tests and the seven-room scoring preview:
  `/tmp/home_placement_validation_20261201_b_w0w9xc/`.
  These are software checks, not new projector/camera physical accuracy results;
  the new room art, calibrated distance presentation and small regions still
  require physical validation before any physical accuracy improvement is claimed.

## 2026-11-30 — Shared field/range props and engine debris physics

- Added 34 project-authored shared prop types at `assets/props/trench_field/`:
  field lantern, green bottle, supply crate, beverage can, food tin, sardine tin
  and multipart teddy; ten new field types are washing machine, jute/olive/paired
  sandbags, wooden/steel/compact ammunition boxes, jerrycan, radio and enamel bucket.
  Native Blender source, GLB models, punctured/dented can
  variants, 2D part silhouettes and fragment sprites come from the same meshes.
  The further 17 daily-life types include water containers, thermos/mug/pot,
  ration pouch, toolbox with loose tools, first-aid bag, backpack/bedroll/helmet,
  battery box, work lamp, wooden bucket, plastic basin, cardboard box and wire spool.
  `catalog_preview.png` shows all types; all are visible in the native Blender scene.
- Reuses GameObject/ObjectManager damage, entity/part ids, generations and
  structural reactions. `spawn_prop` creates unique mutable instances; a broken
  lantern never changes another instance. `PropEffects` queues terminal damage
  and releases parts only when the game explicitly closes its protected window.
- New opt-in engine `DebrisPhysics`: metre/Y-up oriented boxes, fixed 120 Hz
  stepping, gravity, rotation, ground impulses/friction and sleep. 2D sprites and
  3D node matrices consume the same bodies. Ground-only collision is intentional;
  this version does not simulate debris/debris or wall collisions. Body budgets
  and stalled-renderer dropped time are explicit. No detector/hit owner added.
- Lantern exports a punctual light; `active_prop_lights` binds emission to that
  instance's intact globe/frame. 2D presentation includes the same light state.
  Crate damage detaches individual boards/lid, preserving the frame. Teddy limb
  damage drops that limb and the rest as one compound body. Cans use perforated/
  dented meshes, not glass shatter. Glass uses bounded compound shard clusters.
- Skjutprylar now uses the shared props and physics in its existing shot/score
  path. Legacy log ids remain stable; toilet-roll/duck slots now show bottle/
  teddy. Seven instances have 13 exact part shapes. Debris stops animating during
  live/processing windows; prior rendered query-frame freezing is preserved.
- Asset contours exposed a pre-existing degenerate-edge bug: a repeated polygon
  vertex accepted arbitrary XY. The edge test now treats it as a point. Added a
  miss regression; the historical flat-image registration ambiguity control is
  retained with its original synthetic geometry independently of the new art.
- Software mouse/gameplay smoke passed five distinct hits, score 1175, independent
  other instances, bottle shatter and detached teddy arm. The bounded-shard run
  used 35 bodies: latest dummy-display physics+render median 9.35 ms / p95 20.60 ms;
  this is software DEV timing, not live projector/camera or detector accuracy.
  Artifacts: `/tmp/props_can_smoke_20261130_03/`; shared engine-to-Blender preview:
  `/tmp/shared_props_engine_preview_20261130_04/` (34 types, 116 bodies).
  Fixed the incomplete authoring demo: every type now receives a selected test hit.
  Metal bucket/mug/thermos/pot support relationships keep handles/caps with the
  falling vessel. Wooden bucket staves release the metal parts. Work lamp lens
  damage extinguishes its emitter/light; toolbox lid releases separate tools.
- Daily kit is placed in seeded 3.4/5.6/7.4 m furnishing bays by room purpose
  (bunk, supply, aid, signal), replacing the old baked loose piles. Main-route
  decorations reuse safe existing anchors. All 17 daily types occur in seed
  1944's first 5 km; deterministic inventory yields 927 unique instances overall
  including existing props/lamps, not 927 distinct models. New ground items avoid
  other items/fixed furniture, retain a clear centre lane, and follow actual
  branch floor/board heights. Actual shelf/cot contents have finite support
  rectangles; released parts fall to the lower floor after crossing an edge.
- Skjutprylar presentation now uses gravity 6.5, time scale .85 and 1.8 s result
  time, following user feedback. Actual projector/camera visual review captured
  the slower bottle fall in `/tmp/props_projector_camera_20261130_soft_02/`.
  Earlier failed/blocked demo captures remain separate. Camera review uses one
  CameraManager reader, no microphone or physical-shot pipeline. No physical
  hit-accuracy conclusion follows from these display observations.
- Skyttegrav now places selected small props on existing safe seed anchors and
  replaces existing main-route/tunnel/dugout lamp meshes with individual instances.
  Each frozen frame contains actual presented part triangles and generations.
  World depth blocks props/enemies; falling visible pieces also occlude shots.
  A real pixel-centre mismatch surfaced for small distant triangles and is fixed
  in the prop projection (no expanded collision margin). State survives chunk
  eviction/revisit; active physics/mesh caches stream locally, offscreen piece
  poses sleep outside the active set. New matches reset generations safely.
- Camera bridge records structured `scene_hit` outcomes (enemy/prop/background/
  miss/unresolved) with unchanged measured XY, separate from enemy kill scoring.
  It now applies prop damage after closing the frozen query. Frozen projected
  prop circles are secondary search regions; eligible enemy candidates retain
  first priority. This changes region eligibility only, not thresholds or model/
  experimental flags. Offline two-hole fixtures test priority and unchanged XY;
  no physical measurements yet validate this added secondary region scope.
- Actual GTX 1070 runtime smoke passed lamp-globe and washer-glass simulated
  mesh hits, light extinction and subsequent debris rendering, four viewpoints:
  `/tmp/trench_props_runtime_20261130_06/`. This is real GPU rendering with
  simulated hits, not physical-camera accuracy validation.
  Follow-up daily-kit runtime review rendered all four furnished room purposes
  (bunk/aid/supply/signal), including real shelf/cot placements, with the same
  two successful simulated hits: `/tmp/trench_daily_runtime_20261130_02/`.
  Native Blender review confirms both light powers reach zero after damage and
  visible bucket/mug handle attachment drift stays below 0.000001 m.
- Remaining baked movable decorations are listed in `PROP_INVENTORY_2026-11-30.txt`.
  Large cover crates need coherent cover/nav conversion; older food litter and
  old sandbag piles remain candidates. Dugout loose piles, shelf/cot contents,
  rear appliance and main-route wire spools now use explicit shared props.
  Background cars, houses,
  trees, walls and doors are deliberately excluded. All old items have NOT been
  silently converted just because equivalent catalog models exist.
- Fourteen prop/physics checks, eight EGL/3D checks, five offline scene/priority checks,
  24 trench camera/bridge checks, 43 OBJECT query checks and 43 readiness checks
  pass at this checkpoint. Native source includes an engine-sampled damage demo.
  Physics remains floor/support-only, without body/body or wall contact; prop shadow-map
  casting and dynamic support chains remain outside this version. Existing
  soldier/detector work and AI settings are preserved. User authorized a local
  commit on dev after final validation; local AI settings are excluded.

## 2026-11-30 — Skyttegrav soldier visual/rig revision

- Reworked the existing CC BY tactical skin in live Blender as a contemporary
  Russian infantry visual: green digital camouflage, covered ballistic helmet,
  subdued sleeve flags, dark boots and a curved-magazine AK-style visual prop.
  The existing `tactical/soldier.glb` path now contains this revision.
- Welded duplicated source seams before subdivision, smoothed fabric/weights,
  narrowed the bowed rest-leg mesh, and fitted continuous knee/ankle weights.
  Native editable model: `assets/games/infinite_trench/3d/authoring/russian_infantry.blend`.
  It has anatomical bone pivots/hierarchy and a 576-frame preview baked from
  the game palette: idle/walk/run, weapon raise, aim/recoil, prone/get-up and
  the runtime fall/released rifle. The runtime keeps its 16 slots.
- Fixed a segment-rotation bug in `skeletal_pose._matrix`: `_orientation`
  previously compared anchor/tip displacement vectors rather than bind/posed
  limb directions. Linked leg endpoint tests now pass. Tactical locomotion has
  separate support/swing phases and corrects asymmetric boot yaw at rest too.
- Tactical prone/kneeling previews now retain their posture through the wrist
  and leg solves; prone head looks forward. Weapon raise reaches sight height,
  the firing preview recoils, and dying arms relax after releasing the rifle.
  The Blender get-down/get-up transitions are demonstrations, not new AI actions.
- Follow-up after operator review: independent world-space pose blending caused
  head/chest intersections and separated arm joints during transitions. Tactical
  blending now interpolates parent-relative joint transforms; dying arms relax
  earlier and downwards. The demo was rebaked and intermediate get-down/get-up
  and fall frames inspected from side and three-quarter views. Prior BLEND is
  preserved at `/tmp/trench_animation_fix_20261130/before_fix.blend`.
- Foot follow-up: replaced prone boots' 180-degree yaw with ankle extension;
  runtime death now solves connected leg chains to heel support on the existing
  ground plane. On the flat preview plane the sampled settled heel gaps are
  0.0176/0.0113 m (previously ~0.327/0.329 m); prone toe gaps 0.0230/0.0095 m.
  These are model-space support checks, not physical detector measurements.
  Prior native scene and final samples: `/tmp/trench_foot_fix_20261130/`.
- Validation: twelve rig tests and 23 existing trench polish tests pass, including
  61 blend fractions and 91 fall samples checking elbow/wrist attachment;
  game GLB loader and both shaders initialize under software EGL (llvmpipe).
  Geometry is ~7.05 MB resident / 13 material batches; no live GPU/FPS or
  projector acceptance claim. Blender motion/contact appearance was inspected.
  Detector experiments and local AI settings were preserved; no commits.
- Integrated as the default tactical renderer/model at the existing startup
  path; startup log identifies the modern Russian soldier. Actual runtime
  colour and shadow draw calls pass for walk/aim/fire/prone/dead under software
  EGL. New sessions load the model automatically; an already-running game must
  restart. Prone remains available in F1 pose lab, without new AI decisions.

## 2026-11-29 — Trench lenient surface-change pilot (default OFF)

- `SKYTTEGRAV_LENIENT_CHANGE=1` adds an experimental fallback only after NO_HOLE.
  It compares bounded photometric local-contrast intervals across consecutive accepted
  shot observations, accounts for every PRE frame, requires a >=12 DN closed change
  strictly inside a frozen hit part, and abstains on ambiguity. References/missing
  observations clear history. Scan references are never compared to muzzle flames.
- Output is CHANGE with measured camera/game XY; the existing game-owned frozen
  ray/mesh verdict remains authoritative. No snapping to target centres or direct awards.
- Offline real2: the two operator-confirmed high misses remain rejected; one late
  candidate at (282.8,295.8) is added, the other suspected late hit still abstains.
  Real1 adds two provisional image-proxy matches. No independent board-photo truth.
- 33 negative controls / 14 actual fallback challenges: zero additional lenient
  emissions. Four additional synthetic positions match GT. This is DEV/control
  evidence, not a demonstrated physical false-positive rate or automatic promotion.
- Replay now joins unique accepted frozen-frame contexts, records negative labels,
  handles historical flash versus native scan windows, and invalidates lenient
  history across untimestamped legacy reference boundaries. Per-shot results for
  all recordings: `/tmp/trench_lenient_20261129/NOTES.md`.
- 23 trench selftests, py_compile and diff checks pass; real2 default-OFF results
  match HEAD excluding timing. No hardware/TCP, AI-settings changes or commits.

## 2026-11-29 evening — Trench real-shot recall experiment (default OFF)

- Added timestamped-reference and calibration-timeline support to the offline trench replay,
  plus explicit image-proxy labels and canonical camera coordinates in replay diagnostics.
  The real session reproduces 12/12 live shot status/XY decisions and all 16 frame counts
  including four references. Its log has 4 HOLE / 8 NO_HOLE, not the preliminary 5/7 estimate.
- Manually inspected lit composites/crops: seven provisional visible-change labels (four high,
  three medium), five unresolved shots. This is not board-photo truth; an unexplained board-state
  discontinuity at the second startup prevents continuity assumptions across that boundary.
- New opt-in `SKYTTEGRAV_DETECT_COMPACT_WEAK=1` supplements weak score >=12 only with a small,
  closed half-height reference-change component (<=64 camera pixels at this rig). Existing
  MIN_SCORE=20, lit-dip gates and all strong decisions remain unchanged; default is OFF.
- DEV image-proxy matches 3 -> 4 of seven, with the same one unmatched emission. Synthetic
  partial-reference controls: 34 -> 40 GT matches / 54 logged events, one existing restart
  error unchanged; no new wrong emissions observed. This is not independent physical validation.
- Unconditional score reduction, smaller core, lower lit-dip and whole-frame brightness
  selection did not meet the evidence/safety goal and were not enabled. Further real shots
  with independent board photos are required before promotion.
- Report, crops, frozen labels, source snapshots and reproducible final replay outputs:
  `/tmp/trench_real_recall_20261129/NOTES.md`. No hardware/TCP, settings changes or commits.

## 2026-11-29 — Skyttegrav: offline polish before physical pilot (uncommitted)

- Added a hardware-free replay of `FlashHoleFinder` over recorded MJPG acquisition frames.
  The old recordings lack timestamped reference maps/frames: results are explicitly
  `PARTIAL_REFERENCE_HISTORY`, not end-to-end or physical validation. App18 reproduces
  all 34 status/frame counts and the 17-correct/1-wrong totals; its restart error XY
  differs because the death-screen reference is missing. App17 is not a faithful live baseline.
- Removed the 8-game-pixel known-hole veto, retaining the existing novelty/contrast gates.
  App18's last ten replay shots improve from 5 correct/1 wrong to 6 correct/1 wrong;
  three weak/overlapping holes remain unresolved. No thresholds or rewind changes.
- Bridge now acknowledges accepted shots and reference timing over its existing stdout/stdin;
  startup/restart requires a camera-approved reference on a live scene. Generation guards
  discard stale work, death-screen references are blocked, reference frames are recorded,
  and gameplay waits while the reference is pending. Needs a projector integration check.
- Camera verdicts retain the accepted frozen frame rather than a later presented frame.
  Added lookup-reason/frame-time logging. The aimed/frozen silhouettes differ substantially
  on some shots; old logs cannot reproduce mesh occlusion. Rewind remains 0.28 s.
- Exact streaming top-two brightness calculation replaces sorting: 54 replay decisions and
  candidate lists match the old-sort/no-veto arm. Sample ROI median 154 -> 6.5 ms for
  this operation. A shorter 0.8 s POST window produced new errors and was rejected.
- 13 new regression tests, hit-freeze and source-recording/window selftests pass; changed
  Python files compile. Report and raw replay results: `/tmp/trench_polish_20261129/NOTES.md`.
  `/data` is outside this execution environment's writable roots; no camera/projector/API
  was accessed. Existing `content/ai/settings.json` changes were preserved untouched.

## 2026-11-27 — Local voice control, default off pending Jimmy's spoken test

- Separate `voice/` worker uses explicit Kinect Pulse input, Vosk wake word **Spelet**, then
  CPU/int8 Whisper Small on cut utterances. Nice +10, two inference threads, bounded queue,
  whole-utterance matching and a 30-second window extended only by accepted commands.
  Camera microphone remains the Pulse default; optional fallback never changes it.
- `src/engine/voice_control.py` validates current scene/phase/selection revision, age and
  pending measurement before dispatch through existing scene keys. No score correction,
  undo, hit creation or manual confirmation commands. Exit always asks Ja/Nej; Back never
  exits a game/root menu. Games explicitly opt in. Operator privilege requires keyboard.
- Settings → Röststyrning contains toggles and eight short rehearsal pages within 800×600.
  Dart feedback stays in the cabinet, freezes during measurement; rules feedback occupies
  space beside the title. Help is paginated. Other live games still need reserved feedback
  regions (currently intro/end feedback only); lab/AI/3D IPC/text entry remain unsupported.
- All eight existing regressions pass, including dart_combo: 144 setups, 682 seconds.
  `automation.voice_selftest`: 14 tests, including real dart score invariance and noisy-mic
  segmentation. Small/base/tiny and full-stream segmentation replay were measured separately.
  No false commands in recorded traps, but weak/quiet speech remains unreliable. Recordings
  contain no wake word or ja/nej samples; no acoustic positive validation is claimed.
- Named menu commands stay disabled until genuine positive spoken samples exist. Small
  remains the default after the model comparison. Feature remains off pending live rehearsal.
- Swedish report: `codex_voice_report.md` in Claude's scratchpad. Reproducible logs, images,
  recordings evaluation, performance and isolated patch: `/tmp/codex_voice_20261127/`.
  No detector/measurement changes, no default source change, no AI-settings change by Codex,
  no staging/commit/push. See report for CPU/fps/peak numbers and remaining limits.

## 2026-11-27 (evening) — Dart: computer players, play the round to the end, draws, 3 setup pages, rules page

- **Computer players** (engine `src/engine/virtual_shooter.py`, opt-in).
  - The game aims like a sensible player: `rules.Game.aim_target()`. The landing point is aim + Gaussian scatter.
  - Levels Nybörjare/Hobby/Pub/Klubb/Elit = sigma 45/30/20/12/8 mm. Simulated 3-dart averages: 22/30/42/68/88.
  - "Jämn match": the spread follows the humans' measured average, shrunk toward Pub with 15 pseudo-darts.
  - Computer darts are never camera hits, are logged as `[DART] cpu` (aim, sigma, seed) and are drawn as they land.
  - A real shot during a computer turn shows "Vänta!" and is not counted (Codex found and fixed the non-simulated hit path).
  - No marking pause after a computer turn. The humans' next turn gets a full reference.
  - Wall tests: computer vs computer, a full 501 in 1.9 min. Human (projected dots) vs computer to the end.
- **"Spela klart omgången"** (`Options.equal_turns`, default on).
  - Going out gives `checked_out` and "sista chansen" for the rest of the round.
  - Several finishers: fewest darts in the final turn wins. Equal darts give `leg_draw`, and the leg is replayed.
  - Off = official rules, the first to finish wins.
- **Högsta poäng:** an equal top score is a draw (`game_drawn`, "Oavgjort! …"), not "player 1 wins".
- **Setup in 3 pages** (Spel / Spelregler / Mätning och tavla, ≤ 8 rows each). Rules page with R or the "Regler" row, only outside play.
- **Codex wall verification:** 20 games + a targeted retest, 164/173 projected darts correct, 5 GUI/logic fixes.
  Report: `codex_dart_report.md` in Claude's scratchpad; patch: `/tmp/codex_dart_20261127/`.
- **Selftests:** dart_rules 3125, dart_game 34, dart_combo 144 setups (with computers and draws), virtual_shooter 3.
- **Open items** (TODO.md): colours/contrast; "Miss" without "?" on hole-in-hole (wait for real shots).

## 2026-11-27 — Dart wall matrix: GUI and computer-turn input fixes

- Completed 20 covering wall-test games plus one targeted three-dart recheck; eight reached game over, including
  an X01 match with a drawn leg and "sista chansen". Six games completed without the computer-input defect below;
  the two earlier affected computer matches remain explicitly recorded as failures before the fix.
- Five fixes confined to `content/games/dart/`: readable two-line setup help; visible turn summaries during pauses
  with wrapped banner text; non-overlapping six-player Cricket rows; rejection of camera input on computer turns
  with a readable three-second warning; double-in summaries exclude unopened darts from counted points.
- The computer-input defect was reproduced through projected shots: a non-simulated HitEvent could open a pending
  human dart during a CPU turn, counting Miss? or 6? against the computer. The corrected six-computer Hobby Cricket
  game finished after 245 virtual darts with one rejected shot and zero camera-scored darts.
- Camera rechecks cover all three setup pages and the rules page for every mode, BUST, leg/match wins, a drawn leg,
  last chance, marking, CPU play and the warning. Double-in recheck: 20, D20, T20 leaves 201 from 301 and displays
  100 points; the unopened 20 displays zero points.
- Projected scoring probes: 164/173 matched commanded fields. All nine mismatches reused exact dot coordinates;
  one was marked ?, eight were automatic Miss. This is a projected harness result, not physical-hole accuracy.
  All 377 virtual darts reproduce from their logged seeds/aims/spreads with matching classification.
- All eight requested selftests pass: dart_rules, dart_game (34 checks), virtual_shooter, dart_combo (144 setups),
  hit_freeze, onset_core, illum_assist and dart_real_eval. Dart test loaders now register their modules like the live
  loader; combo explicitly renders each mode's rules page, exposing a previously intermittent test-loader failure.
- Swedish report: `/tmp/claude-1000/-home-jw-skjutbana-skjutbana/f898261c-b5ff-40a2-83e5-e20ba899e25b/scratchpad/codex_dart_report.md`.
  Logs, camera images, baseline and final test results, isolated change patch and validation: `/tmp/codex_dart_20261127/`.
  No detector, measurement threshold, palette or AI-settings changes. App left in menu with test holes cleared and
  501 / two humans / double out / mark 0 / move 0 / equal turns on / hints on restored.

## 2026-11-27 (afternoon) — Dart verified for play tonight; cricket table; Balloons freeze checked

- Projected verification (dark room). The test driver now "marks" too: on a turn end that requires marking it removes
  the old projected holes during the pause (Jimmy).
  - 501, 2 players, mark "every player", board moved every turn: 18/18 correct (10 auto, 8 "?" near wires).
  - 501, 3 players, mark "every round", board moved every dart: 20/21. The wrong one was a "?" (0.22 mm from the
    wire, error 0.24 mm, both candidates offered).
  - Cricket, 1 player, optional marking, board fixed: 15/15.
  - Cricket, 2 players: 12/12 and 12/12.
  - All marking pauses worked: known holes forgotten, nudge/reference, next player ready in about 14 s.
- With the room lights on (11:00) the dense witness found only 7/18 projected dots, against about 85 % in the dark;
  the scan still found them. Not tuned: projected tests need a dark room.
- Fixes found through the camera:
  - Cricket marks were scored but never shown: `gfx._cab_model` dropped `marks` and `mode`. The chalkboard now draws
    a marks table (20..15, B; /, X, circled X per player; active player yellow; 1-6 players).
  - The legs target is passed through to the chalkboard.
  - A long chalkboard message wraps to two lines instead of being cut at the edges.
- Balloons hit-stop: `[HIT-FREEZE] start` is logged. It starts on 6/6 shots, about 0.12 s after the peak.
  - Camera snapshots: the frozen picture equals the picture before the shot (0.3 % pixels differ, the noise level;
    3.5 % once the game runs again).
  - Projected dots are still 4/12, because weak test dots (about 10 % darkening) lose the dense top-6 to noise peaks
    (s ~19). This is the known H15 dark-noise limit, not the freeze. Real shots decide.

## 2026-11-27 — Hole in hole (dart): lit photos of known holes + quiet camera changes

- No new hole anywhere on the lit board, but a known hole changed: scored at the old hole's field, always "?".
  A faint change away from old holes is scored there, "?". No change at all stays "Miss?".
- Lit photos: the game exposes its known holes (`illum_watch_points`).
  - The scan measures each one's darkening between the lit reference and this pass (local gain removed). It logs
    `watch` (peak/mass/grown_px), also on the no-shot null control.
  - With SKJUTBANA_ILLUM_SAVE_DIR set (real sessions) it saves before/after PNGs under `holes/`.
  - Floor WATCH_PEAK 0.10 / WATCH_MASS 0.6 is provisional and conservative; derive it from real hole-in-hole
    shots against the null passes.
- Quiet camera changes (onset_core over ordinary frames) when the scan finds nothing:
  - Real 2026-11-26: 2 of the 4 "Miss?" darts showed a change at the bull.
  - Null windows without a shot: 0/15 with any blob.
- Selftests: illum_assist (enlarged old hole vs unchanged, null control), dart_game 11i.

## 2026-11-27 — Onset witness: one shot, several new spots -> the first to darken is the pellet

- `src/engine/onset_core.py` (pure, engine-wide): per-pixel onset in the ordinary camera frames around a shot. A
  pixel "starts" at 30 % of its settled darkening; a blob's onset is its earliest pixel; the earliest blob is the shot.
- Real tape fold (2026-11-26, truth Bull): the hole pixel started at +0.04 s and both flap blobs at +0.114 s.
  Result: Bull, stable for any crop.
- 16 real darts with a single spot: the onset point is noisier than the centroid (median 1.3 vs 0.65 camera px).
  So it is used only with >= 2 spots.
- The scan runs it when it sees >= 2 new spots or a bipolar change and reports `onset`. Dart then uses the earliest
  spot's core as the best estimate; the dart stays "?" and is never automatic.
- Assumes a static picture (darts, frozen games). Selftest `onset_core` (in nightly); dart_game case 11h.

## 2026-11-27 — Tape fold: the hole is the darkest core

- On the real tape-fold dart (Bull scored 25) the pellet core darkened in the first camera frame after the shot
  (+0.04 s). The lifted tape lobe moved a frame later.
- Field check: the core lies in Bull (r 3.3 mm), the same field as the board-audit hole. The scan's change centroid
  (pulled along the flap) gave 25 at r 10 mm.
- Fix: `find_new_holes` now also reports `core_x/core_y` (centroid of pixels >= 70 % of the blob's peak darkening).
  The scan uses the core for bipolar changes and logs the old centroid (`centroid_xy`, `refined: core`), so real
  cases can be checked by the nightly dart scoreboard and kept as training material.
- Selftest: a synthetic fold with a dark hole, a darkened streak and a bright lobe is refined to the hole within 1.5 px.

## 2026-11-27 — Real dart scoreboard, Balloons hit-stop, engine object lighting (SHADOW)

- `automation/dart_real_eval.py` (nightly stage "dart"): every [DART] decision is checked against the board-audit
  holes of its round; truth field from the board position at that dart; manual/K corrections followed. Dart rounds
  are excluded from the object replay (loss_taxonomy).
  - 2026-11-26 real darts: 9 automatic, 0 wrong (5 verifiable). 17 marked "?", 3 wrong (one was the tape fold).
  - XY error vs audit hole: median 0.53, p90 2.79, max 7.41 mm. Real holes are worse than projected dots, so U stays 2.5 mm.
- `src/engine/hit_freeze.py`: opt-in hit-stop with rewind (`hit_freeze = dict(hold_s, rewind_s)`).
  - On a shot the game update pauses and the picture freezes on the frame rendered `rewind_s` (0.28 s) before the
    shot, i.e. what the camera's PRE frames show. The dense render-motion drop is skipped for frozen shots.
  - Balloons opts in. Selftest only so far; the projector was off. Needs a projected test, then real shots.
- Engine object lighting (`illum_assist` mode "objects", content/settings.json `object_light`, default off):
  - The precision level decides (OBJECT/ZONE); games do nothing.
  - After the dense decision window the shot's frozen object shapes are lit flat grey for ~0.75 s (region-less
    games: discs around the strongest candidates) and compared with a lit reference taken at game start.
  - SHADOW only: `[OBJECT-LIGHT]` logs the rule decision next to "would_award". Selftest covers it; projector and
    real verification pending.

## 2026-11-27 — Dart: autonomous test round (projected dots), new settings, fixes

- New settings:
  - "Flytta tavlan" (after every dart = default / after every turn / never). Whole-pixel nudges up to 40 mm,
    bulls spread; quick scan re-reference after a dart, full re-reference after a turn.
  - "Markera mellan turer" (default on): "Markera. Därefter Spelare N", Enter skips.
  - "Prickkontroll vid start" (default on): the engine geometry dot grid, local IDW correction of every dart XY.
- UI:
  - A big score per dart on the chalkboard.
  - K corrects the last dart (candidate dialog).
  - Darts and summary shown only after the turn.
  - "Vänta!" when a shot comes during a pause (never lost silently).
  - Menu preview image.
- Fixes found by testing:
  - The dense witness was dropped after chalkboard banners (off-board changes); the hint glow changed just before a shot.
  - A misplaced "game_over" log after moves.
  - Clipped prepare banner, an infinite font-shrink loop (caught headless), 3-player row overlap, truncated names.
  - One-player turns never "ended".
  - Projector board half-pixel convention: game c = centroid of a pygame circle drawn at c (pixel c-0.5), while the
    renderer centred the board on pixel c. The board is now drawn -0.5 px (0.44-0.56 mm for real holes).
    Camera check: offset moved by about -0.5/-0.6 px as expected. A residual of about +1 px in y with a photometric
    ring-fit method is unresolved; check it with real holes against the board audit.
  - Recurring false scan spots on the wall are remembered (`dart_noisy_spots.json`).
- Projected-dot findings:
  - Test dots give only 20-30 % darkening in the scan (T17/T19 ~17 %, just under MIN_MASS). This is a harness
    limitation, so the threshold was not changed.
  - With whole-pixel truth, error median 0.23 mm, p90 0.6-0.7, max 1.9 mm; U stays 2.5 mm.
  - Automatic decisions across all runs today: 0 wrong. Wrong best estimates were all marked "?".
- Selftests:
  - `dart_combo` (72 setups: all modes, 1-6 players, move/mark/ask/palettes, undo/correct, rendering) is now in nightly.
  - `dart_game` 22 cases.
- App commands (measurement only): `cameraSnapshot`, `cameraToGame`.

## 2026-11-26 — Kinect v1 / PoseWithGuns, step 1: sensor verified (standalone, no gameplay change)

- Xbox 360 Kinect on libfreenect. The ctypes binding `posewithguns/kinect.py` gives colour and depth at 640x480, 30 fps each.
  It also gives registered depth in mm and reads the accelerometer, so upside-down mounting is detected and the images rotated.
- Shares the only USB2 bus with the 4K hit camera: 24.75 vs 24.4 fps with both, no extra gaps (new
  measurement-only app command `cameraStats`).
- MediaPipe Pose runs in its own venv `~/.venvs/posewithguns` (the app's numpy and OpenCV are untouched): 17–35 ms per frame on CPU.
- Ceiling-mounted recording (`/data/skjutbana/kinect_recordings/20261126_poses2_ceiling`): standing and crouching
  tracked, kneeling partly, lying not. A person partly hidden by the door frame was missed. Depth shows people the
  skeleton misses.
- Details: `posewithguns/README.md`, `HARDWARE.md`.

## 2026-11-26 — Dart game (new, `content/games/dart/`)

- 1–6 players (default 2); 301/501/701 (straight/double in; straight/double/master out; legs), Cricket, Around the
  clock, High score; checkout hints plus a softly lit suggested field (setting, default on); chalkboard scoreboard
  on an open cabinet door that alternates sides; the board is placed differently each game (wear history in
  `~/.local/state/skjutbana/dart_board_recent.json`); setup saved between games.  Graphics are in `render_board.py` /
  `render_cabinet.py` / `palettes.py`: 4.5 mm wires (pellet diameter, so a hole never touches two fields) and the
  default palette "Färgstark".
- Physical scale: projected 451 mm board measured 430 x 330 mm on the wall, so the projector stretches x/y and the
  global `viewport_physical_*` settings (90 x 70 cm) are wrong vertically.  Darts uses its own measured scale
  `~/.local/state/skjutbana/dart_scale.json` (px/mm x 0.886, y 1.129 after a second check).  Global settings are
  NOT changed yet (other games use them), but this should be decided.
- Detection (design agreed with Codex): one dart at a time, two witnesses.
  - The dense whole-viewport rule path gives the XY (`hit_precision="HIT"`, no flash).
  - The scan sweep over the board rect only, showing the board's own lit surface (engine opt-in: `illum_assist`,
    `illum_assist_rect`, `illum_assist_surface`, `illum_scan_s=2.2`, `illum_settle_s=1.5`).
  - Automatic score only when both agree within 3 mm AND the centre is >= U = 2.5 mm from every wire.
  - Valid scan + no hole on the board from either witness counts as a miss (Jimmy: off the board = miss).
  - Everything else goes to an explicit operator choice (no default; M = miss, R = re-shoot), and the operator can
    undo (Backspace).
  - Stray shots during a measurement are detected from audio peaks.  `[DART]` log lines carry every decision.
- Engine changes (`illum_assist`): game opt-in and results polling (`results_since`), `reset()` with a generation
  check, reference_check valid only with no blobs, enough lit frames and noise_mad <= 0.03.
- Projected test holes (truth = drawn position; `/data/skjutbana/evaluation_runs/dart_projected_20261126`):
  - Run 5 (final palette and scale): 30 shots, 22 automatic all correct, 8 operator (5 near a wire, 3 new dot on an
    old dot at the bull), 0 wrong.
  - Scan XY error n=83: median 0.53 / p90 1.03 / max 2.16 mm, so U was raised 1.5 -> 2.5 mm.
  - Across all runs: 0 wrong automatic scores.
  - NOT validated with real pellet holes: next is a real round with board-audit truth (start_real_session.sh).
- Selftests `dart_rules` (3117 checks) and `dart_game` (13 flow cases), both in nightly.

## 2026-11-26 — Gentle illumination assist (no flash; SHADOW research, default off)

- `src/engine/illum_assist.py`, `SKJUTBANA_ILLUM_ASSIST=scan|circles` (Jimmy's idea instead of a white flash; no
  alternating stripes - photosensitivity).  `scan`: one soft grey band (level 150, not white) sweeps the viewport
  top->bottom in 1.5 s once per shot; `circles`: soft grey discs fade in/out around the top-3 dense candidates.
  Lit image = mean of frames where the pattern is fully drawn at that pixel (selected by render time), compared with
  the previous lit reference (precision_flash.find_new_holes), blobs below mass 1.5 dropped.  Logs `[ILLUM-ASSIST]`,
  `illumResults` command; never changes an award; shot detection is blocked while a pattern is shown.
- Projected test holes, 5 games x 10 shots + 4 audio-only controls (`/data/skjutbana/evaluation_runs/illum_assist_20261126`):
  run 1 (brightest-frame composite) failed in animated/bright games; run 2 (time-selected) scan 48/50 correct, 0 far,
  but 15/20 controls found residue at earlier holes -> MIN_MASS 1.5 chosen on run 2; run 3 (validation, fixed code):
  scan 48/50 alone, rule 30/50, rule+scan 50/50, 0 far, 0/20 false; circles 24/50 alone, rule+circles 36/50, 0 far, 0/20 false.
- Not validated with real pellet holes (projected dots only).  Costs ~2.5 s of blocked detection per shot.  Selftest
  `illum_assist` (also in nightly).

## 2026-11-26 — Rescue-evidence SHADOW (no gameplay change)

- Offline screen (`/data/skjutbana/evaluation_runs/sprof1_validation_20261126/`): may one extra per-peak evidence
  rescue a weak dense OBJECT candidate (8 <= s < 11) where the rule abstains?  Thresholds chosen on synthetic VAL only.
  Clean on TEST, aug_heldout, real17 and REAL75: `post_tstd >= 1.392` (REAL75 56->59), `s_over_tile_median >= 1.495`
  (56->58), `ratio_next >= 1.373` (56->58).  29 features were screened against the same TEST, so this is a
  candidate, not a validated improvement.  Ranking by s*prof1 was rejected (VAL-selected variants: TEST false/real wrong).
- Live: `src/engine/camera/rescue_shadow.py` logs `[OBJECT-RESCUE-SHADOW] {json}` per OBJECT dense shot (background
  thread after the rule decision; same feature code as offline).  Default on, `SKJUTBANA_RESCUE_SHADOW=0` disables.
  Main-thread cost ~9 ms per shot (8 regions) + ~1.8 ms per POST frame.  Selftest `rescue_shadow` (unit, offline
  equivalence 56/59/58/58, live hook).  Next real round is the independent test.
- Living inventory: `docs/EVIDENSREGISTER.html` (published artifact, updated after changes).

## 2026-11-26 — Task I: automatic REAL-only retraining (offline, SHADOW)

`automation.nightly_real` now labels new rounds first, replays REAL, then runs a
`model` stage using the shared Task H extraction path for every discovered real
session. REAL-only logistic is the declared primary arm; the existing NumPy MLP
is a second arm. No synthetic prior is used. Evaluation is outer real LOSO only;
within each outer training pool, deterministic separate sessions calibrate the
operating point. Those sessions do not fit scaling or coefficients. Object-only
hits/UNKNOWN never become coordinate labels; verified misses provide negatives.
Exact hit labels require the right frozen object and <=2 camera px.

Completed night: `/data/skjutbana/nightly_real/2026-11-26_095509/`.
Full reports/models, fold lineage, data and hashes are also copied to
`/data/skjutbana/models/real_fusion/2026-11-26/2026-11-26_095509/`.
The run includes 11 hit-bearing sessions, 75 labelled hits (38 exact, 37
object-only), 34 verified misses, 20 UNKNOWN and 9,852 candidate vectors.
Identical-shot recorded candidate evaluation gives:

| Arm | Correct / 75 | Wrong object | Coordinate errors | False / 34 |
|---|---:|---:|---:|---:|
| Current rule | 54 | 0 | 2 | 0 |
| REAL-only logistic LOSO | 39 | 0 | 2 | 0 |
| REAL-only NumPy MLP LOSO | 40 | 0 | 2 | 0 |

`recommend_live=false` for both arms: fewer than 200 real labelled hits, fewer
correct outcomes than the rule, coordinate errors in held-out folds, and fold
losses exceeding one shot. The >=8-session condition passes. No live accuracy
improvement is established. These are offline tile/candidate results, not
live-path-equivalent replay or new physical validation.

Primary saved model SHA-256:
`59c827f3a15206a88406a8e9938ca0aa2b975d3f61d51c23b67a6743577de959`.
MLP SHA-256:
`95ceb85f5c7d76eded286c5031b318f81a944ebc42a319e735344e9920fae235`.
All artifacts are SHADOW_ONLY, live_authority=false, runtime_compatible=false.
No live setting, camera/projector, game award or canonical challenger changed.
The night/registry retain frozen extraction/training source snapshots; an additive
`packed_input_sha256.json` pins the one packed camera source without changing the
completed report or models. Future runs include packed sources directly in the
input manifest. LATEST.md shows the primary verdict and reasons.

Six new stage selftests pass (gate, labels, fold/scaler isolation, both learners,
full registry writing/overwrite refusal, LATEST verdict). Relevant feature/fusion,
loss taxonomy 9/9, audit truth 11/11, query/readiness 43/43 each, dense REAL 8/8,
H15 and pair checks pass; the optional recorded parity fixture was skipped.
The actual nightly run used `--skip-selftests` after these targeted checks.
No commit was created. Details: `docs/DENSE_FEATURE_CONTRACT.md`.

## 2026-11-26 — Task H: dense feature parity and session-held fusion (offline)

Completed inventory/consolidation at the existing `dense_peak_model` owner:
shared camera crops, recorded PRE/POST selection, feature assembly and dedupe.
No gameplay threshold, coordinate mapper, active model or game rule changed.
The suspected separate feature equations were **not reproduced**: all 208,800
comparable historical non-augmented vectors match exactly, including the 2,029
exact dense REAL vectors. Actual live SHADOW preparation/collection/scoring
matches offline features exactly on 20 recorded PANG/Ljusjakten shots. The
2,947-entry frame audit also matches (2,927 unique session-shot pairs).

Fresh pixel extraction preserves DEV/VAL/TEST sessions and attempts, regenerates
804 DEV stamp attempts with explicitly new deterministic draws, uses frozen
session calibration, and includes all 110 events from ten real sessions. Full
source/input/stamp/camera hashes, feature AUCs, fold models and reproducible
commands: `/data/skjutbana/evaluation_runs/evidence_unified_20261126_h_02/REPORT.md`.
The failed initial `_01` extraction is preserved. This is **offline candidate/tile
evaluation**, not live-path-equivalent scheduling replay or physical validation.

Synthetic DEV plus exact REAL from other sessions fit logistic models; synthetic
VAL alone calibrates thresholds. Actual VAL score cutpoints replace a coarse
threshold grid; its original fits/results are preserved. Real evaluation leaves
one whole session out. Object-only labels never become coordinate training truth.
The relative radial-profile experiment improves raw-fusion VAL 19 -> 55/822,
TEST 7 -> 15/206 and REAL LOSO 0 -> 2/63, with zero wrong/false on those evaluation
sets. However, REAL LOSO is only 1/26 exact-coordinate correct plus 1/37
object-only correct; 32 verified misses have no awards, 15 events remain UNKNOWN.
DEV has one coordinate error. **No useful live accuracy improvement or all-set
zero-error result is established.** The current rule under these exact labels
has 42 correct real outcomes plus two coordinate errors, not zero strict errors.

Research variant remains SHADOW_ONLY and runtime-incompatible (offline clipping,
margin and relative preprocessing), SHA-256
`cad607c40789e2d94f9beb1622475cbd1992c77f9efe15740cde0907a7fe2c53`.
Existing dense v6aug remains unchanged/SHADOW, SHA-256
`76587bef89b991d94de688376eae8e6f7241699c23df95665555d4e4ebd2a91f`.
No promotion, physical capture or settings mutation. Task H issued no commit
command; concurrent external commit `69ff060` included the loss-taxonomy selector
change. Other changes remain in the working tree. Frozen `--registration` enables
exact input reproduction despite new real-round discovery. Contract, inventory,
legacy diagnostic distinctions and reproduction: `docs/DENSE_FEATURE_CONTRACT.md`.
Relevant feature/fusion, recorded parity, query/readiness 43/43 each, dense REAL
8/8, loss taxonomy 9/9, H15 6/6 and dense pair checks pass.

## 2026-11-25 — Task G: live calibration render-mask mapping (offline)

The default-off render mask now accepts `SKJUTBANA_RENDER_MASK_CONFIG=live` or
JSON `mapping: live_calibration`. It reuses current HitInput calibration through
lens_model (including screen residual poly), with plain homography fallback.
Saved SDL client/window size, position and display index must match. Each query
binds a calibration hash; changes fail closed and clear presentation/sample
history. Crop samples are bounded and cached. Existing lab polynomial remains.

Offline synthetic validation: mask 16/16, OBJECT query 43/43, render history 27/27,
and all 10 lens checks pass. Float32 mapping parity max 0.00003052 client px;
560x400 sample map 1,792,000 bytes / 99.4 ms cold, cached lookup 0.0012 ms.
Complete synthetic 480x320 mask 71.6 ms cold / 1.20 ms median warm. No hardware,
live-path-equivalent replay, detector tuning or physical accuracy claim.
See docs/RENDER_CHANGE_MASK.md for configuration and reproducible selftests.

# Current project state

## Display brightness default 0.5 (gamma) — 2026-11-26 (Jimmy's decision)

Engine-wide display gamma, default 0.5, menu Inställningar > Ljushet (saved as content/settings.json display.gamma;
env SKJUTBANA_DISPLAY_GAMMA for tests; a game's display_gamma applies only without a global setting). Projected test
shots, 10-12 per game, gamma 1.0 -> 0.5: Range 33->100 %, Kompetensprov 67->100 %, ShootDontShoot 42->90 %,
balloons 0->20 %; bright games unchanged or better (Light targets, Can, Physical capture 10/10, Snögubbar); 0 far
awards; all audio-only controls abstained. Physical (real-shot) confirmation pending.

## Offline board-audit temporal truth — 2026-11-25 (Task F)

`automation/audit_truth.py SESSION_DIR AUDIT_DIR [--out FILE]` assigns supplied
NEW board-audit holes using recorded camera darkening onset, causal pre-peak
references and persistence before the next peak. Scanner peak IDs/timestamps
come from audit/session records or `--shot-log`; engine coordinates/awards never
select truth. Raw-audio fallback provides explicitly local opportunity IDs.
Default output is the new `ground_truth_audit.jsonl`; existing outputs and
sidecars are refused. Review JSON retains ambiguous candidates, missing/weak
signals, holes without shots, causal evidence and input hashes. Per-shot JSONL
includes assigned/review/no_new_hole; no_new_hole is never a verified miss.

The simulated audit on PANG `20261122T161620Z_4b470454` supplied only existing
board-verified hole XYs, withholding expected IDs/times: **10/10 IDs reproduced**,
10 assigned, 0 review cases, 1316 camera frames. This is a **window recording**
(1.5 s PRE, 2.5 s POST, 2 s heartbeat). Final evidence, hash-checked inputs,
comparison and reproduction command:
`/data/skjutbana/evaluation_runs/audit_truth_20261125_03/README.md`.
Earlier `_01`/`_02` runs are preserved. This small existing-session offline
assignment check does not validate new-hole discovery, live-path equivalence,
physical workflow acceptance or detector accuracy. Fixed geometry, camera receipt
uncertainty, projected changes and faint damage remain limitations; confidence
is qualitative. No detector/model change or live camera/projector action was
made by Task F. Workflow: `docs/BOARD_AUDIT.md`.

Selftests pass: audit_truth 11, board_audit 5, loss_taxonomy 9, dense_real 8,
H15 6. Work remains uncommitted; original source sessions and labels unchanged.

## Branch claude/hitdetect-push-20261125 — 2026-11-25 evening

- **Dense OBJECT MIN_CORE default 0.15 -> 0.10** (env SKJUTBANA_OBJECT_DENSE_MIN_CORE still overrides).
  Evidence (offline, no physical validation yet): miss analysis VAL 548->596, TEST 176->180, aug_heldout 165->211,
  0 wrong/false; full-rule real replay (loss_taxonomy_20261125_03) 39->42 correct, 0 wrong objects, 0 awards on 32
  verified misses. Errors first appear at 0.06. Live-validate with start_real_session.sh + board audit.
- **Board audit** (src/engine/board_audit.py, F9 / boardAudit, Snögubbar automatic with SKJUTBANA_BOARD_AUDIT=1) and
  start_real_session.sh (shot-window recording + audits) make real sessions self-labelling.
- **Crash root cause** fixed: pygame temporary Window wrappers (dangling pg_window pointer) -> display_window().
- **Calibration**: robust ArUco + dot-grid refinement; held-out geometryCheck median 0.23 / max 0.7 game px (was 1.58 / 9.58).
- **SHOT_DENSE adapter default on** (also search-context regions, series-flash ZONE); generic one-POST path no longer awards
  in region-less games. Projected: 0 far in all 9 games. Audio-only controls: generic path 40/40 false awards, branch 0/135.
- **Precision flash** abstains instead of releasing unverified generic hits; display guard; Snögubbar layout log.
- Physical validation of all of this is pending (start_real_session.sh). Full log: docs/HITDETECT_PUSH_2026-11-25.md.

## Real-shot loss taxonomy — 2026-11-25 (Task E)

Offline-only measurement tools `automation.loss_taxonomy` and
`automation.loss_taxonomy_report` cover ten recorded REAL sessions: 110 logged
events, 63 on-target labels, 32 verified misses and 15 unknown/excluded events.
Results: `/data/skjutbana/evaluation_runs/loss_taxonomy_20261125_03/README.md`.
This is the existing OBJECT tile approximation, not live-path-equivalent replay
or new physical validation. No detector defaults or model status changed.

Full dense-rule MIN_CORE 0.15 versus 0.10, including isolation and exact shapes:
39 versus 42 correct under the mixed available labels; both have zero wrong
objects, zero awards on the 32 verified misses, and two camera-coordinate errors
over 2 px. Only one additional award has exact truth (PANG #8, error 1 px);
the other two have object-only Can truth. The strict coordinate constraint still
fails. No labelled non-shot audio controls with frozen context were found.

For all 28 exact truth holes, crops and every recorded frame from peak-0.4 s
through recording end are retained; later-shot contamination is flagged.
Median core change from +350–600 ms to +1.0–1.5 s is 0.00055. PANG losses #8/9
are already rank-1 proposals, rejected by core/isolation; later cores remain
below 0.15. Two other exact losses are coordinate/alignment boundaries.
Twenty losses lack independent exact XY and remain unresolved; missing labels
cannot establish invisibility or justify a slit filter. No slit term was added.

The completed initial extraction `_01` is preserved; `_03` reuses its
hash-verified measurements with EXCLUDED labels correctly counted UNKNOWN.
An interrupted repeat extraction `_02` is preserved (exit 143). New audit
selftests 9/9, dense REAL 8/8 and H15 6/6 pass.

## Scrollable menu lists — 2026-11-25 (Task D)

All MenuScene folders now render a height-bounded scrolling window that keeps
the selected row visible. UP/DOWN retain modulo wrap; PAGE_UP/PAGE_DOWN and
LEFT/RIGHT move by the visible row count. Hidden entries have above/below
indicators. Fonts, colours, preview and mouse handling are preserved. keyPress
accepts page-key aliases through the existing Pygame event injection.

Offline SDL dummy regression: 30 entries, actual selected-row blit bounds, wrap,
page navigation, API events, restored selection, folder/back and empty lists.
New menu selftests pass, as do light_targets and v242/v243/v244/v250/v251/v252/v253
selftests. No app, camera or projector was started; physical menu validation
remains with the operator.

## Dense SHOT/HIT viewport adapter — 2026-11-25 (Task C)

`SKJUTBANA_SHOT_DENSE=1` opts legacy in-process games with no hit regions (or
one whole-viewport region) into the existing dense ObjectPhysicalQuery owner.
Default remains unchanged. Explicit OBJECT/ZONE/EXACT, SHOT_ONLY and enabled
precision flash retain their owners. Three exact PRE frames <=peak-80 ms and
three POST frames >=peak+350 ms feed H15; raw-winner separation and all-pair
same-XY core evidence add a conservative viewport-only acceptance gate.
Reserved events never fall back to the ordinary selector. At most one existing
HitEvent is delivered, with shot ID and frozen-mapping/scene checks. Optional
render masking reuses Task B; recorded mask evaluation lacks presentation data.

Frozen **offline projected-dot candidate evaluation**, not live-path-equivalent
replay or physical validation: `/data/skjutbana/evaluation_runs/dense_shot_task_c_20261125_05`.
72 shots, two configurations: 18 correct <=6 game px, 0 far, 54 uncertain.
OBJECT/ZONE games are included only as whole-viewport counterfactuals; base-config
named legacy games alone give 7/32 correct, 0 far, 25 uncertain. Balloons remain
unresolved. No verified miss truth or game scoring replay: zero false awards is
not established. The original OBJECT-rule-only viewport arm had 3 far results
and is preserved/rejected in `_01`; the subsequent consensus hypothesis was not
retuned after evaluation. These are development recordings, not a holdout.
Frozen `_04` -> `_05` reproduces all 72 coordinates/verdicts/timestamp selections.

New selftests 14/14; object query/readiness 43/43 each; render history 27/27;
render mask 9/9; dense REAL 8/8; H15 6/6; dense pair, shot-critical reliability
and 93-method runtime fidelity pass. Broader GT capture tests are environment
blocked (fixture /data mount read-only; bubblewrap NETLINK_ROUTE denied).
No camera, projector or running app used. No model promotion or accuracy gain
claimed. See [configuration, per-game results and limitations](docs/DENSE_SHOT_HIT.md).

## Colour-safe display + muzzle flash shape — 2026-11-25

Engine opt-ins (default off/flat, no game changed yet): `colorsafe = off|mild|medium|strong` on a game lifts
dark/low-green colours for the camera in the last step before flip (display_floor.apply; calibration exempt;
env SKJUTBANA_COLORSAFE overrides). `precision_flash_shape = "muzzle"` (+ `precision_flash_center`) paints a radial
flash; reference and burst share the shape. Projector stills (fair_eval, injected holes): pop_the_balloon false blobs
3570 -> 1 (strong), shootdontshoot 1566 -> 0, recall 57-59/60; muzzle = flat (0 false, 59/60 centre and edge).
Static stills only, no live shooting validation. Per-game settings pending Jimmy. See docs/COLORSAFE.md.

## Presented-frame render-change mask — 2026-11-25 (Task B)

Default-off dense OBJECT nuisance masking now reuses the existing presentation
history module and flip ownership. Presented transitions are bounded in memory;
persistent frame logging remains the existing opt-in recorder. Explicit verified
projector/client placement, hash-pinned lab cubic and matching live SDL geometry
are required. Missing history/mapping yields UNCERTAIN when enabled. CPU timing
is not photon/exposure timing. Ordinary paths and model SHADOW status are unchanged.

Reproducible synthetic CPU fixture (not live replay or physical validation):
`/data/skjutbana/evaluation_runs/render_mask_task_b_20261125_02` removes all three
projected-change centers from top-6 while retaining the one stable camera change,
now top-1. Total top-6 stays six; weak sidelobes remain. Mask excludes 24.1% of
fixture pixels; one cold call takes 35.1 ms. No physical accuracy claim. No camera
or projector used; live placement verification and physical testing remain pending.
New mask selftests 9/9, render-history 27/27, object query 43/43, H15 6/6, dense REAL
8/8 and dense pair selftest pass. See [setup and limits](docs/RENDER_CHANGE_MASK.md).

## Nightly REAL OBJECT dense stage — 2026-11-25 (Task A)

Nightly now has a separately registered `dense_real` stage: frozen game-log
regions, session-saved calibration, exact recorded PRE frames, dense POST frames,
and 0.15 s audio cooldown. Inputs/model and existing dense synthetic splits are
hash pinned in `/data/skjutbana/nightly/dataset_manifest.json`; the previous
manifest is preserved as `dataset_manifest_before_dense_task_a_20261125.json`.
Generic training and its synthetic holdout remain unchanged. New REAL candidate
features go to `real_train` (2029 candidates, 28 exact labelled shots), added only
to dense peak-model fitting. Existing val/test sessions, including attempts with
no candidates, cannot overlap this training split. No live promotion occurs.

Measured **offline tile approximation**, not live-path-equivalent replay or new
physical validation: `/data/skjutbana/evaluation_runs/dense_real_task_a_20261125_02`.
Rule: right object on 24/28, wrong object 0, uncertain 4; strict right-object plus
<=2 camera px is 22/28, with two correct-object coordinates 2.24/2.83 px from GT.
V6aug shadow abstains on all 28. Two further logged shots lack exact board truth
and remain unlabelled. There are no verified miss controls here: false=0 has no
negative denominator. The strict hard constraint fails; no accuracy improvement
is claimed, and the brief's earlier 26/28 within 2 px is not reproduced.
V6aug remains SHADOW, SHA-256
`76587bef89b991d94de688376eae8e6f7241699c23df95665555d4e4ebd2a91f`.

The completed dense fitting run is in `dense_real_task_a_20261125_01/peak_model`
under the same evaluation root. New model remains SHADOW, SHA-256
`95ba05ad0229d2f71bec9b8b3b9cda91c0ebf4d2d035cb52102d05e9197ce67b`.
Fixed synthetic test: 172/206 vs previous 173/206; val: 670/822 vs 669/822;
wrong object/false both zero. On its REAL **training development data**, the new
model has 23/28 strict correct, two >2 px coordinate errors, three uncertain
(`_02/trained_development.json`); this is not independent validation.
No improvement is established. Eight dense selftests and seven bench training
selftests pass, as do compilation and `git diff --check`. Real replay and full
dense fitting completed; full nightly regression/training was not rerun, but
nightly dry-run validated the active manifest and frozen regression provenance.
Task B is deferred; existing presentation-history ownership must be reused.

Validation: dense REAL selftests 7/7; bench training/nightly selftests 7/7;
nightly dry-run with registered inputs/regressions, Python compilation and
`git diff --check`. No camera/projector use. Task B deferred; reuse existing
`physical_render_history` for future presentation logging/masks.
Details and reproduction: [docs/NIGHTLY_DENSE_REAL.md](docs/NIGHTLY_DENSE_REAL.md).

## F2 mixed-stamp projected run — findings 2026-11-25

The frozen one-run baseline completed 130/130 iterations on 2026-11-24. Its
manifest confirms `mixed_co2_airgun`, excludes AR-15 stamps `aim8a` and `aim10`,
and covers 13 backgrounds with 10 samples each. V2.16 saved all 130 candidate
packs with zero capture errors. Online learning was frozen; the active
`content/ai/memory.json` SHA-256 remains identical to the preserved pre-run
backup (`7ed21dca1f8a5a200e317dca2ee14f83e3e7be8736112742863322f102798813`).

Run artifacts are under
`/data/skjutbana/evaluation_runs/projected_f2_runs/20261124_155027_white_1runs`
and the V2.16 packs under
`content/ai/candidate_shadow_v216/sessions/20261124_155030_seed20261124_white`.
The report measured found 24/130 (18.5%), Top-1 2/130 (1.5%), Top-3 4/130
(3.1%), and AI choice 2/130 (1.5%). Its funnel reports raw-hotspot GT proximity
23.1%, post-filter survival 18.5%, Top-K inclusion 3.8%, and AI choice 1.5%.
These are projected synthetic results, not physical-shot validation.

This run is **not a valid evaluation of the planned black-background flash
capture**: all ten black rounds record `post_frame_source` as
`camera_ring_after_projector_settle`, and startup logged precision flash as
disabled. The black GT patches contain values only in the 0–1 range. Also, the
report's raw-candidate metric is inconsistent: it says zero in every round even
though runtime logs and saved V2.16 packs contain candidates. Do not use that
metric or start the 20-run learning comparison until both issues are resolved
and a new frozen baseline verifies flash imagery and candidate accounting.

The active source changes add the `pastel_images` F2 background; headless
single-shot pacing and camera settle gates; robust multi-frame calibration
validation; optional F2 flash policy and redraw of the synthetic stamp over the
flash; late/flash-window camera-frame selection; per-shot background and
capture-source metadata; a 130-shot V2.21 capture-control limit; and reusable
automation event-listener/progress controls. These changes were committed to
local `dev` on 2026-11-25; no push was made. Relevant selftests passed on
2026-11-25: AI training content 18/18, V2.16 candidate pack 9/9, precision
flash 19/19, object highlight 12/12, plus `py_compile` and `git diff --check`.

## F2 projected-stamp training inventory and stamp review — 2026-11-24

The existing AI-training scene already supports the requested optical experiment:
F2 uses the `co2` profile by default, which projects measured AR-15 hole stamps;
stamp choice, rotation, mirror, and optical gain vary per synthetic shot. F2
captures known camera-space truth and candidate groups into the V2.23 training
capture, then schedules the V2.23.6 heatmap cycle in shadow mode after at least
10 saved groups. Entering the scene runs ArUco calibration/validation first; F2
now refuses to collect examples if the result is missing, failed, or above the
marker-drift tolerance. The automation scene emits `calibrationFailed` in those
cases instead of announcing readiness.
F2 also calls the existing online learner, which can mutate `content/ai/memory.json`;
it does not promote the V2.23.6 shadow challenger. Before the next F2 run, the
active memory, settings, and ranker V7/V8/V9 files were snapshotted under
`/data/skjutbana/backups/projected_f2_preflight_20261124` with SHA-256 manifest.

The 20-run experiment setup now supports a deterministic 50/50 mixture of CO2
AR-15 and air-rifle real stamps, excludes named AR-15 stamps through an explicit
process setting, and records per-shot synthetic-hole provenance. The F2 loop can
run short balanced sessions and freeze learning for matched baseline/post runs;
results default to `/data/skjutbana/evaluation_runs/projected_f2_runs`.
`aim8a` and `aim10` are excluded by the experiment configuration, not removed
from source libraries.

At the start of this inventory, calibration preflight on the active
projector/camera had saved a fresh lens-aware fit (24 markers, 15 inliers,
2.64 px reprojection error). The read-only saved-map check measured 1.34 px
median and 3.35 px maximum against a strict 3.0 px gate. Subsequent F2
calibration accepted a robust multi-frame check; see the completed run findings
above. This section records the pre-run snapshot, not the current run status.

Added `automation.hole_stamp_qc` to create a new, read-only review pack outside
the repository. Review pack
`/data/skjutbana/evaluation_runs/hole_stamp_qc_20261124T121500Z` covers all 89
available stamp maps and deterministic rotated/flipped/gain-scaled previews. The
current run using the exact PNGs loaded by F2 is
`/data/skjutbana/evaluation_runs/hole_stamp_qc_20261124T132000Z`; its connected-
component screen flags two of the eight AR-15 stamps for human review (`aim8a`,
`aim10`). All source libraries remain unchanged. This rule is a visual-review
aid, not an automatic quality verdict. At that inventory point the AI-training
content selftest passed 11 tests, including calibration blocking, mixed
profiles, and the two-stamp exclusion. A later frozen F2 run and its test status
are recorded above.

## Nightly calibration snapshot and output-marker fix — 2026-11-24

The scheduled 02:30 nightly run stopped in preflight because the live calibration
had changed `content/settings.json` since the frozen regression baselines. The
old baselines and manifest remain preserved. A new immutable settings snapshot
and matching `defaults`/`pilot` regression baselines now live under
`/data/skjutbana/nightly/baselines/rebase_20261124T101251`; the active nightly
manifest points at that snapshot so later live recalibrations do not silently
change the offline comparison.

Restarted nightly run `2026-11-24_105157_538406` completed. Both regression
arms were `NO_SIGNIFICANT_DIFFERENCE`; holdout scored 128/150 for the shadow
model and 126/150 for the live score. The model remains
`OFFLINE_REPLAY_ONLY_UNVALIDATED`, with no live authority.

The baseline rebuild exposed an output-directory check that rejected the
disk guard's own `.disk_run.json.claim` marker. Synth and recorded replay now
allow only the disk guard's three marker files in an otherwise empty output
directory, and still refuse to overwrite any experiment output. The
`disk_guard`, `bench`, and `bench_training` selftests pass.

## PANG R8 live synthetic optical lane — 2026-11-24

PANG's object-glow post-shot window is now 0.80 s (engine accepts configured
windows up to 1.0 s), while the initial reference still requires three stable
frames. A rejected frozen-projection comparison now records both mappings and
their maximum difference to make calibration/context mismatches diagnosable.

Verification: a ten-shot live synthetic lane ran through the actual projector
and camera path. The harness injected a shot event, projected one dark hole on
an active target, retained it through detector completion, then cleared it
before the next shot. All 10 shots returned `PHYSICAL_HIT` with one measured
hole each; measured glow windows were 0.806–0.885 s and supplied 5–12 plateau
frames. The 21 `object_glow`, 12 `object_highlight`, and 19 `precision_flash`
selftests pass. This verifies the synthetic optical path only; physical shot
accuracy remains unverified. No generated traces or local calibration settings
are part of the source change.

## PANG R8 visible scan halo and reference retry — 2026-11-23

During the reference and post-shot measurement windows, PANG now keeps each
active target in its lighter same-hue palette and fills the frozen per-object
measurement radius with a pale yellow-white tint. A yellow outline frames that
same expanded scan zone. The measurement presentation lasts 0.40 s; reference
presentation lasts 0.60 s. A transiently short causal reference capture retries
within the configured attempt bound instead of immediately leaving the game
stuck in settling. Other modes retain their prior pastel defaults.

Verification: 21 `object_glow`, 12 `object_highlight`, and 19
`precision_flash` selftests pass; this includes a synthetic camera-hole case
which yields a unique frozen-shape hit. A software PANG preview rendered the
expanded halo and simulated a vase hit/break. The live launcher refreshed the
calibration and started PANG. Physical accuracy remains unverified.

## PANG R8 keep object mode active through settling — 2026-11-23

Recorded live-path replay of the two reported shots found two audio triggers
and two emitted candidate coordinates, while both shot dispatches had
`objects=0`. The live log also showed a second room being created during the
initial settling window and object precision turning off before either shot.
`G` had been allowed to toggle the object mode and replace the room during
settling. It now only toggles from the intro or results screen, leaving the
active round and its detector policy intact. Object highlights render only in
the detector's `SHOWING` state; the `IDLE` palette remains untouched.

Verification: 21 `object_glow`, 12 `object_highlight`, 19 `precision_flash`,
and 3 launcher selftests pass. Recorded-source replay recovered two detector
emissions at camera coordinates (2627, 1074) and (2690, 1402), but this replay
was from the run where object mode had been disabled. The fixed live path still
needs a fresh shot before claiming gameplay success.

## PANG R8 camera reference capture window — 2026-11-23

The next live session kept object mode enabled, but its initial reference flash
never reached `ready`: three captures contained 2, 3, and 4 stable frames, while
PANG required five during a 0.60 s presentation. The game consequently remained
in settling and dispatched both shots with `objects=0`. PANG now requires three
reference frames, matching the bounded window the camera can supply. Its active
measurement continues to require three frames and still highlights only while
the detector is in `SHOWING`.

Verification: 21 `object_glow`, 12 `object_highlight`, and 19
`precision_flash` selftests pass. Replaying the recorded glow windows with the
three-frame reference requirement produced valid captures on attempts two and
three (plateaus of 3 and 4 frames, delta 80 DN); attempt one had only two
frames. This is recorded local-glow replay, not gameplay or physical-accuracy
validation. A fresh live shot is still required.

## PANG calibration preflight and recorded detector comparison — 2026-11-23

Launching PANG with `--object-highlight` now runs the existing backed-up
`automation.bench calibration-check --save` ArUco workflow before the app.
The app is blocked if the fresh fit fails. The launcher's already-enabled raw
camera/audio session then supports both `object_glow_replay` and
`automation.bench replay --export-candidates`, so actual impact photos can be
compared with local evidence and candidate coordinates. Three no-hardware
launcher selftests pass. This code has not yet been exercised with a new live
calibration; calibration quality and nine-shot accuracy remain pending.

## PANG R8 object-highlight mode — 2026-11-23

Local `dev` now contains the recovered R8 work: three natural room templates,
three furnishing variants each, and a 318-PNG bundle with nine distinct room
plates. PANG opts into `object_highlight` only when requested; default scenes
retain the existing behavior. The engine highlights exact active object
silhouettes with a restrained same-hue lightening and a thin pale-yellow ring.
The wider per-object circles are reserved for optical measurement. The display
returns to the normal palette as soon as the brief measurement presentation
ends, while asynchronous evidence processing continues. Legacy
`precision_flash=object_glow` and `--object-glow` remain compatible; explicit
`off` wins. Damage can shrink the active highlight but cannot enlarge the
frozen measurement mask or borrow new reference pixels.

Verification so far: all nine natural room render exports completed; three
software previews (living room, kitchen, study) exercise the simulated
highlight and gameplay reaction; 11 `object_highlight`, 19 `object_glow`, and
19 `precision_flash` selftests pass. The full isolated suite passes **169/169
modules**. A 12-seed digital bench (336 cases) had zero unexpected awards;
48/48 strong hits and five other scenario classes matched expectations, while
the deliberately weak signal abstained UNKNOWN in 48/48 cases. The digital
bench evaluates pixels and timing only; it is not physical/source-session
replay. Local commit is pending. No camera or projector was started, and
physical >=95% accuracy/visual acceptance remain unverified.

## Local dev integration through PANG R7 — 2026-11-23

On the operator's instruction, `dev` now combines `codex/astra-2` (67b888d)
and the committed `claude/latency` work through PANG R7 (48e913e). Both
architecture/state additions are preserved. The nightly conflict retains the
newer frozen-manifest, bounded-memory supervisor; regression environments come
from the frozen manifest rather than the superseded automatic-growth config.

Integration exposed test-fixture assumptions: private tmpfs has less than the
production 20 GB reserve; synthetic trace fixtures now mock available capacity.
The existing low-space/error tests still override that mock. The extracted-loop
test includes the actual opt-in timing helper, capture fixtures reap their writer
and provenance threads, and reservation testing holds placeholder jobs out of the
writer queue. No production disk limit or detector behavior was weakened.
`python3 -m automation.run_selftests --jobs 2`: **167/167 modules passed** after
these fixes; `git diff --check` passed. Tests use dummy SDL and isolated private
`/dev`, `/tmp`, `/data` and networking; no physical validation was performed.
R8 was recovered from its interrupted worktree into this local `dev` checkout.
No push or branch deletion was performed.

## PANG! R7 room variety and local display safety — 2026-11-23

Three natural-contrast Cycles room templates (living/kitchen/study), two
furnishings each, replace the globally lifted background. Ten active objects,
perspective-based sizes, a dedicated TV cabinet, smaller pots/floor vases,
filled/light-backed shelving, rug and side furniture. Persistent recent room
and target-position history spreads layouts across the safe board area. Only
target silhouettes plus their immediate surroundings retain a camera-proxy
floor; pixels outside protection remain identical to the natural room plates.

Thirty ten-target layouts cover all six rooms: minimum protected-region proxy
121.87 DN; max local background edits 22.4%; saved-calibration ROI
max 438462/1000000 pixels. All 15 relevant test modules pass, including
50 cases in the final game suites. Fifteen original CC0 assets remain hashed;
322 PNGs plus model sources total about 37.2 MB. API/menu `light_targets` stays;
logs now include `room_id` and `polyhaven-rooms-7`. No engine/detector changes,
commits or camera/projector use. Physical >=95% accuracy remains unverified.
Previews `/tmp/pang_r7/living.png`, `kitchen.png`, `study.png`; reproduction and
limits in `GAME_NEW_REPORT.md`. R6 and interim measurements are preserved.


## PANG! Poly Haven PBR room — 2026-11-23

R6 replaces the procedural room furnishings and target meshes with 15 selected
CC0 Poly Haven assets, retaining original UV/PBR textures in Cycles renders.
The copied 84 dependencies match the supplied originals by SHA256. Sources and
licenses are in `content/games/pang_polyhaven_sources/`; source plus rendered
package totals about 29 MB. Ten families provide 21 visible breakable parts and
316 PNGs, with exact silhouette openings and UV-preserving fracture pieces.
Eight loose objects remain active; furniture is non-scoring scenery.

API/menu id `light_targets` remains unchanged; log version is
`polyhaven-room-parts-6`. No engine/detector changes. PRE/POST timing and distinct
hit/miss/uncertain feedback remain. Light material variants and display exposure
preserve texture while respecting the camera-level constraint: all 47 exported
scene/part-response previews predict at least 125.04 DN below the HUD. This is a
color-model check, not physical validation. Thirty layouts fit the saved ROI
budget (max 598408/1000000 pixels). All 14 relevant selftest modules pass,
including eight R6 tests. Preview `/tmp/pang_r6/preview.png`; details and commands
in `GAME_NEW_REPORT.md`. No camera/projector access or commits. Physical >=95%
accuracy and Jimmy's visual acceptance remain unverified.


## PANG! living-room version — 2026-11-22

R5 now uses a warm perspective Cycles living room (sofa/bookcase/rug/coffee table)
and ten object types with 21 visible breakable part types. Eight large loose objects
are active per room; TV/books are always present and extra plant/clock/mug types
vary. TV glass cracks, books fall independently, pot/foliage and mug/handle have
separate outcomes. Furniture/window/wall canvas remain non-scoring scenery.
API/menu id `light_targets` is unchanged; log version is `living-room-parts-5`.

No detector/model/threshold changes. Protected POST/PRE timing remains unchanged.
Bounded placement backtracking fixes a real 640x480 layout regression. Contact
shadow RGB/alpha interpolation is corrected. The 316-PNG package has hashes; all
31 rendered case images predict >=124.28 DN in the playfield. Thirty layouts fit
the saved calibration budget (max 591840/1000000 pixels). All 13 relevant test
modules pass. These are software checks, not new physical accuracy validation.

CC0 external model download is blocked by local DNS, so the assets are original
procedural models, not downloaded scans. Photorealistic visual acceptance and
physical >=95% remain unestablished. Preview `/tmp/pang_r5/delivery/room.png`; see
GAME_NEW_REPORT.md for sources, limitations, results and reproducible commands.

## PANG! round 4 — 2026-11-22

PANG2 (`20261122T161620Z_4b470454`, R3 build `858486d`): operator reports all ten
object hits; eight awarded, two UNKNOWN, no wrong awards. Saved-query replay matches
all ten decisions. Shots 8/9 already have the right highest-ranked peak (S 24.21/23.82),
but core .110/.098 is below .15 and isolation ratio ~1.335 below 1.5. Local PRE is
smooth and the hole persists in each of three POST frames. No evidence of ongoing
fragment animation. Simply reducing the ratio to 1.33 also admits the previously
unverified PANG1 shot-9 point (ratio 1.334117). No detector/threshold/model changes.

R4 assets are now rebuilt with smooth vessel profiles, coated ceramic materials,
soft key/fill lighting and preserved Cycles color/shading instead of flat recoloring.
New masks/polygons are exported from the new silhouettes. All 166 images have hashes;
source proxy floor >=128 DN, eleven rendered playfield previews >=124.31 DN.
Thirty layouts still fit 642000/1000000 read pixels. This is software validation,
not a new physical accuracy claim. API/menu id `light_targets`, source recording,
OBJECT semantics and protected PRE/POST windows are unchanged. Preview:
`/tmp/pang_r4/preview/room.png`; details in GAME_NEW_REPORT.md. New physical validation
and operator visual acceptance are still required; >=95% is not established.

### Earlier circle/ceramic room measurements — 2026-11-22

The original circle game was physically tested by the operator: 9/10 air-rifle
hits awarded, one UNKNOWN, no negative controls. Saved-session approximate crop
replay reproduces all ten live decisions. The shadow model's ambiguity comes from
high probabilities both inside and outside the target, not a reused object id.
No detector threshold or model authority was changed from that sample.

PANG1 (20261122T151030Z_e3f0e267): 7 awarded air-rifle hits, no wrong awards,
three UNKNOWN. Saved-query math reproduces all ten decisions. White-photo/time-
series review associates two new holes with shots 8/10 outside every active and
original object; shot 9 has no newly verified hole. Its high-scoring model point
has only 3.3 DN white-photo contrast (review holes: 17–30 DN). PRE is stable;
there is no evidence of animation contaminating those windows. This is an
exploratory reviewed session, not a new accuracy guarantee or full scheduling replay.

R3 now shows eight objects at varied sizes with saturated, camera-proxy-constrained
colors against a neutral gray room. Exported target pixels predict >=128 DN;
eleven rendered preview images have a playfield minimum of 121.1 DN after blending.
Normal/partial/broken states are explicit; partial entities change color. Hit/miss/
UNKNOWN have separate feedback and cues. Break animation is 0.6 s (20 fps) versus
1.2 s; result dwell 0.95 s versus 1.7 s. PRE 1.7 s and protected peak+1.2 s POST
are unchanged. No detector threshold or model authority changed. Thirty layouts
fit the saved 4K calibration's query budget (max 642000/1000000 read pixels).

The R3 display/denser layouts are **not physically validated** and >=95% has not
been established. Old images and sessions are preserved; recoloring references
the frozen v2 manifest. Menu/API id and launcher remain compatible. See
GAME_3D_PLAN.md and GAME_NEW_REPORT.md for measurements and reproduction commands.


## Nightly resource repair — 2026-11-22

Cron remains paused by the operator. Candidate training now uses streamed, content-addressed
float32 mmap caches and an explicit frozen dataset manifest instead of directory accumulation.
Full 2026-11-21 export parity: 977,259 training candidates at 1,671 MiB peak RSS; frozen seeded
negative-group sampling retains all 3,116 positives, 453,375 candidates and the same top-1 at 1,149 MiB.
A historical cross-export group-ID collision was found: old diagnostic 130/150 vs 127/150 becomes
source-owned 128/150 vs 126/150. These are inspected offline regression data, not physical validation.
Nightly publishes RUNNING/FAILED state before training, supervises a memory-limited child and treats
NOT_COMPARABLE as failure. Dry-run detects incompatible current settings versus frozen regression
baseline; a compatible explicitly frozen baseline is still required before restarting scheduling.
No game defaults, original datasets, cron or claude/latency changed. OBJECT export schema remains
only a proposal for agreement with Claude. See [NIGHTLY_REPAIR_2026-11-22.md](NIGHTLY_REPAIR_2026-11-22.md).


## Opt-in bounded shutdown — 2026-11-19

The Linux launcher supports `SKJUTBANA_BOUNDED_SHUTDOWN=1`. A supervisor
handles SIGINT and SIGTERM, gives the engine 15 seconds to leave its loop
and release its resources, and terminates its private process group if cleanup
stalls. Shutdown has been exercised with synthetic services and processes.
Release of the physical rig under load still needs operator verification.

## Running the selftests — 2026-11-18

`python3 -m automation.run_selftests` runs the discovered modules with a
per-module deadline and up to three concurrent isolated processes. Each module
receives private fixture directories, dummy SDL drivers and loopback. See README.md.

## Offline replay timing — 2026-11-18

Recorded replay accepts `--wall-clock-profile` to save host submission, start
and finish timestamps for executor jobs. The replay schedule still uses virtual
time. See `automation/bench/README.md` for the scope of each clock.
`bench latency-report REPLAY_DIR` reads the sidecar and reports per-job
intervals, observed threads and the number of endpoints contributing to each sum.

Both hole-morphology sources use `src/engine/candidate_evidence.py` to write
their existing flat scalar evidence fields. Missing reasons stay source-specific.

`automation.bench.image_context` reports regional brightness, edge strength
and temporal variability for image files explicitly supplied to its offline CLI.
The offline trainer excludes the three `ctx_*` measurements from feature selection.

## Hole recognition on textured backgrounds — 2026-11-18 (evening)
- H11 `SKJUTBANA_HOLE_LIKENESS_RANK=1` (default OFF): matched filter with the real airgun+AR15 stamp
  profile ranks candidates. Paired replay projected 48→77 correct (8 sessions), physical AR15 unchanged;
  live F2 AI-test 30/79 vs 14/78 earlier. Details: AUDIT_FINDINGS_2026-11-18.md §14.
- Live hit latency median ~1.0 s already without H11 (+80 ms with) — next structural item.
- Real AR15 stamps (`/data/skjutbana/hole_library/ar15_co2_20261118/`) are now the AI test's `co2` holes;
  `optical-holes --hole-style stamps_ar15`; `board-snapshot` wear map; capture target game.

## Audit + recall/timing findings — 2026-11-18 (afternoon)

Full report: `AUDIT_FINDINGS_2026-11-18.md`. Highlights:
- All 140 selftests pass (two long-failing tests were stale fixtures; fixed test-side).
- Winner-selection flags H6–H9 and H10 late re-proposal: no meaningful effect (kept default off).
  The wrong outputs come from candidate recall + ranking, not from the final track choice.
- The AI-test rig showed holes 60+ ms later than physics (audio stamped before the hole was drawn);
  fixed with `synthetic_audio_align_s` (0.06). With realistic CO2 contrast the chain is 7/8 on white
  backgrounds; textured/moving content is the weakness; dark content cannot be judged with a projector.
- MIN_POST_AGE 0.30 helps late-onset rigs but breaks doubles; keep 0.11 until physical recordings are
  replayed at 0.11/0.15/0.20.
- Calibration saves now always back up and never silently drop the lens model (background refit,
  main-thread apply). Bootstrap failures are logged.

## Precision levels, faster flash, real-hole stamps, AI test upgrades — 2026-11-18 (day)

- **Levels** (`ROADMAP.md` top): `hit_precision` = SHOT | HIT_MISS | OBJECT | ZONE | EXACT
  (aliases shot_only/exact/region), `hit_aggregation` = per_burst | series. Flash by
  default only for EXACT (per burst) and ZONE/EXACT+series (one flash at
  `precision_flash.flush_series()`, result via `on_precision_series`).
  Kompetensprov: ZONE + series flash at ceasefire; the series measurement is saved in
  the review record, scoring unchanged. Skyttegrav stays SHOT_ONLY (shadow OBJECT trial
  first). Decided with Codex.
- **Flash latency** ~0.95 s median shot->hit (settle 0.35, flash 0.18, adaptive
  capture 0.22 s after flash end, exposure-based cutoff, a flash cut by a new shot is
  merged into the next). Projector, varied holes: dark 7/12, moving 7/12, 0 false
  (long-flash config was 8/12; misses = weakest projected holes). Flash hits carry a
  unique `shot_id` + `shot_peak_ts` (games debounce hits without shot_id).
- **Calibration** re-saved with the lens model (backup in /data/skjutbana/backups):
  marker error median 1.35 px, max 3.1 px (was 3.7 / 18.7). The AI test scene's
  automatic ArUco calibration no longer overwrites a lens-model calibration and backs
  up settings before any save.
- **Real-hole stamps**: `src/engine/offline/hole_stamps.py` cleans the 71 library
  patches into 59 background-free stamps (`/data/skjutbana/hole_library/clean_stamps.npz`,
  transparent PNGs in `stamps_png/`). Synthetic bench: `PhysicsAssumptions.hole_model =
  "stamps"` (multiplicative, scale 0.2-0.5 = CO2 AR15/pistol, 50-80 % smaller than
  airgun); nightly adds `stamps` train + holdout variants. Synthetic stamps, pilot
  flags: 36/36 and 34/36 (1 false) on two backgrounds.
- **AI test scene**: synthetic shots go through the real audio queue
  (`audio_peak_detector.inject_synthetic_event`), AR15 doubles/strings, live-path
  scoring of what the game receives (`push_camera_hit`, ±5 mm) per background, F2 =
  matrix over all backgrounds, run artefacts in /data/skjutbana/ai_test_runs, ground
  truth + synthetic audio appended to an active source recording (replayable). New
  backgrounds (images, dark_scene, scroll_landscape, moving_targets), F6 freeze, F7
  shot effects, F8 hole profile (co2 default / airgun / legacy).
- **Projector limit (measured)**: projector + camera re-imaging loses ~6x of a stamp's
  darkening, and CO2-size stamps are below one projector pixel. Projected profiles use
  a calibrated footprint + optical gain (co2: scale 0.55-0.65, gain 2.5-4 -> camera
  depth 0.06-0.17 = modelled real CO2; airgun: gain 2.5-3.5 -> 0.23 = real).
- **Finding**: with realistic CO2-contrast projected holes the live detector gets
  2/41 (offline replay of the same recording 6/41); candidates contain the hole in
  12/20 rounds but the wrong winner is chosen. Same "wrong winner" problem as before,
  now reproducible in-game. Real CO2 hole contrast is still unmeasured (physical
  session tonight).

## Opt-in precision flash for exact hit XY — 2026-11-18

`src/engine/precision_flash.py` (engine mechanics; games only declare needs):

- Game/scene attributes, read live every frame (proxied by `GameScene`/`OverlayScene`):
  `hit_precision = "exact" | "region" | "shot_only"` and
  `precision_flash = "auto" | "off" | "on"`. Only `"exact"` flashes by default;
  `"off"` always wins and may be toggled by the game at any time.
  Env `SKJUTBANA_PRECISION_FLASH=off` disables globally, `=on` forces (testing).
  (Superseded later on 2026-11-18, see the top section: five levels, Kompetensprov uses
  ZONE + series, and the timing values below were shortened: settle 0.35 s, flash 0.18 s,
  min interval 0.5 s, reference retry 1 s, max_wait 0.9 s, latency ~0.95 s.)
- When enabled: one reference flash when the range is quiet (failed reference:
  retry after 10 s, max 3, never flicker); after a shot burst, wait until 0.6 s
  without a new peak (doubles/strings share ONE flash), then one 0.2 s white flash
  over the whole window, at most every 0.8 s. Flash frames are selected by a
  full-frame brightness plateau (rolling-shutter transitions rejected), averaged,
  divided by the previous flash (cancels projector profile and old holes), and
  new dark blobs inside the eroded lit area are the new holes (max = shots in the
  burst). That flash becomes the next reference. Frames after a peak that arrives
  during the flash are excluded so that shot gets its own flash.
- While a reference exists, ordinary camera hits are held and the flash XY is
  delivered through the normal `hit_input.push_camera_hit`; an invalid flash
  releases the held ordinary hits unchanged. Latency shot -> hit ~1.3 s.
- Tunables: `settings.json` key `precision_flash` (fields of `FlashConfig`).

Evidence (RECORDED_SOURCE optical, projected 3 mm dots, 12 shots each in singles/
doubles/strings, `bench optical-holes --flash`, `bench flash-score`):

| Background | Flash | Without flash (pilot flags H1+H3′, replay) |
|---|---|---|
| gray | 12/12, 0 false | 24/24 (2026-11-17) |
| dark (35 grey) | 12/12, 0 false | 0/12 |
| photo (sniper_woods) | 12/12, 0 false | 7/24 (2026-11-17) |
| moving (no freeze) | 12/12, 0 false | 12/24 (2026-11-17; 15/24 with game freeze) |

8 flashes per 12 shots (1 reference + 1 per burst). Error after removing the common
calibration shift: median 1.6-2.1 px (~1.5 mm), max 6-7.5 px. The common shift
(-4..-5.6 px x) is calibration drift since 2026-11-17 (`calibration-check`:
viewport centre shift -3.2 px, marker median 3.7 px); the ordinary detector shows
the same offset on the same session. Not yet validated with real projectile holes.

Harder projected holes (`--hole-style varied`: 0.8-1.5x size, some elongated, hole
darkens the projected light to 55-85 % instead of black, also under the flash): 8/12
on gray, dark, photo and moving, 0 false, residual 1.9-2.3 px. Misses are the
smallest/weakest holes (~20 % darkening on ~1.5 screen px), which produce no
candidate. `bench flash-replay` (offline re-run of the measurement on recorded
frames, reproduces 8/12 exactly) shows that lowering `min_darkening` to 0.03/0.02
mostly adds false candidates (structured flash-to-flash differences, not sensor
noise), so the default stays 0.06 until the synthetic holes are calibrated against
real hole appearance (real-hole library in progress, `/data/skjutbana/hole_library/`).

Caveat on the "dark without flash 0/12" row: a projector cannot darken ambient
light, so a projected dot on a dark scene is far weaker than a real hole. Real
holes photographed under projector BLACK (2026-10-13 GT capture) still darkened
~24 grey on a ~96 grey board (ambient light), so the optical dark test is
pessimistic for the ordinary detector.

Real-hole library (`/data/skjutbana/hole_library/`, 71 stamps from labelled physical
traces + the 2026-10-13 uniform-light GT capture; README/stats.json/contact sheet,
`extract.py` reproducible): real holes are NOT black dots. Relative depth median 0.28
(IQR 0.18-0.37), roughly multiplicative (~0.7-0.8x local brightness), also on dark
content (98-120 grey: depth ~0.30, SNR ~23) and under projector black (depth
0.20-0.56); core diameter ~7 camera px (4.5 mm airgun era; AR15 holes are smaller and
not yet measured), aspect ~1.23, ~6 % tears/streaks, no bright rim (faint dark halo).
The varied projected holes (depth 0.15-0.45) are therefore a fair-to-hard model;
the black-dot rows above are easier than reality. In 55/63 old traces the hole is
already visible ~1.4 s before the audio trigger: consistent with the ffmpeg audio
burst lateness root cause fixed 2026-11-17 (parec), so those traces' PRE/POST pairs
are not usable without re-timing.

Codex review 2026-11-18 (all fixed): peaks are registered before the shot step
(`pre_step`, from the audio queue) so no ordinary hit escapes the hold; a valid flash
with fewer holes than shots releases unmatched held ordinary hits; flash frames
(receive time in [on, off+0.25 s]) are hidden from ordinary detection
(`get_ring_snapshot`/`get_new_frames_since_last_pickup` filtered, the flash reads
the unfiltered ring); the worker gets snapshots, and peaks during a flash form the
next burst with their own flash. All wrapping is lazy: nothing is installed until a
scene enables the flash. Reference retries (max 3, 10 s apart) are extra flashes.

Selftest: `python3 -m automation.precision_flash_selftest` (16 tests).

## Live-path bench, source recording, calibration and timing hypotheses — 2026-11-17 (evening)

**OFFLINE + OPTICAL EVIDENCE ONLY; NO PHYSICAL ACCURACY CLAIM. All detector
hypotheses are opt-in (default OFF).** Reviewed with Codex (rounds 1–7).

*Infrastructure (portable live ↔ offline, same code):*
- `shot_path_step()` extracted from `run_v2224`; live loop and offline runtime
  call the identical shot path. `automation/bench_fidelity_selftest.py` proves
  the offline runtime installs the same 87 patched methods as `main.py`
  (incl. `apply_bootstrap`, which runs at `src.engine.app` import).
- `src/engine/offline/virtual_runtime.py` (virtual wall/monotonic clock,
  single-worker virtual executor with Future contract, AI shadow disabled,
  trace writing disabled), `ar15_scenarios.py` (camera-space hole model at
  calibrated px/mm, muzzle/impact/echo audio, 25 fps, receive latency),
  `paired_stats.py` (exact McNemar + paired bootstrap).
- `automation/bench`: `synth`, `ab`, `compare`, `replay` (recorded source
  sessions with their own recorded settings), `optical-holes` (projected dots,
  real optics), `calibration-check [--save]`. Guide: `automation/bench/README.md`.
- Opt-in continuous source recording (`SKJUTBANA_SOURCE_RECORD=1`): raw MJPG
  bytes + PCM + metadata to `/data/skjutbana/source_sessions`; replay decode is
  bit-exact; disk guard 4 GB start / 2 GB stop; ~24 fps in recording mode.

*Measured hardware findings:*
- Projector banding: exposure 15.7 ms vs 60 Hz projector gave frame-to-frame
  banding p99 13 grey; 16.7 ms gives 6. Now opt-in setting
  `camera.exposure_time_absolute` (set to 167 in the local settings file).
- Calibration was physically shifted ~25 camera px (~1.7 cm) vs 2026-09-24;
  re-done: median 2.5 px, edges up to 16 px (lens distortion, homography only).
  Backup: `/data/skjutbana/backups/settings.backup_20261117T221929.json`.
- Optical lab `response_measure` used a whole-image centroid (reported 80–480
  px); now a local half-max centroid (25 selftests pass).
- Playfield resolution only ~1.0–1.6 px/mm: a 2–3 mm AR-15 hole is 2–4 px.

*Detector finding (synthetic live path and recorded projected dots):* with
correct audio time the first FAST job used a frame received before the hole
could be visible; static old holes were then confirmed and emitted
(`pre_shot_change=0`). Doubles < ~0.3 s always lost shot 1 because evidence and
confirmation stopped hard at the next audio peak. Hypotheses:
H1 `SKJUTBANA_MIN_POST_AGE_S=0.11`, H3′ `SKJUTBANA_CAUSAL_OWNERSHIP=1`
(evidence until next_peak+min_post_age; later confirmation only for proposals
with originating change), H2 `SKJUTBANA_REQUIRE_NOVELTY=<grey>` (min of
originating change and confirmation darkening; confirmation alone is
noise-max biased). Synthetic 65-case stepwise A/B (before final H2/H3′
revisions): base 32 → H1 50 (p=0.005) → H1+H3 58 (p=0.04) → +H2 no change.
Recorded real-optics projected-dot sessions (24 × 3 mm dots each, 25 fps,
replayed through the live path; RECORDED_SOURCE_LIVE_PATH, not physical hits):
gray background base 11/24 (12 unmatched emissions) → H1 18/24 → H1+H3′
**24/24, 0 unmatched**; moving background base 7/24 → H1+H3′ 12/24 (11
unmatched) → +H2 9/24. Sessions: `/data/skjutbana/source_sessions/20261117T220813Z_2842f9a5`
(gray) and `…T220854Z_e1f8a9b4` (moving).

Agreed next steps (Claude + Codex): physical pilot with H1+H3′ as an explicit
arm while recording sources (replay same recordings flags-off as paired
baseline); keep defaults OFF; do not enable H2; moving backgrounds are the main
blocker (Skyttegrav is a separate ModernGL process, the engine scene freeze does
not apply) → first try an opt-in engine shot-freeze command via the game bridge,
then render-aware PRE; measure echo/false-audio from recorded PCM before
touching the audio cooldown. Real app with recording: 25.1 fps, 0 gaps. Live
camera ring = 300 × 4K BGR ≈ 7.5 GB RAM (replay caps it at 100 frames).

*Night 2026-11-17/18 additions (offline; projector used until ~23:30):*
- Optional lens model (`src/engine/lens_model.py`, calibration field
  `camera_distortion`; plain top-level homography unchanged so crop/ROI keep
  today's behaviour). Leave-one-out on the 24 saved markers: homography median
  3.4 mm / max 12.2 mm → lens model 1.4 mm / 4.4 mm. (Saved 2026-11-18; see top section.) Originally not saved:
  `python3 -m automation.bench calibration-check --distortion --save` with the
  projector on validates and stores it only if it beats the homography.
- Optical rig now paces at 60 Hz (recordings 25 fps, 0–2 gaps; the real app
  with recording also 25.1 fps, 0 gaps). New sessions: moving+freeze
  (`…T222725Z_a5735418`, models Skyttegrav's pause on SHOT), textured photo
  (`…T222812Z_98e68fe9`). H1+H3′: moving+freeze 10→15/24, photo 0→7/24.
  Hole visibility depends on projected brightness (dot darkening 8–17 grey in
  dark regions vs 30–50 bright) → dark/textured scenes are a physics limit;
  an opt-in engine flash would address it (gameplay decision for the user).
- H4 (PRE averaging) verified active, no effect anywhere → off. H5 (local
  contrast preference) REJECTED: synthetic WORSE (33→27/39, p=0.03).
- Nightly bench installed (cron 02:30): first run clean; logistic candidate
  scorer `OFFLINE_REPLAY_ONLY_UNVALIDATED` holdout top-1 88/108 vs live score
  87/108 (AUC 0.98 vs 0.89; not significant). The textured holdout session was
  inspected for H5 and must be replaced by a fresh session.

## Audio lateness and camera frame-rate root causes — 2026-11-17

**LIVE ACQUISITION FIXED; PHYSICAL RE-VALIDATION PENDING; NO ACCURACY CLAIM.**

1. *Audio timestamps were 0.35–1.8 s late.* Measured over 39 labeled physical
   shots (all sessions with GT where the hole localizes ≤15 px): the hole's
   step change appears a median 1.2 s **before** `peak_ts`; 38/39 PRE snapshots
   already contained ≥87 % of the final hole signal. Camera latency can only
   make holes appear later, so the audio anchor was late. Live measurement: the
   `ffmpeg -f pulse … -f s16le -` pipe delivers PCM in ~1.5 s bursts (also with
   `-fflags nobuffer -flush_packets 1 -fragment_size`). `parec --latency-msec=10`
   delivers 256-sample blocks every ~16 ms (p99 21 ms). `_thread_main` now tries
   `parec` first; ffmpeg pulse/alsa remain fallbacks. This explains the unexplained
   1.42–1.57 s offset in the 2026-10-18 D02 deep dive.
2. *Camera ran at ~12.4 fps instead of 25.* `CAP_PROP_BUFFERSIZE=1` makes V4L2
   drop every other 4K MJPG frame (V4L2 `POS_MSEC` spacing 80 ms, no app sequence
   gaps). Standalone: BUFFERSIZE 1 → 11 fps, 2 → 24.2 fps (frame age 63 vs 82 ms).
   CameraManager now requests 2; measured 24.8 fps in-app idle.
3. Opt-in `SKJUTBANA_DRAIN_READY_BEFORE_TIMEOUT` drain ran every update and could
   consume zero-proposal results with `allow_rescue=False` (blocking FULL rescue)
   and discard post-deadline rescue results. It now only drains events at/after
   their deadline and not awaiting rescue; `take_ready_for_active(keep_shot_ids=…)`
   keeps other pending shots' results queued. Behavioral selftests added.

**Consequence:** every physical trace and every PRE/POST-, onset- or
`peak_ts`-relative feature, threshold, learned weight and negative conclusion
derived from them (v2222 novelty factors, v2225 confirm thresholds, v252/v253
freshness/waits, confirmation-selection shadow formula, canonical challenger,
ranker_v3/v5/v6 statistics, temporal-impact AUCs, D02 "penalty removal still
loses") was measured with contaminated PRE and must be re-measured on new
captures before being trusted or tuned. Known pre-existing selftest failures:
`object_hit_selftest` (3) and `v2231_selftest` (1), both also failing at `b59caa4`.

## Audio dispatch queue timing — 2026-10-18

The installed V2.22.6 audio override now stamps provenance-backed events with
`event_enqueued_monotonic` and `pending_depth_at_enqueue`, matching the base
detector contract used by main-thread dispatch to compute `dispatch_queue_age_ms`.
Direct synthetic chunks without acquisition metadata remain supported and report
queue age as unavailable. Deterministic selftests reproduce the missing metadata
and pass with the fix. This improves scheduling observability only; it does not
change trigger decisions or establish selected-XY accuracy.

## Audio event timestamp anchoring — 2026-10-18

The base `AudioPeakDetector._process_chunk` uses the PCM block's recorded
wall-clock receipt when available. Normal app startup installs the V2.22.6
override, which previously kept using processing time and therefore bypassed that
base-path correction. The override now has an explicit OFF-by-default
`SKJUTBANA_AUDIO_RECEIPT_ANCHOR=1` research option; it uses receipt time for both
event timestamping and cooldown comparisons, with processing time still recorded
in diagnostics. Synthetic regression separates receipt time 100 s from
processing time 200 s. Receipt is not ADC time or physical impact time, and no
selected-XY accuracy claim follows. Normal runtime remains on processing time
unless the option is explicitly set.

## ArUco fit-quality research guard — 2026-10-18

The calibrator can fit four marker centers with zero client-space reprojection
error and return `success=True`, while its stricter all-marker camera-space
foundation check records `CALIBRATION_FIT_POOR` because the sample is insufficient.
`SKJUTBANA_REQUIRE_FOUNDATION_FIT=1` now provides an OFF-by-default research guard
that returns an unsuccessful result while preserving the calibration diagnostics;
normal calibration behavior is unchanged when unset. A deterministic synthetic
regression demonstrates both paths. No measured calibration setup, selected XY,
or physical accuracy improvement was evaluated.

## Physical root-cause deep dive — 2026-10-18

**OFFLINE INVESTIGATION COMPLETE; NO ACCURACY PROMOTION.** D02 shots 1 and 3 have
independently labeled impacts. Their saved camera sequences show persistent local
change about 1.42–1.57 s before the associated receipt-anchored audio event; the
selected PRE frame is about 0.37–0.38 s before that event and already contains
the hole. Camera exposure time and audio device/sample time are unavailable, so
the cause of the offset is not proven.

A bounded PRE-background fallback defect was reproduced: it could choose the
nearest ring frame even when all candidates were newer than the shot cutoff. The
fallback now refuses frames newer than audio peak−200 ms and reuses the existing
scene/history fallback. This affects only the fallback path; D02 shots 1/3 did not
use it, so it does not explain their failures and no accuracy gain is claimed.

D02 event 3 had a 2.10 px candidate that survived through confirmation but lost
final ranking after a 10x PRE-novelty penalty. Event 1's nearest pre-limit proposal
was 9.67 px from GT and was removed by the candidate cap; none of the nine
proposals within 42 px had supported local onset. Current D02 emissions were 0/2
within all tested tolerances, with 4/4 independently labeled no-impact events
emitting. No selector was changed. Full report and reproducible audit: `/data/skjutbana/evaluation_runs/physical_root_cause_deep_dive_20261018_01/REPORT.md`.

A broad text-search command accidentally used the evaluation-runs root and may have
traversed S03. No S03 result was intentionally analyzed or modified, but this
session cannot certify S03 as untouched in the read/access sense.


## Opt-in physical decision trace v1 — 2026-10-18

**IMPLEMENTED / SYNTHETICALLY VERIFIED; PHYSICAL CAPTURE VERIFICATION PENDING.**
The existing `PhysicalTraceRecorder` now emits an optional `decision_trace_v1`
projection inside each ordinary physical `trace.json`. It reuses the existing
complete track audit for candidate identity/XY, evidence references, selector
eligibility/rejection/rank and V2.52/V2.53 branch hops; the same bounded writer
persists it after the event. AI mode/apply status and the actual HitScanner output
coordinate are captured around the existing chooser/emitter hooks. Rescue requested
and consumed status comes from `RescueRouterV2225`.

Opt-in is separate from ordinary capture: `physical_decision_trace_enabled` or
`SKJUTBANA_PHYSICAL_DECISION_TRACE=1`, and the existing physical trace capture must
also be enabled. Default remains off. Source-frame identity is exposed only when
the candidate timestamp exactly joins a saved frame's acquisition stream/sequence;
unmatched IDs remain `UNRECORDED`.
Application receipt/observation times are not exposure or impact timestamps.

The 2026-10-19 diagnostic extension snapshots the matched known-hole ID/XY and
the selected track candidate separately from the arguments supplied to
`HitInput.push_camera_hit`. When decision tracing is enabled, `outcome.final_camera_xy`
now uses those event-owned push arguments instead of the mutable scanner debug
cache. A failed push call is recorded as an attempted XY with `call_state=RAISED`
and an exception type; it is not reported as emitted. `RETURNED` means only that
the call returned, not that downstream gameplay handled the event. These are
synthetic diagnostic-contract checks only; selected physical accuracy remains
unmeasured and live selection/emission behavior is unchanged.
Candidate XY and evidence values are referenced from the existing audit, not
rewritten. No detector, selector, AI authority, gameplay or OBJECT_HIT behavior
changed.

Seven new synthetic tests and the existing recorder, track-audit, V2.52/V2.53 and
selection regression sets pass. A synthetic 32-track finalizer projection took
median1.51ms/P95-of-batch-means1.56ms off the shot path and produced about67KB of
decision-view JSON with about654KB synthetic `tracemalloc` peak scratch allocation. A bounded selector-path append measured about0.82µs incremental
per recorded hop over the disabled hook in a microbenchmark. These are software
microbenchmarks, not physical latency. One unrelated `object_hit_selftest` run has
three failures (1 assertion, 2 missing `object_decision` keys); the same failures
recurred on all three runs. The object-query/gameplay path was not modified.

Run details and schema example:
`/data/skjutbana/evaluation_runs/physical_decision_trace_v1_20261018_01/REPORT.md`.

## Integrated checkpoint and generic physical evidence — 2026-10-17

Operator update: development work was integrated into dev and pushed; this session
started with a clean `codex/physical-ai-lab-foundation` at `b59caa4`. Skyttegrav 3D
uses SHOT_ONLY and one real shot has been observed to pause the game. That verifies
the shot-trigger/game connection, **not object-hit or exact-coordinate accuracy**.
Game integration remains unchanged. General physical detection is the active work;
the safe offline selector remains23/24/25/26, candidate oracle32/33/34/36.

The documented render-provenance gap now has an opt-in foundation:
`play-can --object-crops --render-history` records immutable Pygame presentation
history, bound to existing shot IDs, frozen geometry and saved calibration. It
reuses the main render/flip/shot-freeze hooks and PhysicalTraceRecorder writer.
Audio dispatch binds references only; hashing, image deduplication and writes are
background work. Read-only `automation.physical_render_history --capture CAPTURE`
validates hashes and recovers completed sidecars after interrupted finalization.
No saved render is chosen as physical impact truth or fed into a detector.

**External/SHOT_ONLY rendering is UNAVAILABLE.** In particular, the parent Pygame
launcher is not Skyttegrav 3D's projected scene. No game/process bridge was changed.
CPU flip time is not projector photon time, and receipt-anchored audio is not
physical impact time. Missing/evicted history, oversized surfaces, backlog and
write failures remain explicit. Render pixels are separate from camera/GT roles.

Synthetic cost at800x600 /1920x1080: copy-hook median0.516/1.506ms and
P950.588/5.842ms; shot binding median0.021/0.027ms. This is an opt-in main-thread
copy cost, **not zero and not measured gameplay latency**. The initial strided
copy cost7.12/34.45ms was replaced by pixel-identical native Pygame/CV conversion.
One deduplicated image write costs7.56/32.65ms on the background writer; static
history hashing/drain costs161/181ms. Bounds and commands are in the runbook.

**IMPLEMENTED / OFFLINE VERIFIED; PHYSICAL VALIDATION PENDING.** No camera,
projector, shooting or model search was started. Projector explainability remains
UNAVAILABLE without measured optical transfer and physical timing/GT; the separate
three-shot GT acceptance remains pending. Relevant merged capture/render/optical/
replay/trace suite:237 tests total,236 pass and1 sandbox socket skip. Separate
V2.22.4/V2.25 checks:57 pass. Reports, synthetic artifacts and tests:
`/data/skjutbana/evaluation_runs/render_history_foundation_20261017_191146/`.

**Optical transfer falsification (2026-10-18):** the existing three neutral
WHITE/BLACK/MID_GRAY triplets now have a read-only, hash checked audit via
`physical_optical_lab transfer`. Fixed per-channel endpoint interpolation misses
held gray by about8 DN mean absolute error in responsive camera pixels; a
two-other-triplet coefficient improves some mean errors while worsening blue P95
from17–18 to42–44 DN. Endpoint response also varies strongly by B/G/R, with median
channel spans2/9/17 DN. Same-capture samples are not session validation and contain
no repeated neutral state for identifying flicker or cause. Synthetic gamma and
1px-misalignment controls leave larger off-target residual than an injected8 DN
local perturbation; fitting the evaluated pair itself erases it entirely. This
rejects immediate pixelwise transfer subtraction as a safe ranking feature. It
does not explain existing wrong selected coordinates, change emitter accuracy, or
justify a mask/veto. Full paired results and seed/source hashes:
`/data/skjutbana/evaluation_runs/optical_transfer_research_20261017_180104/REPORT.md`.
No model, selector or live authority changed.

## One enemy / one frozen hitbox research foundation — 2026-10-14

**IMPLEMENTED / OFFLINE VERIFIED. PHYSICAL SINGLE-REGION ACCEPTANCE PENDING.**
This is the new practical priority; Infinite Trench and live authority are unchanged.
The existing `ObjectPhysicalQuery` already accepts one region. The existing replay
CLI now accepts `--single-region OBJECT_ID` or `--each-region` (one at a time),
using saved crops, frozen exact shapes/homography and unchanged query mechanics.
No new detector, region owner, weights, thresholds or live consumer was introduced.

Research family ledgers retain raw local change, registered change beyond the
observed PRE envelope, bounded context-fitted translation/photometry, and multiscale
structure of the remaining residual at existing candidate coordinates. Exact-shape
pixels and outside margin remain separate. These correlated descriptions do not
prove material damage; motion, tape, old holes and projected edges are never vetoes.
Raw/spatial maps are saved for later primary-versus-secondary analysis, not assigned
physical causes. The recent object-query PREs are not the guarded GT references.

Projector explanation remains **UNAVAILABLE**: existing shots lack an immutable
rendered-image identity and calibrated optical response. Pygame owns the mutable
screen, but a deferred reference would not preserve its old contents. Saved camera
homography alone is not a radiometric projector model. Future reuse belongs at the
existing render/flip and shot-freeze hooks, with bounded immutable image retention;
no desktop capture or live hook was added in this offline pass.

On `can_play_candidate_compare_20261011_203905`, 35 isolated region runs over five
events yield30 legacy `OBJECT_HIT` supports and5 legacy UNKNOWNs; event6 has no
replayable geometry/images. **All36 research records remain physical UNKNOWN.**
There is no independent hole/object truth. Merely removing competing objects does
not certify an impact. Among those35 runs,20 have one native qualified coordinate,
10 have several and5 have none. Coordinates remain diagnostics, never snapped.
128 region/POST measurements are available and5 missing tiles remain explicit.

Offline CPU median/P95: unchanged query20.6/34.1ms per isolated event-region;
local registration/envelope2.33/3.39ms per region frame; residual structure24.48/
32.66ms. Motion ledger shares registration cost, not another witness. Exact-mask
construction130.3/219.5ms and total research238.7/337.9ms are offline overhead;
these are **not live latency measurements**. No research cost enters gameplay.
26 new tests pass;241-test relevant run:240 pass,1 existing sandbox socket skip.
Broader65-case boundary run:63 pass,2 unchanged readiness fixtures fail, reproduced
independently (second-POST final-decision assumptions; no production guard weakened).
V2.25/V2.22.4 checks pass. Both saved-data passes have identical semantic hashes
for all36 entries. Details and source
hashes in `/data/skjutbana/evaluation_runs/single_region_foundation_20261014_173206/`.
The root REPORT preserves scope, reuse points, runtime and the future max10-shot
inside/near-outside matrix. No physical capture or accuracy improvement claimed.

## Optical/HIL lab v0.1 — 2026-10-14

**IMPLEMENTED / OFFLINE VERIFIED. PHYSICAL OPTICAL VALIDATION PENDING.**
`automation.physical_optical_lab` provides passive noise surveys,20 projector
probes and saved-data geometry audits. It reuses the existing TCP command queue,
EventListener/EventBus, CameraFrame/ring, HitInput homography and bounded native
image writer. A dedicated `SKJUTBANA_OPTICAL_LAB=1` process bypasses audio dispatch,
scanner and game updates. Normal gameplay and GT capture contracts are unchanged.

Passive analysis streams tile mean/stddev/range and histogram median/MAD (1DN
quantized tile means, not per-pixel noise), brightness drift/differences, source
timing/gaps and existing diagnostic global translation. Default raw sampling is
every10s. Bright/dark squares and vertical/horizontal edge patches use five
viewport-local positions with baseline/probe/recovery and explicit flip/receipt
barriers. Response location is measured over the whole camera image, without
expected-location snapping. Saved homography roundtrip, optical centroid spread
and reference disagreement are separate; missing calibration stays UNAVAILABLE.

Synthetic validation:900 passive observations/3 raw samples;20 probes/60 raw
frames; maximum synthetic response roundtrip displacement0.00471px. This is test
geometry, **not physical or projectile accuracy**. Native-size synthetic cost is
median92.9ms/P95104.0ms per3840x2160 frame, largely full-image SHA256. Native30fps is
not demonstrated: backpressure is counted and marks a run INCOMPLETE. Research-only
camera retention is8 frames, processor backlog2; ordinary camera retention remains
300. Stable statistics consume16.9MB at4K; synthetic process peak267MB excludes the
real camera ring. Default passive raw storage is about75MB/30s at4K;20 probe triplets
about1.49GB. Full-rate storage is explicit `--save-all-frames` and may drop writes.

Detailed inventory, test logs, cost profile and reports:
`/data/skjutbana/evaluation_runs/optical_hil_development_20261014_103415/`.
The sandbox prohibits sockets: actual TCP roundtrip test is skipped; existing
command-queue/main-thread/EventListener parser path and synthetic lifecycle pass.
173 relevant unittest cases:172 pass,1 socket test skipped; another41 V2.22.3/
V2.22.4 checks pass. Python compilation and git diff checks pass.
No camera/projector was opened. The separate three-shot GT physical acceptance
remains pending. PASSIVE_VARIABILITY and PROJECTOR_RESPONSE are never hit evidence.

## GT timing hardening — 2026-10-14

**IMPLEMENTED / OFFLINE VERIFIED; PHYSICAL ACCEPTANCE PENDING.** No camera was
opened and no new physical shots or labels were made. The old three PREs remain
UNQUALIFIED: −50.556/−29.546/−38.350ms relative to receipt-anchored audio; the
operator saw the new hole in PRE. All nine settled neutral frames remain intact.

The saved backend is V4L2. Raw OpenCV POS_MSEC is present, but its clock/source
flags and device sequence are not exported. It is not verified exposure time.
Camera receipt follows cap.read(); publication follows rotation/flip and precedes
ring insertion. Audio uses PCM receipt/sample-position estimates, not a device
timestamp. Neither clock proves physical impact timing. Keep the 500ms guard:
`pre_cutoff_verified != causal_pre_certified`; the latter remains false.

The existing ring holds 300 frames (about10s at requested30fps, not a measured
retention guarantee). GT previously searched it after live closure. The opt-in
adapter now pins a readonly native PRE reference immediately after event dispatch,
before object/scanner work; no pixel copy, hash or disk write occurs there. Missing
history is fixed as UNAVAILABLE with no later fallback. Writing and the unchanged
WHITE/BLACK/MID_GRAY phase still wait for live closure. Synthetic300-frame binding:
median1.641ms, P951.908ms; idle hook0.0007ms. This is not measured physical latency.

`physical_gt_timing_v1` adds explicit clock semantics, source identity, deltas,
guard, certification and null unavailable fields to review sidecars/manifests.
`python3 -m automation.physical_gt_audit --capture CAPTURE` is read-only, validates
hashes and reports PRE qualification and each neutral image. Manual labels now
record their inspection basis and explicitly cannot certify PRE. An independent
human observation note can support a settled-image click without PRE; it never
creates a label automatically. UNKNOWN/no overlays remain enforced.

143 capture/label/reconciliation tests and V2.22.3/V2.22.4 selftests pass. Report,
historical hashes and reproducible synthetic cost measurement:
`/data/skjutbana/evaluation_runs/gt_timing_hardening_20261014_075506/`.
No detector/gameplay authority, camera acquisition settings or neutral timing changed.

## GT-review PRE causality repair — 2026-10-13

Operator observation in `physical_gt_capture_v1_20261013_142407`: the new hole
was already visible in PRE. Its three PRE receipts were only50.556/29.546/38.350ms
before the receipt-anchored audio estimate. The GT adapter independently selected
the latest ring frame before audio, bypassing the older shot-time PRE offset.
This was a reference-selection bug, not evidence of a clean physical baseline.
All three existing PREs are **causally unverified**, and fail the new guard. Original
capture/labels are preserved; physical impact time cannot be recovered from these
clock fields or unverified backend timestamps.

GT capture now reuses `select_recent_pre_frame_v2223` on native ring references,
requiring camera receipt AND publication at least500ms before audio, with complete
camera/audio clock provenance. No recent/static fallback; absence is PRE UNAVAILABLE.
Saving and review loading both verify the cutoff. Sidecars retain the rule, audio
acquisition, receipt/read/publication timestamps and signed deltas. A passing
`pre_cutoff_verified` is **not** physical certification: `causal_pre_certified=false`
remains explicit because audio upstream delay/exposure/impact are unmeasured.
Legacy PREs are marked UNQUALIFIED in review. Neutral settled acquisition, live
detector/gameplay authority and same-shot timing are unchanged. No new shots or
labels were generated. 136 relevant capture/label/reconciliation tests pass;
compilation and diff checks pass. Detailed timestamp audit lives under
`/data/skjutbana/evaluation_runs/gt_pre_causality_20261013_134750/`.

## Independent full-frame GT capture v1 ready for observability test — 2026-10-13

Operator review found the previous paired object crops **not independently
labelable**, despite PRE/POST, blink and zoom. Candidate data exists; exact hole
GT does not. All six events remain UNKNOWN. No candidate-derived labels, new
detector hypothesis, training or physical accuracy claim.

`physical_collection play-can --gt-review --gt-shots 3` now opt-ins to a separate
post-decision research pause using CameraFrame/get_ring_snapshot, the existing
PhysicalTraceRecorder bounded async NPY writer and the installed V2224 run loop.
It waits for both published OBJECT and terminal CURRENT plus an idle worker/no
pending audio. Native PRE + up to2 LIVE_POST frames are copied only after closure;
then WHITE/BLACK/MID_GRAY camera frames are saved with **GT_SETTLED** roles,
frame/acquisition/orientation identity and pixel/file hashes. They never enter
ordinary trace.frames or same-shot live evidence. The same game scene is restored,
review buffers purged, and scanner/audio rearmed; scores/rules are unchanged.
Missing images, overlapping events, interruptions and failed restoration stay
explicit. Default gameplay never constructs the research adapter.

`physical_trace_label --gt-review` reuses the original-image crop UI, now also native
BGR full frames. PRE inspection + original GT_SETTLED click produces separate
atomic/versioned `physical_gt_review_exact_camera_v1` labels; UNKNOWN remains valid.
No candidate overlays or assisted XY. Existing paired oracle analysis accepts
these independent labels without treating review frames as detector evidence.

Software-only timing: pending live hook median1.54µs/p95 1.88µs, zero array jobs;
six3840×2160 BGR frames drained in0.813s (6–23ms copy,126–160ms writer/image).
Configured GT waits total3.3s plus acquisition/I/O; simulated phase3.35s. Real
live latency, projector exposure/settling and hole visibility remain unverified.
Next is the three-shot **observability**, not accuracy, acceptance in the runbook.
24 new tests and the94-test focused capture/label/reconciliation set pass. Broader
regression:220/223 pass; three unchanged `object_hit_selftest` fixtures expect a
final decision at the second POST, but current pre-existing behavior is
`UNCERTAIN/awaiting_object_disambiguation`. They fail separately too; authority
was not weakened. V2224 async and current disambiguation checks pass; compilation
and diff whitespace checks pass.
Inventory/measurements: `/data/skjutbana/evaluation_runs/physical_gt_capture_v1_prep_20261012_175534/`.

## Independent crop-label adapter ready — 2026-10-12

`physical_trace_label --paired-object-crops` reuses the existing Pygame manual UI
and display-to-source coordinate helper. Added native crop-origin/frame-hash binding,
original PRE/POST toggle/blink, pixel zoom/pan, POST-only final clicks, explicit
UNKNOWN and separate atomic versioned `exact_camera_ground_truth.json`. Candidate,
support, target and heatmap views are unavailable in this mode; no current calibration
or guessed camera scale. Crops are saved grayscale inputs, not recovered full RGB.

Prepared the169 crops for events1–5 of `can_play_candidate_compare_20261011_203905`;
event6 remains IMAGE DATA UNAVAILABLE. Same-frame tiles group by timestamp/acquisition.
Events2/4 have partial last POST tile coverage. All physical labels remain UNKNOWN;
no holes were labelled by the assistant. Review package and inventory:
`/data/skjutbana/evaluation_runs/paired_manual_label_prep_20261012_152909/`.

`object_candidate_reconciliation --paired --exact-camera-gt FILE` now validates
independent source-bound labels before reporting saved-pool @5/@10/@20/@42 oracle.
Absent/UNKNOWN labels produce no oracle; incomplete/changed-source labels fail
closed. CURRENT selected/emitted metrics remain separate; no object truth inferred.
Missing raw/intermediate stages remain UNAVAILABLE, and changing mature packets
are not merged into a best-over-time oracle. 112 relevant tests pass, including synthetic UI clicks and source-bound oracle tests.
The actual CLI traversed all six events headlessly without saving labels;199 prior
input hashes remain unchanged. Ready for operator labeling, not a physical accuracy
result. No live authority, detector, gameplay or settings changes.


## Paired OBJECT_LOCAL / mature capture analysis — 2026-10-12

Verified capture: `can_play_candidate_compare_20261011_203905`. Six audio/event IDs
exist; 1–5 have complete object traces, 169 crop files and 20 complete mature
boundary packets in total. Event6 has export-call log lines but no saved trace,
geometry or mature sidecars. A log call is not persistence acknowledgement.
Legacy exit metadata says returncode0; it does not record whether Ctrl+C occurred.
The operator explicitly confirms **no independent physical observations for any
of the six events**. All physical truth stays UNKNOWN. No object accuracy,
false-object rate, actual-hole recall or exact-camera oracle can be measured.

OBJECT results1–5 are UNKNOWN: multi-support5/4/4 on1/3/5, and deadlines on2/4
(356.98/352.72ms). Last observed regional supports on those deadlines were5/5;
they are not emitted support. Early mature workers arrive236.9/182.8/135.6ms on
1/3/5 but have no registered freshness; event5's early source frame predates its
audio peak by6.6ms. Registered worker deliveries are1937.4/1503.6/1811.6/1801.0/
1783.9ms, with1308–1687ms worker CPU. Scheduling alone does not explain that cost.

Every captured confirmation output has8 unchanged native coordinates. Exact-shape
coverage shrinks at that boundary (event2: three represented objects -> zero),
but absent GT this is not proof of losing the physical hit or removing noise.
Registered confirmations represent3/0/3/3 objects on1–4; event5 has no registered
confirmation packet. All strict research bridge results abstain (neighborhood
offsets and/or missing freshness), not evidence of no impact. No live change.
Local ledgers store three retained alternatives/object/frame, not the full raw
pool; worker sidecars are post-cleanup and confirmations post-balance.

`object_candidate_reconciliation --paired` adds per-packet CSV/JSON, unchanged-XY
geometry/provenance, timing, explicit partial events, hashed inputs and an UNKNOWN
operator worksheet using the existing schema. 87 targeted tests pass. Report:
`/data/skjutbana/evaluation_runs/object_paired_pool_analysis_20261012_083654/REPORT.md`.
Next is source-bound independent annotation of saved crops before detector choices.
The new crop-origin/frame-hash adapter above supplies separate label output; use
its paired mode rather than the legacy full-frame mode on these originals. No new
capture, labels, training, threshold changes or live promotion; S03 untouched.

## Capture console ergonomics — 2026-10-12

`physical_collection play-can` now shows compact event status and visible warnings
by default; `--verbose-console` restores detailed console output. Full original
stdout/stderr remains byte-for-byte in `runtime.log`. A small append-only
`logs/event_summary.jsonl` indexes shot/timing updates and canonical artifacts.
Ctrl+C drains final diagnostics before writing `runtime_exit.json`; requested
trace/export integrity failures remain visible. All new routing/serialization is
in the parent capture process. Detector/game/OBJECT_HIT semantics are unchanged.

Saved-stream checks on can_play_03/04 preserved raw bytes and reduced terminal
output from 846/527 KB to under 1 KB each. Measured incremental parent processing
was 2.59/2.14 ms per event (9 repeats; excludes real terminal rendering and camera
execution). No live latency or physical accuracy improvement is claimed. New
logging and relevant capture/reconciliation/replay tests: 79 passed. Artifacts:
`/data/skjutbana/evaluation_runs/capture_console_ergonomics_20261011_205510/`.

## OBJECT_HIT candidate ownership reconciliation — 2026-10-11

OBJECT_HIT currently **bypasses mature candidate pools**. `ObjectPhysicalQuery`
generates `OBJECT_LOCAL_CHANGE` components in frozen object crops, reusing V2
registration and V2.25 disc/ring arithmetic, but not CandidateGeneratorV2's
V1/FAST/bank/vault/region proposals. V2.25.1 is a regional extractor inside the
mature worker; it is not the object query. This is duplicated localization, not
proof that one path has better physical discrimination.

Read-only comparison artifacts:
`/data/skjutbana/evaluation_runs/object_hit_candidate_reconciliation_20261011_131358/`.
Operator object truth in can_play_03/04 gives eight real shots: the correct object
is supported in all eight, but all eight results are UNKNOWN. Support counts are
5/7/7/7/5 and 7/4/7. The false-audio control can_play_04:4 has zero object support,
`no_causal_recent_surface`, and no crop replay inputs. Exact hole XY is unavailable.

Complete mature candidate pools were not saved in these captures. Console V2.25.2
logs show fresh nominees in all seven **expanded groups**, including the control;
these rounded working-space summaries do not prove exact-shape membership. The
later ordinary CURRENT result on that control is (2555,1315), inside frozen
beans_xxl; it is not OBJECT_HIT authority and includes a projection-change warning.
This rules out using the late CURRENT winner as an object shortcut.

Registered mature jobs took 1348.0–1479.2 ms on these captures, beyond the 350 ms
object budget. Earlier non-registered jobs exist, but lack registered-freshness
proof. Frame time is not worker-delivery time. Historical immutable D01/S01/S02/
POST_FIX caches reproduce all 39 original CURRENT selections unchanged: selected
@5 = 5/35 impacts versus current-pool oracle 16/35. This older cohort is **not** the
modern 37-impact selector benchmark. Only 7/29 native-clock historical events have
recorded consumed candidates by 350 ms; POST_FIX delivery clocks are reconstructed.

Implemented: `automation.object_candidate_reconciliation` consumes named captures
and the existing immutable stage cache, preserving unavailable evidence explicitly.
A pure research adapter in `object_physical_replay` projects unchanged native XY
into exact frozen shapes, retains overlaps/provenance, checks actual delivery and
confirmation clocks, excludes FULL-RESCUE, and abstains on missing/truncated or
neighborhood-only proof. No live resolver uses it. Optional `play-can --object-crops
--mature-candidates` exports bounded worker-delivery/local-confirmation sidecars via
the existing trace writer (32 pools/event, 1024 candidates/pool, 8 MiB/event).
Default runtime authority, settings, candidate ordering and normal FULL-RESCUE are
unchanged. No S03 data was accessed.

Software timing: native 40-row capture copy/encode/enqueue mean 3.85 ms, p95 4.49 ms
(96 samples); pure 40-row research projection mean 0.60 ms (100 samples). These are
microbenchmarks, not demonstrated live overhead. No detector latency improvement
or physical accuracy improvement is claimed.

Checks: 23 new reconciliation tests pass; relevant broader unit suite 187/192
passes, with the same five failures observed before this task in object-hit/
readiness fixtures that expect pre-continuation termination semantics. All 137
async/FAST/tracking/V2.25.1–3/continuation script checks pass. User's existing query,
replay and continuation-test changes are preserved. Next: capture the missing
paired native pools/delivery times with independent object observations before
changing authority or deciding whether mature-worker reuse can meet the deadline.

Preserved negative results: waiting for multi-support to decay, simple signed
freshness, early-to-late birth, dense residual, settled PRE-to-next-PRE permanence,
and simple scalar ranking did not safely resolve object identity. Do not repeat
these as new hypotheses. Controlled illumination remains a hypothesis, not a proven
requirement. Selector/locality research remains parked; safe offline exact selector
23/24/25/26 and frozen oracle 32/33/34/36 remain unchanged and live-unpromoted.

## OBJECT_HIT saved-crop replay and exact batching — 2026-10-08

Second physical run `can_play_02`: five UNKNOWN outcomes, including two processing
deadlines. There is no independently entered object GT. The saved six crop tiles
contain two PRE and two POST observations per shot; no complete camera sequence.
`automation.object_hit_replay` now reuses the live query with saved pixels, frozen
shapes and saved calibration only. All nine available live frame ledgers reproduce
exactly, excluding processing clocks and the unsaved known-hole context. Offline
processing clocks are neutralized: this is evidence replay, not live timing replay.
Missing crops/mapping fail closed; compact-only `can_play_01` remains log analysis.
Outputs include per-shot resumable checkpoints, 35 object rows, candidate recurrence,
input hashes, scalar parity and optional profiles. No labels are inferred from aim.

Clock-neutral supported-object counts are **5/4/3/1/6**, unchanged by batching.
Shot4's single-object result is a counterfactual to its live timeout, not a verified
hit. `clean_pre_certified=false` and `physical_cause_certified=false` deliberately
describe limitations, not bypassed mandatory gate inputs. SUPPORTED establishes
change beyond the observed PRE envelope, not projectile causation. Two PRE samples
about80ms apart cannot certify a clean baseline. Recurrent coordinates and local
nuisance diagnostics are recorded; neither is an automatic veto. No new support
rule was justified or installed; multiple supported objects still return UNKNOWN.

Profiling found repeated disc/ring evidence extraction dominating query cost.
OBJECT_HIT now batches the same bounded nominees with scalar-equivalent reduction
order: coordinates, raw values, qualification, retention and decisions match exactly.
Same-run saved-crop CPU: scalar247–255ms versus batched113–115ms (five-repeat batch
medians), excluding I/O/camera waits. All candidates still receive the same evidence;
the350ms deadline is unchanged. Actual live latency after this change is unmeasured.
Ordinary EXACT_COORDINATE/FULL rescue and mouse/debug geometry remain unchanged.

177 targeted tests pass. Detailed report and commands:
`/data/skjutbana/evaluation_runs/object_hit_replay_20261009_01/REPORT.md`.
**Next: local replay, then a short independently observed crop retest for latency and
object decisions.** Support-rule research needs a longer diagnostic PRE baseline;
the current crop flag captures only actual query inputs, not that longer baseline.
S03 untouched; safe offline selector and physical captures preserved. Git checkpoint
was blocked by read-only `.git`; the original work is also preserved as a patch and
file copies in the report directory. No accuracy improvement or live promotion claim.

## OBJECT_HIT support qualification and bounded crop retest — 2026-10-08

First physical Skjutprylar run `can_play_01` exited normally but returned UNKNOWN
for all ten fired shots: 5/6/7/7/7/7/6/7/7/7 supported objects. All70 logged best
candidates passed local confirmation;66 were inside requested shapes. The rule
proved unsigned difference from one PRE in two POST frames, not event newness.
Seven supported candidates reversed mean core polarity;34 recurred within5px of
a prior logged same-object candidate. Neither recurrence nor polarity identifies
the actual physical cause. There are only four compact files, no saved image crops,
and no independently filled physical observations. Intent is not GT; no replay or
object-accuracy measurement can be fabricated from this run.

Opt-in OBJECT_HIT now additionally requires localized signed change beyond the
observed registered PRE range in two POST observations at the same XY, with matching
core polarity. Reuses existing crop registration, photometry and disc/ring thresholds;
no threshold tuning, source/game bonus, old-hole veto or score-based object tie-break.
PRE history is aligned once; its envelope follows the existing POST registration.
Missing history remains UNKNOWN. This is a necessary freshness qualification, not
proof of projectile causation; new projected changes/registration residuals can
still pass, and damage already present in PRE can be missed. Multiple supported
objects still abstain. Ordinary EXACT_COORDINATE and legacy OBJECT behavior remain.

`physical_collection play-can --object-crops` optionally records actual query-only
PRE/POST crops through the existing bounded asynchronous PhysicalTraceRecorder:
20 events,3 PRE/8 POST maximum,11M uint8 pixels/event,16MiB queue. Full-frame capture
stays disabled, saved settings untouched. Each shot checkpoints input identities,
geometry, hashes, complete scoped candidate ledger and explicit persistence errors.
Runtime logs include each object's three retained alternatives, freshness values,
qualification reasons, PRE registration and timing. No independent truth is invented.

165 targeted query/gameplay/replay/capture/coordinate tests passed. Isolated generated
4K seven-object benchmark (five repeats): old query CPU mean57.77ms/P9561.59ms,
new87.95ms/P9589.77ms; freshness29.18ms, object decision0.121ms. This excludes real
camera/audio/projector waits and optional crop recording, and is not measured live
latency or accuracy. Original run audio-to-decision was202.6–265.6ms. The350ms query
deadline remains. **Next: short physical retest with independent observed damage and
bounded crops; do not tune these ten logs or resume selector research.**

Audit: `/data/skjutbana/evaluation_runs/object_hit_support_20261008_01/REPORT.md`.
Original capture preserved. S03 untouched; no exact-coordinate/live accuracy claim.

## Existing Skjutprylar: opt-in OBJECT_HIT ready for gameplay test — 2026-10-08

The existing can game already had a live ObjectPhysicalQuery, frozen GameObject
geometry, two-frame local confirmation and immediate reactions. Reused that path;
no detector, game, model or evidence subsystem was replaced. `object_hit_regions`
now requests an explicit `object_decision` on the existing physical.object_result:
one supported frozen object -> OBJECT_HIT(id); competing supported objects ->
UNKNOWN. Selection reads per-object evidence before public top-three truncation.
Exact shapes (or a plain HitRegion's rectangle) define membership; technical search
margin, global CURRENT/FULL rescue and fictional z-order cannot create object hits.
ObjectManager verifies the frozen identity and preserves exact observed diagnostic
XY, active/generation guards and once-only damage. Can scoring/art/rounds unchanged.

`python3 -m automation.physical_collection play-can --output-dir /data/skjutbana/evaluation_runs/can_play_01`
starts the normal app: choose **Spel > Skjutprylar**, at 20 m. The process mutes can
SFX and disables full physical tracing without editing saved settings (currently
pointing at an old trace root). Compact OBJECT-HIT decision and later CURRENT logs,
source hashes and 15-shot manual notes go into the fresh output directory. Existing
full research capture/preflight remains separate and unchanged. No hardware or new
physical capture was started by this implementation task.

Test: five named cans once each as player 1, again as player 2; R resets, then five
deliberate outside/between shots. Record observed object, shot_id and correct/wrong/
missing object, or false/clean control. Independent physical observation remains
truth; intended aim and game response are not labels. Full steps are in
PHYSICAL_CAPTURE_RUNBOOK.md. Nine of ten targets with five clean controls can be
called PLAYABLE under this initial test, not proof of general 95% physical accuracy.

154 targeted tests and 150 V2.24/V2.25 explicit checks pass. A uniform old-hole
fixture exposes existing registration-generated competing hypotheses: the new
semantic correctly abstains. Game scoring is separately tested with fixed fixture
registration; no production threshold was weakened. Five isolated generated-4K
timing samples for seven targets: total crop CPU mean 55.36 ms, P95 56.07 ms;
proposal 8.12 ms, local confirmation 0.84 ms, object decision 0.065 ms. This excludes
real camera/audio waits, projector response, rendering and competing CURRENT work.
The existing 350 ms deadline remains; overload abstains. No live latency or physical
accuracy improvement is claimed. PRE may still be post-damage; physical reliability
must be established by the short gameplay test.

Shoot/Don't Shoot was inventoried: it currently has sprite slots/countdown, no
HitRegions or physical-result consumer. The same API can expose frozen sprite
regions for both friendly/hostile characters and let game rules consume object_id;
no separate detector is needed. Migration is parked until the can test.

Exact-coordinate code/FULL rescue, safe offline linear 23/24/25/26 and oracle
32/33/34/36 are unchanged. Locality/selector research remains closed. S03 untouched.
Software artifacts: `/data/skjutbana/evaluation_runs/object_hit_gameplay_20261008_01/`.

## Locality-midrank ablation: false controls remain — 2026-10-08

Removed only `core_ring_concentration__event_midrank` from the rejected locality
test. Absolute locality, explicit missingness, all original baseline inputs and
16 baseline ranks remain. All retained TRAIN scaler values match the previous
fit exactly across 15 folds. Same linear model, 48 epochs, folds, nested Vision
TRAIN rows, seeds 1729–1731 and fixed-zero UNKNOWN; no new evidence or tuning.

All three seeds select 24/25/26/27 @5/@10/@20/@42, gain S02:13 and lose no prior
@5 success. However, **all are rejected**: false controls are 1/3/1, UNKNOWN 17/15/17.
S02:10 falsely emits in every seed; S02:2 and S02:8 also emit in seed 1730.
There are no >42 px or >100 px physical errors or protected regressions. Maximum
emitted physical error 22.241914 px, median 4.004992 px, P95 12.879188 px; worst-session
@5 remains 44.4%. Frozen candidate oracle 32/33/34/36 is unchanged and separate.
The safe offline linear 23/24/25/26 remains the baseline; no live promotion.

For the control pair, S02:13 at (2250,1413), locality 0.6494, is correct in all
seeds. S02:2's competing point (1713,1387), locality 0.4466, has margins against
UNKNOWN of -0.060/+0.032/-0.219. S02:10 at (3003,1126), locality 0.6130, remains
positive at +0.568/+0.662/+0.411. Locality rank appears only in post-fit audit.
Removing its inference column helps safety but does not solve it. Ranking and
emission still use the same logit, including 16 original event-relative ranks.
Stop locality scalar refinement; absolute locality remains contextual evidence,
not an emission guarantee.

Design audit only: a separate absolute-evidence linear gate at the fixed ranking
winner could reuse RankModel, gradients, TRAIN scalers and checkpoints. It would
need explicit exact-coordinate labels and train-only validation; no gate was
implemented. Do not feed in-sample ranker winners/scores into a learned gate and
call that cross-fitted. This is a parked research option, not a new search run.

136 focused tests passed, including 8 new ablation tests and existing lifecycle,
bounded storage, nested isolation and shared-evidence tests. Detailed metrics,
all control logits and reproducible checkpoints:
`/data/skjutbana/evaluation_runs/locality_midrank_ablation_20261008_01/REPORT.md`.
Native labels, frozen inputs, previous results, runtime and settings preserved.
S03 untouched. This is offline development evidence only.

## Core/ring locality: general signal, unsafe selector result — 2026-10-08

One bounded audit compared S02:13 VISION:3 at(2250,1413),4.013311px from GT,
with the temporal repair's false S02:2 VISION:2 at(2084,1376). Area-normalized
absolute core/ring pixel changes were5.653/1.202 versus6.041/3.556 grayscale
levels. Fixed concentration `(core-ring)/(core+ring)` was0.6494 versus0.2589.
Both used the same frozen24-frame prefix, native sampler and first3/last3 policy;
neither first window is certified clean PRE. No onset or damage proof follows.
The control's core/ring tail MADs2.784/2.983 collapse to0.199 in their difference,
explaining how a stable-looking contrast can hide substantial surrounding change.

The definition was frozen before the1184-row bank check. Median concentration:
0.857 for46 GT-near rows in23 linear successes;0.498 for9 GT-near selector-gap
rows;0.206 for212 control rows. Positive within-event ordering appears in all
five sessions, with substantial control/wrong-candidate overlap. Rank correlation
with rejected temporal strength/magnitude is only0.166/0.173; correlation with
existing signed change is-0.812 on its61 available rows. Locality is contextual
information from the same imagery, not independent physical proof.

This justified exactly one optional scalar test on the original23/37 linear
baseline, reusing frozen HELD and394 nested Vision TRAIN rows. Seeds1729/1730/1731
selected23/24/25/26,24/25/26/27,22/24/25/26 respectively. **All are rejected:**
all falsely emit on S02:2/8/10 and make one >100px error (max900.308px); UNKNOWN14.
All gain S02:13; seed1729 loses S02:1,1730 loses none,1731 loses S02:1/12.
S02:1 is protected. The32/33/34/36 candidate oracle is unchanged. No further fits,
threshold changes, model search or promotion; the safe23/37 linear remains.

Locality lowers the original false S02:2 point to rank5, but another frozen point
at(1713,1387) wins instead. In seed1729, the new locality event-midrank contributes
the same+1.026 logit to that control winner and the true S02:13 winner. This is an
exact within-model decomposition, not proof of a causal effect across retraining.
The S02 outer TRAIN fold contains one native control event; no split was changed.
Next scoped test, only if requested: remove only the added locality midrank,
retain absolute locality and baseline inputs, and compare the same three seeds.
This would test false confidence from relative rank, not add physical features.

128 focused tests passed, including lifecycle/storage/nested isolation and10 new
locality tests. No runtime/shared-evidence/selector code changed in this pass;
audit tooling and bounded fit scripts are offline only. Report:
`/data/skjutbana/evaluation_runs/core_ring_locality_20261008_01/REPORT.md`.
All prior uncommitted work, native labels, frozen sources, settings, trace symlink
and experiment artifacts preserved. S03 untouched. No live accuracy claim.

## Temporal feature-collision audit: loss located, repair rejected — 2026-10-08

Replayed148 hash-verified saved frames at11 existing Vision coordinates in
KOMP:1/5, POST_FIX:3 and S02:13. Source-local core/ring signals, every-prefix
witness lifecycle and frozen36-value rows reproduce exactly. All seven good/wrong
pairs have different signals. None ever obtains supported onset in this prefix.
The shared EvidenceBundle retains those signals, but `physical_ai_dataset.vector`
omits them and projects unsupported summaries/missing signed-change and noise to
identical rows. This is not quantization, shared-candidate evidence or registration
drift. One POST_FIX:3 pair also has different raw onset states, omitted by that
projection. Unsupported evidence must not be converted into physical proof.

Vision temporal extraction already runs at each exact XY. Its nine absent
morphology/local-change fields instead come from Classic producer records; the
Vision adapter supplies only the witness. Available local pixels do not justify
inventing the producer's contour area/circularity or a clean PRE reference.

One predeclared optional shared query describes the existing signal's first3 to
last3 signed contrast and weakest same-polarity tail change normalized by endpoint
MAD. These are two correlated descriptions of one contrast family, not certified
new damage. The source-independent sidecar covers1184 frozen rows plus394 nested
TRAIN rows, preserves explicit missingness, exact XY, cutoff and ordinal/receipt
limitations, and never changes support/revocation. No live hook or default feature
schema changes. KOMP remains ordinal-only; first3 is not certified pre-damage.

**Negative fixed-seed result:** all seven collisions become distinct, but the same
linear selector reaches22/24/26/27 (seeds1729/1730) and22/25/26/27 (1731), below
the23/24/25/26 linear baseline. All gain S02:13 but lose S02:3 and S02:12. First two
seeds falsely emit on control S02:2; last seed emits no controls. UNKNOWN17/17/18;
>42/>100 errors0, established protected failures0, max22.241914px, worst-session
@5=44.4%. KOMP:1 remains6.024px; KOMP:5 and POST_FIX:3 remain UNKNOWN. Oracle
stays32/33/34/36 of37. No promotion, further seeds, ablations or long run.

The original linear path reproduces all45 decisions and scores exactly.194 tests
pass, including witness/revocation, nested isolation, lifecycle/storage and new
information-loss regressions. S01:2 was rank1/UNKNOWN in the80k model, but is rank5
in the23/37 linear model and rank7 after this repair: lowering its threshold would
select a wrong candidate. Keep the80k champion and23/37 linear research baseline.

Next: one bounded source-independent core/ring spatial-change audit comparing
recovered S02:13 with false control S02:2, to determine whether existing local
versus surrounding change distinguishes them before adding any feature or model.
No physical nuisance cause is established by this result. Five proposal failures
remain separate. Report and resumable artifacts:
`/data/skjutbana/evaluation_runs/temporal_collision_20261007_01/REPORT.md`.
Labels, frozen inputs, old experiments, CURRENT, settings and trace symlink are
preserved; S03 untouched. These are offline development results only.

## Focused selector-gap audit and listwise probe — 2026-10-07

The frozen80k champion has ten oracle-available @5 gaps: KOMP:1/5,
S01:2/9/10, S02:12/13, POST_FIX:2/3/8. Five proposal failures remain separate;
the unchanged candidate oracle is32/33/34/36 of37. No relabelling or new proposals.

Four good Vision candidates (KOMP:1/5, POST_FIX:3, S02:13) have **exactly identical
36-value cached vectors to wrong Vision candidates**. Their preserved temporal
signals differ, so this proves a selector-input collision, not absent raw physical
information. Eleven of sixteen physical scalars are unavailable there. Producer
morphology/local-change is absent from all five Vision gap candidates; S02:12
retains temporal support but lacks nine local dimensions. Scalar support summaries
do not preserve the full signal when onset is unsupported/ambiguous.

TRAIN-only directional diagnostics find circularity favors the good candidate in
POST_FIX:8/S01:9; S01:2 already ranks correctly but abstains. These are modest
ranking/calibration opportunities, not proof of general separability. POST_FIX:2
and S01:10 remain nonidentical but directionally ambiguous. Support/choice/state
and darkening/change are correlated descriptions, not independent witnesses.

Two predeclared event-listwise probes reused RankModel/V2.23 gradients and the
nested TRAIN cache. Producer score/history is excluded; physical scalars/missing
flags plus within-event ranks are used. Uniform multi-positive <=5px targets,
explicit zero-logit UNKNOWN for native controls/no-good-candidate TRAIN events;
no held calibration, threshold search, epoch selection or new evidence.

**Linear selected23/24/25/26 of37**, gaining S02:12 without @5 regressions,
reproduced at seeds1729/1730/1731. Controls false0/8, >42 and >100 errors0,
protected regressions0, UNKNOWN19/45; worst-session@5=44.4%. Seed1729 median
3.982357px/P95 13.368820px, max21.501703px. MLP selected21/24/25/26 and was
rejected. This is a small offline development gain, not physical/live validation;
the original trial_060456 registry/artifacts remain unchanged. The comparison
also changes loss, feature projection and training pool relative to that champion,
so the gain cannot be attributed to listwise loss alone.

132 focused tests passed, including nested isolation and interruption/storage
regressions. No broad or long run. Next: a bounded information audit of the
already-saved temporal signals lost at the four scalar collisions, using TRAIN
directions only before proposing any additional feature. More search cannot
distinguish identical candidate vectors. No new capture is needed for that audit.
Report: `/data/skjutbana/evaluation_runs/selector_gap_20261007_01/REPORT.md`.
CURRENT, S03, settings, labels and trace symlink unchanged.

## Fusion 80k plateau, nested TRAIN cache and runner repair — 2026-10-07

`fusion_week_01` was deliberately stopped at **80,000 trials**. Its final research
champion is `trial_060456`: **22/24/25/26 Selected@5/@10/@20/@42 of37**, versus
the frozen **32/33/34/36 candidate oracle**. Controls falsely emitted0/8;
catastrophic >100px errors0; UNKNOWN19/45; emitted median3.974782px/P95
13.377420px; worst-session Selected@5=0.444444. History:
000814→006378→010489→017684→030437→060456. No later champion through80,000;
224469.261472 seconds spent, stopped2026-10-07T11:22:06Z. This improved the
offline frozen selected baseline20→22, not physical/live accuracy. Further search
on the old Classic-only TRAIN/full-union HELD mismatch is not recommended.

The existing Fusion adapter now accepts genuinely nested Vision TRAIN rows.
For outer TRAIN={A,B,C}, predicting C uses Vision(A,B) and reranker(A,B);
reranker samples for A come from Vision(B), and samples for B from Vision(A).
Outer HELD/dev and predicted C are excluded from every upstream fit/scaler/miner.
Reuse:15 existing pair models,5 new singleton models,15 inner rerankers, existing
RankModel and physical evidence query. The new cache adds394 eligible Vision
TRAIN rows across folds; all frozen HELD event records/features and labels match
exactly. Five sessions/45 events, pool32/final3, decision threshold0.5 unchanged.
Architecture/configuration selection remains repeated development CV.

Two controlled smoke fits used the final champion configuration, first its seed,
then seed+1. Selected results were20/23/25/26 and20/24/25/26; controls false3/0,
catastrophes2/3, UNKNOWN14/15. Both gained S02:12 but lost three @5 successes;
both were rejected. Established protected cases survived. **No new long run is
recommended.** Safe TRAIN construction fixes the structural exclusion but does
not demonstrate better selection or resolve missing/ambiguous physical evidence.

Runner repairs: interruptible two-step champion publication omitted `fusion`;
SIGINT protection also ended before final refresh. Metadata now publishes with
the transactional champion, interruption stays deferred through finalization,
and legacy status has a read-only fallback. Status for80k returns in~0.12s.
The old1,596,141,694-byte leaderboard repeated full event metrics and refresh
rescanned/resorted history. New runs use an incremental SQLite index and bounded
top20/recent100 JSON views; immutable trial/model/champion files remain the source
of record. The original80k artifacts were preserved, not migrated or resumed.
102 focused tests passed, including actual SIGINT/checkpoint/status/resume.

Cache: `/data/skjutbana/physical_ai_lab/datasets/fusion_nested_top3_v1_20261007`.
Report: `/data/skjutbana/evaluation_runs/fusion_crossfit_20261007_01/REPORT.md`.
CURRENT, settings, trace symlink and S03 unchanged; no model promotion. UNKNOWN
still does not mean validated NO_PHYSICAL_HIT. Prior research remains below.

## Offline frozen-union selector runner — 2026-10-04

`physical_ai_lab fusion-run/fusion-resume/fusion-status` reuse the existing
Evidence MLP, TRAIN-only scaler/miner, checkpoints, journal, leaderboard and
immutable champion history. The frozen Classic+Vision top3 cache contains1184
coordinates; oracle remains32/33/34/36 of37. Existing batched temporal evidence is
queried at added exact Vision XY; unavailable producer measurements stay missing.
No Vision fitting, new physical feature, GT change or live promotion.

**Restriction:** standalone Vision OOF is not downstream nested OOF. None of the
saved Vision TRAIN rows safely excludes the outer held/dev sessions. These rows
are omitted from training; all frozen union rows are scored on held events.
Thus the runner is operational, but full combined-pool training remains blocked
on deeper cross-fitted proposals. Do not describe it as fully nested fusion.
Decision threshold is fixed0.5; abstention is UNKNOWN, not validated NO_IMPACT.

Two real smoke trials completed, including resume/status. Best smoke selected
20/22/23/24 of37, median3.9748px/P95 71.5671px,18 UNKNOWN,1 control false emission,
1 error>100px; rejected by safety policy. Frozen baseline remains champion.
71 focused tests passed. Outputs: `/data/skjutbana/physical_ai_lab/fusion_smoke_20261004`;
cache: `datasets/fusion_frozen_top3_v1` under the same lab root.
Previous forensic/representation questions are parked; native labels, CURRENT,
S03, settings and trace symlink are unchanged. No long training run was started.

## Manual label/source lineage audit — 2026-10-04

S01:3 and S02:6 are both **LABEL_TO_SOURCE_LINEAGE_UNRESOLVED**. Runtime/session
identity, unchanged native labels and benchmark source hashes agree. S02's target
event also matches all128 files in its preserved September9 hash manifest.
S01:3 is physical shot3; S02:6 is physical shot5, because controls occupy runtime
IDs. Adjacent-event records provide no evidence of a label swap.

Historical annotation code defaults to the last POST but allows frame/view
changes; it saves neither the clicked frame/hash nor view/calibration identity.
The current calibration is later and cannot reconstruct that missing provenance.
Measured annotation-overlay shifts are at most0.084/0.068px, not an explanation
for the15.817/22.242px label-to-recorded-witness offsets. Neither label nor nearby
candidate is established as replacement truth. Both labels remain immutable.

The existing dataset module now accepts an optional hash-bound lineage reporting
sidecar. It never changes truth, model features, membership or canonical metrics;
unaudited events stay NOT_AUDITED. Frozen top3 union remains **32/33/34/36 of37**.
Excluding the two unresolved events gives32/33/33/34 of35 as a sensitivity check
only, **not a verified-lineage subset or accuracy gain**. No event has had its
clicked-source identity verified by this two-event audit, so that subset is N/A.

Next: independent human review of the two preserved forensic comparison sheets;
any label rebinding requires a separate explicit decision. No training or new
shooting is justified by this audit. Annotation source identity remains an
instrumentation gap; no runtime or annotation-writer behavior changed here.
Report: `/data/skjutbana/evaluation_runs/label_source_lineage_audit_20261004_01/REPORT.md`.

## Chronological raw-information audit — 2026-10-04

Frozen classic ∪ Vision top3 remains **32/33/34/36 of37 @5/@10/@20/@42**.
No training, benchmark relabelling, model promotion or CURRENT change. The audit
measured17 prespecified development events,624 saved frames and607 transitions:
five hard events, seven protected Vision saves and five deterministically selected
easy events. Native crop pixels, recorded receipt cutoffs and KOMP ordinal-only
limitations are preserved. Extra clocked POST was inspected only before decision.

There is no demonstrated common representation fix for the five failures:

- POST_FIX:10 has a near-GT **brightening** peak at raw33/NMS27 before `_unit`,
  error4.678358px. Clipping creates8,740 tied maxima and stable rank5671;
  uint8 rounding does not cause this loss. Its identity as new event damage is
  still ambiguous: polarity fluctuates and exact-GT onset is unsupported.
- S02:4's first transition has local-contrast rank8. The first3 reference spans
  the observed change; one earlier observation cannot certify clean stable PRE.
- S01:3 and S02:6 have persistent steps at **existing** candidate coordinates
  15.816977px and22.241914px from unchanged manual GT. Frozen Vision already ranks
  those neighborhoods2 and1. Native labels omit source-frame identity. This is an
  unresolved association, not evidence permitting automatic GT correction.
- S01:5 has weak/ambiguous new change at its labelled neighborhood. No hardware
  insufficiency or absent-projectile conclusion follows.

All five exact-GT locations remain unsupported by the existing onset rule;
this is UNKNOWN, not NO_PHYSICAL_HIT. Clipping also affects successful cases,
so amplitude loss alone does not explain the failure wall. A fixed GT-blind
three-observation persistent-change map recovers0/5 hard events in32 peaks and
only1/7 protected saves. Preserve this negative result. Float32 after clipping
cannot restore discarded amplitude; no hard top32 loss was caused by rounding.

**LONG_RUN_RECOMMENDATION: NO.** Next is a bounded existing label-to-source-frame
association audit for S01:3/S02:6, preserving original labels and benchmark.
Resolve lineage before further training. A future pre-clipping signed-amplitude
experiment is narrowly motivated by POST_FIX:10, but not yet qualified/promoted.

Report: `/data/skjutbana/evaluation_runs/chronological_information_audit_20261004_01/REPORT.md`.
New tools are diagnostic-only; shared preprocessing/runtime are unchanged. S03,
settings, traces, champions, prior exact-witness and Synthetic V3 results remain
untouched. This is source-information diagnosis, not selected/live accuracy.

## Vision representation / full-heatmap mining smoke — 2026-10-04

The frozen NMS-first reranker baseline was reproduced from its saved models:
all **45 event output coordinate lists match exactly**, with classic ∪ Vision
top3 **32/33/34/36 of 37** at @5/@10/@20/@42. Clarification: its Vision-only
32-peak pool covers **26/37 @5**; classic ∪ that pool covers **32/37**.

`automation.physical_ai_vision_repr` now adapts the existing lab runner, V2.23.6
convolution, registered-map cache and nested peak reranker. It supports bounded
TRAIN-only full-heatmap negative mining, separate warmup/refinement checkpoints,
native/context representations, session-safe scalers, immutable champions,
per-event ranks and failure walls. The primary pool stays32 and final budget3.
No Evidence Fusion, runtime detector, settings, game, or temporal-witness change.

The audit found that the winning base model already uses stride1 and a native
5×5 receptive field. Existing mining only reweighted its pre-sampled patch bank.
The new miner adds at most64 full-map false peaks per TRAIN event in one round.
The context variant retains all four native persistent channels and replaces
unused slots with their 9×9-smoothed context; the existing network then sees a
13px context field. It preserves native localization. Reranker physical-map
features keep their original semantics even when upstream representation changes.

Four predeclared, equal-seed/equal-epoch comparisons completed genuine nested
development CV on37 impacts/8 controls (80 Vision fits,20 reranker fits):

| Variant | Union pool @5 | Final union top3 @5/@10/@20/@42 |
|---|---|---|
| Frozen baseline | 32 | 32/33/34/36 |
| Persistent maps, extra epochs, no new mining | 31 | 30/31/32/34 |
| Persistent maps + mined peaks | 31 | 29/30/31/33 |
| All eight maps + mined peaks | 29 | 28/30/31/34 |
| Native persistent + context + mined peaks | 28 | 28/31/33/34 |

**Negative result:** zero new hard events enter the pool; every challenger loses
protected saves and is rejected. The frozen32 champion remains intact. Some
deep ranks improve (S02:6 raw10036→3608 with all maps), still far outside32.
This is not selected accuracy or physical validation. All controls still receive
three proposals; no rejection/emission claim follows. S03 was not accessed.

**NIGHT_RUN_RECOMMENDATION: NO** for this measured search space. Four trials do
not prove all representations impossible. Next is a bounded source-information
audit of the five failures: compare available chronological signed changes
before normalization against the first3/last3 cached maps. Determine whether
usable information was discarded or never captured before expanding training.
KOMP stays ordinal-only; none of these map policies establishes clean causal PRE.

Report: `/data/skjutbana/evaluation_runs/vision_representation_20261004_01/REPORT.md`.
Search input: `/data/skjutbana/physical_ai_lab/datasets/vision_representation_v1_20261004`.
Smoke: `/data/skjutbana/physical_ai_lab/vision_repr_smoke_20261004`.
The earlier physical exact-witness and Synthetic V3 results remain unchanged.

## Vision peak ranking / nested OOF reranker — 2026-10-03

The subsequent one-hour Vision search completed 219 trials. Its budget champions
are trial_000050 (top1), trial_000044 (top3), trial_000086 (top8). Best combined
classic ∪ Vision oracle @5 is **29/31/31 of 37** at budgets 1/3/8. Top3 has six
unique saves: KOMP:1/5 and S02:5/11/12/13. This is proposal coverage, not selected
accuracy. Eight controls are scored separately; S03 remains forbidden.

The six-event “local maximum below top8 or NMS” diagnosis has been resolved.
For top3 champion trial_000044, the best <=5px raw ranks are POST_FIX:3 **42**,
POST_FIX:10 **13503**, S01:3 **74155**, S01:5 **16035**, S02:4 **6580**, S02:6
**10036**. The geometrically nearest maxima are sometimes different, lower-ranked
points. Suppressors and full ranks are recorded, not inferred. All 36 audited
event/model combinations across the three champions reproduce their saved top8
XY exactly. Mere existence of a weak local maximum did not establish latent
37/37 coverage. Five failures are far below any reasonable small pool.

The existing lab now supports `peak-prepare/run/resume/status` through a focused
Vision-stage adapter. Maximum internal pool **32**, final proposals still **1/3/8**.
Two fixed orders were measured: raw top32 → rerank → NMS, and original NMS → first
32 survivors → rerank. These are different bounded pools from the same heatmap;
they are not claimed to be the same candidate set. Only the latter contains the
POST_FIX:3 witness, at NMS rank27. No cap search, coordinate refinement or snapping.

The reranker reuses V2.23's small MLP, scaler, event-balanced <=5/>42 label loss,
hard-negative miner and optimizer checkpoints. Its 24 allowlisted features are
heatmap/local-peak geometry plus means/inner-ring contrasts of the existing eight
registered maps. Raw XY, GT, game geometry, model/fold ID are not input features.
No new temporal/support/revocation measurements were invented. Correlated maps
remain correlated measurements. Controls require native NO_IMPACT truth; UNKNOWN
training rows are excluded.

Training is genuinely nested: for each of five outer splits, three inner Vision
models fit two outer-TRAIN sessions and predict the excluded TRAIN session.
Outer held/development sessions are absent from all 15 inner fits. Reranker
weights/scalers/mining see only these cross-fitted TRAIN peaks. Held predictions
use the original outer Vision model, also excluding held/development. This
implements nested reuse **within Vision**, not downstream Evidence Fusion.
Architecture selection remains DEVELOPMENT CV, not untouched validation.

Two predeclared MLP configurations differed only in NMS order. Results:

| Method | Combined top3 @5/@10/@20/@42 | Changes vs trial_000044 |
|---|---|---|
| Original | 31/32/33/35 | reference |
| Rerank before NMS | 30/32/33/35 | loses KOMP:1; rejected |
| NMS before rerank | **32/33/34/36** | gains POST_FIX:3; no losses |

POST_FIX:3 preserves exact XY **(2250,1321)**, error **4.262282px**, promoted
raw42 → NMS27 → reranked3. All six prior unique saves survive. Top3 wrong proposals
>5px drop 87→85, >42px 79→73; all events still receive exactly three proposals.
Controls still receive three proposals, not rejected hits. Combined top1 remains
29/37 @5; top8 becomes32/37. The rejected order promotes a KOMP:1 neighbor just
outside 5px, which then suppresses the good peak. NMS itself is not a proven bug.

The remaining five—POST_FIX:10, S01:3/5, S02:4/6—have no <=5px peak in either
32-point pool. The NMS-first pool's union oracle ceiling is **32/37**, already
reached by this smoke; its remaining opportunity is better top1/burden/stability,
not >32 coverage without different upstream proposals. No weak-physical-evidence
or low-contrast diagnosis is invented for those absent coordinates.

Artifacts: `/data/skjutbana/evaluation_runs/vision_peak_rerank_20261003_01/REPORT.md`;
nested cache `/data/skjutbana/physical_ai_lab/datasets/vision_peaks32_nested_20261003`;
authoritative smoke `/data/skjutbana/physical_ai_lab/vision_peak_smoke_final_20261003`.
The two configurations were repeated after a reporting-only fix distinguishing
protected regressions from already-uncovered top1 events; every metric matched.
20 new tests pass, plus 33 lab, 26 Vision and 15 common-verifier tests; relevant
V2.23 checks pass except the previously documented unchanged V2.23.1 fixture.
720 final proposals pass model/hash/held-lineage checks. CURRENT, settings, traces,
game assets, frozen classic bank, exact-witness behavior and S03 remain unchanged.

Next: one bounded local reranker search to check stability and top1/burden under
the save-preserving champion guard, then stop at this pool's measured ceiling.
Do not spend days searching for >32 with this frozen input. No long run here.

## Vision Proposal Lab V1 — 2026-10-03

The one-hour Evidence experiment is now analyzed, not extended. Of 2,096 trials,
only `trial_000934` reached raw Selected@5 **22/37** (23/24/25 at @10/20/42).
It saved S01:2 and S01:9 with no @5 regressions, but emitted five control hits and
five new >100px errors (KOMP:5, S01:5, S01:10, S02:5, S02:11). The exact comparator
rejected the new catastrophes first. Strict champion `trial_001115` remains
20/37. `trial_000187` won the UNKNOWN-count tie-break (22→21, adding an incorrect
88.008839px emission on S02:4 and worsening emitted error tails); `trial_001115`
then improved median error 3.929977→3.899767 px.
`failure_wall.best_after` reports the raw maximum, including rejected trials.
Twelve of fifteen common failures lack a <=5px coordinate in the fixed retained
bank; POST_FIX:2, POST_FIX:8 and S01:10 have one but are not selected correctly.
The classic ceiling remains **25/37 @5**, not a claim about every historical
unretained proposal. Further Evidence-only search is not the immediate priority.

`automation.physical_ai_lab vision-*` now reuses the same unattended lifecycle
for V2.23.5 registered maps / V2.23.6 convolution. Native camera-resolution maps
are cached once; small models search stride 1/2/4, channel subsets, loss and
training settings. Own learned peaks have frozen **top-1/top-3/top-8** budgets.
They never snap to GT, classic proposals or game geometry. Classic XYs are
immutable; exact duplicates are removed from union, nearby distinct points stay.
Five whole-session folds fit weights, normalization and hard-negative mining on
three TRAIN sessions only; the development and held session are excluded.
Every proposal carries model/data/code hashes, training/held sessions, rank,
uncalibrated logit, exact camera XY and source-frame provenance. UNKNOWN truth
never trains as a negative; operator-supported NO_IMPACT can. Nested Vision→
Evidence fusion remains disabled pending outer-fold-safe cross-fitting.

Two predeclared seeded OOF smoke trials completed (10.88 / 19.58 s core trial
time; second via resume). Trial 1 (stride 2) measured:

| Additional budget | Vision oracle @5/@10 | Combined @5/@10/@20/@42 | Unique @5 saves |
|---|---|---|---|
| 1 | 1/3 | 25/27/29/31 | none |
| 3 | 4/9 | 26/29/30/32 | KOMP:1 |
| 8 | 7/12 | 27/30/31/33 | KOMP:1, KOMP:5 |

Denominator is 37 physical impacts; eight controls are also evaluated. KOMP:1
has rank-2 XY (1897.5,1357.5), error **3.982516 px**; KOMP:5 has rank-7 XY
(1761.5,1487.5), error **3.270506 px**. That model trained on D02/S01/S02, never
KOMP or its reserved development session POST_FIX. These are independent learned
proposals, **not selected hits or live validation**. Top-8 also adds 289 proposals
farther than 5px from labelled GT across physical events (270 farther than 42px),
and eight proposals on every control. Confidence is not calibrated; no rejection
or physical support claim follows. No Evidence selector was retrained on them.
Two trials are not a Vision plateau. The first3/last3 history representation is
fixed and GT-free but not independently qualified clean PRE; KOMP clocks remain
unknown. Stride 1 is covered by implementation/tests, not this physical smoke.

Artifacts:
`/data/skjutbana/evaluation_runs/vision_proposal_lab_20261003_01/REPORT.md`,
native cache `/data/skjutbana/physical_ai_lab/datasets/vision_proposals_v1_20261003`,
smoke `/data/skjutbana/physical_ai_lab/vision_proposal_smoke_20261003`.
The report includes full per-session/budget results, lineage, failure wall and
commands. New Vision tests (26), existing lab tests (33), relevant V2.23.6 and
shared witness tests pass. An additional legacy V2.23.1 selftest fails its old
"good" promotion fixture: baseline coverage/fresh-domain fields now required by
the unchanged registry are absent. Test and registry match HEAD; neither was
weakened. CURRENT, settings, traces, S03 and all physical witness semantics stay
unchanged. Synthetic V3 status stays frozen.

Next: one local unattended Vision search, then inspect bounded unique saves and
common failures before spending more compute on Evidence selection:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m automation.physical_ai_lab vision-run --experiment physical_vision_v1_1h --dataset /data/skjutbana/physical_ai_lab/datasets/vision_proposals_v1_20261003 --hours 1 --seed 2361
python3 -m automation.physical_ai_lab vision-status --experiment physical_vision_v1_1h
```

## Autonomous offline physical AI lab foundation — 2026-10-03

This foundation preceded the Vision phase above. `automation.physical_ai_lab` builds a fixed cached
benchmark and trains the existing V2.23 NumPy MLP through a physical-evidence
adapter. This does not modify CURRENT, the frozen canonical challenger, settings,
proposal generation, exact witness retention, thresholds or runtime authority.

The fixed cache has **45 events / 1,056 exact retained coordinates** from KOMP
(6), D02 (6), S01 (10), S02 (13), POST_FIX (10): 37 labelled impacts and eight
operator-supported controls. No GT coordinates generate candidates or enter
features. Native labels, source hashes, missing measurements, raw witness
provenance and cutoff uncertainty are preserved. D01 pixels and S01:11's complete
cutoff remain unavailable. KOMP clocks remain unknown. The cache is a last-PRE
**offline reconstruction**, not exact live replay or physical validation.

Five fixed folds reserve one entire session for scoring, one for development
reporting and three for weight/scaler fitting. Repeated outer-session scores are
used for research model selection and therefore are NOT an untouched validation
estimate. S03 remains forbidden and unopened. Feature transforms/scalers never
fit the held or development sessions. Vision features are disabled: upstream
lineage checks exist, but nested OOF model generation/verification is incomplete.

The runner supports deterministic random configurations, epoch-level Adam/RNG
checkpoints, interruption/resume, exclusive ownership, immutable completed trials,
research champion history, model/source/dataset hashes, per-event predictions,
leaderboards, failure-wall summaries and queued full-retraining family ablations.
It reuses V2.23.5's stable hard-negative ordering on training sessions only.
No automatic model activation exists. Protected @42 regressions, new catastrophic
>100px errors and increased control emissions block research champion replacement.
Successive halving/evolution are deferred; this is bounded random search first.

Short Evidence NN smoke trials completed across all five folds. None displaced
the frozen exact-witness baseline: initial trials either lost Selected@5 or
introduced control emissions; new catastrophic errors also blocked acceptance.
These are plumbing checks, not accuracy gains.
The frozen baseline remains KOMP **4/6 @5/10/20/42**, D02 real **2/2 @5**, controls
**0/4 final support**, shot 6 **2.450390 px**, and later revocation of D02:4.
CURRENT KOMP remains 1/6. The full frozen cache selects 20/21/22/23 of 37 impacts,
with eight controls UNKNOWN (not validated no-impact rejections).
The fixed retained-bank oracle is **25/37 @5**: selector search alone cannot
reach 95% on this representation. Failure-wall reporting must distinguish absent
coordinates from ranking mistakes before spending more compute.

`automation.physical_ai_vision` adapts existing V2.23.5 registered evidence maps
and V2.23.6 spatial convolution to physical chronological history. Full-map peaks
are its own coordinates; no dense/target snapping is used. A seven-event map-cache
and two-epoch smoke exercised this path. Its first-three/last-three history
representation is not qualified clean PRE, its existing pair loss does not train
control abstention, and it is not a full benchmark Vision result. Raw-patch failure
history remains preserved; this adapter does not reuse raw-patch capacity alone.
Synthetic V3 qualification remains unchanged; no donor synthesis/training ran.

Commands (fresh experiment names; all data/models under `/data/skjutbana/`):

```bash
OPENBLAS_NUM_THREADS=1 python3 -m automation.physical_ai_lab run --experiment physical_ai_v1_12h --dataset /data/skjutbana/physical_ai_lab/datasets/witness_v1_20261003 --hours 12
OPENBLAS_NUM_THREADS=1 python3 -m automation.physical_ai_lab resume --experiment physical_ai_v1_12h
python3 -m automation.physical_ai_lab status --experiment physical_ai_v1_12h
python3 -m automation.physical_ai_lab queue-ablations --experiment physical_ai_v1_12h
```

No long job was launched. An interrupted epoch resumes exactly; a hard kill
conservatively charges time since its last durable heartbeat, including downtime.
`resume --hours N` explicitly adds budget. Mixed-code/data resume is refused.
Ablation queuing requires an actual learned research champion; inference-time
feature zeroing is not reported as contribution evidence.

NEXT: one local unattended Evidence NN development run, then inspect champion
rejections and common failure walls before adding model complexity. Proposal
reference-preprocessing reuse remains a later runtime optimization. Report:
`/data/skjutbana/evaluation_runs/physical_ai_lab_foundation_20261003_01/REPORT.md`.
Local HEAD was clean dev at bccf437; creating the requested branch was blocked by
read-only `.git`. Changes remain uncommitted; no dev/main commit was modified.

## Shared temporal batching measured, no authority change — 2026-09-28

The existing shared witness query now has a bounded batch form. It validates a
frame prefix once, reuses the existing vectorized onset arithmetic for clocked
and explicitly ordinal-only observations, and returns separate EvidenceBundles
with unchanged exact XY, provenance, support and revocation. Local contrast
sampling batches existing coordinates and reuses existing masks; retention remains
24 retained / 32 competing. No proposer, threshold, candidate/confirmation cap,
model, CURRENT emission path or live hook changed.

**All 45 events / 37,449 candidate prefixes match exactly**, including complete
witness values, state transitions, retained order and final selected coordinates.
No temporal floating tolerance was needed. Upstream regenerated producer floats
still vary slightly (score up to 1.83e-6); proposal XY/order and regional evidence
are unchanged. KOMP stays **4/6 @5/10/20/42**, D02 real **2/2 @5**, false controls
**0/4 final support**, protected shot 6 **2.450390 px**. D02:4 revokes at ordinal 15.
S01/S02/POST_FIX and all six older CURRENT-correct @42 cases survive. D01 pixels
and S01:11's complete cutoff remain unavailable. This is offline reconstruction.

Independent single-threaded measurements: KOMP full research event runtime
**6.56 → 2.58 s**, D02 **11.71 → 7.52 s**. Shared query work improves **9.43x /
7.42x** respectively; local extraction improves about 4.6x. Excluding frame I/O
and journaling, complete transition mean/p95 is **50.25/59.23 ms KOMP** and
**154.66/170.49 ms D02**. Proposals now consume **73.6% / 89.8%** of core time.
No proposal optimization is credited for incidental timing variation.

Batching shares computations, not physical identities or another image history.
The runner already appends signals incrementally and backfills only on coordinate
birth. The broad D02 path still cannot sustain its ~80 ms recorded frame spacing
on one worker; KOMP clocks and pre-trigger event/search-context ownership still
prevent a live-feasibility claim. NEXT: profile-preserving reuse of identical
reference high-pass/mask/resize preparation between the existing self-bias and
current-frame registration calls, gated on unchanged proposal XY/order and witness
results. Keep both correlations and the existing physical semantics.

Synthetic V3 is frozen: 68 donor events, 23 qualified research pairs, 45 partial,
0 unusable/unknown; extractor/small builder exist, unattended training is not ready.
No new shooting/training; spatial rules remain inconclusive and the native shutdown
SIGSEGV remains separate. Report and reproducible measurements:
`/data/skjutbana/evaluation_runs/batched_shared_temporal_20260928_01/REPORT.md`.

## Shared exact witness and qualified donor prototypes — 2026-09-28

**CURRENT remains unchanged.** `EvidenceBundle.witnesses`, the existing common
query/history, and `observation_hypotheses` now own the frozen exact-XY contract.
There is no live hook or new verifier class. Candidate/version/frame provenance,
raw local signal, receipt cutoff (or explicit ordinal-only uncertainty), support
and revocation remain attached to the exact observed coordinate. A changed point
cannot inherit its neighbor's proof. The bank remains 24 retained / 32 competing;
support does not survive later contrary measurements automatically.

All **45 development reconstructions / 37,449 candidate-prefix comparisons**
match the prior exact-witness experiment without numeric tolerance or decision
differences in the temporal contract, coordinate identities and retention.
Six regenerated proposals have tiny producer saliency/score differences
(maximum 7.63e-6 / 1.22e-6); these do not change proposal order, temporal evidence
or decisions. Whole producer dictionaries are not claimed byte-identical.
KOMP stays **4/6 @5/10/20/42**, D02 physical **2/2 @5**, controls
**0/4 final supported**. Protected KOMP:6 is 2.450390 px. D02:4 explicitly revokes
at ordinal 15. S01/S02/POST_FIX retain previous results; D01 pixels and S01:11's
complete cutoff remain unavailable. UNKNOWN is not a validated rejection.

Profiling disproves the suggestion that research I/O dominates: reference means
are 6.14 s KOMP / 11.44 s D02, principally temporal rescans and proposals.
The shared provenance wrapper costs more, not less. Existing batched onset
arithmetic matches 28,861 clocked candidate prefixes and costs 1.72 ms mean /
4.18 ms p95 per prefix batch, but this is an isolated diagnostic. Full D02
proposal generation alone costs roughly 141–147 ms per transition. No live
latency or incremental full-pipeline feasibility claim is made.

The 68 labelled physical source events are now qualified conservatively:
**23 QUALIFIED research donor pairs, 45 PARTIAL, 0 UNUSABLE, 0 UNKNOWN**.
Qualification combines recorded causal availability, local onset/persistence,
residual localization and hash-bound visual PRE/POST review. H10:10 is withheld
because clean pre-damage appearance is not established. KOMP remains PARTIAL
because clocks/cutoffs are missing. Masks are residual proxies, not mechanical
damage segmentation. Human labels are unchanged.

A small reproducible V3 builder produced 23 original pairs, 60 training-only
experimental residual composites and eight real negative pairs from ten control
events. Whole-session splitting occurs before augmentation (15/4/4 original
donors in train/validation/test). Rebuilding yields identical array-file hashes.
Additive and relative-response composition are unvalidated assumptions; no
training, model activation, physical validation or unattended V3 trainer exists.
Static appearance, new damage and final-selection targets remain separate.

NEXT: batch shared temporal queries in the existing bounded replay update, keep
its already append-only same-XY samples, require exact prefix parity, and measure
the remaining proposal bottleneck. Qualify composition realism before training. The spatial
cluster result stays inconclusive; native diagnostic SIGSEGV stays separate.
Report, hashes, tests and artifacts:
`/data/skjutbana/evaluation_runs/shared_witness_donors_20260927_01/REPORT.md`.

## Exact physical witnesses retained: bounded offline gain — 2026-09-27

**CURRENT is unchanged.** One prespecified retention intervention keeps every
currently supported exact observed XY through spatial deduplication, subject to
the same 24-coordinate / 32-competing bound. Unsupported proposals keep ordinary
3.5 px deduplication; nearby pending points cannot replace supported coordinates.
Support is recomputed on each prefix and can still be revoked. No averaging,
GT-selected point, threshold, proposal/confirmation cap or model changed.

Kompetensprov selected reconstruction improves **3/4/4/4 → 4/4/4/4 of six** at
@5/10/20/42. Leg's (1936,1535), 2.499026 px witness is retained and selected;
left plate improves 4.004992→2.081959 px and protected outside-right improves
3.944572→2.450390 px. Neck/outside-left remain UNCERTAIN. Four emitted hypotheses
remain supported through saved POST, checked retrospectively with unknown clocks.

D02 real impacts were added to the chronological experiment: **both original and
exact-witness retention select 2/2 @5/10/20/42**, errors 4.304369/2.415355 px.
That gain over CURRENT 0/2 belongs to earlier-transition search, not the retention
intervention. Four controls remain UNCERTAIN, zero final witnesses; D02:4 still
has its revocable temporary witness. This is not four validated rejections.

Paired 24-PRE-history reconstructions on 33 usable S01/S02/POST_FIX events produce
no tolerance-level regression from the retention change. Selected counts remain
S01 4/4/5/5 of 9, S02 4/5/5/6 of 10, POST_FIX 6/6/6/6 of 10; 12/29 physical events
remain UNCERTAIN. POST_FIX:4's error improves 3.454538→1.868840 px. All six available
CURRENT-correct @42 cases survive. Four older false controls have zero final
witnesses, but S02:10 has temporary support. D01 pixels remain unavailable and
S01:11 lacks a complete cutoff. This is a new last-PRE reconstruction, not the
older final-POST causal evaluation or exact live replay. Proposal XY/reference
lists match in all 45 paired events; physical validation is unchanged.

The spatial information experiment gives no general cluster rule: D02:3's
accurate retained point is isolated, while D02:4's wrong winner has five nearby
coordinates from two correlated producers. KOMP uncapped live ledgers are lost;
NMS already thins its measured pool. No isolation/edge/line/motion veto is added.

The real-source recount verifies **68 manual physical labels with extractable
PRE/POST/GT pairs** across seven explicit development sessions, 61 with recorded
causal POST cutoffs. This is donor availability, not clean-delta qualification.
Another 63 legacy static patches lack paired PRE/reliable unique event identities;
101 framepacks are projected synthetic data. None increases the 68 paired count.
No fitting or augmentation run was started. Real-Hole Synthetic V3 is PARTIAL:
source qualification, source-session splits and delta/mask provenance must precede
training. Existing EvidenceBundle/CommonFrameContext/CommonTemporalHistory and
exact-observation helpers are the reuse points; no new central class was added.

Exact-witness retention is justified for a bounded diagnostic/SHADOW adaptation,
not CURRENT promotion. The full chronological prototype remains slow (~5.96 s
KOMP, ~11.28 s D02 per event); only retention itself is cheap (~0.066 ms for 32).
NEXT: preserve these exact-XY witness identities and revocation in the existing
shared offline evidence query, with strict frame/coordinate-version provenance;
qualify real-hole donors separately before any V3 synthesis. No new shooting.
Report, measurements, source inventory/design, hashes and tests:
`/data/skjutbana/evaluation_runs/exact_witness_20260927_01/REPORT.md`.

## Chronological PRE search: measured offline gain, no promotion — 2026-09-27

**CURRENT is unchanged at 1/6. One frozen chronological reconstruction selects
3/6 @5 and 4/6 @10/@20/@42**, emitting four hypotheses and withholding neck/outside-left
as UNCERTAIN. It preserves protected shot 6 (3.944572 px versus CURRENT 4.558086).
Recovered selected errors for leg/left plate/right plate are 6.436268/4.004992/
4.884709 px. These are DEVELOPMENT offline results, not exact live replay.

The unchanged eight-proposal V2.25.1 path processes every saved PRE transition
against the preceding three observations. A 24-coordinate temporal bank reuses
the existing 3.5 px deduper without blending XY; pending observations expire after
three further frames, while supported coordinates can survive to the final PRE.
The frozen causal-support ordering selects only at that final PRE cutoff. No POST,
GT, target score, cap increase or confirmation-cap change chooses a winner.
KOMP has unknown frame timestamps: its support is ordinal-only. D02 uses recorded
receipt/sequence provenance and the existing gap guard. No clock is fabricated.

Four real shots have automatically discovered near-hole support. All four selected
witnesses remain supported through all 62 saved POSTs, checked only retrospectively.
Raw spatial oracle is 5/5/6/6 at @5/10/20/42, but includes chance nearby proposals
before damage; it is not physical selection. Neck's nearest generated coordinate
is 11.716 px away and unsupported; outside-left has a 3.335 px proposal but no
supported near-hole step. Coverage remains incomplete.

All four D02 false controls are UNCERTAIN at final cutoff (zero final supported
witnesses). However, D02:4 temporarily passes the same support test at PRE ordinals
13–14 and reverts at 15. It must not be accepted early or described as proof of
NO_PHYSICAL_HIT. D02:4/5 remain one shared right-edge action with unknown cough/knock
attribution. The prespecified any-negative-witness gate blocks automatic promotion.

The implementation target is **multiple mechanisms: reference timing plus exact
coordinate retention/evidence coverage**. Leg's observed (1936,1535), 2.499 px from
GT, is spatially deduplicated at ordinal 31 despite support. A postmortem of ALL
ever-supported coordinates shows this dropped point stays supported at final
cutoff (9.479 versus the selected point's 8.634). This is a concrete retention
opportunity, not a measured alternate selector gain. The first leg witness instead
becomes ambiguous at ordinal 49; do not bypass that ambiguity to claim success.

The prototype is bounded but slow: mean 134 ms/transition and 6.31 s/event on KOMP,
252 ms/transition and 11.86 s/event on D02 (includes research I/O/journaling).
Maximum retained/transient coordinates 24/32; observed peak process RSS 218 MiB.
No live/shadow hook is enabled. NEXT: one offline test of retaining a supported
exact observed witness through spatial representative replacement, under the same
24-slot bound and D02 controls; no tuning, new shooting or broader search.

Runtime shared diagnostic-map copying explains stale early blackhat artifacts;
a camera-free reproduction confirms new receipts can save an unchanged old map.
Worker detection starts with a separate empty debug dictionary. Missing map
producer identity is an instrumentation limitation, not evidence that detection
used old image pixels. This experiment uses raw frames, not those change maps.
Report/hashes/funnels/tests: `/data/skjutbana/evaluation_runs/chronological_pre_20260927_01/REPORT.md`.

## Kompetensprov selection diagnosis: PRE precedes software, not damage — 2026-09-27

**CURRENT remains 1/6 at @5/@10/@20/@42. No cap, selector, threshold or live
authority changed.** The recovered six-shot DEVELOPMENT run supports a bounded
reconstruction, not exact live replay. Every selected PRE snapshot is pixel-identical
to saved PRE-history ordinal 45. Reviewed new damage is already visible before
that snapshot on all six shots (observed transitions around ordinals 26/28/39/26/28/21).
These are saved ordinals, not camera sequences or times. Frozen local-step amplitude
criteria accept GT neighborhoods 3/4/6; 1/2/5 remain ambiguous. GT probes diagnose
the failure and never enter proposal generation or selection.

Reusing V2.25.1 on pixel-matched proposal frames, with explicitly reconstructed
last-three-PRE references, cap 8/16/32/64 gives proposal oracle @42 of 2/2/3/3
out of six; @5 stays 1/6. Conditional existing confirmation/novelty selection stays
1/6 for every cap. Missing original history, hybrid/bank/cleanup and confirmation
frame association prevent claims about exact live counterfactual ranks. Cap 64
is offline-only: the production setting clamps to 32. Raising retention alone
does not recover correct selections. Shot 3's recorded 16.998 px proposal already
survived the eight-proposal pool; its full live final rank is still unavailable.

An existing broader/global extractor reconstructs oracle @5/10/20/42 = 1/1/3/5,
but a single local+global union ordered by existing source-independent V2.25.2
physical quality selects 0/6 and loses protected shot 6. This is a negative
diagnostic, not a proposed policy. The global mask reconstructed from saved setup
is 80.58% versus the logged 79.6%; global results are not exact live FULL replay.
Both outside shots lie inside the actual margin-expanded local search mask;
outside-right success therefore did not require global rescue. Local acceptance
does preclude the fallback comparison, but joint selection did not fix it here.

Only shot 6 has a reconstructed candidate with a unique PRE step that also
persists through every saved POST. Shots 3/4 have clear GT-local steps but no
corresponding candidate-local step. A @20/@42 oracle can miss the small causal
evidence footprint. Four distant PRE-only step witnesses revert in POST, which
also cautions against early onset-only acceptance. POST analysis is retrospective:
the lost timestamps prohibit a decision-time availability claim.

NEXT is ONE offline, GT-blind test of the existing proposer on earlier saved
PRE-history transitions, before the changed surface becomes the reference.
Keep existing physical criteria fixed, test D02 negatives, and stop if false
witnesses are equally supported or selected XY does not improve. No new shooting,
ranker sweep or live promotion is justified. The native termination crash remains
a separate open bug. Original 937-file recovery inventory, six labels, settings,
game/assets/menu and physical-traces symlink are preserved; no S03 access.
Artifacts, exact assumptions, source/input hashes, per-stage tables and images:
`/data/skjutbana/evaluation_runs/kompetensprov_selection_20260927_01/REPORT.md`.

## Kompetensprov six-shot capture recovered in part — 2026-09-27

**Preserve this run; no replacement shooting is requested. CURRENT selected
1/6 at each of @5/@10/@20/@42 camera px.** The completed run
`kompetensprov_capture_20260926_215855` binds exactly to
`session_20260926_215856_KOMPETENSPROV_AK_906234cc`. Six manual camera labels and
all original files remain unchanged. Each event retains one PRE snapshot,
50 PRE-history frames and 62 POST frames; 245 working evidence maps also survive.
Exact emitted camera XY is recovered from the recorded game HitEvent JSON log.
Errors in operator order (neck, leg, left plate, right plate, outside left,
outside right) are 160.042, 56.514, 204.203, 159.069, 167.065, 4.558 px.
Only event 6 supports downstream MISS classification credit. All six used the
registered region lane with `rescue=0`; successful global rescue was not tested.

The kernel/core journal identifies the capture PID 919927 crashing with SIGSEGV
at 22:02:18 CEST, after all six events. Trace JSON was written only at Python
exit; a native crash bypassed that finalization. The truncated core lacks a
usable Python/native caller stack, so the underlying native fault remains
unresolved. Missing candidate ledgers, exact frame timestamps/sequences,
runtime geometry and writer coverage counters cannot be fabricated from NPY
indices or file mtimes. Recovery is PARTIAL, not a reconstructed producer trace.
Event 3 has a logged pre-confirmation proposal at 16.998 px; its final rank and
the complete candidate oracle remain unavailable. Region benefit versus global
selection is unmeasured; outside-left emission moved inside the image AABB but
still scored MISS, while outside-right was physically accurate.

The existing bounded trace writer now checkpoints terminal events when their
POST window closes and queued arrays settle, before app exit. Synthetic six-event
SIGSEGV regression: old code leaves zero trace files; fixed code preserves six
complete traces. Explicit normal shutdown, visible metadata errors, launcher
exit status and capture-only fault stacks supplement this. No detector authority,
ranker, game semantics, settings, labels or symlinks changed. The native crash
itself is not claimed fixed. `physical_test check` now inventories surviving
artifacts when metadata is missing without declaring the capture healthy.

Recovery report, read-only reproduction script, hashes, measurements and tests:
`/data/skjutbana/evaluation_runs/kompetensprov_recovery_20260927_01/REPORT.md`.
NEXT: resolve the native crash in a camera-free reproduction of diagnostic
termination before considering another capture. Diagnostic mode is intentionally
silent/static; ordinary Kompetensprov competition retains commands/audio.

## Kompetensprov AK direct physical contract and diagnostic ready — 2026-09-26

**Ready for a short DEVELOPMENT diagnostic, not proved physically reliable.**
The intentional Kompetensprov assets/menu are preserved. The game already supplied
one full-figure HitRegion to existing frozen V2.24/V2.25 search. It now uses the
stable API with mask identity/frozen image rectangle, classifies the final physical
point exactly, and records original camera XY/shot_id. Game-local TARGET_ASSIST,
virtual vertical displacement and outside-mask bullet-radius expansion no longer
turn an emitted miss into a game hit. Numeric zone scores are unchanged. Frozen
shot geometry is reused; no new GameObject/mapper/detector subsystem is needed.

The explicitly requested D02 pre-retention audit is complete: **3,446 recorded
coordinates, one supported onset**, the same event-3 track at 2.104643 px/rank 76.
Event 1 gains no supported witness; all four false events also have none. All
553 previous final-track onset records match exactly. Increasing retention of
this pool does not solve event 1 under the frozen method. Stop this line without
fitting, new coordinates or a wider threshold search. CURRENT remains 0/2 physical
selection and 0/4 negative rejection on D02; no new selector was promoted.

D02 displayed another target, so Kompetensprov selection benefit is unmeasured.
A fixed default-game geometry diagnostic excludes both real D02 candidates as
well as its wrong winners; imposing it cannot establish a physical improvement.
Existing global FULL rescue remains available, but it is conditional on the local
path not already accepting. The fresh diagnostic must measure actual inside hits,
boundary zones, outside misses and false attraction to the figure.

The existing process-only launcher now supports a fresh KOMPETENSPROV_AK binding:

```bash
KOMPETENSPROV_RUN="/data/skjutbana/evaluation_runs/kompetensprov_capture_$(date +%Y%m%d_%H%M%S)"
python3 -m automation.physical_collection launch-kompetensprov --output-dir "$KOMPETENSPROV_RUN"
```

Select Kompetensprov AK, position the figure in setup, then ENTER. This opt-in
mode is silent/static, suppresses global overlays and has no automatic scene
transition at 45 s; ENTER ends it. Wait five seconds before the first shot and
after the last, and at least six seconds between six independently labeled shots:
two clear inside, two near an internal zone boundary, two outside the silhouette
on the observed board. Do not seed truth from AUTO. Close normally; check/label
using the exact binding. No physical session was run during implementation.

Capture reuses bounded 4 s PRE/5 s POST, caps 240/300, maximum 16 runtime events.
The trace now copies matching PANG-time game/camera regions from the existing
registry instead of depending on an absent scanner field. Missing/stale context
stays null. CURRENT engine authority/settings/models remain unchanged. Normal
competition retains its 45-second clock; this diagnostic is not a competition.
Report, complete operator procedure, source/input hashes and passing checks:
`/data/skjutbana/evaluation_runs/kompetensprov_physical_20260926_01/REPORT.md`.
S03/settings/trace symlink untouched; no stage, commit, push or merge.

## Completed D02 physical capture analyzed — 2026-09-26

**CURRENT selected 0/2 physical hits at @5/@10/@20/@42, rejected 0/4
NO_PHYSICAL_SHOT events, and got 0/6 events correct.** Physical errors are
409.053 and 391.140 camera px. This is DEVELOPMENT evidence, not validation.
Explicit run: `tonight_D02/capture_20260926_162528`, bound to
`/data/skjutbana/physical_traces/session_20260926_162528_D02_4e1d6abd`.
Human-corrected truth is impacts 1 (right grid) and 3 (left white), sound control
2, the same right-edge cough/knock action producing 4/5, and left-edge control 6.
Attribution of cough versus knock between 4/5 remains unknown. Preserve the
protocol deviation: four false runtime events are three independent actions.

Both real damage appearances precede the audio peak by about 1.5 s and are already
present in old PRE at about -0.38 s. This is receipt-time evidence, not exposure
timing or a fixed offset. Event 3's 2.105 px candidate survives every stage but
PRE-based novelty reduces its score tenfold; after confirmation it ranks 76.
Removing that penalty alone would still lose to the winner. Event 1 loses a
9.670 px proposal at the legacy cap and retains an 11.867 px representative,
rank 33. That @20 coordinate misses the small causal damage signal: none of its
89 final tracks has supported onset, although the separate human-GT probe does.
Only event 3's accurate coordinate has supported onset among 553 final tracks.
All four false events pass explicit local confirmation and two-hit fallback
readiness; lack of onset is UNCERTAIN, not validated NO_PHYSICAL_HIT.

Extended capture succeeded: every event saved all 50 available PRE-history frames
and 62–63 POST frames, with no recorded sequence gaps, cap or writer losses.
Only 5–13 POST frames precede selection. The last 24 PRE frames already bracket
both onsets; longer PRE creates no additional supported witness here. Events
4/5 share 93 identical camera frames. Original event/geometry notes remain blank;
physical setup/scene invariance and complete worker delivery remain unverified.
All six CURRENT decisions reproduce; scalar/batch causal checks match 555 probes
exactly (553 original tracks plus two explicitly nonselectable GT diagnostics).

Report, immutable input/source hashes, complete funnels and evidence:
`/data/skjutbana/evaluation_runs/D02_forensics_20260926_01/REPORT.md`.
Next, separately scoped: audit the frozen causal method on the already recorded
pre-retention coordinates to locate any useful witness lost by quotas/novelty.
No new coordinates, fitting, live promotion or physical capture is authorized by
this documentation. CURRENT/settings/models remain unchanged; source traces,
trace symlink and S03 untouched. No staging, commit, push or merge.

## D02 capture infrastructure ready, no physical capture — 2026-09-26

The existing process-only capture launcher now supports the accepted D02 plan via
`python3 -m automation.physical_collection launch-d02 --plan ... --output-dir ...`.
It allocates a fresh explicit DEVELOPMENT binding/root, copies the unchanged plan
and operator notes, checks plan/settings identity, and reuses the CAN launcher
runner/startup guard. Saved AI settings and the physical_traces symlink are not
rewritten. CAN_OBJECT retains its existing foundation gate and behavior.

D02 requests 4 seconds PRE (maximum 240 native-history frames plus the original
PRE snapshot) and 5 seconds POST (maximum 300 frames), capped at 16 captured
events. Capture continues after terminal event removal without extending the
decision/selector ledger. The existing history and bounded writer queue are
reused. Coverage metadata distinguishes requested, available, attempted and saved
frames, missing boundaries/identities, sequence gaps, cap losses and writer losses.
Default captures retain the legacy 24/64 limits. No continuity or exposure-time
guarantee is invented. Camera/worker provenance limitations remain documented.

CURRENT authority, candidate generation, ranking and thresholds are unchanged.
This is capture infrastructure, not an accuracy improvement or physical validation.
Verification: 103 camera-free unit tests and 84 V2.22.3–6 runtime assertions pass;
affected Python compiles and git diff --check passes. Tests cover byte-identical
settings, symlink preservation, unique/claimed roots, CAN compatibility, bounded
native frame retention, post-terminal capture, missing coverage and frozen outcome.
The six-event package remains unbound/uncaptured here. Jimmy's exact launch and
preservation procedure is in PHYSICAL_CAPTURE_RUNBOOK.md. No S03, saved settings,
trace symlink, staging, commit, push or merge was touched by this work.

## Candidate delivery / scheduling checkpoint — 2026-09-26

**CURRENT unchanged; live feasibility remains unproved. No runtime prototype or
hook was added.** The timing audit covers 40 development event rows and 3,943
eligible coordinates, including six cache-only D01 events and incomplete S01:11.
Thirty-three events have the prior causal inputs and measured processing costs.

Observation is much earlier than usable software evidence: across 3,356 raw-data
coordinates, median first image observation is event+43 ms, while the median
exact-coordinate availability-by witness is +509 ms. Actual first delivery and
camera grayscale pickup remain unknown. S01/S02 have native association clocks;
POST_FIX's cached association clocks were generated during replay and are rejected
as delivery evidence. Original scanner snapshots supply availability-by bounds.
Tracking introduces 116 final coordinate revisions across 29 events; earlier
track timestamps cannot be reused as delivery times for those exact new XYs.

One serialized simulation moves patch work earlier, charges all 3,485 observed
coordinate versions, and retains the full unchanged causal final inference.
It uses prior measured costs, estimated per-patch shares, optimistic camera
delivery at receipt, and explicit detector/confirmation reservations. Once exact
coordinate availability is included, conditional deadline success is **1/33
batch → 2/33 scheduled**, both in S01. The prior 7/33 receipt-only result is
preserved; it assumed the complete candidate pool was already available.
Median slack changes **−77.08→−43.69 ms**; worst overrun **126.89→66.42 ms**.
Total modeled CPU increases 111.23→112.50 ms/event, including frame maintenance
and superseded coordinates. Mean latency after the last required input is
45.27 ms. This does not establish that every possible exact incremental onset
implementation is infeasible; it rejects promotion from this bounded model.

Primary live-timing classification is PROVENANCE_INSUFFICIENT for all events.
Within the conditional model, 29 misses wait on late exact-coordinate witnesses,
two on processing, two fit; seven cannot be simulated. Those are scenario
attributions, not proven historical causes. Of 23 nearest useful @42 coordinates,
22 are witnessed at least 74.7 ms before cutoff; S02:12 has only a 1.21 ms witness
margin. No ground truth changes scheduling or priority.

One frozen replay again matches all **36 events / 3,398 candidates exactly** and
preserves **5/5/6/6→11/11/11/11 of 29**, 12 causal proposals / 17 UNCERTAIN,
the same six gains, protected S01:3 loss, wrong S02:5 and four uncertain negatives.
84 tests, 39 CURRENT/readiness replays, compilation and diff checks pass.
Timelines, per-event bounds, CPU model, classifications, sources and limitations:
`/data/skjutbana/evaluation_runs/candidate_timing_20260925_01/REPORT.md`.

Next, separately scoped: instrument an existing-data runtime replay with aligned
frame pickup, producer finish/consumption, exact XY revision, confirmation and
selector clocks plus worker occupancy. No shooting is needed for that first
timing measurement. Historical missing delivery clocks cannot be recovered by
offsets or observation timestamps. No S03 access, settings/trace mutation,
staging, commit, push, merge or physical capture occurred. Stop this pass here.

## Causal PRE runtime feasibility checkpoint — 2026-09-25

**CURRENT remains authority; the optimized causal method still misses the live
budget.** The frozen reference reproduces all 36 available events (33 development
plus three historical Can) and 3,398 candidate records. Batched local reductions
and a bounded append-only grayscale history match every evidence field, PRE/onset
identity, ordering and decision exactly, with zero numeric tolerance. No fitting,
threshold change, new candidate or additional selector was introduced.

Reference inference remeasures at mean 299 / median 316 / p95 466 / worst 495 ms;
220 ms is candidate-loop onset search. Optimized inference is 41.6 / 41.3 / 63.7 /
65.3 ms. **Complete post-event query**, including patches and original diagnostic
components, is 79.2 / 77.0 / 119.3 / 128.4 ms. Only 7/33 events fit recorded slack,
versus 1/33 for reference inference alone. Continuous grayscale ownership costs
1.28 / 1.06 / 2.67 / 3.76 ms per frame; sensor delivery and concurrent live load
remain unmeasured. Work still scales with frames × candidates. Do not call this
live-feasible or claim that precomputing arbitrary change maps solved latency.

The companion `CommonTemporalHistory` reuses the common frame-context boundary
and existing camera-local sampler; the camera owner's grayscale is the minimum
reusable state. It is offline/replay only, bounded to 48 frames / 512 MiB, with
receipt/sequence provenance, immutable owned pixels and explicit unavailable
history. No live hook, new BoardState or detector authority exists. A separate
proved HitScanner performance bug converted the newest frame twice; reusing the
first conversion with an isolated copy preserves pixels and buffer ownership.

The fixed replay remains **5/5/6/6 → 11/11/11/11 of 29**, with only 12 proposed
physical emissions and 17 UNCERTAIN. All four negatives remain UNCERTAIN. Six
gains, protected S01:3 regression and wrong S02:5 tail remain unchanged. No live
promotion; infrastructure is suitable only for a future measured SHADOW study.
142 unit tests, 84 runtime checks and all 39 frozen CURRENT checks pass.
Report/profiles/equivalence/source hashes:
`/data/skjutbana/evaluation_runs/causal_pre_runtime_20260925_01/REPORT.md`.

Next engineering step, only in a separate pass: use existing candidate-observation
delivery records to establish when coordinates become available and whether
same-coordinate evidence can be updated before the final decision. This pass
stops at the measured bottleneck. No physical capture, S03 access, settings/trace
mutation, staging, commit, push or merge occurred. Prior negative results remain.

## Causal PRE / local onset, offline checkpoint — 2026-09-25

**Keep CURRENT physical selection unchanged.** One fixed camera-local onset/PRE
primitive improves some development evidence but fails promotion. The old Can
least-squares experiment reproduces all three exact proposals/brackets; its
search was frozen OBJECT context, not full-camera nomination. The new same-XY
primitive uses no object/GT input and finds two of those onsets, leaving Can:1
ambiguous. Receipt timestamps still do not establish sensor exposure or ADC time.

On S01/S02/POST_FIX's 29 measurable impacts, nearest eligible coordinates have
11 clear onsets, 14 ambiguous, two insufficient and two unsupported. All 11 clear
cases have contaminated old snapshots; eight improve over the prior selector's
earlier median reference. Six previously losing correct coordinates become
winners. One fixed selector gives **5/5/6/6 → 11/11/11/11 out of 29** at
@5/@10/@20/@42 camera px, but withholds 17 impacts and loses protected S01:3.
The four known negatives become UNCERTAIN, not validated NO_PHYSICAL_HIT.
Conditional P95 falls 463.951→232.160 px with reduced output coverage; S02:5
remains a wrong proposal. No live/deployed SHADOW selector qualifies.

Original D01 pixels remain unavailable and were not opened; its six results
cannot be remeasured. Full CURRENT remains **5/6/7/7 out of 35**; no challenger
35-event score is invented. S01:11 remains incomplete. All 39 cached CURRENT
selections, 56 original physical-feature witnesses and three historic Can result
dictionaries reproduce. New evidence inference averages 292 ms after patch
extraction; only 1/33 events has that much recorded frame-to-decision slack.
Live delivery/latency remains unproved. The previous selector negative result
and canonical SHADOW model status/hashes are preserved.

Separate proven telemetry fix: the installed camera fast-update wrapper omitted
`first_main_pickup_monotonic`. A two-line fix preserves the existing timestamp,
frame/cursor and detector behavior; its regression fails before and passes after.
No new demonstrated PRE/frame-association defect explains historical contamination.
133 unittest cases plus 60 runtime checks pass; source compilation/diff checks
pass. Report, exact provenance, every candidate/event and limitations:
`/data/skjutbana/evaluation_runs/causal_pre_onset_20260925_01/REPORT.md`.

Stop this hypothesis without tuning the protected failures. Future authorized
work needs immutable PRE/onset/POST with delivery/acquisition provenance and the
six-event impact/sound-only/no-damage-motion diagnostic. No physical capture,
D02/Can launch, S03 access, settings/trace mutation, commit/push/merge occurred.

## General physical selection, camera-space-only — 2026-09-25

**CURRENT unchanged; no promotion candidate.** The focused offline pass returns
to the 100% end-to-end physical-coordinate goal (95% minimum), independently of
the unresolved downstream calibration findings below. No calibration, gameplay,
candidate generation, new training, physical capture or S03 access occurred.

The original D01/S01/S02/POST_FIX hash-verified caches reproduce all **39 complete
CURRENT decisions**, including the current working-tree BASE selector and
readiness. There are 35 measured impacts, four known no-physical events and one
additional S01 impact with incomplete terminal persistence, not a measured miss.
Counts below are @5/@10/@20/@42 full camera pixels:

| Session | Physical measured | CURRENT selected | Causal oracle | Eligible oracle | Ranking losses @42 |
|---|---:|---|---|---|---:|
| D01 | 6 | 0/1/1/1 | 2/4/5/5 | 1/3/5/5 | 4 |
| S01 | 9 | 2/2/3/3 | 6/6/7/9 | 6/6/7/9 | 6 |
| S02 | 10 | 1/1/1/1 | 3/3/3/5 | 3/3/3/5 | 4 |
| POST_FIX | 10 | 2/2/2/2 | 7/7/9/9 | 6/6/9/9 | 7 |
| Pooled | 35 | 5/6/7/7 | 18/20/24/28 | 16/18/24/28 | 21 |

All 21 nearest useful losing tracks tie on onset distance and lose on raw
`best_score`. Seven events lack an eligible @42 coordinate. CURRENT accepts all
four known negatives and emits on all 35 measured impacts. Mean/median/P95 error
is 197.554/183.203/464.701 px, with 25 errors >100 px.

The strongest earlier frozen common-logistic control reproduces **12/35 at all
four radii**, with D01 1/6, S01 5/9, S02 3/10, POST_FIX 3/10. It still regresses
D01:2, S01:3 and POST_FIX:4 at @20/@42, accepts all negatives, and worsens pooled
P95 to 681.164 px. The existing four-session PAIR_CLEAN control repeats 10/35 @42
and its known 1,047 px error. Neither is newly fitted or independently validated.

Exactly three new fixed variants were tested on unchanged coordinates: same-scale
local-change/localization/temporal conjunction; soft PRE variability context;
and an uncalibrated distinct-competitor abstention rule. They select 9/35, 4/35,
and 0/35 @42 respectively. The first loses four protected cases and all D01
successes; the last returns UNCERTAIN on all 35 impacts and all four negatives.
No correct NO_PHYSICAL_HIT decision or validated no-hit threshold is established.
No real live implementation bug was found or fixed. The search stopped here.

Two pure offline helpers extend the existing Common Verifier; no central class
or live policy was added. One event ledger joins proposals, tracking, local
proof, eligibility, exact rank and causal evidence. Camera timestamps establish
image-time availability, not verifier delivery or live latency. Cached scoring
and explanations for the best existing control average 0.673 ms (P95 0.840 ms);
image extraction/live cost remains unmeasured. Original overwritten D01 paths
were not read. S01:11 and absent surface/repair/projected-edge context remain
explicitly unavailable. Seven relevant suites pass 104 unittest cases.

Reproduction, all event/session/rank/error comparisons, model hashes, tests and
integrity: `/data/skjutbana/evaluation_runs/physical_selection_20260925_001/REPORT.md`
and its `final/` package. Next useful evidence is the six-event camera-space
onset/no-impact diagnostic described there, only in a future authorized pass.
No D02/Can capture, settings/physical-trace change, commit, merge or push occurred.

## Calibration residual decision — 2026-09-24, matched setup

**The remaining blocker is model fit, not window placement.** The newer physical
run `geometry_retry2_20260924_212534` supersedes the placement-isolation request
below: setup comparison and stability both MATCH, measurement is valid, and the
client origin is (2135,95). X11 top decoration is measured at 37 px; the bounded
creation correction restored the requested client pixels. Status remains
**CALIBRATION_FIT_POOR**, never physical PASS.

- Offline analysis used only that run's hash-verified report and five saved
  frames. All 24 marker centers reproduce with the existing detector. New tool:
  `automation/calibration_residual_research.py`; results, sorted residual tables,
  vector fields, pixel montage, model holdouts and provenance are under
  `/data/skjutbana/evaluation_runs/calibration_residuals_20260924_01/`.
- **Structural limitation established for these observations:** a homography
  maps a straight rendered row to a straight camera line. The bottom row
  (IDs 3,6,17,7,2, left to right) requires a minimum enclosing line half-width of
  **4.724 camera px**. Therefore no homography can fit all its observed centers
  within 3 px, independently of optimizer/RANSAC settings. In the five fresh
  frames the bound remains **4.501–4.895 px** after standard subpixel refinement
  and projective diagonal-intersection centers. This proves inadequacy for the
  recorded correspondences, not a unique physical cause.
- The five severe residuals are exactly the rightmost layout column u=0.95:
  IDs 1,10,19,11,2, top to bottom. Mean error there is 15.449 px; mean observed
  minus predicted vector is (-13.861,-4.270) camera px. Other columns average
  1.16–2.53 px. The field is structured and repeatable, with bottom-row curvature;
  random corner jitter is insufficient (five-frame mean/max deviation from each
  marker's own mean is 0.212/0.583 px). Layout fractions are not surveyed Board XY.
- Correspondence IDs, rendered integer-blit centers, winding, convexity and
  orientation are consistent. Mean-corner vs diagonal-center displacement is
  at most 1.190 px; refinement plus diagonal center changes at most 1.309 px.
  Neither explains 13–18 px right-edge errors. Right marker edges are weaker,
  but no marker exclusion/edge blacklist or extraction change is justified.
- Fixed diagnostic fits on the stored 24 points, all errors in CAMERA pixels:

  | Model | Mean | Median | Max | Within 1/2/3 px | Leave-one-marker-out max |
  |---|---:|---:|---:|---|---:|
  | Saved CURRENT homography | 4.845 | 2.015 | 18.247 | 3/12/16 | — |
  | All-point camera→client LS, inverted | 3.592 | 3.554 | 7.632 | 2/4/7 | 10.922 |
  | All-point client→camera LS | 3.520 | 3.474 | 8.436 | 1/3/10 | 11.487 |
  | MAGSAC, existing 3-client-px threshold | 4.280 | 3.216 | 13.154 | 3/10/11 | 13.966 |
  | One quadratic residual diagnostic | 2.898 | 2.922 | 4.440 | 0/5/14 | 7.973 |

  None satisfies the 3-camera-pixel requirement. Spatial column holdouts also
  fail; the quadratic has no validated inverse and is not a runtime transform.
  Every homography retains a true mathematical inverse (~1e-12 client px).
  No diagnostic model was installed and no calibration was rewritten.
- **Separate inter-capture change:** fresh centers average (-8.560,-0.950) camera
  px from the saved calibration observations despite matching software setup.
  Keeping the saved model fixed gives fresh mean/max 11.972/26.974 px (0/120
  within 3). No candidate fixed model transfers within 3 px. Refitting only fresh
  frame 1 and testing frames 2–5 still gives maxima 7.679/8.337/12.478/4.494 px
  for the four diagnostics. No alignment offset was silently removed. The source
  of this between-capture shift cannot be determined from setup metadata alone.
- Existing code/history provide ArUco homography, camera orientation, HitInput,
  AnalysisGeometry/WorkingSpaceMap, viewport/crop and appearance references, but
  no intrinsic lens calibration or projector optical correction to reuse.
  Camera/projector distortion, surface nonplanarity and systematic detection
  bias cannot be separated by one projected layout on an unsurveyed surface.
  Pure global projective keystone alone cannot explain the noncollinear row.
- **Next, one no-shoot discrimination test when convenient:** substitute a rigid
  flat matte surface spanning the marker layout, keeping camera/projector/window
  fixed; retain the calibration and capture with the existing geometry tool.
  Compare row curvature, not PASS against the old fit. The runbook specifies the
  procedure and its limits. No immediate operator action or new shooting needed.
- This pass adds offline measurement and tests only. Runtime calibration,
  OBJECT/global detector, PRE, gameplay, settings and all existing artifacts
  remain unchanged. Physical calibration is still unverified at the required
  tolerance; exact physical accuracy has not improved by this analysis.
- Validation: 53 unittest cases across residual measurement, foundation,
  coordinate roundtrips, crop/demo mapping and trace safety, plus 13 V2.24 mapping
  checks passed. New Python files compile and `git diff --check` passes. These
  software checks do not constitute physical validation.

## Latest physical geometry failure — 2026-09-24 evening

The actual no-shoot run `no_shoot_20260924_184227/geometry` **FAILed**. This
supersedes the earlier statement that no foundation hardware run was available.
No new shooting, OBJECT ranking, PRE or global detector work occurred here.

- **Proven setup mismatch:** fresh calibration recorded SDL position (2135,95),
  diagnostic runtime (2135,132), stable throughout five frames. Passing the saved
  post-map position directly as a new `SDL_VIDEO_WINDOW_POS` creation request did
  not restore the same client placement. The normal app's existing automation
  sets an already-created SDL window; creation and mapped readback are distinct.
  Desktop coordinates remain setup provenance, not an added camera transform.
- Propagating the recorded (0,+37) through the existing inverse predicts +47.39
  camera Y at marker 16 (observed +47.21), and +37.85 at marker 17 (+37.13).
  Across 120 observations, descriptive residual mean falls 41.75 -> 5.16 camera
  px; max 53.71 -> 18.26. This is an explanation, NOT an installed mapping fix.
  Right-edge residuals remain, matching errors already present in the fresh fit.
- **Fit is not acceptable for the 3-camera-pixel foundation requirement.** The
  stored RANSAC fit has 17/24 inliers and mean 3.316 CLIENT px. In camera units,
  all-marker mean/max are 4.845/18.247 px, with only 16/24 within 3 px. The legacy
  calibration save ceiling is mean 25 CLIENT px; saving never certified a
  3 CAMERA px physical bound. Forward/inverse roundtrip is excellent (~0.00014
  client px). The earlier independent-inverse defect is corrected and unrelated
  to this new setup mismatch.
- RANSAC excludes the right edge and some bottom markers (IDs 1,2,3,7,10,11,19).
  A single diagnostic all-point least-squares fit still has max 7.63 camera px
  on the stored points and 8.19 on the new frame. No alternative fit was adopted.
  Projective diagonal-center vs corner-average displacement is at most 0.826
  camera px on the captured frame: it cannot explain the large right-edge error.
  Warped/nonplanar surface, camera/projector distortion and detection quality
  remain hypotheses; these images do not identify one uniquely.
- Diagnostic placement now waits for mapped readback and permits at most ONE
  recreated window using the measured creation-request/readback discrepancy.
  It retains env-before-set_mode and never reinstates Window.position assignment.
  The final client/viewport/display/orientation must match calibration provenance
  before camera startup. No hardcoded -37, camera offset, snapping or margin.
  Native X11 client origin and actual decoration extents are recorded when the
  installed read-only xwininfo/xprop tools are available. Historical reports lack
  extents, so the exact 37-pixel decoration thickness remains unmeasured there.
- Report classification now separates SETUP_MISMATCH, CALIBRATION_FIT_POOR,
  PHYSICAL_GEOMETRY_FAIL and PASS, in that priority. Every report retains fit
  quality even when setup mismatch is primary. A poor fit may be measured at a
  matching setup to diagnose residuals but cannot produce physical PASS.
  New calibration metadata records explicit client units, RANSAC inlier IDs and
  foundation fit quality; fitting and saved matrices are otherwise unchanged.
- Both operator fixes are preserved: no main-loop VideoCapture capability probe,
  and no diagnostic SDL Window.position setter. Regression tests protect them.
- One further NO-SHOOT geometry measurement is needed when convenient; none was
  executed during this pass. Use the single command at the top of the runbook;
  retain the current calibration for this placement-isolation test. No request
  for more shooting, no physical PASS and no detector accuracy improvement.
- Analysis/provenance: `/data/skjutbana/evaluation_runs/geometry_setup_20260924_01/`.
  Existing reports/settings/traces are untouched. Intentional gameplay changes
  remain intact. Eleven relevant suites passed (163 unittest cases + 35 checks).

## Foundation checkpoint — 2026-09-24 (no new physical shots)

**Another Can shooting test is not ready.** OBJECT and global ranking are unchanged.
The preserved September 15 outcome remains gold / beans / mini for human gold /
miss / duck; even shot 1's correct object award does not validate its physical XY.

- The complete mapping uses game-local coordinates + viewport origin -> Pygame
  client pixels -> existing inverse homography -> full oriented camera pixels ->
  AnalysisGeometry/WorkingSpaceMap crop. The reverse subtracts the viewport once.
  Can draws into that same viewport; content_rect/ingame offsets are not an extra
  transform on this game. The existing full-camera/crop correction remains intact.
- **Actual calibration bug fixed for NEW calibrations:** reverse RANSAC was fitted
  independently and was not the inverse of the forward homography. New fits use
  one forward matrix and its mathematical inverse. Marker correspondences now
  use the pixel centers of the actual integer marker blits. Saved calibration and
  both settings files were NOT rewritten or silently corrected on load.
- The saved August 29 calibration numerically reproduces the captured mapping,
  but has up to 3.881 client pixels of center round-trip error. Replacing only
  its inverse would shift these object centers by -2.20..+5.46 camera pixels in X
  and -2.90..+1.27 in Y: insufficient to explain the physical projection mismatch.
  Manual visible outline measurements across seven targets give median observed
  minus predicted center (+8.25,+14.88) camera pixels. Vertical errors range
  +11.64..+17.17. Edge uncertainty is about 3 camera pixels; small shapes, blur and
  intentional shape insets limit size/scale conclusions. No offset was installed.
- A title bar is visible in the camera capture. Calibration markers and game
  rendering both use CLIENT coordinates, so decoration is already implicit in a
  calibration made at that physical window pose. Moving the window/projector or
  changing client/display geometry invalidates the old mapping. Capture-time
  window pose is missing, so stale setup versus other physical mapping error
  remains unresolved. Desktop position is provenance, never physical XY truth.
- Audio public timestamps remain processing wall time minus the tail of a
  256-sample/16 kHz (16 ms) chunk. ffmpeg/PulseAudio/ALSA/pipe backlog is unknown.
  A real reader defect discarded partial pipe reads; bounded accumulation now
  preserves all bytes, including fragmented samples. This is not proof of the
  cause of the historical 0.2..1.7 second discrepancy. No trigger threshold or
  timing correction changed. Both base and installed V2226 paths carry metadata.
- Camera public timestamps remain wall-clock read completion, before orientation.
  Requested one-frame buffering is a driver request, not an exposure guarantee.
  New metadata records read start/end monotonic, stream/sequence, raw backend
  timing, publication/first pickup, shape/orientation and buffer request. Audio
  records receive/detection/dispatch monotonic, sample indices, trigger offset,
  receipt-relative sample-time estimates and explicit unknown device backlog.
  Physical traces retain these fields and runtime calibration/display identity.
- **One offline PRE experiment, no ranking sweep:** within merged OBJECT context,
  a two-segment localized temporal-step scan found strongest steps at camera
  (2273,1346), (1938,1350), (2430,1342). Proposed preceding frames are respectively
  -1744.742, -275.419, -1185.190 ms relative to recorded audio. No manual damage
  boxes, GT coordinates or desired object were inputs. Post-hoc comparison puts
  all three steps inside the previously reviewed new-mark boxes, at the existing
  appearance brackets. Costs were 158/132/123 ms for stored history processing.
  This supports event-specific PRE research, not a constant offset or oldest PRE.
  Live delivery, scene transitions, rapid shots and negative controls remain
  unverified; the live PRE policy is unchanged and cannot be declared safe.
- No-shoot `physical_foundation_check geometry` projects existing ArUco markers
  and validates existing HitInput predictions without fitting/saving. It requires
  distributed observations, <=3 camera-pixel residual by default and <=0.05
  client-pixel round trips. `sync` records four paired flash/original-tone events,
  bounded raw PCM and camera observations. Its receipt offset/jitter includes
  output latency and propagation; it is NOT device-time calibration or PRE proof.
  Hardware checks were not run here: no camera device is available in this runtime.
- `physical_collection launch-can` now requires a READY foundation report before
  binding or hardware startup. The current foundation checker explicitly returns
  BLOCKED while the live PRE policy remains unvalidated. Do not fabricate READY
  or bypass the guard with an older capture command. See the runbook's no-shoot
  steps; geometry, timing and PRE are separate prerequisites.
- Evidence and source/hash provenance:
  `/data/skjutbana/evaluation_runs/physical_foundations_20260924_01/`.
  Original CAN sources and prior forensic outputs are unchanged. S03 was not used.
  No new mapper, surface owner, detector, ranker or timing framework was created.

## CURRENT FACTS — 2026-09-23 captured CAN_OBJECT forensics

The September 15 captured retry **failed physical object identification: 1/3**.
The user's actual observations supersede the planned event order: gold-can hit,
physical miss between the two leftmost objects, duck hit. Recorded awards were
gold_can, beans_xxl, mini_can. All three were physical board impacts; the miss is
not a NO_PHYSICAL_SHOT label. No new physical run or corrected result is claimed.

- Inputs: `/data/skjutbana/evaluation_runs/can_retry_20260915_150509`, bound to
  `session_20260915_150509_CAN_OBJECT_b2eb4562`. Original OBJECT crops match their
  hashes AND same-timestamp full-frame crops exactly. All eight captured runtime
  source hashes match this implementation. Saved source inputs remain immutable.
- New `automation.object_physical_replay` reuses the live OBJECT verifier and
  reproduces all three original returned coordinate lists and scores exactly.
  It is clock-neutral evidence/selection replay, not delivery-latency validation.
  Frozen camera/game pairs recover a projective extension with held-out error
  below 0.00005 game pixels; this reproduces the logged mapping, not its physical
  correctness. Calibration identity/matrix and physical setup notes were not
  captured. The tool refuses mismatched crops, input escape and existing output.
- **PRE timing is a concrete blocker.** New dark image features consistent with
  the human-observed impacts are already present in every chosen OBJECT PRE.
  Reviewed feature boxes in full-camera XYWH are shot 1 `(2267,1343,8,6)`,
  shot 2 `(1932,1347,10,9)`, shot 3 `(2426,1336,9,12)`. These are forensic image
  regions, NOT independently labeled precise impact coordinates or proposals.
  Their descriptive half-step appearance brackets relative to recorded audio
  are respectively -1745..-1665, -275..-196 and -1185..-1104 ms. They are not a
  calibrated clock offset. Audio timestamps use PCM read completion minus at most
  one 16 ms chunk's trailing samples; camera timestamps use read completion.
  Neither establishes device exposure/acquisition time. Upstream delay versus
  other timing/association error cannot be isolated from these records.
- **Frozen mapping is another concrete blocker.** Overlays show camera AABBs
  above the photographed projected targets. None of the reviewed gold/duck
  damage-box pixels maps inside any frozen exact shape. Gold's frozen bottom is
  y=1331.58 while the reviewed mark starts at y=1343; duck's is y=1328.50 while
  its mark starts at y=1336. Existing duck render/union-shape software tests pass.
  This is not evidence for another duck-only shape enlargement. The capture
  cannot distinguish stale calibration from physical projection/setup mismatch;
  no guessed camera offset or collision margin was installed.
- Shot 1's correct object award uses `(2276,1314)`, score 11.369, on the can's
  projected upper rim rather than the reviewed new mark. Correct object identity
  remains the human result; it does not validate that candidate as damage.
  Shot 2's false beans point `(2571,1299)`, score 11.590, is a brightening rim:
  signed inner changes in the actual verifier are +9.00 and +8.62 gray levels.
  Shot 3's false mini point `(1844,1327)`, score 4.745, reverses signed change
  (-3.15 then +4.77) yet passes absolute-change persistence. Its duck point
  `(2446,1314)`, score 0.898, survives per-object evaluation but ranks 63 by
  physical evidence and loses public selection. It is on the upper contour,
  separate from the visible new body mark. This failure is not missing-object
  evaluation or loss of that coordinate before evaluation.
- Confirmed inside-shape support exists in **6/7, 5/6 and 4/5** active objects;
  supported points span about 729, 733 and 602 camera pixels. Two correlated
  absolute residuals do not establish new permanent physical damage. Multiple
  supported objects are descriptive ambiguity, not a new hard rejection rule.
- Local phase shifts at key points are subpixel, not a demonstrated panel-motion
  model. Surrounding-pixel registration and a first-order motion/illumination
  residual do not reliably remove the false winners while preserving real hits.
  Projected-edge/brightness variation is visible; mechanical motion versus
  projection/camera interaction remains unresolved. No edge or old-hole veto.
- **Waiting alone failed.** The next saved pre-reaction frame changes shot 1
  gold->mini at +214 ms, keeps shot 2 beans at +164 ms, and changes shot 3
  mini->toilet at +172 ms, then soda at +253 ms. Earlier-history PRE substitution
  alone also fails the required gold/miss/duck outcome. It is a labeled offline
  diagnostic bypassing live PRE-age policy, not a proposed production baseline.
  Original projected reactions begin at +290/+221/+261 ms; later frames through
  about +2.4 s are not clean counterfactual evidence for an unchanged projection.
  Saved frame spacing is approximately 80 ms, not an assumed 30 fps.
- **No live change, threshold, model or adaptive-latency mode was promoted.**
  CURRENT/global selection, OBJECT implementation, gameplay, audio, settings and
  the trace symlink are unchanged by this pass. Global exact-coordinate work
  stays paused; its target remains 100%, minimum 95%.
- Replay/temporal data, per-object CSV/JSON, onset montage and frozen-region
  overlay: `/data/skjutbana/evaluation_runs/can_settled_forensics_20260915_131800/`.
  Safety snapshot: `/data/skjutbana/backups/can_settled_forensics_20260915_131800/`.
  Fifty explicit software suites passed (374 unittest cases + 286 checks).
  An explicit physical replay invocation adds three matching recorded cases;
  those assertions reproduce the two failures, not fix or relabel them.

Next code work should establish capture-time mapping and audio/video acquisition
provenance before changing OBJECT evidence. Next physical activity should first
check projected alignment without shooting and measure audio/video timing with
an independently visible/audible event. Do not repeat the three-shot gameplay
test until those prerequisites are understood. See PHYSICAL_CAPTURE_RUNBOOK.

## CURRENT FACTS — 2026-09-15 first physical Can false negative

- Independent human observations at 20 m, SFX OFF: shots 1/2 physically missed
  all objects and correctly scored MISS; shot 3 physically hit the duck and
  scored MISS. This is a real gameplay false negative, not a successful trial.
  Capture correctly refused the populated old D01 root. No replayable pixels or
  pre-top-k OBJECT ledger from these shots are available; no physical regression
  percentage or corrected shot-3 result can be claimed.
- The logged V252/V253 duck candidate at camera (2422,1330) belonged to CURRENT's
  separate proposal/freshness/novelty path. OBJECT does not ingest that pool.
  Freshness can measure an offset neighborhood (default radius 3), whereas OBJECT
  requires exact-XY persistence in its own causal crops. Its presence in OBJECT,
  component-cap/confirmation/ranking fate and availability before OBJECT's cutoff
  are UNKNOWN. It is 1.2932 camera pixels below the supplied frozen AABB; the
  original collision would reject it even if returned. No recentering was guessed.
- Reproduced and fixed a general OBJECT starvation bug: public global top-three
  truncation happened before object evaluation. Merged crops now reserve two
  component slots per object within the existing 24-slot crop budget (bounded
  expansion to at most 128 for many merged objects). Each object retains at most
  three observed coordinates, including a physically confirmed exact-shape point
  when present. Frozen collision is evaluated before selecting public top-three;
  evidence scores/thresholds do not change. Nearby higher-scored noise cannot
  erase an inside observation during deduplication. One projectile still scores
  at most once, and mere shape membership cannot confirm physical change.
- Reproduced and fixed duck render/collision mismatch. Existing HitShapeSpec now
  supports a small explicit union of existing primitives. Duck uses its actual
  body/head ellipses and beak polygon for rendering and frozen collision/AABB.
  Its rendered pixels are unchanged in four checked sizes; visible interior
  outside collision falls from 1,145/7,144 to 0 at the 115x100 software fixture.
  No arbitrary margin, camera-coordinate snap or detector threshold was added.
  This defect is relevant to shot 3 but cannot be proved its sole cause.
- One structured shot record now includes each object's raw component reserve/
  cap decisions, observed candidates, exact-XY evidence/confirmation reason,
  local/global ranks, camera AABB/exact-shape membership and retention/drop reason.
  Bounded frame ledgers survive final top-three loss. Scoped PRE/POST crop inputs
  can be persisted with camera bounds/timestamps/hashes separately from global
  replay frames through the existing asynchronous recorder.
- Use `physical_collection launch-can` for the next **fresh captured three-shot**
  retry: can hit, duck hit, outside-object physical miss. It uses a process-only
  binding, SFX OFF and immediate OBJECT feedback, with later CURRENT diagnostics.
  No settings file is rewritten. Preflight and an atomic runtime claim reject
  wrong, populated or reused bindings before hardware/game startup. See runbook.
- Source/output backup and forensic artifacts are under
  `/data/skjutbana/backups/can_duck_forensics_20260915_123652/` and
  `/data/skjutbana/evaluation_runs/can_duck_forensics_20260915_123652/`.
  Existing research, CURRENT selection algorithms, settings and trace symlink
  remain preserved. No source physical session was opened; no retry was captured.
  Broad exact-coordinate research remains paused. 100% remains its target.
- Verification: all 49 suites pass (363 unittest cases + 286 explicit checks),
  including 43 OBJECT and 42 lifecycle/readiness cases. Python compilation and
  diff whitespace checks pass. These verify software semantics, not physical
  retention of the two uncaptured misses or a corrected duck hit.
- Ten-repetition generated 4K comparison: seven-object total crop CPU mean
  49.67 -> 55.21 ms, median 49.30 -> 54.61, P95 51.68 -> 57.63, maximum
  52.73 -> 57.96. Per-object selection/deduplication is 0.35 ms across both
  POSTs. Correct duck geometry changes processed area 255,444 -> 262,827 pixels
  (3.08% -> 3.17% of the fixture). New capture I/O and camera waiting are not
  included in that benchmark. Human-reported shot-3 latency remains the physical
  baseline: ~34.5 ms first frame, 101 ms first hypothesis, 265 ms decision,
  300 ms presentation. Retry measurements must establish any live change.

## CURRENT FACTS — 2026-09-15 OBJECT readiness hardening

- **Ready for a physical Can Shootout trial; still physically unverified.** No
  ranking model, physical threshold or production NO_IMPACT policy was tuned.
  CURRENT selector/ranking code is unchanged; the global exact-coordinate target
  remains 100%, with 95% only the minimum. No physical source session was read.
- Safety backup: `/data/skjutbana/backups/object_hardening_20260914_222437/` contains
  965 working files, untracked-work inventory and binary Git diffs. AI settings
  and physical-trace symlinks/data were excluded. HEAD is still
  `4cd6376eba9e4c38984e15ee6c6c4c1afa015148`; no staging/commit/push/merge.
- Fixed reproduced queued-peak timestamp misbinding, re-awarding an already
  destroyed target from a second frozen shot, and stale comparison/reset state.
  Render-time marker animation and wrapper overlays no longer bypass OBJECT's
  image freeze. PRE must follow the first presented static live game frame;
  missing safe PRE means UNCERTAIN. Current holes remain in PRE, not a blacklist.
- Fixed deadline enforcement under overload. A 25-ROI clutter fixture previously
  returned late HITs at ~586 ms CPU despite a 350 ms deadline. Now it returns
  UNCERTAIN in 30/30 repetitions: mean 351.27 ms, P95 352.60, max 353.74.
  Checks occur between operations; individual OpenCV calls are not preemptible.
  No truncated candidate pool becomes a late hit. Evidence thresholds did not change.
- **Speaker feedback is instrumented, not reliably suppressed.** There is no
  calibrated acoustic/loopback reference. Known output records cue/owner/shot,
  API start, nominal end and availability. Nearby raw events retain that context;
  two-second association is diagnostic only, with no added trigger holdoff.
  Existing audio thresholds and 80 ms cooldown remain unchanged.
  `SKJUTBANA_CAN_SFX=0` prevents Can SFX output for an initial baseline; defaults
  still play sound. Direct generated PCM at the saved 0.56 threshold triggers
  none; a fixed 3x input-amplitude example triggers once for each cue. Both are
  synthetic. Output sample amplitude cannot establish microphone feedback safety.
- Joined shot records now include frozen geometry, player/distance, full top-3
  provenance, exact collision, known-hole distance, frame/decision/presentation/
  SFX times, CURRENT XY/agreement and projected-image contamination flags. No
  collision or playback coincidence is detector truth. Comparison mode holds
  visuals through CURRENT; normal immediate feedback can change its later frames.
- **49 suites pass: 352 unittest cases + 286 explicit checks.** Focused coverage
  comprises 36 OBJECT tests and 42 readiness tests, including multi-shot/player
  sequences, reset/exit/deadline paths, 32 layouts in three orders, 80 randomized
  mapping cases, and 28 cue/sample-rate combinations. This is software verification.
- Updated generated 4K benchmark, 30 repetitions: seven targets at 20 m process
  255,444 pixels including context (3.08% of the fixture); total CV mean 50.45 ms,
  median 50.46, P95 52.94, max 56.82. Full component/distribution results including
  14/25-object, overlap, 25m/50m and clutter cases are under
  `/data/skjutbana/evaluation_runs/object_hardening_20260914_222437/benchmark_deadline/`.
  Camera waiting, acoustic latency and actual projector response are unmeasured.
- That run's refreshed `tonight_can_object/` package has blank human notes and
  current source/configuration hashes, but no binding/capture. D02 and previous
  research outputs remain preserved. Follow PHYSICAL_CAPTURE_RUNBOOK.

## CURRENT FACTS — 2026-09-14 OBJECT / Can Shootout implementation

- **Can Shootout now uses OBJECT as its normal physical input. Ready for a
  physical trial; no physical accuracy or live latency has yet been verified.**
  Start `python3 main.py`, select **Skjut burkar – 20 m** and wait for live play.
  Two players, five shots each, projected physical target dimensions, +/- 5 m,
  streaks and animations remain. Accepted duck/can/other object hits play cached
  original procedural sounds. Uncertain, missed and duplicate events play none.
- OBJECT scans merged frozen object camera ROIs with context, not the whole-board
  winner. It reuses the shot registry, HitInput/working transforms, recent camera
  ring, V2 registration and coordinate-local disc/ring evidence. A persistent
  local change in two distinct causal POST frames can return PHYSICAL_HIT and
  up to three actual observed XYs. Exact frozen GameObject shapes decide gameplay.
  A nearby change can be PHYSICAL_HIT but still a game miss. NO_PHYSICAL_HIT is
  scope-limited; unresolved evidence/missing PRE/geometry/budget returns UNCERTAIN.
- The latest safe PRE contains current holes. Known holes are context, never a
  veto; adjacent change and observable enlargement are covered in software tests.
  No OBJECT output updates persistent physical truth. A same-hole projectile
  leaving no observable change cannot be reliably established from these pixels.
- Old game-local shadow/center assist is removed from normal gameplay. The legacy
  demo mapping fix/tests are retained byte-for-byte and auto-install is disabled.
  CURRENT/global selection algorithms and metrics are unchanged. This capability
  makes no claim toward global 95%/100% physical accuracy.
- One `[OBJECT-SHOT]` record joins scoped status/hypotheses/exact collision/timing
  and the later ordinary CURRENT result. Traces carry separate OBJECT diagnostics.
  Normal immediate projected reactions may affect CURRENT's later input frames;
  use `SKJUTBANA_OBJECT_COMPARE=1` to hold game visuals until CURRENT completes
  for the paired capture. Sound remains immediate. No object intent becomes GT.
- Generated 3840×2160 benchmark, 20 repetitions: seven objects at 20 m search
  **214,180 nomination pixels (2.58% of the fixture frame)**; including surrounding
  context, 255,444 pixels (3.08%) are processed. Mean PRE preparation 12.48 ms,
  first/second POST processing 18.40/18.86 ms, total 49.73 ms (P95 52.24 ms).
  Fourteen overlapping regions search the same pixels. At 25 m: 166,769 pixels
  (2.01%), total mean 37.89 ms. These include scoped CV, not camera delivery or
  global CV. Synthetic affine geometry is not actual calibrated scan geometry.
- Software validation: 36 focused OBJECT tests; all 48 broad suites pass
  (310 unittest cases plus 286 explicit PASS checks). Regression results and
  reproducible benchmark/provenance live in
  `/data/skjutbana/evaluation_runs/object_capability_20260914_184342/`.
  Capture package `tonight_can_object/` is prepared only: no binding or physical
  results. Instructions are in PHYSICAL_CAPTURE_RUNBOOK. D02 remains separate.
- All previous research and negative findings remain. No approved physical
  dataset was reread, no overwritten D01 pixels were used, and S03 was untouched.

## CURRENT FACTS — 2026-09-14 long ranking-family research pass

- **CURRENT unchanged; no experimental detector prepared.** Fourteen new ranking
  variants plus the frozen control, three unchanged candidate pools, six family
  ablations and twelve training-session jackknife fits fail the promotion gate.
  100% exact physical correctness remains the target; 95% is the minimum.
- **Failure atlas at @42:** seven CURRENT successes; 21 failures with a correct
  eligible coordinate where onset ties and producer `best_score` decides; three
  useful plausible observations outside eligible representatives; four events
  without a ready plausible observation within 42 px. The full stage ledger still
  records tighter-radius representation/cap losses separately.
- **Redundancy measured, not guessed:** 27 exact duplicate column pairs recur in
  every session; 158 pairs have absolute global Spearman correlation >=0.95.
  Registered residuals have 36 columns but effective rank ~1.50; PRE/context has
  36 columns and effective rank ~2.20. Collapsing before fitting reduces 132 inputs
  to 117 exact-unique or 90–95 grouped inputs but still selects 10/35 @42, loses
  D01:2/S01:1/3/POST_FIX:4 and retains the 1,047 px S01 error.
- **Robust aggregation alone is insufficient:** normalized, capped, mean/median
  ranks, consensus, Pareto, two-stage and six-family pairwise structures all fail.
  A direct four-family physical score avoids learned texture penalties and scores
  9/35 @42 without >1,000 px errors, but loses four protected events and all D01.
- **Event 5's oracle needs careful interpretation:** its 11.657 px observation
  has weak r4 evidence (normalized late absolute change 0.474, persistence 0),
  while the nonselectable cached GT probe has 3.025 and 0.8. A coordinate within
  20 px is not proof that a small patch at that XY covers the actual damage.
  GT probes remain diagnostics only, never inference candidates or accuracy gains.
- **Temporal and motion context remain research:** S01:3's clear local step starts
  ~273 ms before audio. Step-shape and per-pixel persistence refinements do not
  select safely. Crop-half residual survival favors the good point in only 14/25
  nonidentical comparisons; old image halves are not calibrated physical panels.
- **NO_IMPACT remains unsolved:** negatives tend to have more supported spatial
  components and larger crop-half disagreement, but held-session descriptive
  boundaries either accept negatives or reject real shots. No live gate is fitted.
- **D02 workflow tightened:** saved-configuration inspection, exact plan/binding
  checks and read-only postflight camera/crop metadata export are implemented.
  The six-event package is refreshed; human notes are blank and no binding/capture
  exists. The can game, exports, menu and prior mapping fix remain unchanged.
- **Verification:** 41 suites pass: 274 unittest cases plus 168 explicit checks.
  Research tools deny physical-trace access and writes to baseline caches. Outputs:
  `/data/skjutbana/evaluation_runs/ranking_families_20260914_112457/`.
  `review/failure_atlas.html`, `review/all_metrics.csv` and `review/all_results.json`
  contain the human reader, all 208 summary rows and 2,028 event rows. Use
  `context_complete/`; the earlier context output used a broader raw population
  and was corrected with regression coverage.

## CURRENT FACTS — 2026-09-14 observation hypotheses / D02 preparation

- **100% physical correctness remains the target; 95% is the minimum. No physical
  selector is promoted.** New comparisons use only the original September 9 D01
  data preserved in the hash-verified September 10 counterfactual cache, together
  with cached S01/S02/POST_FIX. No current D01 pixels enter these experiments.
- **D01 provenance problem explained:** 584 arrays and six trace JSONs were
  replaced by September 11 runtime captures in the September 9 directory, while
  original labels stayed unchanged. Recorded capture times/root/commit identify
  the new runtime inputs; the precise launch command is unknown. The writer's
  reused shot directories and replace-on-write behavior explain the overwrite.
  Current D01 paths are invalid for the old labels. No files were restored/deleted.
- **Capture safety implemented:** a recorder refuses a populated capture root or
  an already claimed shot directory; later event IDs cannot append after refusal.
  A fresh binding is required after application restart. Collection start also
  refuses an existing output binding/settings backup. These affect capture only.
- **Small offline observation helper implemented:** existing audit history feeds
  current/first-alternative/best-confirmed/latest observed XY nominations, at most
  32 extras per event. Exact XY witnesses retain frame, delivery, producer and
  local proof; confirmation never transfers between coordinates. D01 oracle is
  2/4/5/5, but fixed CURRENT identity changes no selected count. POST_FIX's old
  reconstructed associations have post-cutoff delivery timestamps, so no extra
  hypothesis is claimed causally available there.
- **Event 5 recovered within a fixed budget:** its 11.657 px raw point (legacy
  rank 276) is never examined by the old 48-slot queues. It is physical queue
  rank 201 (51 consumed), weak queue rank 65 (17 consumed), and clean queue
  ranks 221/232/222 (26/29/29 consumed). A fixed raw-contour maximin coverage
  reserve retains it third, yielding D01 oracle 1/3/6/6. It then ranks 135/145;
  selected accuracy drops to 0/6. Coverage is research-only.
- **Joint identity/XY ranking remains blocked:** mean/logmeanexp grouping of the
  existing held-session PAIR_CLEAN model yields D01 1/1/1/1, S01 4/4/4/5, S02
  2/2/2/2, POST_FIX 2/2/2/2. It still loses D01:2, S01:1/3 and POST_FIX:4, with a
  1,047 px S01 miss. NO_IMPACT margins overlap physical events; no gate is fitted.
- **Intentional game work preserved.** The current can game actually uses
  region-first OBJECT_DEMO gameplay (newer than its former same-shot assist).
  A real demo mapping bug was fixed: frozen full-camera regions now use the
  existing V2.24.4 camera→crop/scale map before reading local difference arrays.
  Game rules/canonical candidate output are unchanged by this fix. Software
  tests establish mapping correctness, not physical accuracy of OBJECT_DEMO.
- **D02 prepared, not captured:** two physical shots plus four controls, execution
  order 3→1→2→4→5→6. A provenance sidecar requires human board/seam/display notes
  and records saved geometry/configuration/source identity. See
  [PHYSICAL_CAPTURE_RUNBOOK.md](PHYSICAL_CAPTURE_RUNBOOK.md) for exact commands.
- **Verification:** 40 suites pass, 252 unittest cases plus 168 explicit checks.
  Repeated research selections/oracles/ranks match. Outputs:
  `/data/skjutbana/evaluation_runs/D01_hypotheses_20260914_061840/` (`final/` is
  authoritative; the initial run preceded a numerical tie-ordering fix).

## CURRENT FACTS — 2026-09-14 offline counterfactual pass

- **No live change is promoted.** CURRENT remains D01 0/1/1/1, S01 2/2/3/3,
  S02 1/1/1/1 and POST_FIX 2/2/2/2 at @5/@10/@20/@42. The new best
  four-session-held-out pairwise selector reaches 1/1/1/1, 4/4/4/5,
  2/2/2/2 and 2/2/2/2 respectively, but destroys D01 event 2 and creates
  severe S01/POST_FIX outliers. It fails promotion.
- **Track identity and impact-coordinate evidence are demonstrably different.**
  An actual-observation medoid or confirmed-observation representative restores
  D01 oracle from 1/3/5/5 to 2/4/5/5 and preserves event 1's 2.892 px point.
  Keeping the existing winning track identity still leaves the selected result
  wrong; representative replacement alone changes no selected hit count.
- **Bounded late reserves improve recall selectively, not selection.** Adding at
  most 48 spatially diverse candidates keeps total pools below 200. A clean-family
  reserve recovers D01 event 3 at 7.328 px; physical/weak reserves recover event 5
  only to 23.718/35.283 px, not its known 11.657 px deeper rescue. D01 oracles are
  2/5/5/5 (clean), 1/4/5/6 (physical) and 1/4/5/6 (weak). Comparator oracle gains
  exist, but held-session selectors do not use them safely.
- **Ranking evidence is contradictory across sessions.** D01 events 1/4/6 have
  stronger localized onset, persistence and clean-change support than CURRENT's
  wrong winners. D01 event 2 and S01 event 3 show why simple rules fail: valid
  impacts can also have high PRE texture/change or an onset before the recorded
  audio boundary. Removing static texture features or adding a change-point
  feature makes held-session selection worse.
- **NO_IMPACT remains unresolved.** Four known negatives overlap positives in
  every inspected evidence family. Observation-history locality is a promising
  descriptive feature (AUC 0.824 on this tiny GT-referenced comparison), but the
  held-session gate either accepts all three S02 negatives or rejects genuine
  events. No rejection rule is installed.
- Complete immutable outputs are under
  `/data/skjutbana/evaluation_runs/D01_counterfactual_20260910_152433/`.
  The ledger covers all 35 complete physical events and four negatives. The broad
  suite passes 37 modules: 232 unittest cases plus 168 explicit checks. D02 was
  not created; S03 was not opened or inspected by the research drivers.

## CURRENT FACTS — 2026-09-10 evidence preservation continuation

- **100% correct physical output is the target; 95% is the minimum. Neither is
  achieved.** The D01 oracle/selection gap remains open. CURRENT, canonical
  SHADOW model/hash, live quotas, association and ranking are unchanged.
- **Exact event-3 cause identified:** legacy rank-171 contour at 7.328 px has
  merged rank 307 / legacy-pool rank 174. V2 reserve 50 plus 150 additional legacy
  selections fill the hybrid 200 cap. It is removed by `hybrid_capacity_exhausted`,
  with no spatial merge/replacement. Opt-in tracing now records input identity,
  geometry operations, quota outcome and output rank without changing candidates.
- **Event 1 evidence preserved offline:** reusing existing association history
  adds bounded alternative XY. Research-pool oracle becomes 2/4/5/5 from 1/3/5/5;
  the 2.892 px observation is available at rank 12, but selection still fails.
  The fixed 150+50 spatial/size retention trial and 32-contour rescue do not
  recover event 5. No cap increase or unproven live retention rule was installed.
- **Protected event 2 remains a veto on promotion:** CURRENT 9.146 px becomes
  197.077 px under the common verifier. Observation alternatives select the
  same coordinates as that verifier on D01/S01/S02/POST_FIX. D01 selected tuples
  remain CURRENT 0/1/1/1 versus research 1/1/1/1; common ranking also loses
  S01:3 and POST_FIX:4 despite aggregate gains. Earlier best flow remains 2/6
  and remains rejected. All per-event regressions and tails are reported.
- **Independent evidence trials rejected:** centered PRE retains 55.84% GT mass
  versus 40.06%, but no D01 selection changes and S01 regresses 3/9→2/9. Simple
  compact/darkening confirmation rankings both select 0/6 D01. Motion-only 3×3
  crop classification scores 0/6 D01, below majority 3/6; no cross-session motion
  prior is supported. Missing capture calibration prevents physical Board/seam
  claims. Broad flow remains research-only.
- **NO_IMPACT remains unsolved:** S01:4 and S02:2/8/10 are accepted by all tested
  methods, including with explicit local confirmation. No timing rejection,
  synthetic negatives, relabeling, persistent self-training or gameplay priors.
- **Inventory complete for this pass:** current/history mapping, surface/hole
  state, audio visualization and GameObjects are documented. The audio waveform
  calibration scene still exists; no removed physical weapon-profile system
  was found to revive. Reuse it for deterministic profiling if later justified.
  The smallest Board consolidation is a view/revision contract over existing
  owners. No new central class, fullscreen mode or AI game SDK was created.
- **Verification:** exact recorded-input CURRENT replay matches all 39 complete
  decisions; repeated offline results are identical. Five new coordinate tests
  cover existing homographies, crop/scale, explicit Board fixtures, content rect,
  orientation and four-corner bounds. All 36 suites pass: 214 unittest cases plus
  168 explicit checks. 200 additional merge differential comparisons match HEAD.
  Finalization again agrees with all six D01 labels. All 4,954 input hashes match;
  no inspected-session additions; settings/symlink preserved. One event-6 upstream
  reconstruction is only 199/200 XY/score exact, and is labeled partial.
- **Next capture recommendation revised to six diagnostic events:** two physical
  controls (low contrast, printed-line/near-hole), two sound-only (isolated/after
  shot), two observed no-damage panel-motion controls. Existing D01 positives
  reduce the need for duplicate positive pilot shots; no claim of adequate
  statistical validation. First save actual calibration/bounds/seam provenance.
  D02 was not created or captured. S03 was not opened, inspected or modified.

Full event/rank/accuracy/runtime tables and reproduction:
[D01_PHYSICAL_FINDINGS.md](D01_PHYSICAL_FINDINGS.md).
Inventory: [PHYSICAL_BOARD_STATE_ARCHITECTURE.md](PHYSICAL_BOARD_STATE_ARCHITECTURE.md).
Outputs: `/data/skjutbana/evaluation_runs/D01_evidence_20260910_081143/`.

## Preserved D01 completion facts — 2026-09-09

- **Target: 100% correct physical output; minimum 95%. Neither is achieved.**
  CURRENT and the canonical SHADOW challenger remain unchanged.
- **D01 finalized and verified:** six captured events, six precise physical
  labels, no collected no-impact events. Binding-based finalization agrees with
  the preserved manual manifest and prior report. All six quality fields PASS.
  Exact recorded-input replay matches 6/6 tracks/emissions and repeats identically.
  All 765 session files and eight original ancillary inputs retain their hashes.
- **D01 accuracy @5/10/20/42:** CURRENT **0/1/1/1 of 6**; causal proposal oracle
  **2/4/5/5**; eligible track-XY oracle **1/3/5/5**. Frozen early common verifier
  **1/1/1/1**, recovering event 4 while losing CURRENT's event 2. Contour rescue
  raises union oracle to **2/5/6/6** but still selects only **1/6**.
- **Proven losses:** event 5's useful legacy contours rank 228/276/279 and are
  lost at the 200-candidate cap. Event 1's 2.892 px proposal becomes same-frame
  support for a 12.835 px representative. Event 3 loses a 7.328 px legacy retained
  point before hybrid cleanup; that union's exact loss is not instrumented.
  Four oracle-positive events lose final ranking.
- **Clean-change research:** 71 causal contexts, 65 physical plus six existing
  no-physical. PRE variability/persistence removes 67.91% of D01 raw change mass,
  retains 40.06% of GT-local mass and improves mean S/B 2.969→3.788. Selection is
  still 1/6. Flow plus augmented verification reaches the best observed D01
  **2/2/2/2 of 6**, but severely attenuates all six GT neighborhoods, regresses
  comparison sessions and accepts known no-impact events. No promotion.
- **Architecture evidence:** isolated edge features do not recover D01; the
  motion-only 3×3 ROI proxy ties a majority baseline (3/6). Exact projected-edge,
  board/seam and Board Space attribution are unavailable because calibration is
  absent. Existing board/reference/hole/coordinate/audio-waveform foundations
  were inventoried; no new central live class was added.
- **Workflow fixed:** `physical_collection finalize --binding ...` builds the
  aggregate manifest from labels/assignments, checks fresh quality and hashes,
  and requires explicit ordinal mapping or `--in-capture-order`. Preview,
  historical `--labels`, recovery and external assignments are supported;
  existing outputs and ambiguous mappings are refused.
- **Preserved target/plan:** Testtavla and its Bilder menu entry are unchanged.
  The unbound plan is copied exactly to `research/physical_capture_plans/D01.json`;
  runtime bindings/reports stay local.
- **Next:** review D01, then eight D02 diagnostic events: four physical shots
  across weak-flat and edge/near-hole pairs, four observed sound/motion controls.
  Save geometry/calibration and an independent event log. D02 was not created.
  S03 was not opened, inspected, evaluated, tuned against or modified.

Full results, tests and reproduction: [D01_PHYSICAL_FINDINGS.md](D01_PHYSICAL_FINDINGS.md).
Outputs: `/data/skjutbana/evaluation_runs/D01_accuracy_20260909_201752/`.

## Preserved S02/common-verifier facts — earlier 2026-09-09 pass

- **Accuracy objective:** 100% correct physical output; 95% is only the minimum
  acceptable level. No practical success or live promotion has been achieved.
- **Completed common-verifier research:** 65 causal decision contexts from five
  explicitly allowed development sessions (59 physical, six no-physical), with
  whole-session training exclusions and frozen baselines. Registered multiscale
  patch logistic selection reaches **5/5/5/5 of 9 on held-out S01** and
  **3/3/3/3 of 10 on S02 development**, at @5/10/20/42. These are different fitted
  models under the same method. Primary held-out @42 improves 7/49 → 11/49;
  including development-used S02, 8/59 → 14/59. This is offline selection at
  recorded cutoffs, not new live-compatible end-to-end physical validation.
- **Separate failures remain:** bounded earlier-reference proposals raise S02's
  oracle to 3/3/5/9 but union selection stays 3/3/3/3. A spatial null averages
  7.082/10 @42, so broad coverage is not proof of physical proposal quality.
  Common logistic falsely selects all six known no-physical events. A visual
  gate rejecting all three S02 false events also rejects five physical shots.
  Broad-negative, forest, guarded-PRE, pairwise and contour-rescue trials are
  measured and documented; none is a promotion candidate.
- **Truth caveat:** S02 event 1 may have produced two visible changes, unconfirmed.
  Its native label is unchanged. Exclusion sensitivity is reported. A minimal
  evaluation contract supports NO_PHYSICAL_SHOT, single-impact, UNKNOWN/AMBIGUOUS
  and an extensible impact array; no generalized live event engine was added.
- **Trace integrity fix:** cleanup now preserves copied upstream contour/filter
  evidence and input/after-novelty/after-ridge/retained boundaries with coordinate
  provenance. Previously overwritten per-coordinate rejection evidence cannot
  be recovered retrospectively. Candidate scores, ordering and live authority
  remain unchanged. S03 has not been opened, inspected, evaluated or modified.
- **Frozen offline references and results:**
  `/data/skjutbana/evaluation_runs/accuracy_95_100_20260909_174137/`.
  See [ACCURACY_95_100_RESEARCH.md](ACCURACY_95_100_RESEARCH.md) for exact metrics,
  per-shot S02 proposal forensics, hashes, limits, tests and reproduction.
- **Latest completed collection: S02** at
  `session_20260909_162957_S02_b900192c`, bound by
  `evaluation_runs/S02_retry_binding.json`. Ten precise physical labels map to
  events 1,3,4,5,6,7,9,11,12,13; human-confirmed nonphysical events are 2,8,10.
  Their S/unresolved files remain untouched; the external mapping, label
  manifest, quality and finalization reports are in
  `/data/skjutbana/evaluation_runs/S02_finalization_20260909_170523/`.
- **Measured S02:** causal candidate recall is **3/10 @5/@10/@20, 5/10 @42**.
  CURRENT selected/emitted accuracy is **1/10 at all four radii**; mean
  187.926471, median 163.723005, P95 426.563857 px. All ten physical events
  emitted, and **3/3 nonphysical events also emitted false hits**. Both frozen
  shadows are 0/10 @42. This is DEVELOPMENT physical evidence; provenance does
  not establish independent validation of a new selector.
- **Verified S02 funnel:** 10 physical → 5 causal @42 → 5 tracked → 5 locally
  confirmed → 5 eligible → 1 selected. The four correct losing tracks rank
  71,101,110,46; V1 loses to FAST at tied onset distance. The other five events
  lack causal @42 proposals, so a verifier alone has a 5/10 ceiling on the
  existing coordinates. Existing FAST-exclusion replay stays 1/10; no tuning.
- **Quality:** S02 trace/frame/label/replay-readiness/patch/temporal PASS; exact
  recorded-input replay matches all 13 selected tracks and recorded emissions.
  All 1,664 S02 files and the locally modified settings file are preserved.
  This is not regenerated detector replay. No S03 data was opened.
- **S01 comparison:** ten physical labels and nonphysical event 4; nine physical
  decisions are complete, with causal oracle 9/9 @42 and CURRENT 3/9. Event 11
  has images/GT but incomplete terminal persistence, so its accuracy is
  unavailable. The previous finalization is preserved. S01 remains useful for
  research; do not describe its tenth outcome as a measured timeout or miss.
- **Workflow:** `physical_collection reset-labels --binding ...` previews an
  exact allowlist; `--apply` verifies an external label backup before removing
  only ground-truth/status/assignment files. Tests exercise evidence preservation
  and refusals. `physical_test check/label/classify/evaluate --binding ...` now
  targets the same captured session. Postflight checks actual artifacts and
  explicit PASS values, rejects incomplete mapping, and scopes single-session
  inspection without reading sibling sessions.
- **Next evidence:** a small diagnostic capture identifying each newly visible
  change and its physical onset, plus explicit no-impact controls; details and
  reasons are in the accuracy report. Existing traces cannot recover overwritten
  rejection ledgers or resolve unconfirmed physical ambiguity. The completed
  offline experiments are frozen for comparison. S03 stays reserved; CURRENT,
  canonical SHADOW challenger and confirmation hash remain unchanged.

Full metrics, evidence limits, hashes and reproduction:
[S02_PHYSICAL_FINDINGS.md](S02_PHYSICAL_FINDINGS.md).

## Previous post-fix comparator and research foundations (historical)

- **PROVEN physical validation:** post-PRE session
  `session_20260908_194746_b38de674` has 10 physical shots, 10 audio events,
  zero false events. Causal oracle is 7/10 @5/@10 and 9/10 @20/@42.
  CURRENT remains **2/10**, mean 171.10, median 135.75, p95 464.70 px.
- **PROVEN reconstructed funnel:** 10 physical -> 9 causal proposals @42 ->
  9 tracked -> 9 locally confirmed -> 9 eligible -> 2 correctly selected.
  All seven losses occur at final ranking, at ranks 9–59, outside the debug
  top eight. Complete input replay matches all ten winners and 136 saved
  track checkpoints plus 85 tracking counters. This is recorded-input
  reconstruction, not regenerated
  physical detection or a new physical validation.
- **PROVEN instrumentation:** complete active pools, eligibility/rejection
  reasons, association ledgers and compact source histories are captured.
  CURRENT_EXACT_REPLAY raises on mismatched track ids, coordinates or ranks.
- **PROVEN prior fixes:** PRE camera-plane mapping is fixed; its historical
  residual median was 192.385 -> 1.538. FAST saturation disappeared. Pending
  confirmation boundaries and producer rejection gates are implemented.
  The additional producer-transport gap is fixed: the actual worker result
  list consumed by tracking/confirmation now carries the event tag too.
  Tracks also reject association with a known different producer, preventing
  cross-event XY/hit/best-score history from surviving a later tag change.
  Pending-event regressions cover both 6→7 and 14→15 patterns and delayed
  valid pre-boundary delivery. Fresh physical validation is still required.
- **PROVEN bottleneck:** surviving correct tracks lose final ranking. FAST
  wins all seven oracle-positive failures, but complete-pool FAST exclusion
  still gives 2/10. No slot cap or historic-best-over-current score advantage
  explains these seven losses. Appearance/confirmation discrimination remains
  the selection problem to isolate.
- Previous 20-shot independent validation remains 1/20 @42 for CURRENT and
  both shadows. Audio events 7 and 15 remain NO_PHYSICAL_SHOT. Its causal
  oracle remains 12/20 @42. Historical results and inputs are preserved.
- **RESEARCH_ONLY, rejected for promotion:** fixed local-contrast ranking is
  0/10 on physical development. Synthetic development is 85/90 vs CURRENT
  81/90 @42; protected holdout ties at 141/150 and worsens mean error. The
  510-event development stress run has 450 impacts plus 60 no-impact events.
  CURRENT is 406/450 @42, with 30/60 forced no-impact events becoming ready.
  No AI, canonical challenger, or frozen CONFIRMATION_SELECTION_SHADOW is
  promoted or changed. Frozen confirmation hash:
  `123a2e510f545895adbee1def7c1a29e17e860af8bad050cfad28cfee94c1d9f`.
- **Next step:** collect 20 deliberate physical diagnostic shots with the
  complete tracing and corrected producer transport/association; verify exact replay and
  capture latency first. Include light/dark, low-contrast and nearby repeated
  impacts. Keep the existing ranking. The next offline hypothesis should
  examine registered, polarity-aware localized novelty/confirmation; no
  research ranking is ready for a physical promotion trial.
- **Latest offline evidence:** registered PRE→POST residual features reproduce
  saved confirmation values, but physical true tracks and false winners remain
  weakly separable; synthetic separability is much stronger and therefore has
  a clear domain gap. No registered-impact ranker is frozen or promoted.

See [OVERNIGHT_TRACK_RESEARCH.md](OVERNIGHT_TRACK_RESEARCH.md) and
[CAUSAL_CANDIDATE_AUDIT.md](CAUSAL_CANDIDATE_AUDIT.md). Checkpoints below are
historical and do not supersede CURRENT FACTS.

<!-- V2.24.0 GAME_HIT_CONTEXT -->
## V2.24.0 checkpoint

Game-hit context foundation is available. Existing games remain valid without
changes. Future games may return `HitRegion` AABBs in game-local coordinates;
shot-critical snapshotting and game->camera transformation are prepared for the
next local-physical-search stage. No local object-aware hit authority is enabled
in V2.24.0.

<!-- V2.24.1 OBJECT_LOCAL_PHYSICAL_SEARCH -->
## V2.24.1 checkpoint — object-aware local physical search

V2.24.0 has been physically smoke-tested on the shooting PC: its selftests pass
and the application starts. V2.24.1 now uses frozen camera HitRegions to
constrain the first V2.22.5 FAST physical proposal search. Overlapping regions
are merged after a camera-space safety margin. Existing V2.22.5 PRE->POST local
confirmation remains the physical gate and its FULL-RESCUE remains global.

Games with no HitRegions retain the existing global detector behaviour. No new
AI or game-context hit authority is enabled. Next planned checkpoint is V2.24.2
with a dedicated game-context verification scene before V2.25.0 introduces the
small shared GameObject/Hittable/Breakable/ObjectManager layer.

<!-- V2.24.2 GAME_CONTEXT_TESTSCENE -->
## V2.24.2 checkpoint — dedicated HitRegion testscene

V2.24.1 installed and started successfully after V2.24.0. No physical V2.24.1
shot series was required before proceeding because V2.24.2 provides the scene
needed to exercise HitRegions intentionally.

The new scene is available under Games after running
`python3 -m automation.v242_prepare`. It exposes target/no-shoot/moving/overlap/
edge/outside-region cases plus an EMPTY-regions global-fallback mode. The scene
logs returned HitEvent XY and shows the frozen shot-time region geometry in
cyan for direct visual comparison.

No V2.25 object system or new AI authority is enabled yet. The next decision is
based on physical V2.24.2 results: fix the V2.24 bridge if required, otherwise
proceed to V2.25.0 GameObject/HittableObject/BreakableObject/ObjectManager.

<!-- V2.24.3 LOCAL_ROI_ALIGNMENT -->
## V2.24.3 checkpoint — physical V2.24.2 findings and correction

A physical V2.24.2 run on 2026-09-04 produced nine camera shots. HitRegion
snapshots reported seven game and seven camera regions, the moving target was
classified successfully in two shots, EMPTY/GLOBAL correctly produced
`objects=0`, and shot-critical timing remained healthy. However, no
`V2.24.1 LOCAL-SEARCH` line appeared in the run. Most region shots instead
logged `outside_detector_roi`, and two early frames bypassed the V2.24.1
extractor through CandidateGenerator V2's `waiting_post_peak` path.

V2.24.3 therefore corrects ROI coordinate alignment and moves object-local
search to the whole live HitScanner ROI. It also changes zero local overlap from
a silent global first pass to an explicit V2.22.5 FULL-RESCUE transition.

Next action: run `Hit Context Test (V2.24.3)` with the short physical matrix in
`V243_TEST_PLAN.md`. Do not start V2.25.0 until normal region shots visibly use
the local ROI path and returned XY matches the physical holes reasonably.

<!-- V2.24.3 LOCAL_ROI_INTEGRATION_FIX -->
## V2.24.3 checkpoint — local ROI integration fix

The first V2.24.2 physical test verified game->camera snapshots, moving-target
classification, overlap/no-shoot semantics and EMPTY/global compatibility, but
it also exposed that the intended V2.24.1 local-first detector was frequently
bypassed. Most shots logged `outside_detector_roi` and no V2.24.1 LOCAL-SEARCH.

V2.24.3 fixes the implicit viewport-local content-rect origin, refreshes HitInput
calibration before the shot snapshot and applies the frozen object mask at
HitScanner ROI level. FULL-RESCUE remains global. The V2.24.2 testscene is
retained and upgraded with faster movement plus frozen/current motion distance.

Next action: repeat the short physical Hit Context Test matrix. Only after clean
local-ROI results should development proceed to V2.25.0 reusable objects.

**Stage 03 software regression (2026-10-18):** The V2.24.3 calibration-refresh
wrapper had retained the earlier positional-only `snapshot()` signature, while
V2.22.3 now supplies pose provenance, capture monotonic time and queued batch
size as keyword arguments. Both callers could swallow the resulting `TypeError`,
leaving shot-time object geometry unfrozen. The wrapper now forwards positional
and keyword arguments unchanged; `automation.v243_selftest` covers the path.
This repairs metadata/snapshot integration only and does not establish physical
ROI acceptance or selected-XY accuracy. Physical acceptance remains pending.

<!-- V2.24.4 DETECTOR_WORKING_SPACE_ROI -->
## V2.24.4 checkpoint — detector working-space ROI mapping

The V2.24.3 physical run isolated the remaining integration bug: HitRegions
were present and transformed, but every region-enabled shot logged
`region=0.0% overlap=0`. V2.22.1 intentionally executes detection on a smaller
crop-local image and restores full camera coordinates afterwards; V2.24.3 fed
full-camera AABBs directly into that local mask.

V2.24.4 maps full-camera HitRegions to the active analysis working space using
`AnalysisGeometryV2221` crop origin and actual work/crop scale. The testscene
and logs now expose full-frame size, crop rectangle, work size, scale and an
example camera->work region mapping. V2.25.0 remains gated on one clean physical
acceptance run of this bridge.

<!-- V2.25.0 GAME_OBJECT_FOUNDATION -->
## V2.25.0 checkpoint — reusable game objects

V2.24.4 is accepted as the game-context bridge. V2.25 introduces a stable
`src.engine.game_objects` package with exact shapes, entity/part identity,
gameplay projectile penetration, layered durability, event/reaction handling,
effect requests and ObjectManager resolution against PANG-time snapshots.

A shot-id bridge fixes the prior `event_shot=None` limitation without replacing
HitInput or changing detector authority. Continuous object motion during the
shot-critical wait remains a later checkpoint.

<!-- V2.25.1 OBJECT_REGION_PHYSICAL_PROPOSAL -->
## V2.25.1 checkpoint — region-balanced physical hit proposals

V2.25.0 GameObject `shot_id` and frozen collision were physically verified. Detector
XY remained the blocker: five widely separated real shots were selected in one small
camera area. V2.25.1 adds balanced per-region proposal/confirmation on top of the
accepted V2.24.4 working-space mapping. Physical acceptance is pending a repeat of
the five-object test.

<!-- V2.25.2 REGISTERED_FRESHNESS_AUTHORITY -->
## V2.25.2 checkpoint — registered PRE→POST authority

V2.25.0 shot-id/frozen GameObject resolution is physically verified. V2.25.1 region
proposal balancing is physically verified but did not correct final XY because local
authority still leaked through early/legacy candidates. V2.25.2 closes that authority
boundary. Physical five-shot acceptance is pending.

<!-- V2.25.3 CROSS_THREAD_NOVELTY_AUTHORITY -->
## V2.25.3 checkpoint — cross-thread novelty authority

V2.25.0 shot_id/frozen GameObject resolution is physically verified. V2.25.1 per-region
proposal works. V2.25.2 registered evidence runs physically but its readiness bridge
was instance-local and its freshness gate remained too permissive. V2.25.3 fixes both
at the authority layer; five-shot physical acceptance is pending.

<!-- V2.25.3-r3 FULL_FILE_DELIVERY -->
## V2.25.3-r3 – full-file delivery

Packaging-only correction after the V2.25.3 runtime work. Future delivery for this development line uses complete replacement files only: no prepare/apply scripts and no menu/settings mutation helpers. `content/menu.json` is shipped as a complete schema version 1 file with the diagnostic games already present. Central configuration files are not replaced unless the version actually requires a source change.


## Evaluation foundation — measurement only

A versioned stage-observation scorecard, JSON/terminal CLI, provenance manifests,
and measurement selftests are available; see [EVALUATION.md](EVALUATION.md).
Historical V2.23 framepacks can measure saved candidate-pool recall at separately
reported 5/10/20/42 camera-pixel tolerances. They do not record complete stage
boundaries, effective producer settings/models/calibration, or final emissions.
Unavailable stages remain explicit. No detector behavior, parameters, models or
ranking changed. Full live-path replay and V2.25.3 physical acceptance remain
pending; projected F2 data is not physical validation.

The initial existing-data run covered 101 projected captures (100 F2, one single
projected): saved-pool recall was 1/101 @5 px, 2/101 @10 px, 6/101 @20 px and
26/101 @42 px. POST coverage was 93 with one frame, six with two and two with
three. These are historical snapshot measurements, not V2.25.3 detector results.

## Offline ten-iteration ranker research

Completed ten isolated native-F2 ranking trials on chronological 100-shot TRAIN,
100-shot DEVELOPMENT and 100-shot protected final holdout sessions. No live code,
settings, model registry or detector thresholds changed. Iteration 10 (geometry-only
linear ranker) won only the development MRR20 tie-break: Top1@20 stayed 0/100.
Holdout Top1/Top3/Top10@20 all remained 0/100; MRR20 improved, while Top1@42 regressed
1/100 to 0/100. No primary accuracy improvement or promotion is justified. Candidate
coverage remains the dominant limitation (6/100 holdout @20). See
[OFFLINE_10ITER.md](OFFLINE_10ITER.md); models and full JSON results are isolated under
`evaluation_runs/offline_10iter_20260907/`. V2.25.3 physical acceptance remains pending.

Iteration 10 is NOT approved for live use. All experiment data is projected F2
data and does not establish physical/live performance.

## Overnight physical audit and isolated challenger — 2026-09-07

On `codex/overnight-ai`, the biathlon audit assigns five holes to event groups
`{1,2},3,4,5,6`; event 2 is the likely redundant trigger 100.66 ms after event 1.
Original labels and traces remain untouched; ordinal-to-event mapping is external.
The first pair cannot be acoustically disambiguated without missing audio logs.
The second physical shot (event 3) has explicit local-confirmation evidence near
human GT but loses selection to the first hole. Legacy `state=confirmed` means
emitted; the saved top-eight track view is not a complete confirmation pool.

A frozen, SHADOW-only adapter consolidates the existing V2.23 linear listwise model.
Six historical conditional-ranking trials used chronological whole sessions;
stronger regularization gives only a small development MRR20 tie-break gain,
with Top1@20 unchanged (1/19 oracle-positive). Reused holdout Top1@20 remains 0/6.
No model/config is promoted to live authority. See `OVERNIGHT_AI_REPORT.md`
for the completed session report and caveats when available.

Measurement improvements transport worker pipeline snapshots, capture the actual
local-confirmation output and deterministic emission-boundary selection, and attach
per-event audio thresholds/cooldown evidence. Canonical scoring runs only when
finalizing the trace, with explicit retained-pool and post-decision semantics.
`automation.physical_test` supplies start/check/label/classify/evaluate/stop helpers.
All generated evaluations remain under ignored `evaluation_runs/`.

### Frozen confirmation selection shadow

The accepted development replay formula is now frozen in
`src/engine/ai/confirmation_selection_shadow.py` as
`CONFIRMATION_SELECTION_SHADOW` with status `PHYSICAL_REPLAY_CHALLENGER` and a
configuration hash. Physical traces record it beside `CURRENT_DETERMINISTIC` and
`CANONICAL_AI_SHADOW`; it cannot alter emitted coordinates. The physical-test
evaluator reports overall and conditional selector metrics plus retained-pool oracle
availability. The 10-shot replay remains development evidence; the next labelled
session is the independent validation dataset.

### Detector score root-cause audit

`automation.physical_score_audit` now decomposes the V2 score formula and reports
candidate-source distributions, per-shot selector comparisons, and track-score
evidence without changing runtime behavior. The 10-shot development trace shows
FAST V2.22.5 candidates saturated near 35–38 while genuine V2.6 vault candidates
are commonly below 3; the next research question is source-balanced ordering.
The frozen confirmation selector remains unchanged and shadow-only.

### Async track timestamp correction

A reproduced installer-composition regression let V2.22.6 overwrite V2.22.4's
camera-frame timestamp handoff and its “worker waiting is not a negative frame”
rule. The wrappers now share one timestamp-consumption helper; older ready results
also use the currently installed tracking method. Two failing-before/passing-after
regressions cover delayed-result association and waiting-frame aging. This changes
runtime timing semantics, not detector/audio thresholds or AI authority. Physical
acceptance remains pending; historical traces are not rewritten or claimed fixed.

## Temporal impact evidence — 2026-09-09

- **RESEARCH_ONLY:** temporal forensic extraction over the latest physical frames finds exploratory pairwise AUC about 0.71 for post-impact dark-residual persistence and 0.70 for impact-onset darkening. Before-frame stability alone is weak (about 0.58). The sample is small and not a validation result.
- **NOT PHYSICALLY VALIDATED:** no temporal ranker or synthetic-model change is frozen or promoted. Some true tracks have weak persistence at their saved representative coordinate, so coordinate drift/reference timing remain unresolved.

- **Observation-coordinate audit:** available association histories show only
  limited measurable drift (about 8–10 px in three examples); most physical
  tracks expose one coordinate. Confirmation-search best XY is not preserved
  for most rows, so observation-level temporal ranking remains unvalidated.

- **Final-ranking audit:** live eligible ordering is exactly
  `(onset_distance_to_peak, -track.best_score)`. For every seven @42-positive
  failure, onset is tied and the lower true-track `best_score` loses. Selected
  false-winner coordinates do not recur within 40 px across this ten-shot
  session; no recurrence penalty is justified.

- **Score comparability audit:** post-PRE FAST saturation is gone, but eligible
  source distributions remain materially different (FAST median 13.41, V1
  median 5.06). The seven losses are still decided by raw `best_score`; source
  normalization and common-evidence replays remain research-only.

- **Common-evidence research:** registered compactness is available for all
  973 eligible tracks and moves several truths upward (@10: 5/10, @20: 7/10),
  but no static common feature selects the seven failed events correctly.
  Temporal common evidence is only reconstructed for labelled pairs, so no
  common final ranker is ready to freeze.

- **Full-pool temporal replay:** causal temporal features are reconstructable
  for all 973 eligible tracks, with 4–8 POST frames before each saved live
  decision. Persistence reaches @5=3, @10=5, @20=7, but still selects the
  false winner in all seven failed pairwise events. No temporal ranker is ready.

- **Local-motion audit:** bounded local shifts are tiny for both true and false
  tracks (false median ~0.047 px), motion-explained residual fraction is near
  zero, and local alignment does not reverse the seven failures. Edge-shift
  residual is not supported as the dominant cause.

- **Long-horizon diagnostic:** post-decision frames extend to ~2.4 s for most
  events and next-event PRE exists for 9/10, but permanence does not separate
  the seven failures. Next-PRE center-dark ranks give only @5=3/@10=3; no
  wait-for-settle policy is justified.

- **Architecture review:** proposal scores are currently allowed to decide the
  final hit, although they are source-specific discovery scores. Static,
  temporal, motion and permanence replays do not provide a safe replacement;
  the highest-value next change is a research-only common verifier interface
  with richer physical patch hard negatives.

- **Common verifier implementation:** research-only `CommonFrameContext`,
  shared causal patch extraction and four rich source-independent information
  tests are implemented. Best texture-statistic replay reaches @10=3/@20=5;
  no verifier is physically validated or promoted. Current decision is that
  the architecture is sound but the physical training set is insufficient.

- **Historical physical mining:** 6 sessions / 61 traces were found. Five
  sessions are patch-compatible, yielding 47 usable positives and 39
  conservative selected-false negatives across 86 examples. Only the two
  post-fix sessions support complete final-rank replay. Session-held-out rich
  patch tests show domain shift; no verifier is ready to freeze.

- **Capture engineering:** domain audit identifies edge/gradient density as the
  clearest session shift. New tooling generates balanced manifests, scores
  trace quality, and rebuilds the research dataset. Recommended future data is
  3 independent sessions × 10 shots, with the third held out untouched.

- **Capture workflow hardened:** plan/session binding, validation-training guard,
  trace-quality scoring, finalization checks, and a practical operator runbook
  are implemented. Session C is explicitly `VALIDATION_UNTOUCHED`; no-impact
  events are separate from the ten physical shots.

- **Adversarial workflow hardening:** preflight now refuses reused bindings and
  reports actionable readiness; `physical_collection finalize` provides the
  guarded postflight entry point. Session metadata includes a deterministic
  plan identity, and validation tuning guards cover train/tune/fit/config
  selection operations.

## Physical S01 recovery

The 2026-09-09 S01 run was written into the historical biathlon5 root because the old settings trace root remained active. A separate recovered copy was created at `content/ai/physical_traces/session_20260909_S01_recovered_20260909`; it contains 11 timestamped runtime events and complete PRE/POST frame references. It has since been manually labeled: ten physical shots and nonphysical event 4. Event 11 has incomplete terminal persistence, so only nine physical decisions support final-selection metrics. The contaminated historical directory is preserved and must not be used as a clean session. `physical_collection start` reserves a unique root, configures runtime settings, records a byte-for-byte settings backup, and preflight verifies the actual configured root.


## Shot-critical reliability status (2026-10-18)

- Audio callback queue age, dispatch batch, callback duration, worker monotonic
  timing, result integration and HitInput call boundaries are now available in
  opt-in physical traces. This measures software boundaries only; it does not
  establish ADC, exposure or external-display timing.
- `SKJUTBANA_DRAIN_READY_BEFORE_TIMEOUT=1` is an opt-in bounded path that drains
  only already-completed detector results whose worker finish preceded the
  original deadline and whose source frame remains within the existing
  association window. It does not wait, extend the deadline or start rescue.
  It is offline-verified and not physically accepted; default behavior remains
  unchanged.
- Batched object snapshots record current-pose provenance and batch size.
  Historical event-time pose remains unavailable when the scene pose history
  was not captured. See `/data/skjutbana/evaluation_runs/
  shot_critical_reliability_fix_20261018_01/REPORT.md`.

## PRE snapshot provenance in V2.22.3 — 2026-10-18

The installed recent-PRE wrapper now records whether its snapshot came from a
camera-ring frame, a static scene reference, or no source, with timestamp semantics
that distinguish camera receive time from a synthetic relative value. Physical
trace capture only attaches camera acquisition identity to the camera-ring case;
a synthetic `peak_ts - 1s` scene-reference timestamp cannot accidentally join an
unrelated camera frame with the same numeric timestamp. This is metadata-only:
PRE choice, detector behavior and selected XY are unchanged. Synthetic regression
tests pass; no selected-XY accuracy or physical timing claim follows.

## Pending shot frame freshness diagnostic — 2026-10-18

`SKJUTBANA_REPORT_NO_FRESH_PENDING_FRAME=1` makes HitScanner report
`pending_shot_no_fresh_camera_frame` when an event is pending but the current
update has no new frame timestamp. This is diagnostic only: it does not redetect
a stale image or change event timeout, hit/miss resolution, candidate selection or
emitted XY. OFF by default. Deterministic fake-camera coverage is in
`automation/shot_frame_status_selftest.py`; no physical accuracy claim follows.

## Audio receipt timestamp guard consistency — 2026-10-18

The base `AudioPeakDetector._process_chunk` now follows the installed V2.22.6
contract: `SKJUTBANA_AUDIO_RECEIPT_ANCHOR=1` is required before block receipt
wall time can anchor event timestamps. Direct/base-method consumers therefore
retain processing-wall-time behavior by default. This only aligns the scope of
the research timing option; it does not establish ADC/acoustic impact time or
change hit selection. `physical_foundation_selftest.py` covers both modes.

## Stage 08 addendum — end-to-end latency and load faults (2026-10-18)

`AsyncDetectorV2224.submit_if_needed` now contains executor submission exceptions, records `worker_submit_error`, leaves the event retryable as PENDING, and does not reserve its frame timestamp. This prevents a resource failure from escaping the main update loop after falsely marking detector work PROCESSING. The opt-in stale-frame status also now covers the no-current-frame branch. These are load/status reliability fixes; they do not change detector evidence, XY, or hit authority. Deterministic selftests pass. No comparable selected-XY evaluation or physical validation was performed.

## Camera absence and worker retry lifecycle — 2026-10-18

`HitScanner.update()` can service pending shot resolution against already
observed tracks when no current camera frame exists, enabled only by
`SKJUTBANA_RESOLVE_WITHOUT_CAMERA=1`. The default remains unchanged because this
path can emit an already ready stale track. It creates no candidates or new image
observations. Deterministic regressions cover opt-in overdue expiry, a recent
event remaining pending, and the default-off contract. A fail-once executor
regression also verifies a later async submission is harvested and consumed once
with its original shot ID, frame time, and candidate XY. These are
lifecycle/reliability corrections only; selected-XY accuracy and physical
validation remain unmeasured.

### Opt-in emission XY provenance correction — 2026-10-19

The existing `physical_decision_trace_v1` emission row now captures the exact
arguments passed to `HitInput.push_camera_hit` at the call boundary and reports
UNRECORDED if that boundary was not observed. It no longer labels the mutable
`last_best_candidate` debug cache as the actual emitted coordinate. Diagnostic
capture remains gated by physical trace + decision trace opt-in; hit selection,
re-hit substitution and default emission behavior are unchanged. A synthetic
regression exercises a 10 px candidate re-hit at stored old-hole XY and then
mutates the global debug cache before serialization. This verifies provenance
semantics only; selected physical XY accuracy is INTE MÄTT.

### Re-hit-hole provenance completion — 2026-10-19

The same opt-in emission row now also carries the selected track XY and a copied
matched-hole ID/XY for re-hit substitutions. Non-re-hit rows report
NOT_APPLICABLE; a re-hit without the capture is UNRECORDED. A deterministic
synthetic regression verifies candidate `(106,108)`, old-hole/push `(100,100)`
and hole ID `9` in one event-owned record. The re-hit rule and emitted XY are
unchanged; physical accuracy remains INTE MÄTT.

### Opt-in emission outcome and push failure provenance — 2026-10-19

Decision-trace opt-in now records push arguments and whether
`HitInput.push_camera_hit` returned or raised. The bootstrap wrapper invokes the
trace hook in `finally`, so a failed push is recorded before the original
exception is re-raised. Opt-in `outcome.final_camera_xy` is based on the same
push arguments, never the mutable scanner debug cache; an attempted-but-failed
push is not marked emitted. `RETURNED` does not prove downstream subscriber or
gameplay handling. Synthetic tests verify the direct emitter and bootstrap path;
selected physical XY accuracy and physical validation remain unmeasured.

### Decision-trace audit-fallback reference correction — 2026-10-19

When the opt-in decision trace falls back from `decision_input.complete_track_audit`
to `terminal_track_audit_v1`, its evidence references and source label now name
the ledger actually used. A synthetic regression failed before the correction and
passes after it. This changes trace interpretation only; it does not change
selection, emitted XY or defaults. Physical accuracy remains INTE MÄTT.

- **AI Team V6 steg 09 (2026-10-19):** opt-in decision trace klassar nu källframe-identitet som `AMBIGUOUS` när flera olika sparade stream/sequence-par delar samma source timestamp; den tidigare timestamp-only overwrite kunde annars felaktigt ange sista ramen som `AVAILABLE`. Syntetiskt regressionstest reproducerade felet före ändring och fokuserade trace-/provenienssvit passerade efteråt. Ingen selector/emission eller fysisk accuracy påverkas/verifieras; runtime-frekvens för duplicerade timestamps är okänd. Se RUN_DIR `STAGE_09_REPORT.md`.

## Decision-trace timestamp field contract — 2026-10-19

`candidate_ledger.tracks[].source_observation_timestamp` preserves the raw
candidate `timestamp` field state. `source_frame_ids` may use `source_frame_ts`
only as a fallback for the exact saved-frame identity join; that fallback does
not rewrite the observation timestamp. The opt-in trace labels this distinction
explicitly. A synthetic regression test covers null raw timestamp plus available
fallback timestamp. This is diagnostic provenance only; no XY, selection or
emission behavior changes, and no physical accuracy was measured.
