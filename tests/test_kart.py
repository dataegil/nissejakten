"""osm-kartet: kartstil, fliskilde, CSP og at stilen henger sammen med sprite og palett."""
import json
import os
import re

from conftest import make_calendar, register, verify_all

ROOT = os.path.join(os.path.dirname(__file__), "..")
KARTSTIL = os.path.join(ROOT, "static", "kartstil")
OFM = "https://tiles.openfreemap.org/planet"


def osm_app(make_app, tmp_path, tile_url=OFM, **map_extra):
    m = ", ".join(["mode: osm"] + [f"{k}: {v}" for k, v in map_extra.items()])
    make_calendar(tmp_path, "nord", "NORD-1", map="{" + m + "}")
    make_calendar(tmp_path, "retro", "RETRO-1")
    return make_app({"TILE_URL": tile_url})


def test_style_uses_tilejson_url(make_app, tmp_path):
    c = osm_app(make_app, tmp_path).test_client()
    r = c.get("/kartstil/nord/style.json")
    assert r.status_code == 200
    src = r.json["sources"]["openmaptiles"]
    assert src["url"] == OFM and "tiles" not in src
    assert "OpenFreeMap" in src["attribution"] and "OpenStreetMap" in src["attribution"]
    assert r.json["sprite"] == "/kartstil/sprite"


def test_style_uses_xyz_url_and_own_tileserver(make_app, tmp_path):
    url = "http://kart.lan:8081/data/v3/{z}/{x}/{y}.pbf"
    c = osm_app(make_app, tmp_path, tile_url=url).test_client()
    src = c.get("/kartstil/nord/style.json").json["sources"]["openmaptiles"]
    assert src["tiles"] == [url] and "url" not in src
    assert "OpenFreeMap" not in src["attribution"]
    csp = c.get("/").headers["Content-Security-Policy"]
    assert "connect-src 'self' http://kart.lan:8081;" in csp


def test_calendar_tiles_override_and_csp(make_app, tmp_path):
    c = osm_app(make_app, tmp_path, tiles='"https://egen.example/v3.json"').test_client()
    assert c.get("/kartstil/nord/style.json").json["sources"]["openmaptiles"]["url"] == "https://egen.example/v3.json"
    csp = c.get("/").headers["Content-Security-Policy"]
    assert "https://egen.example" in csp
    assert "worker-src 'self' blob:" in csp


def test_retro_calendar_has_no_style(make_app, tmp_path):
    c = osm_app(make_app, tmp_path).test_client()
    assert c.get("/kartstil/retro/style.json").status_code == 404
    assert c.get("/kartstil/finnesikke/style.json").status_code == 404
    # Standardkilden (kartlab) er bare for admin
    assert c.get("/kartstil/_/style.json").status_code == 404


def test_labels_false_removes_symbol_layers(make_app, tmp_path):
    override = tmp_path / "kartstil"
    override.mkdir()
    style = json.load(open(os.path.join(KARTSTIL, "nissestil.json"), encoding="utf-8"))
    style["layers"].append({"id": "navn", "type": "symbol", "source": "openmaptiles",
                            "source-layer": "place", "layout": {"text-field": "{name}"}})
    (override / "nissestil.json").write_text(json.dumps(style), encoding="utf-8")
    make_calendar(tmp_path, "navn", "NAVN-1", map="{mode: osm, labels: true}")
    c = osm_app(make_app, tmp_path).test_client()
    ids = [l["id"] for l in c.get("/kartstil/nord/style.json").json["layers"]]
    assert "navn" not in ids and "land" in ids          # overstyringen i DATA_DIR brukes
    ids = [l["id"] for l in c.get("/kartstil/navn/style.json").json["layers"]]
    assert "navn" in ids


def test_osm_without_tile_source_falls_back_to_retro(make_app, tmp_path):
    c = osm_app(make_app, tmp_path, tile_url="").test_client()
    c.post("/admin/login", data={"password": "admintest"})
    d = c.get("/api/admin/overview?calendar=nord").json
    assert d["calendar"]["map"]["mode"] == "retro"
    assert any("fliskilde" in e for e in d["calendar"]["errors"])
    assert "connect-src 'self';" in c.get("/").headers["Content-Security-Policy"]


def test_invalid_tiles_url_is_reported(make_app, tmp_path):
    c = osm_app(make_app, tmp_path, tiles='"javascript:alert(1)"').test_client()
    c.post("/admin/login", data={"password": "admintest"})
    errors = c.get("/api/admin/overview?calendar=nord").json["calendar"]["errors"]
    assert any("map.tiles" in e for e in errors)
    assert "javascript" not in c.get("/").headers["Content-Security-Policy"]


def test_osm_calendar_map_settings_reach_player(make_app, tmp_path):
    c = osm_app(make_app, tmp_path).test_client()
    token = register(c, "Rudolf", "NORD-1").json["token"]
    verify_all(tmp_path)
    m = c.get("/api/me", headers={"X-Token": token}).json["calendar"]["map"]
    assert m["mode"] == "osm" and m["style_url"] == "/kartstil/nord/style.json"
    assert m["pixel_scale"] == 1 and m["quantize"] is True


def test_sprite_scaled_to_pixel_size(make_app, tmp_path):
    c = osm_app(make_app, tmp_path).test_client()
    d = c.get("/kartstil/sprite-p3.json").json
    assert d["trees"]["pixelRatio"] == 1 / 3
    assert c.get("/kartstil/sprite-p3.png").status_code == 200
    assert c.get("/kartstil/sprite-p9.json").status_code == 404
    assert c.get("/kartstil/snobelte.json").status_code == 200


def test_kartlab_requires_admin(make_app, tmp_path):
    c = osm_app(make_app, tmp_path).test_client()
    assert c.get("/admin/kartlab").status_code == 303
    assert c.get("/admin/kartlab.js").status_code == 404
    c.post("/admin/login", data={"password": "admintest"})
    assert c.get("/admin/kartlab").status_code == 200
    d = c.get("/api/admin/kartlab").json
    assert d["standard"] is True and {x["id"] for x in d["calendars"]} == {"nord", "retro"}
    assert c.get("/kartstil/_/style.json?labels=1").status_code == 200


# ---------------------------------------------------------------- stilen i repoet

def load(name):
    with open(os.path.join(KARTSTIL, name), encoding="utf-8") as fh:
        return json.load(fh)


def test_style_colors_are_in_palette():
    style = load("nissestil.json")
    palette = {c.lower() for c in style["metadata"]["nisse:palette"]}
    colors = {c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}\b", json.dumps(style["layers"]))}
    assert colors <= palette, f"farger utenfor paletten: {colors - palette}"


def test_style_patterns_exist_in_sprite():
    style, sprite = load("nissestil.json"), load("sprite.json")
    used = set(re.findall(r'"fill-pattern": "([^"]+)"', json.dumps(style["layers"])))
    assert used and used <= set(sprite), f"mangler i sprite.json: {used - set(sprite)}"
