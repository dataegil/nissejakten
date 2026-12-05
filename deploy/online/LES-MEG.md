# Nissejakten online: hosting på nett med flere kalendere

Online-versjonen er for deg som drifter Nissejakten på internett for flere grupper:
jobben, familien, vennegjengen. Hver gruppe har sin kalender med egen kalenderkode.
Nye versjoner hentes rett fra GitHub, og en demo-instans kjører ved siden av prod.
(Skal noen andre drifte en kalender selv, på egen server og uten internett, bruker de
offline-versjonen i `deploy/offline/`.)

Oppskriften bruker en **Raspberry Pi hjemme**, men alt etter steg 2 virker likt på
enhver Linux-server med Docker (VPS, gammel PC, NAS).

Målet er at kalenderne skal nås fra internett på `https://<domene>` (prod) og
`https://demo.<domene>` (test), **uten å åpne en eneste port i ruteren**.
`cloudflared` på Pi-en ringer ut til Cloudflare, og all trafikk kommer inn den veien.
Hjemme-IP-en din er skjult, du får HTTPS og DDoS-vern gratis, og Altibox-ruteren
kan stå som den er.

```
spiller ──https──► Cloudflare ◄──tunnel (utgående)── cloudflared ─► prod / demo (Docker på Pi-en)
Mac ──ssh (LAN eller Tailscale)──► Pi
```

Oppskriften tar en kveld. Gjør stegene i rekkefølge.

---

## 1. Pi-en: operativsystem

1. Bruk **Raspberry Pi Imager** på Macen og velg *Raspberry Pi OS Lite (64-bit)*.
   Helst bør du boote fra SSD (NVMe-HAT eller USB-SSD), fordi SD-kort tåler dårlig
   at en database skriver til dem.
2. Under *Rediger innstillinger* i Imager:
   - vertsnavn: `nissepi`
   - brukernavn: `pi`. Systemd-filene bruker `User=pi`. Velger du noe annet, må du endre dem.
   - **SSH: bare offentlig nøkkel.** Lim inn innholdet i `~/.ssh/id_ed25519.pub` fra
     Macen. Har du ingen nøkkel, lag en med `ssh-keygen -t ed25519`.
3. Start Pi-en med kabel til ruteren. Gi den gjerne fast IP (DHCP-reservasjon) i ruteren.

### SSH og VS Code fra Macen

Legg til i `~/.ssh/config` på Macen:

```
Host pi
    HostName nissepi.local        # eller IP-en, f.eks. 192.168.1.50
    User pi
    IdentityFile ~/.ssh/id_ed25519
```

Nå virker `ssh pi` i terminalen. I VS Code bruker du utvidelsen *Remote - SSH* og
velger «Connect to Host… → pi». Da redigerer du filer rett på Pi-en.

## 2. Sikre Pi-en

Kjør på Pi-en:

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y unattended-upgrades ufw sqlite3 curl
sudo dpkg-reconfigure -plow unattended-upgrades      # svar Ja: automatiske sikkerhetsoppdateringer

# SSH: bare nøkler, ikke root
sudo tee /etc/ssh/sshd_config.d/10-nissejakten.conf >/dev/null <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
EOF
sudo systemctl reload ssh

# Brannmur: alt inn er stengt, bortsett fra SSH fra hjemmenettet (tilpass nettet ditt)
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow from 192.168.1.0/24 to any port 22 proto tcp
sudo ufw enable
```

> **Docker og ufw:** porter som Docker publiserer, går forbi ufw. Derfor publiserer
> `compose.yml` appene bare på `127.0.0.1`, og internett når dem kun gjennom tunnelen.

Test fra Macen i et **nytt** terminalvindu at `ssh pi` fortsatt virker, før du logger ut.

### Docker

```bash
curl -fsSL https://get.docker.com -o get-docker.sh && less get-docker.sh   # les først
sudo sh get-docker.sh
sudo usermod -aG docker pi      # logg ut og inn igjen etterpå
```

### Fjerntilgang når du ikke er hjemme (valgfritt)

Bruk [Tailscale](https://tailscale.com). Det er gratis for privatbruk og krever ingen åpne porter:
`curl -fsSL https://tailscale.com/install.sh | sh && sudo tailscale up`.
Installer Tailscale på Macen også. Da når du `ssh pi@nissepi` fra hvor som helst.
SSH skal **aldri** åpnes mot internett.

## 3. Domene og Cloudflare

1. Kjøp et domene, f.eks. et `.no`-domene hos Domeneshop. Cloudflare selger ikke `.no`.
2. Lag en gratis konto på cloudflare.com, legg til domenet og velg *Free*-planen.
3. Bytt navnetjenere hos Domeneshop til de to Cloudflare oppgir. Det kan ta opptil et døgn.
4. Under *SSL/TLS* slår du på **Always Use HTTPS** under *Edge Certificates*.

### Tunnelen

1. Gå til *Zero Trust → Networks → Tunnels → Create a tunnel → Cloudflared*. Gi den navnet `nissepi`.
2. Velg *Docker* og kopier **tokenet** (den lange strengen etter `--token`).
3. Legg til *Public hostnames*:

   | Hostname          | Service              |
   |-------------------|----------------------|
   | `<domene>`        | `HTTP` → `prod:8000` |
   | `demo.<domene>`   | `HTTP` → `demo:8000` |

### Lås /admin bak Cloudflare Access (anbefalt)

Dette gir et ekstra lag foran admin-passordet. Ingen når innloggingssiden uten en
engangskode sendt til e-posten din.

1. Gå til *Zero Trust → Access → Applications → Add an application → Self-hosted*.
2. Legg til domenet `<domene>` med stiene `admin*` og `api/admin/*`.
3. Lag en egen applikasjon for **hele** `demo.<domene>`, uten sti. Demo har alle
   luker åpne og godkjenner spillere automatisk, så den skal bare du og testerne dine nå.
4. Lag en policy: *Allow*, *Include → Emails →* din e-post (og testernes). Innloggingsmetoden er *One-time PIN*.

## 4. GitHub og image

Koden ligger i det **private** repoet https://github.com/njord123/nissejakten.
GitHub Actions (`.github/workflows/build.yml`) bygger imaget for arm64 og amd64 og
legger det i `ghcr.io/njord123/nissejakten`. Imaget er også privat.

- push til `main` gir `:main` (demo)
- taggen `v0.1.0` gir `:0.1.0` (prod)

Fordi imaget er privat, må Pi-en logge inn på ghcr.io én gang:

1. På github.com: *Settings → Developer settings → Personal access tokens → Tokens (classic)
   → Generate new token (classic)*. Gi det navnet `nissepi-ghcr` og huk av **bare**
   `read:packages`. Velg en utløpsdato, f.eks. 1 år, og kopier tokenet.
2. På Pi-en (limer inn tokenet når den spør om passord):
   ```bash
   docker login ghcr.io -u njord123
   ```
   Innloggingen lagres i `~/.docker/config.json` for brukeren `pi`. Tokenet kan bare lese images.
   Når det utløper, lager du et nytt og kjører `docker login` igjen.

## 5. Installere på Pi-en

Fra Macen, i kildekodemappa:

```bash
ssh pi 'sudo mkdir -p /srv/nissejakten && sudo chown pi:pi /srv/nissejakten'
scp -r deploy/online/* pi:/srv/nissejakten/
```

På Pi-en:

```bash
cd /srv/nissejakten
cp env.example .env && cp prod.env.example prod.env && cp demo.env.example demo.env
chmod 600 .env prod.env demo.env
nano .env        # IMAGE=ghcr.io/njord123/nissejakten, PROD_TAG og TUNNEL_TOKEN
nano prod.env    # ADMIN_TOKEN: lag med  openssl rand -base64 18
nano demo.env    # ADMIN_TOKEN: et ANNET passord
mkdir -p prod/kalendere demo/kalendere backup
```

Kopier kalenderne fra Macen. De ligger utenfor git, i `data/kalendere/`:

```bash
rsync -av data/kalendere/ pi:/srv/nissejakten/prod/kalendere/
rsync -av eksempel/ pi:/srv/nissejakten/demo/kalendere/eksempel/
```

Start alt og slå på nattlig backup og automatisk oppdatering av demo:

```bash
docker compose pull && docker compose up -d
./oppdater.sh prod && ./oppdater.sh demo            # sjekker at begge svarer

sudo cp systemd/*.service systemd/*.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now nissejakten-backup.timer nissejakten-demo.timer
```

## 6. Sjekk at alt er trygt

```bash
sudo ss -tlnp                   # bare :22 og 127.0.0.1:8080/8090. Ingenting annet på 0.0.0.0
docker compose ps               # prod, demo og cloudflared er «healthy»/«running»
docker compose logs -f prod     # klient-IP-ene skal være ekte, ikke 172.x
```

- Fra mobilen på 4G (ikke wifi): åpne `https://<domene>`. Innloggingen skal vises.
- `https://<domene>/admin` skal be om en Cloudflare-engangskode.
- Lim domenet inn på https://securityheaders.com. Det skal gi A eller bedre.

## Daglig bruk

| Hva | Hvordan |
|---|---|
| Redigere oppgaver | VS Code Remote-SSH → `/srv/nissejakten/prod/kalendere/<id>/oppgaver.yaml`. Endringer leses automatisk. |
| Ny kalender | Kopier en kalendermappe, gi mappa et nytt navn og sett ny `title` og `code` i `kalender.yaml` |
| Detaljert kart | `map: {mode: osm}` i `kalender.yaml`. Flisene kommer fra OpenFreeMap (gratis, ingen nøkkel), ikke fra Pi-en. Se på utseendet i `https://<domene>/admin/kartlab`. |
| Godkjenne spillere | `https://<domene>/admin` → velg kalender → GODKJENN |
| Ny versjon i prod | Test på demo først. Deretter `git tag v0.2.0 && git push --tags` og på Pi-en `./oppdater.sh prod 0.2.0` |
| Rulle tilbake | `./oppdater.sh prod 0.1.0` |
| Backup | Ligger i `backup/` (14 dager). Kopier gjerne til Macen av og til: `rsync -av pi:/srv/nissejakten/backup/ ~/nissejakten-backup/` |
| Logger | `docker compose logs --tail 100 prod` |

**Kalenderne i git?** Oppgavene inneholder fasiten og skal **aldri** i kode-repoet,
heller ikke når det er privat. Vil du ha historikk, lag et eget **privat** repo for `kalendere/`.

## Ruter (valgfritt)

Hosting krever ingen ny ruter. En ruter med VLAN-støtte, f.eks. UniFi Dream Router 7,
lar deg legge Pi-en på et eget nett. Hvis Pi-en blir kompromittert, når angriperen da
ikke de andre maskinene dine. Lag en brannmurregel som tillater Mac → Pi på port 22.
Altibox kan settes i bromodus under *Mine sider → Avanserte innstillinger*. Har du
Altibox-TV, bør du sjekke med Altibox først. Egen ruter bak Altibox-ruteren
(dobbel NAT) fungerer også fint, fordi tunnelen bare bruker utgående trafikk.
