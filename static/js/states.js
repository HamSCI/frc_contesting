/**
 * HamSCI Contesting Dashboard - Sweepstakes sections view (states.js), #69
 *
 * ARRL November Sweepstakes: W/VE stations work other W/VE stations on
 * 160/80/40/20/15/10 m, each station once regardless of band, and the
 * multipliers are the 85 ARRL/RAC sections (a "clean sweep" is all 85).
 * This view shows which sections each SS band reaches right now, how many
 * different stations were heard from each, which sections are missing, and
 * the band most likely to find them.
 *
 * Spots come from the same /spots endpoint as the Map.  Each TX location is
 * placed in a section client-side using the vendored section boundaries
 * (vendor/sections/arrl_rac_sections.json, built by
 * tools/build_arrl_sections.py from the ARRL county lists and RAC's Ontario
 * divisions), bbox-prefiltered and cached (see #68).  Spots outside W/VE
 * (DX) cannot count in SS and are only tallied.
 */

// Sections grouped by call area, the way SS multiplier checklists list them.
const CALL_AREAS = [
  ["W1", ["CT", "EMA", "ME", "NH", "RI", "VT", "WMA"]],
  ["W2", ["ENY", "NLI", "NNJ", "NNY", "SNJ", "WNY"]],
  ["W3", ["DE", "EPA", "MDC", "WPA"]],
  ["W4", ["AL", "GA", "KY", "NC", "NFL", "SC", "SFL", "TN", "VA", "WCF"]],
  ["W5", ["AR", "LA", "MS", "NM", "NTX", "OK", "STX", "WTX"]],
  ["W6", ["EB", "LAX", "ORG", "SB", "SCV", "SDG", "SF", "SJV", "SV"]],
  ["W7", ["AZ", "EWA", "ID", "MT", "NV", "OR", "UT", "WWA", "WY"]],
  ["W8", ["MI", "OH", "WV"]],
  ["W9", ["IL", "IN", "WI"]],
  ["W0", ["CO", "IA", "KS", "MN", "MO", "NE", "ND", "SD"]],
  ["KL7 · KH6 · KP2 · KP4", ["AK", "PAC", "PR", "VI"]],
  ["VE1 · VE9 · VY2 · VO", ["NB", "NL", "NS", "PE"]],
  ["VE2", ["QC"]],
  ["VE3", ["GH", "ONE", "ONN", "ONS"]],
  ["VE4", ["MB"]],
  ["VE5", ["SK"]],
  ["VE6", ["AB"]],
  ["VE7", ["BC"]],
  ["VE8 · VY0 · VY1", ["TER"]],
];
const SECTION_NAMES = {};        // abbreviation -> name, from the boundary file
let sectionFeat = [];
const sectionCache = new Map();

const ST_DEFAULTS = { last: CONFIG.defaults.lastInterval, sthr: CONFIG.defaults.threshold,
                      reload: CONFIG.defaults.reload, ssort: "area" };
let cachedSpots = [];
let reloadPoller = null;
const staleRefetch = refetchWhenLive(() => fetchSpots());
let ready = false;                 // settings restored; ignore storage events before

async function loadSections() {
  const res = await fetch("static/vendor/sections/arrl_rac_sections.json");
  const data = await res.json();
  sectionFeat = withBBoxes(data.features);
  for (const f of sectionFeat) SECTION_NAMES[f.properties.sec] = f.properties.name;
}

function sectionAt(lat, lon) {
  const pt = turf.point([lon, lat]);
  for (const f of sectionFeat) {
    if (inBBox(lon, lat, f.bbox) && turf.booleanPointInPolygon(pt, f)) return f.properties.sec;
  }
  return null;
}

// Probe offsets (deg) for locations just off a coast.  A 4-character grid's
// centre is up to ~1 deg lat / 2 deg lon from the station, so a coastal grid
// (Long Island, Cape Cod, the Gulf, Puget Sound...) often centres in water.
const NEAR_OFFSETS = [0.15, 0.3, 0.5].flatMap(r =>
  [[r, 0], [-r, 0], [0, r], [0, -r], [r, r], [r, -r], [-r, r], [-r, -r]]);

/** ARRL/RAC section at (lat, lon), or null outside the US/Canada. */
function lookupSection(lat, lon) {
  const key = `${lat.toFixed(4)},${lon.toFixed(4)}`;
  if (sectionCache.has(key)) return sectionCache.get(key);
  let sec = sectionAt(lat, lon);
  if (!sec) {
    // Nearest land within ~50 km, picked by vote so one stray probe across a
    // bay doesn't decide it.
    const votes = {};
    for (const [dy, dx] of NEAR_OFFSETS) {
      const s = sectionAt(lat + dy, lon + dx / Math.max(0.2, Math.cos(lat * Math.PI / 180)));
      if (s) votes[s] = (votes[s] || 0) + 1;
    }
    const top = Object.entries(votes).sort((a, b) => b[1] - a[1])[0];
    sec = top ? top[0] : null;
  }
  sectionCache.set(key, sec);
  return sec;
}

/**
 * The SS weekends of a year: CW the first full weekend of November, Phone
 * the third; each runs 2100 UTC Saturday to 0259 UTC Monday.
 */
function ssWeekends(year) {
  const dow = new Date(Date.UTC(year, 10, 1)).getUTCDay();
  const firstSat = 1 + (6 - dow + 7) % 7;
  const at = day => Date.UTC(year, 10, day, 21);
  const span = 30 * 3600e3 - 60e3;            // to 0259 UTC Monday
  return [
    { name: "SS CW", start: at(firstSat), end: at(firstSat) + span },
    { name: "SS Phone", start: at(firstSat + 14), end: at(firstSat + 14) + span },
  ];
}

function fmtDur(ms) {
  const m = Math.round(ms / 60e3), d = Math.floor(m / 1440), h = Math.floor(m % 1440 / 60);
  return d ? `${d} d ${h} h` : `${h} h ${m % 60} m`;
}

function renderContestLine() {
  const el = document.getElementById("ssWindow");
  if (!el) return;
  const now = Date.now(), y = new Date(now).getUTCFullYear();
  const next = [...ssWeekends(y), ...ssWeekends(y + 1)].find(w => w.end > now);
  const fmt = t => new Date(t).toLocaleDateString("en-US",
    { weekday: "short", month: "short", day: "numeric", timeZone: "UTC" }) +
    " " + new Date(t).toISOString().slice(11, 16).replace(":", "") + "Z";
  const when = `${fmt(next.start)} – ${fmt(next.end)}`;
  el.className = "ss-window" + (now >= next.start ? " ss-live" : "");
  el.innerHTML = now >= next.start
    ? `<b>${next.name} is on</b> (${when}) · ${fmtDur(now - next.start)} in, ${fmtDur(next.end - now)} to go`
    : `Next: <b>${next.name}</b> ${when} · starts in ${fmtDur(next.start - now)}`;
}

function setStatus(state, label) {
  const dot = document.getElementById("conn-status-dot");
  const lbl = document.getElementById("conn-status-label");
  if (dot) dot.className = `status-dot status-${state}`;
  if (lbl) lbl.textContent = label;
}

// Band columns: band= from a shared link first, then the Map's live
// selection (localStorage "bandSel"), limited to the six SS bands (rule 2.3:
// 1.8, 3.5, 7, 14, 21, 28 MHz); with none of those selected, all six.
let bandSel = null;
function initBands() {
  let v = ViewState.param("band");
  if (v === null) { try { v = localStorage.getItem("bandSel"); } catch (e) { v = null; } }
  bandSel = bandSelFromParam(v);
}
function columns() {
  const ss = bandSel ? CONFIG.contestBands.filter(b => bandSel.has(b)) : [];
  return ss.length ? ss : CONFIG.contestBands;
}

function persist() {
  const st = {
    last: document.getElementById("lastInterval").value,
    sthr: document.getElementById("threshold").value,
    smodes: modesParam(document.getElementById("modePills")),
    reload: document.getElementById("reloadInterval").value,
    ssort: document.getElementById("stateSort").value,
    band: bandSel ? bandSelToParam(bandSel) : "",
  };
  try {
    for (const [k, v] of Object.entries(st)) sessionStorage.setItem(`states.${k}`, v);
    localStorage.setItem("lastInterval", st.last);
    localStorage.setItem("reload", st.reload);
  } catch (e) { /* storage unavailable */ }
  ViewState.publish("states", st, ST_DEFAULTS);
}

// The window's spots, kept current with incremental fetches (spotfeed.js).
const spotFeed = new SpotFeed("spots", CONFIG.defaults.lastInterval);

async function fetchSpots() {
  setStatus("checking", "Checking…");
  const mins = readWindow(document.getElementById("lastInterval"), CONFIG.defaults.lastInterval);
  persist();
  try {
    spotFeed.setMinutes(mins);
    await spotFeed.refresh();
    cachedSpots = spotFeed.spots.filter(s =>
      Number.isFinite(s.tx_lat) && Number.isFinite(s.tx_lon) && !(s.tx_lat === 0 && s.tx_lon === 0));
    render();
    setStatus("connected", "Connected");
    document.getElementById("last-updated").textContent =
      `Last updated: ${new Date().toISOString().slice(11, 19)} UTC`;
  } catch (e) {
    console.error("Failed to load spots:", e);
    setStatus("disconnected", "Error");
  }
}

function render() {
  renderContestLine();
  const pills = document.getElementById("modePills");
  renderModePills(pills, [...new Set(cachedSpots.map(s => (s.mode || "").toLowerCase()))], () => { persist(); render(); });
  const modes = selectedModes(pills);
  const bands = columns();
  const thr = Number(document.getElementById("threshold").value) || CONFIG.defaults.threshold;

  // section -> band -> spot count, and section -> distinct calls heard (in
  // SS each station counts once, whatever the band), over the SS bands and
  // the selected modes.
  const counts = {}, calls = {};
  const allCalls = new Set();
  let dx = 0, used = 0;
  for (const s of cachedSpots) {
    if (modes && !modes.has((s.mode || "").toLowerCase())) continue;
    const band = frequencyToBand(s.frequency);
    if (!bands.includes(band)) continue;
    const sec = lookupSection(s.tx_lat, s.tx_lon);
    if (!sec) { dx++; continue; }
    used++;
    (counts[sec] ||= {})[band] = (counts[sec][band] || 0) + 1;
    if (s.tx_sign) {
      const call = String(s.tx_sign).toUpperCase();
      (calls[sec] ||= new Set()).add(call);
      allCalls.add(call);
    }
  }
  const total = sec => bands.reduce((a, b) => a + (counts[sec]?.[b] || 0), 0);
  const best = obj => {
    const top = Object.entries(obj || {}).sort((a, b) => b[1] - a[1])[0];
    return top ? top[0] : null;
  };

  const all = CALL_AREAS.flatMap(([, secs]) => secs);
  const missing = all.filter(sec => total(sec) === 0);
  const nameOf = sec => SECTION_NAMES[sec] || sec;
  document.getElementById("statesSummary").innerHTML =
    `Heard <b>${all.length - missing.length}</b> of ${all.length} ARRL/RAC sections ` +
    `(${allCalls.size} station${allCalls.size === 1 ? "" : "s"}, ${used} spot${used === 1 ? "" : "s"} in W/VE; ` +
    `${dx} DX spot${dx === 1 ? "" : "s"} not counted) · ` +
    (missing.length
      ? `<span class="states-missing-label">Missing:</span> ${missing.map(sec =>
          `<span class="state-chip" title="${nameOf(sec)}">${sec}</span>`).join(" ")}`
      : `<b>Clean sweep!</b>`);

  const sortMissing = document.getElementById("stateSort").value === "missing";
  let html = `<table class="states-table"><thead><tr><th class="state-name-h">Section</th>` +
    bands.map(b => `<th class="band-header" title="${CONFIG.bandTitle(b)}">${CONFIG.bandLabel(b, { html: true })}</th>`).join("") +
    `<th class="band-header" title="Different stations heard from the section (each can be worked once in SS)">Stations</th>` +
    `<th class="band-header">Spots</th><th class="band-header" title="The band with the most spots from there">Best band</th></tr></thead><tbody>`;
  const colspan = bands.length + 4;
  for (const [area, secs] of CALL_AREAS) {
    // The busiest band toward this call area is the best bet for its missing sections.
    const areaCounts = {};
    secs.forEach(sec => Object.entries(counts[sec] || {}).forEach(([b, n]) => { areaCounts[b] = (areaCounts[b] || 0) + n; }));
    const areaBest = best(areaCounts);
    const heard = secs.filter(sec => total(sec) > 0).length;
    let rows = secs.map(sec => ({ sec, n: total(sec) }));
    if (sortMissing) rows.sort((a, b) => (a.n > 0) - (b.n > 0) || a.sec.localeCompare(b.sec));
    html += `<tr class="area-row"><th colspan="${colspan}">${area} <span class="area-meta">heard ${heard}/${secs.length}` +
      (areaBest ? ` · busiest: ${CONFIG.bandShort(areaBest)} (${areaCounts[areaBest]})` : " · nothing heard") + `</span></th></tr>`;
    for (const { sec, n } of rows) {
      const b = best(counts[sec]);
      const nCalls = calls[sec]?.size || 0;
      // Calls come from the database; keep them out of the markup.
      const callList = nCalls ? [...calls[sec]].sort().join(" ").replace(/[^A-Z0-9\/ ]/g, "") : "";
      html += `<tr class="${n ? "" : "state-missing"}"><td class="state-name" title="${nameOf(sec)}"><b>${sec}</b> ${nameOf(sec)}</td>` +
        bands.map(band => {
          const v = counts[sec]?.[band] || 0;
          return `<td class="${v >= thr ? "value" : ""}">${v || ""}</td>`;
        }).join("") +
        `<td class="state-total" title="${callList}">${nCalls || "—"}</td>` +
        `<td class="state-total">${n || "—"}</td>` +
        `<td class="state-best">${b ? CONFIG.bandShort(b) : (areaBest ? `<span class="hint">try ${CONFIG.bandShort(areaBest)}</span>` : "")}</td></tr>`;
    }
  }
  html += "</tbody></table>";
  document.getElementById("statesTable").innerHTML = html;
}

function setReloadInterval(seconds) {
  if (reloadPoller) reloadPoller.stop();
  reloadPoller = pollWhileVisible(fetchSpots, seconds * 1000);
}

window.addEventListener("storage", e => {
  if (!ready) return;
  const reloadSel = document.getElementById("reloadInterval");
  if (e.key === "lastInterval" && e.newValue && e.newValue !== document.getElementById("lastInterval").value) {
    document.getElementById("lastInterval").value = e.newValue;
    staleRefetch.request();
  } else if (e.key === "reload" && e.newValue !== null && e.newValue !== reloadSel.value) {
    reloadSel.value = e.newValue;
    setReloadInterval(Number(reloadSel.value));
    persist();
  } else if (e.key === "bandSel") {
    bandSel = bandSelFromParam(e.newValue);
    persist();
    render();
  } else if (e.key === "bandLabels") {
    render();
  }
});

window.addEventListener("DOMContentLoaded", async () => {
  await CONFIG.loadStation();
  document.getElementById("title").textContent = `Sweepstakes Sections Heard at ${CONFIG.station.callsign}`;
  await loadSections();
  renderContestLine();
  setInterval(renderContestLine, 60e3);

  const get = (names, key, fallback) => ViewState.get(names, `states.${key}`, fallback);
  document.getElementById("lastInterval").value = ViewState.get(["last", "lastInterval"], "states.last", String(CONFIG.defaults.lastInterval), "lastInterval");
  document.getElementById("threshold").value = get(["sthr", "thr"], "sthr", String(CONFIG.defaults.threshold));
  document.getElementById("stateSort").value = get("ssort", "ssort", "area");
  const pills = document.getElementById("modePills");
  const modesSaved = get(["smodes", "modes"], "smodes", "");
  renderModePills(pills, modesSaved ? modesSaved.split(",") : [], () => { persist(); render(); });
  if (modesSaved) setSelectedModes(pills, modesSaved.split(","));
  initBands();
  const reloadSel = document.getElementById("reloadInterval");
  const reload = ViewState.get("reload", "states.reload", String(CONFIG.defaults.reload), "reload");
  if ([...reloadSel.options].some(o => o.value === reload)) reloadSel.value = reload;
  setReloadInterval(Number(reloadSel.value));
  ready = true;

  document.getElementById("updateButton").addEventListener("click", fetchSpots);
  document.getElementById("lastInterval").addEventListener("change", fetchSpots);
  ["threshold", "stateSort"].forEach(id => document.getElementById(id).addEventListener("change", () => { persist(); render(); }));
  reloadSel.addEventListener("change", () => { setReloadInterval(Number(reloadSel.value)); persist(); });

  fetchSpots();
});
