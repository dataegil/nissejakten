import hashlib
import hmac
import logging
import math
import os
import re
import sqlite3
from urllib.parse import urlsplit

from flask import Flask, abort, jsonify, make_response, redirect, request, send_from_directory

from . import config, db, game, kartstil
from .calendars import CalendarStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

STATIC_DIR = os.path.join(os.path.dirname(__file__), "..", "static")
ADMIN_DIR = os.path.join(os.path.dirname(__file__), "admin")
MAPDATA_DIR = os.path.join(STATIC_DIR, "mapdata")
NAME_RE = re.compile(r"^[A-Za-z0-9ÆØÅæøåÄÖÜäöüÉé _.\-]{2,16}$")
TOO_MANY = "FOR MANGE FORSØK! VENT LITT."
ADMIN_COOKIE = "nisse_admin"
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
}
CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
       "connect-src 'self'{tiles}; worker-src 'self' blob:; "
       "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")

log = logging.getLogger(__name__)


def create_app():
    os.makedirs(os.path.dirname(os.path.abspath(config.DB_PATH)), exist_ok=True)
    os.makedirs(config.CALENDARS_DIR, exist_ok=True)
    db.init_db()
    calendars = CalendarStore(config.CALENDARS_DIR)
    found = calendars.all()
    log.info("Kalendere i %s: %s", config.CALENDARS_DIR, ", ".join(found) or "(ingen)")
    if config.FAKE_DATE:
        log.warning("FAKE_DATE=%s er satt – kun for testing!", config.FAKE_DATE)
    if config.AUTO_VERIFY:
        log.warning("AUTO_VERIFY er på – nye spillere godkjennes automatisk. Kun for testing!")
    if not admin_enabled():
        log.warning("Admin er av: sett ADMIN_TOKEN i .env.")
    if config.TRUST_PROXY not in ("", "cloudflare"):
        log.warning("Ukjent TRUST_PROXY=%s – bruker tilkoblingens IP.", config.TRUST_PROXY)

    app = Flask(__name__, static_folder=None)
    app.json.ensure_ascii = False
    app.teardown_appcontext(db.close_db)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024

    # ------------------------------------------------------------ hjelpere

    def error(status, message):
        return jsonify({"error": message}), status

    def fail(status, message):
        abort(make_response(jsonify({"error": message}), status))

    def client_ip():
        if config.TRUST_PROXY == "cloudflare":
            ip = request.headers.get("CF-Connecting-IP", "").strip()
            if ip:
                return ip[:64]
        return request.remote_addr or "?"

    def limit(key, max_attempts, window):
        """Avbryter med 429 hvis `key` har brukt opp forsøkene sine."""
        if db.rate_limited(key, max_attempts, window):
            fail(429, TOO_MANY)

    def clean_name(value):
        return re.sub(r"\s+", " ", str(value or "")).strip()

    def current_user(verified=True):
        """Innlogget spiller og kalenderen hen hører til. Avbryter hvis ingen."""
        token = request.headers.get("X-Token", "")
        user = None
        if token:
            user = db.get_db().execute(
                """SELECT u.id, u.calendar_id, u.name, u.verified, u.code, u.last_ip
                   FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?""",
                (db.hash_token(token),),
            ).fetchone()
        if user is None:
            fail(401, "UKJENT SPILLER. START PÅ NYTT!")
        cal = calendars.get(user["calendar_id"])
        if cal is None or not cal.active:
            fail(403, "KALENDEREN ER STENGT.")
        ip = client_ip()
        if user["last_ip"] != ip:
            conn = db.get_db()
            conn.execute("UPDATE users SET last_ip = ? WHERE id = ?", (ip, user["id"]))
            conn.commit()
        if verified and not user["verified"]:
            fail(403, "KONTOEN DIN ER IKKE GODKJENT ENNÅ!")
        return user, cal

    def done_days(user_id):
        rows = db.get_db().execute(
            "SELECT day, score FROM guesses WHERE user_id = ?", (user_id,)
        ).fetchall()
        return {r["day"]: r["score"] for r in rows}

    def is_admin():
        given = request.cookies.get(ADMIN_COOKIE, "")
        return admin_enabled() and hmac.compare_digest(given.encode(), admin_session().encode())

    def require_admin():
        if not admin_enabled():
            fail(404, "Admin er ikke aktivert (sett ADMIN_TOKEN).")
        if not is_admin():
            fail(403, "Ikke logget inn som admin.")
        # Skjemaer fra andre sider kan ikke sende JSON, så dette stopper CSRF
        if request.method == "POST" and not request.is_json:
            fail(400, "Forventet JSON.")

    def csp():
        # Kartflisene hentes direkte fra fliskildene (OpenFreeMap / egen tileserver)
        origins = set(calendars.tile_origins())
        if config.TILE_URL:
            origins.add(origin_of(config.TILE_URL))
        return CSP.format(tiles="".join(f" {o}" for o in sorted(origins) if o))

    def calendar_info(cal):
        year = game.season_year(cal)
        return cal.public() | {
            "year": year,
            "unlocked": game.unlocked_count(cal),
            "first_unlock": game.unlock_time(1, cal, year).isoformat(),
            "num_days": config.NUM_DAYS,
            "max_points": config.MAX_POINTS,
        }

    def result_payload(task, guess):
        return {
            "guess": {"lat": guess["lat"], "lng": guess["lng"]},
            "answer": task["answer"],
            "answer_name": task["answer_name"],
            "distance_km": round(guess["distance_km"], 2),
            "score": guess["score"],
            "max_score": config.MAX_POINTS,
            "reveal": task["reveal"],
        }

    def day_top(cal, day, limit=5):
        rows = db.get_db().execute(
            """SELECT u.name, g.score, g.distance_km FROM guesses g
               JOIN users u ON u.id = g.user_id
               WHERE g.day = ? AND u.calendar_id = ? AND u.verified = 1
               ORDER BY g.score DESC, g.distance_km ASC, g.created_at ASC LIMIT ?""",
            (day, cal.id, limit),
        ).fetchall()
        return [dict(r) | {"distance_km": round(r["distance_km"], 1)} for r in rows]

    @app.after_request
    def security_headers(resp):
        for name, value in SECURITY_HEADERS.items():
            resp.headers.setdefault(name, value)
        resp.headers.setdefault("Content-Security-Policy", csp())
        if config.SECURE_COOKIES:
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        if request.path.startswith("/api/"):
            resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    # ------------------------------------------------------------ sider

    @app.get("/")
    def index():
        return send_from_directory(STATIC_DIR, "index.html")

    @app.get("/healthz")
    def healthz():
        db.get_db().execute("SELECT 1").fetchone()
        return jsonify({"ok": True, "calendars": len(calendars.all()),
                        "version": os.environ.get("NISSEJAKTEN_VERSION", "dev")})

    @app.get("/admin")
    def admin_page():
        if not is_admin():
            return admin_login_page()
        resp = send_from_directory(ADMIN_DIR, "admin.html")
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/admin/admin.js")
    def admin_script():
        if not is_admin():
            abort(404)
        return send_from_directory(ADMIN_DIR, "admin.js")

    @app.post("/admin/login")
    def admin_login():
        if not admin_enabled():
            return admin_login_page()
        key = f"admin:{client_ip()}"
        if db.rate_limited(key, 5, 900):
            return admin_login_page("For mange feil passord. Vent 15 minutter.", 429)
        given = request.form.get("password", "")
        if not hmac.compare_digest(given.encode(), config.ADMIN_TOKEN.encode()):
            db.record_attempt(key)
            log.warning("Feil admin-passord fra %s", client_ip())
            return admin_login_page("Feil passord.", 403)
        log.info("Admin logget inn fra %s", client_ip())
        resp = redirect("/admin", 303)
        resp.set_cookie(ADMIN_COOKIE, admin_session(), max_age=30 * 86400,
                        httponly=True, samesite="Strict", secure=config.SECURE_COOKIES)
        return resp

    @app.post("/admin/logout")
    def admin_logout():
        resp = redirect("/admin", 303)
        resp.delete_cookie(ADMIN_COOKIE, httponly=True, samesite="Strict", secure=config.SECURE_COOKIES)
        return resp

    @app.get("/static/<path:path>")
    def static_files(path):
        return send_from_directory(STATIC_DIR, path)

    @app.get("/mapdata/<path:path>")
    def map_data(path):
        # Kartdataene ligger ferdig gzip-komprimert
        resp = send_from_directory(MAPDATA_DIR, path + ".gz", mimetype="application/json")
        resp.headers["Content-Encoding"] = "gzip"
        resp.headers["Cache-Control"] = "public, max-age=86400"
        return resp

    @app.get("/kartstil/<cal_id>/style.json")
    def map_style(cal_id):
        # «_» = standardkilden (TILE_URL), bare for kartlab i admin
        if cal_id == "_":
            if not is_admin() or not config.TILE_URL:
                abort(404)
            tile_url, labels = config.TILE_URL, request.args.get("labels") == "1"
        else:
            cal = calendars.get(cal_id)
            if cal is None or cal.map["mode"] != "osm":
                abort(404)
            tile_url, labels = cal.tile_url, cal.map["labels"]
        try:
            style = kartstil.render_style(tile_url, labels)
        except (OSError, ValueError) as exc:
            log.error("Kartstilen kan ikke leses: %s", exc)
            fail(500, "Kartstilen kan ikke leses.")
        resp = jsonify(style)
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    @app.get("/kartstil/sprite-p<int:scale>.json")
    @app.get("/kartstil/sprite-p<int:scale>@2x.json")
    def map_sprite_json(scale):
        if not 1 <= scale <= 8:
            abort(404)
        try:
            resp = jsonify(kartstil.sprite_json(scale))
        except (OSError, ValueError):
            abort(404)
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    @app.get("/kartstil/sprite-p<int:scale>.png")
    @app.get("/kartstil/sprite-p<int:scale>@2x.png")
    def map_sprite_png(scale):
        try:
            resp = send_from_directory(kartstil.sprite_png_dir(), "sprite.png")
        except FileNotFoundError:
            abort(404)
        resp.headers["Cache-Control"] = "no-cache"
        return resp

    @app.get("/kartstil/<path:path>")
    def map_style_files(path):
        # Sprites og glyfer: fra DATA_DIR/kartstil/ hvis de finnes der, ellers de innebygde
        for d in kartstil.style_dirs():
            if os.path.isfile(os.path.join(d, path)):
                resp = send_from_directory(d, path)
                resp.headers["Cache-Control"] = "public, max-age=3600"
                return resp
        abort(404)

    @app.get("/admin/kartlab")
    def kartlab_page():
        if not is_admin():
            return redirect("/admin", 303)
        resp = send_from_directory(ADMIN_DIR, "kartlab.html")
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/admin/kartlab.js")
    def kartlab_script():
        if not is_admin():
            abort(404)
        return send_from_directory(ADMIN_DIR, "kartlab.js")

    @app.get("/bilder/<cal_id>/<path:path>")
    def images(cal_id, path):
        # Bare bilder til luker som er åpnet etter dato, så ingen kan kikke på morgendagens
        cal = calendars.get(cal_id)
        if cal is None:
            abort(404)
        if not is_admin():
            unlocked = game.unlocked_count(cal)
            visible = cal.active and any(
                path in t["images"] for d, t in cal.tasks.all().items() if d <= unlocked)
            if not visible:
                abort(404)
        resp = send_from_directory(cal.images_dir, path)
        resp.headers["Cache-Control"] = "private, max-age=3600"
        return resp

    # ------------------------------------------------------------ API

    @app.get("/api/config")
    def api_config():
        cfg = {
            "now": game.now().isoformat(),
            "needs_code": calendars.open_calendar() is None,
        }
        if config.FAKE_DATE:
            cfg["fake"] = True
        return jsonify(cfg)

    @app.post("/api/register")
    def api_register():
        ip = client_ip()
        limit(f"register:{ip}", 20, 3600)
        limit(f"calcode:{ip}", 10, 900)
        body = request.get_json(silent=True) or {}
        name = clean_name(body.get("name"))
        if not NAME_RE.match(name):
            return error(400, "NAVN: 2–16 TEGN, A–Å, 0–9, _ . -")
        given = str(body.get("calendar_code") or "")
        cal = calendars.by_code(given) if given.strip() else calendars.open_calendar()
        if cal is None:
            db.record_attempt(f"calcode:{ip}")
            if given.strip():
                log.warning("Feil kalenderkode fra %s", ip)
                return error(403, "UKJENT KALENDERKODE!")
            return error(400, "SKRIV INN KALENDERKODEN DU HAR FÅTT.")
        db.record_attempt(f"register:{ip}")
        conn = db.get_db()
        for _ in range(10):
            code = db.new_code()
            try:
                cur = conn.execute(
                    """INSERT INTO users (calendar_id, name, name_key, code, verified, created_ip, last_ip)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (cal.id, name, name.casefold(), code, int(config.AUTO_VERIFY), ip, ip),
                )
                conn.commit()
                break
            except sqlite3.IntegrityError:
                conn.rollback()
                taken = conn.execute(
                    "SELECT 1 FROM users WHERE calendar_id = ? AND name_key = ?", (cal.id, name.casefold())
                ).fetchone()
                if taken:
                    return error(409, "NAVNET ER TATT! ER DET DEG? SKRIV INN DIN PERSONLIGE KODE.")
        else:
            return error(500, "PRØV IGJEN!")
        log.info("Ny spiller «%s» i kalender %s fra %s", name, cal.id, ip)
        return jsonify({"name": name, "token": db.create_session(cur.lastrowid)})

    @app.post("/api/login")
    def api_login():
        """Logg inn på en eksisterende konto med navn + personlig kode (f.eks. ny nettleser)."""
        body = request.get_json(silent=True) or {}
        name = clean_name(body.get("name"))
        code = re.sub(r"[\s\-]", "", str(body.get("code") or "")).upper()
        keys = (f"login:{client_ip()}", f"login-name:{name.casefold()}")
        for key in keys:
            limit(key, 10, 900)
        user = db.get_db().execute(
            "SELECT id, name, name_key, code FROM users WHERE code = ?", (code,)
        ).fetchone() if code else None
        if user is None or not hmac.compare_digest(user["name_key"].encode(), name.casefold().encode()):
            for key in keys:
                db.record_attempt(key)
            return error(403, "FEIL NAVN ELLER KODE!")
        return jsonify({"name": user["name"], "token": db.create_session(user["id"])})

    @app.post("/api/logout")
    def api_logout():
        token = request.headers.get("X-Token", "")
        if token:
            conn = db.get_db()
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (db.hash_token(token),))
            conn.commit()
        return jsonify({"ok": True})

    @app.get("/api/me")
    def api_me():
        user, cal = current_user(verified=False)
        scores = done_days(user["id"])
        return jsonify({
            "name": user["name"], "score": sum(scores.values()), "days": len(scores),
            "verified": bool(user["verified"]), "code": user["code"],
            "calendar": calendar_info(cal),
        })

    @app.get("/api/calendar")
    def api_calendar():
        user, cal = current_user()
        scores = done_days(user["id"])
        all_tasks = cal.tasks.all()
        statuses = game.day_statuses(all_tasks, scores.keys(), cal)
        year = game.season_year(cal)
        days = []
        for day in range(1, config.NUM_DAYS + 1):
            status = statuses[day]
            entry = {"day": day, "status": status, "unlocks_at": game.unlock_time(day, cal, year).isoformat()}
            if status == "done":
                entry["score"] = scores[day]
            if status in ("done", "open") and day in all_tasks:
                entry["title"] = all_tasks[day]["title"]
            days.append(entry)
        return jsonify({"days": days})

    @app.get("/api/leaderboard")
    def api_leaderboard():
        _user, cal = current_user()
        rows = db.get_db().execute(
            """SELECT u.name, COALESCE(SUM(g.score), 0) AS score, COUNT(g.day) AS days,
                      MAX(g.created_at) AS last_at
               FROM users u LEFT JOIN guesses g ON g.user_id = u.id
               WHERE u.verified = 1 AND u.calendar_id = ?
               GROUP BY u.id
               ORDER BY score DESC, days DESC, last_at ASC, u.created_at ASC""",
            (cal.id,),
        ).fetchall()
        board, rank, prev = [], 0, None
        for i, r in enumerate(rows):
            if r["score"] != prev:
                rank, prev = i + 1, r["score"]
            board.append({"rank": rank, "name": r["name"], "score": r["score"], "days": r["days"]})
        return jsonify({"players": board})

    @app.get("/api/day/<int:day>")
    def api_day(day):
        user, cal = current_user()
        all_tasks = cal.tasks.all()
        task = all_tasks.get(day)
        scores = done_days(user["id"])
        status = game.day_statuses(all_tasks, scores.keys(), cal).get(day)
        if status not in ("open", "done") or task is None:
            messages = {
                "locked": "LUKA ER LÅST!",
                "waiting": "TA FORRIGE LUKE FØRST!",
                "soon": "NISSEN GJEMMER SEG ... KOM TILBAKE SNART!",
            }
            return error(403, messages.get(status, "FANT IKKE LUKA!"))
        payload = {"task": game.public_task(task), "status": status}
        if status == "done":
            guess = db.get_db().execute(
                "SELECT * FROM guesses WHERE user_id = ? AND day = ?", (user["id"], day)
            ).fetchone()
            payload["result"] = result_payload(task, guess)
            payload["top"] = day_top(cal, day)
        return jsonify(payload)

    @app.post("/api/day/<int:day>/guess")
    def api_guess(day):
        limit(f"guess:{client_ip()}", 30, 60)
        db.record_attempt(f"guess:{client_ip()}")
        user, cal = current_user()
        all_tasks = cal.tasks.all()
        task = all_tasks.get(day)
        scores = done_days(user["id"])
        status = game.day_statuses(all_tasks, scores.keys(), cal).get(day)
        if status == "done":
            return error(409, "ALLEREDE GJETTET!")
        if status != "open" or task is None:
            return error(403, "LUKA ER LÅST!")

        body = request.get_json(silent=True) or {}
        try:
            lat, lng = float(body["lat"]), float(body["lng"])
            if not (math.isfinite(lat) and math.isfinite(lng)) or not -90 <= lat <= 90:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            return error(400, "UGYLDIG POSISJON!")
        lng = ((lng + 180) % 360) - 180

        distance = game.haversine_km(lat, lng, task["answer"]["lat"], task["answer"]["lng"])
        score = game.score_for(distance, task)
        conn = db.get_db()
        try:
            conn.execute(
                "INSERT INTO guesses (user_id, day, lat, lng, distance_km, score) VALUES (?, ?, ?, ?, ?, ?)",
                (user["id"], day, lat, lng, distance, score),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            return error(409, "ALLEREDE GJETTET!")
        guess = {"lat": lat, "lng": lng, "distance_km": distance, "score": score}
        return jsonify({"result": result_payload(task, guess), "top": day_top(cal, day)})

    # ------------------------------------------------------------ admin

    @app.get("/api/admin/kartlab")
    def api_admin_kartlab():
        require_admin()
        cals = [{"id": c.id, "title": c.title, "map": c.map} for c in calendars.all().values()]
        return jsonify({
            "standard": bool(config.TILE_URL),
            "openfreemap": config.TILE_URL.startswith(config.OPENFREEMAP_URL),
            "defaults": {"osm_pixel_scale": config.OSM_PIXEL_SCALE, "quantize": config.MAP_QUANTIZE},
            "calendars": cals,
        })

    @app.get("/api/admin/overview")
    def api_admin_overview():
        require_admin()
        conn = db.get_db()
        all_cals = calendars.all()
        counts = {r["calendar_id"]: (r["n"], r["pending"]) for r in conn.execute(
            """SELECT calendar_id, COUNT(*) AS n, SUM(verified = 0) AS pending
               FROM users GROUP BY calendar_id""")}
        cal_list = [{
            "id": c.id, "title": c.title, "code": c.code_display, "active": c.active,
            "users": counts.get(c.id, (0, 0))[0], "pending": counts.get(c.id, (0, 0))[1],
            "unlocked": game.unlocked_count(c),
        } for c in all_cals.values()]
        # Kontoer i kalendere som ikke finnes lenger (mappa slettet eller omdøpt)
        orphans = sorted(set(counts) - set(all_cals))

        selected = request.args.get("calendar") or next(iter(all_cals), None)
        cal = all_cals.get(selected)
        result = {
            "now": game.now().isoformat(),
            "calendars": cal_list,
            "orphans": orphans,
            "errors": calendars.errors(),
            "calendar": None,
        }
        if cal is None:
            return jsonify(result)

        users = conn.execute(
            """SELECT id, name, created_at, verified, code, created_ip, last_ip
               FROM users WHERE calendar_id = ? ORDER BY verified, name_key""",
            (cal.id,),
        ).fetchall()
        guesses = conn.execute(
            """SELECT g.user_id, g.day, g.score, g.distance_km FROM guesses g
               JOIN users u ON u.id = g.user_id WHERE u.calendar_id = ?""",
            (cal.id,),
        ).fetchall()
        per_user = {}
        for g in guesses:
            per_user.setdefault(g["user_id"], {})[g["day"]] = {
                "score": g["score"], "distance_km": round(g["distance_km"], 1)}
        all_tasks = cal.tasks.all()
        result["calendar"] = calendar_info(cal) | {
            "code": cal.code_display,
            "active": cal.active,
            "unlock_hour": game.unlock_hour(cal),
            "errors": cal.errors + cal.tasks.errors(),
            "tasks": [all_tasks[d] for d in sorted(all_tasks)],
            "users": [{"id": u["id"], "name": u["name"], "created_at": u["created_at"],
                       "verified": bool(u["verified"]), "code": u["code"],
                       "created_ip": u["created_ip"], "last_ip": u["last_ip"],
                       "days": per_user.get(u["id"], {})} for u in users],
        }
        return jsonify(result)

    def body_int(body, field):
        try:
            return int(body.get(field))
        except (TypeError, ValueError):
            fail(400, f"Mangler {field}.")

    @app.post("/api/admin/verify")
    def api_admin_verify():
        require_admin()
        body = request.get_json(silent=True) or {}
        conn = db.get_db()
        cur = conn.execute(
            "UPDATE users SET verified = ? WHERE id = ?",
            (int(bool(body.get("verified", True))), body_int(body, "id")),
        )
        conn.commit()
        return jsonify({"updated": cur.rowcount})

    @app.post("/api/admin/delete-user")
    def api_admin_delete_user():
        require_admin()
        body = request.get_json(silent=True) or {}
        conn = db.get_db()
        cur = conn.execute("DELETE FROM users WHERE id = ?", (body_int(body, "id"),))
        conn.commit()
        return jsonify({"deleted": cur.rowcount})

    @app.post("/api/admin/reset-guess")
    def api_admin_reset_guess():
        require_admin()
        body = request.get_json(silent=True) or {}
        conn = db.get_db()
        cur = conn.execute(
            "DELETE FROM guesses WHERE user_id = ? AND day = ?",
            (body_int(body, "id"), body_int(body, "day")),
        )
        conn.commit()
        return jsonify({"deleted": cur.rowcount})

    return app


def origin_of(url):
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}" if p.scheme in ("http", "https") and p.netloc else None


def admin_enabled():
    return bool(config.ADMIN_TOKEN)


def admin_session():
    # Utledet av passordet: alle workers er enige, og bytter du ADMIN_TOKEN logges alle ut
    return hmac.new(config.ADMIN_TOKEN.encode(), b"nissejakten-admin", hashlib.sha256).hexdigest()


def admin_login_page(message="", status=200):
    if not admin_enabled():
        message, status = "Admin er av. Sett et eget ADMIN_TOKEN i .env og start på nytt.", 404
    html = f"""<!doctype html>
<html lang="no"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Nissejakten admin</title>
<link rel="stylesheet" href="/static/css/style.css"></head>
<body><div class="crt" aria-hidden="true"></div>
<section class="login">
  <h1 class="title">ADMIN</h1>
  <form class="panel" method="post" action="/admin/login">
    <label for="password">PASSORD</label>
    <input id="password" name="password" type="password" required autofocus style="text-transform:none">
    <button class="btn big" type="submit">LOGG INN ►</button>
    <p class="error">{message}</p>
  </form>
</section></body></html>"""
    resp = make_response(html, status)
    resp.headers["Cache-Control"] = "no-store"
    return resp
