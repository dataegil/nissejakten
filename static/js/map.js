// Felles kartoppsett for spill og admin: Leaflet + det innebygde retrokartet (retromap.js).
(function () {
  function createMap(el, mapCfg) {
    const pixel = Math.max(1, mapCfg.pixel_scale || 1);
    const map = L.map(el, {
      center: mapCfg.center,
      zoom: mapCfg.zoom,
      minZoom: mapCfg.min_zoom,
      maxZoom: Math.min(mapCfg.max_zoom, RetroMap.MAX_ZOOM),
      maxBounds: [[-88, -220], [88, 220]],
      maxBoundsViscosity: 0.8,
      zoomSnap: 1,
    });
    map.attributionControl.setPrefix(false);
    RetroMap.add(map, { pixel, labels: mapCfg.labels });
    return map;
  }

  function spriteIcon(name, scale, anchor) {
    const [w, h] = Sprites.size(name, scale);
    return L.divIcon({
      className: "sprite-icon",
      html: Sprites.svg(name, scale),
      iconSize: [w, h],
      iconAnchor: anchor === "bottom" ? [w / 2, h] : [w / 2, h / 2],
    });
  }

  window.GameMap = { createMap, spriteIcon };
})();
