# Överlämning till Claude inför kl. 03 den 8 december 2026

Jimmy vill att du kan ta vid på den här datorn utan att behöva läsa chatten. Det senaste uppdraget var **prestandaforskning**. De främsta kandidaterna är PANG:s första spelstart och onödig omskalning av video. Försöken ligger i separata körkataloger. Produktionskoden för dessa två optimeringar återstår att skriva om Jimmy beställer implementation. [Prioriterade uppgifter i TODO](TODO.md#prestanda-i-pang-video-och-menyer-undersökt-2026-12-07)

Projektets långsiktiga mål är 95–100 % korrekt fysisk träffdetektion även vid CO₂ och burst. Instansen samlade in kamerabilder av **projicerade testmönster** och verifierade **simulerade spelbeslut**. Något nytt oberoende facit för verkliga projektilträffar togs inte fram. Siffrorna nedan beskriver vad som faktiskt mättes.

## Arbetskopian att ta över

- Arbeta i `/home/jw/skjutbana/skjutbana` på lokala grenen `dev`. Läs [AGENTS.md](AGENTS.md) och de två första avsnitten i [CURRENT_STATE.md](CURRENT_STATE.md). Den äldre överlämningen från 6 december beskriver ingångsläget. Sedan dess har kameraåtkomsten verifierats och självtestet för renderingshistoriken passerat.
- `eec003c9` är den begärda kontrollpunkten före nästa kodomgång. Där finns bland annat de första geometri- och rumstesterna, rättningen av återanvända kamerafynd och den uppdaterade pygame-fixturen.
- `cbafd3ad8358` samlar alla 34 ändrade och nya Pythonfiler som fanns i arbetskopian när Jimmy bad att all kod skulle checkas in. Den omfattar också tidigare lokalt arbete. Instansens egna ändringar efter kontrollpunkten beskrivs nedan. En separat dokumentationscommit innehåller den här filen.
- `content/ai/settings.json` är en befintlig lokal ändring som ska ligga utanför Git. Genererade bilder, mätserier och prestandaprototyper ligger under `/data/skjutbana/evaluation_runs/`. Incheckningen är lokal.

## Projektor, kamera och kalibrering

Spelet kördes på X-display `:0`, HDMI-0, med fönstrets klientposition (2144, 86). Kameran på `/dev/video0` levererade 3840 × 2160. I en tresekundersmätning i PANG kom 74 bilder, motsvarande 24,67 bilder/s.

**Jimmy förklarade förskjutningen:** projektorn rör sig lite när han trycker på dess fysiska strömknapp. Vid vanlig programstart med projektorn ansluten gör motorn en ny kalibrering. Omstart av ett spel inne i samma process har olika beteende. Oändlig skyttegrav begär kalibrering före 3D-start. Dart har som standard ett lokalt prickrutnät vid matchstart. PANG använder den gemensamma kalibreringen och tar en ljusreferens för rummet. Om HDMI ligger kvar när projektorn stängs av och på kan programmet missa händelsen. Förslaget om ett gemensamt punktmönster vid **varje** spelstart diskuterades och önskades, men är inte implementerat. [Snabbstart och befintligt beteende](README.md#snabbstart)

| Skrivskyddad kontroll av sparad kalibrering | Maxfel före ordinarie omkalibrering | Maxfel efteråt |
|---|---:|---:|
| 6 december, kväll | 4,99 kamerapixlar | 1,44 kamerapixlar |
| 7 december, morgon | 16,88 kamerapixlar | 1,21 kamerapixlar |

Alla fyra kontroller fann 24 markörer. Gränsen var 3 kamerapixlar. Verktyget kunde tidigare skriva `FAIL` men returnera statuskod 0 när en ny passning gick att beräkna. I läsläge följer statuskoden nu bedömningen av den **sparade** kalibreringen. Med `--save` betyder framgång att en ny kalibrering sparades. Morgonens tidigare inställningar finns i `/data/skjutbana/backups/settings.backup_20261207T072230_85057_auto.json`. [Kontrollverktyget](automation/bench/calibration_check.py)

## Vad kameran såg på duken

**Statisk prickgeometri.** Två likadana serier gav 47/48 matchade prickar vardera. Samma lodräta trippel med 8 spelpixlars mellanrum gav två matchningar av tre. En äldre version av `geometryCheck` kunde räkna samma fynd två gånger. Den rättade rapporten kräver entydig matchning och stöder även en tom kontrollbild. Med ny varmkalibrering och nya positioner gav en tredje serie 48/48. Det riktade omprovet av den gamla trippeln gav 3/3 och ett separat kontrollrutnät 77/77. Ingen av de tre serierna gav extrafynd på mönsterbilder eller tomkontroller. Planerna sparades före bildtagning. De 768 unika bildtidsstämplarna och poängen per körning finns i [geometrirapporten](/data/skjutbana/evaluation_runs/room_display_check_20261206T130117_irEwwi/verification.json).

**Foton, pasteller och ljussvep.** Tre körningar använde kök kväll, vardagsrum kväll och kök nästa morgon. Varje serie omfattade två rumsfoton, fem pastellfärger, belysta syntetiska former samt cirklar. Avläsningen jämförde separata kamerareferenser med de slumpade visningarna. Den fick 18/18 rätt i varje serie, 54/54 totalt. Alla sex lodräta svep och sex ringsvep passerade tre zoner i rätt ordning. Alla sex stillakontroller låg under gränsen. Körningarna innehöll 429, 435 respektive 426 unika kamerabilder inklusive referenser. Offlineomräkning gav samma tre rapporter. Morgonens 18 visningar gick också att känna igen med föregående kvälls frysta köksreferenser. [Kamerabilder från försöket](/data/skjutbana/evaluation_runs/presentation_sequence_20261206T223129_kiFJ5Y/kamerabilder.png) · [Jämförelse över natten](/data/skjutbana/evaluation_runs/presentation_sequence_20261206T223129_kiFJ5Y/overnight_report.json)

En rapport kan räknas om utan hårdvara från repots rot. Byt `optics_01` mot `optics_02` eller `optics_03` för de andra serierna.

```sh
python3 -m automation.projected_presentation_check --replay /data/skjutbana/evaluation_runs/presentation_sequence_20261206T223129_kiFJ5Y/optics_01
```

## PANG och testautomation

- `mouseClick` köar ett vanligt vänsterklick i spelfönstrets klientkoordinater. Det använder spelets befintliga simulerade musinmatning. `geometryCheck` kan ta en given punktlista eller en tom lista. [API-dokumentation](NETWORK_AUTOMATION.md)
- Sex förplanerade fall gav förväntat utfall. De omfattade två tysta kontroller, ett klick i gränssnittet, snabba par och tripplar samt två klick med väntan på spelberedskap emellan. Fem simulerade beslut registrerades, tre HIT och två MISS. Vid snabb följd tog spelet bara första klicket innan resultatanimationen började. [Facit och utfall](/data/skjutbana/evaluation_runs/presentation_sequence_20261206T223129_kiFJ5Y/ordinary/score.json)
- I arbetsrummet `study_home` avvisade motorn ljusmasken som för stor. Första försöket att öppna läget via API fick timeout. Vid omprov stod spelet kvar i `settling` efter 55 s. UI-rättningen gör att det visar ett meddelande och erbjuder G för vanligt läge. Meddelandet syntes på duken efter 1,81 s vid omprovet. G återförde spelet till introt och Enter startade en vanlig runda. **Objektbelysningen i själva arbetsrummet är fortfarande otillgänglig.** [Verifierat lägesbyte](/data/skjutbana/evaluation_runs/presentation_sequence_20261206T223129_kiFJ5Y/recovery/report.json) · [Kamerabild av meddelandet](/data/skjutbana/evaluation_runs/presentation_sequence_20261206T223129_kiFJ5Y/recovery/unsupported_viewport.png)

## Prestandafynd och rekommenderad prioritet

Mätningarna kördes lokalt med SDL:s testdrivrutin, utan projektor eller kamera. Försöksvarianterna laddades i separata mätprocesser. Rikta en eventuell första implementation mot **PANG:s starttid**. Återanvändning av skalade videobilder är den mindre, fristående ändringen.

| Vad vi jämförde | Mätresultat | Vad Claude kan arbeta vidare med |
|---|---|---|
| PANG vid återbesök | Sju öppningar tog 3,74 s i median före introt. Rumsgrafik och kataloger tog 3,53 s, ljudbanken cirka 0,20 s. I ett separat omprov sjönk rumsladdningen från 3,68 till 1,96 s med oförändrad katalog i minnet. | Återanvänd en oförändrad katalog. Verifiera att ändrade, tillagda och borttagna innehållspaket läses in korrekt. |
| PANG vid första öppningen | 16 nya processer, fyra per variant. Dagens kod gav 3,82 s till ritad introbild. Resurssökvägar uppslagna under JSON-inläsning gav 3,14 s. Enbart `copy.deepcopy` för spelägda definitioner gav 3,61 s. Tillsammans gav de 2,91 s och 371 → 330 MiB i högsta processminne. | Pröva de två ändringarna separat i produktionskoden. Hela katalogen, alla 162 definitioner och introbilden matchade. Även nästlade listor och uppslagstabeller var separata kopior. Mätningen började efter Python-importer och SDL-start. Operativsystemets filcache tömdes inte. |
| Video under vanlig uppspelning och paus | Återanvändning av senast skalade bild minskade 239 skalningar till 120 under 240 renderingsvarv. Genomsnittlig rittid var 2,22 → 1,23 ms i uppspelning och 2,34 → 0,25 ms i paus. Hela bildföljden matchade även vid zoom och panorering. | Återanvänd den skalade bilden tills källbild eller visningsstorlek ändras. |
| Video som läser ikapp | Vid fem försenade bildrutor tog en uppdatering 29,7 → 15,7–15,8 ms om alla avkodades men endast sista konverterades till en Pygame-bild. En enrutorsuppdatering låg kvar kring 9,8 ms. Två hela filmer i vanlig takt gav ett enda ikappläsningstillfälle på 2 254 uppdateringar, då med två källbilder. | Lägre prioritet. Mät förekomsten under full belastning först. Bildinnehåll, position, paus och slutbild matchade i båda filmerna. |
| Stillastående huvudmeny | Två menyval gav 0,92 ms per full omritning mot 0,07 ms för att visa en färdig menybild. | Pröva återanvändning mellan inmatningar. Verifiera markering, rullning och mappbyte. |
| Skärmsläckare | De fyra lokala bilderna tog cirka 47 ms att förbereda vid första visningen och använde 7 680 000 byte för bildytorna vid 800 × 600. | Referensvärde om samlingen växer. |

[Första prestandastudien och arbetskopians källhashar](/data/skjutbana/evaluation_runs/ui_prestanda_20261207T074442_PPYJCg/summary.json) · [Detaljerad startprofil](/data/skjutbana/evaluation_runs/ui_prestanda_20261207T074442_PPYJCg/entry_profile.txt) · [Försöken med första spelstart och video](/data/skjutbana/evaluation_runs/ui_fordjupning_20261207T075453_9vJSyz/summary.json) · [Två hela filmer i normal takt](/data/skjutbana/evaluation_runs/ui_fordjupning_20261207T075453_9vJSyz/paced_summary.json)

De lokala försöksprogrammen heter `profile_ui.py`, `cache_probe.py`, `cold_entry.py`, `video_catchup.py` och `video_paced.py` och ligger intill respektive rapport. Använd en ny körkatalog vid omprov. Den första studiens skript skriver intill skriptfilen och bör därför kopieras till den nya katalogen innan de körs.

## Teststatus vid överlämningen

| Kontroll | Verifierat resultat |
|---|---|
| Samtliga ändrade eller nya Pythonfiler i kodcommitten | 34/34 kompilerade i minnet |
| `automation.light_room_selftest` | 18/18, omkört inför incheckningen |
| `automation.calibration_refine_selftest` | 5/5, omkört inför incheckningen |
| `automation.projected_presentation_selftest` | 3/3, omkört inför incheckningen |
| Tidigare i instansen | Renderingshistorik 27/27, tavlans bildkontroll 13/13, Dart 34/34, `light_targets_selftest` 9/9 |

Det tidigare nattfelet i renderingshistorikens pygame-fixtur är därmed verifierat rättat. Den samlade kodcommitten innehåller också äldre ändringar som fanns i arbetskopian. Hela nattliga testsviten kördes inte om som del av incheckningen. [Testloggar från första verifieringen](/data/skjutbana/evaluation_runs/room_display_check_20261206T130117_irEwwi) · [Senare UI- och bildtestloggar](/data/skjutbana/evaluation_runs/presentation_sequence_20261206T223129_kiFJ5Y)
