# Hit-detection focus — research round 2026-11-25

Question asked independently (same brief, no conclusions given) to Codex, agy and Grok, plus Claude's own
review of the real-shot data. Brief: scratchpad copy of the facts in CURRENT_STATE.md, the miss analysis,
can_real_20261121/22, hole lab 20261122 and today's Snowmen real round
(`/data/skjutbana/evaluation_runs/snowmen_realshots_20261125/`).

## Kort på svenska

Alla är överens: det som håller oss tillbaka är inte klassificeraren, utan att vi **inte ser** alla riktiga
hål och att vi **inte kan spela upp** missarna i efterhand. Ordning:

1. **Varje riktig omgång ska gå att spela upp och få facit automatiskt.** Inspelning runt varje skott och en
   vit tavelbild före och efter omgången; programmet hittar de nya hålen och jämför med vad motorn sa.
2. **Mät vad kameran faktiskt kan se** (svaga skåror, färger, sliten papp) och prova den enda blixten på
   riktiga skott för "exakta" spel.
3. **MIN_CORE 0.10** som en enda frusen hypotes, med riktiga skott inklusive bom.
4. **Skåror/avlånga hål**: bara om inspelningar visar att hålet syns men aldrig föreslås.
5. **Tid, kalibrering och leverans** hela vägen skott → händelse → poäng.

Sluta: jaga syntetiska topplistor, ge den inlärda modellen makt, finslipa den gamla 1-bildsvägen,
trimma på projicerade prickar (de används bara för att testa kedjan).

## Real-shot record so far (board-verified, all small samples)

| Session | Shots on target | Awarded correctly | Wrong | False | Notes |
|---|---|---|---|---|---|
| Can 11-21 | 17 | 9 | 0 | 0/3 misses | contrast limited |
| Can 11-22 r1-6 | 19 | 8 (rule) / 11 (v6 shadow) | 0 | 0/27 | dark/red cans, CO2 weak penetration |
| Ljusjakten 11-22 | 10 | 9 | 0 | 0 | bright background |
| PANG 11-22 (2 rounds) | ~19 | 15 | 0 | 0 | 2 lost to MIN_CORE |
| Snowmen 11-25 | ~11-14 | 8 | 0 | 0 | 2-4 likely missed, faint slits; unrecorded |

Roughly 60-85 % depending on background; **0 wrong / 0 false in every session** (no proof of zero risk:
~300 independent clean opportunities are needed for a ~1 % upper bound).

## Consensus priorities (ranked)

1. **Replayable, self-labelling real sessions.** Always record the shot window (camera ring + audio + frozen
   regions + calibration + decision trace). Bracket each round with neutral white board images
   (before/after, or every 5-10 shots during an explicit pause, never during play) and let a tool list new
   holes and match them to shot IDs/awards. Unknown stays unknown, never "miss". Gain: no direct %, but every
   later hypothesis becomes testable on real holes. (Codex #1, agy #1, Claude.)
2. **Observability ceiling + real-shot precision flash.** Classify every loss as invisible / visible but not
   proposed / proposed but rejected / mapping / delivery. Test the single flash (EXACT games) on 20-30 real
   shots. If a hole is clear in the neutral image but absent in gameplay frames, stop threshold work for that
   stratum. (Codex #2, agy #3.)
3. **MIN_CORE 0.10** as one frozen hypothesis: paired replay 0.15 vs 0.10, then fresh physical session with
   outside-target shots and false audio. Evaluate the whole acceptance rule (there is also an
   isolated-peak branch). (Codex #3, agy #2.)
4. **Slit-compatible evidence** only where recorded truth shows visible-but-unproposed holes; kill if nuisance
   candidates grow. (Codex #4, agy #2.)
5. **Timing / settle / mapping / delivery.** Plot residual vs time 0..1.5 s after real shots (is +350 ms
   enough?), check calibration drift over a session, trace one shot → one event → one award; audit flash
   fallback (held ordinary hits released after a failed flash could reach the unsafe legacy path).
   (Codex #5, agy #4-5.)

## Stop / de-prioritise
Synthetic leaderboard chasing; authority for the learned peak model (needs ~200-300 diverse real shots);
patching the legacy 1-frame path (replace it); latency work below the accepted 1-2 s; render masking until
recorded nuisance losses justify it; scalar sweeps.

## Risks named
Re-hits leaving no new damage; paper movement and wear (old holes/flaps near new ones); DLP/rolling-shutter
interaction with a single flash; correlated sessions (split by whole session, keep later sessions as holdout);
pellet/gun variation (CO2 slits vs air-rifle discs); tiny samples.

## Raw answers
Kept outside the repo: `/data/skjutbana/evaluation_runs/research_focus_20261125/` (codex.md, agy.md, grok.md, brief.md).
