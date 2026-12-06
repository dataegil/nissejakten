#!/bin/sh
# Oppdaterer Nissejakten på serveren til en ny versjon fra GitHub.
#
#   ./deploy/online/oppdater.sh           siste versjon av main
#   ./deploy/online/oppdater.sh v0.3.0    en bestemt versjon (en tagg), f.eks. for å gå tilbake
#
# Skriptet gjør fire ting: tar backup, henter koden, bygger og starter, og sjekker at appen svarer.
set -e
cd "$(dirname "$0")/../.."          # gå til rota av repoet, uansett hvor skriptet kjøres fra
MAL=${1:-main}

# Koden på serveren skal bare komme fra GitHub. Er den endret her, stopper vi.
if ! git diff --quiet HEAD; then
  echo "Koden på denne maskinen er endret lokalt (se: git status)."
  echo "Gjør endringene på utviklingsmaskinen i stedet, og angre dem her med: git restore ."
  exit 1
fi

echo "==> 1/4 Tar backup"
./deploy/online/backup.sh

echo "==> 2/4 Henter $MAL fra GitHub"
git fetch --tags --quiet origin
# Versjoner fra før v0.3.0 hadde et annet oppsett (uten PLAN.md og dette skriptet)
if ! git cat-file -e "$MAL:PLAN.md" 2>/dev/null; then
  echo "Finner ikke versjonen $MAL, eller den er eldre enn v0.3.0 og bruker et annet oppsett."
  echo "Se hvilke versjoner som finnes med: git tag"
  exit 1
fi
if [ "$MAL" = main ]; then
  git checkout --quiet main
  git pull --ff-only --quiet
else
  git checkout --quiet "$MAL"
fi
VERSION=$(git describe --tags --always)
export VERSION
echo "    versjon: $VERSION"

echo "==> 3/4 Bygger og starter (et par minutter på en Pi)"
mkdir -p data/kalendere
docker compose up -d --build

echo "==> 4/4 Sjekker at appen svarer"
PORT=$(grep -E '^PORT=' .env 2>/dev/null | cut -d= -f2)
PORT=${PORT:-8080}
for i in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:$PORT/healthz" >/dev/null 2>&1; then
    docker image prune -f >/dev/null        # rydder bort gamle images
    echo
    echo "Ferdig! Nissejakten $VERSION kjører på http://$(hostname -I | awk '{print $1}'):$PORT"
    exit 0
  fi
  sleep 2
done
echo "FEIL: appen svarer ikke. Se loggen med: docker compose logs --tail 50"
exit 1
