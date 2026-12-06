# 🎅 Nissejakten

Julekalender i 80-talls arkadestil. Hver dag 1.–24. desember åpnes en ny luke med en
gåte, rebus, chiffer e.l. Spilleren klikker i kartet der de tror nissen er, og får
0–1000 poeng etter avstand. Ett forsøk per luke, og forrige luke må tas før neste.

- **Flere kalendere i én installasjon.** Jobben, familien og vennegjengen får hver sin kalender med egne oppgaver og egen toppliste.
- **Ingen personopplysninger.** Spillerne oppgir bare et kallenavn og **kalenderkoden** de har fått av deg. Ingen e-post.
- **Godkjenning.** Hver spiller får en personlig kode som du godkjenner i `/admin`.
- **To driftsformer:** **online** (du hoster flere kalendere på nett, f.eks. fra en Raspberry Pi hjemme bak Cloudflare Tunnel) og **offline** (en pakke med Docker-image som andre kan drifte på sin egen server, uten internett). Flask + SQLite i én container.
- **Kart:** innebygd 8-bit retrokart (Natural Earth, virker uten internett), eller et detaljert OSM-kart med egen nissestil, fra OpenFreeMap eller deres egen tileserver.

## Struktur

```
app/                 Flask-backend (main.py: API, calendars.py: kalendere, game.py: regler og poeng)
static/              frontend (vanilla JS + Leaflet + MapLibre, alt lagt lokalt)
static/kartstil/     nissestil.json + sprite + snøbelte til osm-kartet
tools/               build_kartstil.py (mønstre og snøbelte), build_map_data.py (retrokartet)
eksempel/            eksempelkalender: kalender.yaml + oppgaver.yaml + bilder/
deploy/online/       online-versjonen: prod + demo + Cloudflare Tunnel (se LES-MEG.md)
deploy/offline/      offline-versjonen: pakke for egen server (lages av pakk.sh)
tests/               pytest
.devcontainer/       utviklingsmiljøet (dev-container med brannmur)
data/                lokal datamappe (IKKE i git): julekalender.db + kalendere/<id>/
```

> ⚠️ **Oppgavene inneholder fasiten.** Ekte kalendere ligger i `data/kalendere/` eller på
> serveren, aldri i dette repoet, selv om repoet er privat. `.gitignore` stopper `data/`,
> `*.db` og `.env`, og CI kjører gitleaks. Bare `eksempel/` ligger i git.

## Kalendere

En kalender er en mappe i `kalendere/`. Mappenavnet er id-en (a–z, 0–9, `-`):

```
kalendere/familien/
  kalender.yaml    tittel, kalenderkode, kart, klokkeslett (se eksempel/kalender.yaml)
  oppgaver.yaml    oppgavene
  bilder/          bilder til oppgavene
```

```yaml
# kalender.yaml
title: "Familiejakten"
code: "PEPPER-1234"   # gi denne til dem som skal være med
active: true
unlock_hour: 7
map: { labels: false, pixel_scale: 2 }
```

- Alt leses automatisk når du lagrer, uten omstart. Feil vises i `/admin`.
- Nye spillere skriver inn navn og kalenderkode og havner i riktig kalender. Store/små
  bokstaver, mellomrom og bindestrek spiller ingen rolle.
- Tom `code` betyr at alle kan bli med uten kode. Det er bare lov for **én** aktiv kalender,
  og passer for en installasjon med én kalender på et lukket nett.
- `active: false` stenger kalenderen.
- Ett kallenavn må være unikt i kalenderen, men kan godt finnes i flere kalendere.

### Oppgaver

```yaml
- day: 9
  title: "Hvor er jeg?"
  type: NÆRBILDE
  text: "Nissen tok en selfie. Kjenner du igjen stedet?"
  images: [selfie.jpg]          # i bilder/ ved siden av oppgaver.yaml
  answer: { lat: 48.8584, lng: 2.2945 }
  answer_name: "Eiffeltårnet"
  reveal: "Nissen klatret helt til topps!"
  scale_km: 300                 # på 300 km avstand gir det 368 p, på 600 km 135 p
  perfect_km: 1                 # innenfor 1 km gir det 1000 p
```

`/admin` har en **koordinatfinner**: klikk i kartet, så kopieres `answer:`-linja.
En luke uten oppgave vises som «SNART» og blokkerer ikke de neste.
Bilder vises bare for luker som er åpnet etter dato.

## Utvikling

Utviklingen skjer i en **dev-container** (`.devcontainer/`). Det er en avlukket boks der
VS Code, terminalen og Claude Code kjører. Boksen ser bare prosjektmappa, ikke resten av
Macen, og en brannmur slipper bare ut til nettsteder som står i
`.devcontainer/init-firewall.sh` (Anthropic, GitHub, pypi, VS Code og kartflisene).

- **Åpne:** VS Code → `Cmd+Shift+P` → «Dev Containers: Reopen in Container». Første gang tar det noen minutter.
- **Tilbake til Macen:** `Cmd+Shift+P` → «Dev Containers: Reopen Folder Locally».
- **Har du endret noe i `.devcontainer/`:** `Cmd+Shift+P` → «Dev Containers: Rebuild Container».

I terminalen inni containeren:

```bash
cp .env.example .env                 # første gang: sett ADMIN_TOKEN, og gjerne FAKE_DATE=2026-12-24T09:00
./utvikle.sh                         # appen på http://localhost:8080, data i ./data/ (Ctrl+C stopper)
pytest -q                            # testene
python3 tools/build_kartstil.py      # etter endringer i kartmønstrene
```

**Docker finnes ikke inni containeren.** Det er med vilje, for Docker-tilgang ville gitt
tilgang til hele Macen. Dette kjører du derfor i en vanlig terminal på Macen:

```bash
docker compose up -d --build         # appen i Docker, som i drift
./forhandsvis.sh data/kalendere/x    # én kalender med alle luker åpne på :8090, uten lagring
./pakk.sh data/kalendere/x           # offline-pakke
```

`CLAUDE.md` inneholder arbeidsreglene for Claude i dette prosjektet.

## Git og versjoner

Repoet ligger privat på https://github.com/njord123/nissejakten. Hver push bygger
imaget `ghcr.io/njord123/nissejakten` (privat) med GitHub Actions
(`.github/workflows/build.yml`): tester, gitleaks og bygg for amd64 og arm64.

| Hva | Kommando | Resultat |
|---|---|---|
| Se hva som er endret | `git status` og `git diff` | |
| Lagre en endring | `git add -A && git commit -m "Hva og hvorfor"` | lokalt punkt i historikken |
| Sende til GitHub | `git push` | image `:main`, som online-demoen henter automatisk |
| Ny versjon til prod | `git tag -a v0.2.0 -m "Beskrivelse" && git push origin v0.2.0` | image `:0.2.0`, deretter `./oppdater.sh prod 0.2.0` på online-serveren |
| Følge bygget | `gh run list` og `gh run watch` | |
| Angre ucommittet endring | `git restore <fil>` | |

Commitene bruker GitHubs noreply-adresse (satt med `git config user.email` bare for dette
repoet), så ingen privat e-post havner i historikken.

## Drift

Det finnes to versjoner. Begge bruker samme app og samme kalenderformat.

### Online: hosting på nett, flere kalendere
For deg som drifter kalendere for flere grupper på internett.
- prod og demo kjører bak Cloudflare Tunnel, uten åpne porter i ruteren.
- Nye versjoner hentes fra GitHub (`:main` til demo, `vX.Y.Z` til prod). Serveren må logge inn på ghcr.io fordi imaget er privat.
- Det er nattlig backup og automatisk oppdatering av demo.
- Oppskrift: [`deploy/online/LES-MEG.md`](deploy/online/LES-MEG.md). Den bruker en Raspberry Pi hjemme, men alle Linux-servere med Docker fungerer.

### Offline: noen drifter en kalender selv
For en gruppe som vil drifte selv på egen server, f.eks. et kontor som ikke vil ha oppgavene på nett.
- Pakken inneholder Docker-imaget, så serveren trenger verken internett eller GitHub-tilgang.
- Lag pakken på Macen:
  ```bash
  ./pakk.sh data/kalendere/kontoret                  # amd64 (vanlig server)
  ./pakk.sh --arm64 --navn familien data/kalendere/a data/kalendere/b   # ARM, flere kalendere
  ```
  Det gir `dist/nissejakten-<navn>[-arm64].tar.gz`.
- Mottakeren installerer på serveren: `tar xzf … && cd nissejakten && sudo ./install.sh`.
- Oppdatering: lag en ny pakke og kjør `install.sh` igjen. Kalendere, `.env` og databasen beholdes.
- Instruksjonene til mottakeren ligger i [`deploy/offline/LES-MEG.txt`](deploy/offline/LES-MEG.txt), som følger med i pakken.

## Sikkerhet

- **Ingen personopplysninger:** kallenavn, en tilfeldig personlig kode og IP-adresse (for å oppdage duplikatkontoer).
- **Kalenderkode og godkjenning:** fremmede kan ikke bli med uten kalenderkode. Nye kontoer må godkjennes i `/admin`, så ingen kan lage ekstra kontoer for å finne fasiten.
- **Innlogging:** tilfeldig token i nettleseren. Databasen lagrer bare en SHA-256-hash av tokenet. Med navn og personlig kode kan spilleren logge inn på en ny enhet.
- **Rate limiting** (per IP, i databasen): registrering 20/t, feil kalenderkode 10/15 min, feil personlig kode 10/15 min (også per navn), feil admin-passord 5/15 min, gjetting 30/min.
- **Isolasjon:** topplista, lukene og bildene er per kalender. Topplista krever innlogging.
- **Admin:** passordet (`ADMIN_TOKEN`) gir en HttpOnly-, SameSite=Strict- og Secure-cookie. POST krever JSON (CSRF-vern). På internett bør `/admin` i tillegg ligge bak Cloudflare Access.
- **Bak tunnel:** `TRUST_PROXY=cloudflare` henter klient-IP fra `CF-Connecting-IP`. Det skal bare settes når appen ikke kan nås utenom tunnelen. `SECURE_COOKIES=true` gir Secure-cookies og HSTS.
- **Headers:** CSP, `X-Frame-Options`, `nosniff`, `Referrer-Policy` og `Permissions-Policy`.
- **Container:** kjører som uid 1000 med skrivebeskyttet filsystem, uten Linux-capabilities, med `no-new-privileges` og minnegrense.
- `FAKE_DATE` og `AUTO_VERIFY` er bare for testing og demo, og logges som advarsel.

## Kartet

Hver kalender velger kart med `map.mode` i `kalender.yaml` (standard: `MAP_MODE` i `.env`).

| | `retro` | `osm` |
|---|---|---|
| Data | Natural Earth, ligger i appen | OpenStreetMap-vektorfliser (OpenMapTiles-skjema) |
| Trenger | ingenting | fliskilde: `TILE_URL` i `.env` eller `map.tiles` |
| Detaljer | land, kyst, elver, hovedveier (zoom ≤ 10) | helt ned til gater og hus (zoom 16) |
| Stil | `PALETTE` i `static/js/retromap.js` | `static/kartstil/nissestil.json` |

**Retro** tegnes i nettleseren som 8-bit pikselfliser med snø mot polene, juletrær og
bølger. Kartdataene i `static/mapdata/` lages med `tools/build_map_data.py`.

**OSM** tegnes med MapLibre (WebGL) og vår egen stil. Bare flisene hentes utenfra.
Stil, mønstre og snøbelte ligger i appen.
- **Fliskilde:** uten `TILE_URL` brukes [OpenFreeMap](https://openfreemap.org), som er gratis og uten nøkkel.
  Egen tileserver (f.eks. tileserver-gl med OpenMapTiles-data):
  `TILE_URL=http://kartserver:8081/data/v3.json` (TileJSON) eller `…/{z}/{x}/{y}.pbf`.
  `TILE_URL=` (tom) slår osm av. Nettleseren henter flisene direkte, og CSP slipper bare gjennom
  fliskildene som er i bruk.
- **8-bit-utseende:** `quantize: true` (standard) bytter hver piksel til nærmeste farge i
  paletten (`metadata."nisse:palette"` i stilen). `pixel_scale: 2–4` gir i tillegg store piksler.
- **Reserve:** uten WebGL, eller hvis tileserveren ikke svarer innen 10 sekunder, brukes
  retrokartet. Grunnen står nede i hjørnet av kartet.
- **Stedsnavn** (`labels: true`) er retrokartets pikselnavn lagt oppå kartet.

### Justere nissestilen

1. Åpne **`/admin/kartlab`**. Den viser samme stil på 8 steder fra verden til Paris i zoom 15,
   og har brytere for pikselstørrelse, palett og navn.
2. Rediger `static/kartstil/nissestil.json` og trykk **LAST STIL PÅ NYTT**. Med
   `docker compose up` på Macen er `static/` montert inn, så du trenger ikke bygge på nytt.
3. Mønstrene (snø, juletrær, bølger, by) tegnes som tekst i `tools/build_kartstil.py`.
   Kjør `python3 tools/build_kartstil.py` etter endringer. Det krever Pillow.

Huskeregler for stilen:
- **Bredder er i kartpiksler**, og nettleseren ganger dem opp med `pixel_scale`.
- **Bruk bare farger fra `nisse:palette`**. Testene sjekker dette.
- **Zoom i stilen er én lavere** enn zoomen i spillet. MapLibre bruker 512-pikslers fliser, så
  `minzoom: 13` i stilen tilsvarer zoom 14 i spillet.
- **Visuell redigering:** åpne stilen i [Maputnik](https://maplibre.org/maputnik/). Sett kilden
  `openmaptiles` til `https://tiles.openfreemap.org/planet`, og lim inn resultatet i
  `nissestil.json` igjen. Ta vare på `metadata`, og la `sprite` stå (serveren setter den).

**Egen stil uten ny bygging:** legg `nissestil.json` (og eventuelt `sprite.json`, `sprite.png` og
`snobelte.json`) i `DATA_DIR/kartstil/`. Filene der brukes i stedet for de innebygde.

## Lisenser

Koden er lisensiert under MIT (`LICENSE`). Fonten Press Start 2P er lisensiert under SIL OFL
(`static/vendor/fonts/OFL.txt`), Leaflet under BSD-2, MapLibre GL JS under BSD-3 og
maplibre-gl-leaflet under ISC (`static/vendor/maplibre/`). Retrokartet bruker Natural Earth
(public domain). OSM-kartet viser data © OpenStreetMap-bidragsytere (ODbL), og kreditering vises
i kartet.
