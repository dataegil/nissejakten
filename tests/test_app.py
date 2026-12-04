import sqlite3

import pytest

from conftest import make_calendar, register, verify_all


def auth(token):
    return {"X-Token": token}


def test_register_requires_valid_calendar_code(make_app, two_calendars):
    c = make_app().test_client()
    assert c.get("/api/config").json["needs_code"] is True
    assert register(c, "Ola", "").status_code == 400
    assert register(c, "Ola", "FEIL").status_code == 403
    r = register(c, "Ola", "alfa 111")  # store/små bokstaver og mellomrom spiller ingen rolle
    assert r.status_code == 200
    me = c.get("/api/me", headers=auth(r.json["token"])).json
    assert me["calendar"]["id"] == "alfa"
    assert me["verified"] is False


def test_wrong_calendar_code_is_rate_limited(make_app, two_calendars):
    c = make_app().test_client()
    for _ in range(10):
        assert register(c, "Ola", "FEIL").status_code == 403
    assert register(c, "Ola", "FEIL").status_code == 429
    assert register(c, "Ola", "ALFA-111").status_code == 429


def test_unverified_player_cannot_play(make_app, two_calendars):
    c = make_app().test_client()
    token = register(c, "Ola", "ALFA-111").json["token"]
    assert c.get("/api/calendar", headers=auth(token)).status_code == 403
    assert c.get("/api/leaderboard", headers=auth(token)).status_code == 403


def test_calendars_are_isolated(make_app, two_calendars):
    c = make_app().test_client()
    ta = register(c, "Ola", "ALFA-111").json["token"]
    tb = register(c, "Kari", "BRAVO-222").json["token"]
    # Samme navn er lov i en annen kalender, men ikke i samme
    assert register(c, "ola", "BRAVO-222").status_code == 200
    assert register(c, "OLA", "ALFA-111").status_code == 409
    verify_all(two_calendars)

    day = c.get("/api/day/1", headers=auth(ta)).json
    assert day["task"]["title"] == "Luke en alfa"
    assert c.get("/api/day/1", headers=auth(tb)).json["task"]["title"] == "Luke en bravo"

    g = c.post("/api/day/1/guess", headers=auth(ta), json={"lat": 59.91, "lng": 10.75})
    assert g.status_code == 200 and g.json["result"]["score"] == 1000
    assert [p["name"] for p in g.json["top"]] == ["Ola"]

    board_a = c.get("/api/leaderboard", headers=auth(ta)).json["players"]
    board_b = c.get("/api/leaderboard", headers=auth(tb)).json["players"]
    assert {p["name"] for p in board_a} == {"Ola"}
    assert {p["name"] for p in board_b} == {"Kari", "ola"}
    assert all(p["score"] == 0 for p in board_b)


def test_leaderboard_requires_login(make_app, two_calendars):
    c = make_app().test_client()
    assert c.get("/api/leaderboard").status_code == 401


def test_images_per_calendar_and_unlock(make_app, two_calendars):
    c = make_app().test_client()
    assert c.get("/bilder/alfa/alfa.png").status_code == 200
    assert c.get("/bilder/alfa/bravo.png").status_code == 404       # bildet hører til en annen kalender
    assert c.get("/bilder/alfa/../bravo/bravo.png").status_code == 404
    assert c.get("/bilder/finnesikke/alfa.png").status_code == 404


def test_images_hidden_before_unlock(make_app, two_calendars):
    c = make_app({"FAKE_DATE": "2026-11-30T12:00"}).test_client()
    assert c.get("/bilder/alfa/alfa.png").status_code == 404


def test_login_with_personal_code(make_app, two_calendars):
    c = make_app().test_client()
    token = register(c, "Ola", "ALFA-111").json["token"]
    code = c.get("/api/me", headers=auth(token)).json["code"]
    assert c.post("/api/login", json={"name": "Ola", "code": "XXXXX"}).status_code == 403
    assert c.post("/api/login", json={"name": "Kari", "code": code}).status_code == 403
    r = c.post("/api/login", json={"name": "ola", "code": code.lower()})
    assert r.status_code == 200 and r.json["token"] != token
    # Begge innloggingene virker (to nettlesere)
    assert c.get("/api/me", headers=auth(token)).status_code == 200
    assert c.get("/api/me", headers=auth(r.json["token"])).status_code == 200
    c.post("/api/logout", headers=auth(token))
    assert c.get("/api/me", headers=auth(token)).status_code == 401


def test_tokens_are_not_stored_in_plain_text(make_app, two_calendars):
    c = make_app().test_client()
    token = register(c, "Ola", "ALFA-111").json["token"]
    conn = sqlite3.connect(two_calendars / "julekalender.db")
    dump = "\n".join(conn.iterdump())
    assert token not in dump


def test_open_calendar_without_code(make_app, tmp_path):
    make_calendar(tmp_path, "kontoret", "")
    c = make_app().test_client()
    assert c.get("/api/config").json["needs_code"] is False
    r = register(c, "Ola", "")
    assert r.status_code == 200
    assert c.get("/api/me", headers=auth(r.json["token"])).json["calendar"]["id"] == "kontoret"


def test_two_open_calendars_require_code(make_app, tmp_path):
    make_calendar(tmp_path, "a", "")
    make_calendar(tmp_path, "b", "")
    app = make_app()
    c = app.test_client()
    assert c.get("/api/config").json["needs_code"] is True
    assert register(c, "Ola", "").status_code == 400


def test_inactive_calendar(make_app, tmp_path):
    make_calendar(tmp_path, "alfa", "ALFA-111")
    path = make_calendar(tmp_path, "stengt", "STENGT-1", active="false")
    c = make_app().test_client()
    assert register(c, "Ola", "STENGT-1").status_code == 403
    assert path.exists()


def test_per_calendar_unlock_hour(make_app, tmp_path):
    make_calendar(tmp_path, "tidlig", "T-1")
    make_calendar(tmp_path, "sen", "S-1", unlock_hour=18)
    c = make_app({"FAKE_DATE": "2026-12-01T12:00"}).test_client()
    t1 = register(c, "Ola", "T-1").json["token"]
    t2 = register(c, "Kari", "S-1").json["token"]
    verify_all(tmp_path)
    assert c.get("/api/me", headers=auth(t1)).json["calendar"]["unlocked"] == 1
    assert c.get("/api/me", headers=auth(t2)).json["calendar"]["unlocked"] == 0


@pytest.mark.parametrize("trust,expected", [("cloudflare", "203.0.113.9"), ("", "127.0.0.1")])
def test_client_ip_from_cloudflare_only_when_trusted(make_app, two_calendars, trust, expected):
    c = make_app({"TRUST_PROXY": trust}).test_client()
    register(c, "Ola", "ALFA-111", headers={"CF-Connecting-IP": "203.0.113.9"})
    conn = sqlite3.connect(two_calendars / "julekalender.db")
    assert conn.execute("SELECT created_ip FROM users").fetchone()[0] == expected


def test_admin_overview_and_actions(make_app, two_calendars):
    c = make_app().test_client()
    register(c, "Ola", "ALFA-111")
    assert c.get("/api/admin/overview").status_code == 403
    assert c.post("/admin/login", data={"password": "feil"}).status_code == 403
    assert c.post("/admin/login", data={"password": "admintest"}).status_code == 303
    d = c.get("/api/admin/overview?calendar=alfa").json
    assert [x["id"] for x in d["calendars"]] == ["alfa", "bravo"]
    assert d["calendars"][0]["pending"] == 1
    assert d["calendar"]["code"] == "ALFA-111"
    uid = d["calendar"]["users"][0]["id"]
    assert c.post("/api/admin/verify", json={"id": uid, "verified": True}).json["updated"] == 1
    # Skjema-POST (ikke JSON) avvises: CSRF-vern
    assert c.post("/api/admin/verify", data={"id": uid}).status_code == 400
    assert c.post("/api/admin/delete-user", json={"id": uid}).json["deleted"] == 1


def test_duplicate_calendar_codes_reported(make_app, tmp_path):
    make_calendar(tmp_path, "a", "SAMME")
    make_calendar(tmp_path, "b", "samme")
    c = make_app().test_client()
    c.post("/admin/login", data={"password": "admintest"})
    assert any("samme kode" in e for e in c.get("/api/admin/overview").json["errors"])


def test_old_database_is_refused(make_app, tmp_path):
    conn = sqlite3.connect(tmp_path / "julekalender.db")
    conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, name_key TEXT UNIQUE)")
    conn.commit()
    conn.close()
    with pytest.raises(RuntimeError, match="gammel versjon"):
        make_app()


def test_security_headers(make_app, two_calendars):
    c = make_app({"SECURE_COOKIES": "true"}).test_client()
    r = c.get("/")
    assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
    assert r.headers["Strict-Transport-Security"].startswith("max-age=")
    login = c.post("/admin/login", data={"password": "admintest"})
    assert "Secure" in login.headers["Set-Cookie"]
    assert c.get("/healthz").json["ok"] is True
