# Skjutbana

Digital skjutbana med projektor, kamera och ljuddetektion. Systemet projicerar bilder, video och spel på en vägg/tavla och detekterar träffar via kamera + mikrofon.

## Funktioner

- **Bilder och tavlor** — stillbilder projiceras, skott detekteras och markeras
- **Video** — videoklipp spelas upp, skott registreras i realtid
- **Spel** — interaktiva scenarion (Shoot/Don't Shoot, skjutbana med helfigur)
- **AI-träning** — träna AI-modellen att förbättra träffdetektering
- **Kamerakalibrering** — ArUco-baserad homografi med 24 markörer
- **LED-feedback** — Deltaco SH-LS3M styrs via Tuya-protokoll
- **Ljuddetektion** — peak-detektor (PulseAudio `parec` med 10 ms block i första hand, ffmpeg som reserv) triggar bildanalys
- **Automation/API** — lokal TCP/JSON-styrning och event-stream för externa test- och AI-skript
- **Dart** — riktig tavla i skala 1:1, 1–6 spelare, automatisk poäng med två mätningar per pil (`content/games/dart/`)
- **Kinect / PoseWithGuns** — under uppbyggnad: Kinect v1 i taket följer skytten (kroppsställning, gester).
  Fristående från träffdetekteringen, se `posewithguns/README.md` och `HARDWARE.md`

## Snabbstart

```bash
python main.py
```

Kräver: Python 3.10+, pygame, opencv-python, numpy, ffmpeg i PATH.

Slå på projektorn före programstart. Trycket på projektorns strömknapp kan
flytta bilden lite. Vid varje vanlig programstart med projektorn ansluten
visar programmet kalibreringsmarkörer och mäter projektionens aktuella läge.
Spelen utgår från den gemensamma kalibreringen. Oändlig skyttegrav begär en
ny kalibrering före 3D-start. Dart visar som standard ett eget prickrutnät vid
matchstart och använder resultatet för en lokal korrigering på darttavlan.
PANG använder den gemensamma kalibreringen och tar en ljusreferens för rummet.
Om projektorn slås av och på medan programmet körs och HDMI-anslutningen ligger
kvar, välj **Kamera → Kalibrera viewport via kamera** före nästa spel.

Om projektorskärmen saknas öppnas ett fönster på första skärmen för
tangentbord och mus, utan automatisk kamerakalibrering eller ljusreferenser.
Projektorns sparade kalibrering ändras inte av skrivbordsläget.
Om grafikkortet behåller en osynlig HDMI-skärm flyttas spelet också tillbaka
till första skärmen när projektorns startkalibrering misslyckas. Du kan även
tvinga skrivbordsläge direkt med `SKJUTBANA_DESKTOP_PREVIEW=1 python3 main.py`.

PANG skriver korta spelrader i terminalen. Fullständiga JSON-händelser för
felsökning och audit sparas i `~/.local/state/skjutbana/pang.log` (eller under
`XDG_STATE_HOME`), med rotation vid 2 MB och tre säkerhetskopior. Välj annan fil
med `SKJUTBANA_PANG_LOG=/sökväg/pang.log`. Sätt `SKJUTBANA_PANG_DEBUG=1` om även
terminalen ska visa de fullständiga spårutskrifterna.

## Kalibrering (första gången)

1. **Justera skjutgränser** — Inställningar → Justera skjutgränser. Flytta/skala den gröna ramen till projektionsytan.
2. **Kalibrera kamera** — Kamera → Kalibrera viewport via kamera. ENTER startar, vänta tills markörer hittas, sparas automatiskt (gammal kalibrering sparas som backup i `/data/skjutbana/backups/`; linsmodellen räknas fram i bakgrunden och läggs till om den är bättre). Alternativ från terminalen: `python3 -m automation.bench calibration-check --save`.
3. **Justera ljud** — Inställningar → Ljud-peak. Justera tröskeln så skott triggar men inte bakgrundsljud.

## Projektstruktur

```
main.py                  — Startpunkt
config.py                — Skärm, FPS, sökvägar
src/engine/              — Spelmotor
  app.py                 — Huvudloop
  camera/                — Kamera, hit_scanner, kalibrering
  audio/                 — Ljuddetektion
  input/                 — Träffinput och koordinattransform
  visual/                — Visualisering (träffmarkeringar, overlays)
  scenes/                — Alla scener (meny, spel, inställningar, AI)
  ai/                    — AI-modul (runtime, minne, träning)
  communication/         — TCP/JSON server + klientmotor
  events/                — Intern EventBus
  output/                — LED-styrning
automation/              — Fristående automations- och testscripts
content/                 — Menydata, inställningar, AI-minne
assets/                  — Bilder, video, spel, tavlor
```


## Självtester

Kör hela sviten från repots rot på Linux med `bubblewrap` installerat.

```bash
python3 -m automation.run_selftests
```

Köraren hittar `automation/*selftest*.py` och kör upp till tre moduler parallellt
med SDL:s dummy-drivrutiner. Varje modul får egen process- och nätverksnamnrymd
med lokal loopback, privat `/dev`, `/tmp` och `/data` samt skrivskyddad åtkomst
till repot och befintliga testbilder i `/data/skjutbana/hole_library`.
Varje modulrad visar status och tid. Vid fel visas slutet av testutskriften.
Körningen ger felkod om en modul fallerar eller överskrider sin tidsgräns.
Standardgränsen är 600 sekunder per modul. Exempelvis kör
`python3 -m automation.run_selftests --jobs 2 --timeout 300` två moduler åt gången.

## Tidsbegränsad avstängning på Linux

Sätt `SKJUTBANA_BOUNDED_SHUTDOWN=1` i startmiljön för att använda en
övervakningsprocess. Flaggan är av som standard. Vid Ctrl+C eller SIGTERM
begär övervakaren att spelet lämnar sin loop och stänger sina resurser. Den
ger processen 15 sekunder för bland annat ljud, kamera och pågående skrivningar.
Om processen fastnar avslutar övervakaren spelets egen processgrupp med
SIGKILL och returnerar kod 124. Pågående skrivningar kan då vara ofullständiga.
Samma tidsgräns gäller när fönstret stängs och resursstädningen börjar.

## Automation

Starta spelet normalt och kör externa scripts från repositoryts rot. Exempel:

```bash
python3 main.py
# annan terminal:
python3 -m automation.set_window_pos
python3 -m automation.autostart_ai_training 1
```

Automation använder den gemensamma TCP/JSON-motorn i `src/engine/communication/`. För protokoll, threading-regler, commands och events: se **`NETWORK_AUTOMATION.md`**.

---

## Repeated automated AI training

With Skjutbana already running, complete F2 AI-training sessions can be run
repeatedly from another terminal:

```bash
python3 -m automation.ai_training_loop 1 100
```

The first argument is the background (1-8 or name), the second is the number
of complete runs. Note (2026-11-24): F2 in the AI test scene is now a matrix run over
all 13 backgrounds (rounds per background = iterations // 13), shots go through the
real audio queue with AR15 doubles/strings, and the report adds live-path scoring
(what the game receives, ±5 mm). F6 freeze, F7 shot effects, F8 hole profile. Results are saved under `content/ai/automation_runs/` in
machine-readable JSON/JSONL plus CSV. See `NETWORK_AUTOMATION.md` for protocol,
events and result schema.
