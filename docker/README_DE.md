# Betrieb mit Docker

[English](README.md) · **Deutsch**

Das Image `phse/audiobox-connect` enthält alles: Backend, Frontend und ffmpeg (für die
Lautheitsangleichung). Es läuft auf jedem Rechner mit Docker – einer Synology-NAS mit Container
Manager, einer anderen NAS, einem Linux-Server oder Raspberry Pi (64 Bit, `arm64`), einem Mac
oder Windows-PC mit Docker Desktop.

Läuft es einmal, ist nichts mehr von Hand anzustoßen: neue Hörspiele und ihre Cover erscheinen
nach der nächtlichen Aktualisierung (siehe [Bibliothek aktualisieren](#bibliothek-aktualisieren)).

> Die App hat keine eigene Anmeldung – nur im Heimnetz oder per VPN betreiben, keine
> Portfreigabe am Router.

## Was du brauchst

- deinen **tonies-Login** (my.tonies.com)
- deinen **Hörspiel-Ordner**, aufgebaut wie im [README](../README_DE.md#so-muss-die-bibliothek-aufgebaut-sein) beschrieben
- einen Ordner für die **Daten** der App (Cover, gehört/ausgeblendet, Upload-Verlauf und Warteschlange)

## Einstellungen

| Variable | Pflicht | Bedeutung |
|---|---|---|
| `TONIE_AUDIO_MATCH_USER` | ja | E-Mail-Adresse deines tonies-Logins |
| `TONIE_AUDIO_MATCH_PASS` | ja | Passwort deines tonies-Logins |
| `APP_NAME` | nein | Name im Browser-Tab, in der Kopfzeile und auf dem Homescreen, z. B. `Majas Hörspielbox` (Standard `Audiobox Connect`) |
| `APP_LANG` | nein | `en` oder `de` (Standard `en`) |
| `TZ` | nein | Zeitzone, z. B. `Europe/Berlin` – für den Upload-Verlauf und die Uhrzeit der Aktualisierung |
| `REFRESH_AT` | nein | tägliche Aktualisierung der Bibliothek, `HH:MM` in `TZ` (Standard `04:00`), `off` schaltet sie ab |
| `PUID` / `PGID` | nein | Benutzer- und Gruppen-ID, unter der die App läuft; umbenannte oder neue Dateien gehören dann ihnen. Ohne läuft sie als root |
| `FETCH_COVERS` | nein | `0` schaltet die automatische Cover-Suche ab |
| `YOUTUBE_API_KEY` | nein | erlaubt der Cover-Suche, auf YouTube-Vorschaubilder auszuweichen |
| `LOUDNORM` | nein | `0` schaltet die Lautheitsangleichung ab; `LOUDNORM_TARGET` setzt das Ziel (Standard `-16` LUFS) |
| `WEBMCP_PARENTS` | nein | Origins, die die App einbetten und ihre WebMCP-Werkzeuge aufrufen dürfen, durch Komma getrennt |

| Volume | Bedeutung |
|---|---|
| `/audiobooks` | dein Hörspiel-Ordner. **Braucht Schreibrecht**, sonst klappt das Umbenennen und Verschieben von Folgen nicht (alles andere geht auch nur lesend) |
| `/data` | die Daten der App – behalten, sie überstehen Updates |

Im Container hört die App auf Port **8088**.

## Docker Compose (Linux, Mac, Windows)

1. Lege einen Ordner an, z. B. `audiobox-connect`, und kopiere
   [`docker-compose.yml`](docker-compose.yml) hinein.
2. Lege daneben eine Datei `.env` mit deinem Login an (sie bleibt auf deinem Rechner):

   ```
   TONIE_AUDIO_MATCH_USER=du@example.com
   TONIE_AUDIO_MATCH_PASS=dein-passwort
   ```

3. Ändere in `docker-compose.yml` den Pfad vor `:/audiobooks` auf deinen Hörspiel-Ordner, z. B.
   `/home/ich/Hörspiele`, `/Users/ich/Music/Hörspiele` (Mac) oder `C:/Users/ich/Music/Hörspiele`
   (Windows). Passe `APP_NAME`, `APP_LANG` (`de`) und `TZ` an.
4. Starten:

   ```bash
   docker compose up -d
   ```

5. Öffne `http://<Rechnername-oder-IP>:8088`. Beim ersten Start liest die App die Bibliothek und
   sucht im Hintergrund Cover; sie erscheinen, sobald die Suche fertig ist.

Ohne Compose dasselbe als ein Befehl:

```bash
docker run -d --name audiobox-connect --restart unless-stopped -p 8088:8088 \
  -e TONIE_AUDIO_MATCH_USER=du@example.com -e TONIE_AUDIO_MATCH_PASS='dein-passwort' \
  -e APP_LANG=de -e TZ=Europe/Berlin \
  -v /pfad/zu/Hörspiele:/audiobooks -v /pfad/zu/audiobox-daten:/data \
  phse/audiobox-connect:latest
```

## Synology-NAS mit Container Manager

Braucht das Paket **Container Manager** (ab DSM 7.2, auf Modellen, die es unterstützen – meist
die „+“-Serie mit Intel-/AMD- oder ARM64-Prozessor). Menünamen wie in DSM 7.2; nicht jeder
Schritt ist auf jeder DSM-Version getestet.

1. **Paket-Zentrum** → **Container Manager** installieren.
2. **File Station:** einen Ordner für die App anlegen, z. B. `docker/audiobox-connect`, darin
   einen Ordner `data`.
3. **Benutzer- und Gruppen-ID herausfinden**, denen die Dateien gehören sollen (optional,
   empfohlen): der Benutzer, dem dein Hörspiel-Ordner gehört. Per SSH: `id <benutzer>` →
   `uid=1026(…) gid=100(users)`. Ohne SSH `PUID`/`PGID` weglassen; dann läuft die App als root.
4. **Container Manager** → **Projekt** → **Erstellen**:
   - **Projektname:** `audiobox-connect`
   - **Pfad:** der Ordner aus Schritt 2
   - **Quelle:** **docker-compose.yml erstellen** und den Inhalt von
     [`docker-compose.yml`](docker-compose.yml) einfügen. Ändern:
     - den Hörspiel-Pfad vor `:/audiobooks` auf deinen freigegebenen Ordner, z. B.
       `/volume1/music/Hörspiele` (in der File Station: Rechtsklick auf den Ordner →
       **Eigenschaften** → **Ort**)
     - `${TONIE_AUDIO_MATCH_USER}` und `${TONIE_AUDIO_MATCH_PASS}` durch deinen Login (Container
       Manager hat kein eigenes `.env`-Feld; die Datei bleibt auf deiner NAS)
     - `APP_NAME`, `APP_LANG`, `TZ` und aus Schritt 3 `PUID`/`PGID`
   - Die Webportal-Einstellungen überspringen (Web Station wird nicht gebraucht) → **Fertig**.
     Das Projekt wird erstellt und gestartet.
5. Öffne `http://<NAS-IP>:8088`.

Container Manager startet den Container nach einem Neustart der NAS wieder
(`restart: unless-stopped`); den Aufgabenplaner brauchst du nicht.

## HTTPS und als App installieren

Für die Installation auf dem Homescreen des Handys (PWA) braucht es HTTPS mit einem Zertifikat,
dem das Handy vertraut. Dafür einen Reverse Proxy vor Port 8088 setzen:

- **Synology:** **Systemsteuerung** → **Anmeldeportal** → **Erweitert** → **Reverse Proxy**, mit
  Ziel `localhost` Port `8088`. Hostname, DNS und Zertifikat: siehe Schritt 7 und „Zertifikat“ in
  [deploy/README_DE.md](../deploy/README_DE.md#7-hostname-und-reverse-proxy).
- **anderswo:** ein beliebiger Reverse Proxy (Caddy, Traefik, nginx Proxy Manager) mit einem
  Zertifikat für deinen Hostnamen.

Dann auf dem Handy: Safari → Teilen → **Zum Home-Bildschirm**, Chrome → Menü → **App
installieren**.

## Bibliothek aktualisieren

Die Bibliothek wird beim Start des Backends gelesen. Der Container aktualisiert sie einmal am Tag
von selbst um `REFRESH_AT` (Standard 04:00): er holt Cover für neue Hörspiele und lädt das
Backend neu, das die Bibliothek dabei neu einliest. Um neue Ordner sofort zu sehen, den Container
neu starten (Container Manager → **Container** → auswählen → **Aktion** → **Neu starten**, oder
`docker restart audiobox-connect`).

## App aktualisieren

```bash
docker compose pull && docker compose up -d
```

In Container Manager: **Projekt** → `audiobox-connect` auswählen → **Aktion** → **Stoppen**, dann
**Aktion** → **Erstellen**: das holt das neueste Image und erstellt den Container neu (nicht auf
jeder DSM-Version getestet; läuft danach noch die alte Version, vorher unter **Image** das Image
löschen). Deine Daten in `/data` bleiben.

## Logs

`docker logs -f audiobox-connect`, oder Container Manager → **Container** → `audiobox-connect` →
**Details** → **Protokoll**. Ein falscher tonies-Login zeigt sich als
`tonies login failed (HTTP 401)`.
