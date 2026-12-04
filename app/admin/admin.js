(function () {
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  let map = null, mapKey = "", taskLayer, clickMarker;
  let selected = new URLSearchParams(location.search).get("kalender") || localStorage.getItem("admin-kalender") || "";

  async function call(path, body) {
    const res = await fetch(path, {
      method: body ? "POST" : "GET",
      headers: { "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    if (res.status === 403) location.reload();  // utlogget – vis innloggingen
    if (!res.ok) throw new Error(data.error || `Feil ${res.status}`);
    return data;
  }

  // Kartet lages på nytt bare når kalenderens kartinnstillinger endres
  function ensureMap(mapCfg) {
    const key = JSON.stringify(mapCfg);
    if (map && key === mapKey) return;
    if (map) { map.remove(); clickMarker = null; }
    mapKey = key;
    map = GameMap.createMap($("finder"), mapCfg);
    taskLayer = L.layerGroup().addTo(map);
    map.on("click", (e) => {
      const p = e.latlng.wrap();
      const txt = `answer: { lat: ${p.lat.toFixed(5)}, lng: ${p.lng.toFixed(5)} }`;
      $("coord").textContent = txt;
      if (navigator.clipboard) navigator.clipboard.writeText(txt).catch(() => {});
      if (!clickMarker) clickMarker = L.marker(p, { icon: GameMap.spriteIcon("target", 3) }).addTo(map);
      else clickMarker.setLatLng(p);
    });
  }

  function renderCalendars(d) {
    const errors = d.errors.length
      ? `<ul class="errors">${d.errors.map((e) => `<li>${esc(e)}</li>`).join("")}</ul>` : "";
    const orphans = d.orphans.length
      ? `<p class="warn">Kontoer i kalendere som ikke finnes lenger: ${d.orphans.map(esc).join(", ")}</p>` : "";
    if (!d.calendars.length) {
      $("calendars").innerHTML = `${errors}<p class="yellow">Ingen kalendere ennå.</p>
        <p class="dim">Lag en mappe i kalendere/ med kalender.yaml og oppgaver.yaml (se eksempel/ i kildekoden).</p>`;
      return;
    }
    $("calendars").innerHTML = `${errors}${orphans}<div class="cal-tabs">${d.calendars.map((c) => `
      <button class="cal-tab ${c.id === selected ? "active" : ""} ${c.active ? "" : "inactive"}" data-cal="${esc(c.id)}">
        ${esc(c.title)}${c.pending ? `<span class="badge">${c.pending}</span>` : ""}<br>
        <span class="dim">${esc(c.id)} · ${c.users} spillere${c.active ? "" : " · STENGT"}</span>
      </button>`).join("")}</div>`;
    document.querySelectorAll("[data-cal]").forEach((b) => {
      b.onclick = () => {
        selected = b.dataset.cal;
        localStorage.setItem("admin-kalender", selected);
        load();
      };
    });
  }

  async function load() {
    $("status").textContent = "laster ...";
    let d;
    try { d = await call(`/api/admin/overview?calendar=${encodeURIComponent(selected)}`); }
    catch (err) { $("status").textContent = err.message; $("content").innerHTML = ""; return; }
    const cal = d.calendar;
    if (cal) selected = cal.id;
    renderCalendars(d);
    $("status").textContent = `Servertid: ${d.now}`;
    if (!cal) { $("content").innerHTML = ""; return; }

    ensureMap(cal.map);
    taskLayer.clearLayers();
    cal.tasks.forEach((t) => {
      L.marker([t.answer.lat, t.answer.lng], {
        icon: L.divIcon({ className: "", html: `<span class="day-icon">${t.day}</span>`, iconSize: null }),
      }).bindTooltip(`${t.day}: ${t.title}`).addTo(taskLayer);
    });

    const days = Array.from({ length: cal.num_days }, (_, i) => i + 1);
    const userRows = cal.users.map((u) => {
      const total = Object.values(u.days).reduce((a, g) => a + g.score, 0);
      return `<tr><td>${esc(u.name)}</td><td>${total}</td>${days.map((n) => {
        const g = u.days[n];
        return g ? `<td class="c hit" data-id="${u.id}" data-name="${esc(u.name)}" data-day="${n}" title="${g.distance_km} km · klikk for å nullstille">${g.score}</td>` : `<td class="c dim">·</td>`;
      }).join("")}</tr>`;
    }).join("");

    // Samme IP på flere kontoer kan bety duplikat (flere nettlesere på samme PC)
    const ipCount = {};
    cal.users.forEach((u) => new Set([u.created_ip, u.last_ip].filter(Boolean)).forEach((ip) => { ipCount[ip] = (ipCount[ip] || 0) + 1; }));
    const ipCell = (ip) => !ip ? `<span class="dim">–</span>`
      : ipCount[ip] > 1 ? `<span class="warn" title="Samme IP som en annen konto">⚠ ${esc(ip)}</span>` : esc(ip);
    const pending = cal.users.filter((u) => !u.verified).length;
    const accountRows = cal.users.map((u) => `<tr>
        <td>${esc(u.name)}</td>
        <td>${u.verified ? `<span class="green">GODKJENT</span>` : `<span class="yellow">VENTER</span>`}</td>
        <td class="code">${esc(u.code)}</td>
        <td>${esc(u.created_at)} UTC</td>
        <td>${ipCell(u.created_ip)}</td>
        <td>${ipCell(u.last_ip)}</td>
        <td>${u.verified
          ? `<button class="btn tiny ghost" data-verify="${u.id}" data-name="${esc(u.name)}" data-v="0">TREKK TILBAKE</button>`
          : `<button class="btn tiny green" data-verify="${u.id}" data-name="${esc(u.name)}" data-v="1">GODKJENN</button>`}
          <button class="btn tiny" data-del="${u.id}" data-name="${esc(u.name)}">SLETT</button></td>
      </tr>`).join("");

    const missing = days.filter((n) => !cal.tasks.some((t) => t.day === n));
    $("content").innerHTML = `
      <div class="panel">
        <h2>${esc(cal.title)}</h2>
        <p>Kalenderkode: ${cal.code ? `<span class="code">${esc(cal.code)}</span>` : `<span class="yellow">INGEN (alle kan bli med)</span>`}
          · mappe: <span class="dim">kalendere/${esc(cal.id)}/</span>
          · ${cal.active ? `<span class="green">AKTIV</span>` : `<span class="warn">STENGT</span>`}</p>
        <p class="dim">År ${cal.year} · lukene åpner kl. ${String(cal.unlock_hour).padStart(2, "0")}:00
          · åpne luker etter dato: ${cal.unlocked}</p>
        ${cal.errors.length ? `<ul class="errors">${cal.errors.map((e) => `<li>${esc(e)}</li>`).join("")}</ul>` : `<p class="green">Ingen feil i kalender.yaml eller oppgaver.yaml</p>`}
      </div>
      <div class="panel">
        <h2>KONTOER (${cal.users.length}${pending ? ` · ${pending} VENTER` : ""})</h2>
        <p class="dim">Spilleren viser deg koden sin. Stemmer navn og kode med personen, trykk GODKJENN.
          Koden trengs også for å logge inn igjen i en ny nettleser – glemmer de den, finner du den her.
          Bare godkjente kontoer kan spille og vises på topplista.</p>
        <div class="tbl-wrap"><table class="adm">
          <tr><th>NAVN</th><th>STATUS</th><th>KODE</th><th>OPPRETTET</th><th>IP (OPPRETTET)</th><th>IP (SIST)</th><th></th></tr>
          ${accountRows}
        </table></div>
      </div>
      <div class="panel">
        <h2>OPPGAVER (${cal.tasks.length}/${cal.num_days})</h2>
        ${missing.length ? `<p class="dim">Mangler: ${missing.join(", ")}</p>` : ""}
        <div class="tbl-wrap"><table class="adm">
          <tr><th>LUKE</th><th>TITTEL</th><th>TYPE</th><th>TEKST</th><th>SVAR</th><th>SKALA</th></tr>
          ${cal.tasks.map((t) => `<tr>
            <td>${t.day}</td><td>${esc(t.title)}</td><td>${esc(t.type)}</td>
            <td><div class="task-text">${esc(t.text)}</div></td>
            <td>${esc(t.answer_name)}<br><span class="dim">${t.answer.lat}, ${t.answer.lng}</span></td>
            <td>${t.scale_km} km<br><span class="dim">full: ${t.perfect_km} km</span></td>
          </tr>`).join("")}
        </table></div>
      </div>
      <div class="panel">
        <h2>POENG</h2>
        <p class="dim">Klikk på en poengsum for å nullstille den luka for spilleren.</p>
        <div class="tbl-wrap"><table class="adm">
          <tr><th>NAVN</th><th>SUM</th>${days.map((n) => `<th>${n}</th>`).join("")}</tr>
          ${userRows}
        </table></div>
      </div>`;

    document.querySelectorAll("[data-del]").forEach((b) => {
      b.onclick = async () => {
        if (!confirm(`Slette ${b.dataset.name} og alle poengene?`)) return;
        await call("/api/admin/delete-user", { id: Number(b.dataset.del) });
        load();
      };
    });
    document.querySelectorAll("[data-verify]").forEach((b) => {
      b.onclick = async () => {
        const on = b.dataset.v === "1";
        if (!on && !confirm(`Trekke tilbake godkjenningen for ${b.dataset.name}? Spilleren kan ikke spille før du godkjenner igjen.`)) return;
        await call("/api/admin/verify", { id: Number(b.dataset.verify), verified: on });
        load();
      };
    });
    document.querySelectorAll("td.hit").forEach((td) => {
      td.onclick = async () => {
        if (!confirm(`Nullstille luke ${td.dataset.day} for ${td.dataset.name}?`)) return;
        await call("/api/admin/reset-guess", { id: Number(td.dataset.id), day: Number(td.dataset.day) });
        load();
      };
    });
  }

  $("load").onclick = load;
  load();
})();
