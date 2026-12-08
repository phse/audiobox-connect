# Sourced by the deploy scripts: reads deploy/.env (not committed, copy it from
# deploy/deploy.env.sample) and checks that the required settings are there.
CONFIG_FILE="$(dirname "${BASH_SOURCE[0]}")/.env"
if [ ! -f "$CONFIG_FILE" ]; then
  echo "Missing $CONFIG_FILE - copy deploy/deploy.env.sample there and fill it in." >&2
  exit 1
fi
set -a
# shellcheck source=deploy.env.sample
. "$CONFIG_FILE"
set +a
for var in NAS_HOST REMOTE_ROOT MEDIA_DIR PUBLIC_HOST; do
  if [ -z "${!var:-}" ]; then
    echo "$var is not set in $CONFIG_FILE" >&2
    exit 1
  fi
done
