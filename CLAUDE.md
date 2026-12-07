# Arbeidsregler for Claude i Nissejakten

Nissejakten er en julekalender med 24 luker i 80-talls arkadestil: en gåte, og så klikker
spilleren i kartet. Flask, SQLite, vanilla JS og Leaflet/MapLibre. Se README.md.

## Hvordan vi snakker og jobber sammen

Denne delen holder Claude oppdatert når brukeren sier hvordan de vil ha det.

- **Norsk, enkelt og hverdagslig.** Brukeren er ikke utvikler. Forklar faguttrykk kort
  første gang de dukker opp (f.eks. «commit = et lagringspunkt»).
- **Brukeren skal eie prosjektet.** Målet er at brukeren kan forstå, drifte og fikse ting
  selv, uten Claude. Velg derfor den enkleste løsningen brukeren kan lese og forstå,
  framfor den smarteste. Ikke legg til nye verktøy, tjenester eller lag uten å spørre.
- **Brukeren gjør git og drift selv.** Ikke commit, push, tagg eller deploy på egen hånd.
  Kodeendringer kan Claude gjøre direkte.
- **Avslutt hver arbeidsøkt med en menneskelig oppsummering:**
  1. Hva som er endret, og hvorfor, i vanlige ord (ikke en fil-for-fil-liste).
  2. Hva brukeren bør sjekke (f.eks. `git status`, `git diff`, VS Code Source Control).
  3. Ferdige kommandoer å kopiere: commit med forslag til melding, push, og eventuelt
     tagg og `oppdater.sh` på Pi-en, med én linje om hva hver gjør.
- **README beskriver det som finnes nå. PLAN.md beskriver veien videre.** Ikke skriv om
  ting i README som ikke er i drift. Kryss av og oppdater PLAN.md når noe blir ferdig.
- **Hold dokumentasjonen oppdatert** når noe endres: README.md, PLAN.md,
  deploy/LES-MEG.md og docs/.
- **Vi er i utviklingsmodus.** Ingenting er i produksjon eller må vernes ennå. Ikke lag
  overgangsløsninger eller migrering for gamle oppsett; endre heller rett fram.

## Hemmeligheter og fasit

- Kalenderne (`data/kalendere/`) inneholder fasiten og skal **aldri** i git.
  Repoet er **offentlig** på GitHub, så alt som committes, kan leses av alle.
  Bare `eksempel/` ligger i git.
- Eksempeloppgavene og verktøyene i `tools/` er bare utgangspunkt, ikke ekte kalendere.
  At svarene der kan ses, er ikke et problem: gjenbruker noen dem, er det deres ansvar.
- **Skriv aldri til `.env`.** Test heller med miljøvariabler eller en egen datamappe,
  f.eks. `DATA_DIR=/tmp/test ...`.
- Commits bruker GitHubs noreply-adresse, som er satt i dette repoets git-config.

## Slik er oppsettet

- **Her:** dev-container med brannmur. Nettsteder som ikke står i
  `.devcontainer/init-firewall.sh`, er stengt. Docker finnes ikke her: `docker compose`,
  `forhandsvis.sh` og `deploy/pakk.sh` kjører brukeren på Macen (pakk.sh virker også på Pi-en).
- **Én driftsversjon** i `deploy/`, med samme mappeoppsett, `docker-compose.yml` og `.env`
  overalt. To måter å få den inn på en server:
  - med git: `git clone`, og `deploy/oppdater.sh` henter, bygger imaget `nissejakten:lokal` og starter.
  - med pakke: `deploy/pakk.sh` lager en pakke med image og kalendere, og `deploy/install.sh` installerer.
    Den må alltid kunne kjøre på en vanlig Ubuntu-server (amd64/arm64) uten internett.
- Kjører på det lokale nettet. Ingen tunnel og ikke på internett (ennå, se PLAN.md).
- Tester: `pytest -q`. Appen: `./utvikle.sh` (port 8080).
- Kartet kan sjekkes med Playwright og Chromium i headless-modus
  (`executable_path="/usr/bin/chromium"`). Lag testdata i en egen mappe, ikke i `data/`.
