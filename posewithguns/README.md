# PoseWithGuns

Fristående bibliotek, under uppbyggnad, för att följa skytten med Kinect v1: kroppsställning, gester och
rörelsesekvenser. Det är för spel och träningsanalys och påverkar aldrig träffdetekteringen.
Första steget är gjort (2026-11-26): sensorn är verifierad och skelettspårningen utvärderad.

## Miljö

- Egen Python-miljö: `python3 -m venv ~/.venvs/posewithguns && ~/.venvs/posewithguns/bin/pip install mediapipe opencv-python-headless`
- Modeller: `~/.venvs/posewithguns/models/pose_landmarker_{lite,full,heavy}.task` (MediaPipe, Apache 2.0)
- Appens egen Python (numpy 2.2, OpenCV) får aldrig blandas med pose-biblioteken.
- Hårdvara och drivrutiner: se `HARDWARE.md`, avsnittet Kinect.

## Filer

- `kinect.py`: ctypes-koppling till `libfreenect_sync`. Den ger `video()` (RGB), `depth(fmt=5)` (mm) och `depth(fmt=4)`
  (mm, inpassat mot färgbilden), `accel()`, `upside_down()` och `stop()`.
- `probe/kinect_pose_probe.py`: live-test med skelett ovanpå färgbilden och djupbilden bredvid, plus latens, fps och CPU.
- `probe/kinect_record.py`: spelar in färg (MJPG .avi), djup (mm, .npz per sekund) och tidsstämplar. Den vänder bilderna
  automatiskt när Kinecten sitter upp och ned.
- `probe/kinect_replay_pose.py`: kör skelettspårning på en inspelning och skriver en uppspelningsvideo och JSONL per bild.

## Uppmätt 2026-11-26

- MediaPipe Pose, modellen full, på processorn: 17–35 ms per bild.
- Takmonterad, cirka 4 m till dörren: stående och hukande spåras bra och knästående delvis. Liggande och en person
  delvis bakom dörrkarmen spåras inte. Djupbilden visar personen även när skelettet tappas.
- Inspelningar: `/data/skjutbana/kinect_recordings/`

## Licensval

- Använd: libfreenect (Apache 2.0/GPL2), MediaPipe (Apache 2.0), RTMPose/rtmlib (Apache 2.0).
- Undvik: YOLO/ultralytics (AGPL-3.0) och OpenNI/NiTE (nedlagt och slutet).
