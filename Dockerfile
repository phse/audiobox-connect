# Audiobox Connect as one container: Flask/gunicorn backend serving the built
# Vue frontend. See docker/README.md (setup on a Synology NAS with Container Manager).

# --- Frontend build (platform independent, so it runs on the build machine) ---
FROM --platform=$BUILDPLATFORM node:22-bookworm-slim AS frontend
WORKDIR /client
COPY client/package.json client/package-lock.json ./
# --ignore-scripts: skips native test-only modules (deasync) that need a compiler.
RUN npm ci --no-audit --no-fund --ignore-scripts
COPY client/ ./
# No VUE_APP_BACKEND_* here: the frontend then talks to the backend on its own origin.
# Name, language and WebMCP parents are applied at runtime (server/frontend_config.py).
ENV NODE_OPTIONS=--openssl-legacy-provider
RUN npm run build && rm -rf dist/assets/covers

# --- Runtime ---
# Python 3.9: the pinned dependencies (tinytag 1.5, Flask 1.1) predate 3.10.
FROM python:3.9-slim-bookworm
# ffmpeg: loudness normalization before uploading (server/loudness.py).
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY server/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY server/ ./
COPY --from=frontend /client/dist ./client_dist
COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh

# The backend works with paths relative to /app; they point to the two volumes:
#   /audiobooks  your audiobook library (needs write access for renaming/moving)
#   /data        covers, listened/hidden state, history, upload queue
RUN rm -rf assets data \
    && mkdir assets \
    && ln -s /audiobooks assets/audiobooks \
    && ln -s /data/covers assets/covers \
    && ln -s /data data \
    && mkdir -p /audiobooks /data \
    && chmod +x /usr/local/bin/entrypoint.sh

ENV PYTHONUNBUFFERED=1 \
    TONIE_AUDIO_MATCH_BACKEND_PORT=8088
EXPOSE 8088
VOLUME ["/audiobooks", "/data"]
HEALTHCHECK --interval=60s --timeout=5s --start-period=120s \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/ping' % os.environ['TONIE_AUDIO_MATCH_BACKEND_PORT'])" || exit 1

ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
