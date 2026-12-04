import hashlib
import secrets
import sqlite3
import time

from flask import g

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    calendar_id TEXT NOT NULL,
    name        TEXT NOT NULL,
    name_key    TEXT NOT NULL,
    code        TEXT NOT NULL UNIQUE,
    verified    INTEGER NOT NULL DEFAULT 0,
    created_ip  TEXT,
    last_ip     TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (calendar_id, name_key)
);
CREATE TABLE IF NOT EXISTS sessions (
    token_hash  TEXT PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS sessions_user ON sessions (user_id);
CREATE TABLE IF NOT EXISTS guesses (
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    day         INTEGER NOT NULL,
    lat         REAL NOT NULL,
    lng         REAL NOT NULL,
    distance_km REAL NOT NULL,
    score       INTEGER NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, day)
);
CREATE TABLE IF NOT EXISTS attempts (
    key         TEXT NOT NULL,
    at          REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS attempts_key ON attempts (key, at);
"""

# Uten tegn som er lette å forveksle (0/O, 1/I/L)
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def new_code():
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(5))


def hash_token(token):
    # Databasen lagrer bare hash av innloggingen, så en lekket database gir ingen sesjoner
    return hashlib.sha256(token.encode()).hexdigest()


def connect():
    conn = sqlite3.connect(config.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = connect()
    conn.execute("PRAGMA journal_mode = WAL")
    columns = {r["name"] for r in conn.execute("PRAGMA table_info(users)")}
    if columns and "calendar_id" not in columns:
        conn.close()
        raise RuntimeError(
            f"{config.DB_PATH} er fra en gammel versjon av Nissejakten (én kalender). "
            "Flytt den bort, så lages en ny database ved oppstart.")
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


def get_db():
    if "db" not in g:
        g.db = connect()
    return g.db


def create_session(user_id):
    token = secrets.token_urlsafe(24)
    conn = get_db()
    conn.execute("INSERT INTO sessions (token_hash, user_id) VALUES (?, ?)", (hash_token(token), user_id))
    conn.commit()
    return token


def rate_limited(key, limit, window):
    """True hvis `key` har `limit` forsøk eller flere de siste `window` sekundene."""
    count = get_db().execute(
        "SELECT COUNT(*) FROM attempts WHERE key = ? AND at > ?", (key, time.time() - window)
    ).fetchone()[0]
    return count >= limit


def record_attempt(key):
    conn = get_db()
    now = time.time()
    conn.execute("INSERT INTO attempts (key, at) VALUES (?, ?)", (key, now))
    conn.execute("DELETE FROM attempts WHERE at < ?", (now - 86400,))
    conn.commit()


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()
