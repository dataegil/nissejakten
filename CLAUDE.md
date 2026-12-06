# Arbeidsregler for Claude i Nissejakten

Nissejakten er en julekalender med 24 luker i 80-talls arkadestil: en gåte, og så klikker
spilleren i kartet. Den er laget med Flask, SQLite, vanilla JS og Leaflet/MapLibre. Se README.md.

## Språk og samarbeid
- Svar på norsk, i et enkelt og hverdagslig språk. Brukeren er ikke utvikler, så forklar
  faguttrykk kort når de dukker opp.
- Brukeren vil gjøre mest mulig selv. Gi kommandoer for git, drift og oppsett klare til å
  kopiere, med en kort forklaring av hva hver gjør. Ikke commit, push, tagg eller deploy på
  egen hånd. Kodeendringer kan du gjøre direkte.
- Hold README.md, deploy/online/LES-MEG.md og deploy/offline/LES-MEG.txt oppdatert når noe endres.

## Hemmeligheter og fasit
- Oppgavene (`data/kalendere/`, `kalendere/`) inneholder fasiten og skal **aldri** i git,
  selv om repoet er privat. Bare `eksempel/` ligger i git.
- **Skriv aldri til `.env`.** Test heller med miljøvariabler eller en egen datamappe, f.eks.
  `DATA_DIR=/tmp/test ...`.
- Commits bruker GitHubs noreply-adresse, som er satt i dette repoets git-config.

## Miljøet
- Du kjører i en dev-container med brannmur. Nettsteder som ikke står i
  `.devcontainer/init-firewall.sh`, er stengt. Docker finnes ikke her: `docker compose`,
  `forhandsvis.sh` og `pakk.sh` kjører brukeren på Macen.
- Tester: `pytest -q`. Appen: `./utvikle.sh` (port 8080).
- Kartet kan sjekkes med Playwright og Chromium i headless-modus (`executable_path="/usr/bin/chromium"`).
  Lag testdata i en egen mappe, ikke i `data/`.
- Ingen bakoverkompatibilitet med gamle v1-installasjoner trengs. Men det må alltid gå an å
  lage en offline-pakke som kjører på en vanlig Ubuntu-server (amd64/arm64, uten internett).
