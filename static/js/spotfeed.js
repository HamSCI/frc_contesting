/**
 * spotfeed.js: reads the compact /spots answer.
 *
 * The server sends the spots of a window as one envelope:
 *   {"v":1, "rx":{"sign","lat","lon"}, "fields":[...], "rows":[[...],...],
 *    "last_id":<int>, "window_start":<epoch s>, "gen":<int>}
 * with the receiver given once and each spot as one array, in "fields" order
 * (see services/spots.py fetch_spots_for_map).
 *
 * decodeSpots() turns it back into the objects the old /spots answer gave,
 * with the same keys in the same order, so map_ft.js, states.js and bands.js
 * read them as before.  rx_sign/rx_lat/rx_lon come from "rx"; a key the
 * server no longer sends (dt, sync: no page reads them) comes back null.
 */

const SPOT_KEYS = ["drift", "frequency", "band", "mode", "rx_lat", "rx_lon", "rx_sign", "snr",
                   "power", "dt", "sync", "time", "tx_lat", "tx_lon", "tx_sign"];

function decodeSpots(json) {
  const rx = json.rx || {};
  const rxVal = { rx_sign: rx.sign ?? null, rx_lat: rx.lat ?? null, rx_lon: rx.lon ?? null };
  const fields = json.fields || [];
  // The table answer (/tbspots) adds the transmitter's CQ zone.
  const keys = fields.includes("cq_zone") ? SPOT_KEYS.concat("cq_zone") : SPOT_KEYS;
  const col = keys.map(k => fields.indexOf(k));
  return (json.rows || []).map(row => {
    const o = {};
    for (let i = 0; i < keys.length; i++) {
      const k = keys[i];
      o[k] = k in rxVal ? rxVal[k] : (col[i] >= 0 ? row[col[i]] : null);
    }
    return o;
  });
}

/**
 * The time window in minutes from the page's window box: a whole number from
 * 1 to 1440, what the server accepts.  An empty, zero or unreadable value
 * gives fallback, as the pages always did.
 */
const WINDOW_MAX_MIN = 1440;

function windowMinutes(value, fallback) {
  const n = Number(value);
  if (!n || !Number.isFinite(n)) return fallback;
  return Math.min(WINDOW_MAX_MIN, Math.max(1, Math.round(n)));
}

// windowMinutes() of the box's value; a value it had to clamp (2000, 7.5)
// is written back, so the box shows the window the page fetched.
function readWindow(box, fallback) {
  const m = windowMinutes(box.value, fallback);
  const n = Number(box.value);
  if (n && Number.isFinite(n) && n !== m) box.value = String(m);
  return m;
}

/**
 * SpotFeed: one page's spots for a window, kept current by asking the server
 * only for spots it lacks.
 *
 *   const feed = new SpotFeed("spots", 15);
 *   feed.setMinutes(15); await feed.refresh(); render(feed.spots);
 *
 * The first refresh fetches the whole window.  Each later one adds
 * &after_id=<last_id of the previous answer>, so the server sends only spots
 * written since; the feed merges them in and drops spots older than the
 * answer's window_start.  feed.spots then equals what one full fetch would
 * decode to, in the server's order: ascending ts, then id.  (The table
 * answer carries no ts; there the feed uses the minute of the "time" label,
 * so within one minute it orders by id.  The table only counts spots.)
 *
 * It fetches the whole window again after a change of minutes, after any
 * failed fetch or decode, when the answer's gen differs from the one it holds
 * (the store emptied or was re-made, so its ids may start over), and when the
 * server's last_id falls below the one it holds.
 *
 * feed.spots is a new array after each refresh that changes it; an array
 * handed out earlier never changes, so a page may keep one.  Refreshes run
 * one at a time: one asked while another runs waits for it.
 */
class SpotFeed {
  constructor(endpoint, minutes, fetchFn) {
    this.endpoint = endpoint;
    this.minutes = Number(minutes);
    this._fetch = fetchFn || (url => fetch(url));
    this._spots = [];
    this._keys = [];          // [ts, id] per spot, parallel to _spots
    this._lastId = null;      // null: the next refresh fetches in full
    this._gen = null;         // the store generation of the spots held
    this._queue = Promise.resolve();
  }

  get spots() { return this._spots; }

  setMinutes(m) {
    m = Number(m);
    if (m !== this.minutes) {
      this.minutes = m;
      this._lastId = null;
    }
  }

  refresh() {
    const run = this._queue.then(() => this._refresh());
    this._queue = run.catch(() => {});
    return run;
  }

  async _refresh() {
    const minutes = this.minutes;
    const after = this._lastId;
    let url = `${this.endpoint}?lastInterval=${minutes}`;
    if (after !== null) url += `&after_id=${after}`;
    try {
      const res = await this._fetch(url);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      if (this.minutes !== minutes) return;          // the window changed meanwhile
      if (after !== null && (json.gen !== this._gen || !(json.last_id >= after))) {
        this._lastId = null;                         // the store's ids started over
        return this._refresh();
      }
      const spots = decodeSpots(json);
      const keys = spotKeys(json);
      if (after === null) this._set(spots, keys);
      else this._merge(spots, keys);
      this._expire(json.window_start);
      this._lastId = json.last_id;
      this._gen = json.gen;
    } catch (e) {
      this._lastId = null;
      throw e;
    }
  }

  _set(spots, keys) {
    this._spots = spots;
    this._keys = keys;
  }

  _merge(spots, keys) {
    if (!spots.length) return;
    const a = this._keys, b = keys;
    if (!a.length || cmpKey(a[a.length - 1], b[0]) <= 0) {
      this._set(this._spots.concat(spots), a.concat(b));
      return;
    }
    // Late spots (WSPR uploads after its two-minute slot) land among older ones.
    const outS = [], outK = [];
    let i = 0, j = 0;
    while (i < a.length && j < b.length) {
      if (cmpKey(a[i], b[j]) <= 0) { outS.push(this._spots[i]); outK.push(a[i]); i++; }
      else { outS.push(spots[j]); outK.push(b[j]); j++; }
    }
    for (; i < a.length; i++) { outS.push(this._spots[i]); outK.push(a[i]); }
    for (; j < b.length; j++) { outS.push(spots[j]); outK.push(b[j]); }
    this._set(outS, outK);
  }

  _expire(windowStart) {
    if (!Number.isFinite(windowStart)) return;
    let n = 0;
    while (n < this._keys.length && this._keys[n][0] < windowStart) n++;
    if (n) this._set(this._spots.slice(n), this._keys.slice(n));
  }
}

function cmpKey(x, y) { return x[0] - y[0] || x[1] - y[1]; }

// [ts, id] for each row: ts from the "ts" field, else the start of the
// "YYMMDD HHMM" minute (UTC) the table answer gives.  window_start falls on a
// minute, so the minute decides window membership exactly.
function spotKeys(json) {
  const fields = json.fields || [];
  const id = fields.indexOf("id"), ts = fields.indexOf("ts"), time = fields.indexOf("time");
  if (id < 0 || (ts < 0 && time < 0)) throw new Error("answer lacks id and ts");
  return json.rows.map(r => [ts >= 0 ? r[ts] : minuteOf(r[time]), r[id]]);
}

function minuteOf(label) {
  const m = /^(\d\d)(\d\d)(\d\d) (\d\d)(\d\d)$/.exec(label || "");
  if (!m) return NaN;
  return Date.UTC(2000 + +m[1], m[2] - 1, +m[3], +m[4], +m[5]) / 1000;
}

/**
 * Visibility-aware polling.
 *
 * A page counts as "live" when its document is visible and, if it sits in an
 * iframe of the combined view, its tab is the active one.  A page opened on
 * its own (no parent window) is always active.  A framed page learns its
 * state from the shell's {type:"frc-tab", active:<frame id>} messages, and
 * asks for the current one at start with {type:"frc-hello"}; until the shell
 * answers it counts as inactive.
 *
 * env is for tests; pages use the defaults.
 */
// One default env per page, so every call without env shares one activity
// (listeners, hello timers, fetch records).
let _defaultEnv = null;
function pageEnv(env) {
  if (env) return env;
  return _defaultEnv || (_defaultEnv = { document, window, setTimeout: (f, ms) => setTimeout(f, ms),
    clearTimeout: t => clearTimeout(t), now: () => Date.now() });
}
function _resetDefaultEnv() { _defaultEnv = null; }   // for tests

const _activities = new WeakMap();
const HELLO_FALLBACK_MS = 2000;     // no shell answer by then: count as active
const HELLO_RESEND_MS = [500, 1000];

function pageActivity(env) {
  env = pageEnv(env);
  if (_activities.has(env)) return _activities.get(env);
  const doc = env.document, win = env.window;
  const framed = !!win.parent && win.parent !== win;
  let tabActive = !framed;
  const subs = new Set();
  const live = () => !doc.hidden && tabActive;
  const notify = () => { for (const f of [...subs]) f(live()); };
  let myId = null;
  try { myId = win.frameElement ? win.frameElement.id : null; } catch (e) { /* cross-origin */ }
  doc.addEventListener("visibilitychange", notify);
  if (framed) {
    const origin = (win.location && win.location.origin) || "*";
    const timers = [];
    let heard = false;
    const hello = () => {
      try { win.parent.postMessage({ type: "frc-hello" }, origin); } catch (e) { /* no shell */ }
    };
    win.addEventListener("message", ev => {
      if (origin !== "*" && ev.origin !== origin) return;
      if (!ev.data || ev.data.type !== "frc-tab") return;
      heard = true;
      timers.forEach(t => env.clearTimeout(t));
      const was = tabActive;
      tabActive = ev.data.active === myId;
      if (tabActive !== was) notify();
    });
    hello();
    // The shell may not be listening yet: ask again, then give up and run.
    HELLO_RESEND_MS.forEach(ms => timers.push(env.setTimeout(() => { if (!heard) hello(); }, ms)));
    timers.push(env.setTimeout(() => {
      if (heard) return;
      heard = true;
      if (!tabActive) { tabActive = true; notify(); }
    }, HELLO_FALLBACK_MS));
  }
  // One record per page of when and how often data was fetched, so any fetch
  // (first, event-driven, stale, periodic) postpones every poll by a period.
  const fetched = {};
  const act = {
    live,
    subscribe(f) { subs.add(f); return () => subs.delete(f); },
    last(key, init) { if (!(key in fetched)) fetched[key] = { at: init, n: 0 }; return fetched[key]; },
    mark(key) { const r = act.last(key, env.now()); r.at = env.now(); r.n++; },
  };
  _activities.set(env, act);
  return act;
}

/**
 * Run fn every periodMs, but only while the page is live.  On becoming live
 * again, run it once at once if the last fetch lies a full period back.
 * Fetches made through refetchWhenLive (same key) count as that last fetch.
 * One timer at most.  periodMs <= 0 means no polling.  Returns {stop()}.
 * key names the data (default "spots"); pollers of unrelated data use their own.
 */
function pollWhileVisible(fn, periodMs, env, key) {
  env = pageEnv(env);
  key = key || "spots";
  const act = pageActivity(env);
  const rec = act.last(key, env.now());
  let timer = null, stopped = false;
  const clear = () => { if (timer !== null) { env.clearTimeout(timer); timer = null; } };
  const run = () => { act.mark(key); fn(); };
  function arm() {
    clear();
    if (stopped || !(periodMs > 0) || !act.live()) return;
    timer = env.setTimeout(() => {
      timer = null;
      if (env.now() - rec.at >= periodMs) run();    // else a fetch intervened
      arm();
    }, Math.max(0, rec.at + periodMs - env.now()));
  }
  const unsub = act.subscribe(isLive => {
    if (stopped) return;
    if (!isLive) { clear(); return; }
    if (periodMs > 0 && env.now() - rec.at >= periodMs) run();
    arm();
  });
  arm();
  return { stop() { stopped = true; clear(); unsub(); } };
}

/**
 * For refetches a page is asked to do (another frame changed a setting):
 * request() runs fn now when the page is live; otherwise it marks the page
 * stale and fn runs once when the page becomes live, unless a poll has
 * fetched in the meantime.  Returns {request, stop}.
 */
function refetchWhenLive(fn, env, key) {
  env = pageEnv(env);
  key = key || "spots";
  const act = pageActivity(env);
  const rec = act.last(key, env.now());
  let staleAt = null;                 // fetch count when the mark was taken
  const run = () => { staleAt = null; act.mark(key); fn(); };
  const unsub = act.subscribe(isLive => { if (isLive && staleAt !== null && rec.n === staleAt) run(); else if (isLive) staleAt = null; });
  return {
    request() { if (act.live()) run(); else staleAt = rec.n; },
    stop() { unsub(); },
  };
}

if (typeof module !== "undefined") module.exports = { decodeSpots, SPOT_KEYS, SpotFeed, windowMinutes, readWindow, pollWhileVisible, refetchWhenLive, _resetDefaultEnv };
