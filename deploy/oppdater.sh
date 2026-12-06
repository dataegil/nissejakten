#!/bin/sh
# Installerer eller oppdaterer Nissejakten fra GitHub (for maskiner med git og internett).
#
#   ./deploy/oppdater.sh           siste versjon av main
#   ./deploy/oppdater.sh v0.4.0    en bestemt versjon (en tagg), f.eks. for å gå tilbake
#
# Skriptet: tar backup, henter koden, bygger appen, starter den og sjekker at den svarer.
# Første gang lager det også .env med et tilfeldig admin-passord.
set -e
cd "$(dirname "$0")/.."             # gå til hovedmappa, uansett hvor skriptet kjøres fra
MAL=${1:-main}

# Har brukeren lov til å bruke Docker? (Vanlig feil første gang.)
if ! docker info >/dev/null 2>&1; then
  echo "Får ikke kontakt med Docker. Enten er Docker ikke installert, eller så har"
  echo "brukeren din ikke lov til å bruke det. Kjør dette, logg ut og inn igjen, og prøv på nytt:"
  echo "  sudo usermod -aG docker \$USER"
  exit 1
fi

# Koden på serveren skal bare komme fra GitHub. Er den endret her, stopper vi.
if ! git diff --quiet HEAD; then
  echo "Koden på denne maskinen er endret lokalt (se: git status)."
  echo "Gjør endringene på utviklingsmaskinen i stedet, og angre dem her med: git restore ."
  exit 1
fi

echo "==> 1/5 Tar backup"
./deploy/backup.sh

echo "==> 2/5 Henter $MAL fra GitHub"
git fetch --tags --quiet origin
# Versjoner fra før v0.4.0 hadde et annet oppsett, uten dette skriptet
if ! git cat-file -e "$MAL:deploy/oppdater.sh" 2>/dev/null; then
  echo "Finner ikke versjonen $MAL, eller den er eldre enn v0.4.0 og bruker et annet oppsett."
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
echo "    versjon: $VERSION"

echo "==> 3/5 Bygger appen (et par minutter på en Pi)"
docker build --quiet --build-arg VERSION="$VERSION" -t nissejakten:lokal . >/dev/null

echo "==> 4/5 Starter"
if [ ! -f .env ]; then
  PASSORD=$(head -c 18 /dev/urandom | base64 | tr -d '/+=')
  sed "s/^ADMIN_TOKEN=.*/ADMIN_TOKEN=$PASSORD/" .env.example > .env
  chmod 600 .env
  echo "    laget .env med admin-passord: $PASSORD  (står i .env)"
fi
mkdir -p data/kalendere
docker compose up -d

echo "==> 5/5 Sjekker at appen svarer"
PORT=$(grep -E '^PORT=' .env | cut -d= -f2)
PORT=${PORT:-8080}
for i in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:$PORT/healthz" >/dev/null 2>&1; then
    docker image prune -f >/dev/null        # rydder bort gamle images
    echo
    echo "Ferdig! Nissejakten $VERSION kjører på http://$(hostname -I | awk '{print $1}'):$PORT"
    echo "Admin-siden: /admin   (passordet er ADMIN_TOKEN i .env)"
    exit 0
  fi
  sleep 2
done
echo "FEIL: appen svarer ikke. Se loggen med: docker compose logs --tail 50"
exit 1
