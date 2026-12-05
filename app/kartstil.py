"""Kartstilen til osm-kartet (MapLibre style.json mot OpenMapTiles-skjemaet).

Den innebygde stilen ligger i static/kartstil/. Ligger det en nissestil.json (og
gjerne sprite.* og glyphs/) i DATA_DIR/kartstil/, brukes den i stedet, uten ny bygging.

Serveren setter inn fliskilden (TILE_URL eller map.tiles) og fjerner symbol-lag
(stedsnavn) når kalenderen har labels: false. Den innebygde stilen har ingen
symbol-lag: med labels: true legger nettleseren retrokartets pikselnavn oppå.

Stilen er skrevet i «store piksler»: linjebredder og mønstre er i kartpiksler, og
nettleseren ganger opp med kalenderens pixel_scale.
"""
import copy
import json
import os
import threading

from . import config

BUILTIN_DIR = os.path.join(os.path.dirname(__file__), "..", "static", "kartstil")
STYLE_FILE = "nissestil.json"
SOURCE = "openmaptiles"
OSM_ATTRIBUTION = ('<a href="https://www.openstreetmap.org/copyright" target="_blank" '
                   'rel="noopener">© OpenStreetMap-bidragsytere</a>')
OFM_ATTRIBUTION = '<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a>'

_cache = {}
_lock = threading.Lock()


def style_dirs():
    """Mappene det letes i, i prioritert rekkefølge."""
    return [config.STYLE_OVERRIDE_DIR, BUILTIN_DIR]


def style_path():
    for d in style_dirs():
        p = os.path.join(d, STYLE_FILE)
        if os.path.isfile(p):
            return p
    raise FileNotFoundError(STYLE_FILE)


def load_style():
    """Stilen fra fil, lest på nytt når fila endres."""
    path = style_path()
    mtime = os.path.getmtime(path)
    with _lock:
        hit = _cache.get(path)
        if hit and hit[0] == mtime:
            return hit[1]
    with open(path, encoding="utf-8") as fh:
        style = json.load(fh)
    if not isinstance(style, dict) or SOURCE not in (style.get("sources") or {}):
        raise ValueError(f"{STYLE_FILE} må ha kilden «{SOURCE}» (OpenMapTiles-skjema)")
    with _lock:
        _cache[path] = (mtime, style)
    return style


def render_style(tile_url, labels):
    """Stilen klar for nettleseren: fliskilde, attribusjon og ev. uten stedsnavn."""
    style = copy.deepcopy(load_style())
    src = style["sources"][SOURCE]
    src.pop("url", None)
    src.pop("tiles", None)
    if "{z}" in tile_url:
        src["tiles"] = [tile_url]
        src.setdefault("maxzoom", 14)
    else:
        src["url"] = tile_url                    # TileJSON
    attribution = [OSM_ATTRIBUTION]
    if tile_url.startswith(config.OPENFREEMAP_URL):
        attribution.insert(0, OFM_ATTRIBUTION)
    src["attribution"] = " ".join(attribution)
    # Relativ sti: nettleseren gjør den om til full adresse og velger pikselstørrelse
    style["sprite"] = "/kartstil/sprite"
    if not labels:
        style["layers"] = [l for l in style["layers"] if l.get("type") != "symbol"]
    return style


def sprite_json(scale):
    """sprite.json der hver piksel i spriten blir én kartpiksel ved pixel_scale = scale."""
    for d in style_dirs():
        p = os.path.join(d, "sprite.json")
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as fh:
                sprites = json.load(fh)
            return {k: dict(v, pixelRatio=1 / scale) for k, v in sprites.items()}
    raise FileNotFoundError("sprite.json")


def sprite_png_dir():
    for d in style_dirs():
        if os.path.isfile(os.path.join(d, "sprite.png")):
            return d
    raise FileNotFoundError("sprite.png")
