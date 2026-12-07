# Kjøre Nissejakten på en server

Slik installerer du Nissejakten på en Linux-maskin (Raspberry Pi, Ubuntu, Debian, en gammel PC)
og kjører den der. Spillerne på samme nettverk åpner `http://<maskinens-ip>:8080`.

Det finnes **én** versjon. Du kan bare få den inn på maskinen på to måter:

| | A. Med git | B. Med pakke |
|---|---|---|
| Når | maskinen har internett og tilgang til GitHub | maskinen har ikke internett |
| Du får koden ved | `git clone` | en `.tar.gz`-fil laget med `./deploy/pakk.sh` |
| Installere og oppdatere | `./deploy/oppdater.sh` | `sudo ./deploy/install.sh` |
| Kalenderne | kopieres over med `rsync` | følger med i pakken |

Etter installasjonen er alt likt: samme mapper, samme `.env`, samme kart og kalendere,
og samme kommandoer.

```
nissejakten/
  docker-compose.yml   hvordan appen kjøres
  .env                 innstillinger og admin-passord (lages første gang)
  data/                database og kalendere
  backup/              sikkerhetskopier
  deploy/              skriptene og denne fila
```

---

## A. Installere med git

### 1. Maskinen

På en Raspberry Pi: bruk **Raspberry Pi Imager** på Macen og velg *Raspberry Pi OS Lite (64-bit)*.
Under *Rediger innstillinger*: vertsnavn `nissepi`, et brukernavn, og slå på SSH med offentlig
nøkkel (innholdet i `~/.ssh/id_ed25519.pub` på Macen). Gi gjerne maskinen fast IP i ruteren
(heter ofte *DHCP-reservasjon*), så adressen til spillet ikke endrer seg.

Logg inn fra Macen: `ssh <brukernavn>@nissepi.local`

### 2. Programmer

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y git curl
curl -fsSL https://get.docker.com | sudo sh      # installerer Docker
sudo usermod -aG docker $USER                    # gir deg lov til å bruke Docker uten sudo
exit                                             # logg ut, så den nye retten tas i bruk
```

**Logg inn igjen** med `ssh`. Rettigheter leses bare når du logger inn, så uten dette
får du `permission denied ... docker.sock`. Sjekk med `groups`: lista skal inneholde `docker`.

**Bare på Raspberry Pi:** Raspberry Pi OS har slått av minnegrenser for programmer, som appen
bruker (maks 512 MB). Slå dem på, og start Pi-en på nytt:

```bash
sudo sed -i '1 s/$/ cgroup_enable=memory cgroup_memory=1/' /boot/firmware/cmdline.txt
sudo reboot
```

Etter omstarten skal `cat /sys/fs/cgroup/cgroup.controllers` inneholde `memory`.

### 3. Hent og start

Repoet er offentlig, så maskinen trenger ingen innlogging mot GitHub.

```bash
git clone https://github.com/dataegil/nissejakten.git ~/nissejakten
cd ~/nissejakten
./deploy/oppdater.sh
```

Første gang tar det noen minutter. Skriptet lager `.env` og skriver ut admin-passordet
og adressen til spillet. Uten egne kalendere legges eksempelkalenderen inn.

### 4. Kopier kalenderne over

Kalenderne ligger ikke i git, fordi de inneholder fasiten. Kjør dette i **en vanlig
terminal på Macen**, i prosjektmappa:

```bash
rsync -av data/kalendere/ <brukernavn>@nissepi.local:nissejakten/data/kalendere/
```

Endringer leses automatisk, uten omstart. Gjør det samme igjen hver gang du har endret
kalenderne på Macen.

---

## B. Installere med pakke

### 1. Lag pakken

Pakken lages på en maskin som har repoet og Docker, f.eks. Macen eller en Pi som er
installert med git (A). Kjør i hovedmappa:

```bash
./deploy/pakk.sh --amd64 data/kalendere/familien    # for vanlige PC-er og servere (Intel/AMD)
./deploy/pakk.sh --arm64 data/kalendere/familien    # for Raspberry Pi
```

Pakken havner i `dist/`, f.eks. `dist/nissejakten-familien-amd64.tar.gz`. Den inneholder
appen, kalenderne og skriptene. Kalenderne sjekkes først, og skriptet stopper hvis noe er feil.

Å lage pakke for en *annen* type maskin enn den du sitter på, går fint på Macen, men er
tregt eller umulig på en Pi. På en Pi lager du derfor helst pakker for Pi (`--arm64`).

### 2. Installer (på serveren)

Serveren trenger Docker (`sudo apt install -y docker.io docker-compose-v2` på Ubuntu).
Kopier pakken over (minnepinne, `scp` …), og kjør:

```bash
tar xzf nissejakten-familien-amd64.tar.gz
cd nissejakten
sudo ./deploy/install.sh
```

Skriptet skriver ut admin-passordet og adressen til spillet.

**Oppdatere:** lag en ny pakke, pakk den ut **over** den samme mappa, og kjør
`sudo ./deploy/install.sh` igjen. `.env`, databasen og kalenderne som finnes, beholdes.

På denne maskinen må du skrive `sudo` foran `docker`-kommandoene nedenfor.

---

## Innstillinger

Innstillingene står i `.env`. Rediger med `nano .env`, og kjør `docker compose up -d`
etterpå. Hver innstilling er forklart i fila.

**Kartet** har tre valg (i `.env`, eller per kalender med `map:` i `kalender.yaml`):

| Kart | Innstilling | Trenger |
|---|---|---|
| Innebygd 8-bit-kart | `MAP_MODE=retro` (standard) | ingenting |
| Detaljert kart fra internett | `MAP_MODE=osm` | at spillernes nettleser når internett |
| Detaljert kart fra egen tileserver | `MAP_MODE=osm` og `TILE_URL=http://…` | en tileserver på nettverket |

Får nettleseren ikke tak i det detaljerte kartet, brukes det innebygde automatisk.

**Teste før start:** sett `FAKE_DATE=2026-12-24T09:00` i `.env`, så er alle luker åpne.
Før ekte start: fjern den, kjør `docker compose down`, slett testdataene med
`rm -f data/julekalender.db*`, og kjør `docker compose up -d`.

## Backup hver natt

`oppdater.sh` og `install.sh` tar backup før hver oppdatering. For backup hver natt:

```bash
crontab -e          # velg nano hvis den spør
```

Legg til denne linja nederst, med riktig mappe. Lagre og lukk med `Ctrl+O`, `Enter`, `Ctrl+X`:

```
30 3 * * * $HOME/nissejakten/deploy/backup.sh >/dev/null 2>&1
```

Da lagres database og kalendere i `backup/` kl. 03:30 hver natt. Kopier som er eldre enn
14 dager, slettes.

## Daglig bruk

Alt kjøres i mappa `nissejakten`.

| Hva | Kommando |
|---|---|
| Oppdatere | A: `./deploy/oppdater.sh`   B: ny pakke og `sudo ./deploy/install.sh` |
| Gå tilbake til en bestemt versjon (A) | `./deploy/oppdater.sh v0.4.0` (og `./deploy/oppdater.sh` for nyeste igjen) |
| Hvilken versjon kjører? | `curl -s localhost:8080/healthz` |
| Kjører den? | `docker compose ps` |
| Se loggen | `docker compose logs --tail 50` (`-f` for å følge med, `Ctrl+C` stopper) |
| Stoppe / starte | `docker compose down` / `docker compose up -d` |
| Ta backup nå | `./deploy/backup.sh` |
| Godkjenne spillere | `http://<maskinens-ip>:8080/admin` |

## Hvis noe går galt

| Problem | Løsning |
|---|---|
| «Koden på denne maskinen er endret lokalt» | Noen har endret filer i git her. `git status` viser hvilke. Angre med `git restore .` |
| `permission denied ... docker.sock` | Brukeren din har ikke lov til å bruke Docker. Kjør `sudo usermod -aG docker $USER`, logg ut og inn igjen, og sjekk med `groups`. |
| «data er ikke skrivbar» i loggen | `sudo chown -R 1000:1000 data` |
| «Your kernel does not support memory limit» | Bare en advarsel, appen virker. Fjernes med `cgroup`-linja i steg A2. |
| Porten er i bruk | Endre `PORT` i `.env` og kjør `docker compose up -d` |
| Hente tilbake en backup | `docker compose down`, så `rm -f data/julekalender.db*`, kopier `backup/<dato>/julekalender.db` til `data/`, og `docker compose up -d` |
