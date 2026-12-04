#!/bin/sh
# Installerer eller oppdaterer Nissejakten. Kjør fra denne mappa:  sudo ./install.sh
#
# - Laster inn Docker-imaget fra pakken
# - Lager .env med tilfeldig admin-passord (første gang)
# - Kopierer kalenderne fra pakken til data/kalendere/ – men ALDRI over en kalender som
#   finnes fra før (bare bilder som mangler legges til)
# - Tar sikkerhetskopi av databasen før ny versjon starter
set -e
cd "$(dirname "$0")"

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker er ikke installert. På Ubuntu:"
  echo "  sudo apt update && sudo apt install -y docker.io docker-compose-v2"
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "Får ikke kontakt med Docker. Prøv:  sudo ./install.sh"
  exit 1
fi
if docker compose version >/dev/null 2>&1; then
  COMPOSE="docker compose"
else
  echo "Fant ikke Docker Compose v2. På Ubuntu:  sudo apt install -y docker-compose-v2"
  exit 1
fi

echo "Laster inn Docker-image (tar litt tid) ..."
gunzip -c nissejakten-image.tar.gz | docker load

if [ ! -f .env ]; then
  TOKEN=$(head -c 18 /dev/urandom | base64 | tr -d '/+=')
  sed "s/^ADMIN_TOKEN=.*/ADMIN_TOKEN=$TOKEN/" .env.example > .env
  chmod 600 .env
  echo "Laget .env (admin-passord: $TOKEN – står i .env)"
else
  echo "Beholder eksisterende .env"
fi
case "$(grep -E '^ADMIN_TOKEN=' .env | cut -d= -f2- | tr -d ' "')" in
  ""|hemmelig) echo "ADVARSEL: ADMIN_TOKEN i .env er tomt eller «hemmelig». Admin-siden er da AV." ;;
esac

mkdir -p data/kalendere
for SRC in pakke-kalendere/*/; do
  [ -f "$SRC/kalender.yaml" ] || continue
  ID=$(basename "$SRC")
  DST="data/kalendere/$ID"
  if [ -d "$DST" ]; then
    echo "Kalender «${ID}» finnes fra før – beholdes (bare bilder som mangler legges til)."
    mkdir -p "$DST/bilder"
    for f in "$SRC"bilder/*; do
      [ -f "$f" ] || continue
      [ -e "$DST/bilder/$(basename "$f")" ] || cp "$f" "$DST/bilder/"
    done
  else
    cp -R "$SRC" "$DST"
    echo "La inn kalender «${ID}»."
  fi
done

# Sikkerhetskopi av databasen før den nye versjonen starter
if [ -f data/julekalender.db ]; then
  mkdir -p data/backup
  BACKUP="data/backup/julekalender-$(date +%Y%m%d-%H%M%S).db"
  docker run --rm -v "$(pwd)/data:/data" --user 0 --entrypoint python nissejakten:latest -c "
import sqlite3
src, dst = sqlite3.connect('/data/julekalender.db'), sqlite3.connect('/$BACKUP')
src.backup(dst); dst.close(); src.close()
" || { echo "Klarte ikke å ta sikkerhetskopi av databasen – avbryter."; exit 1; }
  echo "Sikkerhetskopi: $BACKUP"
fi

# Appen kjører som uid 1000 i containeren
chown -R 1000:1000 data

if ! $COMPOSE up -d; then
  echo "Klarte ikke å starte. Er porten i bruk? Endre PORT i .env og kjør ./install.sh igjen."
  exit 1
fi

PORT=$(grep -E '^PORT=' .env | cut -d= -f2)
IP=$(hostname -I 2>/dev/null | awk '{print $1}')
echo
echo "Nissejakten kjører!"
echo "  Spill:  http://${IP:-<ip>}:${PORT:-8080}"
echo "  Admin:  http://${IP:-<ip>}:${PORT:-8080}/admin   (passord: ADMIN_TOKEN i .env)"
echo "  Kalenderkoder står i /admin og i data/kalendere/<id>/kalender.yaml"
