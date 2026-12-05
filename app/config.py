"""Konfigurasjon fra miljøvariabler (se .env.example).

Innstillinger per kalender (tittel, kode, kart, klokkeslett) står i kalender.yaml i
hver kalendermappe. Verdiene her er standardverdier som brukes når kalenderen ikke
setter noe selv.
"""
import os


def _env(name, default=None):
    value = os.environ.get(name)
    return default if value is None or value.strip() == "" else value.strip()


def _bool(name, default="false"):
    return _env(name, default).lower() in ("1", "true", "ja", "yes", "on")


def _float_list(value):
    return [float(x) for x in value.split(",")]


# Datamappa: julekalender.db + kalendere/<id>/{kalender.yaml, oppgaver.yaml, bilder/}
DATA_DIR = os.path.abspath(_env("DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "data")))
DB_PATH = os.path.abspath(_env("DB_PATH", os.path.join(DATA_DIR, "julekalender.db")))
CALENDARS_DIR = os.path.abspath(_env("CALENDARS_DIR", os.path.join(DATA_DIR, "kalendere")))

# Tid og kalender
TIMEZONE = _env("TIMEZONE", "Europe/Oslo")
UNLOCK_HOUR = int(_env("UNLOCK_HOUR", "0"))          # klokkeslett lukene åpner
CALENDAR_YEAR = _env("CALENDAR_YEAR")                  # tom = inneværende sesong
FAKE_DATE = _env("FAKE_DATE")                          # f.eks. 2026-12-24T09:00 for testing
NUM_DAYS = 24

# Poeng
MAX_POINTS = 1000
DEFAULT_SCALE_KM = float(_env("DEFAULT_SCALE_KM", "400"))
DEFAULT_PERFECT_KM = float(_env("DEFAULT_PERFECT_KM", "5"))

# Kart (standard for kalendere som ikke setter noe selv)
MAP_LABELS = _bool("MAP_LABELS")                       # standard: uten stedsnavn
PIXEL_SCALE = int(_env("PIXEL_SCALE", "2"))            # retrokartet: 1 = skarpt, 2/4 = pikselert
OSM_PIXEL_SCALE = int(_env("OSM_PIXEL_SCALE", "1"))    # osm-kartet: 1 = skarpt (palett gir likevel 8-bit-farger)
MAP_CENTER = _float_list(_env("MAP_CENTER", "35,10"))
MAP_ZOOM = int(_env("MAP_ZOOM", "2"))
MAP_MIN_ZOOM = int(_env("MAP_MIN_ZOOM", "2"))
MAP_MAX_ZOOM = int(_env("MAP_MAX_ZOOM", "10"))                # retrokartet går ikke lenger enn 10
OSM_MAX_ZOOM = int(_env("OSM_MAX_ZOOM", "16"))
MAP_MODE = (_env("MAP_MODE", "retro") or "retro").lower()  # retro | osm
MAP_QUANTIZE = _bool("MAP_QUANTIZE", "true")            # osm: bare palettfarger (8-bit)
# Vektorfliser i OpenMapTiles-skjema til osm-kartet: TileJSON-URL eller …/{z}/{x}/{y}.pbf.
# Tom = osm-kartet er av, og alle kalendere bruker retrokartet.
OPENFREEMAP_URL = "https://tiles.openfreemap.org/planet"
TILE_URL = os.environ.get("TILE_URL", OPENFREEMAP_URL).strip()
# Egen kartstil uten ny bygging: DATA_DIR/kartstil/nissestil.json brukes hvis den finnes
STYLE_OVERRIDE_DIR = os.path.join(DATA_DIR, "kartstil")

# Admin
ADMIN_TOKEN = _env("ADMIN_TOKEN")                      # passord til /admin (tom = admin av)
# Kun for test/demo: nye spillere godkjennes automatisk
AUTO_VERIFY = _bool("AUTO_VERIFY")

# Drift bak proxy / på internett
# TRUST_PROXY=cloudflare: klient-IP hentes fra CF-Connecting-IP (Cloudflare Tunnel).
# Sett den BARE når appen ikke kan nås utenom proxyen, ellers kan IP-en forfalskes.
TRUST_PROXY = (_env("TRUST_PROXY", "") or "").lower()
# HTTPS foran appen: Secure-cookies og HSTS
SECURE_COOKIES = _bool("SECURE_COOKIES")
