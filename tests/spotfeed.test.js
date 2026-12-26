// decodeSpots: the compact /spots answer back to the objects the old /spots gave.
// Run: node tests/spotfeed.test.js
const assert = require("assert");
const { decodeSpots } = require("../static/js/spotfeed.js");

const answer = {
  v: 1,
  rx: { sign: "W3USR/06", lat: 41.1875, lon: -75.625 },
  fields: ["id", "ts", "time", "band", "mode", "frequency", "snr", "drift", "power", "tx_sign", "tx_lat", "tx_lon"],
  rows: [
    [7, 1798156200, "261224 2350", "40m", "ft8", 7.074, -5, null, null, "K1AAA", 41.729166666666664, -73.375],
    [9, 1798156800, "261225 0000", "10m", "wspr", 28.0746, -12, 1, 23, "K1CCC", 32.5, -97.0],
  ],
  last_id: 9,
  window_start: 1798156200,
};

const out = decodeSpots(answer);
assert.deepStrictEqual(out, [
  { drift: null, frequency: 7.074, band: "40m", mode: "ft8", rx_lat: 41.1875, rx_lon: -75.625,
    rx_sign: "W3USR/06", snr: -5, power: null, dt: null, sync: null, time: "261224 2350",
    tx_lat: 41.729166666666664, tx_lon: -73.375, tx_sign: "K1AAA" },
  { drift: 1, frequency: 28.0746, band: "10m", mode: "wspr", rx_lat: 41.1875, rx_lon: -75.625,
    rx_sign: "W3USR/06", snr: -12, power: 23, dt: null, sync: null, time: "261225 0000",
    tx_lat: 32.5, tx_lon: -97.0, tx_sign: "K1CCC" },
]);
// Same key order as the old objects.
assert.deepStrictEqual(Object.keys(out[0]),
  ["drift", "frequency", "band", "mode", "rx_lat", "rx_lon", "rx_sign", "snr", "power", "dt", "sync",
   "time", "tx_lat", "tx_lon", "tx_sign"]);

// Fields come by name, not position; a field the server leaves out comes back null.
const reordered = decodeSpots({ v: 1, rx: { sign: "X", lat: 1, lon: 2 }, fields: ["tx_sign", "snr"],
                                rows: [["G4BBB", 3]], last_id: 1, window_start: 0 });
assert.strictEqual(reordered[0].tx_sign, "G4BBB");
assert.strictEqual(reordered[0].snr, 3);
assert.strictEqual(reordered[0].frequency, null);
assert.strictEqual(reordered[0].rx_lon, 2);

// No spots: an empty list.
assert.deepStrictEqual(decodeSpots({ v: 1, rx: { sign: "X", lat: 0, lon: 0 }, fields: [], rows: [],
                                     last_id: 0, window_start: 0 }), []);
// The table answer: the CQ zone comes back as cq_zone; the map answer has no such key.
const table = decodeSpots({ v: 1, fields: ["id", "time", "band", "mode", "cq_zone"],
                            rows: [[7, "261224 2350", "40m", "ft8", 5]], last_id: 7, window_start: 0 });
assert.strictEqual(table[0].cq_zone, 5);
assert.strictEqual(table[0].time, "261224 2350");
assert.strictEqual(table[0].band, "40m");
assert.strictEqual(table[0].rx_sign, null);
assert.ok(!("cq_zone" in reordered[0]));
console.log("spotfeed: decodeSpots OK");

// ---- SpotFeed: incremental refresh with a fake fetch ----
const test = require("node:test");
const { SpotFeed } = require("../static/js/spotfeed.js");

const MAP_FIELDS = ["id", "ts", "time", "band", "mode", "frequency", "snr", "drift", "power",
                    "tx_sign", "tx_lat", "tx_lon"];
const RX = { sign: "W3USR/06", lat: 41.1875, lon: -75.625 };
const row = (id, ts, call) => [id, ts, "261225 0000", "20m", "ft8", 14.074, -5, null, null,
                               call || `K${id}`, 40, -75];
const env = (rows, lastId, windowStart) => ({ v: 1, rx: RX, fields: MAP_FIELDS, rows,
                                              last_id: lastId, window_start: windowStart });

// A fake fetch: replies[i] answers the i-th call (an envelope, an Error to throw,
// or a number for an HTTP status); every URL asked is kept in urls.
function fakeFetch(replies) {
  const urls = [];
  const fn = async url => {
    urls.push(url);
    const r = replies.shift();
    if (r instanceof Error) throw r;
    if (typeof r === "number") return { ok: false, status: r, json: async () => ({}) };
    return { ok: true, status: 200, json: async () => r };
  };
  return { fn, urls };
}
const calls = feed => feed.spots.map(s => s.tx_sign);

test("first refresh is full, the next asks after_id and merges in (ts, id) order", async () => {
  const f = fakeFetch([
    env([row(1, 100), row(2, 160), row(3, 220)], 3, 60),
    // id 5 came late, with a ts before ids 2 and 3; id 4 is the newest.
    env([row(5, 130), row(4, 280)], 5, 60),
  ]);
  const feed = new SpotFeed("spots", 15, f.fn);
  assert.deepStrictEqual(feed.spots, []);
  await feed.refresh();
  assert.deepStrictEqual(calls(feed), ["K1", "K2", "K3"]);
  await feed.refresh();
  assert.deepStrictEqual(f.urls, ["spots?lastInterval=15", "spots?lastInterval=15&after_id=3"]);
  assert.deepStrictEqual(calls(feed), ["K1", "K5", "K2", "K3", "K4"]);
  // The objects are decodeSpots' objects, keys and all.
  assert.deepStrictEqual(feed.spots[0], decodeSpots(env([row(1, 100)], 1, 60))[0]);
});

test("equal ts orders by id", async () => {
  const f = fakeFetch([env([row(2, 100), row(4, 100)], 4, 0), env([row(6, 90), row(5, 100)], 6, 0)]);
  const feed = new SpotFeed("spots", 15, f.fn);
  await feed.refresh();
  await feed.refresh();
  assert.deepStrictEqual(calls(feed), ["K6", "K2", "K4", "K5"]);
});

test("spots older than window_start drop out", async () => {
  const f = fakeFetch([env([row(1, 100), row(2, 160), row(3, 220)], 3, 60),
                       env([row(4, 300)], 4, 161), env([], 4, 400)]);
  const feed = new SpotFeed("spots", 5, f.fn);
  await feed.refresh();
  const before = feed.spots;
  await feed.refresh();
  assert.deepStrictEqual(calls(feed), ["K3", "K4"]);
  assert.deepStrictEqual(before.map(s => s.tx_sign), ["K1", "K2", "K3"], "an earlier list stays as it was");
  await feed.refresh();
  assert.deepStrictEqual(feed.spots, []);
  assert.strictEqual(f.urls[2], "spots?lastInterval=5&after_id=4");
});

test("nothing new keeps the list and asks with the same after_id", async () => {
  const f = fakeFetch([env([row(1, 100)], 9, 0), env([], 9, 0), env([], 9, 0)]);
  const feed = new SpotFeed("spots", 15, f.fn);
  await feed.refresh();
  await feed.refresh();
  await feed.refresh();
  assert.deepStrictEqual(f.urls.slice(1), ["spots?lastInterval=15&after_id=9", "spots?lastInterval=15&after_id=9"]);
  assert.deepStrictEqual(calls(feed), ["K1"]);
});

test("last_id below the feed's own: the store was re-created, so it fetches in full", async () => {
  const f = fakeFetch([env([row(10, 100), row(11, 110)], 11, 0),
                       env([], 2, 0),                          // ids went backwards
                       env([row(1, 120, "NEW1"), row(2, 130, "NEW2")], 2, 0)]);
  const feed = new SpotFeed("spots", 15, f.fn);
  await feed.refresh();
  await feed.refresh();
  assert.deepStrictEqual(f.urls, ["spots?lastInterval=15", "spots?lastInterval=15&after_id=11",
                                  "spots?lastInterval=15"]);
  assert.deepStrictEqual(calls(feed), ["NEW1", "NEW2"]);
});

test("a new store generation (ids reused past the feed's own) fetches in full", async () => {
  // The feed holds ids 1..5 from generation 111.  The store is then re-made
  // (generation 222) and its ids, restarted at 1, have reached 8 already:
  // last_id alone (8 >= 5) cannot tell, so gen must.
  const genEnv = (rows, lastId, gen) => ({ ...env(rows, lastId, 0), gen });
  const old = [1, 2, 3, 4, 5].map(i => row(i, 100 + i, `OLD${i}`));
  const fresh = [1, 2, 3, 4, 5, 6, 7, 8].map(i => row(i, 200 + i, `NEW${i}`));
  const full = genEnv(fresh, 8, 222);
  const f = fakeFetch([genEnv(old, 5, 111), genEnv(fresh.slice(5), 8, 222), full]);
  const feed = new SpotFeed("spots", 15, f.fn);
  await feed.refresh();
  await feed.refresh();
  assert.deepStrictEqual(f.urls, ["spots?lastInterval=15", "spots?lastInterval=15&after_id=5",
                                  "spots?lastInterval=15"]);
  assert.deepStrictEqual(feed.spots, decodeSpots(full));
});

test("the same generation keeps asking after_id", async () => {
  const genEnv = (rows, lastId, gen) => ({ ...env(rows, lastId, 0), gen });
  const f = fakeFetch([genEnv([row(1, 100)], 1, 7), genEnv([row(2, 110)], 2, 7),
                       genEnv([], 2, 7)]);
  const feed = new SpotFeed("spots", 15, f.fn);
  await feed.refresh();
  await feed.refresh();
  await feed.refresh();
  assert.deepStrictEqual(f.urls.slice(1), ["spots?lastInterval=15&after_id=1",
                                           "spots?lastInterval=15&after_id=2"]);
  assert.deepStrictEqual(calls(feed), ["K1", "K2"]);
});

test("a minutes change fetches in full; the same minutes do not", async () => {
  const f = fakeFetch([env([row(1, 100)], 1, 0), env([row(2, 50), row(1, 100)], 2, 0),
                       env([row(3, 200)], 3, 0)]);
  const feed = new SpotFeed("spots", 15, f.fn);
  await feed.refresh();
  feed.setMinutes(60);
  await feed.refresh();
  feed.setMinutes("60");
  await feed.refresh();
  assert.deepStrictEqual(f.urls, ["spots?lastInterval=15", "spots?lastInterval=60",
                                  "spots?lastInterval=60&after_id=2"]);
  assert.deepStrictEqual(calls(feed), ["K2", "K1", "K3"]);
});

test("an error keeps the spots, rethrows, and the next refresh fetches in full", async () => {
  const f = fakeFetch([env([row(1, 100)], 1, 0), new Error("network down"), 500,
                       { v: 1, rows: "garbage" },
                       env([row(1, 100), row(2, 110)], 2, 0), env([row(3, 120)], 3, 0)]);
  const feed = new SpotFeed("spots", 15, f.fn);
  await feed.refresh();
  await assert.rejects(feed.refresh(), /network down/);
  assert.deepStrictEqual(calls(feed), ["K1"]);
  await assert.rejects(feed.refresh(), /HTTP 500/);
  await assert.rejects(feed.refresh());
  assert.deepStrictEqual(calls(feed), ["K1"]);
  await feed.refresh();
  await feed.refresh();
  assert.deepStrictEqual(f.urls, ["spots?lastInterval=15", "spots?lastInterval=15&after_id=1",
                                  "spots?lastInterval=15", "spots?lastInterval=15",
                                  "spots?lastInterval=15", "spots?lastInterval=15&after_id=2"]);
  assert.deepStrictEqual(calls(feed), ["K1", "K2", "K3"]);
});

test("overlapping refreshes run one after the other, so no spot comes twice", async () => {
  const f = fakeFetch([env([row(1, 100)], 1, 0), env([row(2, 110)], 2, 0), env([], 2, 0)]);
  const feed = new SpotFeed("spots", 15, f.fn);
  await Promise.all([feed.refresh(), feed.refresh(), feed.refresh()]);
  assert.deepStrictEqual(f.urls, ["spots?lastInterval=15", "spots?lastInterval=15&after_id=1",
                                  "spots?lastInterval=15&after_id=2"]);
  assert.deepStrictEqual(calls(feed), ["K1", "K2"]);
});

test("a minutes change during a fetch discards that answer", async () => {
  let release;
  const gate = new Promise(r => { release = r; });
  const replies = [env([row(1, 100)], 1, 0), env([row(2, 110)], 2, 0)];
  const urls = [];
  const fn = async url => {
    urls.push(url);
    const r = replies.shift();
    if (urls.length === 1) await gate;
    return { ok: true, json: async () => r };
  };
  const feed = new SpotFeed("spots", 15, fn);
  const p = feed.refresh();
  await new Promise(r => setImmediate(r));          // the fetch for 15 minutes is under way
  assert.strictEqual(urls.length, 1);
  feed.setMinutes(30);
  release();
  await p;
  assert.deepStrictEqual(feed.spots, []);
  await feed.refresh();
  assert.deepStrictEqual(urls, ["spots?lastInterval=15", "spots?lastInterval=30"]);
  assert.deepStrictEqual(calls(feed), ["K2"]);
});

test("the table answer, without ts, expires by its minute label", async () => {
  const fields = ["id", "time", "band", "mode", "cq_zone"];
  const t = (rows, lastId, ws) => ({ v: 1, fields, rows, last_id: lastId, window_start: ws });
  // 261225 0000 UTC = 1798156800; 2359 the minute before.
  const f = fakeFetch([t([[1, "261224 2359", "40m", "ft8", 5], [2, "261225 0000", "20m", "ft8", 8]], 2, 1798156740),
                       t([[3, "261225 0001", "20m", "ft4", 4]], 3, 1798156800)]);
  const feed = new SpotFeed("tbspots", 2, f.fn);
  await feed.refresh();
  await feed.refresh();
  assert.deepStrictEqual(f.urls[1], "tbspots?lastInterval=2&after_id=2");
  assert.deepStrictEqual(feed.spots.map(s => s.cq_zone), [8, 4]);
});
