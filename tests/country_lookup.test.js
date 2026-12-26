// Country lookup for every 4-character grid in W2NAF's trial store (tests/data/grids.txt).
// grid-countries.tsv records what the dashboard shows today, from countries.geojson.
// The second test records why ne_50m_admin_0 could not replace that file.
const test = require("node:test");
const assert = require("assert");
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const ROOT = path.join(__dirname, "..");
const read = (p) => fs.readFileSync(path.join(ROOT, p), "utf8");

function loadUtils(fetchTable) {
  const ctx = {
    console: { log() {}, error: console.error },
    fetch: async (u) => ({ json: async () => JSON.parse(read(fetchTable[u] || u)) }),
    document: {}, window: {}, CONFIG: {},
  };
  vm.createContext(ctx);
  vm.runInContext(read("static/js/turf.min.js"), ctx);
  vm.runInContext(read("static/js/utils.js") +
    "\n;this.__x={loadCountryPolygons,lookupCountry,gridToLatLon,withBBoxes,setFeat(f){countryFeat=f}};", ctx);
  return ctx.__x;
}

const expected = read("tests/data/grid-countries.tsv").split("\n").filter(Boolean)
  .map((l) => l.split("\t"));

test("grid list and expectations cover the same 1465 grids", () => {
  const grids = read("tests/data/grids.txt").split("\n").filter(Boolean);
  assert.strictEqual(grids.length, 1465);
  assert.deepStrictEqual(expected.map((e) => e[0]), grids);
});

test("lookupCountry names every grid as the dashboard does today", async () => {
  const x = loadUtils({});
  await x.loadCountryPolygons();
  const bad = [];
  for (const [g, want] of expected) {
    const [lat, lon] = x.gridToLatLon(g);
    const got = x.lookupCountry(lat, lon);
    if (got !== want) bad.push(`${g}: ${want} -> ${got}`);
  }
  assert.deepStrictEqual(bad, []);
});

test("ne_50m_admin_0 (ADMIN) would change 7 of 1465 grids, so it stays out", () => {
  const x = loadUtils({});
  const d = JSON.parse(read("static/vendor/basemap/ne_50m_admin_0_countries.json"));
  x.setFeat(x.withBBoxes(d.features.map((f) => ({ ...f, properties: { name: f.properties.ADMIN } }))));
  const diff = [];
  for (const [g, want] of expected) {
    const [lat, lon] = x.gridToLatLon(g);
    const got = x.lookupCountry(lat, lon);
    if (got !== want) diff.push(`${g}: ${want} -> ${got}`);
  }
  assert.deepStrictEqual(diff, [
    "FD58: Argentina -> Unknown", "HI21: Brazil -> Unknown",
    "IO70: United Kingdom -> Unknown", "JN80: Unknown -> Italy",
    "JO44: Unknown -> Germany", "JP30: Unknown -> Norway",
    "KN01: North Macedonia -> Macedonia",
  ]);
});
