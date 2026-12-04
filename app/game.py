"""Spillregler: tid, oppgaver og poeng."""
import logging
import math
import os
import threading
from datetime import datetime
from zoneinfo import ZoneInfo

import yaml

from . import config

log = logging.getLogger(__name__)


# ---------------------------------------------------------------- tid

def now():
    tz = ZoneInfo(config.TIMEZONE)
    if config.FAKE_DATE:
        fake = datetime.fromisoformat(config.FAKE_DATE)
        return fake if fake.tzinfo else fake.replace(tzinfo=tz)
    return datetime.now(tz)


def season_year(cal=None, at=None):
    year = getattr(cal, "year", None) or config.CALENDAR_YEAR
    if year:
        return int(year)
    at = at or now()
    # I januar–juni hører vi fortsatt til fjorårets kalender
    return at.year - 1 if at.month < 7 else at.year


def unlock_hour(cal=None):
    hour = getattr(cal, "unlock_hour", None)
    return config.UNLOCK_HOUR if hour is None else hour


def unlock_time(day, cal=None, year=None):
    year = year or season_year(cal)
    return datetime(year, 12, day, unlock_hour(cal), tzinfo=ZoneInfo(config.TIMEZONE))


def unlocked_count(cal=None, at=None):
    """Antall luker som er åpnet etter dato (0–24)."""
    at = at or now()
    year = season_year(cal, at)
    count = 0
    for day in range(1, config.NUM_DAYS + 1):
        if at >= unlock_time(day, cal, year):
            count = day
    return count


# ---------------------------------------------------------------- poeng

def haversine_km(lat1, lng1, lat2, lng2):
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def score_for(distance_km, task):
    perfect = task["perfect_km"]
    if distance_km <= perfect:
        return config.MAX_POINTS
    return int(round(config.MAX_POINTS * math.exp(-(distance_km - perfect) / task["scale_km"])))


# ---------------------------------------------------------------- oppgaver

class TaskStore:
    """Leser oppgaver.yaml og laster på nytt automatisk når fila endres."""

    def __init__(self, path):
        self.path = path
        self._mtime = None
        self._tasks = {}
        self._errors = []
        self._lock = threading.Lock()

    def _reload_if_changed(self):
        try:
            mtime = os.path.getmtime(self.path)
        except OSError:
            self._tasks, self._errors, self._mtime = {}, [f"Finner ikke {os.path.basename(self.path)}"], None
            return
        if mtime == self._mtime:
            return
        with self._lock:
            if mtime == self._mtime:
                return
            try:
                with open(self.path, encoding="utf-8") as fh:
                    raw = yaml.safe_load(fh) or []
                tasks, errors = parse_tasks(raw)
                self._tasks, self._errors = tasks, errors
                for err in errors:
                    log.warning("%s: %s", self.path, err)
            except yaml.YAMLError as exc:
                # Behold forrige gyldige versjon hvis fila er ødelagt
                self._errors = [f"YAML-feil: {exc}"]
                log.error("Klarte ikke lese %s: %s", self.path, exc)
            self._mtime = mtime

    def all(self):
        self._reload_if_changed()
        return self._tasks

    def errors(self):
        self._reload_if_changed()
        return list(self._errors)


def parse_tasks(raw):
    if isinstance(raw, dict):
        raw = raw.get("oppgaver") or raw.get("tasks") or []
    tasks, errors = {}, []
    for i, item in enumerate(raw):
        where = f"oppgave nr. {i + 1}"
        try:
            day = int(item["day"])
            if not 1 <= day <= config.NUM_DAYS:
                raise ValueError(f"day må være 1–{config.NUM_DAYS}")
            if day in tasks:
                raise ValueError(f"luke {day} er definert to ganger")
            answer = item["answer"]
            lat, lng = float(answer["lat"]), float(answer["lng"])
            if not (-90 <= lat <= 90 and -180 <= lng <= 180):
                raise ValueError("answer.lat/lng er utenfor gyldig område")
            images = item.get("images") or []
            if isinstance(images, str):
                images = [images]
            tasks[day] = {
                "day": day,
                "title": str(item.get("title") or f"Luke {day}"),
                "type": str(item.get("type") or "oppgave"),
                "text": str(item.get("text") or "").strip(),
                "images": [str(x) for x in images],
                "answer": {"lat": lat, "lng": lng},
                "answer_name": str(item.get("answer_name") or ""),
                "reveal": str(item.get("reveal") or "").strip(),
                "scale_km": float(item.get("scale_km") or config.DEFAULT_SCALE_KM),
                "perfect_km": float(item.get("perfect_km") or config.DEFAULT_PERFECT_KM),
            }
        except (KeyError, TypeError, ValueError) as exc:
            errors.append(f"{where}: {exc}")
    return tasks, errors


def public_task(task):
    """Feltene spilleren får se før de har gjettet (ingen fasit)."""
    return {k: task[k] for k in ("day", "title", "type", "text", "images")}


def day_statuses(tasks, done_days, cal=None, at=None):
    """Status per luke for én spiller.

    done    – gjettet
    open    – neste luke spilleren kan ta
    waiting – åpnet etter dato, men en tidligere luke må tas først
    soon    – dato nådd, men oppgaven er ikke lagt inn ennå
    locked  – datoen er ikke nådd
    """
    unlocked = unlocked_count(cal, at)
    statuses = {}
    open_found = False
    for day in range(1, config.NUM_DAYS + 1):
        if day in done_days:
            statuses[day] = "done"
        elif day > unlocked:
            statuses[day] = "locked"
        elif day not in tasks:
            statuses[day] = "soon"
        elif not open_found:
            statuses[day] = "open"
            open_found = True
        else:
            statuses[day] = "waiting"
    return statuses

