"""Bygger kartdata til det innebygde retrokartet fra Natural Earth.

Trengs bare hvis du vil lage dataene på nytt. Ferdige filer ligger i static/mapdata/.

    pip install shapely
    # last ned GeoJSON-filene (ne_110m_*, ne_50m_*, ne_10m_* som brukes under) fra https://github.com/nvkelso/natural-earth-vector/tree/master/geojson
    python tools/build_map_data.py <mappe-med-natural-earth-geojson> static/mapdata

Format (komprimert JSON, gzip):
    {"lag": [[minx, miny, maxx, maxy, minzoom, [x0, y0, x1, y1, ...], [ring2...]], ...]}
Koordinater er heltall i tusendels grader. Polygoner har én eller flere ringer (evenodd),
linjer har én liste. Detaljnivå:
    lo.json.gz   zoom 0–3  (1:110m)
    mid.json.gz  zoom 4–5  (1:50m)
    hi/<x>_<y>.json.gz  zoom 6–10  (1:10m, delt i 10°-ruter)
    labels.json.gz       navn på land, hav og byer
"""
import gzip
import json
import math
import os
import sys
from collections import defaultdict

from shapely.geometry import box, mapping, shape
from shapely.geometry.base import BaseGeometry

SRC, OUT = sys.argv[1], sys.argv[2]
CHUNK = 10  # grader


def load(name):
    with open(os.path.join(SRC, f"{name}.geojson"), encoding="utf-8") as fh:
        return json.load(fh)["features"]


def parts(geom: BaseGeometry):
    """Del opp i enkle polygoner/linjer."""
    if geom.is_empty:
        return []
    t = geom.geom_type
    if t in ("Polygon", "LineString"):
        return [geom]
    if t in ("MultiPolygon", "MultiLineString", "GeometryCollection"):
        out = []
        for g in geom.geoms:
            out.extend(parts(g))
        return out
    return []


def encode(geom, zoom):
    def ring(coords):
        flat = []
        last = None
        for x, y in coords:
            p = (round(x * 1000), round(max(-85.05, min(85.05, y)) * 1000))
            if p != last:
                flat.extend(p)
                last = p
        return flat

    if geom.geom_type == "Polygon":
        rings = [ring(geom.exterior.coords)] + [ring(r.coords) for r in geom.interiors]
        rings = [r for r in rings if len(r) >= 6]
    else:
        rings = [ring(geom.coords)]
        rings = [r for r in rings if len(r) >= 4]
    if not rings:
        return None
    minx, miny, maxx, maxy = geom.bounds
    return [math.floor(minx * 1000), math.floor(miny * 1000), math.ceil(maxx * 1000),
            math.ceil(maxy * 1000), round(zoom or 0, 1), *rings]


def layer(name, tolerance, zoom_key=None, keep=None, kind=None):
    """Returner liste med (geometri, minzoom)."""
    out = []
    for f in load(name):
        p = f["properties"]
        if keep and not keep(p):
            continue
        if not f.get("geometry"):
            continue
        g = shape(f["geometry"])
        if not g.is_valid:
            g = g.buffer(0)
        g = g.simplify(tolerance, preserve_topology=True)
        if kind == "poly" and g.area < tolerance * tolerance * 4:
            continue
        z = (p.get(zoom_key) if zoom_key else 0) or 0
        for part in parts(g):
            if kind == "poly" and part.geom_type != "Polygon":
                continue
            if kind == "line" and part.geom_type != "LineString":
                continue
            out.append((part, z))
    return out


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    raw = json.dumps(data, separators=(",", ":")).encode()
    with gzip.open(path, "wb", compresslevel=9) as fh:
        fh.write(raw)
    return len(raw), os.path.getsize(path)


def encode_all(items):
    return [e for e in (encode(g, z) for g, z in items) if e]


ROAD_MAJOR = {"Major Highway", "Beltway", "Bypass"}
ROAD_MINOR = {"Secondary Highway", "Road"}

# ------------------------------------------------------------------ lo / mid
print("lo ...")
lo = {
    "land": encode_all(layer("ne_110m_land", 0.05, kind="poly")),
    "coast": encode_all(layer("ne_110m_coastline", 0.05, kind="line")),
    "border": encode_all(layer("ne_110m_admin_0_boundary_lines_land", 0.05, kind="line")),
    "lake": encode_all(layer("ne_110m_lakes", 0.05, kind="poly")),
    "glacier": encode_all(layer("ne_50m_glaciated_areas", 0.08, kind="poly")),
}
print("  ", write(f"{OUT}/lo.json.gz", lo))

print("mid ...")
mid = {
    "land": encode_all(layer("ne_50m_land", 0.02, kind="poly")),
    "coast": encode_all(layer("ne_50m_coastline", 0.02, kind="line")),
    "border": encode_all(layer("ne_50m_admin_0_boundary_lines_land", 0.02, kind="line")),
    "admin1": encode_all(layer("ne_50m_admin_1_states_provinces_lines", 0.02, "MIN_ZOOM", kind="line")),
    "lake": encode_all(layer("ne_50m_lakes", 0.02, kind="poly")),
    "river": encode_all(layer("ne_50m_rivers_lake_centerlines", 0.02, kind="line")),
    "glacier": encode_all(layer("ne_50m_glaciated_areas", 0.02, kind="poly")),
}
print("  ", write(f"{OUT}/mid.json.gz", mid))

# ------------------------------------------------------------------ hi (ruter)
print("hi ...")
T = 0.004
hi_layers = {
    "land": layer("ne_10m_land", T, kind="poly"),
    "coast": layer("ne_10m_coastline", T, kind="line"),
    "border": layer("ne_10m_admin_0_boundary_lines_land", T, kind="line"),
    "admin1": layer("ne_10m_admin_1_states_provinces_lines", T, "MIN_ZOOM",
                    keep=lambda p: (p.get("MIN_ZOOM") or 99) <= 9, kind="line"),
    "lake": layer("ne_10m_lakes", T, "min_zoom", keep=lambda p: (p.get("min_zoom") or 0) <= 9, kind="poly"),
    "river": layer("ne_10m_rivers_lake_centerlines", T, "min_zoom",
                   keep=lambda p: (p.get("min_zoom") or 0) <= 9, kind="line"),
    "glacier": layer("ne_10m_glaciated_areas", T, kind="poly"),
    "urban": layer("ne_10m_urban_areas", T, "min_zoom", keep=lambda p: (p.get("min_zoom") or 0) <= 9, kind="poly"),
    "road": layer("ne_10m_roads", T, "min_zoom",
                  keep=lambda p: p.get("type") in ROAD_MAJOR and (p.get("min_zoom") or 0) <= 9, kind="line"),
    "road2": layer("ne_10m_roads", T, "min_zoom",
                   keep=lambda p: p.get("type") in ROAD_MINOR and (p.get("min_zoom") or 0) <= 8, kind="line"),
}
chunks = defaultdict(lambda: defaultdict(list))
for lname, items in hi_layers.items():
    for geom, z in items:
        minx, miny, maxx, maxy = geom.bounds
        for cx in range(math.floor(minx / CHUNK), math.floor(maxx / CHUNK) + 1):
            for cy in range(math.floor(miny / CHUNK), math.floor(maxy / CHUNK) + 1):
                cell = box(cx * CHUNK, cy * CHUNK, (cx + 1) * CHUNK, (cy + 1) * CHUNK)
                if not geom.intersects(cell):
                    continue
                clipped = geom if cell.contains(geom) else geom.intersection(cell)
                for part in parts(clipped):
                    if (part.geom_type == "Polygon") == (geom.geom_type == "Polygon"):
                        e = encode(part, z)
                        if e:
                            chunks[(cx, cy)][lname].append(e)
total_raw = total_gz = 0
for (cx, cy), data in chunks.items():
    r, g = write(f"{OUT}/hi/{cx}_{cy}.json.gz", data)
    total_raw += r
    total_gz += g
write(f"{OUT}/hi/index.json.gz", sorted(f"{cx}_{cy}" for cx, cy in chunks))
print(f"   {len(chunks)} ruter, {total_raw} byte rå, {total_gz} byte gzip")

# ------------------------------------------------------------------ navn
print("navn ...")
SV_TO_NO = {
    "Storbritannien": "Storbritannia", "Ryssland": "Russland", "Spanien": "Spania", "Italien": "Italia",
    "Indien": "India", "Brasilien": "Brasil", "Australien": "Australia", "Egypten": "Egypt",
    "Sydafrika": "Sør-Afrika", "Nederländerna": "Nederland", "Belgien": "Belgia", "Schweiz": "Sveits",
    "Österrike": "Østerrike", "Tjeckien": "Tsjekkia", "Ungern": "Ungarn", "Rumänien": "Romania",
    "Grekland": "Hellas", "Turkiet": "Tyrkia", "Marocko": "Marokko", "Algeriet": "Algerie",
    "Tunisien": "Tunisia", "Libyen": "Libya", "Saudiarabien": "Saudi-Arabia", "Indonesien": "Indonesia",
    "Filippinerna": "Filippinene", "Sydkorea": "Sør-Korea", "Nordkorea": "Nord-Korea", "Mongoliet": "Mongolia",
    "Kazakstan": "Kasakhstan", "Mexiko": "Mexico", "Kuba": "Cuba", "Grönland": "Grønland",
    "Nya Zeeland": "New Zealand", "Etiopien": "Etiopia", "Sydsudan": "Sør-Sudan",
    "Elfenbenskusten": "Elfenbenskysten", "Slovakien": "Slovakia", "Slovenien": "Slovenia",
    "Kroatien": "Kroatia", "Serbien": "Serbia", "Bosnien och Hercegovina": "Bosnia-Hercegovina",
    "Albanien": "Albania", "Nordmakedonien": "Nord-Makedonia", "Bulgarien": "Bulgaria", "Lettland": "Latvia",
    "Vitryssland": "Hviterussland", "Moldavien": "Moldova", "Georgien": "Georgia", "Armenien": "Armenia",
    "Azerbajdzjan": "Aserbajdsjan", "Syrien": "Syria", "Jordanien": "Jordan",
    "Förenade Arabemiraten": "De forente arabiske emirater", "Kirgizistan": "Kirgisistan",
    "Tadzjikistan": "Tadsjikistan", "Uzbekistan": "Usbekistan", "Kambodja": "Kambodsja",
    "Papua Nya Guinea": "Papua Ny-Guinea", "Mauretanien": "Mauritania", "Tchad": "Tsjad",
    "Moçambique": "Mosambik", "Västsahara": "Vest-Sahara", "Ekvatorialguinea": "Ekvatorial-Guinea",
    "Centralafrikanska republiken": "Den sentralafrikanske republikk", "Färöarna": "Færøyene",
    "Kanada": "Canada", "Kongo-Kinshasa": "Kongo", "Kongo-Brazzaville": "Republikken Kongo",
    "Island": "Island", "Kamerun": "Kamerun", "Tanzania": "Tanzania", "Antarktis": "Antarktis",
    "Malaysia": "Malaysia", "Thailand": "Thailand", "Jemen": "Jemen", "Irak": "Irak",
    "Somalia": "Somalia", "Danmark": "Danmark", "Finland": "Finland", "Sverige": "Sverige",
    "Norge": "Norge", "Frankrike": "Frankrike", "Tyskland": "Tyskland", "Polen": "Polen",
    "Ukraina": "Ukraina", "Kina": "Kina", "Japan": "Japan", "USA": "USA", "Irland": "Irland",
}
CITY_NO = {
    "Copenhagen": "København", "Gothenburg": "Göteborg", "Moscow": "Moskva", "Rome": "Roma",
    "Athens": "Athen", "Prague": "Praha", "Vienna": "Wien", "Munich": "München", "Warsaw": "Warszawa",
    "Lisbon": "Lisboa", "Brussels": "Brussel", "Cologne": "Köln", "Belgrade": "Beograd",
    "Bucharest": "Bucuresti", "Kiev": "Kyiv", "Cairo": "Kairo", "Mexico City": "Mexico by",
    "Florence": "Firenze", "Venice": "Venezia", "Naples": "Napoli", "Milan": "Milano", "Turin": "Torino",
    "Geneva": "Genève", "Antwerp": "Antwerpen", "The Hague": "Haag", "Seville": "Sevilla",
    "Nuremberg": "Nürnberg", "Hanover": "Hannover",
}
SEA_NO = {
    "Atlantic Ocean": "Atlanterhavet", "North Atlantic Ocean": "Nord-Atlanteren",
    "South Atlantic Ocean": "Sør-Atlanteren", "Pacific Ocean": "Stillehavet",
    "North Pacific Ocean": "Stillehavet", "South Pacific Ocean": "Stillehavet",
    "Indian Ocean": "Indiahavet", "Arctic Ocean": "Nordishavet", "Southern Ocean": "Sørishavet",
    "North Sea": "Nordsjøen", "Norwegian Sea": "Norskehavet", "Baltic Sea": "Østersjøen",
    "Mediterranean Sea": "Middelhavet", "Barents Sea": "Barentshavet", "Black Sea": "Svartehavet",
    "Caribbean Sea": "Karibhavet", "Red Sea": "Rødehavet", "Gulf of Bothnia": "Bottenviken",
    "Gulf of Finland": "Finskebukta", "English Channel": "Den engelske kanal", "Greenland Sea": "Grønlandshavet",
    "Bay of Biscay": "Biscayabukta", "Caspian Sea": "Kaspihavet", "Adriatic Sea": "Adriaterhavet",
    "Aegean Sea": "Egeerhavet", "Arabian Sea": "Arabiahavet", "South China Sea": "Sør-Kinahavet",
    "Gulf of Mexico": "Mexicogolfen", "Persian Gulf": "Persiabukta", "Bering Sea": "Beringhavet",
    "Tasman Sea": "Tasmanhavet", "Coral Sea": "Korallhavet", "Sea of Japan": "Japanhavet",
    "Hudson Bay": "Hudsonbukta", "Irish Sea": "Irskesjøen", "Ionian Sea": "Det joniske hav",
    "Tyrrhenian Sea": "Tyrrenhavet", "East China Sea": "Øst-Kinahavet", "Sea of Okhotsk": "Okhotskhavet",
    "Labrador Sea": "Labradorhavet", "Kattegat": "Kattegat", "Skagerrak": "Skagerrak",
    "Bay of Bengal": "Bengalbukta", "White Sea": "Kvitsjøen", "Kara Sea": "Karahavet",
    "Weddell Sea": "Weddellhavet", "Ross Sea": "Rosshavet", "Baffin Bay": "Baffinbukta",
    "Beaufort Sea": "Beauforthavet", "Gulf of Alaska": "Alaskagolfen", "Davis Strait": "Davisstredet",
    "Strait of Gibraltar": "Gibraltarstredet", "Gulf of Guinea": "Guineabukta", "Gulf of Aden": "Adenbukta",
    "Philippine Sea": "Filippinhavet", "Yellow Sea": "Gulehavet", "Sea of Azov": "Azovhavet",
    "Bay of Bothnia": "Bottenviken", "Bothnian Sea": "Bottenhavet", "Celtic Sea": "Keltiske hav",
    "Laptev Sea": "Laptevhavet", "East Siberian Sea": "Øst-Sibirhavet", "Chukchi Sea": "Tsjuktsjerhavet",
}
SEA_NO = {k.casefold(): v for k, v in SEA_NO.items()}

labels = []
for f in load("ne_50m_admin_0_countries"):
    p = f["properties"]
    name = SV_TO_NO.get(p.get("NAME_SV"), None) or p.get("NAME_SV") or p["NAME"]
    if any(c in name for c in "äöÄÖ"):
        name = p.get("NAME_EN") or p["NAME"]
    labels.append([name, round(p["LABEL_X"], 2), round(p["LABEL_Y"], 2), round(p.get("MIN_LABEL") or 3, 1), "c"])
for f in load("ne_10m_geography_marine_polys"):
    p = f["properties"]
    if p.get("featurecla") not in ("ocean", "sea", "gulf", "bay", "strait", "channel", "sound", "fjord"):
        continue
    if not p.get("name") or (p.get("min_label") or 99) > 7:
        continue
    pt = shape(f["geometry"]).representative_point()
    name = SEA_NO.get(p["name"].casefold(), p["name"].title() if p["name"].isupper() else p["name"])
    labels.append([name, round(pt.x, 2), round(pt.y, 2), round(p.get("min_label") or 3, 1), "s"])
for f in load("ne_10m_populated_places_simple"):
    p = f["properties"]
    z = p.get("min_zoom") or 9
    if z > 9:
        continue
    kind = "C" if p.get("adm0cap") else "t"
    name = CITY_NO.get(p["name"], p["name"])
    labels.append([name, round(p["longitude"], 3), round(p["latitude"], 3), round(z, 1), kind])
labels.sort(key=lambda r: r[3])
print("  ", len(labels), write(f"{OUT}/labels.json.gz", labels))
