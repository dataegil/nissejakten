# Plan

README.md beskriver hvordan ting er **nå**. Denne fila beskriver **veien videre**.
Oppdateres når en fase er ferdig eller planene endres.

**Vi er her: fase 2.**

---

## Fase 1: Spillet ✅ ferdig

- [x] Julekalender med 24 luker, poeng etter avstand, toppliste
- [x] Flere kalendere i én installasjon, kalenderkode og godkjenning i `/admin`
- [x] Retrokart (virker uten internett) og OSM-kart med nissestil
- [x] Automatiske tester
- [x] Dev-container med brannmur for utvikling og testing

## Fase 2: Drift på hjemmenettet ⏳ pågår

Vi er fortsatt i utviklingsmodus: ingenting er i ekte bruk ennå, så alt kan endres.
Målet: spillet kjører stabilt på Pi-en, og du kan oppdatere og fikse det selv.

- [x] Ryddet: én versjon, som installeres med git eller med pakke (`deploy/`)
- [x] Dokumentasjon på vanlig norsk, og git forklart i `docs/git.md`
- [ ] Sette opp Pi-en med git etter `deploy/LES-MEG.md`
- [ ] Nattlig backup i crontab på Pi-en
- [ ] Prøve en hel runde selv: endre noe her → commit → push → `oppdater.sh` på Pi-en
- [ ] Tagge dette som `v0.4.0` (den første versjonen `oppdater.sh` kan gå tilbake til)
- [ ] Prøve å gå tilbake til en tagget versjon med `oppdater.sh v0.4.0`
- [ ] Lage en pakke med `deploy/pakk.sh` og teste den på en annen maskin

## Fase 3: På internett (senere, ikke bestemt)

Bare hvis spillere utenfor hjemmenettet skal være med. Legges oppå installasjonen,
uansett om den er installert med git eller pakke.

- [ ] Domene
- [ ] Cloudflare Tunnel: gjør Pi-en tilgjengelig uten å åpne porter i ruteren
- [ ] Cloudflare Access foran `/admin` (engangskode på e-post)
- [ ] Slå på `TRUST_PROXY=cloudflare` og `SECURE_COOKIES=true` (støtten finnes allerede i koden, se `app/config.py`)
- [ ] Eventuelt en egen demo-instans ved siden av den ekte

## Ideer (kanskje en gang)

- Ferdigbygde images på GitHub, så Pi-en slipper å bygge selv (raskere oppdatering, men krever innlogging)
- Eget privat repo for kalenderne, så de også får historikk
- Pi-en på eget nett (VLAN) i ruteren
- Egen tileserver for OSM-kartet på hjemmenettet
