# Git uten stress

Git holder styr på alle versjoner av koden. Her er det du trenger, forklart enkelt.

## Tre steder koden finnes

```
  Her (Macen / dev-containeren)        GitHub                        Pi-en
  ─────────────────────────────        ──────                        ─────
  du endrer filer                      sikker kopi i skyen           kjører spillet
          │                                ▲   │
          └── commit (lagre lokalt)        │   └── git pull (oppdater.sh henter)
          └── push (send opp) ─────────────┘
```

- **Commit** = et lagringspunkt *her*, med en kort beskrivelse. Som «Lagre som» med en
  notatlapp. Ingenting sendes noe sted.
- **Push** = send commitene dine opp til GitHub. Først nå kan Pi-en hente dem.
- **Pull** = hent nye commiter fra GitHub. Det gjør `oppdater.sh` på Pi-en for deg.
- **Tagg** = en navnelapp på én bestemt commit, f.eks. `v0.3.0`. Den endrer ingenting,
  men gjør det lett å finne tilbake: «versjonen som virket i desember».

Pi-en kjører det som ligger i `main` på GitHub. Så: **det du pusher, havner på Pi-en
neste gang du kjører `oppdater.sh` der.** Ikke før.

## Den vanlige runden

```bash
git status                 # 1. hvilke filer er endret?
git diff                   # 2. hva er endret i dem? (q for å avslutte)
pytest -q                  # 3. virker alt fortsatt?
git add -A                 # 4. ta med alle endringene i neste commit
git commit -m "Kort beskrivelse av hva og hvorfor"   # 5. lagre punktet
git push                   # 6. send til GitHub
```

Deretter på Pi-en: `./deploy/online/oppdater.sh`.

**Tips:** I VS Code viser *Source Control*-panelet (ikonet med grener til venstre)
akkurat det samme som `git status` og `git diff`, med farger. Klikk på en fil for å
se hva som er endret. Det er den enkleste måten å forstå hva du er i ferd med å committe.

### Hva sjekker jeg før commit?

- Står det noe under `git status` som **ikke** skal i git? Spesielt `.env`, `data/`
  eller kalendermapper med fasit. (`.gitignore` stopper disse, men se likevel.)
- Ser endringene i `git diff` ut som det du forventet?
- Er testene grønne?

### Etter push

GitHub kjører testene og ser etter hemmeligheter. På repo-siden på github.com ser du
en grønn hake (ok) eller et rødt kryss (noe feilet) ved siden av siste commit. Klikk på
krysset for å se hva. Fra terminalen: `gh run list`.

## Versjoner med tagg

Lag en tagg når noe virker bra og du vil kunne komme tilbake til det:

```bash
git tag -a v0.3.0 -m "Hva som er nytt"   # lag navnelappen på siste commit
git push origin v0.3.0                   # send den til GitHub
git tag                                  # se alle taggene
```

Nummereringen er fri, men en vanlig regel: øk det siste tallet for små fikser
(`v0.3.1`), det midterste for nye ting (`v0.4.0`).

Gå tilbake på Pi-en: `./deploy/online/oppdater.sh v0.3.0` (fungerer for v0.3.0 og nyere).
Tilbake til nyeste igjen: `./deploy/online/oppdater.sh`.

## Angre

| Situasjon | Kommando |
|---|---|
| Angre endringer i én fil (ikke committet ennå) | `git restore <fil>` |
| Angre alle endringer siden siste commit | `git restore .` |
| Tok med en fil i `git add` ved en feil | `git restore --staged <fil>` |
| Angre siste commit, men beholde endringene i filene (før push) | `git reset --soft HEAD~1` |
| Se historikken | `git log --oneline` |
| Se hva en gammel commit endret | `git show <kode fra git log>` |

Har du **pushet** noe feil, er det enklest å rette det og lage en ny commit
oppå. Historikken på GitHub skal ikke skrives om.

**Hvis en hemmelighet eller fasit har havnet på GitHub:** bytt passordet med en gang.
Å slette fila er ikke nok, for den ligger fortsatt i historikken. Spør om hjelp.

## Hva som aldri skal i git

| Hva | Hvorfor | Hvor det ligger i stedet |
|---|---|---|
| `.env` | passord | bare på hver maskin |
| `data/` (database og kalendere) | fasiten og spillernes poeng | på Macen og på Pi-en |
| `backup/`, `dist/` | store filer, og fasit | lokalt |

Bare eksempelkalenderen i `eksempel/` ligger i git.
