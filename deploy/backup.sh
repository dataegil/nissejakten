#!/bin/sh
# Tar sikkerhetskopi av databasen og kalenderne til backup/<dato-tid>/ og sletter
# kopier som er eldre enn 14 dager.
# Kjøres av oppdater.sh og install.sh, og hver natt hvis du har lagt den inn i crontab
# (se deploy/LES-MEG.md).
set -e
cd "$(dirname "$0")/.."             # gå til hovedmappa (der docker-compose.yml ligger)
if [ ! -d data ]; then
  echo "    ingen data/ ennå, hopper over backup"
  exit 0
fi

DEST=backup/$(date +%Y%m%d-%H%M%S)
mkdir -p "$DEST"
if [ -f data/julekalender.db ]; then
  # Bruker Python i appens eget image, så serveren ikke trenger noe ekstra installert.
  # SQLites backup-funksjon gir en hel og riktig kopi selv om appen skriver akkurat nå.
  docker run --rm --user "$(id -u):$(id -g)" --entrypoint python \
    -v "$PWD/data:/data" -v "$PWD/$DEST:/backup" nissejakten:lokal -c "
import sqlite3
src, dst = sqlite3.connect('/data/julekalender.db'), sqlite3.connect('/backup/julekalender.db')
src.backup(dst)
dst.close(); src.close()"
fi
if [ -d data/kalendere ]; then
  tar czf "$DEST/kalendere.tar.gz" -C data kalendere
fi
find backup -mindepth 1 -maxdepth 1 -type d -mtime +14 -exec rm -rf {} +
echo "    backup: $DEST"
