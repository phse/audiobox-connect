#!/bin/sh
# Runs on the Synology NAS via a recurring DSM Task Scheduler job (e.g.
# nightly). Downloads covers only for audiobooks that don't have one yet
# (folder cover, embedded MP3 cover, and previously-downloaded
# assets/covers/<id>.* files are all left alone - see scripts/fetch_covers.py),
# then restarts the backend so any newly-downloaded covers' cover_uri shows
# up (the audiobook list is only built once at process start).
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT/server"
set -a
. "$ROOT/.env"
set +a
"$ROOT/venv/bin/python3" scripts/fetch_covers.py >> "$ROOT/fetch_covers.log" 2>&1

if [ -f "$ROOT/backend.pid" ] && kill -0 "$(cat "$ROOT/backend.pid")" 2>/dev/null; then
    kill "$(cat "$ROOT/backend.pid")"
    sleep 1
fi
nohup "$ROOT/run_backend.sh" >/dev/null 2>&1 &
