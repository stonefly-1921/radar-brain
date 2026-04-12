#!/bin/bash
# natapp + radar-backend watchdog
# 断了自动拉起，每30秒检查一次

NATAPP_TOKEN="1c1ccb4008bd0d1c"
BACKEND_DIR="/root/.openclaw/agents/radar-brain/backend"
LOG="/root/.openclaw/agents/radar-brain/watchdog.log"

check_natapp() {
    curl -s --connect-timeout 3 http://127.0.0.1:4040/api/status >/dev/null 2>&1
}

check_backend() {
    curl -s --connect-timeout 3 http://127.0.0.1:8000/api/state >/dev/null 2>&1
}

restart_natapp() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] natapp 断了，重启..." >> "$LOG"
    pkill -f "natapp.*$NATAPP_TOKEN" 2>/dev/null
    sleep 1
    nohup /opt/natapp/natapp -authtoken=$NATAPP_TOKEN &>> "$LOG" &
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] natapp 已拉起" >> "$LOG"
}

restart_backend() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] backend 断了，重启..." >> "$LOG"
    pkill -f "uvicorn\|python3.*api.py" 2>/dev/null
    sleep 1
    cd "$BACKEND_DIR"
    nohup python3 -m uvicorn backend.api:app --host 0.0.0.0 --port 8000 &>> "$LOG" &
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] backend 已拉起" >> "$LOG"
}

while true; do
    if ! check_natapp; then
        restart_natapp
    fi
    if ! check_backend; then
        restart_backend
    fi
    sleep 30
done
