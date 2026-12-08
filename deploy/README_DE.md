# Betrieb auf einer Synology-NAS

[English](README.md) · **Deutsch**

Backend und Frontend laufen direkt auf der NAS, dort wo auch die Hörspiele liegen: ein einziger
Python-Prozess (gunicorn + Flask), der die API und das gebaute Frontend ausliefert. Der
Reverse-Proxy von DSM stellt ihn per HTTPS unter einem eigenen Hostnamen bereit. Web Station,
Docker oder Container Manager sind nicht nötig.

**Kompatibilität:** getestet mit **DSM 7.4.1** (DS916+, Intel) und davor DSM 7.2. Benötigt wird
nur, was DSM 7 mitbringt (`python3` 3.8, `bash`, `tar`, `curl`), plus optional das Paket
`ffmpeg8` von SynoCommunity. Andere Modelle mit DSM 7 sollten genauso laufen, sind aber
ungetestet.

```
Browser ──HTTPS──▶ DSM-Reverse-Proxy (:443) ──HTTP──▶ gunicorn 127.0.0.1:8088 ──▶ Hörspiel-Ordner
                                                                         └──────▶ tonies.de (API)
```

> Die App hat keine eigene Anmeldung – nur im Heimnetz oder per VPN betreiben, keine
> Portfreigabe im Router.

## Einmalig einrichten

### 1. SSH auf der NAS

1. DSM → **Systemsteuerung** → **Terminal & SNMP** → **SSH-Dienst aktivieren**.
2. Einen Benutzer für den Deploy nehmen oder anlegen (**Systemsteuerung** → **Benutzer und
   Gruppe**). Er muss in der Gruppe **administrators** sein, sonst lässt DSM keinen SSH-Login
   zu. Er braucht Lesezugriff auf die Hörspiel-Freigabe und Schreibzugriff auf den Ordner der
   App (Schritt 3).
3. **Systemsteuerung** → **Benutzer und Gruppe** → **Erweitert** → **Benutzer-Home-Dienst
   aktivieren** (ohne Home-Ordner kein `~/.ssh/authorized_keys`).
4. Auf deinem Rechner einen Schlüssel erzeugen und hinterlegen:

   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/tonies_nas -C tonies-deploy
   ssh-copy-id -i ~/.ssh/tonies_nas.pub deploy@nas.local
   ```

   DSM akzeptiert den Schlüssel nur bei strengen Rechten. Klappt der Login danach nicht ohne
   Passwort, auf der NAS ausführen:
   `chmod 755 ~ && chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys`.
5. Einen Eintrag in `~/.ssh/config`, damit die Skripte ohne Passwort durchlaufen:

   ```
   Host tonies-nas
     HostName nas.local
     User deploy
     IdentityFile ~/.ssh/tonies_nas
   ```

### 2. ffmpeg (für die Lautheit, empfohlen)

1. **Paket-Zentrum** → **Einstellungen** → **Paketquellen** → **Hinzufügen**: Name
   `SynoCommunity`, Ort `https://packages.synocommunity.com`.
2. Unter **Community** das Paket **ffmpeg 8** installieren.

Das Backend findet es selbst unter `/var/packages/ffmpeg8/target/bin/ffmpeg` (sonst `ffmpeg7`,
sonst `ffmpeg` im `PATH`; anderer Ort per `FFMPEG_BIN`). Ohne ffmpeg wird die Datei
unverändert hochgeladen.

### 3. Ordner auf der NAS

Ein Ordner für die App, z. B. eine eigene Freigabe `web_packages` → `/volume1/web_packages/audiobox-connect`.
Darin legt der Deploy Code, venv, Logs und Laufzeitdaten ab. In diesen Ordner kommt die
Backend-Einstellung `.env`:

```bash
ssh tonies-nas 'mkdir -p /volume1/web_packages/audiobox-connect'
# Vorlage ausfüllen und hochladen (scp/SFTP sind bei DSM oft aus, daher per cat):
cp deploy/nas/env.sample /tmp/tonies-backend.env && $EDITOR /tmp/tonies-backend.env
ssh tonies-nas 'cat > /volume1/web_packages/audiobox-connect/.env && chmod 600 /volume1/web_packages/audiobox-connect/.env' < /tmp/tonies-backend.env
rm /tmp/tonies-backend.env
```

Inhalt siehe [`nas/env.sample`](nas/env.sample): tonies.de-Login (`TONIE_AUDIO_MATCH_USER`,
`TONIE_AUDIO_MATCH_PASS`), Port (Standard 8088), optional `YOUTUBE_API_KEY` für die Cover-Suche
und Einstellungen zur Lautheit.

### 4. Deploy-Einstellungen auf deinem Rechner

```bash
cp deploy/deploy.env.sample deploy/.env
```

| Variable | Bedeutung | Beispiel |
|---|---|---|
| `NAS_HOST` | SSH-Ziel (Alias aus `~/.ssh/config`) | `tonies-nas` |
| `REMOTE_ROOT` | Ordner der App auf der NAS (Schritt 3) | `/volume1/web_packages/audiobox-connect` |
| `MEDIA_DIR` | Hörspiel-Ordner auf der NAS | `/volume1/music/Hörspiele` |
| `PUBLIC_HOST` | Hostname, unter dem die App per HTTPS erreichbar ist (Schritt 7) | `tonies.home.example.com` |
| `APP_NAME` | optional: Name der App im Browser-Tab, in der Kopfzeile und unter dem Icon auf dem Home-Bildschirm; mit Leerzeichen oder Apostroph in Anführungszeichen. Standard: `Audiobox Connect` | `"Maya's Audiobox"` |
| `APP_LANG` | optional: Sprache der Oberfläche, `en` oder `de`. Standard (auch bei unbekannten Werten): `en` | `de` |
| `WEBMCP_PARENTS` | optional: Seiten, die die App im iframe einbetten und ihre WebMCP-Werkzeuge nutzen dürfen, kommagetrennt | `https://dashboard.example.com` |

### 5. Erster Deploy

Auf deinem Rechner werden Node.js, `bash`, `ssh` und `tar` gebraucht.

```bash
./deploy/deploy_nas.sh
```

Das Skript baut das Frontend, überträgt Server-Code und Frontend per `tar` über SSH, legt die
venv an, installiert `server/requirements.txt`, verlinkt `MEDIA_DIR` nach
`server/assets/audiobooks`, startet das Backend (neu) und wartet auf `/ping`. Am Ende steht
`"pong!"`.

Der erste Start liest die Tags aller Dateien und kann bei großen Sammlungen ein, zwei Minuten
dauern. Das Log liegt in `<REMOTE_ROOT>/backend.log`.

### 6. Aufgabenplaner: Start beim Hochfahren und Wächter

DSM hat für den Aufgabenplaner keine Kommandozeile, also einmalig in der Oberfläche:
**Systemsteuerung** → **Aufgabenplaner** → **Erstellen**.

| Aufgabe | Art | Benutzer | Zeitplan | Befehl (Aufgabeneinstellungen → Benutzerdefiniertes Skript) |
|---|---|---|---|---|
| Backend starten | **Ausgelöste Aufgabe** → Benutzerdefiniertes Skript, Ereignis **Hochfahren** | Deploy-Benutzer | – | `<REMOTE_ROOT>/watchdog.sh` |
| Wächter | **Geplante Aufgabe** → Benutzerdefiniertes Skript | Deploy-Benutzer | täglich, alle 5 Minuten | `<REMOTE_ROOT>/watchdog.sh` |
| Cover holen (optional) | **Geplante Aufgabe** → Benutzerdefiniertes Skript | Deploy-Benutzer | täglich nachts | `<REMOTE_ROOT>/fetch_covers_cron.sh` |

`watchdog.sh` startet das Backend nur, wenn es nicht läuft. `fetch_covers_cron.sh` sucht
fehlende Cover und startet das Backend danach neu – damit werden auch neue Hörspiel-Ordner
erkannt.

### 7. Hostname und Reverse-Proxy

1. **DNS:** `PUBLIC_HOST` muss im Heimnetz auf die IP der NAS zeigen. Möglichkeiten:
   - ein A-Record bei deinem Domain-Anbieter auf die private IP der NAS (z. B.
     `*.home.example.com → 192.168.1.20`). Die FRITZ!Box blockiert solche Antworten
     (DNS-Rebind-Schutz): unter **Heimnetz** → **Netzwerk** → **Netzwerkeinstellungen** →
     **DNS-Rebind-Schutz** die Domain als Ausnahme eintragen.
   - ein eigener DNS-Server im Heimnetz (Pi-hole, AdGuard Home, DNS Server von DSM).
   - zum Ausprobieren ein Eintrag in `/etc/hosts` des Rechners (nicht auf dem Handy möglich).
2. **Reverse-Proxy:** **Systemsteuerung** → **Anmeldeportal** → **Erweitert** →
   **Reverse Proxy** → **Erstellen**:
   - Quelle: Protokoll **HTTPS**, Hostname `PUBLIC_HOST`, Port **443**
   - Ziel: Protokoll **HTTP**, Hostname **localhost**, Port **8088** (bzw. dein
     `TONIE_AUDIO_MATCH_BACKEND_PORT`)
3. **Zertifikat** für `PUBLIC_HOST` zuweisen, siehe nächster Abschnitt.

Danach läuft die App unter `https://PUBLIC_HOST`. Auf dem Handy: Safari → Teilen → **Zum
Home-Bildschirm**, Chrome → Menü → **App installieren**.

## Zertifikat

HTTPS mit einem Zertifikat, dem deine Geräte vertrauen, ist nötig, damit sich die App als PWA
installieren lässt und der Service Worker läuft. Drei Wege:

### A. Let's Encrypt über DSM

Wenn `PUBLIC_HOST` aus dem Internet auf Port 80 erreichbar ist (z. B. per Synology-DDNS
`*.synology.me`): **Systemsteuerung** → **Sicherheit** → **Zertifikat** → **Hinzufügen** →
**Neues Zertifikat hinzufügen** → **Zertifikat von Let's Encrypt abrufen**. DSM verlängert es
selbst. Nachteil: Die NAS muss dafür von außen erreichbar sein.

### B. Let's Encrypt per DNS-Prüfung (acme.sh)

Für eine Domain, die nur im Heimnetz auf die NAS zeigt. Die Prüfung läuft über einen
TXT-Record beim Domain-Anbieter, die NAS bleibt von außen unerreichbar. Mit
[acme.sh](https://github.com/acmesh-official/acme.sh) als root auf der NAS:

```bash
# auf der NAS, als root (sudo -i)
curl https://get.acme.sh | sh -s email=du@example.com
# Zugangsdaten des DNS-Anbieters, je nach Anbieter, siehe github.com/acmesh-official/acme.sh/wiki/dnsapi
export CF_Token=...            # Beispiel Cloudflare
~/.acme.sh/acme.sh --issue --dns dns_cf -d 'home.example.com' -d '*.home.example.com'
# ins DSM-Zertifikatslager übernehmen (verlängert sich danach per Cronjob von acme.sh)
export SYNO_USE_TEMP_ADMIN=1
~/.acme.sh/acme.sh --deploy -d 'home.example.com' --deploy-hook synology_dsm
```

Details zum Deploy-Hook: [acme.sh-Wiki, Synology DSM](https://github.com/acmesh-official/acme.sh/wiki/Synology-NAS-Guide).
Danach steht das Zertifikat unter **Systemsteuerung** → **Sicherheit** → **Zertifikat** und lässt
sich dort unter **Einstellungen** dem Reverse-Proxy-Eintrag zuweisen.

### C. Eigene lokale Zertifikate (mkcert)

Ganz ohne öffentliche Domain, z. B. mit `tonies.home.arpa` oder `tonies.fritz.box`: Du legst
deine eigene Zertifizierungsstelle (CA) an und installierst sie auf allen Geräten, die die App
nutzen. Mit [mkcert](https://github.com/FiloSottile/mkcert) auf dem Mac:

```bash
brew install mkcert
mkcert -install                          # legt die CA an und vertraut ihr auf diesem Mac
mkcert -cert-file tonies.pem -key-file tonies-key.pem tonies.home.arpa
mkcert -CAROOT                           # Ordner mit rootCA.pem (und rootCA-key.pem: geheim halten!)
```

1. **In DSM importieren:** **Systemsteuerung** → **Sicherheit** → **Zertifikat** →
   **Hinzufügen** → **Neues Zertifikat hinzufügen** → **Zertifikat importieren**:
   Privater Schlüssel `tonies-key.pem`, Zertifikat `tonies.pem`, Zwischenzertifikat
   `rootCA.pem`. Dann unter **Einstellungen** dem Reverse-Proxy-Eintrag zuweisen.
2. **Geräten die CA beibringen** (nur `rootCA.pem`, nie den Schlüssel):
   - **Weitere Macs:** `rootCA.pem` doppelklicken → Schlüsselbund **System** → Zertifikat
     öffnen → **Vertrauen** → **Immer vertrauen**.
   - **iPhone/iPad:** `rootCA.pem` per AirDrop oder Mail schicken → **Einstellungen** →
     **Profil geladen** → **Installieren**. Danach **Einstellungen** → **Allgemein** → **Info**
     → **Zertifikatsvertrauenseinstellungen** → die CA einschalten.
   - **Android:** **Einstellungen** → **Sicherheit** → **Weitere Sicherheitseinstellungen** →
     **Verschlüsselung & Anmeldedaten** → **Zertifikat installieren** → **CA-Zertifikat**
     (Bezeichnungen je nach Hersteller unterschiedlich).
   - **Windows:** `rootCA.pem` in `rootCA.crt` umbenennen, doppelklicken → **Zertifikat
     installieren** → **Lokaler Computer** → Speicher **Vertrauenswürdige
     Stammzertifizierungsstellen**.
3. Das Zertifikat gilt gut zwei Jahre; danach mit demselben `mkcert`-Befehl erneuern und in DSM
   ersetzen. Die CA bleibt dieselbe, die Geräte müssen nichts Neues installieren.

Die erzeugten `.pem`-Dateien gehören nicht ins Repo (`.gitignore` schließt `*.pem` aus).

Für die lokale Entwicklung ist kein Zertifikat nötig: `http://localhost` gilt im Browser als
sicherer Kontext.

## Im Betrieb

| Was | Befehl |
|---|---|
| Code-Änderungen ausrollen | `./deploy/deploy_nas.sh` |
| Neue Hörspiel-Ordner erkennen (Backend neu starten, ohne Deploy) | `./deploy/restart_backend.sh` |
| Log ansehen | `ssh tonies-nas 'tail -f /volume1/web_packages/audiobox-connect/backend.log'` |

Der Deploy fasst nichts an, was auf der NAS entsteht: `server/data/` (gehört/ausgeblendet,
Upload-Verlauf, Upload-Warteschlange), `server/assets/covers/` und die `.env`.

Laufende Uploads überstehen einen Deploy: Die Warteschlange liegt in
`server/data/upload_jobs.json`, ein unterbrochener Upload startet nach dem Neustart von vorn.

### Cover nachträglich holen

`server/scripts/fetch_covers.py` sucht für Hörspiele ohne Cover nacheinander bei Audible, Apple
Music (iTunes-Suche) und YouTube (nur mit `YOUTUBE_API_KEY`). Hörspiele mit Ordner-Cover,
eingebettetem Cover oder bereits geholtem Cover werden übersprungen, `--force` holt alle neu.
Automatisch per Aufgabe „Cover holen“ (Schritt 6) oder von Hand:

```bash
ssh tonies-nas 'cd /volume1/web_packages/audiobox-connect/server &&
  set -a && . ../.env && set +a &&
  ../venv/bin/python3 scripts/fetch_covers.py'
./deploy/restart_backend.sh
```

## Stolpersteine

- **`rsync`/`scp` schlagen fehl** („Permission denied“, „subsystem request failed“): Bei vielen
  DSM-Installationen sind der rsync-Dienst und SFTP aus. Die Skripte übertragen deshalb per
  `tar` über SSH.
- **`@eaDir`:** DSM legt in jedem Ordner einen versteckten Ordner `@eaDir` für Vorschaubilder an.
  Ordner mit `@` am Anfang werden übersprungen.
- **Backend startet nicht („worker failed to boot“):** Der erste Scan großer Sammlungen dauert
  länger als gunicorns Standard-Zeitlimit; `run_backend.sh` startet deshalb mit `--timeout 600`.
- **Nur ein Prozess:** gunicorn läuft mit `-w 1 --threads 4`. Bibliothek und
  Upload-Warteschlange liegen im Speicher dieses einen Prozesses; mehrere Worker hätten jeder ihre
  eigene, veraltete Kopie.
- **Langsamer Upload:** Die Lautheit wird mit `ebur128` gemessen und per Verstärkung angepasst,
  nicht mit dem `loudnorm`-Filter von ffmpeg. Der rechnet intern mit 192 kHz und ist auf
  schwachen NAS-CPUs etwa viermal langsamer.
- **`backend.log` wächst:** Es gibt keine Log-Rotation; bei Bedarf gelegentlich leeren
  (`: > backend.log`).
