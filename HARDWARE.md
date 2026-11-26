# Hårdvara

## Setup

- **Dator** — Ubuntu 22.04.5, Intel i5-6600K (4 kärnor), 31 GB RAM (appen använder ~10–11 GB), NVIDIA GTX 1070 8 GB
  (används inte av appen). **En enda USB-styrkrets** (Intel 100-serien xHCI): alla USB 2.0-enheter delar 480 Mbit/s.
- **Kamera 1 (träffkamera)** — Andersson WBC-A2200, USB, 4K (3840x2160) MJPG, uppmätt ~24,7 fps
  (`cameraStats`-kommandot). `/dev/video0`/`video1`, inbyggd mikrofon.
- **Kamera 2 (skytten)** — Xbox 360 Kinect v1 (modell 1414), se avsnittet Kinect nedan.
- **Mikrofon** — inbyggd i kameran, ca 50cm från tavlan
- **Projektor** — projicerar på vägg/tavla
- **LED** — Deltaco SH-LS3M (Tuya-protokoll, version 3.3)
- **Tavla** — flerskiktad konstruktion med LED-bakljus (se lager nedan)

## Fysisk layout

```
Skytt (6m avstånd)
    │
    │  ← kulbana
    │
    ▼
┌──────────────────────────────────┐
│  Vägg                            │
│  ├─ 2mm plåt                     │
│  ├─ Ljudisolerskivor (bil) 4cm   │
│  ├─ Tomrum ~1cm med LED-list     │
│  ├─ Pappkartong (flyttlåda)      │
│  ├─ Vita A4-papper               │ ← projektionsyta
│  └─ Lappningar / markeringar     │
└──────────────────────────────────┘
    ▲
    │
  Kamera (USB, 4K)
  Mikrofon (i kameran)
  Projektor (bakom/ovanför)
```

### Tavlans lager (utifrån → in mot vägg)

1. Vita A4-papper + lappningar — projektionsyta, det kameran ser
2. Pappkartong (flyttlåda) — bärande skikt, kulor fastnar/penetrerar
3. Tomrum ~1cm med LED-list — bakljus, kan ge ljusa hål om påslagen
4. Ljudisolerskivor (bil) 4cm — dämpar ljud, fångar kulor
5. 2mm plåt — skyddar väggen
6. Vägg

## Tidslinje vid skott (6m avstånd)

1. t=0: Avfyrning
2. t=30-60ms: Kulan träffar tavlan (beroende på vapen)
3. t=~1.5ms efter träff: Mikrofon hör smällen (50cm / 340 m/s)
4. t=33-66ms efter träff: Kameran fångar frame med hålet (30fps)

Audio peak ≈ kulan har redan träffat. Pre-shot-bakgrund måste vara från innan peak_ts.

## Vapen

- Luftgevär (5mm BB): ~100-120 m/s
- CO2 AR-15 (stålkulor): ~150-200 m/s
- CO2 pistol: ~100-130 m/s
- Max 5 skott/sekund (200ms mellanrum)

## LED

- Styrs via lokal nätverksanslutning (Tuya)
- Version låst till 3.3 (SH-LS3M)
- Används för feedback (träffblink) och belysning
- Kan ge ljusa hål om påslagen (LED bakom tavlan)

## Kinect v1 (2026-11-26)

- USB-id `045e:02ae` kamera, `045e:02b0` motor, `045e:02ad` ljud (bakom en NEC USB-hubb, egen nätdel).
- Drivrutin: **libfreenect** (`sudo apt install freenect`). Kärnans `gspca_kinect` måste vara bortkopplad
  (`sudo rmmod gspca_kinect`, permanent med `blacklist gspca_kinect` i `/etc/modprobe.d/`), och udev-reglerna
  `60-libfreenect0.5.rules` ger användaren åtkomst (kör `udevadm trigger` eller koppla om efter installation).
  Inget Python-paket finns för 22.04: `posewithguns/kinect.py` är en egen ctypes-koppling (färg, djup i mm,
  djup inpassat mot färg, accelerometer, motorlutning, diod).
- Uppmätt: djup och färg 640x480 i 30 bilder/s vardera. Djupet mäts från ca 0,8 m till 4 m, med cirka 1 cm upplösning vid 2 m
  och 3–4 cm vid 4 m. Synfält 57° x 43°.
- Delar USB2-bussen med träffkameran: träffkameran 24,75 fps utan Kinect mot 24,4 fps med, inga extra luckor.
  Fler USB-kameror kräver ett PCIe-kort med en egen USB-styrkrets.
- Montering: i taket i skjutkorridoren, **upp och ned**, cirka 4 m från dörröppningen, lutad ~17° nedåt.
  Programmet känner av upp-och-ned själv med accelerometern (`y ≈ -10 m/s²`) och vänder bilderna 180°.
- Används bara av PoseWithGuns (`posewithguns/`, egen Python-miljö `~/.venvs/posewithguns`); påverkar inte
  träffdetekteringen.

## Projektorns fysiska skala (2026-11-26)

En projicerad darttavla på 451 mm mättes till 430 × 330 mm på väggen. Projektorn sträcker alltså bilden olika i x och y,
och de globala måtten `viewport_physical_width/height_cm` (90 × 70 cm) stämmer inte på höjden (den verkliga höjden
är cirka 50 cm). Dart använder en egen uppmätt skala (`~/.local/state/skjutbana/dart_scale.json`, 0,886 / 1,129 px/mm).
Den globala inställningen är inte ändrad än.
