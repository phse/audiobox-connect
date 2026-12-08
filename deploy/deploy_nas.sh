#!/bin/bash
# Builds the frontend locally and syncs backend + frontend to the Synology
# NAS, then (re)starts the gunicorn-served backend there. Does not touch
# cover art - that's backend-owned runtime state on the NAS, see below.
#
# Settings (NAS host, paths, public host name) come from deploy/.env - copy
# deploy/deploy.env.sample there first. One-time setup on the NAS: see
# deploy/README.md (backend .env from deploy/nas/env.sample, DSM tasks,
# reverse proxy).
set -euo pipefail
cd "$(dirname "$0")/.."
# shellcheck source=deploy.env.sample
. deploy/load_config.sh

echo "==> Building frontend"
(
  cd client
  export VUE_APP_BACKEND_SCHEME=https VUE_APP_BACKEND_HOST="$PUBLIC_HOST" VUE_APP_BACKEND_PORT=443
  export VUE_APP_WEBMCP_PARENTS="${WEBMCP_PARENTS:-}"
  export VUE_APP_NAME="${APP_NAME:-}" VUE_APP_LANG="${APP_LANG:-}"
  export NODE_OPTIONS=--openssl-legacy-provider
  npm run build
)

# DSM's rsync daemon package and SFTP subsystem are both disabled on this NAS
# and gate `rsync`/`scp`, so files are shipped over a plain tar-over-ssh pipe
# instead (works with just a normal shell + tar on the remote end).
#
# tar_sync_clean wipes the remote dir first (safe for pure build output).
# tar_sync_merge only overwrites/adds files, so it never touches remote-only
# state like server/data/listened.json, server/assets/covers/, or the
# assets/audiobooks symlink.
tar_sync_clean() {
  local_dir="$1"; remote_dir="$2"; shift 2
  ssh "$NAS_HOST" "rm -rf '$remote_dir' && mkdir -p '$remote_dir'"
  tar czf - -C "$local_dir" "$@" . | ssh "$NAS_HOST" "tar xzf - -C '$remote_dir'"
}

tar_sync_merge() {
  local_dir="$1"; remote_dir="$2"; shift 2
  ssh "$NAS_HOST" "mkdir -p '$remote_dir'"
  tar czf - -C "$local_dir" "$@" . | ssh "$NAS_HOST" "tar xzf - -C '$remote_dir'"
}

# Reuse one SSH connection for all the ssh calls below.
SSH_CTL="$(mktemp -u /tmp/deploy_nas_ssh.XXXXXX)"
export SSH_OPTS="-o ControlMaster=auto -o ControlPath=$SSH_CTL -o ControlPersist=60"
ssh() { command ssh $SSH_OPTS "$@"; }
trap 'command ssh -o ControlPath="$SSH_CTL" -O exit "$NAS_HOST" 2>/dev/null || true' EXIT

echo "==> Ensuring remote directory layout"
ssh "$NAS_HOST" "mkdir -p '$REMOTE_ROOT/server' '$REMOTE_ROOT/server/assets/covers'"

echo "==> Syncing NAS control scripts"
tar czf - -C deploy/nas run_backend.sh watchdog.sh fetch_covers_cron.sh | ssh "$NAS_HOST" "tar xzf - -C '$REMOTE_ROOT'"
ssh "$NAS_HOST" "chmod +x '$REMOTE_ROOT/run_backend.sh' '$REMOTE_ROOT/watchdog.sh' '$REMOTE_ROOT/fetch_covers_cron.sh'"

echo "==> Syncing server code"
tar_sync_merge server "$REMOTE_ROOT/server" \
  --exclude=./.venv --exclude=./__pycache__ --exclude='*.pyc' \
  --exclude=./data --exclude=./assets/audiobooks --exclude=./assets/covers \
  --exclude=./client_dist

echo "==> Syncing frontend build"
# assets/covers is excluded: it's a copy of the covers baked into the Vue
# build (via public/assets/covers), but Flask already serves /assets/covers
# straight from the NAS's own server/assets/covers/ below - shipping it
# twice would waste bandwidth.
tar_sync_clean client/dist "$REMOTE_ROOT/server/client_dist" --exclude=./assets/covers

# No cover-art sync step: $REMOTE_ROOT/server/assets/covers/ is backend-owned
# runtime state on the NAS (populated by scripts/fetch_covers.py, see
# deploy/README.md), not a deploy artifact - a deploy must never read from
# or write to it, same as server/data/listened.json below. tar_sync_merge
# above already excludes it, and being a real directory (not a symlink into
# some separately-synced location) means there's nothing else that could
# clobber it.

echo "==> Ensuring symlinks, venv, dependencies"
ssh "$NAS_HOST" REMOTE_ROOT="$REMOTE_ROOT" MEDIA_DIR="$MEDIA_DIR" 'bash -s' <<'REMOTE'
set -e
mkdir -p "$REMOTE_ROOT/server/assets/covers"
ln -sfn "$MEDIA_DIR" "$REMOTE_ROOT/server/assets/audiobooks"
if [ ! -x "$REMOTE_ROOT/venv/bin/python3" ]; then
  python3 -m venv "$REMOTE_ROOT/venv"
fi
"$REMOTE_ROOT/venv/bin/pip" install --quiet --upgrade pip
"$REMOTE_ROOT/venv/bin/pip" install --quiet -r "$REMOTE_ROOT/server/requirements.txt"
REMOTE

echo "==> Restarting backend"
ssh "$NAS_HOST" REMOTE_ROOT="$REMOTE_ROOT" 'bash -s' <<'REMOTE'
set -e
if [ -f "$REMOTE_ROOT/backend.pid" ] && kill -0 "$(cat "$REMOTE_ROOT/backend.pid")" 2>/dev/null; then
  OLD_PID="$(cat "$REMOTE_ROOT/backend.pid")"
  kill "$OLD_PID"
  # gunicorn finishes running requests first (graceful timeout 30 s, e.g. a track upload);
  # starting the new one before the old one is gone fails with "Already running on PID".
  for _ in $(seq 1 40); do
    kill -0 "$OLD_PID" 2>/dev/null || break
    sleep 1
  done
fi
nohup "$REMOTE_ROOT/run_backend.sh" >/dev/null 2>&1 &
disown
REMOTE

echo "==> Health check"
# The library scan at boot takes a few seconds - retry for up to a minute.
ssh "$NAS_HOST" REMOTE_ROOT="$REMOTE_ROOT" 'bash -s' <<'REMOTE' \
  || echo "(no ping - see $REMOTE_ROOT/backend.log)"
PORT="$(sed -n 's/^TONIE_AUDIO_MATCH_BACKEND_PORT=//p' "$REMOTE_ROOT/.env")"
for _ in $(seq 1 30); do curl -sf "http://127.0.0.1:${PORT:-8088}/ping" && exit 0; sleep 2; done
exit 1
REMOTE
echo
