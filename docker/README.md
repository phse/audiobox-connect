# Running with Docker

**English** · [Deutsch](README_DE.md)

The image `phse/audiobox-connect` contains everything: backend, frontend and ffmpeg (for
loudness matching). It runs on any machine with Docker – a Synology NAS with Container
Manager, another NAS, a Linux server or a Raspberry Pi (64-bit, `arm64`), a Mac or Windows PC
with Docker Desktop.

Once it runs there is nothing left to do by hand: new audiobooks and their covers show up after
the nightly refresh (see [Updating the library](#updating-the-library)).

> The app has no login of its own – run it only on your home network or via VPN, no port
> forwarding on the router.

## What you need

- your **tonies login** (my.tonies.com)
- your **audiobook folder**, organized as described in the [README](../README.md#how-to-organize-the-library)
- a folder for the app's **data** (covers, listened/hidden state, upload history and queue)

## Settings

| Variable | Required | Meaning |
|---|---|---|
| `TONIE_AUDIO_MATCH_USER` | yes | e-mail address of your tonies login |
| `TONIE_AUDIO_MATCH_PASS` | yes | password of your tonies login |
| `APP_NAME` | no | name in the browser tab, navbar and on the home screen, e.g. `Maya's Audiobox` (default `Audiobox Connect`) |
| `APP_LANG` | no | `en` or `de` (default `en`) |
| `TZ` | no | time zone, e.g. `Europe/Berlin` – for the upload history and the refresh time |
| `REFRESH_AT` | no | daily library refresh, `HH:MM` in `TZ` (default `04:00`), `off` disables it |
| `PUID` / `PGID` | no | user and group ID the app runs as; files it renames or creates belong to them. Without them it runs as root |
| `FETCH_COVERS` | no | `0` turns off the automatic cover search |
| `YOUTUBE_API_KEY` | no | lets the cover search fall back to YouTube thumbnails |
| `LOUDNORM` | no | `0` turns off loudness matching; `LOUDNORM_TARGET` sets the target (default `-16` LUFS) |
| `WEBMCP_PARENTS` | no | origins allowed to embed the app and call its WebMCP tools, comma-separated |

| Volume | Meaning |
|---|---|
| `/audiobooks` | your audiobook folder. **Needs write access**, otherwise renaming and moving episodes fails (everything else works read-only) |
| `/data` | the app's data – keep it, it survives updates |

The app listens on port **8088** inside the container.

## Docker Compose (Linux, Mac, Windows)

1. Create a folder, e.g. `audiobox-connect`, and put [`docker-compose.yml`](docker-compose.yml)
   in it.
2. Next to it, create a file `.env` with your login (it stays on your machine):

   ```
   TONIE_AUDIO_MATCH_USER=you@example.com
   TONIE_AUDIO_MATCH_PASS=your-password
   ```

3. In `docker-compose.yml`, change the path in front of `:/audiobooks` to your audiobook
   folder, e.g. `/home/me/Audiobooks`, `/Users/me/Music/Audiobooks` (Mac) or
   `C:/Users/me/Music/Audiobooks` (Windows). Adjust `APP_NAME`, `APP_LANG` and `TZ`.
4. Start it:

   ```bash
   docker compose up -d
   ```

5. Open `http://<computer-name-or-IP>:8088`. The first start reads the library and searches
   covers in the background; they show up as soon as the search is done.

Without Compose, the same as a single command:

```bash
docker run -d --name audiobox-connect --restart unless-stopped -p 8088:8088 \
  -e TONIE_AUDIO_MATCH_USER=you@example.com -e TONIE_AUDIO_MATCH_PASS='your-password' \
  -e APP_LANG=en -e TZ=Europe/Berlin \
  -v /path/to/Audiobooks:/audiobooks -v /path/to/audiobox-data:/data \
  phse/audiobox-connect:latest
```

## Synology NAS with Container Manager

Needs the **Container Manager** package (DSM 7.2 and later, on models that support it –
mostly the "+" series with an Intel/AMD or ARM64 CPU). Menu names as in DSM 7.2; not every
step is tested on every DSM version.

1. **Package Center** → install **Container Manager**.
2. **File Station:** create a folder for the app, e.g. `docker/audiobox-connect`, and in it a
   folder `data`.
3. **Find out the user and group ID** that should own the files (optional, recommended): the
   user who owns your audiobook folder. Over SSH: `id <user>` → `uid=1026(…) gid=100(users)`.
   Without SSH, leave `PUID`/`PGID` out; then the app runs as root.
4. **Container Manager** → **Project** → **Create**:
   - **Project name:** `audiobox-connect`
   - **Path:** the folder from step 2
   - **Source:** **Create docker-compose.yml** and paste the content of
     [`docker-compose.yml`](docker-compose.yml). Change:
     - the audiobook path in front of `:/audiobooks` to your shared folder, e.g.
       `/volume1/music/Hörspiele` (in File Station: right-click the folder → **Properties** →
       **Location**)
     - `${TONIE_AUDIO_MATCH_USER}` and `${TONIE_AUDIO_MATCH_PASS}` to your login (Container
       Manager has no separate `.env` field; the file stays on your NAS)
     - `APP_NAME`, `APP_LANG`, `TZ` and, from step 3, `PUID`/`PGID`
   - Skip the web portal settings (Web Station is not needed) → **Done**. The project is built
     and started.
5. Open `http://<NAS-IP>:8088`.

Container Manager restarts the container after a reboot of the NAS (`restart: unless-stopped`);
you don't need Task Scheduler.

## HTTPS and installing it as an app

Installing it on a phone's home screen (PWA) needs HTTPS with a certificate the phone
trusts. Put a reverse proxy in front of port 8088:

- **Synology:** **Control Panel** → **Login Portal** → **Advanced** → **Reverse Proxy**, with
  destination `localhost` port `8088`. Host name, DNS and certificate: see steps 7 and
  "Certificate" in [deploy/README.md](../deploy/README.md#7-host-name-and-reverse-proxy).
- **elsewhere:** any reverse proxy (Caddy, Traefik, nginx Proxy Manager) with a certificate for
  your host name.

Then on the phone: Safari → Share → **Add to Home Screen**, Chrome → menu → **Install app**.

## Updating the library

The library is read when the backend starts. The container refreshes it on its own once a day
at `REFRESH_AT` (default 04:00): it fetches covers for new audiobooks and reloads the backend,
which reads the library again. To see new folders right away, restart the container
(Container Manager → **Container** → select it → **Action** → **Restart**, or
`docker restart audiobox-connect`).

## Updating the app

```bash
docker compose pull && docker compose up -d
```

In Container Manager: **Project** → select `audiobox-connect` → **Action** → **Stop**, then
**Action** → **Build**: this pulls the latest image and recreates the container (not tested on
every DSM version; if the old version keeps running, delete the image under **Image** first).
Your data in `/data` stays.

## Logs

`docker logs -f audiobox-connect`, or Container Manager → **Container** → `audiobox-connect` →
**Details** → **Log**. A wrong tonies login shows up as `tonies login failed (HTTP 401)`.
