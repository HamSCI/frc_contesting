// The time-window box: whole minutes from 1 to 1440, what the server accepts.
const test = require("node:test");
const assert = require("node:assert");
const { windowMinutes, readWindow } = require("../static/js/spotfeed.js");

test("windowMinutes clamps to whole minutes in 1..1440", () => {
  assert.strictEqual(windowMinutes("15", 15), 15);
  assert.strictEqual(windowMinutes("1440", 15), 1440);
  assert.strictEqual(windowMinutes("1441", 15), 1440);
  assert.strictEqual(windowMinutes("100000", 15), 1440);
  assert.strictEqual(windowMinutes("2.4", 15), 2);
  assert.strictEqual(windowMinutes("2.5", 15), 3);
  assert.strictEqual(windowMinutes("0.3", 15), 1);
  assert.strictEqual(windowMinutes("-5", 15), 1);
  assert.strictEqual(windowMinutes(60, 15), 60);
});

test("windowMinutes falls back as the pages did on an empty, zero or bad value", () => {
  for (const v of ["", "0", "abc", null, undefined, "Infinity", NaN]) {
    assert.strictEqual(windowMinutes(v, 15), 15, String(v));
  }
});

test("readWindow writes the clamped value back into the box, so the page shows what it fetched", () => {
  const box = { value: "2000" };
  assert.strictEqual(readWindow(box, 15), 1440);
  assert.strictEqual(box.value, "1440");
  box.value = "7.6";
  assert.strictEqual(readWindow(box, 15), 8);
  assert.strictEqual(box.value, "8");
  box.value = "60";
  assert.strictEqual(readWindow(box, 15), 60);
  assert.strictEqual(box.value, "60");
  box.value = "";
  assert.strictEqual(readWindow(box, 15), 15);
  assert.strictEqual(box.value, "", "an empty box stays empty, as before");
});

test("each page's window box says 1..1440 in whole minutes, and its script clamps", () => {
  const fs = require("node:fs"), path = require("node:path");
  const pages = { index_ft: "map_ft", table_ft: "table_ft", states: "states", bands: "bands" };
  for (const [tpl, js] of Object.entries(pages)) {
    const html = fs.readFileSync(path.join(__dirname, "..", "templates", `${tpl}.html`), "utf8");
    const box = /<input id="lastInterval"[^>]*>/.exec(html)[0];
    for (const attr of ['min="1"', 'max="1440"', 'step="1"']) assert.ok(box.includes(attr), `${tpl}: ${attr}`);
    const src = fs.readFileSync(path.join(__dirname, "..", "static", "js", `${js}.js`), "utf8");
    assert.ok(/readWindow\(/.test(src), `${js}.js reads the box through readWindow`);
    assert.ok(!/Number\(document\.getElementById\("lastInterval"\)\.value\)/.test(src), `${js}.js: raw read`);
  }
});
