# Salvoskugga: återupptaget arbete 2026-12-04

## Utgångsläge och vad som faktiskt var färdigt

Övertagandet började på dev, HEAD `d97a102a`. Facitregeln (76 → 80 tilldelade
hål, inga äldre ändrade) var redan incheckad där; bildgenomgången är den tidigare
körningens rapport, inte en ny fysisk verifiering här. `dd42d53d` lade den ritade
skottgenomgången i TODO: den byggs inte nu. `7f67383a` slog på den tidigare
whole-viewport-skuggan efter dess mätning. CO2-ljusning och svag-kärna-loggning
var också redan incheckade. Varken facitjobbet eller några vänteskal körde längre.

Lokalt låg tre oincheckade arbetsfiler: burst_shadow, dess selftest och
object_hit_v2223. De utökade insamlingen till OBJECT-spel och tolererade en medlem
utan koordinatmappning. `content/ai/settings.json` var redan lokalt ändrad och
lämnas utanför versionshanteringen. Befintliga ändringar har bevarats.

## Fortsatt arbete

- Granskade det befintliga testpasset D och körde om burkar och snögubbar med
  projektorn, i ett nytt E-pass. Bara projicerade testprickar och syntetiska
  ljudtoppar, inga riktiga skott/pappershål. Automatkalibreringen hittade 24
  markörer, så detta var en fungerande projektor-/kamerakedja.
- Rättade att OBJECT-snapshots saknade scenidentiteten som skuggan jämför.
  Scenbyte ska avbryta även när en snapshots mappning saknas.
- Den nya OBJECT-utökningen kräver nu `SKJUTBANA_BURST_OBJECT_SHADOW=1`.
  Den äldre whole-viewport-skuggans default ON är oförändrad. Globalt shadow-off
  eller spelets `detectors.shadows=False` gäller fortfarande. PANG får ingen
  ny aktivering. Ingen salvo ger poäng och inga live-acceptanströsklar ändrades.
- Lade till en reproducerbar, skrivskyddad scorer: `automation.burst_shadow_score`.
  Den använder en-till-en-matchning inom samma 3 game-px-tolerans som det tidigare
  skriptet, räknar även uteblivna resultat och skiljer okänd rörelse från statisk.
  Antalsveto prövas på alla kandidater FÖRE eventuell rörelsefiltrering. A35 och
  A35+B räknas separat. Rapporten innehåller indatahashar; nya utdatakataloger krävs.
- Tillfogade regressionstester för de nya scorerfallen, scenbyten och opt-in.

## Resultat: sparade kandidater mot projicerade testprickar

A35, korrekta/falska kandidater; ljudkontroller visar antal falska kandidater.
Detta är återutvärdering av loggade kandidater från livepass, inte full replay
med ändrat beteende och inte fysisk pappersaccuracy.

| Pass / filter | Dubbla (16 prickar) | Trippla (18 prickar) | Ljudkontroller (4 försök) |
|---|---:|---:|---:|
| D rått | 15 / 16 | 3 / 0 | 7 |
| D antalsveto | 7 / 0 | 3 / 0 | 0 |
| D rörelse=False | 6 / 0 | 3 / 0 | 0 |
| D båda | 0 / 0 | 3 / 0 | 0 |
| E rått | 16 / 15 | 11 / 7 | 11 |
| E antalsveto | 8 / 0 | 5 / 1 | 0 |
| E rörelse=False | 7 / 0 | 9 / 0 | 0 |
| E båda | 0 / 0 | 3 / 0 | 0 |

D saknar resultat för 5 av 6 planerade trippelförsök, E för 2 av 6.
I E är två burk-trippelförsök inte snabba tripplar: motorns faktiska
andra→tredje peak-avstånd var 1.055 respektive 1.039 s, över JOIN_S=1.0.
Harnessens synkrona testShot-anrop och appens belastning kan fördröja dessa;
planerat 0.3 s mellan kommandon bevisar inte faktiskt peak-avstånd.
De övriga fyra E-tripplarna hade avstånd kring 0.3 s. JOIN_S ändrades inte.

E:s skuggarbetare: median 700 ms, max 889 ms; hela passet hade 62 loopstopp
över 150 ms och max RSS 8855 MB. Ingen ny matchad on/off-mätning gjordes för
OBJECT-utökningen: detta bevisar INTE att skuggan orsakar stoppen eller är
kostnadsfri. Därför kvarstår separat opt-in. Testappen avslutades efter passet,
så en testinstans med särskild inspelningskonfiguration lämnas inte kvar.

## Underlag och reproduktion

Under `/data/skjutbana/evaluation_runs/` (lokala artefakter, inte incheckade):

- `burst_live_20261204/D_object_games_shadow_on/`: tidigare oförändrat testpass.
- `burst_live_20261204/E_object_takeover_shadow_on/`: nytt pass, plan, applogg,
  stallspår, RSS och källinspelning.
- `burst_takeover_20261204_D_r2/report.json`: D inklusive återställd JSON-post där
  annan tråd skrivit efter JSON på samma rad. Första strikta parserprovet D
  underskattade med en prick och ska inte användas som slutresultat.
- `burst_takeover_20261204_E_final/report.json`: E med slutlig indatahash.

```sh
python3 -m automation.burst_shadow_score \
  /data/skjutbana/evaluation_runs/burst_live_20261204/E_object_takeover_shadow_on \
  --output /data/skjutbana/evaluation_runs/EN_NY_KATALOG
```

Verifiering efter ändringarna: 65 selftests passerade (7.350 s), inklusive
facit, salvoanalys, insamling, objektväg, replay och nya scorerfallen.
Python-kompilering och diff-whitespace-kontroll passerade.

## Slutsats och nästa steg

Båda föreslagna vetona tar bort de falska kandidaterna i dubbelserierna men också
alla korrekta. Det är ingen lösning för poängdelning. Det behövs en explicit
identitet-/stillhetskontrakt för renderat innehåll genom hela PRE/POST-fönstret,
eller en separat testad fryst salvfas, innan integration i spelens regler.
Räknat antal och rörelseveto är aldrig positiva bevis på ett hål.

Nästa mätning bör kontrollera faktiskt peak-avstånd och köfördröjning samt jämföra
OBJECT-skuggan på/av i samma reproducerbara spelupplägg. Detektorhypoteser och
mätkod ska fortsatt ändras separat. CO2-skuggornas precision kräver fortfarande
oberoende facit från riktiga pappersskott; inga sådana nya data samlades här.
