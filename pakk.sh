#!/bin/sh
# Lager en pakke med appen (Docker-image), kalendere og installasjonsskript, for en
# server uten internett (Ubuntu/Debian). Pakken har samme oppsett som en git clone,
# og mottakeren følger deploy/LES-MEG.md.
#
#   ./pakk.sh                                  med eksempelkalenderen
#   ./pakk.sh data/kalendere/ow-oppgaver       med én kalender
#   ./pakk.sh data/kalendere/a data/kalendere/b   med flere kalendere
#   ./pakk.sh --arm64 ...                      for Raspberry Pi / ARM (standard: amd64)
#   ./pakk.sh --navn kontoret ...              navn på pakken (standard: første kalender)
#
# En kalendermappe har kalender.yaml, oppgaver.yaml og bilder/. Mappenavnet blir id-en.
# Databaser pakkes IKKE med – serveren starter med tom poengliste.
# Resultat:   dist/nissejakten-<navn>[-arm64].tar.gz
set -e
cd "$(dirname "$0")"

PLATFORM=linux/amd64
NAVN=
CALS=
while [ $# -gt 0 ]; do
  case "$1" in
    --arm64) PLATFORM=linux/arm64 ;;
    --amd64) PLATFORM=linux/amd64 ;;
    --navn) shift; NAVN=$1 ;;
    -h|--help) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) echo "Ukjent valg: $1  (se ./pakk.sh --help)"; exit 1 ;;
    *) CALS="$CALS ${1%/}" ;;
  esac
  shift
done
[ -n "$CALS" ] || CALS=eksempel

docker info >/dev/null 2>&1 || { echo "Docker kjører ikke. Start Docker Desktop og prøv igjen."; exit 1; }
for C in $CALS; do
  [ -f "$C/kalender.yaml" ] && [ -f "$C/oppgaver.yaml" ] || {
    echo "$C/ er ikke en kalendermappe (mangler kalender.yaml eller oppgaver.yaml)."; exit 1; }
  echo "$(basename "$C")" | grep -Eq '^[a-z0-9][a-z0-9-]{0,39}$' || {
    echo "Mappenavnet $(basename "$C") er ugyldig (bruk a–z, 0–9 og bindestrek)."; exit 1; }
done
FIRST=$(echo $CALS | awk '{print $1}')
NAVN=${NAVN:-$(basename "$FIRST")}
[ "$PLATFORM" = linux/arm64 ] && SUFFIX=-arm64 || SUFFIX=
PKG="dist/nissejakten-$NAVN$SUFFIX.tar.gz"
BUILD=dist/.bygg
OUT=$BUILD/nissejakten
rm -rf "$BUILD"
mkdir -p "$OUT/pakke-kalendere"

VERSION=$(git describe --tags --always --dirty 2>/dev/null || echo dev)
echo "==> Bygger Docker-image $VERSION for $PLATFORM ..."
docker buildx build --quiet --platform "$PLATFORM" --build-arg VERSION="$VERSION" \
  -t nissejakten:lokal --load . >/dev/null

for C in $CALS; do
  ID=$(basename "$C")
  echo "==> Sjekker kalenderen $ID ..."
  docker run --rm --platform "$PLATFORM" -v "$(cd "$C" && pwd):/sjekk/$ID:ro" -e CALENDARS_DIR=/sjekk \
    --entrypoint python nissejakten:lokal -c '
import os, sys
from app.calendars import CalendarStore
cal = CalendarStore("/sjekk").get(sys.argv[1])
errors = list(cal.errors) + cal.tasks.errors()
tasks = cal.tasks.all()
for t in tasks.values():
    for img in t["images"]:
        if not os.path.isfile(os.path.join(cal.images_dir, img)):
            errors.append("luke %d: finner ikke bildet bilder/%s" % (t["day"], img))
missing = [d for d in range(1, 25) if d not in tasks]
print("    «%s»: %d oppgaver, kode: %s, " % (cal.title, len(tasks), cal.code_display or "(ingen)")
      + ("mangler luke %s" % missing if missing else "alle 24 luker har oppgave"))
for e in errors:
    print("    FEIL:", e)
sys.exit(1 if errors else 0)
' "$ID" || { echo "Rett feilene over og kjør ./pakk.sh på nytt."; exit 1; }
  mkdir -p "$OUT/pakke-kalendere/$ID/bilder"
  cp "$C/kalender.yaml" "$C/oppgaver.yaml" "$OUT/pakke-kalendere/$ID/"
  cp -R "$C/bilder/." "$OUT/pakke-kalendere/$ID/bilder/" 2>/dev/null || true
done

echo "==> Lagrer image ..."
docker save nissejakten:lokal | gzip > "$OUT/nissejakten-image.tar.gz"
mkdir -p "$OUT/deploy"
cp docker-compose.yml .env.example "$OUT/"
cp deploy/install.sh deploy/backup.sh deploy/LES-MEG.md "$OUT/deploy/"
chmod +x "$OUT"/deploy/*.sh

cat > "$OUT/PAKKE-INFO.txt" <<INFO
Versjon:    $VERSION
Plattform:  $PLATFORM
Pakket:     $(date '+%Y-%m-%d %H:%M')
Kalendere: $(for C in $CALS; do printf ' %s' "$(basename "$C")"; done)
INFO

tar czf "$PKG" -C "$BUILD" nissejakten
rm -rf "$BUILD"

echo
echo "Ferdig: $PKG ($(du -h "$PKG" | awk '{print $1}'))"
echo "Kopier fila til serveren og kjør:"
echo "    tar xzf $(basename "$PKG") && cd nissejakten && sudo ./deploy/install.sh"
