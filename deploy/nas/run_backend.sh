#!/bin/sh
# Runs on the Synology NAS. Started by DSM Task Scheduler (triggered task,
# event "Boot-up"), and re-launched by watchdog.sh if it dies. Deployed to
# $REMOTE_ROOT/run_backend.sh by ../deploy_nas.sh, which also (re)installs
# requirements.txt into venv/.
#
# Single process with threads (not multiple worker processes): app.py keeps
# the audiobook library, cover paths, and overrides as in-process module
# state that mutating endpoints (rename, cover upload, hidden, ...) update
# directly - with -w >1, each worker process would have its own stale copy
# of that state instead of sharing one. gthread keeps concurrency without
# that split.
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT/server"
set -a
. "$ROOT/.env"
set +a
exec "$ROOT/venv/bin/gunicorn" -w 1 --threads 4 --worker-class gthread -b "127.0.0.1:${TONIE_AUDIO_MATCH_BACKEND_PORT:-8088}" --timeout 600 --pid "$ROOT/backend.pid" app:app >> "$ROOT/backend.log" 2>&1
