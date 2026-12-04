#!/bin/sh
# Oppdaterer prod eller demo til en ny versjon av imaget.
#
#   ./oppdater.sh demo            henter siste :main og starter demo på nytt hvis det er nytt
#   ./oppdater.sh prod 0.2.0      setter PROD_TAG=0.2.0 i .env, tar backup og starter prod
#   ./oppdater.sh prod            henter og starter prod på nytt med samme versjon
set -e
cd "$(dirname "$0")"
SVC=$1
case "$SVC" in prod|demo) ;; *) sed -n '2,7p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;; esac

if [ "$SVC" = prod ] && [ -n "$2" ]; then
  echo "$2" | grep -Eq '^[A-Za-z0-9._-]+$' || { echo "Ugyldig versjon: $2"; exit 1; }
  ./backup.sh
  sed -i.bak "s/^PROD_TAG=.*/PROD_TAG=$2/" .env && rm -f .env.bak
  echo "PROD_TAG=$2"
fi

docker compose pull -q "$SVC"
docker compose up -d "$SVC"

# Vent til appen svarer
PORT=8080; [ "$SVC" = demo ] && PORT=8090
for i in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:$PORT/healthz" >/dev/null 2>&1; then
    echo "$SVC kjører: $(docker compose images "$SVC" --format '{{.Repository}}:{{.Tag}}' 2>/dev/null | tail -1)"
    docker image prune -f >/dev/null
    exit 0
  fi
  sleep 2
done
echo "FEIL: $SVC svarer ikke på /healthz. Se: docker compose logs $SVC"
exit 1
