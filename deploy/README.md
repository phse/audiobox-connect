# Running on a Synology NAS

**English** · [Deutsch](README_DE.md)

Backend and frontend run directly on the NAS, right where the audiobooks are: a single Python
process (gunicorn + Flask) that serves the API and the built frontend. The DSM reverse proxy
makes it available via HTTPS under its own host name. Web Station, Docker or Container Manager
are not needed.

**Compatibility:** tested with **DSM 7.4.1** (DS916+, Intel) and previously DSM 7.2. All it
needs is what DSM 7 ships with (`python3` 3.8, `bash`, `tar`, `curl`), plus optionally the
`ffmpeg8` package from SynoCommunity. Other models with DSM 7 should work the same way but are
untested.

```
Browser ──HTTPS──▶ DSM reverse proxy (:443) ──HTTP──▶ gunicorn 127.0.0.1:8088 ──▶ audiobook folder
                                                                        └──────▶ tonies.com (API)
```

> The app has no login of its own – run it only on your home network or via VPN, no port
> forwarding on the router.

The DSM menu names below are the English ones; the German labels are in
[README_DE.md](README_DE.md).

## One-time setup

### 1. SSH on the NAS

1. DSM → **Control Panel** → **Terminal & SNMP** → **Enable SSH service**.
2. Use or create a user for deploying (**Control Panel** → **User & Group**). It must be in the
   **administrators** group, otherwise DSM refuses SSH logins. It needs read access to the
   audiobook shared folder and write access to the app folder (step 3).
3. **Control Panel** → **User & Group** → **Advanced** → **Enable user home service** (without a
   home folder there is no `~/.ssh/authorized_keys`).
4. Create a key on your computer and install it:

   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/tonies_nas -C tonies-deploy
   ssh-copy-id -i ~/.ssh/tonies_nas.pub deploy@nas.local
   ```

   DSM only accepts the key with strict permissions. If you still get asked for a password, run
   on the NAS: `chmod 755 ~ && chmod 700 ~/.ssh && chmod 600 ~/.ssh/authorized_keys`.
5. Add an entry to `~/.ssh/config` so the scripts run without password prompts:

   ```
   Host tonies-nas
     HostName nas.local
     User deploy
     IdentityFile ~/.ssh/tonies_nas
   ```

### 2. ffmpeg (for loudness matching, recommended)

1. **Package Center** → **Settings** → **Package Sources** → **Add**: name `SynoCommunity`,
   location `https://packages.synocommunity.com`.
2. Install the **ffmpeg 8** package from the **Community** tab.

The backend finds it at `/var/packages/ffmpeg8/target/bin/ffmpeg` (otherwise `ffmpeg7`,
otherwise `ffmpeg` in `PATH`; a different location via `FFMPEG_BIN`). Without ffmpeg the file is
uploaded unchanged.

### 3. Folder on the NAS

A folder for the app, e.g. a shared folder of its own `web_packages` →
`/volume1/web_packages/audiobox-connect`. The deploy puts code, venv, logs and runtime data in
there. The backend settings file `.env` goes into this folder:

```bash
ssh tonies-nas 'mkdir -p /volume1/web_packages/audiobox-connect'
# Fill in the template and upload it (scp/SFTP are often disabled on DSM, hence cat):
cp deploy/nas/env.sample /tmp/tonies-backend.env && $EDITOR /tmp/tonies-backend.env
ssh tonies-nas 'cat > /volume1/web_packages/audiobox-connect/.env && chmod 600 /volume1/web_packages/audiobox-connect/.env' < /tmp/tonies-backend.env
rm /tmp/tonies-backend.env
```

For the contents see [`nas/env.sample`](nas/env.sample): tonies.com login
(`TONIE_AUDIO_MATCH_USER`, `TONIE_AUDIO_MATCH_PASS`), port (default 8088), optionally
`YOUTUBE_API_KEY` for the cover search, and loudness settings.

### 4. Deploy settings on your computer

```bash
cp deploy/deploy.env.sample deploy/.env
```

| Variable | Meaning | Example |
|---|---|---|
| `NAS_HOST` | SSH target (alias from `~/.ssh/config`) | `tonies-nas` |
| `REMOTE_ROOT` | App folder on the NAS (step 3) | `/volume1/web_packages/audiobox-connect` |
| `MEDIA_DIR` | Audiobook folder on the NAS | `/volume1/music/Hörspiele` |
| `PUBLIC_HOST` | Host name the app is reachable at via HTTPS (step 7) | `tonies.home.example.com` |
| `APP_NAME` | optional: name of the app in the browser tab, the header and under the home screen icon; quote it if it contains spaces or an apostrophe. Default: `Audiobox Connect` | `"Maya's Audiobox"` |
| `APP_LANG` | optional: language of the user interface, `en` or `de`. Default (also for unknown values): `en` | `de` |
| `WEBMCP_PARENTS` | optional: pages allowed to embed the app in an iframe and use its WebMCP tools, comma-separated | `https://dashboard.example.com` |

### 5. First deploy

Your computer needs Node.js, `bash`, `ssh` and `tar`.

```bash
./deploy/deploy_nas.sh
```

The script builds the frontend, transfers server code and frontend via `tar` over SSH, creates
the venv, installs `server/requirements.txt`, links `MEDIA_DIR` to `server/assets/audiobooks`,
(re)starts the backend and waits for `/ping`. At the end it prints `"pong!"`.

The first start reads the tags of all files and can take a minute or two for large collections.
The log is at `<REMOTE_ROOT>/backend.log`.

### 6. Task Scheduler: start on boot and watchdog

DSM has no command line for Task Scheduler, so set it up once in the UI:
**Control Panel** → **Task Scheduler** → **Create**.

| Task | Type | User | Schedule | Command (Task Settings → User-defined script) |
|---|---|---|---|---|
| Start backend | **Triggered Task** → User-defined script, event **Boot-up** | deploy user | – | `<REMOTE_ROOT>/watchdog.sh` |
| Watchdog | **Scheduled Task** → User-defined script | deploy user | daily, every 5 minutes | `<REMOTE_ROOT>/watchdog.sh` |
| Fetch covers (optional) | **Scheduled Task** → User-defined script | deploy user | daily at night | `<REMOTE_ROOT>/fetch_covers_cron.sh` |

`watchdog.sh` only starts the backend if it isn't running. `fetch_covers_cron.sh` searches for
missing covers and restarts the backend afterwards – which also picks up new audiobook folders.

### 7. Host name and reverse proxy

1. **DNS:** `PUBLIC_HOST` must point to the NAS's IP on your home network. Options:
   - an A record at your domain provider pointing to the NAS's private IP (e.g.
     `*.home.example.com → 192.168.1.20`). A FRITZ!Box blocks such answers (DNS rebind
     protection): add the domain as an exception under **Home Network** → **Network** →
     **Network Settings** → **DNS Rebind Protection**.
   - your own DNS server on the home network (Pi-hole, AdGuard Home, DSM's DNS Server).
   - for a quick test, an entry in your computer's `/etc/hosts` (not possible on a phone).
2. **Reverse proxy:** **Control Panel** → **Login Portal** → **Advanced** → **Reverse Proxy** →
   **Create**:
   - Source: protocol **HTTPS**, host name `PUBLIC_HOST`, port **443**
   - Destination: protocol **HTTP**, host name **localhost**, port **8088** (or your
     `TONIE_AUDIO_MATCH_BACKEND_PORT`)
3. Assign a **certificate** for `PUBLIC_HOST`, see the next section.

The app then runs at `https://PUBLIC_HOST`. On a phone: Safari → Share → **Add to Home
Screen**, Chrome → menu → **Install app**.

## Certificate

HTTPS with a certificate your devices trust is required so the app can be installed as a PWA
and the service worker runs. Three ways:

### A. Let's Encrypt via DSM

If `PUBLIC_HOST` is reachable from the internet on port 80 (e.g. via Synology DDNS
`*.synology.me`): **Control Panel** → **Security** → **Certificate** → **Add** → **Add a new
certificate** → **Get a certificate from Let's Encrypt**. DSM renews it by itself. Downside:
the NAS has to be reachable from outside for this.

### B. Let's Encrypt via DNS challenge (acme.sh)

For a domain that points to the NAS only on your home network. Validation uses a TXT record at
your domain provider; the NAS stays unreachable from outside. With
[acme.sh](https://github.com/acmesh-official/acme.sh) as root on the NAS:

```bash
# on the NAS, as root (sudo -i)
curl https://get.acme.sh | sh -s email=you@example.com
# credentials of your DNS provider, see github.com/acmesh-official/acme.sh/wiki/dnsapi
export CF_Token=...            # example: Cloudflare
~/.acme.sh/acme.sh --issue --dns dns_cf -d 'home.example.com' -d '*.home.example.com'
# put it into the DSM certificate store (renewed afterwards by acme.sh's cron job)
export SYNO_USE_TEMP_ADMIN=1
~/.acme.sh/acme.sh --deploy -d 'home.example.com' --deploy-hook synology_dsm
```

Details on the deploy hook: [acme.sh wiki, Synology DSM](https://github.com/acmesh-official/acme.sh/wiki/Synology-NAS-Guide).
The certificate then shows up under **Control Panel** → **Security** → **Certificate**, where
**Settings** lets you assign it to the reverse proxy entry.

### C. Your own local certificates (mkcert)

Without any public domain, e.g. with `tonies.home.arpa` or `tonies.fritz.box`: you create
your own certificate authority (CA) and install it on every device that uses the app. With
[mkcert](https://github.com/FiloSottile/mkcert) on a Mac:

```bash
brew install mkcert
mkcert -install                          # creates the CA and trusts it on this Mac
mkcert -cert-file tonies.pem -key-file tonies-key.pem tonies.home.arpa
mkcert -CAROOT                           # folder with rootCA.pem (and rootCA-key.pem: keep it secret!)
```

1. **Import into DSM:** **Control Panel** → **Security** → **Certificate** → **Add** → **Add a
   new certificate** → **Import certificate**: private key `tonies-key.pem`, certificate
   `tonies.pem`, intermediate certificate `rootCA.pem`. Then assign it to the reverse proxy
   entry under **Settings**.
2. **Make your devices trust the CA** (only `rootCA.pem`, never the key):
   - **Other Macs:** double-click `rootCA.pem` → keychain **System** → open the certificate →
     **Trust** → **Always Trust**.
   - **iPhone/iPad:** send `rootCA.pem` via AirDrop or mail → **Settings** → **Profile
     Downloaded** → **Install**. Then **Settings** → **General** → **About** → **Certificate
     Trust Settings** → turn on the CA.
   - **Android:** **Settings** → **Security** → **More security settings** → **Encryption &
     credentials** → **Install a certificate** → **CA certificate** (labels vary by
     manufacturer).
   - **Windows:** rename `rootCA.pem` to `rootCA.crt`, double-click → **Install Certificate** →
     **Local Machine** → store **Trusted Root Certification Authorities**.
3. The certificate is valid for a little over two years; then renew it with the same `mkcert`
   command and replace it in DSM. The CA stays the same, so devices need nothing new.

The generated `.pem` files don't belong in the repo (`.gitignore` excludes `*.pem`).

Local development needs no certificate: browsers treat `http://localhost` as a secure context.

## Operation

| What | Command |
|---|---|
| Roll out code changes | `./deploy/deploy_nas.sh` |
| Pick up new audiobook folders (restart the backend without deploying) | `./deploy/restart_backend.sh` |
| View the log | `ssh tonies-nas 'tail -f /volume1/web_packages/audiobox-connect/backend.log'` |

The deploy doesn't touch anything created on the NAS: `server/data/` (listened/hidden, upload
history, upload queue), `server/assets/covers/` and the `.env`.

Running uploads survive a deploy: the queue is stored in `server/data/upload_jobs.json`; an
interrupted upload starts over after the restart.

### Fetching covers later

`server/scripts/fetch_covers.py` searches covers for audiobooks without one at Audible, Apple
Music (iTunes search) and YouTube (only with `YOUTUBE_API_KEY`), in that order. Audiobooks with
a folder cover, an embedded cover or an already fetched cover are skipped; `--force` fetches
all of them again. Automatically via the "Fetch covers" task (step 6) or by hand:

```bash
ssh tonies-nas 'cd /volume1/web_packages/audiobox-connect/server &&
  set -a && . ../.env && set +a &&
  ../venv/bin/python3 scripts/fetch_covers.py'
./deploy/restart_backend.sh
```

## Pitfalls

- **`rsync`/`scp` fail** ("Permission denied", "subsystem request failed"): many DSM
  installations have the rsync service and SFTP disabled. That's why the scripts transfer via
  `tar` over SSH.
- **`@eaDir`:** DSM creates a hidden `@eaDir` folder for thumbnails in every folder. Folders
  starting with `@` are skipped.
- **Backend doesn't start ("worker failed to boot"):** the first scan of large collections
  takes longer than gunicorn's default timeout; `run_backend.sh` therefore starts with
  `--timeout 600`.
- **Only one process:** gunicorn runs with `-w 1 --threads 4`. The library and the upload queue
  live in the memory of this one process; several workers would each have their own outdated
  copy.
- **Slow uploads:** loudness is measured with `ebur128` and adjusted with a gain, not with
  ffmpeg's `loudnorm` filter. That one works internally at 192 kHz and is about four times
  slower on weak NAS CPUs.
- **`backend.log` keeps growing:** there's no log rotation; empty it now and then if needed
  (`: > backend.log`).
