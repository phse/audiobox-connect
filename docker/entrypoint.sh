#!/bin/sh
# Starts the backend in the container. Settings come from the container's
# environment, see docker/README.md.
set -e

if [ -z "$TONIE_AUDIO_MATCH_USER" ] || [ -z "$TONIE_AUDIO_MATCH_PASS" ]; then
  echo "TONIE_AUDIO_MATCH_USER and TONIE_AUDIO_MATCH_PASS (your tonies login) must be set." >&2
  exit 1
fi

mkdir -p /data/covers

# PUID/PGID: run as this user (e.g. the owner of the audiobook folder on the NAS),
# so renamed files and covers keep the right owner. Without them it runs as root.
RUN_AS=""
if [ -n "$PUID" ]; then
  PGID="${PGID:-$PUID}"
  chown -R "$PUID:$PGID" /data
  RUN_AS="setpriv --reuid=$PUID --regid=$PGID --clear-groups --"
fi

PIDFILE=/tmp/gunicorn.pid

# The library is read at startup. Like the nightly DSM task of the NAS install,
# the container refreshes on its own: once a day at REFRESH_AT (default 04:00, in
# TZ; "off" disables it) it downloads covers for new audiobooks and reloads the
# backend worker (gunicorn HUP), which rescans the library. At startup covers are
# fetched in the background, so the app is up right away; the worker only reloads
# if new covers arrived.
fetch_covers() {
  [ "${FETCH_COVERS:-1}" = "0" ] && return 0
  $RUN_AS python scripts/fetch_covers.py || echo "Cover fetch failed, see above." >&2
}

reload_backend() {
  [ -f "$PIDFILE" ] && kill -HUP "$(cat "$PIDFILE")" || true
}

(
  before="$(ls /data/covers | wc -l)"
  fetch_covers
  if [ "$(ls /data/covers | wc -l)" != "$before" ]; then
    echo "New covers downloaded, reloading the backend."
    reload_backend
  fi

  REFRESH_AT="${REFRESH_AT:-04:00}"
  [ "$REFRESH_AT" = "off" ] && exit 0
  while true; do
    now="$(date +%s)"
    next="$(date -d "today $REFRESH_AT" +%s)" || { echo "Invalid REFRESH_AT=$REFRESH_AT" >&2; exit 0; }
    [ "$next" -le "$now" ] && next="$(date -d "tomorrow $REFRESH_AT" +%s)"
    sleep $((next - now))
    echo "Daily refresh: covers and library rescan."
    fetch_covers
    reload_backend
  done
) &

# One worker with threads: app.py keeps the library as in-process state that
# several worker processes would each hold a stale copy of.
exec $RUN_AS gunicorn -w 1 --threads 4 --worker-class gthread \
  -b "0.0.0.0:${TONIE_AUDIO_MATCH_BACKEND_PORT}" --timeout 600 --pid "$PIDFILE" app:app
