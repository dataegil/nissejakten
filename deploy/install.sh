#!/bin/sh
# Installerer eller oppdaterer Nissejakten fra en pakke (for maskiner uten internett).
# Kjøres i mappa du pakket ut:  sudo ./deploy/install.sh
#
# Skriptet: laster inn appen fra pakken, tar backup, legger inn kalenderne, starter og
# sjekker at appen svarer. Første gang lager det også .env med et tilfeldig admin-passord.
# Kalendere som finnes fra før, blir ALDRI overskrevet (bare bilder som mangler, legges til).
set -e
cd "$(dirname "$0")/.."             # gå til hovedmappa (der docker-compose.yml ligger)

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker er ikke installert. På Ubuntu/Debian:"
  echo "  sudo apt update && sudo apt install -y docker.io docker-compose-v2"
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "Får ikke kontakt med Docker. Prøv:  sudo ./deploy/install.sh"
  exit 1
fi
if ! docker compose version >/dev/null 2>&1; then
  echo "Fant ikke Docker Compose. På Ubuntu/Debian:  sudo apt install -y docker-compose-v2"
  exit 1
fi

echo "==> 1/5 Laster inn appen fra pakken (tar litt tid)"
gunzip -c nissejakten-image.tar.gz | docker load --quiet
docker tag nissejakten:pakke nissejakten:lokal      # navnet docker-compose.yml bruker
docker rmi nissejakten:pakke >/dev/null             # fjerner bare det ekstra navnet

echo "==> 2/5 Tar backup"
./deploy/backup.sh

echo "==> 3/5 Legger inn kalenderne"
mkdir -p data/kalendere
for SRC in pakke-kalendere/*/; do
  [ -f "$SRC/kalender.yaml" ] || continue
  ID=$(basename "$SRC")
  DST="data/kalendere/$ID"
  if [ -d "$DST" ]; then
    echo "    «$ID» finnes fra før og beholdes (bare bilder som mangler, legges til)"
    mkdir -p "$DST/bilder"
    for f in "$SRC"bilder/*; do
      [ -f "$f" ] || continue
      [ -e "$DST/bilder/$(basename "$f")" ] || cp "$f" "$DST/bilder/"
    done
  else
    cp -R "$SRC" "$DST"
    echo "    la inn «$ID»"
  fi
done
chown -R 1000:1000 data             # appen kjører som bruker 1000 i containeren

echo "==> 4/5 Starter"
if [ ! -f .env ]; then
  PASSORD=$(head -c 18 /dev/urandom | base64 | tr -d '/+=')
  sed "s/^ADMIN_TOKEN=.*/ADMIN_TOKEN=$PASSORD/" .env.example > .env
  chmod 600 .env
  echo "    laget .env med admin-passord: $PASSORD  (står i .env)"
fi
if ! docker compose up -d; then
  echo "Klarte ikke å starte. Er porten i bruk? Endre PORT i .env og prøv igjen."
  exit 1
fi

echo "==> 5/5 Sjekker at appen svarer"
PORT=$(grep -E '^PORT=' .env | cut -d= -f2)
PORT=${PORT:-8080}
for i in $(seq 1 30); do
  if docker compose exec -T nissejakten python -c \
      "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)" \
      >/dev/null 2>&1; then
    echo
    echo "Ferdig! Nissejakten kjører på http://$(hostname -I | awk '{print $1}'):$PORT"
    echo "Admin-siden: /admin   (passordet er ADMIN_TOKEN i .env)"
    exit 0
  fi
  sleep 2
done
echo "FEIL: appen svarer ikke. Se loggen med: sudo docker compose logs --tail 50"
exit 1
