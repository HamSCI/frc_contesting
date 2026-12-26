// pollWhileVisible / refetchWhenLive with a fake document, window and clock.
const test = require("node:test");
const assert = require("assert");
const { pollWhileVisible, refetchWhenLive } = require("../static/js/spotfeed.js");

function makeEnv({ framed = false, id = "map-frame", hidden = false } = {}) {
  const docL = {}, winL = {};
  const timers = new Map();
  let t = 0, nextId = 1;
  const parent = { posted: [], postMessage(m) { this.posted.push(m); } };
  const win = {
    parent: framed ? parent : null, frameElement: framed ? { id } : null,
    location: { origin: "http://st" },
    addEventListener: (k, f) => { (winL[k] = winL[k] || []).push(f); },
  };
  win.parent = framed ? parent : win;
  const env = {
    document: { hidden,
      addEventListener: (k, f) => { (docL[k] = docL[k] || []).push(f); },
      removeEventListener() {} },
    window: win,
    now: () => t,
    setTimeout: (f, ms) => { const i = nextId++; timers.set(i, { f, at: t + ms }); return i; },
    clearTimeout: i => timers.delete(i),
  };
  env.timers = timers;
  env.parent = parent;
  env.advance = ms => {
    const end = t + ms;
    for (;;) {
      let best = null;
      for (const [i, x] of timers) if (x.at <= end && (!best || x.at < best[1].at)) best = [i, x];
      if (!best) break;
      timers.delete(best[0]); t = Math.max(t, best[1].at); best[1].f();
    }
    t = end;
  };
  env.setHidden = h => { env.document.hidden = h; (docL.visibilitychange || []).forEach(f => f()); };
  env.tab = (active, origin = "http://st") => (winL.message || []).forEach(f => f({ origin, data: { type: "frc-tab", active } }));
  return env;
}

test("visible page polls each period", () => {
  const env = makeEnv(); let n = 0;
  pollWhileVisible(() => n++, 1000, env);
  env.advance(3500);
  assert.strictEqual(n, 3);
});

test("hidden page makes no calls; showing after 3 periods runs exactly once, then periodic", () => {
  const env = makeEnv({ hidden: true }); let n = 0;
  pollWhileVisible(() => n++, 1000, env);
  env.advance(3000);
  assert.strictEqual(n, 0);
  env.setHidden(false);
  assert.strictEqual(n, 1);
  env.advance(1000);
  assert.strictEqual(n, 2);
  assert.strictEqual(env.timers.size, 1);
});

test("hiding stops the timer; a short hide does not refetch on show", () => {
  const env = makeEnv(); let n = 0;
  pollWhileVisible(() => n++, 1000, env);
  env.advance(1000); assert.strictEqual(n, 1);
  env.setHidden(true);
  assert.strictEqual(env.timers.size, 0);
  env.advance(200);
  env.setHidden(false);
  assert.strictEqual(n, 1);
  env.advance(800);
  assert.strictEqual(n, 2);
});

test("a page outside an iframe counts as active", () => {
  const env = makeEnv({ framed: false }); let n = 0;
  pollWhileVisible(() => n++, 1000, env);
  env.advance(1000);
  assert.strictEqual(n, 1);
  assert.strictEqual(env.parent.posted.length, 0);
});

test("a framed page asks the shell, and polls only while its tab is active", () => {
  const env = makeEnv({ framed: true, id: "table-frame" }); let n = 0;
  pollWhileVisible(() => n++, 1000, env);
  assert.deepStrictEqual(env.parent.posted, [{ type: "frc-hello" }]);
  env.advance(1500);
  assert.strictEqual(n, 0);
  env.tab("table-frame");
  assert.strictEqual(n, 1);
  env.advance(1000); assert.strictEqual(n, 2);
  env.tab("map-frame");
  env.advance(5000); assert.strictEqual(n, 2);
});

test("messages from another origin are ignored", () => {
  const env = makeEnv({ framed: true, id: "a" }); let n = 0;
  pollWhileVisible(() => n++, 1000, env);
  env.tab("a", "http://evil");
  env.advance(1500);
  assert.strictEqual(n, 0);
});

test("period 0 never polls; stop() ends polling; switching intervals never stacks timers", () => {
  const env = makeEnv(); let n = 0;
  let p = pollWhileVisible(() => n++, 0, env);
  env.advance(1000); assert.strictEqual(n, 0); assert.strictEqual(env.timers.size, 0);
  p.stop();
  p = pollWhileVisible(() => n++, 1000, env);
  p.stop();
  p = pollWhileVisible(() => n++, 2000, env);
  assert.strictEqual(env.timers.size, 1);
  env.advance(4000);
  assert.strictEqual(n, 2);
  p.stop();
  assert.strictEqual(env.timers.size, 0);
  env.setHidden(true); env.setHidden(false);
  env.advance(10000);
  assert.strictEqual(n, 2);
});

test("a stale mark taken while hidden refetches exactly once on show", () => {
  const env = makeEnv(); let n = 0;
  const r = refetchWhenLive(() => n++, env);
  r.request(); assert.strictEqual(n, 1);
  env.setHidden(true);
  r.request(); r.request();
  assert.strictEqual(n, 1);
  env.setHidden(false);
  assert.strictEqual(n, 2);
  env.setHidden(true); env.setHidden(false);
  assert.strictEqual(n, 2);
});

test("stale mark on an inactive tab refetches when the tab turns active", () => {
  const env = makeEnv({ framed: true, id: "map-frame" }); let n = 0;
  const r = refetchWhenLive(() => n++, env);
  r.request(); assert.strictEqual(n, 0);
  env.tab("map-frame"); assert.strictEqual(n, 1);
});

// --- fix round 1 ---

for (const order of ["poller first", "refetch first"]) {
  test(`stale mark and expired period coincide (${order}): one fetch on show`, () => {
    const env = makeEnv({ framed: true, id: "table-frame" }); let n = 0;
    const f = () => n++;
    let r, p;
    if (order === "poller first") { p = pollWhileVisible(f, 1000, env); r = refetchWhenLive(f, env); }
    else { r = refetchWhenLive(f, env); p = pollWhileVisible(f, 1000, env); }
    env.tab("map-frame");
    r.request();
    env.advance(400000);
    assert.strictEqual(n, 0);
    env.tab("table-frame");
    assert.strictEqual(n, 1);
    env.advance(999); assert.strictEqual(n, 1);
    env.advance(1); assert.strictEqual(n, 2);
  });
}

test("after an event-driven fetch the next poll comes one period later", () => {
  const env = makeEnv(); let n = 0;
  const f = () => n++;
  pollWhileVisible(f, 1000, env);
  const r = refetchWhenLive(f, env);
  env.advance(600);
  r.request(); assert.strictEqual(n, 1);
  env.advance(900); assert.strictEqual(n, 1);
  env.advance(100); assert.strictEqual(n, 2);
  assert.strictEqual(env.timers.size, 1);
});

test("a framed page that hears nothing counts as active after 2 s, and re-sends hello", () => {
  const env = makeEnv({ framed: true, id: "map-frame" }); let n = 0;
  pollWhileVisible(() => n++, 1000, env);
  env.advance(1900); assert.strictEqual(n, 0);
  assert.ok(env.parent.posted.length >= 2);
  assert.ok(env.parent.posted.length <= 4);
  env.advance(100);
  assert.strictEqual(n, 1);
  env.advance(1000); assert.strictEqual(n, 2);
});

test("a reply of inactive keeps a framed page inactive", () => {
  const env = makeEnv({ framed: true, id: "map-frame" }); let n = 0;
  pollWhileVisible(() => n++, 1000, env);
  env.tab("table-frame");
  env.advance(10000);
  assert.strictEqual(n, 0);
});

test("a late shell message overrides the fallback", () => {
  const env = makeEnv({ framed: true, id: "map-frame" }); let n = 0;
  pollWhileVisible(() => n++, 1000, env);
  env.advance(2500); assert.strictEqual(n, 1);
  env.tab("table-frame");
  const k = n;
  env.advance(5000); assert.strictEqual(n, k);
});

// --- fix round 2: calls with NO env, against stubbed globals (as real pages do) ---
const sf = require("../static/js/spotfeed.js");

async function withGlobals(fn) {
  const docL = {}, winL = {};
  const doc = { hidden: false,
    addEventListener: (k, f) => { (docL[k] = docL[k] || []).push(f); }, removeEventListener() {} };
  const win = { location: { origin: "http://st" }, addEventListener: (k, f) => { (winL[k] = winL[k] || []).push(f); } };
  win.parent = win;
  const saved = { document: global.document, window: global.window };
  global.document = doc; global.window = win;
  if (sf._resetDefaultEnv) sf._resetDefaultEnv();
  const pending = [];
  try {
    return await fn({ doc, docL, winL,
      setHidden: h => { doc.hidden = h; (docL.visibilitychange || []).forEach(f => f()); } });
  } finally {
    global.document = saved.document; global.window = saved.window;
    if (sf._resetDefaultEnv) sf._resetDefaultEnv();
  }
}
const sleep = ms => new Promise(r => setTimeout(r, ms));

test("no env: stale mark + expired period give one fetch on show", async () => {
  await withGlobals(async g => {
    let n = 0; const f = () => n++;
    const p = sf.pollWhileVisible(f, 50);
    const r = sf.refetchWhenLive(f);
    g.setHidden(true);
    r.request();
    await sleep(120);
    assert.strictEqual(n, 0);
    g.setHidden(false);
    assert.strictEqual(n, 1);
    p.stop(); r.stop();
  });
});

test("no env: one visibilitychange and one message listener per page", () => {
  return withGlobals(g => {
    const ps = [sf.pollWhileVisible(() => {}, 1000), sf.pollWhileVisible(() => {}, 2000, undefined, "x"),
                sf.pollWhileVisible(() => {}, 3000)];
    sf.refetchWhenLive(() => {});
    assert.strictEqual(g.docL.visibilitychange.length, 1);
    assert.ok(!g.winL.message);            // standalone page: no message listener at all
    ps.forEach(p => p.stop());
  });
});

test("no env, framed: one message listener however many pollers", () => {
  return withGlobals(g => {
    global.window.parent = { postMessage() {} };
    global.window.frameElement = { id: "map-frame" };
    const a = sf.pollWhileVisible(() => {}, 1000), b = sf.pollWhileVisible(() => {}, 2000, undefined, "k");
    sf.refetchWhenLive(() => {});
    assert.strictEqual(g.winL.message.length, 1);
    assert.strictEqual(g.docL.visibilitychange.length, 1);
    a.stop(); b.stop();
    g.winL.message[0]({ origin: "http://st", data: { type: "frc-tab", active: "map-frame" } }); // ends hello timers
  });
});

test("restarting a poller while hidden keeps the real last-fetch time", async () => {
  await withGlobals(async g => {
    let n = 0; const f = () => n++;
    let p = sf.pollWhileVisible(f, 50);
    g.setHidden(true);
    await sleep(120);
    p.stop(); p = sf.pollWhileVisible(f, 50);   // restart while hidden
    g.setHidden(false);
    assert.strictEqual(n, 1);                    // old data: refetch on show
    p.stop();
  });
});
