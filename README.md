# Audiobox Connect

**English** · [Deutsch](README_DE.md)

Your audiobook collection on the NAS, one tap away from your Creative Tonie.

The web app shows all audiobooks from a folder (e.g. on a Synology NAS), sorted by series and
with covers. Tapping an episode uploads it to one of your Creative Tonies. The app runs in the
browser and can be installed on a phone as an app (PWA). You choose the name it shows in the
browser and on the home screen yourself, e.g. "Maya's Audiobox" (`APP_NAME`).

The user interface is available in English and German (`APP_LANG`, default English).

Runs as a **Docker image** on any NAS, server or computer, or directly on a **Synology NAS**
without Docker, see [Installation](#installation).

<p>
  <img src="docs/screenshots/en/01-library.png" width="240" alt="Library with series">
  <img src="docs/screenshots/en/02-series.png" width="240" alt="Episodes of a series">
  <img src="docs/screenshots/en/03-upload-advent-calendar.png" width="240" alt="Upload dialog of an advent calendar">
</p>

## Features

- **Library:** series and episodes with covers, search, hide episodes already listened to,
  rename or hide episodes and series, set your own cover. Audiobooks can also be played right
  in the browser.
- **Upload to Creative Tonies:** a whole episode or single tracks, replacing or appending. The
  upload keeps running on the server even if you close the browser. Several uploads are
  processed one after another.
- **Parts:** multi-part stories (I–III) and advent calendars are split into parts. At first only
  part 1 or door 1 is selected; after an upload, the next part is preselected the next time.
  Single tracks can still be selected and deselected.
  <br><img src="docs/screenshots/en/04-upload-parts.png" width="300" alt="Parts with single tracks">
- **Loudness matching:** before the upload every track is brought to the same loudness
  (EBU R128, −16 LUFS), so one episode doesn't whisper while the next one booms. The files in
  your library stay untouched.
- **My Tonies & boxes:** view and rename Creative Tonies, Tonieboxes and households; delete
  and reorder the chapters of a Tonie.
  <br><img src="docs/screenshots/en/05-my-tonies.png" width="240" alt="My Tonies and boxes">
- **Cover search:** missing covers are fetched from Audible, Apple Music or YouTube, new
  audiobooks are picked up every night – nothing to start by hand.
- **For tinkerers:** a "next episode onto this Tonie" endpoint
  (`POST /creativetonies/<id>/next-episode`) for automations, WebMCP tools for AI agents
  (`client/src/webmcp.js`).

> **Important:** the app has **no login of its own**. Anyone who can reach it on the network
> can upload audiobooks to your Tonies and rename things. Run it only on your home network or
> via VPN, **never** exposed to the internet through port forwarding.

## How to organize the library

![Example folder structure](docs/screenshots/00-ordnerstruktur.png)

The app reads one folder ("Hörspiele" below). Supported formats: `.mp3`, `.m4a` and `.wma`.

| Level | Meaning |
|---|---|
| `Hörspiele/<Series>/` | The folder name is the series name as shown in the app. Name it properly ("Die Waldbande", not "waldbande"): the cover search uses it. |
| `Hörspiele/<Series>/<Episode>/` | **One folder per episode** – the normal case. A leading number becomes the episode number ("001 - Der verschwundene Schlüssel" → episode 1) and sets the order. |
| `Hörspiele/<Series>/<File>.mp3` | If the files sit **directly in the series folder**, each file is an episode of its own ("flat series", e.g. one track per episode). |
| `<Episode>/CD 1/`, `<Episode>/CD 2/` | "CD n" subfolders become separate audiobooks "(CD 1)", "(CD 2)"; the episode number comes from the folder above. |
| deeper folders | Allowed; an audiobook is always the **lowest** folder containing audio files. |

**Tags (ID3) of the files:**

- `album` – name of the audiobook. If missing, the folder name is used. With one file per
  episode, the title is used instead when `album` only contains the series name.
- `title` – name of the track; this is the chapter name on the Tonie.
- `track` – order of the tracks. If the numbers restart per CD (1, 2, 3 … 1, 2, 3), the app
  sorts by part and track.
- `disc` – several disc numbers in one folder (with the same `album`) are split into separate
  audiobooks "(Teil 1)", "(Teil 2)".
- `albumartist` – optional, shown in the upload dialog.

**Parts within an audiobook** are detected from the track titles (German keywords such as
"Teil" = part, "Türchen" = advent calendar door):

| Title | Part |
|---|---|
| `I. Die Ankunft (Teil 1)`, `I. Die Ankunft (Teil 2)` | "I. Die Ankunft" |
| `1. Türchen - Der erste Schnee (Teil 1)` | "1. Türchen - Der erste Schnee" |
| `Sternenzauber (1. Der erste Schnee, Teil 2)` | "1. Der erste Schnee" |
| `… (Inhaltsangabe)`, `Intro`, `Titelsong` | belongs to the first part |
| `… (Outro)`, `Schlusssong`, `Abspann` | belongs to the last part |

Parts are only used if at least two stories made of several tracks together cover at least
half of the audiobook. So an album of songs is not split into parts.

**Covers:** `cover.jpg` / `cover.jpeg` / `cover.png` in the episode folder (or in the series
folder for the series tile). Otherwise a cover embedded in the first file is used; otherwise
`server/scripts/fetch_covers.py` searches for one (see
[deploy/README.md](deploy/README.md#fetching-covers-later)).

**Dot files** (empty files, only the name matters):

| File | Effect |
|---|---|
| `.notonie` | This folder and everything below it is ignored – e.g. audiobooks for adults that shouldn't go onto a Tonie. |
| `.noartist` | In a series folder: the cover search leaves out the series name. For collection folders whose name has nothing to do with the audiobooks ("Geschenke von Oma"). |

Create one e.g. with `touch "Hörspiele/Hörbücher für Erwachsene/.notonie"`. Finder hides dot
files (⌘⇧. shows them); DSM File Station can upload them. Folders starting with `@`
(Synology's `@eaDir`) are always skipped.

New folders show up after the nightly refresh or a restart of the backend (Docker: restart the
container; NAS install: `./deploy/restart_backend.sh`).

## Settings: the `.env` files

Credentials and everything specific to your setup live in `.env` files. They are excluded via
`.gitignore`; the repo only contains the `*.sample` templates.

| File | Where | Purpose | Template |
|---|---|---|---|
| `.env` next to `docker-compose.yml` | Docker host | tonies.com login for the container (or set it in the Compose file) | [`docker/README.md`](docker/README.md#docker-compose-linux-mac-windows) |
| `deploy/.env` | your computer | Deploy target: NAS access (SSH), paths, host name, name and language of the app | [`deploy/deploy.env.sample`](deploy/deploy.env.sample) |
| `<REMOTE_ROOT>/.env` | on the NAS | Backend: tonies.com login, port, optional YouTube key and loudness | [`deploy/nas/env.sample`](deploy/nas/env.sample) |
| `.env` | your computer | Backend for local development (as above) | [`.env.sample`](.env.sample) |
| `client/.env.development` | in the repo | Frontend for local development: where the backend runs (nothing secret) | – |
| `http/http-client.private.env.json` | your computer | Login for the API examples in `http/toniecloud.http` (IntelliJ HTTP Client) | [`http/http-client.env.json`](http/http-client.env.json) |

## Installation

**Docker (recommended):** the image `phse/audiobox-connect` (amd64 and arm64) runs on a
Synology NAS with Container Manager, other NAS systems, Linux servers, a Raspberry Pi, Mac and
Windows. Guide with Compose file and Container Manager steps:
**[docker/README.md](docker/README.md)**.

**Synology NAS without Docker:** for models without Container Manager, or if you'd rather
deploy from source. Runs on **DSM 7.4** (tested with DSM 7.4.1 on a DS916+, previously
DSM 7.2). The guide for setup, deployment, certificates (including your own local
certificates) and Task Scheduler is in **[deploy/README.md](deploy/README.md)**.

## Local development

Requirements: Python 3.8+, Node.js (tested with 22), optionally ffmpeg (for loudness).

```bash
cp .env.sample .env                 # enter your tonies.com login

cd server
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
mkdir -p assets/covers data
ln -s "/path/to/your/audiobooks" assets/audiobooks
set -a; . ../.env; set +a
python app.py                       # backend on http://localhost:5050
```

In a second terminal:

```bash
cd client
npm install
NODE_OPTIONS=--openssl-legacy-provider npm run serve   # frontend on http://localhost:8080
```

The (older) Vue CLI 4 toolchain needs `NODE_OPTIONS=--openssl-legacy-provider` with current
Node versions. Tests: `npm test` in the `client` folder.

## Structure

- `server/` – Flask backend: reads the library, talks to the Tonie Cloud (`toniecloud/`),
  upload queue (`upload_jobs.py`), loudness (`loudness.py`), part detection
  (`track_units.py`). Also serves the built frontend.
- `client/` – Vue 2 frontend (PWA).
- `Dockerfile`, `docker/` – Docker image (entrypoint, Compose example, guide); built and
  pushed to Docker Hub by `.github/workflows/docker.yml` for every version tag.
- `deploy/` – deployment to the NAS and the scripts that run there (`deploy/nas/`).
- `scripts/` – helper scripts: measure the loudness of a collection, list the albums of an
  Apple Music artist.
- `http/` – example requests against the Tonie Cloud API.

## Origin and license

Originally created as [croesnick/toniebox-audio-match](https://github.com/croesnick/toniebox-audio-match)
by Carsten Rösnick-Neugebauer, largely rewritten since. MIT license, see [LICENSE](LICENSE).

Not an official product of tonies GmbH. "Toniebox" and "Tonies" are trademarks of tonies GmbH;
the app uses the my.tonies.com web API with your own account.
