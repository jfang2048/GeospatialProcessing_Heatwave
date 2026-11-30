/* Interactive view of the synthetic worked example (docs/worked-example.md).
 * The data comes from data/examples/synthetic/worked_example.csv, which the
 * docs build converts to assets/worked_example.json. */
(function () {
  "use strict";

  const SVG = "http://www.w3.org/2000/svg";
  const LAYERS = {
    tx: { label: "Temperature", unit: "°C" },
    excess: { label: "Excess over P90", unit: "°C" },
    flag: { label: "Heatwave flag", unit: "" },
    id: { label: "Footprint ID", unit: "" },
  };
  const FLAG_TEXT = { "1": "Qualifying day", "0": "No qualifying run", "-1": "Unknown" };
  const FOOTPRINT_COLOURS = ["rgba(234, 88, 12, 0.32)", "rgba(37, 99, 235, 0.24)", "rgba(13, 148, 136, 0.26)", "rgba(161, 98, 7, 0.26)"];

  function el(name, attrs, parent) {
    const node = document.createElementNS(SVG, name);
    for (const [key, value] of Object.entries(attrs || {})) node.setAttribute(key, value);
    if (parent) parent.appendChild(node);
    return node;
  }

  function html(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  // Translucent tints keep the cells light in both colour schemes; the value is in the text.
  const tint = (rgb, t) => `rgba(${rgb}, ${(0.04 + 0.5 * Math.max(0, Math.min(1, t))).toFixed(3)})`;
  const ORANGE = "234, 88, 12";
  const BLUE = "37, 99, 235";
  const WARM = [tint(ORANGE, 0), tint(ORANGE, 1)];
  const DIVERGING = [tint(BLUE, 1), "transparent", tint(ORANGE, 1)];

  function fill(layer, cell) {
    if (cell.flag === -1 && layer !== "tx" && layer !== "excess") return "url(#hw-unknown)";
    if (layer === "tx") return cell.tx === null ? "url(#hw-unknown)" : tint(ORANGE, (cell.tx - 28) / 7);
    if (layer === "excess") {
      return cell.tx === null ? "url(#hw-unknown)" : (cell.tx >= cell.p90 ? tint(ORANGE, (cell.tx - cell.p90) / 4) : tint(BLUE, (cell.p90 - cell.tx) / 4));
    }
    if (layer === "flag") return cell.flag === 1 ? FOOTPRINT_COLOURS[0] : "var(--hw-cell-neutral)";
    return cell.id > 0 ? FOOTPRINT_COLOURS[(cell.id - 1) % FOOTPRINT_COLOURS.length] : "var(--hw-cell-neutral)";
  }

  function value(layer, cell) {
    if (layer === "tx") return cell.tx === null ? "NaN" : cell.tx.toFixed(1) + "°";
    if (layer === "excess") {
      if (cell.tx === null) return "NaN";
      const d = cell.tx - cell.p90;
      return (d > 0 ? "+" : "") + d.toFixed(1) + "°";
    }
    if (layer === "flag") return String(cell.flag);
    return String(cell.id);
  }


  function build(root, data) {
    const cells = data.cells;
    const dates = [...new Set(cells.map((c) => c.date))].sort();
    const lats = [...new Set(cells.map((c) => c.lat))].sort((a, b) => b - a); // north first
    const lons = [...new Set(cells.map((c) => c.lon))].sort((a, b) => a - b);
    const key = (c) => c.lat + "," + c.lon;
    const state = { day: 0, layer: "tx", selected: key(cells[0]), timer: null };

    root.innerHTML = "";
    const controls = html("div", "hw-explorer__controls");
    const layerGroup = html("div", "hw-segmented");
    layerGroup.setAttribute("role", "tablist");
    layerGroup.setAttribute("aria-label", "Layer");
    for (const [id, meta] of Object.entries(LAYERS)) {
      const b = html("button", "", meta.label);
      b.type = "button";
      b.dataset.layer = id;
      b.setAttribute("role", "tab");
      b.addEventListener("click", () => { state.layer = id; render(); });
      layerGroup.appendChild(b);
    }
    controls.appendChild(layerGroup);

    const timeline = html("div", "hw-timeline");
    const play = html("button", "hw-play", "▶");
    play.type = "button";
    play.setAttribute("aria-label", "Play through the days");
    const slider = html("input");
    slider.type = "range";
    slider.min = 0;
    slider.max = dates.length - 1;
    slider.value = 0;
    slider.setAttribute("aria-label", "Day");
    const dayLabel = html("output", "hw-day");
    timeline.append(play, slider, dayLabel);
    controls.appendChild(timeline);
    root.appendChild(controls);

    const body = html("div", "hw-explorer__body");
    const mapWrap = html("div", "hw-explorer__map");
    const S = 96, G = 6, PADL = 58, PADT = 10, PADB = 34;
    const W = PADL + lons.length * (S + G) - G + 6;
    const H = PADT + lats.length * (S + G) - G + PADB;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Synthetic 2 by 3 grid" }, mapWrap);
    const defs = el("defs", {}, svg);
    const pat = el("pattern", { id: "hw-unknown", width: 8, height: 8, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, defs);
    el("rect", { width: 8, height: 8, fill: "var(--hw-cell-unknown-bg)" }, pat);
    el("line", { x1: 0, y1: 0, x2: 0, y2: 8, stroke: "var(--hw-cell-unknown-line)", "stroke-width": 3 }, pat);

    lats.forEach((lat, r) => {
      const t = el("text", { x: PADL - 10, y: PADT + r * (S + G) + S / 2 + 4, "text-anchor": "end", class: "hw-axis" }, svg);
      t.textContent = lat.toFixed(1) + "°N";
    });
    lons.forEach((lon, c) => {
      const t = el("text", { x: PADL + c * (S + G) + S / 2, y: H - 10, "text-anchor": "middle", class: "hw-axis" }, svg);
      t.textContent = lon.toFixed(1) + "°E";
    });

    const shapes = {};
    lats.forEach((lat, r) => lons.forEach((lon, c) => {
      const g = el("g", { class: "hw-cell", tabindex: 0, transform: `translate(${PADL + c * (S + G)},${PADT + r * (S + G)})` }, svg);
      const rect = el("rect", { width: S, height: S, rx: 6 }, g);
      const txt = el("text", { x: S / 2, y: S / 2 + 2, "text-anchor": "middle", "dominant-baseline": "middle" }, g);
      const sub = el("text", { x: S / 2, y: S - 14, "text-anchor": "middle", class: "hw-cell__sub" }, g);
      const k = lat + "," + lon;
      const select = () => { state.selected = k; render(); };
      g.addEventListener("click", select);
      g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(); } });
      shapes[k] = { g, rect, txt, sub };
    }));
    body.appendChild(mapWrap);

    const side = html("div", "hw-explorer__side");
    body.appendChild(side);
    root.appendChild(body);

    const legend = html("div", "hw-explorer__legend");
    root.appendChild(legend);

    function legendFor(layer) {
      legend.innerHTML = "";
      const item = (swatch, text) => {
        const s = html("span", "hw-key");
        const sw = html("i");
        sw.style.background = swatch;
        s.append(sw, document.createTextNode(text));
        legend.appendChild(s);
      };
      const unknown = "repeating-linear-gradient(45deg, var(--hw-cell-unknown-line) 0 3px, var(--hw-cell-unknown-bg) 3px 8px)";
      if (layer === "tx") {
        item(`linear-gradient(90deg, ${WARM.join(",")})`, "28 °C → 35 °C");
        item(unknown, "missing");
      } else if (layer === "excess") {
        item(`linear-gradient(90deg, ${DIVERGING.join(",")})`, "−4 °C → +4 °C relative to P90");
        item(unknown, "missing");
      } else if (layer === "flag") {
        item(FOOTPRINT_COLOURS[0], "1 · qualifying");
        item("var(--hw-cell-neutral)", "0 · not in a run");
        item(unknown, "−1 · unknown");
      } else {
        item(FOOTPRINT_COLOURS[0], "ID 1");
        item(FOOTPRINT_COLOURS[1], "ID 2");
        item("var(--hw-cell-neutral)", "0 · background");
        item(unknown, "−1 · unknown");
      }
    }

    function sparkline(series) {
      const w = 260, h = 120, p = 22;
      const s = el("svg", { viewBox: `0 0 ${w} ${h}`, class: "hw-spark", role: "img", "aria-label": "Temperature and P90 over five days" });
      const vals = series.flatMap((c) => [c.tx, c.p90]).filter((v) => v !== null);
      const lo = Math.floor(Math.min(...vals) - 1), hi = Math.ceil(Math.max(...vals) + 1);
      const x = (i) => p + (i * (w - 2 * p)) / (series.length - 1);
      const y = (v) => h - p - ((v - lo) * (h - 2 * p)) / (hi - lo);
      el("line", { x1: p, x2: w - p, y1: y(series[0].p90), y2: y(series[0].p90), class: "hw-spark__p90" }, s);
      const pl = el("text", { x: w - p, y: y(series[0].p90) - 5, "text-anchor": "end", class: "hw-spark__label" }, s);
      pl.textContent = "P90";
      let d = "";
      series.forEach((c, i) => {
        if (c.tx === null) return;
        const prev = i > 0 && series[i - 1].tx !== null;
        d += (prev ? "L" : "M") + x(i) + "," + y(c.tx);
      });
      el("path", { d, class: "hw-spark__line" }, s);
      series.forEach((c, i) => {
        if (c.tx === null) {
          el("circle", { cx: x(i), cy: h - p, r: 4, class: "hw-spark__missing" }, s);
        } else {
          el("circle", { cx: x(i), cy: y(c.tx), r: i === state.day ? 6 : 4, class: "hw-spark__dot" + (c.flag === 1 ? " is-hot" : "") }, s);
        }
        const t = el("text", { x: x(i), y: h - 4, "text-anchor": "middle", class: "hw-spark__label" }, s);
        t.textContent = c.date.slice(8);
      });
      return s;
    }

    function render() {
      const date = dates[state.day];
      slider.value = state.day;
      dayLabel.textContent = new Date(date + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
      layerGroup.querySelectorAll("button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.layer === state.layer)));

      const today = cells.filter((c) => c.date === date);
      for (const c of today) {
        const s = shapes[key(c)];
        s.rect.setAttribute("fill", fill(state.layer, c));
        s.txt.textContent = value(state.layer, c);
        s.sub.textContent = state.layer === "tx" ? "P90 " + c.p90 + "°" : "";
        s.g.classList.toggle("is-unknown", fill(state.layer, c) === "url(#hw-unknown)");
        s.g.classList.toggle("is-selected", key(c) === state.selected);
        s.g.setAttribute("aria-label", `${c.lat}°N ${c.lon}°E: ${value("tx", c)} °C, flag ${c.flag}, footprint ${c.id}`);
      }

      const series = cells.filter((c) => key(c) === state.selected).sort((a, b) => a.date.localeCompare(b.date));
      const cur = series[state.day];
      side.innerHTML = "";
      side.appendChild(html("p", "hw-side__title", `Cell ${cur.lat.toFixed(1)}° N, ${cur.lon.toFixed(1)}° E`));
      const dl = html("dl", "hw-side__facts");
      const fact = (k, v) => { dl.append(html("dt", "", k), html("dd", "", v)); };
      fact("Temperature", cur.tx === null ? "missing" : cur.tx.toFixed(1) + " °C");
      fact("P90", cur.p90.toFixed(1) + " °C");
      fact("Excess", cur.tx === null ? "—" : (cur.tx - cur.p90 > 0 ? "+" : "") + (cur.tx - cur.p90).toFixed(1) + " °C");
      fact("Flag", `${cur.flag} · ${FLAG_TEXT[String(cur.flag)]}`);
      fact("Footprint", cur.id > 0 ? "ID " + cur.id : cur.id === 0 ? "background" : "unknown");
      side.appendChild(dl);
      side.appendChild(sparkline(series));
      side.appendChild(html("p", "hw-side__hint", "Click any cell to follow it through the five days."));

      const counts = {};
      today.filter((c) => c.id > 0).forEach((c) => { counts[c.id] = (counts[c.id] || 0) + 1; });
      const summary = Object.keys(counts).length
        ? Object.entries(counts).map(([id, n]) => `ID ${id}: ${n} cell${n > 1 ? "s" : ""}`).join(" · ")
        : "No footprints on this day";
      side.appendChild(html("p", "hw-side__summary", summary));
      legendFor(state.layer);
    }

    function stop() {
      clearInterval(state.timer);
      state.timer = null;
      play.textContent = "▶";
      play.setAttribute("aria-label", "Play through the days");
    }
    play.addEventListener("click", () => {
      if (state.timer) return stop();
      play.textContent = "❚❚";
      play.setAttribute("aria-label", "Pause");
      state.timer = setInterval(() => { state.day = (state.day + 1) % dates.length; render(); }, 1400);
    });
    slider.addEventListener("input", () => { stop(); state.day = Number(slider.value); render(); });
    render();
  }

  // Resolve a path from the site root, whatever page or URL style is in use.
  function siteUrl(path) {
    const config = document.getElementById("__config");
    const base = config ? JSON.parse(config.textContent).base : ".";
    return new URL(base.replace(/\/?$/, "/") + path, document.baseURI);
  }

  function init() {
    document.querySelectorAll(".hw-explorer:not([data-ready])").forEach((root) => {
      root.dataset.ready = "1";
      fetch(siteUrl(root.dataset.src))
        .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
        .then((data) => build(root, data))
        .catch(() => { root.textContent = "The worked example data could not be loaded."; });
    });
  }

  if (typeof document$ !== "undefined") document$.subscribe(init);
  else document.addEventListener("DOMContentLoaded", init);
})();
