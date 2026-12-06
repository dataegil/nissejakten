#!/bin/sh
# Tar sikkerhetskopi av databasen og kalenderne til backup/<dato-tid>/ og sletter
# kopier som er eldre enn 14 dager.
# Kjøres av oppdater.sh, og hver natt hvis du har lagt den inn i crontab (se LES-MEG.md).
# Krever sqlite3:  sudo apt install -y sqlite3
set -e
cd "$(dirname "$0")/../.."          # gå til rota av repoet
if [ ! -d data ]; then
  echo "    ingen data/ ennå, hopper over backup"
  exit 0
fi

DEST=backup/$(date +%Y%m%d-%H%M%S)
mkdir -p "$DEST"
if [ -f data/julekalender.db ]; then
  # .backup gir en hel og riktig kopi selv om appen skriver til databasen akkurat nå
  sqlite3 data/julekalender.db ".backup '$DEST/julekalender.db'"
fi
if [ -d data/kalendere ]; then
  tar czf "$DEST/kalendere.tar.gz" -C data kalendere
fi
find backup -mindepth 1 -maxdepth 1 -type d -mtime +14 -exec rm -rf {} +
echo "    backup: $DEST"
