# Fördjupade kamera-/projektorprov — 2026-12-04

Fortsättning på liveverifieringen, med F9 prioriterad när Jimmy bad om det.
Prickar och ljudtoppar är syntetiska; kameran och projektorn är riktiga. Inga
sådana data har lagts till som riktiga kulhål. Inga detektortrösklar, koordinater
eller poängregler har ändrats. F9:s skyddade väntan är en separat ändring i
fotograferingsflödet, beskriven i F9_REAL_HOLES_2026-12-04.md.

## Underlag och giltighet

Allt finns i nya kataloger under
`/data/skjutbana/evaluation_runs/camera_investigations_20261204/`.
Ett första pilotpass behöll kalibreringen men upptäcktes inte återställa det
kalibrerade fönsterläget när automatkalibrering var avstängd. Det gav bland annat
en falsk kandidat vid en projektionskant. Piloten är bevarad med LIMITATIONS.txt
men används inte som en giltig kalibrerad accuracy-/kausal prestandamätning.
Dess kontrastdel avbröts dessutom av att analysverktyget läste en PNG under
pågående skrivning. Omprovet läser bara färdigskrivna bilder.

De korrigerade passen ligger i `r2/`. Varje appstart återställde den sparade
fönsterpositionen och klarade 20/20 oberoende geometripunkter före spelproven,
med maxfel under 3 game-px enligt fördefinierat kontrollkrav. Kontrollerna
ändrade inte kalibrering eller detektor. Jimmy kan ha passerat tavlan ibland;
operatörsnoten är sparad. Ingen kandidat har uteslutits som personpassage enbart
på den uppgiften. Ett granskat pilotfall låg vid bildkanten, inte vid ett nytt
hål, och ingen person syntes i de två granskade bilderna.

## Skugga på–av–av–på

Burkar och snögubbar kördes med samma kommandosekvens: åtta sekunders väntan utan
prickar/toppar, dubbla ljudkontroller, en riktig testprick, ytterligare två par
ljudkontroller. Aktivt intervall, exklusive appstart/geometrikontroll:

| Pass | Skugga | Loopstopp >150ms | Största stopp | Max RSS |
|---|---:|---:|---:|---:|
| paired_0_1 | på | 16 | 588.0ms | 8630MB |
| paired_1_0 | av | 15 | 465.2ms | 8805MB |
| paired_2_0 | av | 12 | 464.1ms | 8570MB |
| paired_3_1 | på | 17 | 427.6ms | 8575MB |

Spelutfallet var detsamma: avsedda målobjekt träffades och ljudkontrollerna gav
inte spelpoäng. De gamla harness-etiketterna kan skilja sig genom diagnostiska
legacy-HitEvents; spelens OBJECT-beslut och loggade spelutfall granskades separat.

Viktig begränsning: trots SKJUTBANA_SEED=7 använder dessa spel egen oseedad slump.
Initiala objektpositioner och därmed valda målkoordinater skilde sig mellan
passen. Detta är samma arbetssekvens i ABBA-ordning, INTE bitidentiska scener
eller en strikt matchad kausal kostnadsjämförelse. 33 stopp med skugga mot 27
utan över två pass vardera bevisar varken orsak eller kostnadsfrihet. Huvudloopen
har problem i båda lägen. Ingen defaultaktivering av OBJECT-utökningen gjordes.
Nästa kausala profilering behöver reproducerbara layouter och jämförbara bilder.

## Reaktioner och ljudkontroller

`reactive_nulls/`: tre serier per spel, varje serie EN ny testprick följd av två
ljudtoppar utan nya prickar (cirka0.3s mellan kommandon), sedan kontroll med gamla
märken kvar. Enheten är hela serien: testShotResults kan registrera det första
märkesbeslutet på det senaste ljudkontrollanropet och kalla det false_award.
Den etiketten bevisar inte en falsk spelträff. Samma problem gav no_output på
mål-anropet trots ett senare legitimt beslut om dess prick.

Salvoskuggans oordnade A35-kandidater mot seriens kända nya märke:

| Spel | Nya prickar funna /3 | Extra kandidater i reaktionsserier | Kandidater på efterföljande kontroll utan nytt märke |
|---|---:|---:|---:|
| Burkar | 1 | 6 | 0 |
| Snögubbar | 3 | 14 | 4 |
| Ballonger | 3 | 1 | 0 |

En burkserie saknade publicerat skuggresultat. Detta är loggad kandidatåterutvärdering,
inte ändrat spelbeteende eller full replay. Befintliga rörelse-/antalsvetoer tar
bort både falska och riktiga kandidater. Resultatet stöder att en stabil fryst
salvfas/identitetskontrakt behövs före poäng, inte en lösare träffregel.
Exakta tabeller och indatahashar: `r2/reactive_nulls_score/report.json`.

## Ekon, gamla märken och femskottsserier

`stress_echo_series_edges/` hittade fem av fem lägen i båda statiska spelens
femskottsserier, samt två av två i dubbelskotten. Ljudkontroller med gamla
prickar kvar gav inga nya salvoskuggkandidater. Ett inledande eko-försök i AK
var svagt, varför bakgrund och timing därefter separerades i ett omprov.

`echo_same_point/`: på SAMMA punkt (100,180), med prickarna borttagna och två
sekunders stabilisering mellan försöken:

- Skjutbanan: enkelskott och ett skott med0.25s eko gav korrekt vanlig träff.
- AK: enkelskott gav vanlig träff, med0.25s eko avstod den vanliga vägen.
- Salvoskuggan hittade exakt ett läge i ekoförsöket i båda spelen, inga extra.
- Bara ljud + eko med gammalt märke kvar gav ingen ny kandidat/träff.

Detta är förenligt med spelens olika deklarerade parningsfönster (AK prioriterar
snabba serier). En punkt med två ljudtoppar är inte bevis på två kulhål. Hålens
ordning får inte härledas ur kandidatstyrka eller ljudtopparna.

Kantproven (6/752 i x,90/570 i y) finns i samma stresskörning. En del avstods;
full bild-/synlighetsgranskning av alla kantfall återstår. De är inte certifierad
100% kantaccuracy. Punktvalet i de vanliga kontrastbilderna gav bara tillräckligt
jämna ljusa ytor i de fördefinierade mörkhetsklasserna. Därför kan inget resultat
för helt svarta jämna ytor påstås, även efter den separata presentation-only-armen
med COLORSAFE=off. Det är en täckningslucka, inte ett grönt mörkerprov.

## Tätare och stegrande grupper (Jimmys tillägg)

`cluster_bursts/`: varje fall började med borttagna gamla testmärken och två
sekunders stabilisering. Riktiga detektorn fick inte veta gruppmönstret.
Radien på ritad prick var2 game-px. En serie per spel/fall; inga nya trösklar.

| Grupp | Skjutbanan | AK | Extra A35-kandidater |
|---|---:|---:|---:|
| Fem separata,25px steg | 5/5 | 5/5 | 0 |
| Fem nära,8px åt sidan och3px upp | 5/5 | 5/5 | 0 |
| Fem delvis ihopgående,4px åt sidan och2px upp | 2/5 lägen | 2/5 lägen | 0 |
| Tre nära,0.2s avsett intervall | 3/3 | 3/3 | 0 |
| Fem nära men oregelbundna | 5/5 | 5/5 | 0 |
| Fem utspridda över olika bilddelar | 5/5 | 2/5 | 0 |
| Fem ljudtoppar med gamla märken kvar | 0 nya | 0 nya | 0 |

Den ihopgående gruppen bildar EN sammanhängande svart komponent i samma
pygame-mask som testverktyget ritar. Fem skott ger därför inte nödvändigtvis
fem separerbara visuella märken. Två kandidatlokaler är inte bevis på exakt två
fysiska kulhål. Multipliciteten är okänd; detektorn får inte gissa fram ytterligare
hål med hjälp av stegringen. Utspridda AK-märken behöver granskning av de olika
bakgrundernas synlighet. Detta är små prov på projicerade märken, inte uppmätt
prestanda på verkliga täta CO2-hål.

Detaljer: `r2/cluster_bursts_score/report.json`, `case_geometry.json` och
`rendered_mark_topology.json` i spelkörningen. Faktiska peak-tider finns i
resultat-/skuggloggarna; kommandons avsedda intervall är inte exponeringstider.

## Skyttegravens bildsynk

Ett första synkprov innehöll ett felaktigt aim-fall utanför skärmen och ett
historikfall utan kvalificerat mål; de räknas inte som detektormissar. Vid
omprovet filtrerades aktuella OCH historiska torso-punkter till synlig bild,
begränsad storlek och måttlig rörelse, med olika fiender för försöken.
Det aktuella målet gav kamera-HOLE med0.1px fel och spel-TRÄFF. Inget kvalificerat
historikmål hittades inom tidsgränsen. Ljudkontrollen gav NO_HOLE/BOM.
Därmed är historik-vs-nutidsjämförelsen fortfarande INTE verifierad. Omprovet
ligger i `trench_sync_validated_retry/`; ett avbrutet mellanförsök är märkt
DEFERRED_FOR_F9 och saknar slutsats.

## Kod och kvarstående arbete

F9-fixen återanvänder BoardAudits väntemekanik; ingen ny detektor eller parallell
facitauktoritet infördes. De ofärdiga burständringarna och lokala AI-inställningen
från tidigare arbete är bevarade. Inga råa inspelningar ligger i Git.

Fortsatt prioritet: riktiga inspelade skott med före-/efterbilder och granskade
etiketter mot200; täta riktiga kulhål inklusive sammanfallande märken; stabil
salvfas för reaktiva spel; samt ett kontrollerat stillastående mål för 3D-synk.
Skuggans fynd ger fortsatt inga poäng och OBJECT-utökningen är opt-in.
