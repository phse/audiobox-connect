#!/bin/bash
# Restarts the already-deployed backend on the NAS, without syncing any code.
# Use this after adding/removing audiobook folders (or folder covers) so the
# backend picks them up - the library is only scanned once, at process start
# (see app.py's discover_audiobooks()).
#
# For code changes, use deploy_nas.sh instead.
set -euo pipefail
cd "$(dirname "$0")/.."
. deploy/load_config.sh

echo "==> Restarting backend"
ssh "$NAS_HOST" REMOTE_ROOT="$REMOTE_ROOT" 'bash -s' <<'REMOTE'
set -e
if [ -f "$REMOTE_ROOT/backend.pid" ] && kill -0 "$(cat "$REMOTE_ROOT/backend.pid")" 2>/dev/null; then
  OLD_PID="$(cat "$REMOTE_ROOT/backend.pid")"
  kill "$OLD_PID"
  for _ in $(seq 1 40); do
    kill -0 "$OLD_PID" 2>/dev/null || break
    sleep 1
  done
fi
nohup "$REMOTE_ROOT/run_backend.sh" >/dev/null 2>&1 &
disown
REMOTE

echo "==> Health check"
ssh "$NAS_HOST" REMOTE_ROOT="$REMOTE_ROOT" 'bash -s' <<'REMOTE' \
  || echo "(no ping - see $REMOTE_ROOT/backend.log; the first library scan can take a while)"
PORT="$(sed -n 's/^TONIE_AUDIO_MATCH_BACKEND_PORT=//p' "$REMOTE_ROOT/.env")"
for _ in $(seq 1 60); do curl -sf "http://127.0.0.1:${PORT:-8088}/ping" && exit 0; sleep 2; done
exit 1
REMOTE
echo
