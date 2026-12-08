# Audiobox Connect

[English](README.md) · **Deutsch**

Deine Hörspiel-Sammlung auf dem NAS, mit einem Fingertipp auf den Kreativ-Tonie.

Die Web-App zeigt alle Hörspiele aus einem Ordner (z. B. auf einer Synology-NAS) nach Serien
sortiert mit Cover an. Ein Tippen auf eine Folge lädt sie auf einen deiner Kreativ-Tonies hoch.
Die App läuft im Browser und lässt sich auf dem Handy als App installieren (PWA). Den Namen,
den sie im Browser und auf dem Home-Bildschirm trägt, vergibst du selbst, z. B. „Maya's Audiobox“
(`APP_NAME`).

Die Oberfläche gibt es auf Deutsch und Englisch (`APP_LANG=de`, Standard ist Englisch).

Läuft als **Docker-Image** auf jeder NAS, jedem Server oder Rechner, oder direkt auf einer
**Synology-NAS** ohne Docker, siehe [Installation](#installation).

<p>
  <img src="docs/screenshots/de/01-bibliothek.png" width="240" alt="Bibliothek mit Serien">
  <img src="docs/screenshots/de/02-serie.png" width="240" alt="Folgen einer Serie">
  <img src="docs/screenshots/de/03-upload-adventskalender.png" width="240" alt="Upload-Dialog eines Adventskalenders">
</p>

## Was die App kann

- **Bibliothek:** Serien und Folgen mit Cover, Suche, gehörte Folgen ausblenden, Folgen und
  Serien umbenennen, ausblenden oder ein eigenes Cover setzen. Hörspiele lassen sich auch direkt
  im Browser anhören.
- **Upload auf Kreativ-Tonies:** ganze Folge oder einzelne Titel, ersetzen oder anhängen. Der
  Upload läuft auf dem Server weiter, auch wenn du den Browser schließt. Mehrere Uploads werden
  nacheinander abgearbeitet.
- **Teile:** Mehrteiler (I–III) und Adventskalender werden in Teile gegliedert. Ausgewählt ist
  zuerst nur Teil 1 bzw. Türchen 1, nach dem Upload beim nächsten Mal automatisch der nächste
  Teil. Einzelne Titel lassen sich trotzdem ab- und anwählen.
  <br><img src="docs/screenshots/de/04-upload-teile.png" width="300" alt="Teile mit einzelnen Titeln">
- **Lautstärke angleichen:** Vor dem Upload wird jeder Titel auf dieselbe Lautheit gebracht
  (EBU R128, −16 LUFS), damit nicht eine Folge flüstert und die nächste dröhnt. Die Dateien in
  deiner Bibliothek bleiben unverändert.
- **Meine Tonies & Boxen:** Kreativ-Tonies, Tonieboxen und Haushalte ansehen und umbenennen,
  Kapitel eines Tonies löschen und umsortieren.
  <br><img src="docs/screenshots/de/05-meine-tonies.png" width="240" alt="Meine Tonies und Boxen">
- **Cover suchen:** fehlende Cover kommen von Audible, Apple Music oder YouTube, neue Hörspiele
  werden jede Nacht erkannt – nichts muss von Hand angestoßen werden.
- **Für Bastler:** Endpunkt „nächste Folge auf diesen Tonie“ (`POST /creativetonies/<id>/next-episode`)
  für Automationen, WebMCP-Werkzeuge für KI-Agenten (`client/src/webmcp.js`).

> **Wichtig:** Die App hat **keine eigene Anmeldung**. Wer sie im Netz erreicht, kann
> Hörspiele auf deine Tonies laden und Namen ändern. Betreibe sie nur im Heimnetz oder per VPN,
> **nie** per Portfreigabe offen im Internet.

## So muss die Bibliothek aufgebaut sein

![Beispiel einer Ordnerstruktur](docs/screenshots/00-ordnerstruktur.png)

Die App liest einen Ordner (unten „Hörspiele“). Unterstützt werden `.mp3`, `.m4a` und `.wma`.

| Ebene | Bedeutung |
|---|---|
| `Hörspiele/<Serie>/` | Der Ordnername ist der Name der Serie, so erscheint sie in der App. Ordentlich benennen („Die Waldbande“, nicht „waldbande“): Die Cover-Suche nutzt ihn. |
| `Hörspiele/<Serie>/<Folge>/` | **Ein Ordner pro Folge** – der Normalfall. Eine Zahl am Anfang wird zur Folgennummer („001 - Der verschwundene Schlüssel“ → Folge 1) und bestimmt die Reihenfolge. |
| `Hörspiele/<Serie>/<Datei>.mp3` | Liegen die Dateien **direkt im Serienordner**, ist jede Datei eine eigene Folge („flache Serie“, z. B. ein Titel pro Folge). |
| `<Folge>/CD 1/`, `<Folge>/CD 2/` | Unterordner „CD n“ werden zu eigenen Hörspielen „(CD 1)“, „(CD 2)“, die Folgennummer kommt vom Ordner darüber. |
| tiefere Ordner | Erlaubt; ein Hörspiel ist immer der **unterste** Ordner mit Audiodateien. |

**Tags (ID3) der Dateien:**

- `album` – Name des Hörspiels. Fehlt er, wird der Ordnername genommen. Bei einer Datei pro Folge
  wird stattdessen der Titel genommen, wenn `album` nur den Seriennamen enthält.
- `title` – Name des Titels, so landet er als Kapitel auf dem Tonie.
- `track` – Reihenfolge der Titel. Zählen die Nummern pro CD neu (1, 2, 3 … 1, 2, 3), sortiert
  die App nach Teil und Titel.
- `disc` – Mehrere CD-Nummern in einem Ordner (bei gleichem `album`) werden zu eigenen Hörspielen
  „(Teil 1)“, „(Teil 2)“ aufgeteilt.
- `albumartist` – optional, wird im Upload-Dialog angezeigt.

**Teile innerhalb eines Hörspiels** erkennt die App am Titel:

| Titel | Teil |
|---|---|
| `I. Die Ankunft (Teil 1)`, `I. Die Ankunft (Teil 2)` | „I. Die Ankunft“ |
| `1. Türchen - Der erste Schnee (Teil 1)` | „1. Türchen - Der erste Schnee“ |
| `Sternenzauber (1. Der erste Schnee, Teil 2)` | „1. Der erste Schnee“ |
| `… (Inhaltsangabe)`, `Intro`, `Titelsong` | gehört zum ersten Teil |
| `… (Outro)`, `Schlusssong`, `Abspann` | gehört zum letzten Teil |

Teile gibt es nur, wenn mindestens zwei Geschichten aus mehreren Titeln zusammen mindestens die
Hälfte des Hörspiels ausmachen. Ein Liederalbum wird also nicht in Teile zerlegt.

**Covers:** `cover.jpg` / `cover.jpeg` / `cover.png` im Ordner der Folge (bzw. der Serie für die
Serienkachel). Sonst wird ein in die erste Datei eingebettetes Cover genommen, sonst sucht
`server/scripts/fetch_covers.py` eins (siehe [deploy/README_DE.md](deploy/README_DE.md#cover-nachträglich-holen)).

**Steuerdateien mit Punkt** (leere Dateien, nur ihr Name zählt):

| Datei | Wirkung |
|---|---|
| `.notonie` | Dieser Ordner und alle darunter werden ignoriert – z. B. Hörbücher für Erwachsene, die nicht auf einen Tonie sollen. |
| `.noartist` | Im Serienordner: Die Cover-Suche lässt den Seriennamen weg. Für Sammelordner, deren Name nichts mit den Hörspielen zu tun hat („Geschenke von Oma“). |

Anlegen z. B. per `touch "Hörspiele/Hörbücher für Erwachsene/.notonie"`. Im Finder sind
Punkt-Dateien versteckt (⌘⇧. blendet sie ein); über die DSM File Station lassen sie sich
hochladen. Ordner, die mit `@` beginnen (Synologys `@eaDir`), werden immer übersprungen.

Neue Ordner erscheinen nach der nächtlichen Aktualisierung oder einem Neustart des Backends
(Docker: Container neu starten; NAS-Installation: `./deploy/restart_backend.sh`).

## Einstellungen: die `.env`-Dateien

Zugangsdaten und alles, was zu deiner Umgebung gehört, stehen in `.env`-Dateien. Diese sind per
`.gitignore` ausgeschlossen; im Repo liegen nur die Vorlagen `*.sample`.

| Datei | Wo | Wofür | Vorlage |
|---|---|---|---|
| `.env` neben `docker-compose.yml` | Docker-Rechner | tonies.de-Login für den Container (oder direkt in der Compose-Datei) | [`docker/README_DE.md`](docker/README_DE.md#docker-compose-linux-mac-windows) |
| `deploy/.env` | dein Rechner | Deploy-Ziel: NAS-Zugang (SSH), Pfade, Hostname, Name und Sprache der App | [`deploy/deploy.env.sample`](deploy/deploy.env.sample) |
| `<REMOTE_ROOT>/.env` | auf der NAS | Backend: tonies.de-Login, Port, optional YouTube-Schlüssel und Lautheit | [`deploy/nas/env.sample`](deploy/nas/env.sample) |
| `.env` | dein Rechner | Backend beim lokalen Entwickeln (wie oben) | [`.env.sample`](.env.sample) |
| `client/.env.development` | im Repo | Frontend beim lokalen Entwickeln: wo das Backend läuft (nichts Geheimes) | – |
| `http/http-client.private.env.json` | dein Rechner | Login für die API-Beispiele in `http/toniecloud.http` (IntelliJ HTTP Client) | [`http/http-client.env.json`](http/http-client.env.json) |

## Installation

**Docker (empfohlen):** das Image `phse/audiobox-connect` (amd64 und arm64) läuft auf einer
Synology-NAS mit Container Manager, anderen NAS-Systemen, Linux-Servern, einem Raspberry Pi,
Mac und Windows. Anleitung mit Compose-Datei und Schritten für Container Manager:
**[docker/README_DE.md](docker/README_DE.md)**.

**Synology-NAS ohne Docker:** für Modelle ohne Container Manager, oder wenn du lieber aus dem
Quellcode deployst. Läuft auf **DSM 7.4** (getestet mit DSM 7.4.1 auf einer DS916+, vorher
DSM 7.2). Die Anleitung für Einrichtung, Deploy, Zertifikat (auch eigene lokale Zertifikate)
und Aufgabenplaner steht in **[deploy/README_DE.md](deploy/README_DE.md)**.

## Lokal entwickeln

Voraussetzungen: Python 3.8+, Node.js (getestet mit 22), optional ffmpeg (für die Lautheit).

```bash
cp .env.sample .env                 # tonies.de-Login eintragen

cd server
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
mkdir -p assets/covers data
ln -s "/Pfad/zu/deinen/Hörspielen" assets/audiobooks
set -a; . ../.env; set +a
python app.py                       # Backend auf http://localhost:5050
```

In einem zweiten Terminal:

```bash
cd client
npm install
NODE_OPTIONS=--openssl-legacy-provider npm run serve   # Frontend auf http://localhost:8080
```

`NODE_OPTIONS=--openssl-legacy-provider` braucht die (ältere) Vue-CLI-4-Toolchain mit aktuellen
Node-Versionen. Tests: `npm test` im Ordner `client`.

## Aufbau

- `server/` – Flask-Backend: liest die Bibliothek, spricht mit der Tonie-Cloud
  (`toniecloud/`), Upload-Warteschlange (`upload_jobs.py`), Lautheit (`loudness.py`),
  Teile-Erkennung (`track_units.py`). Liefert auch das gebaute Frontend aus.
- `client/` – Vue-2-Frontend (PWA).
- `Dockerfile`, `docker/` – Docker-Image (Startskript, Compose-Beispiel, Anleitung); bei jedem
  Versions-Tag von `.github/workflows/docker.yml` gebaut und zu Docker Hub geschoben.
- `deploy/` – Deploy auf die NAS und Skripte, die dort laufen (`deploy/nas/`).
- `scripts/` – Hilfsskripte: Lautheit einer Sammlung messen, Alben eines Apple-Music-Künstlers
  auflisten.
- `http/` – Beispielanfragen an die Tonie-Cloud-API.

## Herkunft und Lizenz

Ursprünglich entstanden als [croesnick/toniebox-audio-match](https://github.com/croesnick/toniebox-audio-match)
von Carsten Rösnick-Neugebauer, seitdem weitgehend neu geschrieben. MIT-Lizenz, siehe [LICENSE](LICENSE).

Kein offizielles Produkt der tonies GmbH. „Toniebox“ und „Tonies“ sind Marken der tonies GmbH;
die App nutzt die Web-API von my.tonies.com mit deinem eigenen Konto.
