# Live verifiering: spel och salvor med svart bakgrund, 2026-12-04

Projektorn var på. Kamerabilder granskades och sparades; markörkalibrering och
kamerans dot-grid genomfördes. Användarens `allow_black_background=true` behölls.
Testet använder projicerade mörka prickar och injicerade ljudtoppar genom den
vanliga kameravägen. Det är INTE nya mätningar med riktiga pappershål/CO2-skott.
Detektorns acceptanströsklar och spelens träffregler ändrades inte.

## Enkelskott och ljudkontroller

Sex testprickar och två ljudkontroller per spel. För OBJECT-spel jämfördes även
råloggens faktiskt beslutade objekt-ID med testets mål. Gamla harness-summeringens
`obj_WRONG` berodde på att dess resultatrekord saknade ID, inte felaktiga spelbeslut.
De tidigare filerna har inte skrivits över; korrigerad läsning ligger separat.

| Spel | Rätt testpunkt / giltiga försök | Ljudkontroller med falsk spelträff |
|---|---:|---:|
| Skjutbanan | 6/6 | 0/2 |
| Shoot/don't shoot | 5/6 | 0/2 |
| Ballonger | 2/6 | 0/2 |
| Kompetensprovet | 6/6 | 0/2 |
| Burkspelet | 6/6, rätt objekt-ID i samtliga | 0/2 |
| Snögubbar | 6/6, rätt objekt-ID i samtliga | 0/2 |
| PANG, separat redo-kontrollerat pass | 6/6 | 0/2 |
| Dart | 5/6 | 0/2 |

PANGs första generiska pass var inte en giltig sexskottsmätning: ett skott kom
före redo-läget och två efter femskottsrundans slut. Alla tre giltiga målskott gav
OBJECT_HIT. Omprovet valde tio skott och väntade på `phase=live` före varje försök;
sex målskott och två kontroller fick då var sitt svar. Punktavvikelse 0.02–1.12 px.
I burkspelet 0.59–1.15 px, snögubbar 0.37–1.30 px.

`appStatus` har kompletterats med ett skrivskyddat `game_phase` för att testverktyg
ska kunna skilja väntan, spel och avslutad runda. Det ändrar inga beslut.
Första passets app laddades före detta tillägg; salvopasset och PANGs omprov efter.

### Skyttegravens egen kameraväg

Det generiska verktyget kan inte bedöma spelets separata flamdetektering. Ett nytt
riktat pass startade därför 3D-spelet med dess befintliga test-aim-dump, inväntade
`reference_ready` och placerade tre testprickar vid fienders aktuella torso-sfärer.
Två mellanliggande försök hade bara ljud, ingen ny prick.

- Kameran hittade 3/3 nya prickar: HOLE, punktfel 0.3, 0.8 respektive 0.5 px.
- Två ljudkontroller gav NO_HOLE och BOM, inga falska fiendeträffar.
- Spelet gav en TRÄFF. Första pricken avvisades som `outside_frozen_spheres`,
  tredje som `occluded`. Kamerafynd är inte automatiskt en fiendeträff.
- Testets aktuella torso-sfär bevisar inte synlig yta i den återspolade frusna
  skottbilden. Det första fallet behöver ett framtida test med stabil pose eller
  bildhistorik, innan det kan klassas som ett spelfel. Skymd torso är heller inte
  positiv träffgrund. Ingen koordinat flyttades för att passa en fiende.

Detta verifierar HOLE→3D-bedömning och kontrollerna, inte 3/3 fiendeträffar eller
salvostöd i Skyttegraven. Den använder fortfarande sin egen integrationsväg.

## Salvoskuggan: dubbel- och trippelskott

Per spel: fyra dubbla serier (8 prickar), tre trippla (9 prickar) och två dubbla
ljudkontroller. Resultat nedan är råa A35-kandidater från skuggan, med samma
fördefinierade 3 game-px-tolerans och en-till-en-matchning. Ingen salvoskugga delar
ut poäng. OBJECT-utökningen var uttryckligen testaktiverad; PANGs shadows-off
respekterades och Skyttegraven ingår inte i denna generiska salvväg.

| Spel | Dubbel: rätt/8 | Trippel: rätt/9 | Extra kandidater i målserier | Falska kandidater på ljudkontroller |
|---|---:|---:|---:|---:|
| Skjutbanan | 8 | 9 | 0 | 0 |
| Kompetensprovet | 7 | 7 | 0 | 0 |
| Shoot/don't shoot | 7 | 8 | 0 | 0 |
| Ballonger | 7 | 9 | 1 | 0 |
| Burkspelet | 8 | 7 | 4 | 0 |
| Snögubbar | 8 | 9 | 14 | 4 |

Alla 42 planerade målserier hade ett skuggresultat. Avsikten var 0.30 s mellan
skotten. Faktiska peak-avstånd sparades separat: inga nådde JOIN_S=1.0, men en
lucka var 0.9905 s och andra upp till 0.4774 s. Tabellen får därför inte beskrivas
som enbart verifierade 0.30-s-tripplar. Ingen tidsgräns justerades för testresultatet.

Befintliga filter återutvärderades på samma logg, utan tröskeländring:

| Spel | Råa rätt/17, falska inklusive kontroller | Bara motion=False | Antalsveto + motion=False |
|---|---:|---:|---:|
| Skjutbanan | 17, 0 | 17, 0 | 17, 0 |
| Kompetensprovet | 14, 0 | 14, 0 | 14, 0 |
| Shoot/don't shoot | 15, 0 | 15, 0 | 15, 0 |
| Ballonger | 16, 1 | 5, 0 | 5, 0 |
| Burkspelet | 15, 4 | 1, 0 | 1, 0 |
| Snögubbar | 17, 18 | 17, 0 | 7, 0 |

Detta är kandidatåterutvärdering, inte ett nytt spelbeteende eller full replay.
Resultaten i reaktiva spel varierar mellan testpass; det tidigare D/E-passets
sämre utfall finns kvar i övertagningsrapporten. Inga filter promoverades till
poängbeslut. Oförändrad bild genom hela salvfönstret är fortsatt en förutsättning.

## Kamera och prestanda

Kamerans sparade femsekundersprov låg oftast på ungefär 25 fps, men inte alltid:
burkspelet hade ett prov på 20.8 fps och PANG 12.8 respektive 23.6 fps, med största
kameragap 263.3 ms. Det finns alltså fortfarande belastningsproblem att utreda.

I salvopassets aktiva intervall (exklusive senare PANG-omprov): 46 loopstopp över
150 ms, max 2325.8 ms; RSS max 8729 MB; 54 skuggarbeten, median 237.9 ms, max
961.0 ms. Ingen matchad shadow-on/off-jämförelse gjordes här, så dessa värden
visar varken att skuggan orsakar stoppen eller att den saknar kostnad.

Alla testappar och sekventiella testskript avslutades. Inställningsfilen är lokal
som tidigare och ska inte checkas in. Efteråt passerade 78 selftests (7.525 s),
inklusive salvo-, objekt-, replay-, facit-, scorer- och desktopkontroller.

## Sparat underlag

Lokalt under `/data/skjutbana/evaluation_runs/`, inga råa artefakter i Git:

- `games_verify_20261203/V6_black_background_20261204/`: alla nio första spelpass,
  camera_observations, kamerabilder, originalsummary och `verified_raw_summary.json`,
  inspelningar/audits, bevarade Skyttegravsloggar före/efter och testskript.
- `burst_live_20261204/F_black_background_shadow_on/`: sex salvo-spelpass,
  plan, logg, kamerainspelning, `actual_peak_gaps.json` och `measured_costs.json`.
  Samma app körde PANGs omprov efter salvopasset, varför kostnadsintervallet
  begränsas uttryckligen och slutlig logghash används.
- `burst_black_background_20261204_score_final/report.json`: fullständiga råa
  och filtrerade kandidatsiffror, indatahashar och täckning. Den tidigare
  `...score/`-katalogen är ett tidigare snapshot av loggen.
- `pang_ready_black_20261204/`: åtta fas-kontrollerade försök, resultat och bilder.
- `trench_aim_black_20261204/`: riktat 3D-pass, trials, shots, app/bridge-loggar,
  kamerabilder och inspelning. Testläget ändrade bara aim-dump/muskopplingen.

Äldre baselines är bevarade. Det äldre externa score.py klarar inte extra JSON-
metadata i run-katalogen; den nya scorer-modulen läser uttryckligen plan+applogg.
