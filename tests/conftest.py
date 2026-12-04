import importlib
import os
import sqlite3
import textwrap

import pytest

TASKS = textwrap.dedent("""
    - day: 1
      title: "Luke en {cal}"
      text: "Hvor?"
      images: [{cal}.png]
      answer: {{ lat: 59.91, lng: 10.75 }}
    - day: 2
      title: "Luke to {cal}"
      answer: {{ lat: 60.39, lng: 5.32 }}
""")


def make_calendar(root, cal_id, code, **extra):
    path = root / "kalendere" / cal_id
    (path / "bilder").mkdir(parents=True)
    lines = [f'title: "Kalender {cal_id}"', f'code: "{code}"']
    lines += [f"{k}: {v}" for k, v in extra.items()]
    (path / "kalender.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (path / "oppgaver.yaml").write_text(TASKS.format(cal=cal_id), encoding="utf-8")
    (path / "bilder" / f"{cal_id}.png").write_bytes(b"\x89PNG-test")
    return path


@pytest.fixture
def make_app(tmp_path, monkeypatch):
    """Lager en app med egen datamappe. Kalendere legges inn med make_calendar før kall."""
    def _make(env=None):
        base = {
            "DATA_DIR": str(tmp_path),
            "DB_PATH": "", "CALENDARS_DIR": "",
            "FAKE_DATE": "2026-12-24T12:00",
            "CALENDAR_YEAR": "2026",
            "ADMIN_TOKEN": "admintest",
            "AUTO_VERIFY": "false",
            "TRUST_PROXY": "",
            "SECURE_COOKIES": "false",
        }
        base.update(env or {})
        for k, v in base.items():
            monkeypatch.setenv(k, v)
        from app import config, main
        importlib.reload(config)
        app = main.create_app()
        app.testing = True
        return app
    return _make


@pytest.fixture
def two_calendars(tmp_path):
    make_calendar(tmp_path, "alfa", "ALFA-111")
    make_calendar(tmp_path, "bravo", "BRAVO-222")
    return tmp_path


def register(client, name, code, **kw):
    return client.post("/api/register", json={"name": name, "calendar_code": code}, **kw)


def verify_all(tmp_path):
    conn = sqlite3.connect(os.path.join(tmp_path, "julekalender.db"))
    conn.execute("UPDATE users SET verified = 1")
    conn.commit()
    conn.close()
