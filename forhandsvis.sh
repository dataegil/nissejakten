#!/bin/sh
# Forhåndsviser én kalendermappe lokalt, med alle 24 luker åpne.
#
#   ./forhandsvis.sh data/kalendere/ow-oppgaver      (standard: eksempel)
#
# Åpne http://localhost:8090  – admin: http://localhost:8090/admin (passord: forhandsvis)
# Ingen kalenderkode trengs, og nye spillere godkjennes automatisk.
# Oppgavefila leses på nytt når du lagrer, så du kan redigere mens den kjører.
# Testpoengene lagres ikke (forsvinner når du stopper med Ctrl+C).
set -e
cd "$(dirname "$0")"
DIR=${1:-eksempel}
DIR=${DIR%/}
[ -f "$DIR/oppgaver.yaml" ] && [ -f "$DIR/kalender.yaml" ] || {
  echo "$DIR/ er ikke en kalendermappe (mangler kalender.yaml eller oppgaver.yaml)."; exit 1; }
docker info >/dev/null 2>&1 || { echo "Docker kjører ikke. Start Docker Desktop først."; exit 1; }

echo "Bygger ..."
docker build -q -t nissejakten:dev . >/dev/null
echo "Forhåndsviser $DIR/ på http://localhost:8090  (admin-passord: forhandsvis, stopp med Ctrl+C)"
# Kalenderen monteres skrivebeskyttet. Koden overstyres ved at kalender.yaml byttes ut
# med en kopi uten kode i en midlertidig mappe.
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
grep -v -e '^code:' -e '^active:' "$DIR/kalender.yaml" > "$TMP/kalender.yaml" || true
docker run --rm -it -p 8090:8000 \
  -e FAKE_DATE=2026-12-24T12:00 -e ADMIN_TOKEN=forhandsvis -e AUTO_VERIFY=1 \
  -e DATA_DIR=/tmp/data -e CALENDARS_DIR=/tmp/kal \
  --tmpfs /tmp:uid=1000 \
  -v "$(cd "$DIR" && pwd):/tmp/kal/forhandsvis:ro" \
  -v "$TMP/kalender.yaml:/tmp/kal/forhandsvis/kalender.yaml:ro" \
  --entrypoint gunicorn nissejakten:dev -b 0.0.0.0:8000 "app.main:create_app()"
