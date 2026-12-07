# TODO

Ideas and investigations that are not built yet.
Status: **undersökt** = researched, nothing built; **idé** = only written down.

## Prestanda i PANG, video och menyer (undersökt 2026-12-07)

Instansens samlade fynd, teststatus och Git-committar finns i [överlämningen till Claude inför kl. 03](CLAUDE_HANDOFF_2026-12-07.md).

Prioriterade uppgifter från lokala försök med SDL:s testdrivrutin och utan kamera.

- [ ] **1. Korta PANG:s laddtid vid återbesök.** Sju spelstarter tog 3,74 s i median före introt, varav 3,53 s gick till rumsgrafik och kataloger. I ett separat försök sjönk tiden för att ladda rumsgrafiken från 3,68 till 1,96 s när den redan tolkade katalogen återanvändes. Alla 162 objektdefinitioner och bakgrundsbilden var identiska. Återanvänd katalogen så länge innehållspaketen är oförändrade. Verifiera omladdning efter en paketändring och mät första starten separat.
- [ ] **2. Återanvänd senast skalade videobild.** Skala om när filmen ger en ny bild eller när visningsstorleken ändras. I försöket med en film på 30 bilder/s minskade antalet skalningar från 239 till 120 under 240 renderingsvarv. Genomsnittlig rittid gick från 2,22 till 1,23 ms under uppspelning och från 2,34 till 0,25 ms under paus. Bildföljden var pixelidentisk även vid zoom och panorering.
- [ ] **3. Återanvänd menybilden mellan inmatningar.** För två stillastående menyval kostade full omritning 0,92 ms per bildruta i median. Att visa den färdigritade bilden kostade 0,07 ms. Kontrollera att ny markering, rullning och mappbyte uppdaterar bilden direkt.

[Mätresultat](/data/skjutbana/evaluation_runs/ui_prestanda_20261207T074442_PPYJCg/summary.json) · [Detaljerad startprofil för PANG](/data/skjutbana/evaluation_runs/ui_prestanda_20261207T074442_PPYJCg/entry_profile.txt)

### Uppföljning om första spelstarten och försenade videobilder

- [ ] **Korta även första öppningen av PANG.** I 16 försök (fyra nya processer per variant) tog det i median 3,82 s att öppna spelet och rita introt efter att Python-modulerna och SDL hade laddats. Att lösa resurssökvägar direkt vid JSON-inläsningen gav 3,14 s. Att använda `copy.deepcopy` för spelens egna objektdefinitioner gav ensamt 3,61 s. Tillsammans gav ändringarna 2,91 s och sänkte processens högsta minnesanvändning fram till introt från 371 till 330 MiB. Hela katalogen, de 162 egna definitionerna och introbilden matchade i alla försök. Nästlade listor och uppslagstabeller var separata kopior. Operativsystemets filcache tömdes inte.
- [ ] **Minska arbetet när videospelaren läser ikapp.** Behåll avkodningen och femrutorsgränsen. Om flera källbilder hinns med under en uppdatering räcker det att konvertera den sista till en Pygame-bild. I två medföljande filmer sjönk mediantiden för en sådan femrutorsuppdatering från 29,7 till 15,7–15,8 ms. En vanlig enrutorsuppdatering tog cirka 9,8 ms i båda varianterna. Bildinnehåll, uppspelningsposition och beteende vid paus och filmslut stämde överens i samtliga jämförelser.

Vid uppspelning av båda hela filmerna med ordinarie videoscen, 60 Hz som mål och SDL:s testdrivrutin lästes flera källbilder i bara 1 av 2 254 uppdateringar. Det var två källbilder. Prioritera därför återanvändning av den skalade bilden för vanlig uppspelning. Mät hur ofta spelaren hamnar efter under verklig belastning innan arbetet med att läsa ikapp prioriteras.

[Fördjupade mätresultat](/data/skjutbana/evaluation_runs/ui_fordjupning_20261207T075453_9vJSyz/summary.json) · [Två hela filmer i vanlig uppspelningstakt](/data/skjutbana/evaluation_runs/ui_fordjupning_20261207T075453_9vJSyz/paced_summary.json)

## Salvor: snabba skott och två skyttar (Jimmy 2026-12-04; offline klart, livekoppling kvar)

Jimmy har CO2 AR15 och två CO2 Glock (dubbelskott, 3-5 snabba skott i följd) och två skyttar kan skjuta
luftgevär samtidigt. Ljuddetektorn, spelet och evidenserna ska se och höra att t.ex. 3 snabba skott kommer och
registrera 3 skott:
- [ ] Salva = ljudtoppar tills tyst i X s (X från mätning/webb). EN före-bild före första skottet, analys en gång
      när salvan är över; varje nytt skott under analysen = avbrott: lägg till i söklistan (ett hål till).
- [ ] Leta efter N nya hål (N = antal skott, inte antal ljudtoppar: ekon 0,06-0,4 s ger extra toppar).
      Ordningen mellan hålen spelar ingen roll, koordinaterna gör det. Färre synliga hål än skott -> de
      saknade är OSÄKRA, aldrig påhittade; fler hål än skott -> ingen tilldelning (OSÄKERT).
- [ ] Två skyttar samtidigt: salvans hål är "rätt" som mängd men vem som skött vilket kräver mer (zoner/turordning).
- [x] Testa offline (natten 2026-12-04, evaluation_runs/burst_mode_20261204/README.md): gemensam beslutsfunktion
      src/engine/burst_hits.py (samma kod live och offline). Syntetiska salvor i alla 9 spelen (kontinuerliga
      inspelade 4-s-klipp, riktiga hålstämplar luft/CO2): salvoanalysen hittar 67 % av hålen mot 31 % för dagens
      skott-för-skott; i statiska spel dubbelt så många med 0 falska (Range 130 -> 276, Kompetensprov 110 -> 266).
      Spel som reagerar/animerar inom det längre fönstret (dart, burkar, snögubbar, PANG) ger falska hål ->
      kräver bevisat fryst/statisk bild och inga poäng mitt i salvan. "Fler hål än skott -> avstå" är ett veto,
      inget bevis (ekon blåser upp antalet). Riktiga CO2 18 nov: 6 (+1 troligen rätt, facit tvetydigt) av 14 mot 4.
- [x] Skuggläge för insamlingen (e2dd9baf, AV som standard, SKJUTBANA_BURST_SHADOW=1): loggar [BURST-SHADOW] med
      hålen salvoanalysen skulle hitta; samma kod på riktiga CO2 18/11: 4 rätt + 1 troligen rätt i 5 dubbelskott.
      Nästa: slå på i en riktig session och mät huvudloop/minne (stall probe), sedan poängdelning.
- [ ] Testpass med CO2 (förslag): starta `SKJUTBANA_BURST_SHADOW=1 ./start_real_session.sh` med projektorn på,
      statiskt spel (Range eller Kompetensprov), på färskt papper: 5 enkelskott, 5 dubbelskott, 3 serier om 3-5,
      några tomt-magasin-klick och några avsiktliga bom. Tavelfoto före/efter (board audit). Efteråt jämför jag
      [BURST-SHADOW] och weak_core_screen mot tavelfotot (inga trösklar justeras på den datan).
- [x] Återupptagen objektspelsmätning 2026-12-04: sparad D-körning gav 15/16 testprickar
      men 16 falska på dubbelskott och 7 falska på ljudkontroller. Antalsveto ensamt behåller 7/16,
      rörelseveto ensamt 6/16; båda tillsammans 0/16. Inga trösklar ändrade och ingen poängkoppling.
      Objektutökningen testaktiveras separat med SKJUTBANA_BURST_OBJECT_SHADOW=1; generella
      skuggans befintliga standard ändras inte. Se docs/BURST_OBJECT_TAKEOVER_2026-12-04.md.
- [x] Ny liveverifiering med svart bakgrund 2026-12-04: nio spel, sex salvospel,
      separat redo-kontrollerat PANG-pass och riktat Skyttegravspass. Se
      docs/LIVE_GAMES_BURSTS_BLACK_2026-12-04.md. Prickar via kameran, inte pappershål;
      reaktiva spel har kvar falska salvokandidater. Inga nya poängvägar aktiverade.
- [ ] Objektspel: bevisad oförändrad bild genom hela salvfönstret innan något kan ge poäng.
      Räkneveto är bara ett veto; gör inte rörliga kandidater till hål. Verifiera faktiskt skottavstånd
      från tidsstämplar: synkrona testShot-anrop kan fördröja tredje skottet >1 s.
- [ ] Livekoppling (design_r2.md + Codex-granskning): registret äger salvan (ägare/medlemmar, tidsstämpelregel),
      publicerar oordnade hål via physical.burst_result + game.on_burst_result; spelet deklarerar
      burst_shots och regler (Skyttegraven: >= 1 träff på fienden räcker). Av som standard; testShot-salvor live.
- [ ] Skyttegraven: egen salvlogik i mynningsflamme-sökaren (FÖRE-bild före första SHOT, upplyst efter sista,
      alla q-dippar, någon inne i fienden -> träff). Dagens kö hoppar över skott < 0,5 s isär.

## CO2: ny facitsession för svag-kärna-skuggan (Codex 2026-12-04)

- [x] Generell fysisk regression (vapentyp okänd): 80 exakt placerade facit från
      arkiverad, uppdaterad gruppstegsbild. Kandidatreplay 0,09: 46/54 riktiga
      objektträffar; 0,03: 48/54; 0 falska på 28 verifierade bomlägen. Tre äldre
      luftgevärsrundor oförändrade 0,09→0,03 (24 rätt, 2 koordinatfel, 2 osäkra).
      Alla skott är isolerade, så detta ger inget burstfacit. Endast offline;
      ingen grind ändrad. Resultat under /data/skjutbana/evaluation_runs/
      real_rounds_generic_livegate_20261204_codex_fast_v2/.
- [ ] Ny CO2-session med eget facit (inte samma data som valde trösklarna): riktiga träffar, riktiga bom,
      tomt magasin (kontroller), svaga rivor, flera skott i samma hål / tätt. Spara arken (genomlysning + släpljus).
      Appen loggar redan `weak_core_screen` i [OBJECT-RESCUE-SHADOW] (s >= 19, ratio >= 1,3, kärna >= 0,03).
      Mät rätt / fel / falska för skuggan UTAN att justera trösklarna. Först därefter: ev. riktig regel.

## Skottgenomgång efter serien (idé Jimmy 2026-12-04, ej prioriterad nu)

- [ ] Motorfunktion som spel slår på (t.ex. Kompetensprovet): efter serien en genomgång skott för skott, där spelet
      ritar tavlan eller figuren med kryss för varje skott, tid och utfall ("1: 2,34 s träff A-box", "2: 2,98 s bom,
      högt", ...). Inzoomad kamerabild valdes bort: syns dåligt i stort format och tillför inget nytt för detektorn
      (samma pixlar som före/efter-jämförelsen redan använder). Senare tillägg att överväga: tryck för att
      bekräfta/rätta ett skott -> facit, och en jämförelse före/efter hela serien ("5 skott hörda, 5 hål").

## PANG: hack som gör skanningen ogiltig (mätt utan att skjuta 2026-12-03, evaluation_runs/pang_stall_20261203)

- [x] Median av 3 bilder i objektvägen: bit-identisk, ~100 ms -> ~6 ms per anrop (87376fbf).
- [ ] Gör testkörningen deterministisk (seedat rum/mål) så att A/B går att jämföra; utan det varierar
      förstörelse/fysik mellan körningar mer än ändringarna.
- [ ] Gör skanningen tålig: svep om de rader som missades under ett hack (bandets ritade läge loggas redan), eller
      frys PANG:s mesh-uppdatering (mask_polygons) medan ett pass pågår.
- [ ] Gamla detektorn av för spel som bara använder objektvägen (behåll skottbokföringen: objektets ögonblicksbild
      skapas från skannerns ljudhändelser). ~15 % av huvudtrådens hacktid.
- [ ] Rektangel-förfilter före punkt-i-polygon (Python) i objektvägen (~9 %).

## LED-listans nyckel ligger i git (2026-12-03)

- [ ] `src/engine/output/led_test.py` har LED-listans (Tuya) enhetsnyckel hårdkodad. Den finns på GitHub sedan
      commiten "Added LED" (5ee96fa6). Byt nyckeln i Tuya-appen (koppla om enheten), lägg den nya i en lokal fil
      utanför git (t.ex. /data/skjutbana/led/tuya.json eller miljövariabel) och låt koden läsa den därifrån.
      Gamla nyckeln finns kvar i git-historiken -> bytet är det som skyddar, inte borttagningen.

## Träffdetektion: plan efter rådslaget 2026-12-03 (docs/HIT_DETECTION_FOCUS_2026-12-03.md)

- [x] Fokussvep 2026-12-03 kväll: fokusreglaget gör ingenting (fast fokus; prickarnas skärpa lika 1..800) ->
      C12 fokus faller. Projektorn glider ~2 spel-px de första minuterna efter påslag -> kalibrera efter uppvärmning.
- [ ] Kamerainställningar (svartnivå/gain/motljuskomp./skärpa) på riktiga hål (tavlan är lappad nu -> efter
      nästa skjutning, före lappning). Kill: < 1,3x SNR på svagaste hålen vid grå 48-96.
- [ ] Nästa skjutning: vapen per runda + antal laddade kulor; CO2 <= 8-10 m, varm patron, inga snabbserier;
      lappa med papper, inte tejp; fotografera skjutna ark i motljus (fönster) innan lappning = oberoende facit.
- [ ] Bänk-A/B: halvt ark nuvarande / halvt svart-kärna-kartong, 10 CO2 + 5 luftgevär per halva.
- [ ] Offline: CO2-stratum 18 nov (20261118T155321Z_04f1be81) i utvärderingen; nollkalibrering av falsktakten
      (flyttade mål / skottfria fönster); steg-och-håll som facit-hjälp i board_audit (svaga hål).
- [ ] Lokalt ljusvittne vid avstående (C01) i SHADOW, ersätter randen; skarpt först efter ~300 avståenden utan falska.

## PANG!: kedjereaktioner och "ALLT går att skjuta sönder" (Jimmy 2026-12-02)

Poängen är skadekostnad i kronor (byggt 466ff82b, `content/games/pang_damage.py`). Kedjereaktioner ska
räknas in (t.ex. lampan ramlar på akvariet och förstör det). Utforska och bygg fler, i ungefärlig ordning:
- [x] **Fallande föremål skadar det de landar på** (2ca09757). `PropEffects.enable_strikes`: en hel
      fallande pryl (≥ 1 m/s nedåt) som passerar genom en annan prylls del ger miljöskada (massa × fart ×
      materialhårdhet, max 3 skott), en gång per kropp och pryl; går den sönder blir det Kedjereaktion.
      Live: plafonden föll på hårfönen (500 kr). Kvar: lätt AABB-test (ingen riktig kropp-mot-kropp-
      kollision, saker faller igenom det de inte förstör); tavla → vas när tavlor kan falla.
- [~] **Upphängt faller:** taklampor faller hela när fästet skjuts sönder (2 skott) och krossas där de
      landar (2ca09757); vägghyllor tar med allt (stödlänkar, "nedfallen" 35 %). Kvar: tavlor,
      väggklockor och speglar som faller om spiken/väggen bakom träffas.
- [ ] **Välta:** bokhylla/golvlampa som träffas högt upp tippar och river ned grannar.
- [ ] **Följdskador:** vatten från akvarium/tvättmaskin når el (TV, router, golvhögtalare) → kortslutning,
      gnistor, extra kostnad; fönster som krossas → "glas på golvet"-sanering.
- [~] **"ALLT" ska gå att skjuta sönder:** väggar, golv och tak är mål via skanningen (24128421, t.ex.
      tapethål 150 kr, kakel 350 kr, innertak 200 kr). Kvar: lister, element, eluttag, fönsterkarmar och
      synliga sprickor/bitar per material.
- [ ] Alla props ska ha både 3D (GLB) och 2D-vyer/masker (gäller nya fotoskannade modeller också).
- [ ] Prova prisnivåer efter spelkväll; ev. bonus för "dyraste enskilda skott" och rekord per rum.

## Tidskodad belysning som evidens (Jimmy 2026-12-03, efter idéer om "active illumination")
- [ ] **Förstudie efter nästa skjutning** (tavlan lappad 2026-12-03, behöver riktiga hål med tavelfoto som facit).
      Idé: i stället för den synliga grå randen läggs en svag, långsam variation på hela bilden (additiv ±2–3 %,
      1–2 Hz, ingen blinkserie). Per pixel korreleras kamerans svar mot koden: papper svarar, ett hål svarar inte.
      Skulle ge osynlig skanning efter varje skott, fungera på mörka partier (additiv) och skilja projicerade mörka
      fläckar (t.ex. ballongglans) från riktiga hål. Kända tider: kamera 24,8 fps, exponering 16,7 ms (= en
      projektorbild i 60 Hz), render->kamera 0,108 s. Projicerade testprickar kan INTE validera (de är papper).
      Mät: hål vs papper-SNR per pixel, synlighet, tid till beslut, påverkan av samtidiga animationer.
- IR (bak- eller sidobelysning + IR-kamera) är bortvalt tills vidare: kräver mer utrustning.
- [ ] Första skottet efter start blir ofta "osäkert": huvudloopen hackar ~100–180 ms under det första svepet
      (passet blir ogiltigt, 2 belysta bilder). Säkert men irriterande; leta upp vad som initieras första gången.
- [ ] Den gamla detektorn (V2.22.x) räknar 4–5 s per skott även i PANG där resultatet inte används; den delar
      tråd/GIL med allt annat. Att koppla bort den för spel som bara använder objektvägen kräver försiktighet
      (objektvägens beredskapskontroll "worker_not_ready" hänger ihop med den).

## Skyttegraven: automatisk träffdetektering med mynningsflamma (plan 2026-11-29, Jimmy)
- **Önskemål:**
  - Ingen manuell markering, och spelet ska inte göras ljusare.
  - Vid skott syns en mynningsflamma mot fienden. Den lyser upp tavlan så att kameran ser hålet.
  - Hålet kopplas till var fienden var vid skottögonblicket. Både kameran och fienden rör sig ("4D").
- **Återanvänd:**
  - hit_freeze (frys och spola tillbaka cirka 0,28 s; gav samma bild före och efter skottet i Balloons);
  - illum_assist reference/measure (tänd referens och mätning på samma frusna bild);
  - render-historik och den täta mätningen;
  - trench-bryggan (stdin SHOT).
- **Steg, med mätning efter varje:**
  1. 3D-processen fryser på bilden från före skottet och svarar med en bildlogg: tid, kamerans pose och fiendernas skärmsiluetter.
     - **Beslut 2026-11-29 (Jimmy):** ingen MARKERA-paus när detekteringen finns. Kort bullet-time i stället: bild och spel står still i cirka 0,5 s (`SKYTTEGRAV_HOLD_S`). Att fienden stannar till känns naturligare än att den teleporteras. Fienden kan ha flyttat sig, så träffen avgörs mot bilden från skottögonblicket.
     - **Mätt 2026-11-29 på projektorn med kameran, 5 falska ljudskott (`/data/skjutbana/evaluation_runs/trench_freeze_20261129/NOTES.md`):** den frusna bilden är lika med kamerabilden från cirka 0,1 s före skottet, inom kamerabruset (5/5). Den frusna bilden syns i kameran från cirka +0,2–0,3 s efter skottet och står i cirka 0,5 s. Detekteringen ska alltså ta POST-bilder från det fönstret. Hål är inte mätta än, eftersom testprickarna ritas bakom 3D-fönstret.
     - **Byggt:** `skjutbana_bridge.py` (ShotFreeze-ring, rewind 0,28 s, skottlogg `skyttegrav_shots.jsonl`; `SKYTTEGRAV_SHOT_FREEZE=0` stänger av). MARKERA finns kvar som manuell bedömning tills steg 3 finns.
     - **Byggt 2026-11-29, ej provat på projektorn:** 3D-fönstret täcker nu exakt Skjutbanas kalibrerade spelyta (`SKYTTEGRAV_WINDOW`, ramlöst), så 3D-pixlar är spelkoordinater. Testhål från testShot ritas som översta lager i 3D-fönstret (`hud_overlay.py`). Projektortest: kontrollera med testShot `xy` att kameran hittar hålet där det ritades (cameraToGame).
  2. Mynningsflamman tänder området runt fienden i 0,3–0,5 s, utan blinkserier. Referens och mätning tas i samma ljus.
     - **Byggt 2026-11-29, ej provat på projektorn:** varmt sken (hud_overlay) över varje fiende som syntes vid skottet. Under frysningen: 0,10 s utan sken, mjuk uppramp 0,25 s, fullt 0,20 s, nedtoning 0,10 s, och frysningen är 0,75 s. Tidslinje och ljusytor loggas i skottloggen. Tanken för steg 3: bilden står still, så papperet ljusnar med skenet medan hålet inte gör det. Hålet hittas då i frysbilderna, i samma ljus. Av: `SKYTTEGRAV_FLASH=0`.
  3. Hålets XY slås upp mot fiendens siluett i bilden vid skottögonblicket. Träff, bom eller osäker vid kanten.
  4. Visa resultatet efter beslutet; frysningen döljer fördröjningen (bullet-time).
  5. Mät med testShot mot rörliga fiender och därefter riktiga skott med tavelfoto som facit. Ändra inte de gemensamma trösklarna.

- **Steg 3 byggt 2026-11-29: kamerasökning live** (`content/games/infinite_trench_holes.py`; `SKYTTEGRAV_VERDICT=camera` är standard, `click` för test utan projektor):
  - **Resultat med syntetiska hål:** 12/12 hittade inom 1,1 px i en omgång. I omgången riktad mot kroppsdelar hittades 6/10, varav 5 inom 0,8 px, och 2 TRÄFF.
  - **Kvar att putsa:**
    1. *Inget hål efter en träff.* 4 skott efter en träff fick status NO_HOLE när scenen bytts. Undersök om referensen är för gammal, och ta i så fall en ny referens efter en scenbyte eller en träff.
    2. *Gamla hål efter omstart (R) eller dödsskärm.* Hål från skott som inte togs emot syns som nya. Ta en referensflamma direkt efter omstart.
    3. *BOM på huvud och ben trots exakt hål.* Kontrollera om fienden rör sig under de 0,28 s som bilden spolas tillbaka, och jämför `REWIND_S` med den tid kameran faktiskt ligger efter.
    4. *Väntan efter frysningen.* MARKERA väntar cirka 1 s på kamerans svar. Låt spelet fortsätta under väntan och avgör i efterhand, eller sökt tidigare.
    5. *Hål i hål går inte att se* (kameran avstår). Det hänger ihop med att fienderna står i mitten.
    6. *Riktiga skott med tavelfoto* som facit.

- **Gamla hål och hål i hål kring fienden (viktigt, Jimmy 2026-11-29):**
  - Kring fienden kommer det att finnas många gamla hål.
  - Så fungerar det i dag:
    - Referensflammor vid start och omstart, plus att varje skotts upplysta bild blir nästa referens, gör att gamla hål tar ut varandra.
    - Ett nytt hål intill ett gammalt hittas, eftersom avstånd till gamla hål inte längre används som veto.
    - Ett hål som förstorar ett gammalt syns som nytt mörker och har redan godkänts en gång (Codex skott 9).
    - Ett hål helt i ett gammalt syns inte alls. Då avstår kameran, och skottet blir BOM.
  - Att göra:
    - Mät med riktiga skott hur ofta hål i hål sker.
    - Pröva om ett skott där inget nytt hål hittas men ett känt hål i fiendens område har förstorats ska räknas på det gamla hålets plats. Det ska vara en egen hypotes som mäts med uppspelningsverktyget.
    - Att sprida ut fienderna minskar problemet.
- **Byggt 2026-11-29: sökning bara kring fienden.** Hålet söks bara inom fiendens kroppsdelar i den frusna bilden, plus en marginal på 25 spelpixlar (`SKYTTEGRAV_TARGET_MARGIN_PX`). Utan fiende i bild blir det BOM. Syntetiska hål gav 6 av 6 nära fienden inom 0,7 px och 0 falska fynd långt bort.
- **Snäll träffregel (Jimmy 2026-11-29, Codex uppdrag CODEX_TASK_2026-11-29_TRENCH_LENIENT.md):** en förändring inne i figuren ska räknas som träff även om det inte syns som ett nytt hål. Det gäller hål i hål och tejp som viker sig. Är kandidaterna oense, till exempel 2–3 misstänkta inne i figuren mot 1 osäker utanför, ska det räknas som träff. Måste mätas så att fiendens egen rörelse mellan referensen och skottet inte ger träff varje gång. Avstängd som standard tills den är mätt.
- **Tavlans mitt är sönderskjuten (Jimmy 2026-11-29):** mitten har mycket hål och tejplagningar, och tejpen viker sig. Flikar som rör sig kan se ut som nya hål eller dölja hål, och nya hål hamnar i gamla. Två åtgärder: byt eller laga papperet i mitten före riktiga mätningar, och sprid ut fienderna (punkten nedan). Kandidater på en tejpflik bör märkas när det finns facit.
- **Fiender över hela tavlan (idé, Jimmy 2026-11-29):**
  - I dag står fienden nästan alltid mitt i bilden. Där skjuts papperet sönder snabbt, och hålen på samma ställe går inte att skilja åt.
  - Fienderna ska hamna på olika ställen i bild: höger och vänster, nära och långt bort, i flera höjder.
  - Det ska ske genom spelets rörelse och kamera, inte genom att flytta bilden. Kameran pekar i dag rakt fram längs skyttegraven.
  - Detta måste fungera ihop med de planerade Kinect-rörelserna (spelaren lutar, går och ducker; se Kinect/PoseWithGuns). Sidled och höjd i bild får då komma både från spelarens kropp och från var fienderna placeras.
  - Mät med F11-profilens fördelning av fiendernas skärmposition (vänster/mitten/höger) före och efter.

## Spelkväll 2026-11-27: Jimmys feedback (prioritera)
**Natten 2026-11-28 (Claude, ont om tokens; Codex slut):**
- **Dart "Miss" på tråden.**
  - Analys: `dart_real_eval` på tavelfotona visar att varje sådan "Miss" var en pil där INGEN mätning hittade ett hål, samtidigt som tavelfotot hade omatchade hål (till exempel 3 st i omgången 20:37 den 26/11). Det var alltså missade riktiga hål, inte trådbedömning.
  - **Åtgärd (inbyggd):** inget bevis = ingen poäng. Om ingen mätning hittar ett hål och den täta mätningen inte ser något utanför tavlan, visas "Hittade inget hål – skjut igen" (loggas `no_hole_reshoot`). Ett hål utanför tavlan är fortfarande "Miss?".
  - **Kvar:** varför hålen inte syns. Troligen hål i gamla hål kring mitten eller på ljusa trådar. Mät per hål i tavelfotona: ljus före och efter, avstånd till tråden. Ändra en hypotes i taget.
- **Röststyrningen måste bli bättre.** Nästa steg:
  1. Använd Vosk med en begränsad ordlista. Den svenska rhasspy-modellen stödjer inte det, så prova en större svensk Vosk-modell eller kb-whisper-base med `initial_prompt` som innehåller kommandona.
  2. Spela in 50 kommandon och 5 min prat med Jimmy och mät träffsäkerhet och falsklarm.
  3. Upprepade ord ("ner ner ner") ska bli N tryck.
- **Kinect i Skyttegraven.** Se avsnittet längre ned. Första steget är huvudspårning i posewithguns-venven, med UDP till bryggan och `HEAD`-rader in i `camera()`.

- **Dart, träff på den vita tråden mellan fält blir ofta "Miss".** Det får aldrig hända.
  - En pil på linjen ska ge fältet med mest svärta (hål) kring sig: bull/25, T20/20 och liknande.
  - Både hålets kärna och dess area ska vägas mot trådens två sidor.
  - Underlag: `/data/skjutbana/skott27nov_dart_rost_kvall/` och dartloggarna.
- **Snögubbar och parasoller:** bra och roligt. Det träffade rätt, utom på **guld**. Undersök guldfärgen eller kontrasten.
- **Skjuta sönder saker (PANG):**
  - Träffdetekteringen måste bli bättre. I sena körningen gav 11 av cirka 22 skott träff och 11 blev osäkra; facit finns i `/data/skjutbana/skott27nov_sen_kvall/`.
  - Föremålen ska se ut som riktiga föremål, inte pastellfärgade.
  - **Alla** föremål i rummen ska gå att skjuta sönder.
- **Skyttegraven:**
  - Kördes med manuell markering. Den måste få **automatisk träffdetektering**.
  - Bättre grafik och animationer. Det kan bli "grymt roligt".
  - Kinect-styrd kamera (se ovan).

## Röststyrning (första implementation 2026-11-27, av som standard)

**Byggt av Codex:** separat Kinect-/Vosk-/Whisper-process; väckord Spelet och 30 s;
kontextbundna spellistor; skyddat avslut Ja/Nej; spärrade poängvägar; röstinställningar
med provmanus inom appens 800×600-yta. `voice/README.md` beskriver användning och gränser.
Kommandolistor är sidindelade och Dart-feedback ligger utanför den fysiska tavlan.

**Kvar före normalt bruk:** Jimmy behöver prova Spelet, ja/nej och kommandona med nytt tal.
De gamla inspelningarna saknar väckord; första tre uppmaningarna lästes inte upp.
Small gav bäst igenkänning, men tyst tal är svagt och CPU-svarstiden är flera sekunder.
Spelnamn är spärrade tills nya positiva prov finns. Labbstyrning, textfält och 3D-IPC ingår inte.
Andra spel än Dart behöver en reserverad yta för röstfeedback under aktivt spel; tills dess
ritas feedback bara i deras start-/slutlägen. Poängdialoger förblir helt tangentbordsstyrda.
Rapport: `codex_voice_report.md` i Claudes scratchpad; underlag `/tmp/codex_voice_20261127/`.

**Historisk undersökning nedan (beslut i VOICE_MATRIX avsnitt 0 gäller före äldre förslag):**

**Önskemål (Jimmy):**
- Kinect-mikrofonen lyssnar och förstår svenska.
- Varje meny och varje spel har en egen kommandolista. Exempel: "Starta dartspelet", "Upp", "Ner", "Start", "Tillbaka", "Avsluta".
- Inget väckord ("Kommando …").
- Vanligt prat med andra ska ignoreras. Bara tydligare, något högre tal riktat mot kameran ska prövas mot listan.

**Läget i koden:**
- Det finns ingen tal-till-text-kod alls. Enda spåret är en idé i ROADMAP.md:379: en vaktpost-spel med "Halt!" via lokal Whisper.
- Ljudet fångas idag av `src/engine/audio/audio_peak_detector.py`:
  - 16 kHz, mono.
  - Via `parec` eller `ffmpeg` från Pulse/ALSA:s standardkälla, utan val av enhet.
  - I praktiken är det träffkamerans mikrofon (WBC-A2200).
- Rå ljuddata delas inte med andra delar; de kan bara prenumerera på knallar.
  - En taligenkännare behöver därför en egen läsare, till exempel en egen `parec` på Kinect-källan. Pulse tillåter flera läsare.
  - Knalldetektorn får inte störas.
- Kinect v1:s mikrofonmatris (USB `045e:02ad`) används inte. libfreenect/kinect.py ger ingen ljudström.
  - Kinectens ljuddel kräver att firmware laddas upp på Linux (kinect-audio-setup / `kinect_upload_fw`).
  - Den visar sig sedan som en ALSA-/Pulse-källa med fyra kanaler. Det måste verifieras på den här maskinen.
- Det finns ingen central kommandohantering.
  - Den naturliga ingången är automationsvägen: TCP `keyPress` → `_handle_key_press` (src/engine/app.py:510), som skickar riktiga KEYDOWN/KEYUP.
  - Röstkommandon kan alltså översättas till tangenter eller kommandon utan att spelen ändras.

**Installerat 2026-11-27** (utanför repot, appens Python orörd):
- **Venv** `~/.venvs/voice`: vosk, faster-whisper, huggingface_hub. PortAudio saknas; ljud läses med `parec`.
- **Modeller** i `/data/skjutbana/voice_models/`:
  - `vosk-model-small-sv-rhasspy-0.15`. Stödjer *inte* låsta ordlistor ("Runtime graphs are not supported"), så den kräver fri igenkänning plus matchning mot listan.
  - `kb-whisper-small` (KBLab, svensk Whisper, CTranslate2-format för faster-whisper).
    - Laddas på 1,7 s.
    - Utan röstfilter hittar den på text i rumsljud ("hemsåg jag att …"). Med `vad_filter=True` blir tystnad tom text på cirka 0,01 s.
    - Tiden för riktigt tal är inte mätt. Om den är för långsam: prova kb-whisper-base/tiny.
- **Testskript:** `voice_probe.py` (Vosk) i Claudes scratchpad. Det är ett provverktyg, inte en del av appen.
- **Kinect-mikrofonen:** enheten `045e:02ad` finns, men saknar firmware och syns därför inte som ljudkälla. Den kräver `sudo apt install kinect-audio-setup`, som laddar ner Microsofts firmware och lägger in en udev-regel. Kontrollera därefter `pactl list short sources`.
  - Om nedladdningen från Microsoft misslyckas (gammal länk) måste firmwarefilen extraheras för hand.
  - **Gjort 2026-11-27:** paketet kontrollerade summan på hela MSI-filen, och den stämde inte, eftersom Microsoft har bytt ut den.
    - Firmwaren packades upp för hand ur samma MSI: `UACFirmware.C9C6E852_…` (132096 byte, daterad 2011-09-23).
    - Den ligger nu i `/lib/firmware/kinect/UACFirmware`. Paketet konfigurerades med EULA=false, så installationsskriptet hoppar över nedladdningen.
    - Udev-regeln laddar upp firmwaren när Kinecten ansluts.
    - Kinecten syns nu som `045e:02bb Kinect Audio` med Pulse-källan
      `alsa_input.usb-Microsoft_Kinect_USB_Audio_A44881C32904035A-01.input-4-channels` (s32le, 4 kanaler, 16 kHz).
  - **VARNING:** Pulse gjorde Kinecten till standardkälla. Knalldetektorn (`audio_peak_detector`) har inget enhetsval och tar standardkällan.
    - Standardkällan återställdes till kameramikrofonen `alsa_input.usb-USB_Camera_USB_Camera_SN0001-02.analog-stereo`.
    - Kontrollera efter omstart med `pactl get-default-source`.
    - Ett riktigt skydd är ett uttryckligt enhetsval i knalldetektorn. Det är en motorändring och kräver mätning.

**Första rösttestet 2026-11-27** (`voice_session.py` / `voice_analyze.py` i scratchpad, data i `voice_test1/`):
- Upplägg: 15 kommandon riktade mot kameran, 8 med samtalsröst, 6 fällor, 20 s prat och 8 s tyst.
- **kb-whisper-small, igenkänning:**
  - Tydligt sagda kommandon blev nästan alla rätt: 11 av 12 på kameramikrofonen. De tre första missades, eftersom testet startade utan förvarning.
  - Fel: "Meny" → "Men ingen", och "Rätta" gav ingen text alls.
  - Kinect: "Vänster" → "Fönster". Kinect ligger cirka 13–15 dB lägre än kameramikrofonen (taket, långt bort), men igenkänningen är nästan lika bra.
- **Fällorna** blev hela, korrekt tolkade meningar ("Ska vi starta spelet sen?"). Regeln "hela yttrandet måste vara ett kommando" avvisar dem alla.
- **Nivån skiljer INTE** riktade kommandon från samtalsröst. På kameramikrofonen låg båda på p95 cirka −36 till −40 dBFS. Röstnivå duger alltså inte som grind; riktning eller blick behövs (Kinects mikrofonmatris eller MediaPipe-ansiktet).
- **Tystnad** gav tom text, ingen påhittad mening.
- **Svarstid** 2,5 s för ett 3 s-fönster med small på CPU, vilket är för långsamt. Prova kb-whisper-base/tiny eller Vosk med matchning mot listan, och klipp ut bara yttrandet med röstfiltret.
- **Problem med testskärmen:** fönstret på 1280×760 syntes inte helt i projektorytan vid dörren. Nästa gång ska frågorna visas i appens egen yta.

**Jimmys önskemål om väckord (2026-11-27):**
- Helst inget väckord.
- Om det behövs, till exempel för att igenkänningen tar så mycket processorkraft att spelen eller detekteringen störs, används **"Spelet"** som väckord: "Spelet. Upp", "Spelet, starta dart".
- När röststyrningen väl har väckts ska den visa på skärmen att den lyssnar. Den ska vara aktiv en stund, så att väckordet inte behövs före varje kommando.
- Den slutar lyssna efter cirka **30 s** utan kommando.
- Billigt läge: ett litet ordspotter-filter för "Spelet" (röstfilter plus en liten modell) körs hela tiden. Whisper startar bara i det aktiva fönstret.
- Mät processorlasten och skottdetekteringen med och utan röststyrning innan alltid-på-läget väljs.

**Matris godkänd 2026-11-27:** `docs/VOICE_MATRIX.md`, där avsnitt 0 innehåller Jimmys beslut:
- inget fusk eller rättning av poäng med rösten;
- "avsluta" följs av frågan "Vill du avsluta? Ja/Nej";
- "tillbaka" lämnar aldrig ett spel;
- operatörsläge är en egen inställning;
- spelnamn används där de känns igen säkert;
- ingen rörelsestyrning med rösten, det ska Kinect göra;
- inga textfält;
- väckordet "Spelet" ger 30 s aktivt läge.

Byggpaket till Codex: `codex_voice_build.md` i Claudes scratchpad.

**Byggt av Codex och verifierat av Claude 2026-11-27, avstängt som standard** (Inställningar → Röststyrning):
- Testat med inskrivna fraser (voiceTest) och kamerabilder:
  - "upp" i vila ignoreras;
  - "Spelet" väcker;
  - kommandolistan visas;
  - "ner" flyttar i menyn;
  - fällmeningen ignoreras;
  - "avsluta" ger Ja/Nej och "nej" fortsätter;
  - i Dart fungerar inställningar, "regler" och "starta";
  - "tillbaka" ignoreras under spel;
  - "avsluta" + "ja" leder till menyn.
- Kvar att göra:
  - **Riktigt tal med Jimmy:** väckordet, ja/nej och spelnamnen saknar talprov.
  - **Röstrutan i Dart täcker delvis aktiv spelares namn** på griffeltavlan. Den behöver en egen yta.
  - **Igenkänningen är svag** i offlineprovet: kb-whisper-small gav 8/12 tydliga kommandon på kameramikrofonen och 5/12 på Kinect, med svarstiden 2,5 s. Aktiv tolkning tar cirka 1,8 kärnor, och kamerans största lucka blev 147 ms.
  - Andra spel saknar röstpanel under aktivt spel.
- Rapport: `codex_voice_report.md` i Claudes scratchpad. Underlag: `/tmp/codex_voice_20261127/`.

**Förslag:**
1. **Igenkänning med låst ordlista.**
   - Vosk har en svensk modell och kan begränsas till aktuella fraser (grammatikläge). Det ger hög träffsäkerhet och avvisar fraser utanför listan.
   - Alternativ: Whisper (faster-whisper, eller KBLab:s svenska kb-whisper) följt av fuzzy-matchning mot listan.
   - Allt körs lokalt.
2. **Grind före igenkänning, så att prat inte blir kommandon:**
   - röstaktivitet (VAD: webrtcvad eller Silero);
   - nivå minst N dB över den löpande bakgrundsnivån;
   - kort yttrande, under cirka 2 s;
   - bara bästa träff över ett säkerhetsvärde.
   - "Riktat mot kameran" kan bekräftas på två sätt:
     a. riktningsbestämning med Kinectens fyra mikrofoner (vinkel mot ljudet);
     b. MediaPipe-ansiktet vänt mot Kinect, där posewithguns-processen redan ser personen.
3. **Kommandolistor.**
   - Motorn står för mekaniken: mikrofon, grind, igenkänning och utskick som tangenter eller kommandon.
   - Varje scen eller spel deklarerar frivilligt sin lista, till exempel `voice_commands = {"starta": "return", "tillbaka": "escape"}`.
   - Menyn bygger "Starta <spelnamn>" från menu.json.
   - Scenen visar listan (en liten ruta "Säg: …") och vad som hördes.
4. **Säkerhet:** röst får aldrig skapa en träff eller poäng. Den motsvarar bara knapptryck.
5. **Mätning före bygge:** spela in 20–30 kommandon och vanligt prat med Oscar, med Kinect-mikrofonen och med kameramikrofonen. Mät andelen rätt kommandon och andelen falsklarm per timme prat.

## Kinect styr kameran i Skyttegraven (undersökt 2026-11-27, inget byggt)

**Önskemål (Jimmy):** när spelaren flyttar sig eller lutar sig följer spelets 3D-kamera med. Spelet har egna rörelser (framåt längs graven), och spelarens lutning läggs ovanpå, så att man till exempel kikar runt hörnet medan man går framåt.

**Läget i koden:**
- `content/games/infinite_trench_game.py` är bara en adapter. Den startar 3D-spelet som en egen process (`assets/games/infinite_trench/3d/skjutbana_bridge.py`) och skickar bara `SHOT <tid>` och `QUIT` på stdin.
- Kameran byggs i `trench_3d_test.py:5737 camera()` av rutt, riktning, gång, huk och terräng.
- Kika och luta finns redan, men styrs bara av spelets egen AI:
  - `brain.peek_shift` och `peek_forward` (:5779);
  - `brain.roll` → `camera_roll` (:5757);
  - `look_offset` och blickriktning (:5791).
  Det finns ingen ingång utifrån.
- posewithguns/:
  - Kinect-drivrutin (RGB, djup i mm, registrerat djup, accelerometer, uppochnedmontering).
  - MediaPipe Pose i en egen venv (`~/.venvs/posewithguns`), 17–35 ms per bild.
  - Inspelnings- och uppspelningsverktyg.
  - Inget skickas till huvudappen idag.

**Förslag:**
1. **Huvudspårare** (posewithguns-venven, egen process).
   - Huvudets 3D-position räknas fram ur MediaPipe-landmärken (näsa och öron, annars axelmitt) plus registrerat djup.
   - Lutning (roll) räknas fram ur axel- och huvudlinjen.
   - Kalibrera ett neutralläge vid spelstart med "stå still 2 s".
   - Utjämna med One Euro-filter (lite fördröjning, lite skakighet).
   - Skicka med UDP på localhost, cirka 30 Hz: `HEAD dx dy dz roll conf`, där dx, dy, dz är meter relativt neutralläget.
2. **Bryggan** vidarebefordrar som en ny stdin-rad. Den hålls frivillig: utan spårare beter sig spelet exakt som idag.
3. **I `camera()`, bredvid kika-blocket:**
   - sidled → `peek_shift`;
   - framåt/bakåt → `peek_forward`;
   - höjd → huk eller ögonhöjd;
   - lutning → `camera_roll`.
   - Allt skalas och begränsas, och adderas till spelets egen rörelse, så att "framåt + luta" ger framåt plus att man kikar runt hörnet.
   - Tappar spåraren personen eller sjunker säkerheten glider värdena tillbaka till noll på cirka 0,3 s.
4. **Risker att mäta först:**
   - Kinecten sitter i taket vid dörren, så spelaren syns snett bakifrån och ovanifrån. Ansiktsmärken saknas då ofta, och axlar plus djup kan behöva räcka.
   - Den totala fördröjningen från rörelse till bild på väggen.
   - Kinect och träffkameran delar USB2 (24,75 → 24,4 fps). Träffdetekteringen får inte försämras.
   - CPU-last tillsammans med spelet och detekteringen.
5. **Första steget (litet):**
   - Spela in 2–3 minuters lutande och sidsteg med `kinect_record.py` från taket.
   - Ta fram huvud- och lutningskurvor offline och mät brus och fördröjning.
   - Prova sedan en förhandsvisning live innan något kopplas in i spelet.

## Dart: väntar (Jimmy 2026-11-27)
- **Färger/kontrast på väggen**, särskilt paletten Pastell och den lilla Cricket-tabellen med 6 spelare. Låg prioritet; inga färgändringar utan godkännande.
- **Hål-i-hål och "Miss" utan "?":**
  - I Codex-verifieringen gav 8 projicerade prickar på exakt samma XY som ett tidigare hål automatiskt "Miss".
  - Avvaktar. Hål-i-hål är svårt och måste valideras med riktiga skott innan något ändras.

## Övrigt (idé)
- Dart: pubbakgrund.
- Dart: spelläget "Följa John".
- Dart: datorspelaren kan få en "smart" nivå som siktar optimalt för sin spridning (Tibshirani m.fl.) i stället för alltid på T20.

## F9 och riktiga kulhål — verifierat 2026-12-04

- [x] Flera F9 i samma appsession sparar separata bilder. Gårdagens PANG: sex rundfoton,
      28 upptäckta kandidathål, 17 aktuella säkra skottetiketter; fem manuella bilder efter
      automatiska rundbilder gav inga ytterligare nya hål. Ingen sessionsbegränsning.
- [x] F9 under skyddad mätning väntar nu i stället för att tappas. Automatisk rundbild har
      företräde. Live före/efter och 11/11 board-audit-selftests verifierade.
- [ ] Granska de ännu omärkta kandidaterna; publicera en tydlig skillnad mellan fotade hål,
      säkra skottetiketter och senaste nattliga modellunderlag. Inga påhittade etiketter.
- [x] Reproducerbar spellayout med `SKJUTBANA_SEED`: burkar, ballonger, snögubbar,
      darttavla och fysisk fångsttavla använder nu namngivna motorströmmar. Den äldre
      ABBA-mätningen hade olika layouter; kör om med fast frö innan nya on/off-jämförelser.
- [ ] Kontrollerad mörk testyta och kvalificerad historisk 3D-aim krävs för återstående
      kontrast-/synkfrågor. Pilot/avbrutna fall får inte räknas som godkänd verifiering.

Se docs/F9_REAL_HOLES_2026-12-04.md och docs/CAMERA_INVESTIGATIONS_2026-12-04.md.

## Burstregel och CO2-evidens — Jimmy 2026-12-04

- [ ] Koppla in spelets `burst_hit_policy` när gameplay får burstresultat:
      `all_shots` för ballonger, PANG, Shoot Don't Shoot/gisslan och AK-provet;
      `stop_after_target_hit` för Skyttegrav och framtida Wild Gunman. Skyttegrav
      får fortsätta leta efter props på bommar om spelregeln kräver det. Alla råa
      skott-ID:n/tider sparas oavsett policy. Skuggbursten är ännu inte kopplad till
      spelutfall, så ROADMAP beskriver målregeln, inte en fungerande inställning än.
- [x] Fasta weak_core-screen-resultat: 4→7 korrekta historiska CO2-enkelskott av 13,
      0 nya förslag i 56 färska skuggutvärderingar av null-/reaktionskontroller (31/35
      försök hade täckning). Historiska fall användes under tidigare utforskning.
- [x] Kalibrerad live-projektorcontrast: 5 svaga singlar föreslogs där ordinarie väg
      missade; samtliga fem mappades inom 0,91 spelpixlar från begärd punkt. Det är
      projekterade provmärken, inte CO2-hål; ingen träffregel eller tröskel ändrades.
- [x] Fryst burst-omspelning från råa kamerarutor: baslinjen reproducerades exakt i
      6/6 grupper. Kandidaten (s>=19, kärna>=0,03, övriga grindar oförändrade) gav
      9/9 svaga projicerade märken i tre positiva grupper och 0 hål i tre gamla-märkens
      kontrollgrupper. Detta är inte fysisk CO2-validering och är inte inkopplat live.
- [x] Kandidatpool-/polaritetsdiagnos på de två historiska CO2-sessionerna hittade
      fler märkta positioner, men den breda mörk/ljus-kombinationen gav 13 kandidater
      i tre projicerade gammelmärkes-kontroller. Förkastad; inget ändrat i livegrindar.
      Källa: `co2_burst_join070_Aonly_20261204_v2/`.
- [x] Datainventering: bara 22 kamera-XY-etiketter har uttrycklig CO2 AR15-tagg; 28
      ytterligare board-capture-etiketter och 80 `real_rounds`-rader saknar vapentagg
      och kan inte bli CO2-facit. Samtliga 80 har matchande rå kamerastream och kan
      användas som vapengenerell fysisk regression. Oberoende fysisk CO2-holdout saknas.
- [ ] Fysisk CO2-serie med nya hål, enkelskott, dubbelskott/salvor, tomma kontroller,
      före/efter-foton och stabil bildgeometri. Håll diagnostisk återutvärdering,
      livekedja och fysisk validering åtskilda. Ingen generell tröskelsänkning.

Se docs/CO2_BURST_EVIDENCE_2026-12-04.md och rapporterna i
`/data/skjutbana/evaluation_runs/co2_evidence_followup_20261204/`.

## Projektor: burst frontier och shadowkostnad — 2026-12-04

- [x] Fryst kandidat uppspelad från fyra spatiala kontrastpass. En fast position gav
      43/43 projicerade märken vid kontrast >=0,20; över åtta positioner varierade
      utfallet (A35 union 15/24, 25/48 på upprepning, 22/24 vid 0,30 och 23/24
      vid 0,40). Noll förslag i 39 gamla-märken/ljudkontroller, noll felpositioner.
      Första .40-körningen hade överlappande markeringar och är sparad men ogiltig;
      den korrigerade körningen har tre punkter per salva. Baslinjen reproducerades
      från kamerarutorna. Bara projektion, inte fysiska kulhål.
- [x] Shadowkostnad mätt ABBA på/av/av/på i `range_target_game`: kamera 24,8–25,0 fps,
      max gap 85,6–90,3 ms under tre projicerade skott, noll tappade inspelningsrutor.
      Inga belägg för att skuggan orsakar hacken i denna korta mätning.
- [ ] Separera uppstartskalibreringens 7,6–9,0 s `pre_step`-stopp från de efterföljande
      1,9–2,2 s `HitScanner`-inläsningsstoppen; undersök kamerabacklogg efter uppstart.
- [ ] Upprepa spatial kontrastpass och samla fysiska hål före eventuell ändring av grindar.

Se docs/PROJECTOR_BURST_FRONTIER_2026-12-04.md.
