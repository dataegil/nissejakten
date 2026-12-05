// Felles kartoppsett for spill og admin.
//   retro: det innebygde 8-bit-kartet (retromap.js), virker overalt
//   osm:   OSM-vektorfliser tegnet med MapLibre og vår egen stil (static/kartstil/nissestil.json)
// Hvis osm-kartet ikke kan vises (ingen WebGL, tileserveren svarer ikke), brukes retrokartet.
(function () {
  "use strict";

  const VENDOR = "/static/vendor/maplibre/";
  const LOAD_TIMEOUT = 10000;
  let libPromise = null;

  function createMap(el, mapCfg, opts) {
    opts = opts || {};
    const pixel = Math.max(1, mapCfg.pixel_scale || 1);
    const osm = mapCfg.mode === "osm" && mapCfg.style_url;
    const map = L.map(el, {
      center: mapCfg.center,
      zoom: mapCfg.zoom,
      minZoom: mapCfg.min_zoom,
      maxZoom: osm ? mapCfg.max_zoom : Math.min(mapCfg.max_zoom, RetroMap.MAX_ZOOM),
      maxBounds: [[-88, -220], [88, 220]],
      maxBoundsViscosity: 0.8,
      zoomSnap: 1,
      zoomControl: opts.zoomControl !== false,
      attributionControl: opts.attributionControl !== false,
    });
    if (map.attributionControl) map.attributionControl.setPrefix(false);
    map.on("unload", () => { map._gone = true; });
    if (!osm) {
      RetroMap.add(map, { pixel, labels: mapCfg.labels });
      return map;
    }
    addOsm(map, mapCfg, pixel, opts).catch((err) => {
      const reason = (err && err.message) || String(err);
      console.warn("Kart: bruker retrokartet fordi", reason);
      if (map._osmLayer && map.hasLayer(map._osmLayer)) map.removeLayer(map._osmLayer);
      map._osmLayer = null;
      if (map._gone) return; // kartet er fjernet i mellomtiden
      map.setMaxZoom(Math.min(mapCfg.max_zoom, RetroMap.MAX_ZOOM));
      RetroMap.add(map, { pixel, labels: mapCfg.labels });
      if (map.attributionControl) map.attributionControl.addAttribution("retrokart: " + reason);
    });
    return map;
  }

  // ------------------------------------------------------------ osm

  function hasWebGL() {
    try {
      const c = document.createElement("canvas");
      return !!(c.getContext("webgl2") || c.getContext("webgl"));
    } catch (e) {
      return false;
    }
  }

  function loadScript(src) {
    return new Promise((resolve, reject) => {
      const s = document.createElement("script");
      s.src = src;
      s.onload = resolve;
      s.onerror = () => reject(new Error("fant ikke " + src.split("/").pop()));
      document.head.appendChild(s);
    });
  }

  function loadLib() {
    if (!libPromise) {
      const css = document.createElement("link");
      css.rel = "stylesheet";
      css.href = VENDOR + "maplibre-gl.css";
      document.head.appendChild(css);
      libPromise = loadScript(VENDOR + "maplibre-gl-csp.js")
        .then(() => {
          maplibregl.setWorkerUrl(VENDOR + "maplibre-gl-csp-worker.js");
          return loadScript(VENDOR + "leaflet-maplibre-gl.js");
        })
        .catch((err) => { libPromise = null; throw err; });
    }
    return libPromise;
  }

  async function fetchStyle(url) {
    const r = await fetch(url, { cache: "no-cache", credentials: "same-origin" });
    if (!r.ok) throw new Error("kartstilen svarte " + r.status);
    const style = await r.json();
    // Relative stier fra serveren blir fulle adresser (MapLibre krever det)
    for (const key of ["glyphs", "sprite"]) {
      if (typeof style[key] === "string" && style[key].startsWith("/")) style[key] = location.origin + style[key];
    }
    for (const src of Object.values(style.sources || {})) {
      if (typeof src.data === "string" && src.data.startsWith("/")) src.data = location.origin + src.data;
    }
    return style;
  }

  async function addOsm(map, mapCfg, pixel, opts) {
    if (!hasWebGL()) throw new Error("nettleseren mangler WebGL");
    await loadLib();
    const style = pixelStyle(opts.style || await fetchStyle(mapCfg.style_url), pixel);
    if (map._gone) return;
    const quantize = mapCfg.quantize !== false;
    const layer = L.maplibreGL({
      style,
      pixelRatio: 1 / pixel,
      interactive: false,
      fadeDuration: 0,
      canvasContextAttributes: { antialias: false, preserveDrawingBuffer: quantize },
      className: "osm-canvas",
    });
    map._osmLayer = layer;
    layer.addTo(map);
    const gl = layer.getMaplibreMap();
    if (quantize) attachQuantizer(layer, paletteOf(style));
    // Stilen vår har ingen stedsnavn: retrokartets pikselnavn legges oppå ved behov
    if (mapCfg.labels && !style.layers.some((l) => l.type === "symbol")) RetroMap.addLabels(map);
    await new Promise((resolve, reject) => {
      let settled = false;
      const done = (fn, arg) => { if (!settled) { settled = true; clearTimeout(timer); fn(arg); } };
      const timer = setTimeout(() => done(reject, new Error("tileserveren svarer ikke")), LOAD_TIMEOUT);
      gl.on("error", (e) => {
        const msg = (e && e.error && e.error.message) || "ukjent feil";
        console.warn("MapLibre:", msg);
        done(reject, new Error(/fetch|load|network|status/i.test(msg) ? "tileserveren svarer ikke" : msg));
      });
      gl.once("idle", () => done(resolve));
    });
  }

  // ------------------------------------------------------------ store piksler

  // Stilen er skrevet i kartpiksler (1 = én stor piksel). Her ganges bredder og
  // størrelser opp med pixel_scale, og spriten hentes i riktig størrelse.
  const SCALED = ["line-width", "line-gap-width", "line-offset", "circle-radius",
    "circle-stroke-width", "text-size", "text-halo-width", "fill-translate", "line-translate"];

  function scaleValue(v, k) {
    if (typeof v === "number") return v * k;
    if (Array.isArray(v)) {
      if (v.length && typeof v[0] === "number") return v.map((x) => x * k);   // [x, y]
      const op = v[0];
      if (/^interpolate/.test(op)) return v.map((x, i) => (i >= 4 && i % 2 === 0 ? scaleValue(x, k) : x));
      if (op === "step") return v.map((x, i) => (i >= 2 && i % 2 === 0 ? scaleValue(x, k) : x));
      return ["*", k, v];
    }
    if (v && Array.isArray(v.stops)) return Object.assign({}, v, { stops: v.stops.map(([z, x]) => [z, scaleValue(x, k)]) });
    return v;
  }

  function pixelStyle(style, k) {
    style = JSON.parse(JSON.stringify(style));
    // Mønstrene blir minst 2 skjermpiksler per punkt, ellers flyter rastreringen ut i grått
    if (typeof style.sprite === "string" && style.sprite.endsWith("/kartstil/sprite")) style.sprite += "-p" + Math.max(2, k);
    for (const layer of style.layers || []) {
      for (const group of [layer.paint, layer.layout]) {
        if (!group) continue;
        for (const key of SCALED) if (key in group) group[key] = scaleValue(group[key], k);
      }
    }
    return style;
  }

  // ------------------------------------------------------------ palett-kvantisering

  // Paletten står i stilen (metadata."nisse:palette"), så den følger stilen
  function paletteOf(style) {
    const list = (style.metadata && style.metadata["nisse:palette"]) || [];
    const rgb = list.map(hexToRgb).filter(Boolean);
    return rgb.length ? rgb : [[29, 43, 83], [31, 191, 95], [255, 244, 232]];
  }

  function hexToRgb(hex) {
    const m = /^#?([0-9a-f]{6})$/i.exec(String(hex).trim());
    if (!m) return null;
    const n = parseInt(m[1], 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }

  // 16 nivåer per kanal: 4096 ferdigberegnede svar på «nærmeste palettfarge»
  function buildLut(palette) {
    const lut = new Uint32Array(4096);
    for (let i = 0; i < 4096; i++) {
      const r = ((i >> 8) & 15) * 17, g = ((i >> 4) & 15) * 17, b = (i & 15) * 17;
      let best = 0, bestD = Infinity;
      for (let p = 0; p < palette.length; p++) {
        const [pr, pg, pb] = palette[p];
        // Vektet avstand: øyet er mest følsomt for grønt
        const d = 3 * (r - pr) ** 2 + 4 * (g - pg) ** 2 + 2 * (b - pb) ** 2;
        if (d < bestD) { bestD = d; best = p; }
      }
      const [pr, pg, pb] = palette[best];
      lut[i] = (255 << 24) | (pb << 16) | (pg << 8) | pr; // RGBA i little-endian
    }
    return lut;
  }

  // MapLibre tegner i sitt (skjulte) canvas. Etter hver tegning kopieres bildet til et
  // 2D-canvas der hver piksel byttes til nærmeste palettfarge. Leaflet-pluginen flytter
  // og skalerer «_actualCanvas» under zoom, så vi lar den flytte vårt canvas i stedet.
  function attachQuantizer(layer, palette) {
    const gl = layer.getMaplibreMap();
    const src = gl.getCanvas();
    const out = document.createElement("canvas");
    out.className = src.className + " osm-quantized";
    out.style.position = "absolute";
    out.style.left = "0";
    out.style.top = "0";
    src.parentNode.insertBefore(out, src.nextSibling);
    src.style.visibility = "hidden";
    gl._actualCanvas = out;
    const ctx = out.getContext("2d", { willReadFrequently: true });
    const lut = buildLut(palette);
    let pending = false;

    function draw() {
      pending = false;
      if (!src.width || !src.height) return;
      if (out.width !== src.width || out.height !== src.height) {
        out.width = src.width;
        out.height = src.height;
      }
      out.style.width = src.style.width;
      out.style.height = src.style.height;
      ctx.drawImage(src, 0, 0);
      const img = ctx.getImageData(0, 0, out.width, out.height);
      const px = new Uint32Array(img.data.buffer);
      for (let i = 0; i < px.length; i++) {
        const v = px[i];
        px[i] = lut[((v << 4) & 0xf00) | ((v >> 8) & 0xf0) | ((v >> 20) & 0xf)];
      }
      ctx.putImageData(img, 0, 0);
    }
    gl.on("render", () => {
      if (!pending) { pending = true; requestAnimationFrame(draw); }
    });
  }

  // ------------------------------------------------------------ markører

  function spriteIcon(name, scale, anchor) {
    const [w, h] = Sprites.size(name, scale);
    return L.divIcon({
      className: "sprite-icon",
      html: Sprites.svg(name, scale),
      iconSize: [w, h],
      iconAnchor: anchor === "bottom" ? [w / 2, h] : [w / 2, h / 2],
    });
  }

  window.GameMap = { createMap, spriteIcon, fetchStyle, pixelStyle };
})();
