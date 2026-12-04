// OEW demo viewer. Talks only to the backend's public API (/api/v1) and telemetry WebSocket.
// Everything shown is offline simulation; labels come from the backend responses.

const API = "/api/v1";
const $ = (id) => document.getElementById(id);
const S = {
  depots: [], incidents: [], plan: null, mission: null, ws: null, trail: [], covered: null,
  scenario: null, hotspots: [], lastTel: null, speed: 60, covTimer: null, view: null,
  // terrain tab
  dem: null, examples: null, example: null, custom: null, keepOut: null, geofences: null, obstacles: null,
  // drone-ops tab
  sorties: null,
};
const SORTIE_COLORS = ["#2f9e5b", "#1f78b4", "#e6a100", "#8e44ad", "#d35400", "#16a085", "#c0392b", "#2c3e50"];
const SPEEDS = [1, 10, 60, 300, 1000];

// ------------------------------------------------------------------ helpers
async function call(method, path, body) {
  const r = await fetch(API + path, {
    method, headers: body !== undefined ? { "Content-Type": "application/json" } : {},
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  const data = await r.json().catch(() => null);
  if (!r.ok) {
    const msg = data && data.code ? `${data.code}: ${data.message}` : `HTTP ${r.status}`;
    log(`${method} ${path} → ${msg}`, "err");
    const e = new Error(msg); e.data = data; throw e;
  }
  return data;
}
function log(text, cls = "") {
  const li = document.createElement("li");
  li.textContent = `${new Date().toLocaleTimeString()}  ${text}`;
  if (cls) li.className = cls;
  $("log").prepend(li);
  while ($("log").children.length > 200) $("log").lastChild.remove();
}
const fmt = (v, d = 1, unit = "") => (v === null || v === undefined ? "—" : `${Number(v).toFixed(d)}${unit}`);
// never display 100.0 % while a gap remains (the backend never rounds coverage up either)
const pct = (f) => (f === null || f === undefined ? "—" : f < 1 && 100 * f >= 99.95 ? "99.9+ %" : `${(100 * f).toFixed(1)} %`);
const mins = (s) => (s === null || s === undefined ? "—" : `${(s / 60).toFixed(1)} min`);
function badge(status) {
  const cls = /INFEASIBLE|NO_GO|FAILURE|ABORT|NO_MODELED_RETURN/.test(status) ? "b-bad"
    : /FEASIBLE|_GO$|COMPLETED|FULL_COVERAGE|GO_WINDOW_FOUND|RETURN_TO_BASE/.test(status) ? "b-ok" : "b-unk";
  return `<span class="badge ${cls}">${status}</span>`;
}
// compact status badge for narrow tables (same colours as badge())
const sbadge = (st) => badge(st).replace(/>SIMULATION_([A-Z]+)</, ">$1<");
const codes = (a) => (a && a.length ? `<div class="codes">${a.join(" · ")}</div>` : "");
const esc = (s) => String(s).replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));

// ------------------------------------------------------------------ map (local equirectangular)
const W = 900, H = 560, PAD = 40;
function fitView(points) {
  let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
  for (const [lon, lat] of points) { x0 = Math.min(x0, lon); x1 = Math.max(x1, lon); y0 = Math.min(y0, lat); y1 = Math.max(y1, lat); }
  const lat0 = (y0 + y1) / 2, k = Math.cos((lat0 * Math.PI) / 180);
  const wx = Math.max((x1 - x0) * k, 1e-4), wy = Math.max(y1 - y0, 1e-4);
  const sc = Math.min((W - 2 * PAD) / wx, (H - 2 * PAD) / wy);
  const ox = (W - wx * sc) / 2, oy = (H - wy * sc) / 2;
  S.view = { x0, y1, k, sc, ox, oy, mPerUnit: 111320 };
}
function px(lon, lat) {
  const v = S.view;
  return [v.ox + (lon - v.x0) * v.k * v.sc, v.oy + (v.y1 - lat) * v.sc];
}
function ringPath(ring) { return ring.map(([lo, la], i) => `${i ? "L" : "M"}${px(lo, la).map((n) => n.toFixed(1)).join(",")}`).join("") + "Z"; }
function geomPath(g) {
  if (!g) return "";
  const polys = g.type === "Polygon" ? [g.coordinates] : g.type === "MultiPolygon" ? g.coordinates : [];
  return polys.map((p) => p.map(ringPath).join("")).join("");
}
function routePoints(route) {
  // straight legs; TURN segments are semicircles (+1 clockwise) between start and end
  const pts = [];
  for (const s of route.segments) {
    const a = [s.start.lon, s.start.lat], b = [s.end.lon, s.end.lat];
    if (s.kind === "TURN" && (s.turn_direction === 1 || s.turn_direction === -1)) {
      const k = Math.cos((a[1] * Math.PI) / 180);
      const cx = (a[0] + b[0]) / 2, cy = (a[1] + b[1]) / 2;
      const ax = (a[0] - cx) * k, ay = a[1] - cy, r = Math.hypot(ax, ay), a0 = Math.atan2(ay, ax);
      for (let i = 0; i <= 16; i++) {
        const t = a0 - s.turn_direction * Math.PI * (i / 16);
        pts.push([cx + (r * Math.cos(t)) / k, cy + r * Math.sin(t)]);
      }
    } else { pts.push(a, b); }
  }
  return pts;
}
function currentIncident() { return S.incidents.find((i) => i.incident_id === $("incident").value); }
function currentDepot() { return S.depots.find((d) => d.depot_id === $("depot").value); }
function incidentGeometry() {
  if (S.custom) return S.custom.geometry;
  const scnGeom = S.scenario && S.scenario.footprint;
  return scnGeom || currentIncident().geometry;
}
function refit() {
  const inc = incidentGeometry(), dep = currentDepot();
  const pts = [[dep.lon, dep.lat]];
  const rings = inc.type === "Polygon" ? inc.coordinates : inc.coordinates.flat();
  rings.forEach((r) => pts.push(...r));
  if (S.mission) pts.push(...routePoints(S.mission.route));
  else if (S.plan && S.plan.route) pts.push(...routePoints(S.plan.route));
  if (S.sorties) for (const s of S.sorties.sorties) if (s.route) pts.push(...routePoints(s.route));
  fitView(pts);
}
function draw() {
  if (!S.view) return;
  const inc = incidentGeometry(), dep = currentDepot();
  const parts = [];
  if (S.dem && S.custom) parts.push(demCells());
  if (S.geofences) {
    for (const f of S.geofences.features) {
      parts.push(`<path d="${geomPath(f.geometry)}" fill="rgba(122,46,142,.06)" stroke="#7a2e8e" stroke-width="1.5" stroke-dasharray="6 4"><title>${esc(f.properties.zone_id)} ${esc(f.properties.name)} (protected zone)</title></path>`);
      const c = f.geometry.coordinates[0][0], [x, y] = px(c[0], c[1]);
      if (x > 0 && x < W && y > 0 && y < H) parts.push(`<text x="${x + 4}" y="${y - 4}" font-size="11" fill="#7a2e8e">${esc(f.properties.zone_id)}</text>`);
    }
  }
  if (S.keepOut) parts.push(`<path d="${geomPath(S.keepOut)}" fill="url(#hatch)" stroke="#b3362d" stroke-width="1"/>`);
  parts.push(`<path d="${geomPath(inc)}" fill="rgba(224,122,31,.18)" stroke="#e07a1f" stroke-width="2"/>`);
  if (S.covered) parts.push(`<path d="${geomPath(S.covered)}" fill="rgba(47,158,91,.55)" stroke="none"/>`);
  if (S.sorties) parts.push(sortieLayers());
  const route = S.mission ? S.mission.route : S.plan && S.plan.route;
  if (route) {
    const d = routePoints(route).map((p, i) => `${i ? "L" : "M"}${px(...p).map((n) => n.toFixed(1)).join(",")}`).join("");
    parts.push(`<path d="${d}" fill="none" stroke="#1f5f8b" stroke-width="1.4" stroke-dasharray="5 4" opacity=".8"/>`);
  }
  if (S.trail.length > 1) {
    const d = S.trail.map((p, i) => `${i ? "L" : "M"}${px(...p).map((n) => n.toFixed(1)).join(",")}`).join("");
    parts.push(`<path d="${d}" fill="none" stroke="#111" stroke-width="2"/>`);
  }
  for (const h of S.hotspots) {
    const [x, y] = px(h.lon, h.lat);
    parts.push(`<circle cx="${x}" cy="${y}" r="7" fill="#d0261b" opacity=".85"><title>${esc(h.hotspot_id)} (SYNTHETIC)</title></circle>`);
  }
  for (const d of S.depots) {
    const [x, y] = px(d.lon, d.lat);
    if (x < -50 || x > W + 50 || y < -50 || y > H + 50) continue;
    parts.push(`<rect x="${x - 7}" y="${y - 7}" width="14" height="14" fill="#1d2326"/>`,
      `<text x="${x + 11}" y="${y + 4}" font-size="13" font-weight="600">${esc(d.depot_id)}</text>`);
  }
  const t = S.lastTel;
  if (t) {
    const [x, y] = px(t.lon, t.lat), deg = ((t.course_rad || 0) * 180) / Math.PI;
    parts.push(`<g transform="translate(${x},${y}) rotate(${deg})"><path d="M0,-11 L7,8 L0,4 L-7,8Z" fill="#7a2e8e" stroke="#fff" stroke-width="1.5"/></g>`);
  }
  // scale bar
  const v = S.view, metersPerPx = 111320 / v.sc;
  const nice = [100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000].find((m) => m / metersPerPx > 80) || 50000;
  const bw = nice / metersPerPx;
  parts.push(`<g transform="translate(${W - bw - 24},${H - 22})"><rect width="${bw}" height="5" fill="#1d2326"/>
    <text y="-5" font-size="12">${nice >= 1000 ? nice / 1000 + " km" : nice + " m"}</text></g>`,
  `<g transform="translate(${W - 26},34)"><path d="M0,-16 L6,4 L0,0 L-6,4Z" fill="#1d2326"/><text x="-4" y="18" font-size="12">N</text></g>`);
  const defs = `<defs><pattern id="hatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
    <rect width="8" height="8" fill="rgba(179,54,45,.12)"/><line x1="0" y1="0" x2="0" y2="8" stroke="#b3362d" stroke-width="2" opacity=".55"/></pattern></defs>`;
  $("map").innerHTML = defs + parts.join("");
  drawProfile();
}
function demColor(z) {
  // low green -> ochre -> brown -> grey-white
  const stops = [[0, [196, 220, 178]], [300, [222, 214, 160]], [700, [196, 160, 110]], [1200, [150, 112, 84]], [2000, [235, 235, 235]]];
  let i = 0;
  while (i < stops.length - 2 && z > stops[i + 1][0]) i++;
  const [z0, c0] = stops[i], [z1, c1] = stops[i + 1], t = Math.max(0, Math.min(1, (z - z0) / (z1 - z0)));
  return `rgb(${c0.map((v, k) => Math.round(v + (c1[k] - v) * t)).join(",")})`;
}
function demCells() {
  const d = S.dem, s = d.spacing_deg, out = [];
  for (let j = 0; j < d.ny; j++) {
    for (let i = 0; i < d.nx; i++) {
      const z = d.elevations_m[j][i];
      const lon = d.bbox[0] + i * s, lat = d.bbox[1] + j * s;
      const [xa, ya] = px(lon - s / 2, lat + s / 2), [xb, yb] = px(lon + s / 2, lat - s / 2);
      if (xb < 0 || xa > W || yb < 0 || ya > H) continue;
      out.push(`<rect x="${xa.toFixed(1)}" y="${ya.toFixed(1)}" width="${(xb - xa + 0.6).toFixed(1)}" height="${(yb - ya + 0.6).toFixed(1)}" fill="${z === null ? "#999" : demColor(z)}"><title>${z === null ? "no data" : Math.round(z) + " m"}</title></rect>`);
    }
  }
  return `<g opacity=".85">${out.join("")}</g>`;
}

// ------------------------------------------------------------------ telemetry panel
function showTelemetry(t) {
  S.lastTel = t;
  const cells = [
    ["State", t.state], ["Sim time", t.sim_time.slice(11, 19) + "Z"], ["Elapsed", mins(t.elapsed_s)],
    ["Segment", t.segment_kind || "—"], ["Ground speed", fmt(t.speed_ms, 1, " m/s")],
    ["Battery", t.battery_pct === null ? "UNKNOWN" : fmt(t.battery_pct, 1, " %")],
    ["Energy", t.energy_remaining_wh === null ? "not modelled" : fmt(t.energy_remaining_wh, 0, " Wh")],
    ["Coverage", pct(t.coverage_fraction)], ["Distance flown", fmt(t.distance_flown_m / 1000, 2, " km")],
    ["Sequence", `${t.run}:${t.sequence}`], ["Mission", t.mission_id.slice(0, 18)], ["Speed ×", S.speed],
  ];
  if (t.altitude_amsl_m !== null && t.altitude_amsl_m !== undefined) {
    cells.splice(5, 0, ["Altitude AMSL", fmt(t.altitude_amsl_m, 0, " m")], ["Ground (DEM)", fmt(t.ground_elevation_m, 0, " m")]);
  }
  $("tel").innerHTML = cells.map(([k, v]) => `<div>${k}<b>${esc(v)}</b></div>`).join("");
  $("tel-class").textContent = t.data_classification;
  $("cov-bar").style.width = `${100 * (t.coverage_fraction || 0)}%`;
  $("bat-bar").style.width = `${t.battery_pct || 0}%`;
}
async function refreshCoverage() {
  if (!S.mission) return;
  try {
    const c = await call("GET", `/missions/${S.mission.mission_id}/coverage`);
    S.covered = c.geometry;
    draw();
  } catch (e) { /* logged */ }
}

// ------------------------------------------------------------------ mission + websocket
function setMissionButtons(state) {
  const active = ["OUTBOUND", "SURVEY", "RETURN"].includes(state);
  $("btn-rtb").disabled = !(active || state === "PAUSED");
  $("btn-start").disabled = state !== "PLANNED";
  $("btn-pause").disabled = !active;
  $("btn-resume").disabled = state !== "PAUSED";
  $("btn-abort").disabled = !(active || state === "PAUSED");
  $("btn-restart").disabled = !state || state === "PLANNED";
}
function useMission(view, { keepTrail = false } = {}) {
  S.mission = view.mission;
  S.sorties = null;
  S.speed = view.speed;
  if (!keepTrail) { S.trail = []; S.covered = null; }
  markSpeed();
  refit();
  showTelemetry(view.latest);
  setMissionButtons(view.state);
  draw();
}
function connectWS(missionId, since = 0) {
  if (S.ws) { S.ws.onclose = null; S.ws.close(); }
  const proto = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${proto}://${location.host}${API}/missions/${missionId}/telemetry/ws?since=${since}`);
  S.ws = ws;
  let successor = null;
  ws.onmessage = async (ev) => {
    const m = JSON.parse(ev.data);
    if (m.type === "telemetry") {
      const t = m.data;
      S.trail.push([t.lon, t.lat]);
      showTelemetry(t);
      setMissionButtons(t.state);
      draw();
    } else if (m.type === "hello") {
      log(`WS hello: ${m.mission_id.slice(0, 18)} run ${m.run} state ${m.state} (${m.data_classification})`, "ws");
    } else if (m.type === "speed") {
      S.speed = m.speed; markSpeed(); log(`WS speed → ×${m.speed}`, "ws");
    } else if (m.type === "restart") {
      S.trail = []; S.covered = null; log(`WS restart: run ${m.run}`, "ws");
    } else if (m.type === "revision") {
      log(`WS revision: mission re-evaluated under ${m.revision_id} (new run ${m.run})`, "ws");
    } else if (m.type === "successor") {
      successor = m.mission_id; log(`WS successor: replanned mission ${m.mission_id.slice(0, 18)} continues the flight`, "ws");
    } else if (m.type === "end") {
      log(`WS end: ${m.state}`, "ws");
      await refreshCoverage();
      if (successor) {
        const v = await call("GET", `/missions/${successor}`);
        useMission(v, { keepTrail: true });
        if (S.scenario) S.scenario.missions.add(successor);
        connectWS(successor, 0);
      }
    } else if (m.type === "error") {
      log(`WS error ${m.code}: ${m.message}`, "err");
    }
  };
  ws.onclose = (e) => { if (e.code !== 1000) log(`WS closed (${e.code})`, e.code >= 4000 ? "err" : "ws"); };
}
function markSpeed() {
  for (const b of document.querySelectorAll(".speeds button")) b.classList.toggle("on", Number(b.dataset.s) === S.speed);
}
function sendSpeed(s) {
  if (S.ws && S.ws.readyState === WebSocket.OPEN) S.ws.send(JSON.stringify({ type: "set_speed", speed: s }));
  else if (S.mission) call("POST", `/missions/${S.mission.mission_id}/speed`, { speed: s }).then((v) => { S.speed = v.speed; markSpeed(); });
}
async function command(name) {
  if (!S.mission) return;
  const v = await call("POST", `/missions/${S.mission.mission_id}/${name}`);
  log(`${name} → ${v.state}`);
  setMissionButtons(v.state);
  if (name === "restart") { S.trail = []; S.covered = null; showTelemetry(v.latest); draw(); }
}
async function startLive() {
  const id = S.mission.mission_id;
  connectWS(id, 0);
  await new Promise((r) => setTimeout(r, 150));
  const v = await call("POST", `/missions/${id}/start`, { realtime: true });
  log(`start (real-time runner, ×${v.speed}) → ${v.state}`);
  clearInterval(S.covTimer);
  S.covTimer = setInterval(refreshCoverage, 1000);
}

// ------------------------------------------------------------------ tab 1: plan & fly
function overridesFor(depotId) {
  if (!$("assume").checked) return {};
  return { [depotId]: { available: true, battery_pct: Number($("battery").value) } };
}
function wxId() { return $("wx").value || undefined; }
function renderPlan(res) {
  const s = res.selected;
  if (!s) { $("plan-out").innerHTML = "No candidate."; return; }
  const f = s.feasibility || {}, wq = f.weather_quality || {};
  $("plan-out").className = "card";
  $("plan-out").innerHTML = `
    <div>${badge(s.feasibility_status)} ${badge(s.decision)} <span class="badge b-sim">${res.data_classification}</span></div>
    <table>
      <tr><td>Candidate</td><td>${esc(s.candidate_id)} (${s.orientation_deg}°, ${res.candidates.length} tried)</td></tr>
      <tr><td>Coverage</td><td>${pct(s.coverage_fraction)} ${s.partial ? "(partial plan: budget-limited)" : ""} · gaps ${s.gap_count}</td></tr>
      <tr><td>Duration</td><td>${mins(s.total_duration_s)} · ${fmt(s.total_distance_m / 1000, 1, " km")}</td></tr>
      <tr><td>Lines</td><td>${s.line_count} lines · spacing ${fmt(s.line_spacing_m, 0, " m")}</td></tr>
      <tr><td>Battery margin</td><td>${f.battery ? mins(f.battery.margin_s) : "—"}</td></tr>
      <tr><td>Energy</td><td>${s.energy_wh === null ? "not modelled (no Wh model supplied)" : fmt(s.energy_wh, 0, " Wh")}</td></tr>
      <tr><td>Wind source</td><td>${esc((wq.grid_ids || []).join(", ") || "—")}<br>max ${fmt(wq.max_wind_speed_ms, 1, " m/s")}, age ≤ ${mins(wq.max_age_s)}</td></tr>
    </table>
    ${codes(s.reason_codes)}${codes(wq.flags)}`;
}
async function plan() {
  const dep = $("depot").value;
  const body = { incident_id: $("incident").value, depot_id: dep, overrides: overridesFor(dep) };
  if (wxId()) body.weather_snapshot_id = wxId();
  $("plan-out").textContent = "Planning…";
  const res = await call("POST", "/coverage/plan", body);
  S.plan = res.selected; S.mission = null; S.trail = []; S.covered = res.covered_geometry; S.lastTel = null; S.sorties = null;
  if (S.ws) { S.ws.onclose = null; S.ws.close(); S.ws = null; }
  setMissionButtons(null);
  renderPlan(res);
  log(`coverage plan: ${res.selected.feasibility_status} / ${res.selected.decision}, ${pct(res.selected.coverage_fraction)}`);
  refit(); draw();
}
async function createMission() {
  const dep = $("depot").value;
  const body = { incident_id: $("incident").value, depot_id: dep, simulation: { speed: S.speed || 60, tick_wall_s: 0.05 } };
  if ($("assume").checked) body.overrides = { available: true, battery_pct: Number($("battery").value) };
  if (wxId()) body.weather_snapshot_id = wxId();
  let v = await call("POST", "/missions", body);
  if (v.state !== "PLANNED") v = await call("POST", `/missions/${v.mission.mission_id}/restart`);
  log(`mission ${v.mission.mission_id.slice(0, 18)}: ${v.mission.feasibility.status} / ${v.mission.feasibility.decision}`);
  useMission(v);
  if (v.mission.feasibility.status !== "SIMULATION_FEASIBLE") log("start will be refused: the simulated launch gate needs SIMULATION_FEASIBLE", "err");
}
async function fetchOpenMeteo() {
  $("om-status").textContent = "Fetching hourly wind for depots + incident centres…";
  try {
    const s = await call("POST", "/weather/open-meteo/snapshots", {});
    $("om-status").innerHTML = `Snapshot <b>${s.snapshot_id}</b>: ${s.points.length} points, ${s.start_date} → ${s.end_date},
      ${s.data_classification} (model output, not observation).`;
    await loadSnapshots(s.snapshot_id);
    log(`Open-Meteo snapshot ${s.snapshot_id} (${s.points.length} points)`);
  } catch (e) { $("om-status").textContent = `Failed: ${e.message}`; }
}
async function loadSnapshots(select) {
  const list = await call("GET", "/weather/snapshots");
  $("wx").innerHTML = `<option value="">Baseline B grid (ESTIMATED)</option>` +
    list.map((s) => `<option value="${s.snapshot_id}">Open-Meteo ${s.snapshot_id} (${s.data_classification})</option>`).join("");
  if (select) $("wx").value = select;
}

// ------------------------------------------------------------------ tab 2: scenario
const EV_FIELDS = {
  WIND_VECTOR_CHANGE: [["wind_speed_ms", "Wind speed (m/s)", 9], ["wind_from_deg", "Wind FROM (°)", 90]],
  GUST_CHANGE: [["gust_ms", "Gust (m/s)", 14]],
  DEPOT_OPERATIONAL_LIMIT_CHANGE: [["return_reserve_fraction", "Return reserve fraction", 0.6]],
  BATTERY_STATE_CHANGE: [["battery_pct", "Battery of the running mission (%)", 25]],
  DEPOT_AVAILABILITY_CHANGE: [["available", "Available (true/false)", "false"]],
  NEW_HOTSPOT: [["hotspot_id", "Hotspot id", "H-DEMO-1"]],
};
function renderEvFields() {
  $("ev-fields").innerHTML = EV_FIELDS[$("ev-type").value]
    .map(([k, label, v]) => `<label>${label}<input data-k="${k}" value="${v}"></label>`).join("");
}
function evPayload() {
  const type = $("ev-type").value, p = {};
  for (const inp of $("ev-fields").querySelectorAll("input")) {
    const k = inp.dataset.k, v = inp.value.trim();
    p[k] = k === "hotspot_id" ? v : k === "available" ? v === "true" : Number(v);
  }
  if (type.startsWith("DEPOT")) p.depot_id = $("depot").value;
  if (type === "BATTERY_STATE_CHANGE") {
    if (!S.mission) throw new Error("start a scenario mission first");
    p.mission_id = S.mission.mission_id;
  }
  if (type === "NEW_HOTSPOT") {
    const ring = currentIncident().geometry.coordinates[0];
    p.lon = ring.reduce((a, c) => a + c[0], 0) / ring.length; p.lat = ring.reduce((a, c) => a + c[1], 0) / ring.length;
    p.lon = Number(p.lon.toFixed(5)); p.lat = Number(p.lat.toFixed(5));
  }
  return { event_type: type, payload: p, provenance: "demo-viewer" };
}
function renderScenario(v) {
  const k9 = `M9:coverage:${$("incident").value}:${$("depot").value}`, o = v.outputs[k9] || {};
  $("scn-out").className = "card";
  $("scn-out").innerHTML = `
    <table><tr><td>Scenario</td><td><b>${esc(v.scenario.scenario_id)}</b> · current ${esc(v.current_revision.revision_id)}</td></tr>
    <tr><td>Events</td><td>${v.scenario.events.map((e) => `${e.event_id} ${e.event_type}`).join("<br>")}</td></tr>
    <tr><td>Coverage output</td><td>${o.status ? badge(o.status) + " " + badge(o.decision) : "—"} ${pct(o.coverage_fraction)}</td></tr>
    <tr><td>Missions</td><td>${v.missions.length}</td></tr>
    ${v.origin ? `<tr><td>Loaded</td><td>${esc(JSON.stringify(v.origin.loaded_from))}, ${v.origin.verified_revisions} revisions verified</td></tr>` : ""}</table>`;
}
async function refreshScenario() {
  const v = await call("GET", `/scenarios/${S.scenario.id}`);
  renderScenario(v);
  return v;
}
function scenarioReady(id) {
  S.scenario = { id, missions: new Set(), footprint: null };
  for (const b of ["btn-scn-mission", "btn-inject", "btn-diff", "btn-replay", "btn-save"]) $(b).disabled = false;
}
async function createScenario() {
  const id = $("scn-id").value.trim();
  const ready = [
    { event_type: "DEPOT_AVAILABILITY_CHANGE", payload: { depot_id: $("depot").value, available: true }, provenance: "demo-viewer" },
    { event_type: "BATTERY_STATE_CHANGE", payload: { depot_id: $("depot").value, battery_pct: 100 }, provenance: "demo-viewer" },
  ];
  const v = await call("POST", "/scenarios", { scenario_id: id, targets: [{ incident_id: $("incident").value, depot_id: $("depot").value }], events: ready });
  scenarioReady(id); S.hotspots = [];
  renderScenario(v);
  log(`scenario ${id} created at ${v.current_revision.revision_id}`);
  $("scn-id").value = id.replace(/(\d+)$/, (n) => String(Number(n) + 1));
}
async function scenarioMission() {
  let v = await call("POST", `/scenarios/${S.scenario.id}/missions`, {
    incident_id: $("incident").value, depot_id: $("depot").value, simulation: { speed: S.speed || 60, tick_wall_s: 0.05 },
  });
  S.scenario.missions.add(v.mission.mission_id);
  if (v.state !== "PLANNED" && v.state !== "PAUSED" && !["OUTBOUND", "SURVEY", "RETURN"].includes(v.state)) {
    v = await call("POST", `/missions/${v.mission.mission_id}/restart`);   // same inputs → same mission: fly it again
  }
  log(`scenario mission ${v.mission.mission_id.slice(0, 18)} under ${v.mission.revision_id}: ${v.mission.feasibility.status}`);
  useMission(v);
  if (v.state === "PLANNED") await startLive();
  await refreshScenario();
}
async function inject() {
  let body;
  try { body = evPayload(); } catch (e) { log(e.message, "err"); return; }
  const r = await call("POST", `/scenarios/${S.scenario.id}/events`, body);
  const rev = r.revision, eff = rev.mission_effects || [];
  if (body.event_type === "NEW_HOTSPOT") S.hotspots.push(body.payload);
  const effHtml = eff.map((e) => {
    if (e.action === "REPLANNED") {
      const rp = e.replanning;
      const opts = rp.options.map((o) => `<tr><td>${o.kind}</td><td>${badge(o.status)} cov ${pct(o.total_coverage_fraction)} · ${mins(o.duration_s)}${o.kind === rp.selected_option ? " ◀ selected" : ""}</td></tr>`).join("");
      return `<div><b>In-flight replanning</b>: ${badge(rp.outcome)} parent → ${rp.parent_state_after}
        <br>position ${fmt(rp.position && rp.position.lon, 4)}, ${fmt(rp.position && rp.position.lat, 4)} · battery ${fmt(rp.battery_pct, 1, " %")} · kept ${fmt(rp.preserved_covered_area_m2 / 1e4, 1, " ha")}</div>
        <table>${opts}</table><div class="hint">${esc(rp.comparison_method.join(" → "))}</div>`;
    }
    if (e.action === "LAUNCH_GATE_REEVALUATED") return `<div><b>Launch gate</b>: ${badge(e.status)} ${badge(e.simulated_launch_decision)} ${e.launch_blocked ? "start refused" : ""}</div>`;
    return `<div><b>${e.action}</b> ${esc(e.reason || "")}</div>`;
  }).join("");
  $("ev-out").className = "card";
  $("ev-out").innerHTML = `<div>${esc(r.event.event_id)} ${esc(r.event.event_type)} <span class="badge b-sim">${r.event.data_classification}</span> → <b>${esc(rev.revision_id)}</b></div>
    <table><tr><td>Recalculated</td><td>${rev.recalculated_outputs.length ? rev.recalculated_outputs.join("<br>") : "none"}</td></tr>
    <tr><td>Carried over</td><td>${rev.carried_over_outputs.length}</td></tr>
    <tr><td>Unsupported</td><td>${rev.unsupported_outputs.join(", ") || "—"}</td></tr></table>${effHtml}`;
  log(`event ${r.event.event_id} ${r.event.event_type} → ${rev.revision_id} (${eff.length} mission effect(s))`);
  await refreshScenario();
  draw();
}
function val(v) { return v === null || v === undefined ? "—" : typeof v === "object" ? JSON.stringify(v) : String(v); }
async function diff() {
  const d = await call("GET", `/scenarios/${S.scenario.id}/diff`);
  const ins = d.inputs.map((i) => `<div class="diff-row"><div class="k">${esc(i.field)} (${i.change})</div>
    <span class="codes">${esc(val(i.before))}</span><span class="arrow">→</span><span class="codes">${esc(val(i.after))}</span></div>`).join("");
  const outs = d.outputs.map((o) => `<div class="diff-row"><div class="k">${esc(o.key)} — ${o.changed ? "changed" : o.recomputed ? "recomputed, unchanged" : "carried over"}</div>
    ${o.changed_fields.filter((f) => f !== "reason_codes").map((f) => `<div class="codes">${f}: ${esc(val(o.before[f]))} → ${esc(val(o.after[f]))}</div>`).join("")}</div>`).join("");
  $("diff-out").className = "card";
  $("diff-out").innerHTML = `<div><b>${d.before_revision_id} → ${d.after_revision_id}</b> · events ${d.events_between.map((e) => e.event_id + " " + e.event_type).join(", ")}</div>
    <div class="hint">${d.summary.input_changes} input change(s) · ${d.summary.outputs_changed} output(s) changed · ${d.summary.outputs_carried_over} carried over</div>
    <h3>Inputs</h3>${ins || "none"}<h3>Outputs</h3>${outs}`;
}
async function replay() {
  const r = await call("POST", `/scenarios/${S.scenario.id}/replay`);
  log(`replay ${r.scenario_id}: ${r.revisions} revisions, equivalent = ${r.equivalent}`);
  $("diff-out").className = "card";
  $("diff-out").innerHTML = `Replay from the baseline: <b>${r.revisions}</b> revisions recomputed, ${r.equivalent ? badge("SIMULATION_FEASIBLE").replace("SIMULATION_FEASIBLE", "IDENTICAL") : badge("MISMATCH")}`;
}
async function save() {
  try {
    const r = await call("POST", `/scenarios/${S.scenario.id}/save`, { overwrite: true });
    $("save-out").className = "card";
    $("save-out").innerHTML = `Saved <b>${r.file}</b>: ${r.events} events, ${r.revisions} revisions, ${r.bytes} bytes<br><span class="codes">sha256 ${r.sha256}</span>
      <div class="hint">Not saved: ${r.not_saved.join(", ")}</div>`;
  } catch (e) { $("save-out").textContent = e.message; }
}
async function listSaved() {
  const l = await call("GET", "/scenarios/saved");
  $("save-out").className = "card";
  $("save-out").innerHTML = l.length ? l.map((f) => `${f.file} (${f.bytes} bytes)`).join("<br>") : "No saved files.";
}
async function load() {
  const id = $("scn-id").value.trim();    // loads data/scenarios/<Scenario id>.json
  try {
    const v = await call("POST", `/scenarios/saved/${encodeURIComponent(id)}/load`);
    scenarioReady(id); renderScenario(v);
    $("save-out").className = "card";
    $("save-out").innerHTML = `Loaded <b>${id}</b>: ${v.origin.verified_revisions} revisions replayed and verified (hash match).`;
  } catch (e) { $("save-out").className = "card"; $("save-out").textContent = `Refused — ${e.message}`; }
}

// ------------------------------------------------------------------ tab 3: real terrain
async function loadDem() {
  const doc = await call("GET", "/terrain/examples");
  const s = await call("POST", `/terrain/snapshots/bundled/${doc.terrain_snapshot.bundled_name}`);
  S.dem = await call("GET", `/terrain/snapshots/${s.snapshot_id}?include_grid=true`);
  S.examples = doc;
  $("dem-out").className = "card";
  $("dem-out").innerHTML = `<b>${s.snapshot_id}</b> · ${s.nx}×${s.ny} nodes every ${s.spacing_deg}° ·
    ${fmt(s.min_elevation_m, 0)}–${fmt(s.max_elevation_m, 0)} m · missing ${s.missing_points}
    <span class="badge b-sim">${s.data_classification}</span><div class="codes">${esc(s.source)} · fetched ${esc(s.fetched_at_original || "")}</div>`;
  $("examples").innerHTML = doc.examples.map((e) => `<button class="example" data-ex="${e.id}">
    <b>${esc(e.id)}</b> ${esc(e.title)}<span>${esc(e.story)}</span></button>`).join("");
  log(`terrain ${s.snapshot_id} loaded (${s.nx * s.ny} real DEM nodes); ${doc.examples.length} examples`);
}
function exampleBody() {
  const ex = S.example, req = JSON.parse(JSON.stringify(ex.request));
  const fc = {};
  if ($("ter-on").checked) {
    fc.terrain = { snapshot_id: S.dem.snapshot_id, ceiling_amsl_m: Number($("ter-ceiling").value), height_agl_m: Number($("ter-agl").value) };
  }
  if ($("gf-on").checked) fc.geofences_as_keep_out = true;
  req.feasibility_config = fc;
  return req;
}
async function pickExample(id) {
  const ex = S.examples.examples.find((e) => e.id === id);
  S.example = ex;
  for (const b of document.querySelectorAll(".example")) b.classList.toggle("on", b.dataset.ex === id);
  const fc = ex.request.feasibility_config || {};
  $("ter-on").checked = !!fc.terrain;
  if (fc.terrain) { $("ter-ceiling").value = fc.terrain.ceiling_amsl_m; $("ter-agl").value = fc.terrain.height_agl_m || 120; }
  $("gf-on").checked = !!fc.geofences_as_keep_out;
  $("depot").value = ex.request.depot_id;
  const geometry = ex.request.incident_geometry || S.incidents.find((i) => i.incident_id === ex.request.incident_id).geometry;
  S.custom = { geometry, label: ex.id };
  $("btn-ter-plan").disabled = false;
  await terrainPlan();
}
function renderTerrain(res, err) {
  const ex = S.example;
  const expect = ex.expect.http_status ? `HTTP ${ex.expect.http_status} ${ex.expect.reason}` : `${ex.expect.status} · ${ex.expect.codes.join(", ")}`;
  $("ter-out").className = "card";
  if (err) {
    const d = err.data || {};
    $("ter-out").innerHTML = `<div>${badge("PLANNING_REFUSED")} <b>${esc(d.code || "")}</b></div>
      <p>${esc(d.message || err.message)}</p>${codes([d.details && d.details.reason].filter(Boolean))}
      ${codes((d.details && d.details.flags) || [])}<div class="hint">Example expects: ${esc(expect)}</div>`;
    return;
  }
  const s = res.selected, f = s.feasibility, o = f.obstacles || {}, t = o.terrain, g = o.geofences;
  const kinds = {};
  for (const seg of s.route.segments) kinds[seg.kind] = (kinds[seg.kind] || 0) + 1;
  $("ter-out").innerHTML = `<div>${badge(s.feasibility_status)} ${badge(s.decision)} <span class="badge b-sim">${res.data_classification}</span></div>
    <table>
      <tr><td>Coverage</td><td>${pct(s.coverage_fraction)} ${s.partial ? "(partial: budget-limited)" : ""}
        ${s.keep_out_target_area_m2 ? `· ${fmt(s.keep_out_target_area_m2 / 1e4, 1, " ha")} of the fire in keep-out` : ""}</td></tr>
      <tr><td>Duration</td><td>${mins(s.total_duration_s)} · ${fmt(s.total_distance_m / 1000, 1, " km")} (outbound ${fmt(s.outbound_distance_m / 1000, 1)} + return ${fmt(s.return_distance_m / 1000, 1)} km)</td></tr>
      <tr><td>Legs</td><td>${Object.entries(kinds).map(([k, v]) => `${k} ${v}`).join(" · ")}</td></tr>
      ${t ? `<tr><td>Terrain</td><td>ceiling ${t.ceiling_amsl_m} m − ${t.height_agl_m} m AGL → ground limit <b>${t.ground_threshold_m} m</b><br>
        highest ground on route ${fmt(t.max_terrain_m, 0, " m")} · climb ${fmt(t.total_climb_m, 0, " m")} · vertical time +${fmt(t.added_time_s, 0, " s")}
        ${t.segments_above_ceiling.length ? `<br><b>segments above ceiling: ${t.segments_above_ceiling.join(", ")}</b>` : ""}
        ${t.segments_missing_terrain.length ? `<br><b>segments without terrain data: ${t.segments_missing_terrain.join(", ")}</b>` : ""}</td></tr>` : ""}
      ${g ? `<tr><td>Geofences</td><td>keep-out: ${esc(g.zones.join(", "))}${g.segments_entering.length ? " · <b>entered</b>" : " · not entered"}</td></tr>` : ""}
      <tr><td>Battery margin</td><td>${f.battery ? mins(f.battery.margin_s) : "—"}</td></tr>
    </table>
    ${codes(s.reason_codes)}${codes(res.quality_flags)}<div class="hint">Example expects (default settings): ${esc(expect)}</div>`;
}
async function terrainPlan() {
  const body = exampleBody();
  $("ter-out").textContent = "Planning…";
  S.plan = null; S.mission = null; S.trail = []; S.covered = null; S.lastTel = null; S.obstacles = null; S.sorties = null;
  if (S.ws) { S.ws.onclose = null; S.ws.close(); S.ws = null; }
  setMissionButtons(null);
  try {
    const res = await call("POST", "/coverage/plan", body);
    S.plan = res.selected; S.covered = res.covered_geometry; S.keepOut = res.keep_out_geometry;
    S.obstacles = res.selected.feasibility.obstacles;
    renderTerrain(res);
    $("btn-ter-fly").disabled = res.selected.feasibility_status !== "SIMULATION_FEASIBLE";
    log(`${S.example.id}: ${res.selected.feasibility_status} / ${res.selected.decision}, ${pct(res.selected.coverage_fraction)}`);
  } catch (e) {
    S.keepOut = null;
    if (body.feasibility_config.terrain) {
      const t = body.feasibility_config.terrain;
      const ko = await call("GET", `/terrain/snapshots/${t.snapshot_id}/keep-out?ceiling_amsl_m=${t.ceiling_amsl_m}&height_agl_m=${t.height_agl_m}`);
      S.keepOut = ko.geometry;
    }
    renderTerrain(null, e);
    $("btn-ter-fly").disabled = true;
  }
  refit(); draw();
}
async function terrainFly() {
  const body = exampleBody(), dep = body.depot_id;
  body.overrides = (body.overrides || {})[dep];
  body.simulation = { speed: S.speed || 60, tick_wall_s: 0.05 };
  let v = await call("POST", "/missions", body);
  if (v.state !== "PLANNED") v = await call("POST", `/missions/${v.mission.mission_id}/restart`);
  log(`mission ${v.mission.mission_id.slice(0, 18)} on real terrain: ${v.mission.feasibility.status}`);
  S.obstacles = v.mission.feasibility.obstacles;
  useMission(v);
  await startLive();
}
function drawProfile() {
  const el = $("profile");
  const t = S.obstacles && S.obstacles.terrain;
  if (!el) return;
  if (!t || !t.profile.length) { el.innerHTML = `<text x="10" y="90" font-size="12" fill="#6b7378">No terrain profile (plan an example with terrain on).</text>`; return; }
  const P = t.profile, L = 34, R = 340, T = 10, B = 150;
  const dmax = P[P.length - 1][0] || 1;
  const vals = P.flatMap((p) => [p[1], p[2]]).filter((v) => v !== null).concat([t.ceiling_amsl_m, 0]);
  const zmax = Math.max(...vals) * 1.08;
  const X = (d) => L + ((R - L) * d) / dmax, Y = (z) => B - ((B - T) * z) / zmax;
  const seg = (k) => P.map((p, i) => (p[k] === null ? "" : `${i && P[i - 1][k] !== null ? "L" : "M"}${X(p[0]).toFixed(1)},${Y(p[k]).toFixed(1)}`)).join("");
  const ground = P.filter((p) => p[1] !== null);
  const area = ground.length ? `M${X(ground[0][0])},${B}` + ground.map((p) => `L${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join("") + `L${X(ground[ground.length - 1][0])},${B}Z` : "";
  const ticks = [0, zmax / 2, zmax * 0.92].map((z) => `<text x="${L - 4}" y="${Y(z) + 4}" font-size="10" text-anchor="end">${Math.round(z / 50) * 50}</text>`).join("");
  let marker = "";
  if (S.lastTel && S.mission && S.lastTel.mission_id === S.mission.mission_id && S.lastTel.altitude_amsl_m != null) {
    const d = Math.min(S.lastTel.distance_flown_m, dmax);
    marker = `<circle cx="${X(d)}" cy="${Y(S.lastTel.altitude_amsl_m)}" r="4.5" fill="#7a2e8e" stroke="#fff"/>`;
  }
  el.innerHTML = `<rect x="${L}" y="${T}" width="${R - L}" height="${B - T}" fill="#fbfbfa" stroke="#dfe2dd"/>
    <path d="${area}" fill="rgba(150,112,84,.45)"/><path d="${seg(1)}" fill="none" stroke="#8a5a3c" stroke-width="1"/>
    <path d="${seg(2)}" fill="none" stroke="#1f5f8b" stroke-width="1.6"/>
    <line x1="${L}" x2="${R}" y1="${Y(t.ceiling_amsl_m)}" y2="${Y(t.ceiling_amsl_m)}" stroke="#b3362d" stroke-dasharray="5 3"/>
    <text x="${R - 2}" y="${Y(t.ceiling_amsl_m) - 3}" font-size="10" fill="#b3362d" text-anchor="end">ceiling ${t.ceiling_amsl_m} m</text>
    ${ticks}<text x="${L}" y="${B + 14}" font-size="10">0 km</text>
    <text x="${R}" y="${B + 14}" font-size="10" text-anchor="end">${(dmax / 1000).toFixed(1)} km flown path</text>${marker}`;
}

// ------------------------------------------------------------------ tab 4: drone ops
const OPS_KEYS = ["incident_id", "incident_geometry", "depot_id", "coverage_config", "feasibility_config", "weather_snapshot_id"];
function opsBody() {
  // the selected real-terrain example (tab 3) wins, otherwise the tab-1 target and assumptions
  if (S.example && S.dem && S.custom) {
    const req = exampleBody(), body = {};
    for (const k of OPS_KEYS) if (req[k] !== undefined) body[k] = req[k];
    const ov = (req.overrides || {})[req.depot_id];
    if (ov) body.overrides = ov;
    return { body, label: `${S.example.id} (real terrain${body.feasibility_config.terrain ? `, ceiling ${body.feasibility_config.terrain.ceiling_amsl_m} m` : ", terrain off"})` };
  }
  const body = { incident_id: $("incident").value, depot_id: $("depot").value };
  if ($("assume").checked) body.overrides = { available: true, battery_pct: Number($("battery").value), source: "demo-viewer:synthetic" };
  if (wxId()) body.weather_snapshot_id = wxId();
  return { body, label: `${body.incident_id} from ${body.depot_id}` };
}
function showOpsTarget() {
  const { body, label } = opsBody();
  $("ops-target").className = "card";
  $("ops-target").innerHTML = `<b>${esc(label)}</b><div class="codes">depot state: ${body.overrides
    ? `available, battery ${body.overrides.battery_pct} % (SYNTHETIC assumption)` : "UNKNOWN (no assumption)"} ·
    weather: ${esc(body.weather_snapshot_id || "baseline B grid")}</div>`;
}
function sortieLayers() {
  const out = [];
  if (S.sorties.uncovered_geometry) {
    out.push(`<path d="${geomPath(S.sorties.uncovered_geometry)}" fill="rgba(179,54,45,.10)" stroke="#b3362d" stroke-width="1" stroke-dasharray="3 3"><title>not covered</title></path>`);
  }
  for (const s of S.sorties.sorties) {
    if (!s.flown || !s.covered_geometry) continue;
    const c = SORTIE_COLORS[(s.sortie - 1) % SORTIE_COLORS.length];
    out.push(`<path d="${geomPath(s.covered_geometry)}" fill="${c}" fill-opacity=".45" stroke="${c}" stroke-width="1"><title>sortie ${s.sortie}</title></path>`);
    if (s.route) {
      const d = routePoints(s.route).map((p, i) => `${i ? "L" : "M"}${px(...p).map((n) => n.toFixed(1)).join(",")}`).join("");
      out.push(`<path d="${d}" fill="none" stroke="${c}" stroke-width="1.2" opacity=".9"/>`);
    }
  }
  // sortie numbers, drawn last so they stay readable
  for (const s of S.sorties.sorties) {
    if (!s.flown || !s.covered_geometry) continue;
    const g = s.covered_geometry, ring = g.type === "Polygon" ? g.coordinates[0] : g.coordinates[0][0];
    const lon = ring.reduce((a, p) => a + p[0], 0) / ring.length, lat = ring.reduce((a, p) => a + p[1], 0) / ring.length;
    const [x, y] = px(lon, lat), c = SORTIE_COLORS[(s.sortie - 1) % SORTIE_COLORS.length];
    out.push(`<circle cx="${x}" cy="${y}" r="10" fill="#fff" stroke="${c}" stroke-width="2"/><text x="${x}" y="${y + 4}" font-size="12" font-weight="700" text-anchor="middle" fill="${c}">${s.sortie}</text>`);
  }
  return out.join("");
}
function clearOpsMap() { S.sorties = null; }
async function opsFly() {
  clearOpsMap();
  if (S.example && S.dem && S.custom) { await terrainFly(); return; }
  await createMission();
  if (S.mission && S.mission.feasibility.status === "SIMULATION_FEASIBLE") await startLive();
}
async function returnToBase() {
  if (!S.mission) return;
  const id = S.mission.mission_id;
  const body = {};
  if (wxId() && !S.example) body.weather_snapshot_id = wxId();
  $("rtb-out").textContent = "Checking the return…";
  const r = await call("POST", `/missions/${id}/return-to-base`, body);
  const f = r.feasibility || {}, segs = f.segments || [];
  const dist = segs.reduce((a, s) => a + (s.length_m || 0), 0);
  $("rtb-out").className = "card";
  $("rtb-out").innerHTML = `<div>${badge(r.outcome)} ${badge(r.decision)} ${f.status ? badge(f.status) : ""}</div>
    <table>
      <tr><td>Position</td><td>${r.position ? `${fmt(r.position.lon, 4)}, ${fmt(r.position.lat, 4)}` : "—"}</td></tr>
      <tr><td>Battery now</td><td>${fmt(r.battery_pct, 1, " %")}${f.battery ? ` → ${fmt(f.battery.end_battery_pct, 1, " %")} at the depot (margin ${mins(f.battery.margin_s)})` : ""}</td></tr>
      <tr><td>Return</td><td>${segs.length} leg(s)${dist ? ` · ${fmt(dist / 1000, 1, " km")}` : ""} · ${mins(f.durations && f.durations.total_s)}</td></tr>
      <tr><td>Coverage kept</td><td>${fmt(r.preserved_covered_area_m2 / 1e4, 1, " ha")}</td></tr>
      <tr><td>Mission</td><td>${r.accepted ? `parent ABORTED (RETURN_TO_BASE) → successor <b>${esc(r.successor_mission_id.slice(0, 18))}</b> flies home`
        : "unchanged: no modeled return is invented, the operator decides"}</td></tr>
    </table>${codes(r.reason_codes)}${codes(r.quality_flags)}`;
  log(`return to base: ${r.outcome}${r.accepted ? ` → successor ${r.successor_mission_id.slice(0, 18)}` : ""}`);
}
async function launchWindowSearch() {
  const { body } = opsBody();
  body.horizon_h = Number($("lw-h").value); body.step_min = Number($("lw-step").value);
  $("lw-out").textContent = "Checking each launch time…";
  let r;
  try { r = await call("POST", "/feasibility/launch-windows", body); }
  catch (e) { $("lw-out").className = "card"; $("lw-out").textContent = e.message; return; }
  const t = (s) => (s ? s.slice(11, 16) + "Z" : "—"), day = (s) => s.slice(5, 10);
  const strip = r.windows.map((w) => {
    const cls = w.status === "SIMULATION_FEASIBLE" ? "ok" : /INFEASIBLE/.test(w.status) ? "bad" : "unk";
    return `<span class="lw ${cls}${w.launch_at === r.best_go_launch_at ? " best" : ""}" title="${esc(w.launch_at)} ${esc(w.status)}">${t(w.launch_at)}</span>`;
  }).join("");
  const rows = r.windows.map((w) => `<tr${w.launch_at === r.best_go_launch_at ? ' class="best"' : ""}>
    <td>${day(w.launch_at)} ${t(w.launch_at)}</td><td>${sbadge(w.status)}</td>
    <td>${mins(w.battery_margin_s)}</td><td>${fmt(w.max_wind_ms, 1, " m/s")}</td>
    <td><span class="codes">${esc((w.reason_codes || []).filter((c) => c !== "ALL_MODELED_CHECKS_PASSED").join(" · "))}</span></td></tr>`).join("");
  $("lw-out").className = "card";
  $("lw-out").innerHTML = `<div>${badge(r.outcome)} first GO <b>${t(r.first_go_launch_at)}</b> · best GO <b>${t(r.best_go_launch_at)}</b></div>
    <div class="lw-strip">${strip}</div>
    <table class="lw-table"><tr><td>Launch</td><td>Status</td><td>Margin</td><td>Wind</td><td>Why</td></tr>${rows}</table>
    ${codes(r.quality_flags)}<div class="hint">Best = M9 ranking among GO windows (earliest wins ties). UNKNOWN = no weather value to judge it; none is invented.</div>`;
  log(`launch windows: ${r.outcome}, ${r.windows.length} checked, first GO ${t(r.first_go_launch_at)}`);
}
async function sortiePlan() {
  const { body } = opsBody();
  body.max_sorties = Number($("ms-n").value); body.turnaround_min = Number($("ms-turn").value);
  body.weather_policy = $("ms-wx").value;
  $("ms-out").textContent = "Planning sorties…";
  let r;
  try { r = await call("POST", "/coverage/sorties", body); }
  catch (e) { $("ms-out").className = "card"; $("ms-out").textContent = e.message; return; }
  S.plan = null; S.mission = null; S.trail = []; S.covered = null; S.lastTel = null;
  if (S.ws) { S.ws.onclose = null; S.ws.close(); S.ws = null; }
  setMissionButtons(null);
  S.sorties = r;
  const rows = r.sorties.map((s) => {
    const c = SORTIE_COLORS[(s.sortie - 1) % SORTIE_COLORS.length];
    return `<tr><td><span class="dot" style="background:${c}"></span>${s.sortie}</td><td>+${mins(s.launch_offset_s)}</td>
      <td>${sbadge(s.status)}${s.flown ? "" : " not flown"}</td><td>${s.sector_size_m ? `${s.sector_size_m / 1000} km sector` : "all left"}</td>
      <td>+${fmt((s.added_covered_area_m2 || 0) / 1e4, 1, " ha")}</td><td>${s.cumulative_coverage_fraction !== undefined ? pct(s.cumulative_coverage_fraction) : "—"}</td></tr>`;
  }).join("");
  $("ms-out").className = "card";
  $("ms-out").innerHTML = `<div>${badge(r.outcome)} <b>${pct(r.coverage_fraction)}</b> in ${r.sorties_flown} sortie(s) · total ${mins(r.total_elapsed_s)}</div>
    <table class="lw-table"><tr><td>#</td><td>Launch</td><td>Status</td><td>Area</td><td>Added</td><td>Total</td></tr>${rows}</table>
    <table><tr><td>Covered</td><td>${fmt(r.covered_area_m2 / 1e4, 1, " ha")} of ${fmt(r.target_area_m2 / 1e4, 1, " ha")}</td></tr>
    <tr><td>Not covered</td><td>${fmt(r.uncovered_area_m2 / 1e4, 2, " ha")}${r.ignored_sliver_area_m2 ? ` (slivers below ${r.assumptions.min_part_area_m2} m²: ${fmt(r.ignored_sliver_area_m2, 0, " m²")})` : ""}</td></tr>
    ${r.stop_reason ? `<tr><td>Stopped</td><td><b>${esc(r.stop_reason)}</b></td></tr>` : ""}</table>
    ${codes(r.quality_flags)}${r.sorties.filter((s) => !s.flown).map((s) => codes(s.reason_codes)).join("")}`;
  log(`sorties: ${r.outcome}, ${r.sorties_flown} flown, ${pct(r.coverage_fraction)}`);
  refit(); draw();
}

// ------------------------------------------------------------------ boot
async function boot() {
  const h = await call("GET", "/health");
  $("health").textContent = `baseline ${h.revision_id} · manifest ${h.baseline_manifest_sha256.slice(0, 8)}… · as_of ${h.baseline_as_of}`;
  S.depots = await call("GET", "/depots");
  S.incidents = await call("GET", "/incidents");
  $("depot").innerHTML = S.depots.map((d) => `<option>${d.depot_id}</option>`).join("");
  $("incident").innerHTML = S.incidents.map((i) => `<option value="${i.incident_id}">${i.incident_id} — ${esc(i.properties.test_case || "")}</option>`).join("");
  for (const el of document.querySelectorAll(".speeds")) {
    el.innerHTML = SPEEDS.map((s) => `<button class="secondary" data-s="${s}">×${s}</button>`).join("");
    el.onclick = (e) => { const s = Number(e.target.dataset.s); if (s) { S.speed = s; markSpeed(); sendSpeed(s); } };
  }
  await loadSnapshots();
  const onIncident = () => {
    const inc = currentIncident();
    if (inc.properties.anchor) $("depot").value = inc.properties.anchor;
    $("incident-desc").textContent = `${inc.properties.description || ""} ${inc.properties.design_intent || ""}`;
    S.plan = null; S.mission = null; S.trail = []; S.covered = null; S.lastTel = null; S.hotspots = [];
    S.custom = null; S.keepOut = null; S.obstacles = null; S.example = null; S.sorties = null;
    for (const b of document.querySelectorAll(".example")) b.classList.remove("on");
    showOpsTarget();
    refit(); draw();
  };
  $("incident").onchange = onIncident;
  $("depot").onchange = () => { S.plan = null; S.mission = null; refit(); draw(); };
  onIncident();
  renderEvFields();
  markSpeed();
  const guard = (fn) => async () => { try { await fn(); } catch (e) { console.error(e); } };
  $("btn-plan").onclick = guard(plan);
  $("btn-mission").onclick = guard(createMission);
  $("btn-start").onclick = guard(startLive);
  $("btn-pause").onclick = guard(() => command("pause"));
  $("btn-resume").onclick = guard(() => command("resume"));
  $("btn-abort").onclick = guard(() => command("abort"));
  $("btn-restart").onclick = guard(() => command("restart"));
  $("btn-om").onclick = guard(fetchOpenMeteo);
  $("btn-scn").onclick = guard(createScenario);
  $("btn-scn-mission").onclick = guard(scenarioMission);
  $("btn-inject").onclick = guard(inject);
  $("btn-diff").onclick = guard(diff);
  $("btn-replay").onclick = guard(replay);
  $("btn-save").onclick = guard(save);
  $("btn-saved").onclick = guard(listSaved);
  $("btn-load").onclick = guard(load);
  $("ev-type").onchange = renderEvFields;
  $("btn-dem").onclick = guard(loadDem);
  $("btn-ter-plan").onclick = guard(terrainPlan);
  $("btn-ter-fly").onclick = guard(terrainFly);
  $("btn-ops-fly").onclick = guard(opsFly);
  $("btn-rtb").onclick = guard(returnToBase);
  $("btn-lw").onclick = guard(launchWindowSearch);
  $("btn-ms").onclick = guard(sortiePlan);
  for (const id of ["assume", "battery", "wx"]) $(id).addEventListener("change", showOpsTarget);
  $("examples").onclick = (e) => { const b = e.target.closest("[data-ex]"); if (b) guard(() => pickExample(b.dataset.ex))(); };
  S.geofences = await call("GET", "/geofences");
  for (const t of document.querySelectorAll(".tab")) {
    t.onclick = () => {
      document.querySelectorAll(".tab").forEach((x) => x.classList.toggle("active", x === t));
      $("tab-fly").classList.toggle("hidden", t.dataset.tab !== "fly");
      $("tab-scn").classList.toggle("hidden", t.dataset.tab !== "scn");
      $("tab-ter").classList.toggle("hidden", t.dataset.tab !== "ter");
      $("tab-ops").classList.toggle("hidden", t.dataset.tab !== "ops");
      if (t.dataset.tab === "ops") showOpsTarget();
    };
  }
  log("ready — choose an incident, then Plan coverage");
}
boot().catch((e) => log(`boot failed: ${e.message}`, "err"));
