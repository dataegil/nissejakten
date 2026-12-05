// Innebygd retrokart: tegner Natural Earth-data som pikselfliser i nettleseren.
// Ingen tileserver, ingen WebGL og ingen internett trengs.
//
// Fargene kan endres i PALETTE under (bare farger herfra brukes i kartet).
(function () {
  "use strict";

  const PALETTE = {
    ocean: "#1d2b53",
    wave: "#3a5ba8",
    land: "#1fbf5f",
    snow: "#fff4e8",
    coast: "#0b6b3a",
    border: "#1a1a2e",
    admin1: "#0e8a45",
    lake: "#1d2b53",
    river: "#3a5ba8",
    urban: "#ffa300",
    road: "#e4002b",
    road2: "#ffd23f",
    trunk: "#8a1020",
  };
  const SNOW_LAT_N = 62;   // land nord for dette er snødekt
  const SNOW_LAT_S = -58;  // og sør for dette
  const MAX_ZOOM = 10;

  // ------------------------------------------------------------ data

  const DEG = Math.PI / 180;
  const mercX = (lng) => (lng + 180) / 360;
  const mercY = (lat) => {
    const s = Math.sin(Math.max(-85.05, Math.min(85.05, lat)) * DEG);
    return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI);
  };

  function prep(data) {
    const out = {};
    for (const [name, feats] of Object.entries(data)) {
      out[name] = feats.map((f) => {
        const rings = [];
        for (let i = 5; i < f.length; i++) {
          const src = f[i];
          const arr = new Float64Array(src.length);
          for (let j = 0; j < src.length; j += 2) {
            arr[j] = mercX(src[j] / 1000);
            arr[j + 1] = mercY(src[j + 1] / 1000);
          }
          rings.push(arr);
        }
        // bbox i merkatorenheter (y snur)
        return { b: [mercX(f[0] / 1000), mercY(f[3] / 1000), mercX(f[2] / 1000), mercY(f[1] / 1000)], z: f[4], rings };
      });
    }
    return out;
  }

  const cache = new Map();
  function load(path) {
    if (!cache.has(path)) {
      cache.set(path, fetch(`/mapdata/${path}`).then((r) => {
        if (!r.ok) throw new Error(`Kartdata mangler: ${path}`);
        return r.json();
      }));
    }
    return cache.get(path);
  }
  const loadPrepped = (path) => {
    const key = `prep:${path}`;
    if (!cache.has(key)) cache.set(key, load(path).then(prep));
    return cache.get(key);
  };

  function tileLngLat(x, y, z) {
    const n = Math.pow(2, z);
    const lng = (x / n) * 360 - 180;
    const lat = Math.atan(Math.sinh(Math.PI * (1 - (2 * y) / n))) / DEG;
    return [lng, lat];
  }

  async function datasetsFor(coords) {
    const z = coords.z;
    if (z <= 3) return [await loadPrepped("lo.json")];
    if (z <= 5) return [await loadPrepped("mid.json")];
    const index = new Set(await load("hi/index.json"));
    const [west, north] = tileLngLat(coords.x, coords.y, z);
    const [east, south] = tileLngLat(coords.x + 1, coords.y + 1, z);
    const jobs = [];
    for (let cx = Math.floor(west / 10); cx <= Math.floor((east - 1e-9) / 10); cx++) {
      for (let cy = Math.floor(south / 10); cy <= Math.floor((north - 1e-9) / 10); cy++) {
        const key = `${cx}_${cy}`;
        if (index.has(key)) jobs.push(loadPrepped(`hi/${key}.json`));
      }
    }
    return Promise.all(jobs);
  }

  // ------------------------------------------------------------ tegning

  function hexToRgb(hex) {
    const n = parseInt(hex.slice(1), 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }
  const RGB = Object.fromEntries(Object.entries(PALETTE).map(([k, v]) => [k, hexToRgb(v)]));

  function hash(x, y) {
    let h = (Math.imul(x, 73856093) ^ Math.imul(y, 19349663)) >>> 0;
    h = Math.imul(h ^ (h >>> 13), 1274126177) >>> 0;
    return (h ^ (h >>> 16)) >>> 0;
  }

  // Glatt verdistøy i geografiske koordinater: samme snøflekker uansett zoom
  function vnoise(x, y) {
    const xi = Math.floor(x), yi = Math.floor(y);
    const xf = x - xi, yf = y - yi;
    const u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
    const a = hash(xi, yi) / 4294967296, b = hash(xi + 1, yi) / 4294967296;
    const c = hash(xi, yi + 1) / 4294967296, d = hash(xi + 1, yi + 1) / 4294967296;
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
  }
  function snowNoise(lng, lat) {
    return 0.55 * vnoise(lng / 1.6, lat / 0.8)
      + 0.3 * vnoise(lng / 0.4 + 31.7, lat / 0.2 + 17.3)
      + 0.15 * vnoise(lng / 0.08 + 5.1, lat / 0.04 + 9.9);
  }

  // 4x4 Bayer-matrise for klassisk 8-bit rastrering (dithering)
  const BAYER = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5].map((v) => (v + 0.5) / 16);

  let maskCanvas = null;
  function maskCtx(res) {
    if (!maskCanvas || maskCanvas.width !== res) {
      maskCanvas = document.createElement("canvas");
      maskCanvas.width = maskCanvas.height = res;
    }
    return maskCanvas.getContext("2d", { willReadFrequently: true });
  }

  function draw(canvas, coords, sets) {
    const res = canvas.width;
    const z = coords.z;
    const scale = Math.pow(2, z) * res;
    const ox = coords.x * res;
    const oy = coords.y * res;
    const pad = 3 / scale;
    const t0x = ox / scale - pad, t0y = oy / scale - pad;
    const t1x = (ox + res) / scale + pad, t1y = (oy + res) / scale + pad;

    // Utbuffer: én palettfarge per piksel, ingen utjevning
    const out = new Uint8ClampedArray(res * res * 4);
    for (let i = 0; i < out.length; i += 4) {
      out[i] = RGB.ocean[0]; out[i + 1] = RGB.ocean[1]; out[i + 2] = RGB.ocean[2]; out[i + 3] = 255;
    }
    const m = maskCtx(res);

    const feats = (layer, zbias = 0.5) => {
      const list = [];
      for (const set of sets) {
        for (const f of set[layer] || []) {
          if (f.z > z + zbias) continue;
          if (f.b[0] > t1x || f.b[2] < t0x || f.b[1] > t1y || f.b[3] < t0y) continue;
          list.push(f);
        }
      }
      return list;
    };
    const trace = (list) => {
      m.beginPath();
      for (const f of list) {
        for (const r of f.rings) {
          m.moveTo(r[0] * scale - ox, r[1] * scale - oy);
          for (let i = 2; i < r.length; i += 2) m.lineTo(r[i] * scale - ox, r[i + 1] * scale - oy);
        }
      }
    };
    // Tegn i masken, og sett fargen der dekningen er over terskelen
    const paint = (render, color, threshold) => {
      m.clearRect(0, 0, res, res);
      m.fillStyle = m.strokeStyle = "#000";
      render();
      const a = m.getImageData(0, 0, res, res).data;
      for (let p = 0, i = 0; i < a.length; p++, i += 4) {
        if (a[i + 3] < threshold) continue;
        const c = typeof color === "function" ? color(p % res, (p / res) | 0) : color;
        out[i] = c[0]; out[i + 1] = c[1]; out[i + 2] = c[2];
      }
    };
    const fill = (layer, color, zbias) => {
      const list = feats(layer, zbias);
      if (list.length) paint(() => { trace(list); m.fill("evenodd"); }, color, 128);
    };
    const stroke = (layer, color, width = 1, dash = null, zbias) => {
      const list = feats(layer, zbias);
      if (!list.length) return;
      paint(() => {
        trace(list);
        m.lineWidth = width;
        m.setLineDash(dash || []);
        m.stroke();
      }, color, 50);
    };

    // Snø: rastrert overgang mellom grønt og hvitt mot polene
    const rowLat = new Float64Array(res);
    for (let y = 0; y < res; y++) {
      const my = (oy + y + 0.5) / scale;
      rowLat[y] = Math.atan(Math.sinh(Math.PI * (1 - 2 * my))) / DEG;
    }
    // Snø: tetthet øker mot polene, med flekker fra støy og rastrerte (dithered) kanter.
    // Støyen er festet til lengde/bredde, så overgangen beholdes på alle zoomnivåer.
    const colLng = new Float64Array(res);
    for (let x = 0; x < res; x++) colLng[x] = ((ox + x + 0.5) / scale) * 360 - 180;
    const ditherAmp = z <= 4 ? 1 : z <= 6 ? 0.5 : 0.3;
    const landColor = (x, y) => {
      const lat = rowLat[y];
      const t = lat >= 0 ? (lat - (SNOW_LAT_N - 5)) / 9 : ((SNOW_LAT_S + 5) - lat) / 9;
      if (t <= -0.4) return RGB.land;
      if (t >= 1.4) return RGB.snow;
      const v = t + (snowNoise(colLng[x], lat) - 0.5) * 1.1;
      const b = BAYER[((oy + y) & 3) * 4 + ((ox + x) & 3)] - 0.5;
      return v > 0.5 + b * ditherAmp ? RGB.snow : RGB.land;
    };

    fill("land", landColor);
    fill("glacier", RGB.snow);
    if (z >= 6) fill("urban", RGB.urban, -0.5);
    fill("lake", RGB.lake);
    stroke("river", RGB.river, 1, null, 0);
    stroke("admin1", RGB.admin1, 1, [2, 2], -0.5);
    if (z >= 7) stroke("road2", RGB.road2, 1, null, -0.5);
    if (z >= 6) stroke("road", RGB.road, z >= 8 ? 2 : 1, null, -0.5);
    stroke("coast", RGB.coast, 1);
    stroke("lake", RGB.coast, 1);
    stroke("border", RGB.border, z >= 5 ? 2 : 1, [3, 2]);

    // Pynt: bølger på havet og juletrær på land, plassert fast i verdenskoordinater
    const d = out;
    const at = (x, y) => (y * res + x) * 4;
    const isColor = (x, y, rgb) => {
      if (x < 0 || y < 0 || x >= res || y >= res) return false;
      const i = at(x, y);
      return d[i] === rgb[0] && d[i + 1] === rgb[1] && d[i + 2] === rgb[2];
    };
    const put = (x, y, rgb) => {
      if (x < 0 || y < 0 || x >= res || y >= res) return;
      const i = at(x, y);
      d[i] = rgb[0]; d[i + 1] = rgb[1]; d[i + 2] = rgb[2];
    };
    const decorate = (cell, chance, shape, canPlace) => {
      for (let cx = Math.floor(ox / cell) - 1; cx <= Math.floor((ox + res) / cell); cx++) {
        for (let cy = Math.floor(oy / cell) - 1; cy <= Math.floor((oy + res) / cell); cy++) {
          const h = hash(cx, cy + z * 7919);
          if (h % chance) continue;
          const bx = cx * cell + ((h >>> 8) % (cell - 5)) - ox;
          const by = cy * cell + ((h >>> 16) % (cell - 5)) - oy;
          if (shape.every(([dx, dy]) => canPlace(bx + dx, by + dy))) {
            shape.forEach(([dx, dy, rgb]) => put(bx + dx, by + dy, rgb));
          }
        }
      }
    };
    const W = RGB.wave;
    decorate(12, 3, [[0, 0, W], [1, 1, W], [2, 1, W], [3, 0, W]],
      (x, y) => isColor(x, y, RGB.ocean) && isColor(x, y + 2, RGB.ocean) && isColor(x, y - 2, RGB.ocean));
    const T = RGB.coast, K = RGB.trunk;
    const onLand = (x, y) => isColor(x, y, RGB.land) || isColor(x, y, RGB.snow);
    decorate(16, 4, [[1, 0, T], [0, 1, T], [1, 1, T], [2, 1, T], [0, 2, T], [1, 2, T], [2, 2, T], [1, 3, K]],
      (x, y) => onLand(x, y) && onLand(x - 1, y) && onLand(x + 1, y) && onLand(x, y + 1));

    canvas.getContext("2d").putImageData(new ImageData(out, res, res), 0, 0);
  }

  const RetroTiles = L.GridLayer.extend({
    options: { pixel: 2, noWrap: true, maxNativeZoom: MAX_ZOOM, updateWhenZooming: false, keepBuffer: 4 },
    createTile(coords, done) {
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = Math.round(256 / this.options.pixel);
      canvas.className = "retro-tile";
      datasetsFor(coords)
        .then((sets) => { draw(canvas, coords, sets); done(null, canvas); })
        .catch((err) => { console.error(err); done(err, canvas); });
      return canvas;
    },
  });

  // ------------------------------------------------------------ navn

  const KIND_RANK = { c: 0, s: 1, C: 2, t: 3 };
  const CHAR_W = 8;

  const Labels = L.Layer.extend({
    onAdd(map) {
      if (!map.getPane("labels")) {
        const pane = map.createPane("labels");
        pane.style.zIndex = 450;
        pane.style.pointerEvents = "none";
      }
      this._el = L.DomUtil.create("div", "retro-labels leaflet-zoom-hide", map.getPane("labels"));
      load("labels.json").then((rows) => {
        this._rows = rows
          .map(([name, lng, lat, minz, kind]) => ({ name, lat, lng, minz, kind }))
          .sort((a, b) => KIND_RANK[a.kind] - KIND_RANK[b.kind] || a.minz - b.minz);
        this._update();
      });
      map.on("moveend", this._update, this);
    },
    onRemove(map) {
      map.off("moveend", this._update, this);
      this._el.remove();
    },
    _visible(row, z) {
      switch (row.kind) {
        case "c": return row.minz <= z + 0.5 && z <= 7;
        case "s": return row.minz <= z + 1 && z <= 8;
        case "C": return row.minz <= z + 1;
        default: return row.minz <= z;
      }
    },
    _update() {
      const map = this._map;
      if (!map || !this._rows) return;
      const z = map.getZoom();
      const size = map.getSize();
      const taken = [];
      const hits = (r) => taken.some((o) => r[0] < o[2] && r[2] > o[0] && r[1] < o[3] && r[3] > o[1]);
      let html = "";
      let count = 0;
      for (const row of this._rows) {
        if (count > 160) break;
        if (!this._visible(row, z)) continue;
        const cp = map.latLngToContainerPoint([row.lat, row.lng]);
        if (cp.x < -50 || cp.y < -20 || cp.x > size.x + 50 || cp.y > size.y + 20) continue;
        const w = row.name.length * CHAR_W;
        const point = row.kind === "C" || row.kind === "t";
        const rect = point ? [cp.x - 4, cp.y - 7, cp.x + 8 + w, cp.y + 7] : [cp.x - w / 2 - 4, cp.y - 7, cp.x + w / 2 + 4, cp.y + 7];
        if (hits(rect)) continue;
        taken.push(rect);
        count++;
        const lp = map.latLngToLayerPoint([row.lat, row.lng]);
        const name = row.name.replace(/[&<>"']/g, "");
        html += `<div class="rl rl-${row.kind === "C" ? "cap" : row.kind}" style="transform:translate(${Math.round(lp.x)}px,${Math.round(lp.y)}px)">` +
          `${point ? "<i></i>" : ""}<span>${name}</span></div>`;
      }
      this._el.innerHTML = html;
    },
  });

  window.RetroMap = {
    MAX_ZOOM,
    PALETTE,
    // Bare stedsnavnene (brukes også oppå osm-kartet)
    addLabels(map) {
      return new Labels().addTo(map);
    },
    add(map, opts) {
      new RetroTiles({ pixel: Math.max(1, opts.pixel || 2), attribution: "Natural Earth" }).addTo(map);
      if (opts.labels !== false) new Labels().addTo(map);
    },
  };
})();
