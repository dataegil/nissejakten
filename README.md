# 🎅 Nissejakten

Julekalender i 80-talls arkadestil. Hver dag 1.–24. desember åpnes en luke med en gåte,
rebus eller lignende. Spilleren klikker i kartet der de tror nissen er, og får 0–1000 poeng
etter hvor nær de var. Ett forsøk per luke.

- **Flere kalendere i én installasjon**, f.eks. én for familien og én for jobben, hver med egen kalenderkode og toppliste.
- **Ingen personopplysninger.** Spillerne oppgir bare et kallenavn og kalenderkoden.
- **Godkjenning.** Nye spillere må godkjennes på admin-siden (`/admin`).
- Laget med Python (Flask), SQLite og vanlig JavaScript. Kjører i Docker.

Hva som er planlagt videre, står i [PLAN.md](PLAN.md).

## Slik henger det sammen

Koden finnes tre steder, og spillet kan kjøres på to måter:

```
 HER: utvikling og testing          GITHUB                      ONLINE: Pi-en på hjemmenettet
 (dev-container på Macen)  ──push──► privat repo ──git pull────► henter koden og bygger selv
          │
          └── ./pakk.sh ──► nissejakten-<navn>.tar.gz ─────────► OFFLINE: en server uten internett
                            (programmet + kalenderne i én fil)    (minnepinne, scp …)
```

| | Online | Offline |
|---|---|---|
| Hvem | du, på din Pi | du eller andre, på egen server |
| Maskinen trenger | internett og tilgang til GitHub | bare Docker |
| Får koden ved | `git clone`, oppdaterer med `git pull` | en ferdig pakke du lager på Macen |
| Kalenderne | kopieres over med `rsync` | følger med i pakken |
| Oppskrift | [deploy/online/LES-MEG.md](deploy/online/LES-MEG.md) | [deploy/offline/LES-MEG.txt](deploy/offline/LES-MEG.txt) |

Begge kjører på hjemmenettet/det lokale nettet med vanlig `http://<ip>:8080`.

## Hvor ligger hva

| Mappe / fil | Hva |
|---|---|
| `app/` | serveren: `main.py` (nettsidene og API-et), `game.py` (regler og poeng), `calendars.py` (leser kalenderne), `config.py` (alle innstillinger) |
| `static/` | det nettleseren får: HTML, CSS, JavaScript, kartdata |
| `tests/` | automatiske tester |
| `eksempel/` | en eksempelkalender, som mal |
| `deploy/online/` | oppskrift og skript for Pi-en |
| `deploy/offline/` | det som legges i offline-pakken |
| `docs/` | [git forklart](docs/git.md), [kartet i detalj](docs/kart.md) |
| `tools/` | verktøy som lager kartdata, kartmønstre og pikselbilder |
| `.devcontainer/` | utviklingsmiljøet her |
| `Dockerfile`, `docker-compose.yml` | hvordan appen bygges og kjøres i Docker |
| `utvikle.sh` | start appen for utvikling |
| `forhandsvis.sh`, `pakk.sh` | forhåndsvis én kalender / lag offline-pakke (på Macen) |
| `data/` | **ikke i git:** database og dine ekte kalendere |
| `.env` | **ikke i git:** innstillinger og admin-passord (mal: `.env.example`) |

> ⚠️ **Kalenderne inneholder fasiten** og skal aldri i git, heller ikke når repoet er privat.
> `.gitignore` stopper `data/` og `.env`, og GitHub ser etter hemmeligheter ved hver push.

## Utvikle og teste (her)

Utviklingen skjer i en **dev-container**: en avlukket boks der VS Code, terminalen og
Claude Code kjører. Den ser bare prosjektmappa, og en brannmur slipper bare ut til
nettstedene i `.devcontainer/init-firewall.sh`.

- **Åpne:** VS Code → `Cmd+Shift+P` → «Dev Containers: Reopen in Container»
- **Tilbake til Macen:** `Cmd+Shift+P` → «Dev Containers: Reopen Folder Locally»
- **Endret noe i `.devcontainer/`:** `Cmd+Shift+P` → «Dev Containers: Rebuild Container»

Det er fire måter å teste på, fra raskest til mest likt det ekte:

| | Hvor | Kommando | Hva |
|---|---|---|---|
| 1 | dev-containeren | `pytest -q` | automatiske tester, tar et sekund |
| 2 | dev-containeren | `./utvikle.sh` | appen på http://localhost:8080. Kodeendringer vises med en gang. `Ctrl+C` stopper. |
| 3 | terminal på Macen | `./forhandsvis.sh data/kalendere/<id>` | én kalender med alle luker åpne på http://localhost:8090. Ingenting lagres. |
| 4 | terminal på Macen | `docker compose up -d --build` | appen i Docker, nøyaktig som på Pi-en. `docker compose down` stopper. |

Første gang: `cp .env.example .env` og sett `ADMIN_TOKEN`. For å teste alle lukene nå,
sett `FAKE_DATE=2026-12-24T09:00` i `.env`.

Docker finnes ikke inne i dev-containeren (det ville gitt tilgang til hele Macen),
så 3 og 4, og `pakk.sh`, kjøres i en vanlig terminal på Macen.

Når noe er klart: commit og push. Se [docs/git.md](docs/git.md).

## Lage offline-pakke

I en vanlig terminal på Macen, med Docker Desktop i gang:

```bash
./pakk.sh data/kalendere/kontoret                    # for vanlige servere (amd64)
./pakk.sh --arm64 data/kalendere/kontoret            # for Raspberry Pi
./pakk.sh --navn familien data/kalendere/a data/kalendere/b   # flere kalendere i én pakke
```

Pakken havner i `dist/`. Skriptet sjekker kalenderne først og stopper hvis noe er feil.
Mottakeren følger [deploy/offline/LES-MEG.txt](deploy/offline/LES-MEG.txt), som ligger i pakken.

## Kalendere

En kalender er en mappe i `data/kalendere/`. Mappenavnet er id-en (a–z, 0–9, `-`).
Bruk `eksempel/` som mal.

```
data/kalendere/familien/
  kalender.yaml    tittel, kalenderkode, kart, klokkeslett
  oppgaver.yaml    oppgavene
  bilder/          bilder til oppgavene
```

```yaml
# kalender.yaml
title: "Familiejakten"
code: "PEPPER-1234"   # gi denne til dem som skal være med
active: true          # false = stengt
unlock_hour: 7        # lukene åpner kl. 07
map: { mode: retro, labels: false, pixel_scale: 2 }
```

```yaml
# oppgaver.yaml
- day: 9
  title: "Hvor er jeg?"
  type: NÆRBILDE
  text: "Nissen tok en selfie. Kjenner du igjen stedet?"
  images: [selfie.jpg]          # i bilder/
  answer: { lat: 48.8584, lng: 2.2945 }
  answer_name: "Eiffeltårnet"
  reveal: "Nissen klatret helt til topps!"
  scale_km: 300                 # hvor raskt poengene synker med avstanden
  perfect_km: 1                 # innenfor 1 km gir 1000 poeng
```

- Endringer leses automatisk når du lagrer. Feil vises i `/admin`.
- `/admin` har en **koordinatfinner**: klikk i kartet, så kopieres `answer:`-linja.
- Kalenderkoden tåler forskjell på store/små bokstaver, mellomrom og bindestrek.
- Tom `code` betyr at alle kan bli med uten kode. Det er bare lov for én aktiv kalender.
- En luke uten oppgave vises som «SNART».

## Kartet

Hver kalender velger `retro` (innebygd 8-bit-kart, virker uten internett) eller `osm`
(detaljert kart med nissestil, fliser fra internett eller egen tileserver).
Alt om kartet og hvordan du justerer stilen: [docs/kart.md](docs/kart.md).

## Sikkerhet

- Spillerne lagres med kallenavn, en tilfeldig personlig kode og IP-adresse (for å oppdage duplikatkontoer).
- Fremmede kan ikke bli med uten kalenderkode, og nye kontoer må godkjennes.
- Admin-passordet (`ADMIN_TOKEN`) gir en sikker cookie. Feil passord sperres etter 5 forsøk på 15 minutter.
- Grenser per IP for registrering, feil koder og gjetting.
- Topplista, lukene og bildene er skilt per kalender.
- Containeren kjører som vanlig bruker, kan bare skrive i `data/`, og har ingen ekstra rettigheter.
- `FAKE_DATE` og `AUTO_VERIFY` er bare for testing, og gir advarsel i loggen.

## Lisenser

Koden: MIT (`LICENSE`). Fonten Press Start 2P: SIL OFL. Leaflet: BSD-2. MapLibre GL JS: BSD-3.
maplibre-gl-leaflet: ISC (se `static/vendor/`). Retrokartet bruker Natural Earth (public domain).
OSM-kartet viser data © OpenStreetMap-bidragsytere (ODbL).
