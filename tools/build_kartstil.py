#!/usr/bin/env python3
"""Lager filene osm-kartstilen trenger (nissestil.json skrives for hånd):

    static/kartstil/sprite.png + sprite.json   pikselmønstrene (snø, juletrær, bølger, by)
    static/kartstil/snobelte.json              snøbeltet mot polene, med hakkete kant

Hver piksel her blir én «stor» kartpiksel (serveren setter pixelRatio = 1/pixel_scale).
Mønstrene er gjennomsiktige der de ikke tegner, så de legges oppå en fyllfarge.
Fargene er fra paletten i static/kartstil/nissestil.json (metadata."nisse:palette").

    python3 tools/build_kartstil.py
"""
import json
import os
import random
import sys

from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT_DIR = os.path.join(ROOT, "static", "kartstil")

C = {
    ".": None,
    "s": "#fff4e8",   # snø
    "w": "#3a5ba8",   # bølge
    "u": "#ffa300",   # by
    "t": "#0b6b3a",   # juletre (mørk grønn)
    "T": "#8a1020",   # stamme
    "y": "#ffd23f",   # stjerne
}

# Mønstrene tegnes som tekst: én bokstav per piksel (se C over)
PATTERNS = {
    # Snøen tones inn mot polene med klassisk ordnet rastrering (Bayer)
    "snow-25": [
        "s...",
        "....",
        "..s.",
        "....",
    ],
    "snow-50": [
        "s.s.",
        ".s.s",
        "s.s.",
        ".s.s",
    ],
    "snow-75": [
        ".s.s",
        "ssss",
        ".s.s",
        "ssss",
    ],
    "urban": [
        "u.u.",
        "....",
        ".u.u",
        "....",
    ],
    "trees": [
        "................",
        "...y............",
        "...t............",
        "..ttt...........",
        ".ttttt..........",
        "..ttt...........",
        ".ttttt..........",
        "ttttttt.........",
        "...T............",
        "................",
        "...........t....",
        "..........ttt...",
        ".........ttttt..",
        "........ttttttt.",
        "...........T....",
        "................",
    ],
    "waves": [
        "................",
        "................",
        "..ww............",
        ".w..w..w........",
        "......w.........",
        "................",
        "................",
        "................",
        "................",
        "................",
        "..........ww....",
        ".........w..w..w",
        "..............w.",
        "................",
        "................",
        "................",
    ],
}


# Snøbeltet: (fra, til) breddegrad og tetthet. Kantene får tilfeldige hakk.
SNOW_BANDS = [
    (58, 60, 25), (60, 62, 50), (62, 64, 75), (64, 85.06, 100),
    (-56, -54, 25), (-58, -56, 50), (-60, -58, 75), (-85.06, -60, 100),
]
EDGE_STEP = 1.0     # grader mellom hvert hakk
EDGE_JITTER = 0.6   # hvor mye kanten hopper opp/ned (grader)


def jagged(lat, rnd):
    """Kant langs breddegraden lat, i trapper (pikselaktig), fra vest til øst."""
    pts, lng = [], -180.0
    while lng < 180:
        y = lat + rnd.choice([-1, 0, 0, 1]) * EDGE_JITTER if abs(lat) < 85 else lat
        nxt = min(180.0, lng + EDGE_STEP * rnd.choice([1, 2, 3]))
        pts += [[lng, round(y, 3)], [nxt, round(y, 3)]]
        lng = nxt
    return pts


def snow_belt():
    rnd = random.Random(2412)   # fast frø: samme kant hver gang
    edges = {}
    def edge(lat):
        if lat not in edges:
            edges[lat] = jagged(lat, rnd)
        return edges[lat]
    feats = []
    for a, b, d in SNOW_BANDS:
        lo, hi = min(a, b), max(a, b)
        ring = edge(lo) + list(reversed(edge(hi)))
        ring.append(ring[0])
        feats.append({"type": "Feature", "properties": {"d": d},
                      "geometry": {"type": "Polygon", "coordinates": [ring]}})
    return {"type": "FeatureCollection", "features": feats}


def hex_rgba(h):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255)


def main():
    # Sjekk at fargene finnes i paletten til stilen
    with open(os.path.join(OUT_DIR, "nissestil.json"), encoding="utf-8") as fh:
        palette = {c.lower() for c in json.load(fh)["metadata"]["nisse:palette"]}
    missing = {v for v in C.values() if v and v.lower() not in palette}
    if missing:
        sys.exit(f"Fargene {sorted(missing)} mangler i nisse:palette i nissestil.json")

    gap = 1
    width = sum(len(rows[0]) + gap for rows in PATTERNS.values())
    height = max(len(rows) for rows in PATTERNS.values())
    sheet = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    index, x = {}, 0
    for name, rows in PATTERNS.items():
        w, h = len(rows[0]), len(rows)
        assert all(len(r) == w for r in rows), f"{name}: ulike radlengder"
        for yy, row in enumerate(rows):
            for xx, ch in enumerate(row):
                if C[ch]:
                    sheet.putpixel((x + xx, yy), hex_rgba(C[ch]))
        index[name] = {"x": x, "y": 0, "width": w, "height": h, "pixelRatio": 1}
        x += w + gap
    sheet.save(os.path.join(OUT_DIR, "sprite.png"), optimize=True)
    with open(os.path.join(OUT_DIR, "sprite.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, indent=1)
        fh.write("\n")
    print(f"Skrev sprite.png ({width}x{height}) og sprite.json med {len(index)} mønstre")
    with open(os.path.join(OUT_DIR, "snobelte.json"), "w", encoding="utf-8") as fh:
        json.dump(snow_belt(), fh, separators=(",", ":"))
        fh.write("\n")
    print("Skrev snobelte.json")


if __name__ == "__main__":
    main()
