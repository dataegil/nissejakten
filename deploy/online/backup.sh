#!/bin/sh
# Sikkerhetskopi av prod: database (konsistent kopi med sqlite .backup) og kalendere.
# Beholder 14 dager. Kjøres hver natt av nissejakten-backup.timer.
set -e
cd "$(dirname "$0")"
DEST=backup/$(date +%Y%m%d-%H%M%S)
mkdir -p "$DEST"
if [ -f prod/julekalender.db ]; then
  sqlite3 prod/julekalender.db ".backup '$DEST/julekalender.db'"
fi
tar czf "$DEST/kalendere.tar.gz" -C prod kalendere 2>/dev/null || true
find backup -mindepth 1 -maxdepth 1 -type d -mtime +14 -exec rm -rf {} +
echo "Backup: $DEST"
