// Pikselgrafikk tegnet fra tekst-rutenett. Hvert tegn = én piksel.
(function () {
  const PALETTE = {
    R: "#e4002b", // rød
    D: "#8a1020", // mørk rød
    W: "#fff4e8", // hvit
    S: "#ffc9a0", // hud
    P: "#ff8fa3", // kinn
    K: "#1a1a2e", // svart
    Y: "#ffd23f", // gull
    G: "#9aa0b5", // grå
    N: "#1fbf5f", // grønn
    O: "#0b6b3a", // mørk grønn
    B: "#29adff", // blå
  };

  const SPRITES = {
    santa: [
      "......RRRR......",
      ".....RRRRRRR....",
      "....RRRRRRRRRWW.",
      "....RRRRRRR.WWWW",
      "...WWWWWWWWW.WW.",
      "...WWWWWWWWW....",
      "....SSSSSSS.....",
      "....SKSSSKS.....",
      "....PSSRSSP.....",
      "...WWWWWWWWW....",
      "..WWWWWWWWWWW...",
      ".RRWWWWWWWWWRR..",
      "RRRRWWWWWWWRRRR.",
      "RRRRRWWWWWRRRRR.",
      "SSRRRRWWWRRRRSS.",
      "SSKKKKKYKKKKKSS.",
      "..RRRRRRRRRRR...",
      "..WWWWWWWWWWW...",
      "...RRRR.RRRR....",
      "..KKKKK.KKKKK...",
    ],
    santaWave: [
      "......RRRR......",
      ".....RRRRRRR....",
      "....RRRRRRRRRWW.",
      "....RRRRRRR.WWWW",
      "...WWWWWWWWW.WW.",
      "...WWWWWWWWW....",
      "....SSSSSSS.....",
      "....SKSSSKS.....",
      "....PSSRSSP.....",
      "...WWWWWWWWW..SS",
      "..WWWWWWWWWWW.RR",
      ".RRWWWWWWWWWRRR.",
      "RRRRWWWWWWWRRR..",
      "RRRRRWWWWWRRRR..",
      "SSRRRRWWWRRRRR..",
      "SSKKKKKYKKKKKK..",
      "..RRRRRRRRRRR...",
      "..WWWWWWWWWWW...",
      "...RRRR.RRRR....",
      "..KKKKK.KKKKK...",
    ],
    lock: [
      "..GGGG..",
      ".G....G.",
      ".G....G.",
      "YYYYYYYY",
      "YYYKKYYY",
      "YYYKKYYY",
      "YYYYYYYY",
      ".YYYYYY.",
    ],
    star: [
      "...YY...",
      "...YY...",
      "YYYYYYYY",
      ".YYYYYY.",
      "..YYYY..",
      ".YYYYYY.",
      ".YY..YY.",
      "Y......Y",
    ],
    gift: [
      "..Y...Y...",
      "...Y.Y....",
      "RRRRYRRRRR",
      "RRRRYRRRRR",
      "YYYYYYYYYY",
      "DRRRYRRRRD",
      "DRRRYRRRRD",
      "DRRRYRRRRD",
      "DRRRYRRRRD",
      "DDDDYDDDDD",
    ],
    hourglass: [
      "KKKKKKKK",
      ".WYYYYW.",
      "..WYYW..",
      "...YY...",
      "...WW...",
      "..WWYW..",
      ".WYYYYW.",
      "KKKKKKKK",
    ],
    target: [
      "....RRR....",
      "....RWR....",
      "....RWR....",
      "....RWR....",
      "RRRR...RRRR",
      "RWWW.Y.WWWR",
      "RRRR...RRRR",
      "....RWR....",
      "....RWR....",
      "....RWR....",
      "....RRR....",
    ],
    tree: [
      "....Y....",
      "...ONO...",
      "..ONRNO..",
      "...ONO...",
      "..ONNYO..",
      ".ONBNNNO.",
      "..ONNRO..",
      ".ONYNNBO.",
      "ONNNNNNNO",
      "....D....",
      "...DDD...",
    ],
  };

  function svg(name, scale = 4) {
    const rows = SPRITES[name];
    const w = Math.max(...rows.map((r) => r.length));
    const h = rows.length;
    let rects = "";
    rows.forEach((row, y) => {
      let x = 0;
      while (x < row.length) {
        const ch = row[x];
        let run = 1;
        while (x + run < row.length && row[x + run] === ch) run++;
        if (PALETTE[ch]) {
          rects += `<rect x="${x}" y="${y}" width="${run}" height="1" fill="${PALETTE[ch]}"/>`;
        }
        x += run;
      }
    });
    return (
      `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" ` +
      `width="${w * scale}" height="${h * scale}" shape-rendering="crispEdges">${rects}</svg>`
    );
  }

  function size(name, scale = 4) {
    const rows = SPRITES[name];
    return [Math.max(...rows.map((r) => r.length)) * scale, rows.length * scale];
  }

  window.Sprites = { svg, size };
})();

// Enkel 8-bit lyd med WebAudio (av som standard).
(function () {
  let ctx = null;
  let enabled = false;
  try { enabled = localStorage.getItem("sound") === "on"; } catch (e) { /* ignorer */ }

  function tone(freq, start, dur, type = "square", vol = 0.06) {
    if (!enabled) return;
    ctx = ctx || new (window.AudioContext || window.webkitAudioContext)();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type;
    osc.frequency.value = freq;
    gain.gain.setValueAtTime(vol, ctx.currentTime + start);
    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + start + dur);
    osc.connect(gain).connect(ctx.destination);
    osc.start(ctx.currentTime + start);
    osc.stop(ctx.currentTime + start + dur + 0.02);
  }

  const Sound = {
    get enabled() { return enabled; },
    toggle() {
      enabled = !enabled;
      try { localStorage.setItem("sound", enabled ? "on" : "off"); } catch (e) { /* ignorer */ }
      if (enabled) Sound.blip();
      return enabled;
    },
    blip() { tone(880, 0, 0.06); },
    tick() { tone(1320, 0, 0.025, "square", 0.03); },
    error() { tone(160, 0, 0.15, "sawtooth"); tone(120, 0.15, 0.2, "sawtooth"); },
    start() { [523, 659, 784, 1047].forEach((f, i) => tone(f, i * 0.08, 0.1)); },
    jingle(good) {
      const notes = good
        ? [659, 659, 659, 0, 659, 659, 659, 0, 659, 784, 523, 587, 659]
        : [392, 370, 349, 330];
      notes.forEach((f, i) => f && tone(f, i * 0.11, 0.1));
    },
  };
  window.Sound = Sound;
})();
