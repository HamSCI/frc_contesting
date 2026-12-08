/**
 * HamSCI PSWS Contesting Dashboard - Full HF waterfall, 0-30 MHz (spectrum.js)
 *
 * One waterfall of the receiver's whole range from a single radiod spectrum
 * channel (the frc-dashboard supervisor's [fullspan] channel, 4000 bins of
 * 7.5 kHz by default).  Polls /api/spectrum, which returns rows in the same
 * format as /api/waterfall with one band, "hf".
 *
 * Above the waterfall: a strip naming what lives where (amateur bands in
 * their colours, shortwave broadcast bands, time stations) and a live
 * spectrum trace of the newest row.  Scroll to zoom and drag to pan; zoom
 * only crops the 0-30 MHz row, so it costs radiod nothing and the
 * resolution stays one bin (7.5 kHz).  For finer detail on a contest band,
 * the Waterfall tab has its own narrow channels.
 *
 * When zoomed out, each screen column shows the strongest of the bins it
 * covers, so a narrow carrier never disappears in the downscale.  Time is
 * drawn as in waterfall.js (#63): each canvas row is a fixed slice of the
 * chosen span, and gaps stay gaps.
 *
 * Click to listen uses listen.js unchanged: it reads this page's global
 * `state.bands` (one band, "hf") for its passband overlay.  The radiod
 * channel exists only while this tab polls; hidden tabs stop polling.
 */

const SP = {
  ROWS: 400,                 // canvas height in pixel rows (any span)
  MAX_SPAN: 3600,
  SPANS: [300, 600, 1800, 3600],
  POLL_MS: 2000,             // replaced by the server's poll_sec
  RETRY_MS: 5000,
  MIN_VIEW_HZ: 60e3,         // narrowest zoom (8 bins at 7.5 kHz)
  ZOOM_STEP: 1.25,           // per wheel notch / button press
  DRAG_PX: 4,                // pointer travel that turns a click into a pan
  PALETTES: {                // same palettes as the Waterfall tab
    spectrum: [[0, "#000014"], [0.15, "#00007a"], [0.35, "#0050ff"], [0.55, "#00e0ff"],
               [0.7, "#40ff60"], [0.85, "#ffe000"], [1, "#ff2a00"]],
    heat:     [[0, "#000000"], [0.3, "#5b0f8a"], [0.55, "#d6224c"], [0.75, "#ff8c00"],
               [0.9, "#ffe066"], [1, "#ffffff"]],
    gray:     [[0, "#000000"], [1, "#ffffff"]],
  },
  // Non-amateur services worth recognising on a 0-30 MHz waterfall (MHz).
  // Shortwave broadcast bands per the usual ITU allocations; 75 m broadcast
  // is left out because it overlaps the US 80 m phone band.
  SERVICES: [
    { lo: 0.53,   hi: 1.70,   label: "AM BC", title: "AM (medium-wave) broadcast, 530–1700 kHz" },
    { lo: 2.30,   hi: 2.495,  label: "120m",  title: "Shortwave broadcast, 120 m band" },
    { lo: 3.20,   hi: 3.40,   label: "90m",   title: "Shortwave broadcast, 90 m band" },
    { lo: 4.75,   hi: 5.06,   label: "60m",   title: "Shortwave broadcast, 60 m band (tropical)" },
    { lo: 5.90,   hi: 6.20,   label: "49m",   title: "Shortwave broadcast, 49 m band" },
    { lo: 7.30,   hi: 7.45,   label: "41m",   title: "Shortwave broadcast, 41 m band (above the US 40 m band)" },
    { lo: 9.40,   hi: 9.90,   label: "31m",   title: "Shortwave broadcast, 31 m band" },
    { lo: 11.60,  hi: 12.10,  label: "25m",   title: "Shortwave broadcast, 25 m band" },
    { lo: 13.57,  hi: 13.87,  label: "22m",   title: "Shortwave broadcast, 22 m band" },
    { lo: 15.10,  hi: 15.80,  label: "19m",   title: "Shortwave broadcast, 19 m band" },
    { lo: 17.48,  hi: 17.90,  label: "16m",   title: "Shortwave broadcast, 16 m band" },
    { lo: 18.90,  hi: 19.02,  label: "15m",   title: "Shortwave broadcast, 15 m band" },
    { lo: 21.45,  hi: 21.85,  label: "13m",   title: "Shortwave broadcast, 13 m band" },
    { lo: 25.67,  hi: 26.10,  label: "11m",   title: "Shortwave broadcast, 11 m band" },
    { lo: 26.965, hi: 27.405, label: "CB",    title: "Citizens Band, 26.965–27.405 MHz" },
  ],
  TIME_STATIONS: [
    { mhz: 2.5, label: "WWV" }, { mhz: 3.33, label: "CHU" }, { mhz: 5, label: "WWV" },
    { mhz: 7.85, label: "CHU" }, { mhz: 10, label: "WWV" }, { mhz: 14.67, label: "CHU" },
    { mhz: 15, label: "WWV" }, { mhz: 20, label: "WWV" }, { mhz: 25, label: "WWV" },
  ],
};

const state = {
  seq: 0,
  dbMin: -150,
  dbMax: -60,
  pollSec: 2,
  bands: {},          // { hf: band } — also read by listen.js
  band: null,
  paused: false,
  active: true,       // false while our dashboard tab is hidden
  timer: null,
  lastRowEpoch: null,
  drawPending: false,
  prefs: {
    auto: true, floor: -130, range: 40, palette: "spectrum",
    span: 600,          // seconds shown
    zoom: null,         // [loMHz, hiMHz] shown, or null for the whole span
  },
};

// ── settings <-> URL (#62); names don't collide with the Waterfall tab's ──

const SP_PARAMS = {           // pref -> [param, toParam, fromParam]
  auto:    ["hfauto", v => (v ? "1" : "0"), v => v !== "0"],
  floor:   ["hffloor", String, Number],
  range:   ["hfrange", String, Number],
  palette: ["hfpal", String, String],
  span:    ["hfspan", v => String(v / 60), v => Number(v) * 60],
  zoom:    ["hfz", v => (v ? v.map(x => x.toFixed(4)).join("-") : ""),
            v => { const z = v.split("-").map(Number); return z.length === 2 && z[1] > z[0] ? z : null; }],
};
const SP_DEFAULTS = JSON.parse(JSON.stringify(state.prefs));

function loadPrefs() {
  try {
    Object.assign(state.prefs, JSON.parse(sessionStorage.getItem("spPrefs") || "{}"));
  } catch (e) { /* storage unavailable: keep defaults */ }
  for (const [pref, [name, , from]] of Object.entries(SP_PARAMS)) {
    const v = ViewState.param(name);
    if (v !== null && v !== "") state.prefs[pref] = from(v);
  }
  if (!SP.SPANS.includes(state.prefs.span)) state.prefs.span = SP_DEFAULTS.span;
}

function savePrefs() {
  try { sessionStorage.setItem("spPrefs", JSON.stringify(state.prefs)); } catch (e) { /* ignore */ }
  const st = {}, defs = {};
  for (const [pref, [name, to]] of Object.entries(SP_PARAMS)) {
    st[name] = to(state.prefs[pref]);
    defs[name] = to(SP_DEFAULTS[pref]);
  }
  ViewState.publish("spectrum", st, defs);
}

// ── helpers ────────────────────────────────────────────────────────────────

function hexToRgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function buildPalette(name) {
  const stops = (SP.PALETTES[name] || SP.PALETTES.spectrum).map(([p, c]) => [p, hexToRgb(c)]);
  const lut = new Uint8Array(256 * 3);
  for (let i = 0; i < 256; i++) {
    const t = i / 255;
    let k = 0;
    while (k < stops.length - 2 && t > stops[k + 1][0]) k++;
    const [p0, c0] = stops[k], [p1, c1] = stops[k + 1];
    const f = p1 > p0 ? Math.min(1, Math.max(0, (t - p0) / (p1 - p0))) : 0;
    for (let ch = 0; ch < 3; ch++) lut[i * 3 + ch] = Math.round(c0[ch] + (c1[ch] - c0[ch]) * f);
  }
  return lut;
}

let paletteLut = null;

const byteToDb = b => state.dbMin + b * (state.dbMax - state.dbMin) / 255;
const dbToByte = db => Math.max(0, Math.min(255, Math.round((db - state.dbMin) * 255 / (state.dbMax - state.dbMin))));
const floorDb = () => (state.prefs.auto ? state.band.autoFloor : state.prefs.floor);

function levelLut() {
  const floor = floorDb(), range = Math.max(1, state.prefs.range);
  const lut = new Uint8Array(256);
  for (let b = 0; b < 256; b++) {
    lut[b] = Math.max(0, Math.min(255, Math.round((byteToDb(b) - floor) / range * 255)));
  }
  return lut;
}

function percentileByte(arr, p) {
  const counts = new Uint32Array(256);
  for (let i = 0; i < arr.length; i++) counts[arr[i]]++;
  const target = arr.length * p;
  let acc = 0;
  for (let b = 0; b < 256; b++) { acc += counts[b]; if (acc >= target) return b; }
  return 255;
}

function decodeRow(b64) {
  const bin = atob(b64);
  const row = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) row[i] = bin.charCodeAt(i);
  return row;
}

const utcHHMM = t => new Date(t * 1000).toISOString().slice(11, 16);
const utcHHMMSS = t => new Date(t * 1000).toISOString().slice(11, 19);

function fmtMHz(hz, step) {
  const d = step >= 1e6 ? 0 : step >= 100e3 ? 1 : step >= 10e3 ? 2 : 3;
  return (hz / 1e6).toFixed(d);
}

function fmtBw(hz) {
  return hz >= 1e6 ? `${(hz / 1e6).toFixed(hz >= 10e6 ? 0 : 2)} MHz` : `${(hz / 1e3).toFixed(0)} kHz`;
}

/** What occupies a frequency: an amateur band, a broadcast band, or nothing known. */
function whatIsAt(hz) {
  const mhz = hz / 1e6;
  const ham = CONFIG.freqToBand(mhz);
  if (ham !== "unknown") return `${CONFIG.bandLabel(ham)} amateur band`;
  const svc = SP.SERVICES.find(s => mhz >= s.lo && mhz < s.hi);
  return svc ? svc.title : "";
}

// ── view (zoom / pan) ──────────────────────────────────────────────────────

function fullRange(band) {
  return [band.meta.lo_hz, band.meta.lo_hz + band.meta.bins * band.meta.rbw_hz];
}

/** Clamp [lo, hi] (Hz) to the channel and to the narrowest zoom. */
function clampView(band, lo, hi) {
  const [f0, f1] = fullRange(band);
  const minW = Math.min(f1 - f0, Math.max(SP.MIN_VIEW_HZ, band.meta.rbw_hz * 8));
  let w = Math.max(minW, Math.min(f1 - f0, hi - lo));
  let mid = (lo + hi) / 2;
  mid = Math.max(f0 + w / 2, Math.min(f1 - w / 2, mid));
  return [mid - w / 2, mid + w / 2];
}

function setView(lo, hi, { save = true } = {}) {
  const band = state.band;
  [lo, hi] = clampView(band, lo, hi);
  const [f0, f1] = fullRange(band);
  const whole = hi - lo >= (f1 - f0) * 0.999;
  state.prefs.zoom = whole ? null : [lo / 1e6, hi / 1e6];
  band.view = {
    lo, hi,
    b0: Math.max(0, Math.floor((lo - f0) / band.meta.rbw_hz)),
    b1: Math.min(band.meta.bins, Math.ceil((hi - f0) / band.meta.rbw_hz)),
  };
  band.colKey = null;                       // column map is rebuilt on draw
  if (save) savePrefs();
  updateZoomUi();
  requestDraw({ floorNow: true });
}

function zoomAt(hz, factor) {
  const { lo, hi } = state.band.view;
  const nlo = hz - (hz - lo) * factor, nhi = hz + (hi - hz) * factor;
  setView(nlo, nhi);
}

/** Zoom to an amateur band (or other range), with a little margin either side. */
function zoomToMHz(lo, hi) {
  const pad = Math.max((hi - lo) * 0.08, 0.01);
  setView((lo - pad) * 1e6, (hi + pad) * 1e6);
}

function updateZoomUi() {
  const band = state.band;
  const { lo, hi } = band.view;
  document.getElementById("sp-range").textContent =
    `${(lo / 1e6).toFixed(3)}–${(hi / 1e6).toFixed(3)} MHz · ${fmtBw(hi - lo)} shown`;
  // Zoom select: show the band we're zoomed to, if any.
  const sel = document.getElementById("sp-zoomsel");
  const match = [...sel.options].find(o => {
    if (o.value === "full") return state.prefs.zoom === null;
    const b = CONFIG.band(o.value);
    const pad = Math.max((b.hi - b.lo) * 0.08, 0.01);
    return state.prefs.zoom && Math.abs(state.prefs.zoom[0] - (b.lo - pad)) < 1e-3 &&
           Math.abs(state.prefs.zoom[1] - (b.hi + pad)) < 1e-3;
  });
  sel.value = match ? match.value : "custom";
  // A contest band in view: offer its detailed waterfall.
  const mid = (lo + hi) / 2 / 1e6;
  const id = CONFIG.freqToBand(mid);
  const link = document.getElementById("sp-open-wf");
  const narrow = hi - lo < 3e6;
  link.hidden = !(narrow && CONFIG.contestBands.includes(id));
  if (!link.hidden) link.textContent = `${CONFIG.bandShort(id)} in detail ›`;
  buildStrip();
  buildAxis();
  window.Listen?.refreshOverlay();
}

// ── strip and axis ─────────────────────────────────────────────────────────

/** Ham bands (coloured), broadcast bands (grey) and time stations, positioned in view. */
function buildStrip() {
  const { lo, hi } = state.band.view;
  const span = hi - lo, el = document.getElementById("sp-strip");
  const widthPx = el.clientWidth || 1000;
  const pos = (a, b) => {
    const l = Math.max(0, (a * 1e6 - lo) / span), r = Math.min(1, (b * 1e6 - lo) / span);
    return r > l ? { l, w: r - l } : null;
  };
  // Labels are centred on their band and shown while they fit between the
  // neighbouring labels (a band may be only a few pixels wide when zoomed out).
  const CHAR_PX = 6.2;
  function labelled(items, row) {
    const shown = items.map(it => ({ ...it, c: (it.p.l + it.p.w / 2) * widthPx }));
    let out = "";
    shown.forEach((it, i) => {
      const room = Math.min(i ? it.c - shown[i - 1].c : Infinity, i < shown.length - 1 ? shown[i + 1].c - it.c : Infinity,
                            2 * it.c, 2 * (widthPx - it.c)) - 4;
      const text = it.labels.find(t => t.length * CHAR_PX <= room) || "";
      const attrs = `${it.attrs} title="${it.title}"`;
      out += `<button type="button" class="sp-seg ${row}" ${attrs} ` +
             `style="left:${(it.p.l * 100).toFixed(3)}%;width:max(3px,${(it.p.w * 100).toFixed(3)}%)${it.style || ""}"></button>`;
      if (text) {
        out += `<span class="sp-label ${row}-label" ${attrs} style="left:${(it.c / widthPx * 100).toFixed(3)}%">${text}</span>`;
      }
    });
    return out;
  }
  const hams = CONFIG.bands.map(b => ({ b, p: pos(b.lo, b.hi) })).filter(x => x.p)
    .sort((a, b) => a.b.lo - b.b.lo)
    .map(({ b, p }) => ({
      p, labels: [CONFIG.bandShort(b.id), b.wl.replace(" ", "")],
      attrs: `data-zoom="${b.id}"`, style: `;--c:${b.color}`,
      title: `${CONFIG.bandTitle(b.id)} amateur band (click to zoom)`,
    }));
  const svcs = SP.SERVICES.map(s => ({ s, p: pos(s.lo, s.hi) })).filter(x => x.p)
    .map(({ s, p }) => ({ p, labels: [s.label], attrs: `data-lo="${s.lo}" data-hi="${s.hi}"`, title: `${s.title} (click to zoom)` }));
  let html = labelled(hams, "sp-ham") + labelled(svcs, "sp-svc");
  for (const t of SP.TIME_STATIONS) {
    const x = (t.mhz * 1e6 - lo) / span;
    if (x < 0 || x > 1) continue;
    html += `<span class="sp-time" style="left:${(x * 100).toFixed(3)}%" ` +
            `title="${t.label} time signal, ${t.mhz} MHz (AM)">${span < 12e6 ? t.label : ""}</span>`;
  }
  el.innerHTML = html;
}

function niceStep(spanHz) {
  const steps = [1e3, 2e3, 5e3, 10e3, 20e3, 25e3, 50e3, 100e3, 200e3, 250e3, 500e3, 1e6, 2e6, 5e6, 10e6];
  const target = Math.max(4, Math.min(12, Math.floor((document.getElementById("sp-axis").clientWidth || 1000) / 90)));
  return steps.find(s => spanHz / s <= target) || 10e6;
}

function buildAxis() {
  const { lo, hi } = state.band.view;
  const span = hi - lo, step = niceStep(span);
  let html = "";
  for (let f = Math.ceil(lo / step) * step; f <= hi; f += step) {
    const p = (f - lo) / span;
    const cls = p < 0.02 ? "wf-tick wf-tick-first" : p > 0.98 ? "wf-tick wf-tick-last" : "wf-tick";
    html += `<span class="${cls}" style="left:${(p * 100).toFixed(3)}%">${fmtMHz(f, step)}</span>`;
  }
  document.getElementById("sp-axis").innerHTML = html + `<span class="sp-axis-unit">MHz</span>`;
}

// ── drawing ────────────────────────────────────────────────────────────────

/** Canvas width in device pixels, and the bin range each column covers. */
function columnMap(band) {
  const W = Math.max(64, Math.min(4096, Math.round(band.canvas.clientWidth * (window.devicePixelRatio || 1))));
  const { lo, hi } = band.view;
  const key = `${W}:${lo}:${hi}`;
  if (band.colKey === key) return band.cols;
  const f0 = band.meta.lo_hz, rbw = band.meta.rbw_hz, bins = band.meta.bins;
  const edge = new Int32Array(W + 1);
  for (let x = 0; x <= W; x++) {
    edge[x] = Math.max(0, Math.min(bins, Math.floor((lo + x * (hi - lo) / W - f0) / rbw)));
  }
  band.cols = { W, edge, key };
  band.colKey = key;
  for (const c of [band.canvas, band.trace]) if (c.width !== W) c.width = W;
  band.img = null;
  return band.cols;
}

/** A row reduced to screen columns (strongest bin per column), cached per view. */
function rowCols(row, cols) {
  if (row.key === cols.key) return row.cols;
  const { W, edge } = cols, d = row.data;
  const out = row.cols && row.cols.length === W ? row.cols : new Uint8Array(W);
  for (let x = 0; x < W; x++) {
    const a = edge[x], b = Math.max(a + 1, edge[x + 1]);
    let m = 0;
    for (let i = a; i < b && i < d.length; i++) if (d[i] > m) m = d[i];
    out[x] = m;
  }
  row.cols = out;
  row.key = cols.key;
  return out;
}

function gapSec() {
  return Math.max(6, state.pollSec * 3);
}

function render(top) {
  const band = state.band;
  const cols = columnMap(band);
  const W = cols.W, H = SP.ROWS;
  if (!band.img || band.img.width !== W) band.img = band.ctx.createImageData(W, H);
  const px = band.img.data;
  const lut = levelLut();
  const rows = band.rows;
  const dt = state.prefs.span / H, gap = gapSec();
  const acc = new Uint8Array(W);
  let k = rows.length - 1;
  while (k >= 0 && rows[k].t >= top) k--;
  for (let y = 0; y < H; y++) {
    const tHi = top - y * dt, tLo = tHi - dt;
    let n = 0;
    while (k >= 0 && rows[k].t >= tLo) {
      const c = rowCols(rows[k], cols);
      if (n === 0) acc.set(c);
      else for (let i = 0; i < W; i++) if (c[i] > acc[i]) acc[i] = c[i];
      n++; k--;
    }
    let src = n ? acc : null;
    if (!n && k >= 0) {
      const nextT = k + 1 < rows.length ? rows[k + 1].t : Infinity;
      if (tLo + dt / 2 - rows[k].t <= Math.min(gap, nextT - rows[k].t)) src = rowCols(rows[k], cols);
    }
    const o0 = y * W * 4;
    if (!src) {
      for (let i = 0; i < W; i++) { const o = o0 + i * 4; px[o] = 0; px[o + 1] = 0; px[o + 2] = 0; px[o + 3] = 255; }
      continue;
    }
    for (let i = 0; i < W; i++) {
      const o = o0 + i * 4, c = lut[src[i]] * 3;
      px[o] = paletteLut[c]; px[o + 1] = paletteLut[c + 1]; px[o + 2] = paletteLut[c + 2]; px[o + 3] = 255;
    }
  }
  band.ctx.putImageData(band.img, 0, 0);
  band.top = top;
  drawTimeAxis(top);
  drawTrace(cols);
}

/** Live spectrum of the newest row, scaled to the colour window plus margins. */
function drawTrace(cols) {
  const band = state.band, c = band.trace, g = c.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const H = Math.max(40, Math.round(c.clientHeight * dpr));
  if (c.height !== H) c.height = H;
  const W = c.width;
  g.clearRect(0, 0, W, H);
  const last = band.rows[band.rows.length - 1];
  const floor = floorDb(), top = floor + state.prefs.range + 10, bottom = floor - 10;
  const yOf = db => H - (Math.max(bottom, Math.min(top, db)) - bottom) / (top - bottom) * H;

  // Amateur bands, faintly, so the trace reads against the strip above it.
  const { lo, hi } = band.view;
  for (const b of CONFIG.bands) {
    const l = (b.lo * 1e6 - lo) / (hi - lo) * W, r = (b.hi * 1e6 - lo) / (hi - lo) * W;
    if (r < 0 || l > W) continue;
    g.fillStyle = b.color + "33";
    g.fillRect(l, 0, Math.max(1, r - l), H);
  }
  // 10 dB grid
  g.strokeStyle = "rgba(139,147,167,0.18)";
  g.fillStyle = "rgba(139,147,167,0.8)";
  g.lineWidth = 1;
  g.font = `${10 * dpr}px monospace`;
  for (let db = Math.ceil(bottom / 10) * 10; db <= top; db += 10) {
    const y = Math.round(yOf(db)) + 0.5;
    g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke();
    if (y > 12 * dpr && y < H - 2) g.fillText(`${db}`, 3 * dpr, y - 2 * dpr);
  }
  if (!last) return;
  const v = rowCols(last, cols);
  g.beginPath();
  g.moveTo(0, H);
  for (let x = 0; x < W; x++) g.lineTo(x + 0.5, yOf(byteToDb(v[x])));
  g.lineTo(W, H);
  g.closePath();
  g.fillStyle = "rgba(41,182,246,0.22)";
  g.fill();
  g.beginPath();
  for (let x = 0; x < W; x++) {
    const y = yOf(byteToDb(v[x]));
    if (x === 0) g.moveTo(0.5, y); else g.lineTo(x + 0.5, y);
  }
  g.strokeStyle = "#7fd8ff";
  g.lineWidth = Math.max(1, dpr);
  g.stroke();
}

function drawTimeAxis(top) {
  const span = state.prefs.span;
  const step = span <= 300 ? 60 : span <= 600 ? 120 : span <= 1800 ? 300 : 600;
  let html = `<span class="wf-ttick wf-ttick-now" style="top:0%">${utcHHMMSS(top)}</span>`;
  for (let t = Math.floor(top / step) * step; t > top - span; t -= step) {
    const p = (top - t) / span * 100;
    if (p < 6 || p > 94) continue;
    html += `<span class="wf-ttick" style="top:${p.toFixed(2)}%">${utcHHMM(t)}</span>`;
  }
  html += `<span class="wf-ttick wf-ttick-end" style="top:100%">−${span / 60}m</span>`;
  state.band.taxis.innerHTML = html;
}

/** Auto floor from what is on screen: 20th percentile of the newest row, minus 3 dB. */
function updateAutoFloor(immediate) {
  const band = state.band;
  const last = band.rows[band.rows.length - 1];
  if (!last) return;
  const f = byteToDb(percentileByte(rowCols(last, columnMap(band)), 0.2)) - 3;
  band.autoFloor = immediate || band.autoFloor === null ? f : band.autoFloor * 0.8 + f * 0.2;
}

function updateStats() {
  const band = state.band;
  const last = band.rows[band.rows.length - 1];
  if (!last) return;
  const v = rowCols(last, columnMap(band));
  const floor = floorDb();
  document.getElementById("sp-stats").textContent =
    `floor ${floor.toFixed(0)}${state.prefs.auto ? " (auto)" : ""} · noise ${byteToDb(percentileByte(v, 0.5)).toFixed(0)}` +
    ` · peak ${byteToDb(percentileByte(v, 0.999)).toFixed(0)} dB`;
  const c = document.querySelector("#sp-scale canvas"), g = c.getContext("2d");
  for (let x = 0; x < c.width; x++) {
    const i = Math.round(x / (c.width - 1) * 255) * 3;
    g.fillStyle = `rgb(${paletteLut[i]},${paletteLut[i + 1]},${paletteLut[i + 2]})`;
    g.fillRect(x, 0, 1, c.height);
  }
  document.querySelector("#sp-scale .wf-scale-lo").textContent = floor.toFixed(0);
  document.querySelector("#sp-scale .wf-scale-hi").textContent = `${(floor + state.prefs.range).toFixed(0)} dB`;
}

/** Coalesce redraws (wheel zoom fires fast) into one per animation frame. */
function requestDraw({ floorNow = false } = {}) {
  if (floorNow) state.floorNow = true;
  if (state.drawPending) return;
  state.drawPending = true;
  requestAnimationFrame(() => {
    state.drawPending = false;
    if (!state.band || !state.lastRowEpoch) return;
    if (state.floorNow) { updateAutoFloor(true); state.floorNow = false; }
    render(state.lastRowEpoch + 0.001);
    updateStats();
  });
}

// ── band setup and interaction ─────────────────────────────────────────────

function setupBand(meta) {
  const canvas = document.getElementById("sp-canvas");
  const band = {
    name: meta.name,
    meta,
    canvas,
    ctx: canvas.getContext("2d"),
    trace: document.getElementById("sp-trace"),
    img: null,
    rows: [],
    autoFloor: null,
    top: null,
    view: null,
    cols: null, colKey: null,
    taxis: document.getElementById("sp-taxis"),
    tip: document.getElementById("sp-tip"),
    listenEl: document.getElementById("sp-listen"),   // passband overlay (listen.js)
  };
  state.band = band;
  state.bands = { [meta.name]: band };
  document.getElementById("sp-rbw").textContent =
    `${(meta.rbw_hz / 1e3).toFixed(meta.rbw_hz < 10e3 ? 1 : 0)} kHz bins`;
  const z = state.prefs.zoom;
  if (z) setView(z[0] * 1e6, z[1] * 1e6, { save: false });
  else setView(...fullRange(band), { save: false });
}

function xToHz(ev, el) {
  const r = el.getBoundingClientRect();
  const x = Math.min(1, Math.max(0, (ev.clientX - r.left) / r.width));
  const { lo, hi } = state.band.view;
  return lo + x * (hi - lo);
}

function rowAt(t) {
  const rows = state.band.rows;
  let lo = 0, hi = rows.length - 1, k = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (rows[mid].t <= t) { k = mid; lo = mid + 1; } else hi = mid - 1;
  }
  if (k < 0) return null;
  const next = rows[k + 1];
  const limit = Math.min(gapSec(), next ? next.t - rows[k].t : gapSec());
  return t - rows[k].t <= Math.max(limit, state.prefs.span / SP.ROWS) ? rows[k] : null;
}

function showTip(ev, el) {
  const band = state.band;
  if (!band) return;
  const wrap = document.getElementById("sp-wrap").getBoundingClientRect();
  const r = el.getBoundingClientRect();
  const hz = xToHz(ev, el);
  const bin = Math.min(band.meta.bins - 1, Math.max(0, Math.floor((hz - band.meta.lo_hz) / band.meta.rbw_hz)));
  let text = `${(hz / 1e6).toFixed(hz < 10e6 ? 4 : 3)} MHz`;
  if (el === band.canvas && band.top !== null) {
    const t = band.top - (ev.clientY - r.top) / r.height * state.prefs.span;
    const row = rowAt(t);
    text += row ? ` · ${byteToDb(row.data[bin]).toFixed(1)} dB · ${utcHHMMSS(row.t)} UTC` : ` · no data · ${utcHHMMSS(t)} UTC`;
  } else {
    const last = band.rows[band.rows.length - 1];
    if (last) text += ` · ${byteToDb(last.data[bin]).toFixed(1)} dB now`;
  }
  const what = whatIsAt(hz);
  if (what) text += ` · ${what}`;
  const tip = band.tip;
  tip.textContent = text;
  tip.hidden = false;
  const x = ev.clientX - wrap.left + 12;
  tip.style.left = `${Math.max(0, Math.min(wrap.width - tip.offsetWidth - 4, x))}px`;
  tip.style.top = `${Math.max(0, ev.clientY - wrap.top - 30)}px`;
}

/** Wheel zoom, drag pan and click-to-listen on the trace and the waterfall. */
function attachPointer(el) {
  let drag = null;
  el.addEventListener("wheel", ev => {
    if (!state.band) return;
    ev.preventDefault();
    const notches = Math.max(-4, Math.min(4, ev.deltaY / (ev.deltaMode === 1 ? 3 : 100)));
    zoomAt(xToHz(ev, el), Math.pow(SP.ZOOM_STEP, notches));
  }, { passive: false });
  el.addEventListener("pointerdown", ev => {
    if (!state.band || ev.button !== 0) return;
    drag = { x: ev.clientX, lo: state.band.view.lo, hi: state.band.view.hi, moved: false, id: ev.pointerId };
  });
  el.addEventListener("pointermove", ev => {
    if (drag && ev.pointerId === drag.id) {
      const dx = ev.clientX - drag.x;
      if (!drag.moved && Math.abs(dx) >= SP.DRAG_PX) {
        drag.moved = true;
        el.setPointerCapture(ev.pointerId);
        el.classList.add("sp-dragging");
        state.band.tip.hidden = true;
      }
      if (drag.moved) {
        const hzPerPx = (drag.hi - drag.lo) / el.getBoundingClientRect().width;
        setView(drag.lo - dx * hzPerPx, drag.hi - dx * hzPerPx, { save: false });
        return;
      }
    }
    showTip(ev, el);
  });
  const end = ev => {
    if (!drag || ev.pointerId !== drag.id) return;
    const wasDrag = drag.moved;
    drag = null;
    el.classList.remove("sp-dragging");
    if (wasDrag) { savePrefs(); return; }
    if (ev.type === "pointerup" && window.Listen) {
      const hz = xToHz(ev, el);
      window.Listen.clickBand({ name: window.Listen.bandNameAt(hz) }, hz);
    }
  };
  el.addEventListener("pointerup", end);
  el.addEventListener("pointercancel", end);
  el.addEventListener("mouseleave", () => { if (!drag && state.band) state.band.tip.hidden = true; });
}

// ── data ───────────────────────────────────────────────────────────────────

function addRows(rows) {
  const band = state.band;
  for (const [seq, t, b64] of rows) {
    if (band.rows.length && t <= band.rows[band.rows.length - 1].t) continue;
    band.rows.push({ seq, t, data: decodeRow(b64), cols: null, key: null });
  }
  if (!band.rows.length) return;
  const oldest = band.rows[band.rows.length - 1].t - SP.MAX_SPAN - 60;
  let drop = 0;
  while (drop < band.rows.length && band.rows[drop].t < oldest) drop++;
  if (drop) band.rows.splice(0, drop);
}

function setStatus(kind, label) {
  document.getElementById("sp-status-dot").className = `status-dot status-${kind}`;
  document.getElementById("sp-status-label").textContent = label;
}

function showMessage(text) {
  const el = document.getElementById("sp-message");
  el.hidden = !text;
  el.textContent = text || "";
}

function schedule(ms) {
  clearTimeout(state.timer);
  state.timer = setTimeout(poll, ms);
}

async function poll() {
  if (state.paused || !state.active || document.hidden) {
    setStatus("checking", state.paused ? "Paused" : "Idle (tab hidden)");
    return;
  }
  try {
    const res = await fetch(`/api/spectrum?since=${state.seq}&span=${state.prefs.span}`, { cache: "no-store" });
    const payload = await res.json();
    if (payload.poll_sec) {
      state.pollSec = payload.poll_sec;
      SP.POLL_MS = Math.max(500, payload.poll_sec * 1000);
    }
    if (res.ok && payload.starting) {
      setStatus("checking", "Starting radiod spectrum channel…");
      showMessage("");
      schedule(1500);
      return;
    }
    const meta = payload.bands && Object.values(payload.bands)[0];
    if (!res.ok || !payload.running || !meta) {
      setStatus("disconnected", "Unavailable");
      showMessage(payload.error || `Spectrum service returned HTTP ${res.status}`);
      schedule(SP.RETRY_MS);
      return;
    }
    showMessage("");
    const restarted = payload.seq < state.seq;
    const changed = !state.band || state.band.meta.bins !== meta.bins ||
                    state.band.meta.lo_hz !== meta.lo_hz || state.band.meta.rbw_hz !== meta.rbw_hz;
    if (restarted) state.seq = 0;
    if (changed) setupBand(meta);
    state.dbMin = payload.db_min; state.dbMax = payload.db_max;
    addRows(meta.rows);
    state.seq = Math.max(state.seq, payload.seq);
    if (meta.rows.length) {
      state.lastRowEpoch = Math.max(state.lastRowEpoch || 0, meta.rows[meta.rows.length - 1][1]);
      updateAutoFloor(state.band.autoFloor === null);
    }
    requestDraw();
    if (state.lastRowEpoch) {
      const age = Math.round(Date.now() / 1000 - state.lastRowEpoch);
      document.getElementById("sp-updated").textContent = `Last row: ${utcHHMMSS(state.lastRowEpoch)} UTC`;
      setStatus(age < 10 ? "connected" : "dberror", age < 10 ? "Live" : `Stale (${age}s)`);
    } else {
      setStatus("checking", "Starting radiod spectrum channel…");
    }
    schedule(SP.POLL_MS);
  } catch (e) {
    setStatus("disconnected", "Disconnected");
    showMessage(`Cannot reach the dashboard server: ${e.message}`);
    schedule(SP.RETRY_MS);
  }
}

function resume() {
  if (!state.paused && state.active && !document.hidden) schedule(0);
}

// ── controls ───────────────────────────────────────────────────────────────

function initControls() {
  const $ = id => document.getElementById(id);
  const auto = $("sp-auto"), floor = $("sp-floor"), range = $("sp-range-db");
  const palette = $("sp-palette"), span = $("sp-span"), pause = $("sp-pause"), zoomsel = $("sp-zoomsel");

  // Zoom presets: the whole span, then every HF amateur band, highest first.
  zoomsel.innerHTML = `<option value="full">Whole span</option>` +
    CONFIG.hfBands.map(id => `<option value="${id}">${CONFIG.bandLabel(id)}</option>`).join("") +
    `<option value="custom" hidden>Custom</option>`;

  function showFloor() {
    floor.disabled = state.prefs.auto;
    floor.value = state.prefs.auto ? "" : state.prefs.floor;
  }
  auto.checked = state.prefs.auto;
  showFloor();
  range.value = state.prefs.range;
  palette.value = state.prefs.palette;
  span.value = String(state.prefs.span);

  auto.addEventListener("change", () => {
    state.prefs.auto = auto.checked;
    if (!auto.checked && state.band?.autoFloor !== null && state.band) state.prefs.floor = Math.round(state.band.autoFloor);
    showFloor(); savePrefs(); requestDraw();
  });
  floor.addEventListener("change", () => { state.prefs.floor = Number(floor.value) || -130; savePrefs(); requestDraw(); });
  range.addEventListener("change", () => {
    state.prefs.range = Math.min(90, Math.max(5, Number(range.value) || 40));
    range.value = state.prefs.range; savePrefs(); requestDraw();
  });
  palette.addEventListener("change", () => {
    state.prefs.palette = palette.value; paletteLut = buildPalette(palette.value); savePrefs(); requestDraw();
  });
  span.addEventListener("change", () => {
    const longer = Number(span.value) > state.prefs.span;
    state.prefs.span = Number(span.value); savePrefs(); requestDraw();
    if (longer) { state.seq = 0; resume(); }      // fetch the older rows the server still has
  });
  pause.addEventListener("click", () => {
    state.paused = !state.paused;
    pause.textContent = state.paused ? "Resume" : "Pause";
    if (state.paused) { clearTimeout(state.timer); setStatus("checking", "Paused"); } else resume();
  });
  zoomsel.addEventListener("change", () => {
    if (!state.band) return;
    if (zoomsel.value === "full") setView(...fullRange(state.band));
    else if (zoomsel.value !== "custom") { const b = CONFIG.band(zoomsel.value); zoomToMHz(b.lo, b.hi); }
  });
  $("sp-zoom-in").addEventListener("click", () => {
    if (state.band) zoomAt((state.band.view.lo + state.band.view.hi) / 2, 1 / 2);
  });
  $("sp-zoom-out").addEventListener("click", () => {
    if (state.band) zoomAt((state.band.view.lo + state.band.view.hi) / 2, 2);
  });
  $("sp-zoom-full").addEventListener("click", () => { if (state.band) setView(...fullRange(state.band)); });
  $("sp-open-wf").addEventListener("click", () => {
    if (window.parent !== window) window.parent.postMessage({ type: "frc-open", view: "waterfall" }, window.location.origin);
    else window.location.href = "/waterfall";
  });
  // Strip: click a band to zoom to it.
  $("sp-strip").addEventListener("click", ev => {
    const seg = ev.target.closest("[data-zoom], [data-lo]");
    if (!seg || !state.band) return;
    if (seg.dataset.zoom) { const b = CONFIG.band(seg.dataset.zoom); zoomToMHz(b.lo, b.hi); }
    else zoomToMHz(Number(seg.dataset.lo), Number(seg.dataset.hi));
  });

  attachPointer($("sp-canvas"));
  attachPointer($("sp-trace"));

  // Keep the column map matched to the canvas size.
  let resizeTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => { if (state.band) { updateZoomUi(); requestDraw(); } }, 120);
  });
}

// Parent dashboard (both.html) tells us when our tab is shown or hidden.
window.addEventListener("message", ev => {
  if (ev.origin !== window.location.origin || !ev.data || ev.data.type !== "frc-tab") return;
  state.active = ev.data.active === "spectrum-frame";
  if (state.active) {
    resume();
    // Hidden iframes have no layout: re-measure once we're visible again.
    if (state.band) { updateZoomUi(); requestDraw(); }
  } else clearTimeout(state.timer);
});
document.addEventListener("visibilitychange", () => { if (!document.hidden) resume(); });
window.addEventListener("storage", ev => {
  if (ev.key === "bandLabels" && state.band) updateZoomUi();
});

document.addEventListener("DOMContentLoaded", async () => {
  loadPrefs();
  paletteLut = buildPalette(state.prefs.palette);
  initControls();
  savePrefs();
  if (typeof CONFIG.loadStation === "function") {
    await CONFIG.loadStation();
    if (CONFIG.station.callsign && CONFIG.station.callsign !== "Unknown") {
      document.getElementById("title").textContent = `Full HF Spectrum, 0–30 MHz — ${CONFIG.station.callsign}`;
    }
  }
  poll();
});
