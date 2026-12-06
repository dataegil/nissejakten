#!/bin/sh
# Starter appen for utvikling på http://localhost:8080 (uten Docker).
# Bruker innstillingene i .env og data/ som datamappe. Endringer i koden lastes
# automatisk på nytt. Stopp med Ctrl+C.
#
# I dev-containeren:   ./utvikle.sh
# På Macen (med .venv): PATH=.venv/bin:$PATH ./utvikle.sh
set -e
cd "$(dirname "$0")"
if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi
export DATA_DIR="$PWD/data"
PORT=${PORT:-8080}
echo "Nissejakten: http://localhost:$PORT   (admin: http://localhost:$PORT/admin)"
exec gunicorn -b "0.0.0.0:$PORT" -w 1 --threads 4 --reload "app.main:create_app()"
