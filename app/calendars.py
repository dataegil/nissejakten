"""Kalendere: hver mappe i kalendere/ med en kalender.yaml er én kalender.

    kalendere/<id>/kalender.yaml   tittel, kalenderkode, kart og tid (se eksempel/kalender.yaml)
    kalendere/<id>/oppgaver.yaml   oppgavene
    kalendere/<id>/bilder/         bilder til oppgavene

Mappenavnet er kalenderens id (a–z, 0–9 og bindestrek). Nye mapper og endringer i
kalender.yaml oppdages automatisk, uten omstart.
"""
import hmac
import logging
import os
import re
import threading
import time

import yaml

from . import config
from .game import TaskStore

log = logging.getLogger(__name__)

ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
CALENDAR_FILE = "kalender.yaml"
TASKS_FILE = "oppgaver.yaml"
IMAGES_DIR = "bilder"
SCAN_INTERVAL = 2.0  # sekunder mellom hver sjekk av mappa


def normalize_code(value):
    """Kalenderkoder sammenlignes uten mellomrom/bindestrek og uten forskjell på store/små bokstaver."""
    return re.sub(r"[\s\-]", "", str(value or "")).upper()


class Calendar:
    def __init__(self, cal_id, path):
        self.id = cal_id
        self.path = path
        self.images_dir = os.path.join(path, IMAGES_DIR)
        self.tasks = TaskStore(os.path.join(path, TASKS_FILE))
        self._mtime = None
        self.errors = []
        self._apply({})

    # ---------------------------------------------------------- innstillinger

    def reload_if_changed(self):
        file = os.path.join(self.path, CALENDAR_FILE)
        try:
            mtime = os.path.getmtime(file)
        except OSError:
            return
        if mtime == self._mtime:
            return
        self._mtime = mtime
        try:
            with open(file, encoding="utf-8") as fh:
                raw = yaml.safe_load(fh) or {}
            if not isinstance(raw, dict):
                raise ValueError("fila må bestå av felter på formen «nøkkel: verdi»")
            self._apply(raw)
        except (yaml.YAMLError, ValueError, TypeError) as exc:
            # Behold forrige gyldige innstillinger hvis fila er ødelagt
            self.errors = [f"kalender.yaml: {exc}"]
            log.error("Kalender %s: %s", self.id, exc)

    def _apply(self, raw):
        errors = []
        m = raw.get("map") or {}
        if not isinstance(m, dict):
            errors.append("map må bestå av felter på formen «nøkkel: verdi»")
            m = {}

        def num(value, default, cast=int, lo=None, hi=None, field=""):
            if value is None or value == "":
                return default
            try:
                v = cast(value)
            except (TypeError, ValueError):
                errors.append(f"{field} må være et tall")
                return default
            if (lo is not None and v < lo) or (hi is not None and v > hi):
                errors.append(f"{field} må være {lo}–{hi}")
                return default
            return v

        center = m.get("center")
        if center is not None:
            try:
                center = [float(center[0]), float(center[1])]
            except (TypeError, ValueError, IndexError, KeyError):
                errors.append("map.center må være [lat, lng]")
                center = None

        self.title = str(raw.get("title") or self.id).strip()
        self.code_display = str(raw.get("code") or "").strip()   # slik admin skrev den
        self.code = normalize_code(self.code_display)
        self.active = raw.get("active", True) is not False
        self.unlock_hour = num(raw.get("unlock_hour"), None, int, 0, 23, "unlock_hour")
        self.year = num(raw.get("year"), None, int, 2000, 2100, "year")
        labels = m.get("labels")
        self.map = {
            "mode": str(m.get("mode") or "retro"),
            "labels": config.MAP_LABELS if labels is None else bool(labels),
            "pixel_scale": num(m.get("pixel_scale"), config.PIXEL_SCALE, int, 1, 8, "map.pixel_scale"),
            "center": center or config.MAP_CENTER,
            "zoom": num(m.get("zoom"), config.MAP_ZOOM, int, 0, 20, "map.zoom"),
            "min_zoom": num(m.get("min_zoom"), config.MAP_MIN_ZOOM, int, 0, 20, "map.min_zoom"),
            "max_zoom": num(m.get("max_zoom"), config.MAP_MAX_ZOOM, int, 0, 20, "map.max_zoom"),
        }
        if self.map["mode"] != "retro":
            errors.append(f"map.mode «{self.map['mode']}» finnes ikke ennå (bruk retro)")
            self.map["mode"] = "retro"
        self.errors = [f"kalender.yaml: {e}" for e in errors]

    # ---------------------------------------------------------- utdata

    def public(self):
        """Det spillerne får vite om kalenderen sin."""
        return {"id": self.id, "title": self.title, "map": self.map}


class CalendarStore:
    """Finner kalendermappene og holder dem oppdatert."""

    def __init__(self, root):
        self.root = root
        self._calendars = {}
        self._errors = []
        self._scanned = 0.0
        self._lock = threading.Lock()

    def _scan(self):
        if time.monotonic() - self._scanned < SCAN_INTERVAL:
            return
        with self._lock:
            if time.monotonic() - self._scanned < SCAN_INTERVAL:
                return
            found, errors = {}, []
            try:
                names = sorted(os.listdir(self.root))
            except OSError:
                names = []
                errors.append(f"Finner ikke kalendermappa {self.root}")
            for name in names:
                path = os.path.join(self.root, name)
                if not os.path.isfile(os.path.join(path, CALENDAR_FILE)):
                    continue
                if not ID_RE.match(name):
                    errors.append(f"Mappenavnet «{name}» er ugyldig (bruk a–z, 0–9 og bindestrek)")
                    continue
                cal = self._calendars.get(name) or Calendar(name, path)
                cal.reload_if_changed()
                found[name] = cal
            # Samme kalenderkode i to kalendere gjør det umulig å vite hvor spilleren hører hjemme
            seen = {}
            for cal in found.values():
                if cal.code and cal.code in seen:
                    errors.append(f"Kalenderne «{seen[cal.code]}» og «{cal.id}» har samme kode")
                seen.setdefault(cal.code, cal.id)
            if len([c for c in found.values() if c.active and not c.code]) > 1:
                errors.append("Flere aktive kalendere uten kode: alle unntatt én må ha en kalenderkode")
            for err in errors:
                if err not in self._errors:
                    log.warning(err)
            self._calendars, self._errors = found, errors
            self._scanned = time.monotonic()

    def all(self):
        self._scan()
        return self._calendars

    def get(self, cal_id):
        cal = self.all().get(cal_id)
        if cal is not None:
            cal.reload_if_changed()
        return cal

    def errors(self):
        self._scan()
        return list(self._errors)

    def by_code(self, code):
        """Aktiv kalender med denne kalenderkoden, eller None."""
        code = normalize_code(code)
        if not code:
            return None
        match = None
        for cal in self.all().values():
            cal.reload_if_changed()
            # Sammenlign mot alle, i konstant tid per kode
            if cal.code and hmac.compare_digest(cal.code.encode(), code.encode()) and cal.active:
                match = match or cal
        return match

    def open_calendar(self):
        """Kalenderen man kan bli med i uten kode: bare hvis nøyaktig én aktiv kalender mangler kode."""
        open_cals = [c for c in self.all().values() if c.active and not c.code]
        return open_cals[0] if len(open_cals) == 1 else None
