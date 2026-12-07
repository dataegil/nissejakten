#!/bin/sh
# Lager en pakke med appen (Docker-image), kalendere og installasjonsskript, for en
# server uten internett. Pakken har samme oppsett som en git clone, og mottakeren
# følger deploy/LES-MEG.md. Virker på alle maskiner med Docker: Mac, Pi, Linux.
#
#   ./deploy/pakk.sh                                   med eksempelkalenderen
#   ./deploy/pakk.sh data/kalendere/familien           med én kalender
#   ./deploy/pakk.sh data/kalendere/a data/kalendere/b med flere kalendere
#   ./deploy/pakk.sh --amd64 ...     for vanlige PC-er og servere (Intel/AMD)
#   ./deploy/pakk.sh --arm64 ...     for Raspberry Pi og Mac med Apple-brikke
#   ./deploy/pakk.sh --navn kontoret ...   navn på pakken (standard: første kalender)
#
# Uten --amd64/--arm64 lages pakken for samme type maskin som du kjører på.
# En kalendermappe har kalender.yaml, oppgaver.yaml og bilder/. Mappenavnet blir id-en.
# Databaser pakkes IKKE med – serveren starter med tom poengliste.
# Resultat:   dist/nissejakten-<navn>-<amd64|arm64>.tar.gz
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)     # hovedmappa i repoet

# Hvilken type maskin kjører vi på? Det blir standard.
case "$(uname -m)" in
  x86_64|amd64) ARCH=amd64 ;;
  *) ARCH=arm64 ;;
esac
NAVN=
while [ $# -gt 0 ]; do
  case "$1" in
    --arm64) ARCH=arm64 ;;
    --amd64) ARCH=amd64 ;;
    --navn) shift; NAVN=$1 ;;
    -h|--help) sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) echo "Ukjent valg: $1  (se ./deploy/pakk.sh --help)"; exit 1 ;;
    *) break ;;                              # resten er kalendermapper
  esac
  shift
done
[ $# -gt 0 ] || set -- "$ROOT/eksempel"

docker info >/dev/null 2>&1 || { echo "Får ikke kontakt med Docker. Kjører Docker (Docker Desktop på Mac)?"; exit 1; }
for C in "$@"; do
  [ -f "$C/kalender.yaml" ] && [ -f "$C/oppgaver.yaml" ] || {
    echo "$C/ er ikke en kalendermappe (mangler kalender.yaml eller oppgaver.yaml)."; exit 1; }
  basename "$C" | grep -Eq '^[a-z0-9][a-z0-9-]{0,39}$' || {
    echo "Mappenavnet $(basename "$C") er ugyldig (bruk a–z, 0–9 og bindestrek)."; exit 1; }
done
NAVN=${NAVN:-$(basename "$1")}
PKG="$ROOT/dist/nissejakten-$NAVN-$ARCH.tar.gz"
BUILD="$ROOT/dist/.bygg"
OUT="$BUILD/nissejakten"
rm -rf "$BUILD"
mkdir -p "$OUT/pakke-kalendere"

# Eget navn på imaget, så appen som kanskje kjører på denne maskinen (nissejakten:lokal)
# ikke blir byttet ut. install.sh gir det navnet nissejakten:lokal på serveren.
IMAGE=nissejakten:pakke
VERSION=$(git -C "$ROOT" describe --tags --always --dirty 2>/dev/null || echo dev)
echo "==> Bygger appen $VERSION for $ARCH ..."
if ! docker buildx build --quiet --platform "linux/$ARCH" --build-arg VERSION="$VERSION" \
     -t "$IMAGE" --load "$ROOT" >/dev/null; then
  echo "Klarte ikke å bygge. Bygger du for en annen type maskin enn denne, må Docker kunne"
  echo "etterligne den (Docker Desktop på Mac kan det). Prøv uten --amd64/--arm64."
  exit 1
fi

for C in "$@"; do
  ID=$(basename "$C")
  echo "==> Sjekker kalenderen $ID ..."
  docker run --rm --platform "linux/$ARCH" -v "$(cd "$C" && pwd):/sjekk/$ID:ro" -e CALENDARS_DIR=/sjekk \
    --entrypoint python "$IMAGE" -c '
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
' "$ID" || { echo "Rett feilene over og kjør pakk.sh på nytt."; exit 1; }
  mkdir -p "$OUT/pakke-kalendere/$ID/bilder"
  cp "$C/kalender.yaml" "$C/oppgaver.yaml" "$OUT/pakke-kalendere/$ID/"
  cp -R "$C/bilder/." "$OUT/pakke-kalendere/$ID/bilder/" 2>/dev/null || true
done

echo "==> Lagrer pakken ..."
docker save "$IMAGE" | gzip > "$OUT/nissejakten-image.tar.gz"
docker rmi "$IMAGE" >/dev/null 2>&1 || true
mkdir -p "$OUT/deploy"
cp "$ROOT/docker-compose.yml" "$ROOT/.env.example" "$OUT/"
cp "$ROOT/deploy/install.sh" "$ROOT/deploy/backup.sh" "$ROOT/deploy/LES-MEG.md" "$OUT/deploy/"
chmod +x "$OUT"/deploy/*.sh

cat > "$OUT/PAKKE-INFO.txt" <<INFO
Versjon:    $VERSION
Maskintype: $ARCH
Pakket:     $(date '+%Y-%m-%d %H:%M')
Kalendere: $(for C in "$@"; do printf ' %s' "$(basename "$C")"; done)
INFO

tar czf "$PKG" -C "$BUILD" nissejakten
rm -rf "$BUILD"

echo
echo "Ferdig: dist/$(basename "$PKG") ($(du -h "$PKG" | awk '{print $1}'))"
echo "Kopier fila til serveren og kjør:"
echo "    tar xzf $(basename "$PKG") && cd nissejakten && sudo ./deploy/install.sh"
