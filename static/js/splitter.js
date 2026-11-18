/**
 * HamSCI PSWS Contesting Dashboard - adjustable panel heights (splitter.js)
 *
 * A drag handle between a page's filter panel (above) and its main view
 * (below, e.g. the map) that sets how tall the panel is; the main view gets
 * the rest.  Drag it (mouse, touch or pen), use Up/Down on the focused
 * handle, double-click it to go back to the natural layout, or use its
 * Hide/Show button to fold the panel away for the biggest map.  The choice is
 * remembered in this browser (localStorage).
 *
 * The main view is told about every change through a window "resize" event,
 * which Leaflet already listens to (it re-measures the map).
 *
 *   Splitter.init({ handle, panel, main, toggle, key, minMain })
 */

const Splitter = (() => {
  const STEP = 20;              // px per arrow key press

  function load(key) {
    try { return JSON.parse(localStorage.getItem(key) || "null"); } catch (e) { return null; }
  }
  function save(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* storage unavailable */ }
  }

  function init({ handle, panel, main, toggle, key, minMain = 140 }) {
    if (!handle || !panel || !main) return;
    let state = load(key) || { height: null, hidden: false };
    let raf = null, ownResize = false;

    const notify = () => {
      if (raf) return;
      raf = requestAnimationFrame(() => {
        raf = null;
        ownResize = true;                                 // (our own event: don't re-apply on it)
        window.dispatchEvent(new Event("resize"));
        ownResize = false;
      });
    };

    // Most the panel may take: the window below the panel's top, leaving the
    // main view at least minMain px.
    const maxHeight = () => {
      const top = panel.getBoundingClientRect().top;
      const below = window.innerHeight - top - handle.offsetHeight - 24;
      return Math.max(0, below - minMain);
    };

    function apply() {
      panel.hidden = !!state.hidden;
      handle.classList.toggle("is-collapsed", !!state.hidden);
      if (toggle) {
        toggle.textContent = state.hidden ? "Show filters" : "Hide filters";
        toggle.setAttribute("aria-expanded", String(!state.hidden));
      }
      if (state.height == null || state.hidden) {
        panel.style.height = "";
        panel.classList.remove("is-sized");
      } else {
        const h = Math.round(Math.min(Math.max(state.height, 40), maxHeight() || state.height));
        panel.style.height = `${h}px`;
        panel.classList.add("is-sized");
      }
      // The main view may go below its default minimum only when the user made
      // the panel taller than its content (trading map for filters on purpose);
      // making the panel smaller must never shrink the map.
      const grown = state.height != null && !state.hidden && state.height > panel.scrollHeight - 1;
      document.body.classList.toggle("panel-sized", grown);
      handle.setAttribute("aria-valuenow", String(Math.round(panel.getBoundingClientRect().height)));
      notify();
    }

    function setHeight(h) {
      state = { height: Math.max(40, Math.min(h, maxHeight())), hidden: false };
      apply();
    }

    // Drag: pointer events cover mouse, touch and pen.
    let drag = null;
    handle.addEventListener("pointerdown", ev => {
      if (ev.target.closest("button")) return;           // the Hide/Show button is not a drag
      if (state.hidden) { state.hidden = false; apply(); }
      drag = { y: ev.clientY, h: panel.getBoundingClientRect().height };
      try { handle.setPointerCapture(ev.pointerId); } catch (e) { /* e.g. a synthetic event */ }
      handle.classList.add("is-dragging");
      ev.preventDefault();
    });
    handle.addEventListener("pointermove", ev => {
      if (drag) setHeight(drag.h + (ev.clientY - drag.y));
    });
    const end = () => {
      if (!drag) return;
      drag = null;
      handle.classList.remove("is-dragging");
      save(key, state);
    };
    handle.addEventListener("pointerup", end);
    handle.addEventListener("pointercancel", end);

    handle.addEventListener("dblclick", ev => {
      if (ev.target.closest("button")) return;
      state = { height: null, hidden: false };
      apply();
      save(key, state);
    });

    handle.addEventListener("keydown", ev => {
      if (ev.target !== handle) return;
      if (ev.key !== "ArrowUp" && ev.key !== "ArrowDown") return;
      ev.preventDefault();
      const h = state.hidden ? 0 : panel.getBoundingClientRect().height;
      setHeight(h + (ev.key === "ArrowDown" ? STEP : -STEP));
      save(key, state);
    });

    if (toggle) {
      toggle.addEventListener("click", () => {
        state = { ...state, hidden: !state.hidden };
        apply();
        save(key, state);
      });
    }

    // Keep a sized panel within the window when it shrinks.
    window.addEventListener("resize", () => {
      if (ownResize) return;
      if (state.height != null && !state.hidden && panel.getBoundingClientRect().height > maxHeight() + 1) apply();
    });

    handle.setAttribute("role", "separator");
    handle.setAttribute("aria-orientation", "horizontal");
    handle.setAttribute("tabindex", "0");
    apply();
  }

  return { init };
})();

window.Splitter = Splitter;
