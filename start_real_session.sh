#!/bin/bash
# Real-shot session: the normal app plus everything needed to replay and label every shot afterwards.
#  - shot-window source recording (camera MJPG around each shot + audio + events) -> /data/skjutbana/source_sessions
#  - board audits: white board photo before/after a round (Snögubbar + PANG: every round; other games: on start/exit; F9 any time) -> /data/skjutbana/board_audits
# Detection itself is unchanged (same defaults as start.sh).  See docs/BOARD_AUDIT.md.
free_gb=$(df -BG --output=avail /data | tail -1 | tr -dc '0-9')
if [ "${free_gb:-0}" -lt 8 ]; then
    echo "VARNING: bara ${free_gb} GB ledigt på /data - inspelning kan fylla disken. Avbryter (sätt FORCE=1 för att köra ändå)."
    [ "$FORCE" = "1" ] || exit 1
fi
export SKJUTBANA_SOURCE_RECORD=1
export SKJUTBANA_SOURCE_RECORD_WINDOW=1
# Idle heartbeat frame every 10 s (default 2 s cost ~4 GB/hour while waiting); shot windows are unchanged.
export SKJUTBANA_SOURCE_RECORD_WINDOW_HEARTBEAT_S=${SKJUTBANA_SOURCE_RECORD_WINDOW_HEARTBEAT_S:-10}
export SKJUTBANA_BOARD_AUDIT=1
# Lit composites of every illumination pass (scan/ring/objects) for later verification (tape folds etc.); small PNGs.
export SKJUTBANA_ILLUM_SAVE_DIR=${SKJUTBANA_ILLUM_SAVE_DIR:-/data/skjutbana/illum_composites/$(date +%Y%m%dT%H%M%S)}
# The engine's decision log is kept with the recordings (automatic real-shot truth needs it; see automation/nightly_real.py).
mkdir -p /data/skjutbana/real_session_logs
LOG=/data/skjutbana/real_session_logs/$(date +%Y%m%dT%H%M%S).log
echo "Logg: $LOG"
python3 /home/jw/skjutbana/skjutbana/main.py "$@" 2>&1 | tee -a "$LOG"
