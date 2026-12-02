# Överlämning till Claude — PANG, 2026-12-02

Jimmy har bett att koden checkas in på dev och att du kan ta vid självständigt.
Ingen push. `content/ai/settings.json` är en befintlig lokal ändring och ska inte
läggas till i commit. Läs repositoryreglerna innan fortsatt arbete.

## Vad den senaste arbetsomgången gjorde

- Menynamnet är **PANG!**. Beskrivningen är kortare och högerpanelens text mindre
  och begränsad till tillgänglig höjd. Ny runtime-renderad menybild i furniture-packet.
- Den stora gräddfärgade informationsrutan ersätts av en mörk genomskinlig
  startoverlay med Enter/klick. Startklick ska inte bli ett skott bakom menyn.
- Fem-målet kräver nu att en del av fem olika objekt faktiskt förstörs;
  icke-terminala bucklor räcker inte. Kedjereaktioner kan ge poäng och måluppfyllelse.
- 51 möbeltyper har extraherats från de sju befintliga Blender-rummen till ett
  delat pack: bord med ben/skivor, stolar, soffstomme, separata dynor/kuddar,
  skåpstommar/luckor/lådor, hyllor, gardiner, mattor, dörr m.m.
  Tillsammans med tidigare 107 småprylar finns 158 hushållstyper.
- Möblerna är riktiga props med individuella instanser, namngivna delar, GLB,
  tre 2D-vyer, delmasker, djupkartor och fragment. Alla sju bakgrundsbilder/djup
  är omrenderade utan möblerna; väggar, tak, golv och lister är fortsatt arkitektur.
- Fler småprylar får plats i rummen (upp till 24 när placering/överlapp tillåter),
  plus rummets samtliga möbler. Exakt synlig GLB-yta avgör träff, inte en möbel-AABB.
- Shared engine har opt-in stödlänkar. Trasigt bordsben/stomme kan släppa resten
  och innehållet. Fallande intakta delar återställs som skjutbara objekt i sin
  faktiska vilopose. Sköra föremål kan krossas av landningsimpakt.
  Miljöskada skapar aldrig en ny uppmätt skottkoordinat eller shot.hit.
- Exporten bevarar nu befintliga småprylsalternativ och färginställningar; ett
  upptäckt exportfel tappade först bland annat akvariealternativet och är rättat.

## Viktiga filer

- `assets/props/home_furniture/`: nytt pack + native `home_furniture.blend`.
- `automation/assets/build_room_furniture.py`: kör i live Blender; timerexport
  av sju rum. `ROOM_KINDS` kan begränsa en ombyggnad till exempelvis `['study']`.
- `automation/assets/finalize_room_furniture.py`: vanlig Python, bakar vyer,
  fragment, konvexa stödytor och djup med befintliga GLB-laddaren.
- `automation/assets/publish_home_props.py`: validerar bägge packen och skriver
  ready-markör/hash (158 props). Se furniture/README för kommandon.
- `content/games/home_room_art.py`: placering, synlighet, stödytor, återställd pose.
- `content/games/home_room_meshes.py`: verklig intakt fragmentgeometri/pose.
- `src/engine/game_objects/props.py`, `physics.py`, `manager.py`: stödmekanik,
  landningsimpakt och miljöskada. Ingen ny parallell damage-authority.
- `content/games/light_targets_game.py`: startoverlay, förstörda-mål, kedjepoäng.

## Verifiering och begränsningar

- 17 engine prop/physics-tester passerade, inklusive nytt test för bordsben →
  bord + blomkruka faller, annan bordsinstans opåverkad, inga extra shot.hit,
  ingen dubblerad kollaps och återställda överlevande delar.
- Household-integrationssviten: 17 tester passerade (98.623 s), samtliga sju
  rum renderades, frusna väntbilder/ID-masker och avståndsgränser testades.
- Extra furniture-resurskontroll + startklicktest: 2 passerade.
- Efter rättad export passerade även det fokuserade akvarie/ambient-testet.
- Full gamefeel-omkörning efter exportfixen: 9 tester passerade (55.428 s).
  Tillsammans med sviterna ovan: 45 passerande tester. Tidigare felaktiga
  körningar är inte grön validering.
- Lokala loggar/bilder finns i `/tmp/pang_furniture_*20261202*` och är INTE
  versionshanterade. Första helrumsbilden: `/tmp/pang_all_furniture_first_20261202.png`.
- Kort fastklockat 12-frame smoke-benchmark, 800×600 dummy-SDL + GTX1070:
  kitchen/window mean26.6 ms, living/aquarium105.5 ms (39 bodies), study/lamp25.9 ms.
  Detta kördes samtidigt som tester: det är felsökningsdata, ingen isolerad
  FPS-jämförelse eller bevisad förbättring. Ingen fysisk kameravalidering gjord.

## Nästa arbete, i prioritet

1. **Prestanda:** akvariets reaktion är fortfarande för dyr. Profilera separat
   med `python3 -m automation.pang_room_performance --frames 60 --output NY_KATALOG`.
   Överväg återanvänd färg/djup för orörda möbler under stängda reaktioner; behåll
   färska exakta ID-masker innan REDO och när skottärr kräver dem. Jämför inte
   gammal kod med de nya tomma bakgrundsplåtarna som om indata vore samma baseline.
2. **Grafik:** möblerna har nu runtime-belysning och saknar de tidigare inbakade
   Cycles-kontaktskuggorna. Kontrollera alla rum visuellt; förbättra kontakt/
   dynamiska skuggor så möblerna får tillbaka fotokänslan utan falska träffytor.
3. **Stöden:** golvstående/ovanpå-stöd länkas geometriskt. Hängande gardiner har
   ännu inte explicita länkar till gardinstången. Fysiken har inte body/body-
   eller väggkollisioner; föremål kan därför passera varandra under fall.
   Bedöm skåpsinnehåll/hyllor, soffdynor och flera successiva skott manuellt.
4. **Spelregler:** fem-målet betyder nu fem olika entiteter med en förstörd del,
   inte fem helt utplånade möbler. `min(5, shots_per_player, len(items))` finns kvar
   för korta specialrundor. Avgör om detta behöver justeras efter spelprov.
5. Kör riktig desktop/projector-genomspelning och mät presentationstider utan
   samtidiga testprocesser. Använd inga simulerade tester som fysisk XY-accuracy.

## Tidigare redan incheckat relevant arbete

- `51b48c92`: toaletten ommodellerad med riktig fot/ansluten cistern; opallampans
  glödlampa innanför kupan. Korta konsolrader, fullständiga JSON-spår i roterande
  `~/.local/state/skjutbana/pang.log` (XDG respekteras).
- `cb9bad28`: jämnare reaktionskadens, oberoende rättvisa spelarrundor,
  UNKNOWN förbrukar inte ammunition, rearm väntar på stabil fysik.
- `31b4c9fe`: MSAA-färg men enkelprovade exakta ID-masker, lampskärmens färg
  bevaras efter lossning och förstörd lampa slutar emittera ljus.
- `d92a1ea1`: cachade propdefinitioner och begränsat kontaktarbete.
- `ed573a3e`: SDL/EGL-fix för frusen desktopbild och korrekt startklickshantering.
- Detektor-/skyttegravsändringen `e02e7a55` är separat och ska lämnas orörd.
