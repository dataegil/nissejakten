# Kartet

Hver kalender velger kart med `map.mode` i `kalender.yaml`. Står det ikke noe der,
brukes `MAP_MODE` i `.env`.

| | `retro` (standard) | `osm` |
|---|---|---|
| Data | Natural Earth, ligger i appen | OpenStreetMap-fliser (OpenMapTiles-skjema) |
| Trenger | ingenting | fliser: OpenFreeMap på internett, eller `TILE_URL` til egen tileserver |
| Detaljer | land, kyst, elver, hovedveier (zoom ≤ 10) | helt ned til gater og hus (zoom 16) |
| Stil | `PALETTE` i `static/js/retromap.js` | `static/kartstil/nissestil.json` |

## Retro

Tegnes i nettleseren som 8-bit pikselfliser med snø mot polene, juletrær og bølger.
Kartdataene i `static/mapdata/` er laget med `tools/build_map_data.py` og ligger ferdige i git.

## OSM

Tegnes med MapLibre (WebGL) og vår egen nissestil. Bare flisene hentes utenfra.
Stil, mønstre og snøbelte ligger i appen.

- **Fliskilde:** uten `TILE_URL` brukes [OpenFreeMap](https://openfreemap.org), som er gratis
  og uten nøkkel. Egen tileserver: `TILE_URL=http://kartserver:8081/data/v3.json` (TileJSON)
  eller `…/{z}/{x}/{y}.pbf`. `TILE_URL=` (tom) slår osm-kartet av.
- **8-bit-utseende:** `quantize: true` (standard) bytter hver piksel til nærmeste farge i paletten.
  `pixel_scale: 2–4` gir i tillegg store piksler.
- **Reserve:** uten WebGL, eller hvis flisene ikke kommer innen 10 sekunder, brukes retrokartet.
  Grunnen står nede i hjørnet av kartet.
- **Stedsnavn** (`labels: true`) er retrokartets pikselnavn lagt oppå.

## Justere nissestilen

1. Start appen (`./utvikle.sh`) og åpne **`/admin/kartlab`**. Den viser stilen på 8 steder,
   fra hele verden til Paris i zoom 15, med brytere for pikselstørrelse, palett og navn.
2. Rediger `static/kartstil/nissestil.json` og trykk **LAST STIL PÅ NYTT**.
3. Mønstrene (snø, juletrær, bølger, by) tegnes som tekst i `tools/build_kartstil.py`.
   Kjør `python3 tools/build_kartstil.py` etter endringer.

Huskeregler:
- **Bredder er i kartpiksler**, og nettleseren ganger dem opp med `pixel_scale`.
- **Bruk bare farger fra `nisse:palette`** i stilen. Testene sjekker dette.
- **Zoom i stilen er én lavere** enn i spillet (MapLibre bruker 512-pikslers fliser).
- **Visuell redigering:** åpne stilen i [Maputnik](https://maplibre.org/maputnik/), sett kilden
  `openmaptiles` til `https://tiles.openfreemap.org/planet`, og lim resultatet inn i
  `nissestil.json` igjen. Ta vare på `metadata`, og la `sprite` stå.

**Egen stil på en server uten ny bygging:** legg `nissestil.json` (og eventuelt `sprite.json`,
`sprite.png` og `snobelte.json`) i `data/kartstil/`. Da brukes de i stedet for de innebygde.

## Pikselbilder til oppgavene

`tools/pixelbilder.py` tegner pikselbilder til oppgavene (krever Pillow). Se toppen av fila.
