#!/bin/sh
# Runs on the Synology NAS via a recurring DSM Task Scheduler job (e.g. every
# 5 minutes). Restarts the backend if the gunicorn master process has died.
ROOT="$(cd "$(dirname "$0")" && pwd)"
PIDFILE="$ROOT/backend.pid"

if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
    exit 0
fi

nohup "$ROOT/run_backend.sh" >/dev/null 2>&1 &
