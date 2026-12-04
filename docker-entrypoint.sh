#!/bin/sh
set -e
if [ ! -w "$DATA_DIR" ]; then
  echo "FEIL: $DATA_DIR er ikke skrivbar for uid $(id -u). Kjør: sudo chown -R 1000:1000 <datamappa>"
  exit 1
fi
mkdir -p "$DATA_DIR/kalendere"
# Ingen kalendere? Legg inn eksempelkalenderen så det er noe å se på.
if [ -z "$(ls -A "$DATA_DIR/kalendere" 2>/dev/null)" ]; then
  echo "Ingen kalendere i $DATA_DIR/kalendere – kopierer inn eksempelkalenderen."
  cp -R /app/eksempel "$DATA_DIR/kalendere/eksempel"
fi
exec "$@"
