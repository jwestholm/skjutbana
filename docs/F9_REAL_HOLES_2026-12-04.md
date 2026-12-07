# F9 och insamling av riktiga kulhål — 2026-12-04

## Gårdagens PANG-session är bevarad

Granskad session: `20261203T184046Z_bf09e4e8`, med foton under
`/data/skjutbana/board_audits/20261203/` och facit under
`/data/skjutbana/evaluation_runs/real_rounds/20261203T184046Z_bf09e4e8/`.

| Automatiskt rundslut | Upptäckta nya hål i tavelfotot | Nuvarande säkra skottetiketter |
|---|---:|---:|
| 19:43:03 | 4 | 3 |
| 19:45:06 | 5 | 2 |
| 19:46:58 | 5 | 4 |
| 19:49:48 | 6 | 4 |
| 19:52:42 | 4 | 2 |
| 19:57:45 | 4 | 2 |
| Summa | 28 kandidathål | 17 märkta skott |

Dessutom finns fem SEPARATA manuella F9-foton: 19:43:15, 19:45:14, 19:47:09,
19:49:56 och 19:52:49. Ingen av dessa skrev över någon tidigare bild. Varje
manuell bild togs efter det automatiska rundslutsfotot och jämfördes med den
bilden; därför gav den noll ytterligare nya hål. Det betyder inte att rundans
hål gått förlorade. Nattkoden identifierar behandlade foton per full fotosökväg,
inte en gång per programsession, och slår ihop alla rundfiler i sessionen.

De 28 är auditens kandidater, inte 28 automatiskt bevisade träningsetiketter.
17 har nu säker tidskoppling till ett skott. Resterande 11 är inte färdiga,
betrodda etiketter. Bland annat PANGs text ovanpå träffstället försvårade denna
koppling; morgonens tidigare ändring d97a102a återvann fyra etiketter. De fyra
är redan i rundfilerna. Vid granskningen hade den tidigare sammanslagna cachen
fortfarande 13 rader; nästa ordinarie fulla datasetbygge återskapar den från
samtliga aktuella rundfiler (17). Baselinefilerna har inte skrivits över här.
En separat, skrivskyddat härledd 17-raders sammanställning/inventering ligger i
`/data/skjutbana/evaluation_runs/f9_inspection_20261204/`.

Senaste färdiga nattliga modellrapporten före morgonens fyra återvunna etiketter
räknar **113 märkta riktiga träffar**, varav 76 med exakt facit och 37 endast
objektfacit, inte fem totalt. Rapport: `nightly_real/2026-12-04_023001/model/report.json`.
Utan att se exakt vilken indikator som visade fem går det inte att knyta just den
siffran till en specifik räknare. Den är inte programmets lagringsgräns.

## En faktisk F9-förlust hittades och rättades

Den gamla tangentvägen anropade `BoardAudit.request()` direkt. Under ett öppet
skott eller en annan fotografering nekades trycket (`unresolved_object_query`
eller `busy:white`) och kom inte tillbaka senare. Detta reproducerades live.

F9 använder nu den befintliga väntemekaniken:

- Ett tryck väntar tills den skyddade skottmätningen är färdig.
- Ett redan väntande automatiskt rundfoto behåller företrädet och ersätts inte.
- En manuell bild kan vänta; upprepade tryck medan samma begäran väntar slås ihop.
  När den är klar kan nästa tryck ge en ny separat bild.
- Väntan är begränsad till 30 s med en uttrycklig loggrad om den löper ut.
- Den direkta automationsmetoden `boardAudit` behåller sitt befintliga busy-svar.
- Hålregler, facittrösklar, skottkoordinater och poäng ändrades inte.

Liveprov i samma appsession före rättningen sparade efterföljande nya märken som
1 nytt hål, 1 nytt hål och sedan 0 utan nytt märke, i separata mappar. Ett tryck
under skottmätning nekades. Efter rättningen togs fotot automatiskt efter den
pågående mätningen utan nytt tryck, och dess nya testmärke sparades. Upprepade
tryck under fotografering gav väntande bild utan överskrivning.

Underlag: `camera_investigations_20261204/r2/F9_checks/` (före) och
`.../F9_queued_fix/` (efter), inklusive råa tangentloggar, checks och auditfoton.
Proven använde projicerade testmärken och separata audit-/inspelningsträd. De
räknas ALDRIG som riktiga kulhål till AI:n. CPU-regressionstest: 11/11 passerade,
inklusive väntan, automatisk prioritet, upprepade tryck, utgången väntan och
oförändrat direkt-API.

## Vägen till fler riktiga AI-exempel

F9 är ett tavelfoto, inte en knapp som automatiskt gör varje synligt hål till ett
nytt träningsskott. För exakt skottfacit behövs också före-bild, kamerasekvens och
skotttid. PANG fotar redan vid rundgränser när det startas med
`./start_real_session.sh`; flera rundor i samma programsession stöds.

Börja med en korrekt före-bild, behåll inspelningen på och låt rundfotona bli klara.
F9 kan komplettera dem. Nya tydliga märken på olika ställen ger bättre möjlighet
att koppla varje skott än upprepade skott genom samma befintliga hål. Ett märke
utan säker tidskoppling ska granskas, inte få en påhittad skottetikett.

AI-träning körs redan i SHADOW på det befintliga riktiga materialet. Gränsen 200
är ett av villkoren för att ens överväga liveanvändning; dessutom krävs bland
annat minst åtta märkta sessioner och bättre oberoende resultat utan fel i de
undanhållna sessionerna. 200 ensamt slår därför inte på en modell.
