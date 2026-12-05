// Kartlab: samme stil på faste steder og zoomnivåer, for å justere utseendet raskt.
(function () {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const PLACES = [
    ["VERDEN", [35, 10], 2],
    ["EUROPA", [54, 12], 4],
    ["NORGE", [64, 13], 5],
    ["ØSTLANDET", [59.9, 10.6], 8],
    ["LOFOTEN", [68.2, 14.3], 9],
    ["BERGEN", [60.39, 5.32], 11],
    ["OSLO", [59.913, 10.75], 12],
    ["PARIS", [48.858, 2.294], 15],
  ];
  const params = new URLSearchParams(location.search);
  let maps = [], info = null;

  async function call(path) {
    const res = await fetch(path);
    if (res.status === 403) location.href = "/admin";
    if (!res.ok) throw new Error(`Feil ${res.status}`);
    return res.json();
  }

  function sourceUrl() {
    const v = $("source").value;
    return v === "_" ? `/kartstil/_/style.json?labels=${$("labels").checked ? 1 : 0}` : `/kartstil/${encodeURIComponent(v)}/style.json`;
  }

  function saveParams() {
    const p = new URLSearchParams({
      kilde: $("source").value, kart: $("mode").value, piksel: $("pixel").value,
      palett: $("quantize").checked ? 1 : 0, navn: $("labels").checked ? 1 : 0,
    });
    history.replaceState(null, "", `?${p}`);
  }

  async function build() {
    saveParams();
    maps.forEach((m) => m.remove());
    maps = [];
    $("grid").innerHTML = PLACES.map(([name, , z], i) =>
      `<div class="cell"><h3>${esc(name)} · Z${z}</h3><div class="lab-map" id="lab${i}"></div></div>`).join("");
    const mode = $("mode").value;
    let style = null;
    if (mode === "osm") {
      $("status").textContent = "henter stil ...";
      try {
        style = await GameMap.fetchStyle(sourceUrl());
        if (!$("labels").checked) style.layers = style.layers.filter((l) => l.type !== "symbol");
        $("status").textContent = `${style.layers.length} lag · ${new Date().toLocaleTimeString()}`;
      } catch (err) {
        $("status").textContent = err.message;
      }
    } else {
      $("status").textContent = "";
    }
    PLACES.forEach(([, center, zoom], i) => {
      const cfg = {
        mode, style_url: sourceUrl(), center, zoom, min_zoom: 0, max_zoom: 18,
        pixel_scale: +$("pixel").value, quantize: $("quantize").checked, labels: $("labels").checked,
      };
      maps.push(GameMap.createMap($(`lab${i}`), cfg, style ? { style } : {}));
    });
  }

  async function init() {
    info = await call("/api/admin/kartlab");
    const opts = [];
    if (info.standard) opts.push(`<option value="_">STANDARD (TILE_URL)</option>`);
    info.calendars.filter((c) => c.map.mode === "osm")
      .forEach((c) => opts.push(`<option value="${esc(c.id)}">${esc(c.title)}</option>`));
    if (!opts.length) {
      $("status").textContent = "Ingen fliskilde: sett TILE_URL i .env eller map.mode: osm i en kalender.";
      $("mode").value = "retro";
      opts.push(`<option value="_">(ingen)</option>`);
    }
    $("source").innerHTML = opts.join("");
    if (params.get("kilde")) $("source").value = params.get("kilde");
    if (params.get("kart")) $("mode").value = params.get("kart");
    $("pixel").value = params.get("piksel") || info.defaults.osm_pixel_scale;
    $("quantize").checked = params.has("palett") ? params.get("palett") === "1" : info.defaults.quantize;
    $("labels").checked = params.get("navn") === "1";
    for (const id of ["source", "mode", "pixel", "quantize", "labels"]) $(id).onchange = build;
    $("reload").onclick = build;
    build();
  }

  init().catch((err) => { $("status").textContent = err.message; });
})();
