# Online: Nissejakten på Pi-en (hjemmenettet)

Pi-en henter koden fra GitHub med `git`, bygger appen selv og kjører den i Docker.
Spillerne på hjemmenettet åpner `http://<pi-ens-ip>:8080`.
Det er ingenting som er åpent mot internett.

```
Macen (her) ──git push──► GitHub ──git pull──► Pi-en ──► spillerne på hjemmenettet
```

Oppskriften er skrevet for en Raspberry Pi, men virker på alle Linux-maskiner
med internett (Ubuntu, Debian, en gammel PC).

Har maskinen **ikke** internett, bruker du offline-pakken i stedet (se README.md).

---

## Første gang

### 1. Pi-en

1. Bruk **Raspberry Pi Imager** på Macen og velg *Raspberry Pi OS Lite (64-bit)*.
   Under *Rediger innstillinger*: vertsnavn `nissepi`, et brukernavn, og slå på SSH
   med offentlig nøkkel (innholdet i `~/.ssh/id_ed25519.pub` på Macen).
2. Start Pi-en med kabel til ruteren. Gi den gjerne fast IP i ruteren
   (heter ofte *DHCP-reservasjon*), så adressen til spillet ikke endrer seg.
3. Fra Macen: `ssh <brukernavn>@nissepi.local`

### 2. Programmer

På Pi-en:

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y git sqlite3 curl
curl -fsSL https://get.docker.com | sudo sh      # installerer Docker
sudo usermod -aG docker $USER                    # lar deg bruke docker uten sudo
```

Logg ut og inn igjen (`exit`, så `ssh` på nytt), så den siste linja virker.

### 3. Gi Pi-en lov til å lese repoet på GitHub

Repoet er privat. Pi-en får derfor en egen nøkkel, en *deploy key*, som bare kan
**lese** akkurat dette repoet. Den kan ikke endre noe, og ikke se dine andre repoer.

På Pi-en:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/nissejakten_github -N "" -C nissepi   # lager nøkkelen
printf 'Host github.com\n  IdentityFile ~/.ssh/nissejakten_github\n' >> ~/.ssh/config
cat ~/.ssh/nissejakten_github.pub                                     # vis den offentlige delen
```

På github.com: repoet → *Settings* → *Deploy keys* → *Add deploy key*.
Tittel `nissepi`, lim inn linja fra `cat`, og la *Allow write access* være **av**.

Sjekk at det virker:

```bash
ssh -T git@github.com     # svarer «Hi njord123/nissejakten! You've successfully authenticated»
```

### 4. Hent koden og lag innstillingene

```bash
git clone git@github.com:njord123/nissejakten.git ~/nissejakten
cd ~/nissejakten
cp .env.example .env && chmod 600 .env    # chmod: bare du kan lese fila
openssl rand -base64 18                   # lager et admin-passord, kopier det
nano .env                                 # lim passordet inn i ADMIN_TOKEN=
mkdir -p data/kalendere
```

`.env` og `data/` ligger bare på Pi-en. De er aldri med i git.

### 5. Kopier kalenderne over

Kalenderne ligger ikke i git, fordi de inneholder fasiten. Kopier dem fra
Macen. Kjør dette i **en vanlig terminal på Macen**, i prosjektmappa:

```bash
rsync -av data/kalendere/ <brukernavn>@nissepi.local:nissejakten/data/kalendere/
```

Er `data/kalendere/` tom når appen starter, legges eksempelkalenderen inn,
så du har noe å se på.

### 6. Start

På Pi-en:

```bash
cd ~/nissejakten
./deploy/online/oppdater.sh
```

Første gang tar det noen minutter. Til slutt skriver den adressen, f.eks.
`http://192.168.1.50:8080`. Åpne den på mobilen (på wifi hjemme), og `/admin`
for admin-siden.

### 7. Backup hver natt

```bash
crontab -e          # velg nano hvis den spør
```

Legg til denne linja nederst, lagre og lukk (`Ctrl+O`, `Enter`, `Ctrl+X`):

```
30 3 * * * $HOME/nissejakten/deploy/online/backup.sh >/dev/null 2>&1
```

Da tas det backup av databasen og kalenderne kl. 03:30 hver natt, til
`~/nissejakten/backup/`. Kopier som er eldre enn 14 dager, slettes.

---

## Daglig bruk

Alle kommandoene kjøres på Pi-en, i `~/nissejakten`.

| Hva | Kommando |
|---|---|
| Hente siste versjon fra GitHub | `./deploy/online/oppdater.sh` |
| Hente en bestemt versjon / gå tilbake | `./deploy/online/oppdater.sh v0.3.0` |
| Hvilken versjon kjører? | `curl -s localhost:8080/healthz` |
| Kjører den? | `docker compose ps` |
| Se loggen | `docker compose logs --tail 50` (eller `-f` for å følge med, `Ctrl+C` stopper) |
| Stoppe / starte | `docker compose down` / `docker compose up -d` |
| Endret `.env` | `docker compose up -d` |
| Ta backup nå | `./deploy/online/backup.sh` |
| Nye eller endrede kalendere | `rsync` fra Macen som i steg 5. Endringer leses automatisk. |
| Godkjenne spillere | `http://<pi-ens-ip>:8080/admin` |

`oppdater.sh` tar alltid backup først, henter koden, bygger, starter og sjekker
at appen svarer. Står det `FEIL`, kjører den gamle versjonen ofte fortsatt, eller
du kan gå tilbake med `./deploy/online/oppdater.sh <forrige versjon>`.

## Hvis noe går galt

| Problem | Løsning |
|---|---|
| «Koden på denne maskinen er endret lokalt» | Noen har endret filer i git på Pi-en. `git status` viser hvilke. Angre med `git restore .` |
| `Permission denied (publickey)` ved `git` | Deploy-nøkkelen mangler eller er feil. Gjør steg 3 på nytt. |
| `permission denied` ved `docker` | Du har ikke logget ut og inn etter `usermod` i steg 2. |
| «data er ikke skrivbar» i loggen | `sudo chown -R 1000:1000 data` |
| Hente tilbake en backup | `docker compose down`, så `rm -f data/julekalender.db*`, kopier `backup/<dato>/julekalender.db` til `data/`, og `docker compose up -d` |
