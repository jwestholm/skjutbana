Jag har inventerat koden utan att ändra något. **Filen kunde inte skrivas:** miljön är skrivskyddad även för `/tmp`. Här är matrisen som underlag för Jimmys godkännande.

# Röstmatris – 2026-11-27

Alla sökvägar nedan är relativa till `/home/jw/skjutbana/skjutbana`.

**Status:** förslag, inget implementerat. Frasernas igenkänning behöver provas; endast orden från det första rösttestet är redan undersökta.

**Beteckningar:** G = gemensam fras, men bara aktiv där åtgärden är tillåten. S = scen-/spelspecifik. **Spärr** = inventerad tangentåtgärd som föreslås sakna röstkommando.

## 0. Jimmys beslut 2026-11-27 (gäller före allt annat i matrisen)

1. **Inget fusk med rösten.** Rösten får aldrig skapa, ändra, rätta, ångra eller bekräfta poäng eller träffar. Det gäller även "ångra", "miss", "ändra senaste pil" och bekräftelsedialogen. Poäng rättas bara med tangentbordet.
2. **Avsluta:**
   - "avsluta" visar alltid frågan "Vill du avsluta? Ja / Nej", som besvaras med rösten "ja" / "nej" (eller tangenterna).
   - I ett spel betyder "avsluta" att lämna spelet till menyn, efter Ja. I huvudmenyn betyder det att stänga programmet, efter Ja.
   - "tillbaka" lämnar ALDRIG ett pågående spel och stänger aldrig appen. I spelets menyer och sidor betyder det föregående sida eller nivå.
3. **Detekterings- och kalibreringsinställningar:** spärrade för rösten som standard. En ny inställning ("Röst: operatörsläge", av som standard) kan öppna dem senare.
4. **Spelnamn:** "Starta <namn>" och "Öppna <menypost>" används där namnen känns igen säkert. Det mäts med inspelade prov; namn som inte känns igen säkert tas bort eller byts.
5. **Ingen rörelsestyrning med rösten** (Range, blickstyrning i Skyttegraven och liknande). Det ska Kinect göra senare.
6. **Inga textfält** i första versionen.
7. **Väckord "Spelet".**
   - Säg "Spelet" eller "Spelet, <kommando>".
   - Lyssningsläget visas på skärmen.
   - Det är aktivt i 30 s efter senaste kommandot, utan att "Spelet" behöver upprepas, och går sedan i vila.
   - I vila körs bara ett billigt filter för väckordet. Processorlasten mäts så att spelen och skottdetekteringen inte störs.

## 1. Gemensamt ordförråd

| Kanonisk fras; alternativ | Tangent/kommando | Risk och avgränsning |
|---|---|---|
| upp | ↑ | Endast aktuell scen; kan annars ändra inställningar. |
| ner | ↓ | Som ovan. |
| vänster | ← | Förflyttning, sidbyte eller värdeändring beror på scen. |
| höger | → | Som ovan. |
| välj; okej | Enter | Inte tillåtet på destruktiva eller detektionsändrande val. |
| starta; start | Enter | Endast i startläge. Inte generellt synonym för bekräfta. |
| tillbaka; bakåt | Escape | **Spärr i huvudmenyn:** Escape avslutar där programmet. |
| fortsätt | Enter eller Space, lokalt | Tangenten måste väljas efter scen/fas. |
| nästa sida | Tab, alternativt PageDown i menyn | Samma avsikt men olika tangenter. |
| föregående sida | PageUp i menyn | Ingen generell motsvarighet i alla scener. |
| ångra | Backspace | Endast uttryckligt tillåten ångra-funktion; aldrig global tangent. |
| regler | R | **Bara där R visar regler**, främst Dart utanför spel. |
| börja om | R eller N, lokalt | Kräver bekräftelse om pågående resultat försvinner. |
| förstora / förminska | + / − | Bild/video. Inte globalt: samma tangenter ändrar avstånd i burkspelet. |
| återställ bild | R | Bara bild/video; inte generell ”återställ”. |
| pausa | Space/P, lokalt | Befintliga funktioner växlar paus; inte garanterat idempotent. |
| avsluta | nytt skyddat avslutskommando | Visa fråga; först **”bekräfta avslut”** får avsluta. Ingen oskyddad Escape-mappning. |

Undvik **”meny”** och **”rätta”**, som fungerade dåligt i testet. Föreslå **”tillbaka”** respektive **”ändra senaste pil”**. Även korta godkända ord förekommer i samtal: exakt helfrasmatchning minskar risken men eliminerar den inte.

## 2. Program, menyer och omslag

### App och globala funktioner

`src/engine/app.py:510` injicerar tangenter; detta är inte en lista över globala kortkommandon.

| Tangent | Funktion och källa | Fras | Typ | Risk |
|---|---|---|---|---|
| F9 | Vit kontrollbild/board-audit, `src/engine/shot_async_v2224.py:1147` | ta kontrollbild | G | Förändrar projektionen och skriver mätdata; endast i tillåtet viloläge. |
| Fönstrets stängning | Avslutar, `src/engine/shot_async_v2224.py:1138` | avsluta → bekräfta avslut | G | Bekräftelse obligatorisk. |

**Begränsningar i befintlig `keyPress`:**

- `app.py:531` skickar `unicode=""`, `mod=NONE` och omedelbar KEYUP.
- `app.py:556` saknar namnmappning för **Backspace**, keypad-tangenter och modifierarkombinationer.
- Nedhållna tangenter och `pygame.key.get_mods()` täcks inte av denna puls.
- LED-textinmatning och burkspelets vanliga `+`/`−` kräver därför särskild hantering innan full tangentbordstäckning kan utlovas.

### Huvudmeny och alla undermenyer

Källa: `src/engine/scenes/menu.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| ↑/W, ↓/S, :264/:266 | Föregående/nästa post | upp / ner | G | Låg. |
| PageUp/←, PageDown/→, :268/:270 | En menysida bakåt/framåt | föregående sida / nästa sida; vänster/höger | G | Tab fungerar **inte** här. |
| Enter/keypad Enter, :272 | Öppna vald post | välj | G | Kontrollera postens funktion först. |
| Escape, :262 | Till övermeny | tillbaka | G | Vid roten avslutas appen, :174. Spärra där. |
| Enter på tillbaka-posten, :187 | Till övermeny | tillbaka | G | Samma avslutsrisk vid rot om sådan post skulle användas där. |

### Laddningsbild

| Tangent | Funktion och källa | Fras | Typ | Risk |
|---|---|---|---|---|
| Valfri tangent | Öppnar menyn, `src/engine/scenes/loading.py:32` | starta | S | Mappa bara denna avsikt, inte godtyckligt tal. |

### GameScene

| Tangent | Funktion och källa | Fras | Typ | Risk |
|---|---|---|---|---|
| Escape | Lämna spel, `src/engine/scenes/game.py:122` | tillbaka | G | Pågående match kan förloras: bekräfta. |
| Övriga | Vidare till spelet, :126 | Se respektive spel | S | Fasberoende. |

### OverlayScene och visuella overlays

| Tangent | Funktion och källa | Fras | Typ | Risk |
|---|---|---|---|---|
| Escape | Åter till exakt tidigare meny, `src/engine/scenes/overlay_scene.py:120` | tillbaka | G | **Fångas före den inre scenen.** |
| Övriga | Vidare till inre scen, :132 | Inre scenens lista | S | Ingen extra tangentlista. |

Scanner-debug/status och syntetiska hål-overlays har ingen egen tangenthantering i de inventerade filerna.

**Viktig befintlig krock:** när `return_menu_state` finns fångar OverlayScene Escape före exempelvis LED-redigeringens ”avbryt”, inställningssidans ”spara” och AI-träningens ”stäng rapport”. Rösten får inte beskriva ett annat beteende än den verkliga tangentvägen.

## 3. Visare och inställningar

### Bildvisare och tavlor

Källa: `src/engine/scenes/image.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| ←/A, →/D, ↑/W, ↓/S, :101 | Flytta bilden | vänster/höger/upp/ner | G | Ett steg per kommando. |
| +/keypad +/=, −/keypad −, :113/:116 | Zooma | förstora / förminska | G | Låg. |
| R, :119 | Återställ läge och zoom | återställ bild | S | Ingen dataradering. |
| Escape, :94 | Till menyn | tillbaka | G | Låg. |

### Videovisare

Källa: `src/engine/scenes/video.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| Space, :76 | Växla paus | pausa | S | Samma kommando kan även återuppta. |
| Pilar/WASD, :88 | Flytta videobilden | vänster/höger/upp/ner | G | Inte spolning. |
| +/=, −, keypad-varianter, :100 | Zoom | förstora / förminska | G | Låg. |
| R, :106 | Återställ bildläge/zoom | återställ bild | S | Ingen omstart av video utlovas. |
| Escape, :81 | Till menyn | tillbaka | G | Låg. |

### Justera skjutgränser

Källa: `src/engine/scenes/calibrate.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| Pilar, :93 | Flytta ramen | — | S | **Spärr:** ändrar fysisk geometri. |
| +/=, −, keypad-varianter, :101 | Ändra ramstorlek | — | S | Spärr. |
| R, :79 | Återgå till sparad ram | — | S | Spärr enligt strikt detektionspolicy. |
| Enter/keypad Enter, :87 | Spara viewport | — | S | Spärr. |
| Escape, :75 | Lämna | tillbaka | G | Omslaget kan fånga först. |

### Kalibrera viewport via kamera

| Tangent | Funktion och källa | Fras | Typ | Risk |
|---|---|---|---|---|
| Enter/keypad Enter | Starta kalibrering när idle, `src/engine/scenes/calibrate_camera_viewport.py:117` | — | S | **Spärr:** ändrar kalibrering. |
| R | Radera kalibrering när idle, :122 | — | S | **Spärr:** destruktivt. |
| Escape | Tillbaka, :114 | tillbaka | G | Låg. |

### Justera scanport

Källa: `src/engine/scenes/camera_test.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| Pilar, :111 | Flytta analysram | — | S | Spärr: detektionsgeometri. |
| A/D, :119 | Minska/öka bredd | — | S | Spärr. |
| W/S, :123 | Minska/öka höjd | — | S | Spärr. |
| Shift + ovanstående, :105 | Finare steg | — | S | Spärr; kräver modifierarstöd. |
| Enter/keypad Enter, :96 | Spara och lämna | — | S | Spärr. |
| Escape, :92 | Lämna utan denna sparåtgärd | tillbaka | G | Låg. |

### Kolla Scanport

| Tangent | Funktion och källa | Fras | Typ | Risk |
|---|---|---|---|---|
| Escape | Tillbaka, `src/engine/scenes/scanport_preview.py:42` | tillbaka | G | Låg. |

### Kamerarotation/spegling

Källa: `src/engine/scenes/camera_orientation_settings.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| ↑/↓, :102 | Välj fält | upp / ner | G | Endast navigering. |
| ←/→, Enter/Space, :110/:118 | Ändra rotation/spegling | — | S | Spärr: påverkar koordinater. |
| R, :122 | Standardvärden | — | S | Spärr. |
| Escape, :98 | Scenens egen väg sparar och lämnar | tillbaka | G | Omslaget kan gå förbi sparningen. |

### Grid/transform-test

| Tangent | Funktion och källa | Fras | Typ | Risk |
|---|---|---|---|---|
| C | Rensa visad träff-/ljudinformation, `src/engine/scenes/transform_debug.py:128` | rensa visningen | S | Bara diagnostik, inte träningsdata. |
| Escape | Tillbaka, :126 | tillbaka | G | Låg. |

### Ljushet

| Tangent | Funktion och källa | Fras | Typ | Risk |
|---|---|---|---|---|
| ←/↓, →/↑ | Gamma −/+0,05, `src/engine/scenes/display_settings.py:43` | — | S | Spärr i första versionen: ändrar kamerans förutsättningar. |
| R | Standardgamma, :47 | — | S | Samma. |
| Escape | Tillbaka, :40 | tillbaka | G | Låg. |

### Visuella träffar

Källa: `src/engine/scenes/visual_hits_settings.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| ↑/↓, :253 | Välj fält | upp / ner | G | Låg. |
| ←/→, :264 | Ändra värde | vänster / höger | G | Visning, inte fysisk poäng. |
| Shift + ←/→, :261 | Större steg | minska mycket / öka mycket | S | Befintlig keyPress räcker inte. |
| Enter/Space, :272 | Växla vald funktion | välj | G | Endast godkända visningsfält. |
| R, :276 | Standardvärden | återställ visningen | S | Bekräfta återställning. |
| Escape, :250 | Tillbaka | tillbaka | G | Låg. |

### Scanner debug overlay

| Tangent | Funktion och källa | Fras | Typ | Risk |
|---|---|---|---|---|
| Enter/keypad Enter/Space | Växla debugvisning, `src/engine/scenes/scanner_debug_settings.py:55` | växla felsökningsbild | S | Stör visningen; bara utanför mätning. |
| Escape | Spara/lämna enligt inre scen, :51 | tillbaka | G | Overlay-förbehåll. |

### Ljud-peak/mikrofon

Källa: `src/engine/scenes/audio_peak_settings.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| ←/→, :67 | Ändra ljudtröskel | — | S | **Spärr:** ändrar skottdetektering. |
| Shift + ←/→, :61 | Finjustera tröskel | — | S | Spärr. |
| R, :71 | Tröskel 0,10 | — | S | Spärr. |
| O, :73 | Växla ljudoverlay | visa ljudkurva | S | Toggle, inte ”alltid på”. |
| Escape, :57 | Tillbaka | tillbaka | G | Låg. |

### Fysisk setup

Källa: `src/engine/scenes/physical_setup_settings.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| ↑/↓, :171 | Välj mått | upp / ner | G | Navigering tillåten. |
| ←/→, :182 | Ändra fysiska mått | — | S | Spärr: skala/koordinater. |
| Shift + ←/→, :178 | Större steg | — | S | Spärr. |
| R, :190 | Standardmått | — | S | Spärr; värden sparas direkt. |
| Escape, :168 | Tillbaka | tillbaka | G | Låg. |

### LED/belysning

Källa: `src/engine/scenes/led_settings.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| ↑/↓, :210 | Välj rad | upp / ner | G | Låg. |
| ←/→ på version, :223 | Ändra protokollversion | — | S | Operatörsinställning. |
| Enter, :232 | Växla LED, redigera text, testa eller spara beroende på rad | välj | G | Tillåt bara säkra rader. |
| Enter på färgtest, :246; tester :145 | Blå/grön/röd/vit/av/på | välj | S | Kan påverka mätning; endast viloläge. |
| Skrivbara tecken, :197 | Device ID/IP/local key | — | S | Ingen fri diktering av anslutning/hemligheter. |
| Backspace, :193 | Ta bort sista tecken | ta bort tecken | S | **Inte ”ångra”.** Endast om textredigering godkänns. |
| Enter/Escape under redigering, :183/:188 | Klar/avbryt | klar / avbryt | S | Escape kan fångas av omslaget först. |
| Escape, :206 | Spara/lämna enligt inre scen | tillbaka | G | Overlay-förbehåll; använd explicit sparrad för säker sparning. |

### AI/modell

Källa: `src/engine/scenes/ai_settings.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| ←/A, →/D, :61 | AI-vikt −/+5 | — | S | Spärr: detektionsbeteende. |
| ↑/↓, :75 | AI-läge | — | S | Spärr. |
| C/X, :83/:88 | Min confidence upp/ner | — | S | Spärr. |
| O, :93 | Overlay | växla AI-visning | S | Visningsåtgärd. |
| L, :99 | Auto-learn | — | S | Spärr. |
| R, :105 | Nollställ minne | — | S | Spärr: destruktivt. |
| E, :109 | Exportera | exportera AI | S | Explicit operatörsläge; skriver filer. |
| I, :112 | Importera | — | S | Spärr: byter modell/minne. |
| Escape, :58 | Spara/lämna enligt inre scen | tillbaka | G | Overlay-förbehåll. |

### AI-resultat

Källa: `src/engine/scenes/ai_results.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| 1/keypad 1, :105 | Found | visa hittade | S | Låg. |
| 2/keypad 2, :109 | Top-1 | visa topp ett | S | Låg. |
| 3/keypad 3, :113 | Top-3 | visa topp tre | S | Låg. |
| 4/keypad 4, :117 | AI rätt | visa AI rätt | S | Låg. |
| ←/A, →/D, :121 | Byt bakgrundsurval | vänster / höger | G | Låg. |
| F5, :129 | Läs om resultat | uppdatera resultaten | S | Låg. |
| R/H/T, :134/:143/:152 | Radera AI-minne/historik/träningsexempel | — | S | **Spärr**, trots befintlig dubbeltrycksbekräftelse. |
| Escape | Omslaget återgår | tillbaka | G | Låg. |

## 4. AI-träning

Källor: `src/engine/scenes/ai_training.py`, `src/engine/scenes/automation_ai_training.py:99` och cursor-patch i `src/engine/shot_critical_v2223.py`.

| Tangent | Funktion och rad | Fras | Typ | Risk |
|---|---|---|---|---|
| Escape | Lämna/avbryt autokalibrering, :1768/:1796 | tillbaka | G | Pågående körning avbryts; bekräfta. Overlay kan fånga först. |
| Valfri tangent i rapport | Stäng rapport, :1777 | fortsätt | S | Tillåt ett bestämt kommando, inte alla igenkända ord. |
| Valfri tangent i review | Nästa försök, :1787 | fortsätt | S | Escape avviker. |
| F1 | Växla synlig autoträning, :1800 | växla synlig träning | S | Endast särskilt labbläge; skriver träningsdata. |
| F2 | Växla headless-träning, :1804 | växla automatisk träning | S | Samma; resurskrävande. |
| Tab | Nästa bakgrund, :1808 | nästa bakgrund | S | Inte ”nästa sida”. |
| F3 | Mus-skott-debug, `shot_critical_v2223.py:510` | — | S | Spärr: simulerade skott. |
| F4 | Latensmarkör, samma fil :518 | växla väntemarkör | S | Endast visning. |
| F6 | Frys vid skott, :1815 | — | S | Spärr: ändrar experimentförutsättningar. |
| F7 | Skotteffekter, :1820 | — | S | Labbstyrning, inte normal röstlista. |
| F8 | Hålprofil, :1824 | — | S | Spärr: ändrar syntetiskt mätmaterial. |
| R | Nollställ AI och detektion, :1829 | — | S | Spärr: destruktivt. |
| Space | Simulera skotthändelse, :1836 | — | S | **Spärr: rösten får inte skapa skott.** |

Automation-subklassen återanvänder F1/F2, med benchmark-seedning och insamlingsstart/stopp; inga ytterligare tangenter där.

## 5. Spel

Alla spel ärver Escape via GameScene/OverlayScene. **”Tillbaka” under en match bör fråga innan den lämnas.**

### Dart – setup sida 1

Raderna definieras i `content/games/dart/game.py:185`; tangenthantering :1039.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| ↑/↓, :1042 | Välj spel, spelare, datorer, datornivå, regler eller sida | upp / ner | G | Låg. |
| ←/→, :1046 | Ändra vald rad | vänster / höger | G | Tillåtet för spelregler. |
| 1–6, :1048 | Antal spelare | en spelare … sex spelare | S | Siffror gäller totalantal, inte aktuell spelare. |
| Tab, :1051 | Nästa setup-sida | nästa sida | G | Låg. |
| R, :1036 | Visa regler | regler | G | Bara setup/avslutat spel. |
| Enter/keypad Enter/Space, :1053 | Starta, eller aktivera sid-/regelrad | starta / välj | G | **Enter startar direkt på vanliga inställningsrader.** |

### Dart – setup sida 2

Rader: `content/games/dart/game.py:192`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| ↑/↓ | Välj in/ut, rundor/legs, spela klart omgången, tips eller sida | upp / ner | G | Samma hantering :1042. |
| ←/→ | Ändra vald regel | vänster / höger | G | :1046. |
| 1–6 | Byt antal spelare även här | en spelare … sex spelare | S | :1048; dold genväg. |
| Tab/R/Enter/Space | Nästa sida/regler/start eller sidval | nästa sida / regler / starta / välj | G | Samma förbehåll som sida 1. |

### Dart – setup sida 3

Rader: `content/games/dart/game.py:203`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| ↑/↓ | Välj färger, mätrand, tavelflytt, markering, prickkontroll, osäkerhetsfråga eller sida | upp / ner | G | Navigering tillåten. |
| ←/→ | Ändra vald inställning, :1046 | vänster / höger | G | **Spärra mätrand, prickkontroll och osäkerhetspolicy i första versionen.** |
| 1–6/Tab/R/Enter/Space | Som övriga setup-sidor | Som ovan | G/S | ”Välj” får inte kringgå spärrade mätinställningar. |

### Dart – regler

| Tangent | Funktion och källa | Fras | Typ | Risk |
|---|---|---|---|---|
| Valfri tangent | Stäng regler, `content/games/dart/game.py:1033` | fortsätt | S | Escape kan lämna hela spelet före denna handler. |

### Dart – spel, pauser och avslut

| Tangent | Funktion och källa | Fras | Typ | Risk |
|---|---|---|---|---|
| Enter/keypad Enter/Space mellan turer | Hoppa över återstående paus, :1087 | fortsätt | S | Respektera fysisk markering/mätning. |
| Backspace | Ångra senaste pil, :1100; även efter spel :1064 | ångra | G | Ändrar poäng. Kräver Jimmys uttryckliga undantag från poängförbudet. |
| K | Ångra och öppna korrigering, :1112 | ändra senaste pil | S | Samma undantag; **K ångrar redan innan dialogvalet.** |
| M | Registrera manuell miss, :1130 | — | S | Spärr enligt strikt poängförbud. |
| S under prepare | Spela utan mätrand, :1090 | — | S | Spärr: stänger mätstöd. |
| Enter/keypad Enter/Space efter slut | Till setup, :1060 | nytt spel | S | Ny start först i setup. |
| R under spel | Ingen regelfunktion | — | — | Gör inte ”regler” till global R. |

### Dart – bekräftelsedialog

Källa: `content/games/dart/game.py:1067`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| ←/↑, →/↓, :1069 | Välj föreslaget fält | vänster/höger/upp/ner | G | Navigering tillåten. |
| Enter/keypad Enter, :1073 | Godkänn valt fält och poäng | —; eventuellt ”bekräfta pil” efter Jimmy-beslut | S | Manuell poängtilldelning. |
| M, :1076 | Manuell miss | — | S | Samma policyfråga. |
| R, :1078 | Omskott, pilen räknas inte | skjut om | S | Förändrar resultatförlopp; kräver godkännande/bekräftelse. |

### PANG! – Ljusateljén/Vardagsrummet

Källa: `content/games/light_targets_game.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| 1/2, :465 | Antal spelare i start/slutläge | en spelare / två spelare | S | Låg. |
| 5/0, :466 | Fem/tio skott per spelare | fem skott / tio skott | S | **Tio mappas till 0.** |
| Enter/Space, :467 | Starta | starta | G | Endast start/slut/unsupported. |
| M, :459 | Växla ljud | växla spelljud | S | Inte ”miss”. |
| G, :454 | Växla objekt-highlight i intro/slut | — | S | Spärr: ändrar mätväg. |

### Skjutprylar / Can Shootout

Källa: `content/games/can_shootout_game.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| R, :849 | Ny match | börja om | S | Bekräfta under pågående match. |
| Tecknet +/keypad +, :854 | Öka avstånd | öka avstånd | S | Ändrar fysisk målskala; separat operatörsbeslut. |
| Tecknet −/keypad −, :857 | Minska avstånd | minska avstånd | S | Samma; vanlig keyPress saknar unicode. |

### Pop the Balloon

| Tangent | Funktion och källa | Fras | Typ | Risk |
|---|---|---|---|---|
| R | Starta om, `content/games/pop_the_balloon_game.py:417` | börja om | S | Bekräfta; matchpoäng försvinner. |

### Snögubbar på Charter

Källa: `content/games/snowmen_charter_game.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| 1/2, :466 | Antal spelare i intro/slut | en spelare / två spelare | S | Låg. |
| Space/Enter/keypad Enter/N, :470 | Starta från intro/slut | starta | G | Låg. |
| N under spel, :477 | Nytt spel till intro | börja om | S | Bekräfta. |

### Skjutbana – Helfigur / Range

Källa: `content/games/range_target_game.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| Space, :207 | HUD på/av | växla information | S | Låg. |
| R, :211 | Återställ spelstatus/avstånd | börja om | S | Bekräfta. |
| Nedhållen ↑/↓, :229 | Närmare/längre bort | närmare / längre bort | S | Behöver avgränsat rörelsesteg; keyPress-puls fungerar inte. |
| Nedhållen ←/→, :235 | Sidoförflyttning | vänster / höger | G | Samma tekniska lucka. |
| Shift + pilar, :224 | Snabbare förflyttning | flytta snabbt … | S | Bör vänta tills steglängd och stoppbeteende godkänts. |

### Kompetensprov AK

Källa: `content/games/kompetensprov_ak/game.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| ↑/Tab, ↓ i setup, :448 | Föregående/nästa profil | föregående profil / nästa profil | S | Tab betyder inte sida. |
| 1/2, :454 | Välj profil | profil ett / profil två | S | Provinställning. |
| ←/→, :460 | Flytta tavlan | vänster / höger | G | Endast setup. |
| R i setup, :464 | Centrera | centrera tavlan | S | Inte ”regler”. |
| Enter/keypad Enter/Space, :467 | Starta prov | starta | G | Låg. |
| Enter under fysisk firing, :497 | Börja eld upphör | avsluta serien | S | Inte app-avslut. |
| R/M under prov, :499 | Till setup | avbryt provet | S | Bekräfta. |
| Enter i review, :472 | Bekräfta manuellt facit | — | S | Spärr: facit/poäng. |
| R i review, :474 | Rensa manuella markeringar | — | S | Spärr: dataförlust. |
| A i review, :477 | Fyll manuellt facit från detektion | — | S | Spärr: risk för kontaminerat facit. |
| Space i review, :479 | Hoppa över mänskligt facit | — | S | Explicit operatörsåtgärd. |
| Enter/Space/M i resultat, :487/:491 | Till setup | nytt prov | S | Låg. |
| Tab/Z i resultat, :493 | Zonoverlay | visa zoner | S | Toggle. |

### Fysisk inspelning – tavla

Källa: `content/games/physical_capture_target.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| 1/2/3 och keypad-varianter, :36/:132 | Luftgevär/CO2 AR15/CO2 pistol, ny serie | välj luftgevär / välj AR femton / välj pistol | S | Metadata, inte detektorbyte; bekräfta korrekt vapenetikett. |
| N, :135 | Ny serie | ny serie | S | Skrivning/proveniens. |
| C, :137 | Märk klapp/utan anslag | markera kontroll | S | Får bara annotera, aldrig skapa skott. |
| H, :140 | Visa träffar | växla träffvisning | S | Låg. |

### Shoot / Don’t Shoot

| Tangent | Funktion och källa | Fras | Typ | Risk |
|---|---|---|---|---|
| Inga egna | Handler gör inget, `assets/games/shootdontshoot/shootdontshoot.py:135` | — | — | Endast gemensam tillbaka-väg. |

### Hit Context Test

Källa: `content/games/hit_context_test_v242.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| E, :281 | Tomma regioner/globalt eller region-first | — | S | Spärr: detektionsförutsättningar. |
| P, :285 | Pausa målrörelse | pausa mål | S | Endast labbläge. |
| R, :287 | Nollställ räknare | nollställ testvisning | S | Bekräfta; mätförlopp påverkas. |

### Game Objects Test

Källa: `content/games/game_objects_test_v250.py`.

| Tangent | Funktion | Fras | Typ | Risk |
|---|---|---|---|---|
| 1/2/3, :218 | Gameplay-projektilprofil låg/medel/hög | låg effekt / medeleffekt / hög effekt | S | Ändrar spelverkan, inte fysiskt vapen. Bara testläge. |
| R, :224 | Bygg om objekt/nollställ | börja om | S | Bekräfta. |

### Oändlig skyttegrav – appens adapter

| Tangent | Funktion och källa | Fras | Typ | Risk |
|---|---|---|---|---|
| Inga egna | `content/games/infinite_trench_game.py:115` vidarebefordrar inga tangenter | — | — | Appens keyPress når inte 3D-fönstret. |
| Escape via omslaget | Lämna; processen stängs vid exit, :87 | tillbaka | G | Bekräfta pågående spel. |

### Skyttegravens separata 3D-fönster

Källa: `assets/games/infinite_trench/3d/trench_3d_test.py`. Kräver framtida explicit IPC-stöd; inte fokusberoende tangenttryckning. Bryggan tar i dag emot SHOT/QUIT, `skjutbana_bridge.py:33`.

| Tangent | Funktion och rad | Fras | Typ | Risk |
|---|---|---|---|---|
| Escape | Avsluta 3D-fönstret, :5395 | lämna skyttegraven | S | Bekräfta. |
| B | Växla manuellt läge, :5408 | — | S | Spärr: bedömningsväg. |
| Space/M vid väntande bedömning | Manuell träff/miss, :5404 | — | S | **Spärr: skapar resultat.** |
| T utanför manuellt läge | Simulerad träff i mitten, :5413 | — | S | **Spärr: skapar träff.** |
| Space/P utan väntande bedömning | Paus, :5478 | pausa | S | Space har farlig dubbelbetydelse; använd P för paus. |
| R/S | Omstart samma/ny seed, :5479 | börja om / ny skyttegrav | S | Bekräfta; blockeras vid väntande bedömning. |
| 0 | Automatisk rörelse, :5486 | automatisk rörelse | S | Endast utanför blockerad bedömning. |
| 1–9 | Rörelseläge, :5487 | rörelseläge ett … nio | S | Lägesnamn kan visas som hjälp. |
| ↑/↓ | Hoppa ±25 m, :5476 | framåt tjugofem meter / bakåt tjugofem meter | S | Debug; inte normal spelstyrning. |
| Nedhållen A/D | Blickriktning, :5522 | titta vänster / titta höger | S | Kräver stegbaserad mekanik. |
| F1 | Nästa soldatpose/labbläge, :5426 | nästa soldatpose | S | Labbläge. |
| F2 | Slumpeffekter på/av, :5467 | växla miljöeffekter | S | Test/visning. |
| F3/F4/F5/F6 | Nära nedslag/flyg/artillerisalva/nedslag, :5455 | testa nära nedslag / testa flyg / testa salva / testa nedslag | S | Endast labbläge. |
| F7/F8 | Mindre/mer dimma, :5470 | mindre dimma / mer dimma | S | Visning. |
| F9/F10 | Flytta fönster upp/ner 12 px, :5418 | — | S | Spärr: projektionens placering. |
| F11 | Profilering, :5446 | växla profilering | S | Labbläge; tömmer profilmätning. |
| F12 | Skuggor på/av, :5442 | växla skuggor | S | Visning. |

## 6. Öppna/starta menyposter med namn

Detta är **namnkommandon till befintliga meny-ID:n**, inte nya tangentgenvägar. Tillåt dem från menyer; fråga först innan en pågående match lämnas.

Samtliga nedanstående radnummer avser `content/menu.json`, om inte annat anges.

| Post/källa | Föreslagen helfras |
|---|---|
| Huvudmeny :5 | öppna huvudmenyn |
| Bilder :12 | öppna bilder |
| Hitta snipern :26 | öppna hitta snipern |
| Hitta snipern 1–8 :32/:46/:60/:74/:88/:102/:116/:130 | öppna hitta snipern ett … åtta |
| Putin och Trump :146 | öppna Putin och Trump |
| Tavlor :163 | öppna tavlor |
| Papptavla 10p :178 | öppna tiopoängstavlan |
| 5 tavla :193 | öppna femtavlan |
| Skidskytte :208 | öppna skidskyttetavlan |
| Bågskytte :223 | öppna bågskyttetavlan |
| Dart, stillbild :238 | **öppna darttavlan** |
| Inskjutning :253 | öppna inskjutningstavlan |
| Putin :268 | öppna Putintavlan |
| Vit tavla :283 | öppna vita tavlan |
| Video :300 | öppna video |
| Gisslan :315 | öppna gisslan |
| Zombie :330 | öppna zombiefilmen |
| Slagfält :345 | öppna slagfält |
| Soldater :360 | öppna soldater |
| Spel :377 | öppna spel |
| Shoot / Don’t Shoot :383 | starta skjut eller avstå |
| Fysisk inspelning – tavla :406 | öppna inspelningstavlan |
| Skjutbana – Helfigur :423 | starta helfigur |
| Kompetensprov AK :439 | starta kompetensprovet |
| Dart, spelet :462 | **starta dart; starta dartspelet** |
| PANG! – Vardagsrummet :474 | starta Pang; starta vardagsrummet |
| Snögubbar på Charter :484 | starta snögubbarna |
| Skjutprylar :494 | starta skjutprylar; starta burkspelet |
| Pop the Balloon :511 | starta ballongerna |
| Hit Context Test :528 | öppna träffkontexttestet |
| Game Objects Test :545 | öppna objekttestet |
| Oändlig skyttegrav :562 | starta skyttegraven |
| Inställningar :589 | öppna inställningar |
| Justera skjutgränser :596 | öppna skjutgränser |
| Kamera :611 | öppna kamerainställningar |
| Kalibrera viewport via kamera :618 | öppna kamerakalibrering |
| Justera scanport :633 | öppna analysramen |
| Kolla Scanport :648 | öppna kameravyn |
| Kamerarotation/spegling :663 | öppna kamerariktning |
| Grid/transform-test :680 | öppna koordinattestet |
| Ljushet :695 | öppna ljushet |
| Visuella träffar :710 | öppna träffvisning |
| Scanner debug overlay :725 | öppna scannerfelsökning |
| Ljud-peak/mikrofon :740 | öppna mikrofoninställningar |
| Fysisk setup :755 | öppna fysiska mått |
| LED/belysning :770 | öppna belysning |
| AI/modell :785 | öppna AI-inställningar |
| AI-träning, mapp :802 | öppna träningsmenyn |
| AI-träning – syntetisk :817 | öppna syntetisk träning |
| Dynamisk AI-mapp, `src/engine/ai/menu_extension.py:12` | öppna AI |
| AI – Inställningar, samma fil :19 | öppna AI-inställningar |
| AI-träning, samma fil :32 | öppna AI-träning |
| AI – Resultat, samma fil :45 | öppna AI-resultat |

**Dubblett att hantera:** AI-inställningar finns både i JSON-menyn och den dynamiska AI-menyn; AI-träning finns också i flera menyvägar. Välj en uttrycklig destination per fras, inte första träff på titel eller ID.

Att öppna en kalibrerings-/detektorsida innebär **inte** tillåtelse att ändra den.

## 7. Kollisioner och skyddsregler

| Kollision | Föreslagen regel |
|---|---|
| R = regler, omstart, omskott, bildåterställning, dataradering | Ingen global ”R-fras”. Använd semantiska, lokala kommandon. |
| M = ljud, miss, tillbaka till provsetup | Ingen global M-mappning. |
| Space = start, paus, simulerat skott, manuell träff, hoppa över facit | Ingen global Space-mappning. |
| Enter = välj/starta/spara/poängbekräftelse | Tillåt efter aktuell **fas och vald rad**, inte enbart scenklass. |
| Tab = sida, bakgrund, profil eller zonoverlay | ”Nästa sida” bara där en sida faktiskt byts. |
| Escape = tillbaka, avsluta, redigeringsavbrott | Rotmenyn måste skyddas; OverlayScene-prioriteten måste respekteras. |
| Backspace = ångra pil eller radera tecken | ”Ångra” endast för pil; ”ta bort tecken” i textfält. |
| F9 = kontrollbild i appen, fönsterflytt i 3D | Två separata kommandoytor; aldrig skicka till båda. |
| Dart = stillbild och spel | ”Öppna darttavlan” respektive ”starta dartspelet”. |
| ”Starta” under väntande poängdialog | Ska inte bli Enter där; välj en explicit dialogfras om Jimmy tillåter den. |

En igenkänd fras ska bedömas mot **det tillstånd där den ska utföras**. Ett kommando som blivit inaktuellt under igenkänningen får inte följa med in i nästa dialog eller spel.

## 8. Föreslagna undantag från röststyrning

1. **Ingen skapad träff, skotthändelse eller poäng:** AI-träning Space, Skyttegrav T och manuell träff/miss; inga röstutlösta simulerade skott.
2. **Ingen radering av AI-minne, historik eller träningsexempel.**
3. **Ingen ändring av detektion:** ljudtrösklar, AI-vikt/läge/confidence, import/auto-learn, kalibrering, analysram, fysisk skala eller avstängning av mätstöd.
4. **Ingen oskyddad app-avslutning eller omstart av pågående match.**
5. **Ingen diktering av LED-hemligheter eller godtyckliga kommandon/sökvägar.**
6. F9-kontrollbild, labbkörningar och ljus-/renderändringar endast i uttryckligt tillåtna lägen.

Detta är föreslagna säkerhetsundantag från ”allt tangentbordet kan göra”. De behöver godkännas som sådana.

## 9. Beslut som behövs från Jimmy

- **Manuell poäng:** ska ”ångra”, ”ändra senaste pil”, ”bekräfta pil” och ”miss” vara tillåtna? De ändrar poängen och krockar med det uttryckliga poängförbudet. Förslaget är navigering med röst, men tangentbord för själva poängbekräftelsen tills detta är avgjort.
- Ska detektions-/kalibreringsinställningar vara helt spärrade för röst, eller finnas i ett separat operatörsläge?
- Godkänns **”avsluta” → fråga → ”bekräfta avslut”**, medan ”tillbaka” aldrig avslutar appen?
- Ska ”börja om” alltid kräva bekräftelse under match?
- Vilka föreslagna svenska spelnamn föredras, särskilt ”skjut eller avstå”, ”skjutprylar/burkspelet” och ”ballongerna”?
- Vilket fast rörelsesteg önskas för Range och Skyttegravens blickstyrning?
- Ska textfält omfattas av första versionen? Nuvarande tangentväg stödjer inte full textinmatning eller modifierare.
- Ska röst kunna sättas i ett uttryckligt **lyssningsläge av/på**? Exakt helfrasmatchning skyddar inte mot att någon råkar säga ett fristående ”starta” eller ”ångra”.

## 10. Implementationsstatus 2026-11-27 (Codex)

Avsnitt 0 är oförändrat och styr implementationen. Röst är av som standard.
`voice/README.md` beskriver worker, modellval och användning. `automation.voice_selftest`
kontrollerar helfraser, 30 s, kontextrevisioner, avslut, poängspärr och mikrofonsegmentering.

Tillåtna listor finns för meny, laddning, bild/video, röstinställningar samt spelens
uttryckliga opt-in: Dart, PANG, Snögubbar, Skjutprylar, Ballonger, Range, Kompetensprov AK
och fysisk inspelning (endast träffvisning). Okända spel får hjälp och skyddat avslut.
Dart saknar röststyrt pausöverhopp; mätning/markering får avslutas normalt.
Operatörsläge kräver tangentbord för aktivering och öppnar begränsade inställningsvägar;
alla äldre matrisrader är inte implementerade. Labbstyrning, AI-träning, textfält och
3D-fönstrets IPC är fortsatt spärrade/ej implementerade.

Inga namngenvägar är aktiverade: Dart-namnets första inspelade prov lästes aldrig upp,
och övriga namn saknar talprov. Navigering och Välj fungerar för tillåtna menyposter.
Nya talprov behövs också för Spelet och ja/nej. Befintligt inspelat material kan bara
verifiera negativa väckfall och separat aktiv ASR. Falsklarm per timme kan inte skattas
ur ett kort prov. Rapporten redovisar både träffar och missar, utan fysisk valideringsclaim.
