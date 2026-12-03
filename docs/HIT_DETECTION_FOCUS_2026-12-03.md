# Träffdetektion — rådslag 2026-12-03 (20 Claude-agenter + Codex, Grok, Antigravity, debattpanel)

Fråga: hur når vi 95–100 % generell träffdetektion med 0 fel / 0 falska, och hur hittar vi 4,5 mm stålkulor (CO2) bättre?
Underlag (utanför repo): `/data/skjutbana/evaluation_runs/research_hitrate_20261203/`
(`brief.md`, `lenses/*.json` = 20 agenter med var sin infallsvinkel, `external/{codex,grok,agy}.md`,
`clusters.md` = 28 idékluster, `debate/critic_*.json` = 5 kritiker: fysiker, statistiker, ingenjör, stålkulespecialist,
djävulens advokat). Egna kontroller: `jpeg_quant_20261203/`, `unconfirmed_awards_20261203/`, `focus_sweep_20261203/`.
Inget här är en uppmätt förbättring av träffsäkerheten; det är prioriterade hypoteser + några kontroller.

## Nya fakta som rundan hittade (verifierade i data/kod)

- **Stålkulehål är tvådelade, inte bara mindre:** 18 nov (ny papp, still bild, exakt facit): CO2 5/11 tydliga
  (core 0,10–0,17), 6/11 svaga (core 0,02–0,06, bucklor/revor där papperslamellerna viker sig in), luftgevär 9/9
  core 0,16–0,33. Hålen syns inom 1–2 bilder och är sedan oförändrade ≥ 12 s (24/24) — att vänta längre hjälper inte.
  CO2-hål når platå 0,15–0,45 s (luftgevär 0,10–0,15 s). Skåror upplöses inte av kameran (avlånghet som luftgevär).
- **Facit är blint för just stålkulorna:** tavelfotots tröskel (HOLE_THR 8) ser inte svaga BB-hål; CO2 hamnar som
  "okänd" 14/39 mot luftgevär 0/40 och faller ur nämnaren. Syntetiska CO2-hål (stamps) är filtrerade/klippta
  (dipoler bort, D ≥ 0) och liknar luftgevärshål. Inspelningen 18 nov (15 exakta CO2-hål + 6 tomma magasin) ingår
  inte i utvärderingen.
- **På sessioner med exakt facit är objektvägen redan ~91 %** (58/64); de 77–79 % drar ned av burkhelgen 21–22 nov
  utan exakt hålposition. Sessionskorrelerat konfidensintervall för 77/100: 0,63–0,89.
- **Kameran:** fokus låst på 1 (skala 1–1023, standard 240, koden skriver 0 — aldrig inställt för tavlan);
  skärpa 4, motljuskompensation 7, gain 0, gamma 100 aldrig satta av koden; nätfrekvensfilter 60 Hz (nätet 50 Hz);
  ingen JPEG-kvalitetsinställning; tavlan upptar ~11 % av bilden (~1,5 px/mm). "Osynligt under grå 48" är delvis
  kamerans svartklippning (tavla Y 4,7 vid grå 48), inte bara fysik.
- **JPEG:** kameran byter kvantiseringstabell (kvalitet ~q50–q85). Egen kontroll på 99 riktiga träffar: byte mellan
  före/efter 8 fall, 7 rätt → ingen synlig förlustkälla. Nivån är mest per session; burkspelet 21 nov
  DC 5: 8/10 mot DC 10–13: 4/7 (litet n).
- **Skydd mot falska:** en riktig bom hade en hålliknande kandidat i ett mål med s 12,1 (> 11), räddad bara av
  kvottestet mot bommens synliga hål. Syntetiska "null" (max s 8,4–8,9) är för optimistiska; på mörka partier
  (grå 40–52) når skottfria bildpar s 22,8–26,3 → där är det kärngränsen ensam som spärrar.
- **17 utdelade träffar som tavelfotot inte kunde bekräfta (egen genomgång):** 0 tecken på falsk/fel träff från
  objektvägen. 4 legacy-träffar 11-25 (gamla vägen) utan hål; 2 parasoll + 1 flaskhals + 3 dart = riktiga hål som
  facit missade (flaskhalsen avgjord med steg-och-håll: kvoten 0,988 → 0,92 exakt +0,14 s efter skottet, stabil);
  4+1 sammanflutna hål; 1 utanför tavelmasken; 1 legacy-händelse vid PANG-start (ingen PANG-poäng).
- Övrigt: förutsagd-kamerabild-studien 11-25 var negativ (brief missade det); `led_test.py` har en hårdkodad
  enhetsnyckel i en spårad fil; hit_freeze (hit-stop) finns byggd men bara ballonger använder den.

## Panelens rangordning (5 kritiker, röster + medelpoäng)

| # | Kluster | Varför | Kostnad |
|---|---|---|---|
| 1 | **C01 Lokalt ljusvittne vid avstående** — tänd bara målet/kandidatprickarna (neutralt ljus, 2–4 bilder) när objektvägen avstår, jämför med rundans start-tavelfoto; dela ut bara om det nya hålet sammanfaller (≤ 2–3 px) med skottets egen mörkning | Mekanismen är bevisad (PANG 5/5, ballong 9/10, SNR 0,2 → 41 på samma hål). Ersätter den grå randen med en liten lapp. Alla 5 kritiker hade den i topp 5 | 1–2 dagar (återanvänder illum_assist), synlig lapp, ~1 s |
| 2 | **C25/C26 Facit och utvärdering** — oberoende facit, CO2-stratum, vapen per runda, förseglad holdout | Utan det kan ingen CO2-förbättring mätas; nämnaren är snedvriden | ~0 kr, procedur + lite kod |
| 3 | **C05/C06 Tavlans uppbyggnad för BB** — svart kärna/vit yta (t.ex. passepartout-kartong ~1,5 mm, svart genomgående) så kulan stansar i stället för bucklar och hålet blir svart | Enda spaken som ändrar själva hålet; ingen risk för falska | 20–300 kr, 20 min A/B |
| 4 | **C09 Kamerans inställningar** — svartnivå/gain/motljuskomp., skärpa (C12 fokus: *prövat samma kväll, fokusreglaget gör ingenting — fast fokus*) | Gratis, påverkar varje hål; ny baslinje krävs | 30 min med projektorn + riktiga hål |
| 5 | **C13 Nollkalibrering** — kör regeln på tusentals skottfria fönster / flyttade mål för en uppmätt falsktakt | Krävs innan någon grind sänks mer | CPU, natt |
| 6 | **C07 Skyttepraxis för CO2** — ≤ 8–10 m, varma patroner, byt före sista fjärdedelen, inga snabbserier, lappa med papper (aldrig tejp) | Hål som inte finns kan ingen detektor hitta; gratis | 0 kr |

Även nämnt: C18 steg-och-håll i tid (billig fysikalisk diskriminator, avgjorde flaskhalsfallet), C15 svag-BB-läge
bara i still bild + steg-test (statistikern: först efter C13), C14 lokala brusgrindar, C23 hålregister för omskott,
C24 piezo/mikrofoner bakom tavlan (2–3 cm skiva som rumslig grind, 300–1 500 kr), hit-stop som allmän opt-in.
Lågt: temporalkodad belysning (±2–3 % är för svagt för CO2; Grok: stryk), riktade slitsfilter, tidigt beslut < 0,3 s.

**Stålkulor, topp 3:** tavlans yta/bakgrund (C06/C05) → facit som ser BB (C25) → kamera/fokus (C12/C09);
gratis vid sidan av: skyttepraxis (C07).

**Saknades i alla 28 kluster (3 kritiker oberoende):** kamera-oberoende facit — numrera arken, och när du byter
papper: fotografera/skanna varje skjutet ark i genomlysning (fönster/ljusbord) och med släpljus. Det ger exakt
position även för svaga BB-hål och för burkhelgens 18 träffar utan facit.

**Sluta:** validera CO2-gränser på dagens stamps; räkna tejp-/lågtrycks-/omskott som detektorförluster; jaga
"hål som öppnar sig"; slits-/riktade filter; den gamla 1-bildsvägen i spel som äger sina träffar (CPU, hack).

## Plan (i ordning)

1. ~~Fokussvep~~ gjort 2026-12-03 kväll (`focus_sweep_20261203/README.md`): fast fokus, ingen effekt. Samtidigt
   upptäckt: projektorn glider ~2 spel-px (≈ 3,4 kamerapx) de första minuterna efter påslag → kalibrera efter
   uppvärmning. Kamerainställningar på riktiga hål görs efter nästa skjutning (före lappning).
2. **Nästa skjutning:** vapen per runda + antal laddade kulor; CO2 från ≤ 10 m med varm patron; lappa med papper.
   Spara de skjutna arken (foto i motljus) innan du lappar.
3. **Bänk-A/B för tavlan:** halvt ark nuvarande / halvt svart-kärna-kartong, 10 CO2 + 5 luftgevär per halva.
4. **Offline:** CO2-stratum (18 nov) i utvärderingen; nollkalibrering; steg-och-håll som facit-hjälp.
5. **C01 i SHADOW** i PANG/burkspelet, sedan på riktigt om 0 falska i ~300 avståenden.
