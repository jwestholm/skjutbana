# Överlämning: CO₂- och burstdetektion — 2026-12-06

**Uppföljning 6 december.** Kamera och projektor har verifierats genom spelet,
nattens felande självtest passerar och tre syntetiska prickserier är klara.
Den sista kördes på nya positioner efter varmkalibrering. Se
[mätresultat och körkatalog i CURRENT_STATE.md](../CURRENT_STATE.md#projektor-kamera-och-syntetiska-prickgrupper-i-pang--2026-12-06).

## Uppdraget

Fortsätt det aktiva målet: håll `light_room_selftest` uppdaterat mot rummens
nuvarande system och förbättra CO₂-/burstträffdetektionen mot 95–100 %, med
reproducerbara mätningar och utan regression för luftgevär eller spel.

Arbeta vidare i befintlig arbetskatalog på `dev`. Den har många redan ändrade
och ocommittade filer från tidigare arbete. Bevara dem; gör ingen reset eller
staging av hela trädet. Checka inte in om inte användaren uttryckligen ber om det.
Följ `AGENTS.md`: nya mätningar ska vara separata från baslinjer, håll isär
offlinekörning, live-path-ekvivalent replay och fysisk validering. Ändra inte
detektorgränser utifrån samma data som användes för att hitta hypotesen.

## Verifierade rum- och burstarbeten

- `automation/light_room_selftest.py` har uppdaterats för authored/shared
  `HomeRoomArt`, synliga träffregioner, sönderfall av en enskild fönsterruta och
  legacy fallback. Senaste körning: **16/16 passerade**.
- `automation/burst_shadow_selftest.py`: **17/17 passerade**.
- `automation/burst_hits_selftest.py`: **6/6 passerade**.
- `automation/burst_shadow_score_selftest.py`: **4/4 passerade**.
- `automation/physical_capture_provenance_selftest.py`: **9/9 passerade**.

## CO₂-/burstläge och kända begränsningar

- Senaste vapenmärkta fysiska CO₂-materialet är fortfarande 22 positioner från
  två AR15-sessioner 18 november (15 + 7). Ingen ny märkt fysisk omgång har
  tillkommit. Körningar från 6 december använder redan inspelade sessioner och
  är inte nya träffdata.
- Kandidatskärmen `s>=19`, ratio `>=1.3`, core `>=0.03`, bipolar `<=1.8`,
  pre-level `>=35` är **SHADOW-only**. Den har visat lovande samma-data-resultat,
  men är inte oberoende validerad. Ingen produktionsgräns har ändrats.
- Burstens loose dark/bright-union fick 8/10 på de historiska CO₂-positionerna,
  men gav 11 extra kandidater i tre projicerade testgrupper och 13 kandidater i
  tre gamla-märken-kontroller. Den hypotesen är förkastad; installera den inte.
- Med `JOIN_S=.70` och experimentell A-only close täcktes 10/15 positioner i en
  CO₂-session i stället för 7/15; matchningen gick 4→5, men en extra kandidat
  var tvetydig och fem positioner missades. Den andra sessionen gav ingen
  bursttäckning av sina sju märkta positioner. Ingen livegräns ändrades.
- Ett nytt persistence-probe (`automation/co2_burst_persistence_probe.py`)
  jämförde PRE→A35 med PRE→nästa bursts PRE. Fyra korrekta och en omatchad
  kandidat var alla starkt bestående (spatial cosine 0.967–0.983). Beständighet
  ensam skiljer alltså inte kandidaten; använd inte den som veto. Rapport och
  reproduktionskommando finns i `docs/CO2_BURST_EVIDENCE_2026-12-04.md`.
- Rumssjälvtestet är omkört i nästa instans och passerade **16/16**; burst shadow
  passerade **17/17**.
- Ett read-only BGR-lokalsignalprobe (`automation/co2_channel_signal_probe.py`)
  fann minst 3 nivåers lokal mörkning i någon kanal för 18/22 märkta CO2-skottrader
  och 0/78 fasta kontrollpunkter i no-impact-fönster. Detta är inte detektorrecall
  eller falskpositivfrekvens: POST kan innehålla efterföljande skott, kontrollproverna
  är få och samma gamla sessioner ingick i tidigare utforskning. Fyra rader var
  fortfarande svagare än 3 nivåer. Ingen gate ändrad. Mätningen upprepas
  byte-identiskt och hashar komprimerade kamerafiler, index, sessionmetadata och
  facit. Detaljer och begränsningar finns i evidensdokumentet.

Viktig evidenssammanställning:
`docs/CO2_BURST_EVIDENCE_2026-12-04.md` och
`docs/PROJECTOR_BURST_FRONTIER_2026-12-04.md`.

## Ny nattlig körning 6 december

Senaste körning: `/data/skjutbana/nightly_real/2026-12-06_023001/`.

- Status `ATTENTION`: 46/47 selftests; `physical_render_history` föll.
- Loggen visar grundorsaken i testfixturen: när installerade loopen importerar
  `src/engine/screensaver.py` saknar pygame-dubbeln `KEYDOWN` (och övriga
  eventkonstanter). Testfixturen har nu fått dessa konstanter i
  `automation/physical_render_history_selftest.py`.
- Ändringen är **inte verifierad ännu**: detta Codex-kommando kör fortfarande i
  sandbox där `/data` är read-only, och det testet skapar sin scratch-katalog i
  `/data/skjutbana/evaluation_runs`. Kör om testet i en körning med skrivbar
  `/data`; ändra inte produktionskod för att kringgå dess sökvägsspärr.
- Nattens allmänna board-audit replay: 90 korrekta, 0 fel objekt, 2
  koordinatfel, 0 falska, 69 osäkra, 113 okända över 19 sessioner. Inte en
  CO₂-specifik accuracymätning.
- REAL-fusion är fortsatt SHADOW-only: 118 märkta träffar (<200-gaten), LOSO
  modellen slog inte regeln och hade sämre folds. `recommend_live=false`.
  Ändra eller aktivera inte modellen på grundval av den rapporten.

## Hårdvaruåtkomst efter omstart

Inställningar och arkitektur:

- `content/settings.json`: kamera `rotation=180`, spegling av, exponering 167.
- `src/engine/camera/camera_manager.py`: träffkameran öppnas via OpenCV index 0
  (prefererat 3840×2160, 30 fps; historiskt backend V4L2).
- `ARCHITECTURE.md`, avsnittet “PoseWithGuns / Kinect boundary”: Kinect körs
  separat genom libfreenect och deltar inte i håldetekteringen.

Den fysiska datorn enumererar enheterna i sysfs: Anderson-kameran visas som
`USB Camera` VID:PID `0c45:0425`, med `/sys/class/video4linux/video0` och
`video1` (major/minor 81:0 och 81:1). Kinect-enheterna visas som Microsoft
`045e:02ae` (kamera), `02bb` (audio), `02b0` (motor). Men den här Codex-processen
kör under `codex-linux-sandbox`: dess `/dev` saknar video- och USB-enhetsnoder,
och X-display `:0` går inte att öppna. Hårdvaran är alltså ansluten, men inte
åtkomlig från den här körningen. Att ta bort sandboxinställningen ändrade inte
den redan startade processen.

**Första kontroll i nästa instans**, efter att den startats med lokal
hårdvaruåtkomst:

```sh
ls -l /dev/video*
v4l2-ctl --list-devices
xdpyinfo -display :0
```

Verifiera också att `python3 main.py` verkligen kan öppna kamera index 0 innan
du skickar testprickar. Om `/dev/video*` eller displayen fortfarande saknas,
stanna där: det går inte att projicera genom att starta om ett spel inifrån den
isolerade körningen.

## Nästa arbetsordning

1. Verifiera och rätta det nya Codex-sessionens faktiska kamera-/displayåtkomst.
   Hårdvarunoder i sysfs räcker inte.
2. Kör `python3 -m automation.physical_render_history_selftest` och
   `python3 -m automation.light_room_selftest`; bekräfta att nightly-testfelet
   är borta. Bevara loggarna.
3. Med projektor och kamera åtkomliga: kalibrera viewport efter att projektorn
   värmts upp. Kör syntetiska mörka prickar singel/dubbel/trippel, även med
   ökande avstånd mellan prickarna; mät mapping, recall och kontroller separat.
   Syntetiska prickar testar kameravägen, inte fysiska CO₂-hål.
4. För riktig CO₂-acceptans behövs en ny självständig AR15-serie med F9-/foto-
   facit: singlar, dubblar, tripplar med både täta och glesa avstånd samt
   tommagasins-/ljudkontroller. Spara hela inspelningen före lappning. Kör först
   frysta regler och håll en session utanför eventuell tuning.
5. Ändra inte livegränser förrän svaga mörka och ljusa CO₂-hål, bursttäckning,
   falska kontroller, luftgevärsregression och spelkontroller klarar reproducerbar
   utvärdering.
6. För channel-wise hypotes krävs ny fysisk CO2 holdout med skott separerade nog
   att POST inte blandar senare träffar, oberoende XY per skott och bredare no-impact
   sampling. Utvärdera den frysta kandidaten först mot air-rifle regression och
   spelkontroller; behåll endast SHADOW tills holdout visar förbättring utan
   falskpositiv- eller regressionskostnad.

Ingen kod har checkats in. Handoff-dokumentet är tänkt som startpunkt för nästa
instans; arbetsmålet är fortfarande aktivt och inte uppnått.
