# 🎅 Nissejakten

Julekalender i 80-talls arkadestil. Hver dag 1.–24. desember åpnes en ny luke med en
gåte, rebus, chiffer e.l. Spilleren klikker i kartet der de tror nissen er, og får
0–1000 poeng etter avstand. Ett forsøk per luke, og forrige luke må tas før neste.

- **Flere kalendere i én installasjon.** Jobben, familien og vennegjengen får hver sin kalender med egne oppgaver og egen toppliste.
- **Ingen personopplysninger.** Spillerne oppgir bare et kallenavn og **kalenderkoden** de har fått av deg. Ingen e-post.
- **Godkjenning.** Hver spiller får en personlig kode som du godkjenner i `/admin`.
- **Drift:** én Docker-container, Flask + SQLite. Kjører på en Raspberry Pi hjemme (bak Cloudflare Tunnel) eller på en hvilken som helst Ubuntu-server, med eller uten internett.
- **Kart:** innebygd 8-bit retrokart (Natural Earth), uten tileserver eller internett.

## Struktur

```
app/                 Flask-backend (main.py: API, calendars.py: kalendere, game.py: regler og poeng)
static/              frontend (vanilla JS + Leaflet, alt lagt lokalt)
eksempel/            eksempelkalender: kalender.yaml + oppgaver.yaml + bilder/
deploy/pi/           Raspberry Pi: prod + demo + Cloudflare Tunnel (se LES-MEG-PI.md)
deploy/ubuntu/       offline-/serverpakke (lages av pakk.sh)
tests/               pytest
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

## Utvikling (Mac)

```bash
cp .env.example .env                 # sett ADMIN_TOKEN, og gjerne FAKE_DATE=2026-12-24T09:00
docker compose up -d --build         # http://localhost:8080, data i ./data/
./forhandsvis.sh data/kalendere/x    # én kalender med alle luker åpne på :8090, uten lagring

python3 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/pytest                     # testene
```

## Git og versjoner

Repoet ligger privat på https://github.com/njord123/nissejakten. Hver push bygger
imaget `ghcr.io/njord123/nissejakten` (privat) med GitHub Actions
(`.github/workflows/build.yml`): tester, gitleaks og bygg for amd64 og arm64.

| Hva | Kommando | Resultat |
|---|---|---|
| Se hva som er endret | `git status` og `git diff` | |
| Lagre en endring | `git add -A && git commit -m "Hva og hvorfor"` | lokalt punkt i historikken |
| Sende til GitHub | `git push` | image `:main`, som demo på Pi-en henter automatisk |
| Ny versjon til prod | `git tag -a v0.2.0 -m "Beskrivelse" && git push origin v0.2.0` | image `:0.2.0`, deretter `./oppdater.sh prod 0.2.0` på Pi-en |
| Følge bygget | `gh run list` og `gh run watch` | |
| Angre ucommittet endring | `git restore <fil>` | |

Commitene bruker GitHubs noreply-adresse (satt med `git config user.email` bare for dette
repoet), så ingen privat e-post havner i historikken.

## Drift

| Hvor | Hvordan |
|---|---|
| **Raspberry Pi hjemme, på internett** | [`deploy/pi/LES-MEG-PI.md`](deploy/pi/LES-MEG-PI.md): prod og demo bak Cloudflare Tunnel, uten åpne porter. Imagene bygges av GitHub Actions (`:main` til demo, `vX.Y.Z` til prod). Pi-en må logge inn på ghcr.io fordi imaget er privat. |
| **Ubuntu-server, med eller uten internett** | `./pakk.sh [--arm64] data/kalendere/a data/kalendere/b` lager `dist/nissejakten-<navn>.tar.gz` med image, kalendere og `install.sh`. På serveren: `tar xzf … && cd nissejakten && sudo ./install.sh`. Se `deploy/ubuntu/LES-MEG.txt`. |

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

Kartet tegnes i nettleseren som 8-bit pikselfliser fra Natural Earth-data, med snø mot
polene, juletrær og bølger. Fargene står i `PALETTE` øverst i `static/js/retromap.js`.
Kartdataene i `static/mapdata/` lages med `tools/build_map_data.py`.

## Lisenser

Koden er lisensiert under MIT (`LICENSE`). Fonten Press Start 2P er lisensiert under SIL OFL
(`static/vendor/fonts/OFL.txt`), Leaflet under BSD-2, og kartdataene er fra Natural Earth (public domain).
