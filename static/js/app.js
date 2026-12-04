(function () {
  "use strict";

  const app = document.getElementById("app");
  const MONTH = "DES";

  // ------------------------------------------------------------ lagring

  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* ignorer */ } },
    del(k) { try { localStorage.removeItem(k); } catch (e) { /* ignorer */ } },
  };

  let CFG = null;     // generelt (/api/config)
  let CAL = null;     // spillerens kalender (/api/me)
  let serverOffset = 0;
  let token = store.get("token");
  let playerName = store.get("name");
  let currentMap = null;
  let timers = [];

  // ------------------------------------------------------------ hjelpere

  function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  function pad(n, len = 5) { return String(n).padStart(len, "0"); }

  function fmtDistance(km) {
    if (km < 1) return `${Math.round(km * 1000)} M`;
    if (km < 100) return `${km.toFixed(1).replace(".", ",")} KM`;
    return `${Math.round(km).toLocaleString("nb-NO")} KM`;
  }

  function serverNow() { return Date.now() + serverOffset; }

  function fmtCountdown(ms) {
    const s = Math.max(0, Math.floor(ms / 1000));
    const d = Math.floor(s / 86400);
    const hh = pad(Math.floor((s % 86400) / 3600), 2);
    const mm = pad(Math.floor((s % 3600) / 60), 2);
    const ss = pad(s % 60, 2);
    return (d > 0 ? `${d}D ` : "") + `${hh}:${mm}:${ss}`;
  }

  function later(fn, ms, repeat = false) {
    const id = repeat ? setInterval(fn, ms) : setTimeout(fn, ms);
    timers.push(id);
    return id;
  }
  function clearTimers() {
    timers.forEach((id) => { clearInterval(id); clearTimeout(id); });
    timers = [];
  }

  let toastTimer = null;
  function toast(msg) {
    const el = document.getElementById("toast");
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 2600);
  }

  function santa(scale, extra = "") {
    return `<span class="wave ${extra}">${Sprites.svg("santa", scale)}${Sprites.svg("santaWave", scale)}</span>`;
  }

  async function api(path, opts = {}) {
    const res = await fetch(path, {
      method: opts.method || "GET",
      headers: { "Content-Type": "application/json", "X-Token": token || "" },
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    });
    let data = {};
    try { data = await res.json(); } catch (e) { /* tomt svar */ }
    if (res.status === 401 && token) {
      logout();
      throw new Error(data.error || "UKJENT SPILLER");
    }
    if (!res.ok) {
      const err = new Error(data.error || `FEIL ${res.status}`);
      err.status = res.status;
      throw err;
    }
    return data;
  }

  function logout() {
    if (token) fetch("/api/logout", { method: "POST", headers: { "X-Token": token } }).catch(() => {});
    token = null;
    playerName = null;
    store.del("token");
    store.del("name");
    location.hash = "#/";
    route();
  }

  function destroyMap() {
    if (currentMap) { currentMap.remove(); currentMap = null; }
  }

  // ------------------------------------------------------------ ruting

  function route() {
    clearTimers();
    destroyMap();
    window.scrollTo(0, 0);
    later(() => document.querySelectorAll(".wave").forEach((el) => el.classList.toggle("f2")), 450, true);
    if (!token) return renderLogin();
    const m = location.hash.match(/^#\/luke\/(\d+)/);
    if (m) return renderDay(parseInt(m[1], 10));
    return renderHome();
  }

  function topbar(me) {
    const score = me ? pad(me.score) : "-----";
    return `
      <header class="topbar">
        <a href="#/" class="logo">${Sprites.svg("santa", 2)}<span>NISSEJAKTEN</span></a>
        <div class="player">${esc(playerName)} <span class="score">${score}</span></div>
        <button class="btn small ghost sound" id="sound-btn">LYD: ${Sound.enabled ? "PÅ" : "AV"}</button>
      </header>`;
  }

  function bindTopbar() {
    const btn = document.getElementById("sound-btn");
    if (btn) btn.onclick = () => { btn.textContent = `LYD: ${Sound.toggle() ? "PÅ" : "AV"}`; };
  }

  function showError(err) {
    app.innerHTML = `${topbar(null)}
      <section class="message panel">
        <h2>GAME OVER</h2>
        <p>${esc(err.message)}</p>
        <a class="btn" href="#/">◄ TILBAKE</a>
      </section>`;
    bindTopbar();
  }

  // ------------------------------------------------------------ innlogging

  function renderLogin() {
    app.innerHTML = `
      <section class="login">
        <div class="bob">${santa(8)}</div>
        <h1 class="title">NISSE<br>JAKTEN</h1>
        <p class="blink yellow">FINN NISSEN · 24 LUKER</p>
        <form class="panel" id="login-form" autocomplete="off">
          <div class="tabs" role="tablist">
            <button type="button" class="tab active" data-mode="new" role="tab">NY SPILLER</button>
            <button type="button" class="tab" data-mode="old" role="tab">HAR KONTO</button>
          </div>
          <label for="name">SKRIV INN NAVN</label>
          <input id="name" name="name" maxlength="16" required autofocus spellcheck="false">
          <div class="mode-new">
            ${CFG.needs_code ? `
            <label for="calcode" class="code-label">KALENDERKODE <span class="dim small">– FRA DEN SOM INVITERTE DEG</span></label>
            <input id="calcode" name="calcode" maxlength="40" spellcheck="false" required>` : ""}
          </div>
          <div class="mode-old" hidden>
            <label for="code" class="code-label">DIN PERSONLIGE KODE</label>
            <input id="code" name="code" maxlength="8" spellcheck="false">
          </div>
          <button class="btn big" type="submit">START ►</button>
          <p class="error" id="login-error"></p>
        </form>
      </section>`;
    const form = document.getElementById("login-form");
    let mode = "new";
    const setMode = (m) => {
      mode = m;
      form.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.mode === m));
      form.querySelector(".mode-new").hidden = m !== "new";
      form.querySelector(".mode-old").hidden = m !== "old";
      if (form.calcode) form.calcode.required = m === "new";
      form.code.required = m === "old";
      document.getElementById("login-error").textContent = "";
    };
    form.querySelectorAll(".tab").forEach((t) => { t.onclick = () => { Sound.blip(); setMode(t.dataset.mode); }; });
    form.onsubmit = async (e) => {
      e.preventDefault();
      const name = form.name.value.trim();
      const errEl = document.getElementById("login-error");
      errEl.textContent = "";
      try {
        const res = mode === "old"
          ? await api("/api/login", { method: "POST", body: { name, code: form.code.value.trim() } })
          : await api("/api/register", {
            method: "POST", body: { name, calendar_code: form.calcode ? form.calcode.value.trim() : "" },
          });
        token = res.token;
        playerName = res.name;
        store.set("token", token);
        store.set("name", playerName);
        Sound.start();
        location.hash = "#/";
        route();
      } catch (err) {
        Sound.error();
        errEl.textContent = err.message;
        if (err.status === 409) { setMode("old"); form.code.focus(); }
      }
    };
  }

  // ------------------------------------------------------------ venter på godkjenning

  function renderPending(me) {
    app.innerHTML = `${topbar(me)}
      <section class="message panel pending">
        <div class="bob">${santa(5)}</div>
        <h2>HEI ${esc(me.name)}!</h2>
        <p class="yellow">${esc(me.calendar.title)}</p>
        <p>KONTOEN DIN VENTER PÅ GODKJENNING.<br>VIS DENNE KODEN TIL ADMIN:</p>
        <p class="player-code">${esc(me.code)}</p>
        <p class="small dim">TA VARE PÅ KODEN! MED NAVN + KODE KAN DU LOGGE INN IGJEN
          HVIS DU BYTTER NETTLESER ELLER TØMMER DATA.</p>
        <p><button class="btn green" id="check-btn">SJEKK NÅ ►</button></p>
        <p class="small dim blink">SIDEN SJEKKER AUTOMATISK ...</p>
      </section>`;
    bindTopbar();
    const check = async () => {
      try {
        const m = await api("/api/me");
        if (m.verified) { Sound.start(); route(); }
      } catch (err) { /* prøv igjen senere */ }
    };
    document.getElementById("check-btn").onclick = check;
    later(check, 10000, true);
  }

  // ------------------------------------------------------------ hjem

  async function renderHome() {
    let me, cal, board;
    try {
      me = await api("/api/me");
      CAL = me.calendar;
      if (!me.verified) return renderPending(me);
      [cal, board] = await Promise.all([api("/api/calendar"), api("/api/leaderboard")]);
    } catch (err) { return token ? showError(err) : undefined; }
    playerName = me.name;

    const players = board.players;
    const myIndex = players.findIndex((p) => p.name === me.name);
    const myRank = myIndex >= 0 ? players[myIndex].rank : "-";
    const openDay = cal.days.find((d) => d.status === "open");
    const nextLocked = cal.days.find((d) => d.status === "locked");
    const allDone = cal.days.every((d) => d.status === "done");

    let cta;
    if (openDay) {
      cta = `<a class="btn big green" href="#/luke/${openDay.day}">► SPILL LUKE ${openDay.day}</a>
             <p class="small dim">${esc(openDay.title || "")}</p>`;
    } else if (allDone) {
      cta = `<p class="yellow">GOD JUL!</p><p class="small">ALLE LUKER KLARERT!</p>`;
    } else if (nextLocked) {
      cta = `<p class="small dim">${me.days === 0 && CAL.unlocked === 0 ? "JAKTEN STARTER OM" : "NESTE LUKE OM"}</p>
             <p class="countdown" id="countdown">--:--:--</p>`;
    } else {
      cta = `<p class="small dim">NISSEN GJEMMER SEG ...<br>KOM TILBAKE SNART!</p>`;
    }

    // Toppliste: topp 10 + egen rad hvis utenfor
    const rows = [];
    players.slice(0, 10).forEach((p, i) => rows.push(scoreRow(p, i === myIndex)));
    if (myIndex >= 10) {
      if (myIndex > 10) rows.push(`<tr class="gap"><td colspan="4">· · ·</td></tr>`);
      rows.push(scoreRow(players[myIndex], true));
    }

    app.innerHTML = `${topbar(me)}
      <section class="home">
        <div class="hero">
          <div class="bob">${santa(5)}</div>
          <div>
            <h1>HEI ${esc(me.name)}!</h1>
            <div class="stats">
              <span>SCORE <b>${pad(me.score)}</b></span>
              <span>RANG <b>${myRank}/${players.length}</b></span>
              <span>LUKER <b>${me.days}/${CAL.num_days}</b></span>
            </div>
            <p class="small dim" title="Bruk navn + kode for å logge inn i en annen nettleser">DIN KODE: <b class="yellow">${esc(me.code)}</b></p>
          </div>
          <div class="cta">${cta}</div>
        </div>
        <div class="home-grid">
          <div class="panel">
            <h2>★ HIGH SCORE ★</h2>
            <table class="scores">
              <tbody>${rows.join("") || `<tr><td class="dim">INGEN SPILLERE ENNÅ</td></tr>`}</tbody>
            </table>
          </div>
          <div class="panel">
            <h2>${esc(CAL.title)} ${CAL.year}</h2>
            <div class="calendar">${cal.days.map(doorHtml).join("")}</div>
          </div>
        </div>
      </section>`;
    bindTopbar();

    app.querySelectorAll(".door").forEach((el) => {
      el.onclick = () => {
        const d = cal.days[parseInt(el.dataset.day, 10) - 1];
        if (d.status === "open" || d.status === "done") {
          Sound.blip();
          location.hash = `#/luke/${d.day}`;
          return;
        }
        Sound.error();
        if (d.status === "locked") toast(`LÅST TIL ${d.day}. DES`);
        else if (d.status === "waiting") toast(openDay ? `TA LUKE ${openDay.day} FØRST!` : "TA FORRIGE LUKE FØRST!");
        else toast("KOMMER SNART!");
      };
    });

    if (!openDay && nextLocked) {
      const target = Date.parse(nextLocked.unlocks_at);
      const tick = () => {
        const left = target - serverNow();
        const el = document.getElementById("countdown");
        if (el) el.textContent = fmtCountdown(left);
        if (left <= 0 && !CFG.fake) { clearTimers(); reloadConfig().then(route); }
      };
      tick();
      later(tick, 1000, true);
    }
  }

  function scoreRow(p, isMe) {
    const cls = [p.rank <= 3 ? `r${p.rank}` : "", isMe ? "me" : ""].join(" ");
    return `<tr class="${cls}">
      <td class="num">${p.rank}.</td>
      <td class="name">${esc(p.name)}</td>
      <td class="num">${pad(p.score)}</td>
      <td class="num dim small">${p.days}★</td>
    </tr>`;
  }

  function doorHtml(d) {
    let icon = "";
    let sub = "";
    switch (d.status) {
      case "done": icon = Sprites.svg("star", 2); sub = pad(d.score, 4); break;
      case "open": icon = Sprites.svg("gift", 2); sub = "ÅPEN!"; break;
      case "waiting": icon = Sprites.svg("hourglass", 2); sub = "VENT"; break;
      case "soon": icon = Sprites.svg("hourglass", 2); sub = "SNART"; break;
      default: icon = Sprites.svg("lock", 2); sub = `${d.day}. ${MONTH}`;
    }
    const label = { done: "fullført", open: "åpen", waiting: "venter", soon: "snart", locked: "låst" }[d.status];
    return `<button class="door ${d.status}" data-day="${d.day}" aria-label="Luke ${d.day}, ${label}">
      <span class="num">${d.day}</span>${icon}<span class="sub">${sub}</span>
    </button>`;
  }

  // ------------------------------------------------------------ luke

  async function renderDay(day) {
    let data, me;
    try {
      [data, me] = await Promise.all([api(`/api/day/${day}`), api("/api/me")]);
    } catch (err) { return token ? showError(err) : undefined; }
    CAL = me.calendar;
    const task = data.task;

    app.innerHTML = `<div class="day-screen">
      ${topbar(me)}
      <div class="day-layout">
        <aside class="task-panel">
          <div class="task-head">
            <span class="daynum">LUKE ${task.day}</span>
            <span class="badge">${esc(task.type)}</span>
          </div>
          <h2 class="task-title">${esc(task.title)}</h2>
          <pre class="task-text">${esc(task.text)}</pre>
          <div class="task-images">${task.images.map((src) =>
            `<img src="/bilder/${encodeURIComponent(CAL.id)}/${encodeURIComponent(src)}" alt="Bilde til oppgaven">`).join("")}</div>
          <div id="action"></div>
          <p><a class="btn small ghost" href="#/">◄ KALENDER</a></p>
        </aside>
        <div id="map"></div>
      </div>
    </div>`;
    bindTopbar();

    const map = GameMap.createMap(document.getElementById("map"), CAL.map);
    currentMap = map;
    // Kartet får riktig størrelse etter at layouten har satt seg
    later(() => map.invalidateSize(), 50);

    if (data.status === "done") {
      showResult(map, data.result, data.top, false);
      return;
    }

    const action = document.getElementById("action");
    action.innerHTML = `<div class="guess-box">
      <p class="hint-line blink">KLIKK DER NISSEN ER!</p>
      <p class="hint-line">ETT FORSØK!</p>
      <button class="btn big green" id="guess-btn" disabled>GJETT! ►</button>
    </div>`;
    const btn = document.getElementById("guess-btn");
    const screen = document.querySelector(".day-screen");
    screen.classList.add("guessing");
    let marker = null;
    let armed = false;

    map.on("click", (e) => {
      const pos = e.latlng.wrap();
      if (!marker) {
        marker = L.marker(pos, { icon: GameMap.spriteIcon("target", 3), keyboard: false }).addTo(map);
      } else {
        marker.setLatLng(pos);
      }
      Sound.blip();
      btn.disabled = false;
      armed = false;
      btn.classList.remove("confirm");
      btn.textContent = "GJETT! ►";
    });

    btn.onclick = async () => {
      if (!marker) return;
      if (!armed) {
        armed = true;
        btn.classList.add("confirm");
        btn.textContent = "SIKKER? TRYKK IGJEN!";
        Sound.tick();
        return;
      }
      btn.disabled = true;
      btn.textContent = "SENDER ...";
      const pos = marker.getLatLng();
      try {
        const res = await api(`/api/day/${day}/guess`, { method: "POST", body: { lat: pos.lat, lng: pos.lng } });
        map.off("click");
        marker.remove();
        screen.classList.remove("guessing");
        showResult(map, res.result, res.top, true);
        if (window.innerWidth <= 900) document.getElementById("action").scrollIntoView({ behavior: "smooth" });
        api("/api/me").then((m) => {
          const s = document.querySelector(".topbar .score");
          if (s) s.textContent = pad(m.score);
        }).catch(() => {});
      } catch (err) {
        Sound.error();
        toast(err.message);
        btn.disabled = false;
        armed = false;
        btn.classList.remove("confirm");
        btn.textContent = "GJETT! ►";
        if (err.status === 409) route();
      }
    };
  }

  function rating(score) {
    if (score >= 950) return ["PERFEKT!", "yellow"];
    if (score >= 750) return ["KJEMPEBRA!", "green"];
    if (score >= 450) return ["BRA JOBBA!", "green"];
    if (score >= 150) return ["NESTEN ...", "yellow"];
    return ["AU! BOMMA!", "red"];
  }

  function showResult(map, r, top, animate) {
    const guess = L.latLng(r.guess.lat, r.guess.lng);
    const answer = L.latLng(r.answer.lat, r.answer.lng);
    L.polyline([guess, answer], { color: "#ffd23f", weight: 4, dashArray: "8 8", interactive: false }).addTo(map);
    L.marker(guess, { icon: GameMap.spriteIcon("target", 3), interactive: false }).addTo(map);
    L.marker(answer, { icon: GameMap.spriteIcon("santa", 3, "bottom"), interactive: false, zIndexOffset: 1000 }).addTo(map);
    if (r.distance_km < 0.5) map.setView(answer, Math.min(CAL.map.max_zoom, 14));
    else map.fitBounds(L.latLngBounds([guess, answer]), { padding: [60, 60], maxZoom: 14 });

    const [label, color] = rating(r.score);
    const topRows = (top || []).map((t, i) => `<tr class="${i < 3 ? `r${i + 1}` : ""} ${t.name === playerName ? "me" : ""}">
        <td class="num">${i + 1}.</td><td class="name">${esc(t.name)}</td>
        <td class="num">${pad(t.score, 4)}</td><td class="num dim small">${fmtDistance(t.distance_km)}</td></tr>`).join("");

    document.getElementById("action").innerHTML = `<div class="result-box">
      <p class="rating ${color}">${label}</p>
      <p class="bigscore" id="bigscore">${pad(animate ? 0 : r.score, 4)}</p>
      <dl>
        <dt>AVSTAND</dt><dd>${fmtDistance(r.distance_km)}</dd>
        <dt>POENG</dt><dd>${r.score} / ${r.max_score}</dd>
        ${r.answer_name ? `<dt>NISSEN VAR</dt><dd class="yellow">${esc(r.answer_name)}</dd>` : ""}
      </dl>
      ${r.reveal ? `<p class="reveal">${esc(r.reveal)}</p>` : ""}
      <div class="top5">
        <h2>DAGENS TOPP 5</h2>
        <table class="scores"><tbody>${topRows}</tbody></table>
      </div>
      <p><a class="btn green" href="#/">VIDERE ►</a></p>
    </div>`;

    if (animate) {
      const el = document.getElementById("bigscore");
      const steps = 30;
      let i = 0;
      const id = later(() => {
        i++;
        el.textContent = pad(Math.round((r.score * i) / steps), 4);
        Sound.tick();
        if (i >= steps) {
          clearInterval(id);
          Sound.jingle(r.score >= 450);
        }
      }, 40, true);
    }
  }

  // ------------------------------------------------------------ snø

  function startSnow() {
    const canvas = document.getElementById("snow");
    const ctx = canvas.getContext("2d");
    const SCALE = 4;
    let flakes = [];
    function resize() {
      canvas.width = Math.ceil(window.innerWidth / SCALE);
      canvas.height = Math.ceil(window.innerHeight / SCALE);
      const count = Math.round((canvas.width * canvas.height) / 900);
      flakes = Array.from({ length: count }, () => ({
        x: Math.random() * canvas.width,
        y: Math.random() * canvas.height,
        v: 0.15 + Math.random() * 0.35,
        d: Math.random() * Math.PI * 2,
      }));
    }
    resize();
    window.addEventListener("resize", resize);
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let last = 0;
    function frame(t) {
      requestAnimationFrame(frame);
      if (t - last < 66) return; // ~15 fps for retrofølelse
      last = t;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.fillStyle = "rgba(255,244,232,0.8)";
      for (const f of flakes) {
        f.y += f.v;
        f.d += 0.03;
        const x = Math.round(f.x + Math.sin(f.d) * 1.5);
        if (f.y > canvas.height) { f.y = -1; f.x = Math.random() * canvas.width; }
        ctx.fillRect(x, Math.round(f.y), 1, 1);
      }
    }
    requestAnimationFrame(frame);
  }

  // ------------------------------------------------------------ oppstart

  async function reloadConfig() {
    CFG = await api("/api/config");
    serverOffset = Date.parse(CFG.now) - Date.now();
  }

  async function init() {
    const link = document.createElement("link");
    link.rel = "icon";
    link.href = "data:image/svg+xml," + encodeURIComponent(Sprites.svg("santa", 2));
    document.head.appendChild(link);
    startSnow();
    try {
      await reloadConfig();
    } catch (err) {
      app.innerHTML = `<section class="message panel"><h2>INGEN KONTAKT</h2><p>${esc(err.message)}</p></section>`;
      return;
    }
    window.addEventListener("hashchange", route);
    route();
  }

  init();
})();
