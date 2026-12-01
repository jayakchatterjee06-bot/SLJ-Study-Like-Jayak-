// Interactive square-number model (SVG). Buttons, a range input and drag all change the same
// value, so nothing depends on dragging or hover.
import { h, s, clear } from "./ui.js";

const MAX = 15;
const CELL = 26;
const PAD = 26;
let dragging = false;
// Zoom so the grid fills the canvas. While dragging the zoom is frozen at full size, so the
// cell under the finger does not move as the square grows.
const viewFor = (n) => (dragging ? MAX + 1 : Math.max(n + 1, 6)) * CELL + PAD * 2;
let view = viewFor(4);

export function createSquareModel(root, { value = 4, onChange = () => {} } = {}) {
  let n = value;
  let showChange = false;
  let touched = false;

  const tiles = s("g");
  const labels = s("g", { class: "model-labels", "aria-hidden": "true" });
  const svg = s("svg", {
    class: "square-svg", viewBox: `0 0 ${view} ${view}`, role: "img", "aria-labelledby": "model-desc",
  }, tiles, labels);
  const description = h("p", { id: "model-desc", class: "visually-hidden" });
  const readout = h("output", { class: "readout", "aria-live": "polite" });
  const range = h("input", {
    id: "side-range", type: "range", min: 1, max: MAX, value: n, "aria-label": "Side length",
  });
  const minus = h("button", { type: "button", class: "btn btn--stepper", "aria-label": "Make the side one shorter" }, "−");
  const plus = h("button", { type: "button", class: "btn btn--stepper btn--accent", "aria-label": "Make the side one longer" }, "+");
  const sideLabel = h("span", { class: "side-value" });
  const changeToggle = h("button", { type: "button", class: "btn", "aria-pressed": "false" }, "Show what changed");
  const handle = h("button", {
    type: "button", class: "drag-handle", role: "slider", "aria-label": "Drag to resize the square",
    "aria-valuemin": 1, "aria-valuemax": MAX,
  });
  const contrast = h("figure", { class: "contrast", hidden: true });

  root.append(
    h("div", { class: "model-head" }, h("p", { class: "eyebrow" }, "Your discovery lab"), readout),
    h("div", { class: "model-canvas" }, svg, handle, description),
    h("div", { class: "model-controls" },
      h("div", { class: "stepper-control" }, minus, h("div", { class: "side-box" }, h("label", { for: "side-range", class: "small muted" }, "Side length"), sideLabel), plus),
      range,
      changeToggle),
    contrast,
  );

  function setN(next, fromUser = false) {
    const clamped = Math.min(MAX, Math.max(1, Math.round(next)));
    const changed = clamped !== n;
    n = clamped;
    if (fromUser && changed && !touched) touched = true;
    render();
    if (changed || fromUser) onChange({ n, touched, userChange: fromUser && changed });
  }

  function text(x, y, label, extra = {}) {
    return s("text", { x, y, class: "model-label", "text-anchor": "middle", ...extra }, label);
  }

  function render() {
    view = viewFor(n);
    svg.setAttribute("viewBox", `0 0 ${view} ${view}`);
    clear(tiles);
    clear(labels);
    for (let row = 1; row <= n; row += 1) {
      for (let col = 1; col <= n; col += 1) {
        const isNew = showChange && n > 1 && (row === n || col === n);
        tiles.append(s("rect", {
          x: PAD + (col - 1) * CELL + 1, y: PAD + (row - 1) * CELL + 1,
          width: CELL - 3, height: CELL - 3, rx: 3,
          class: isNew ? "tile tile--new" : "tile",
        }));
      }
    }
    if (n < MAX) {
      const ghost = (row, col) => tiles.append(s("rect", {
        x: PAD + (col - 1) * CELL + 1, y: PAD + (row - 1) * CELL + 1,
        width: CELL - 3, height: CELL - 3, rx: 3, class: "tile tile--ghost",
      }));
      for (let col = 1; col <= n + 1; col += 1) ghost(n + 1, col);
      for (let row = 1; row <= n; row += 1) ghost(row, n + 1);
    }
    labels.append(
      text(PAD + (n * CELL) / 2, PAD - 8, `${n} units`),
      text(10, PAD + (n * CELL) / 2, `${n} units`, { transform: `rotate(-90 10 ${PAD + (n * CELL) / 2})` }),
    );
    const total = n * n;
    readout.textContent = `${n} × ${n} = ${total}`;
    sideLabel.textContent = `n = ${n}`;
    description.textContent =
      `A square grid of tiles, ${n} rows with ${n} tiles in each row. ${total} tiles in all.` +
      (showChange && n > 1 ? ` The highlighted tiles are the ${2 * n - 1} added to grow a ${n - 1} by ${n - 1} square into this one.` : "");
    range.value = String(n);
    handle.style.left = `${((PAD + n * CELL) / view) * 100}%`;
    handle.style.top = `${((PAD + n * CELL) / view) * 100}%`;
    handle.setAttribute("aria-valuenow", String(n));
    handle.setAttribute("aria-valuetext", `${n} by ${n}`);
    minus.disabled = n <= 1;
    plus.disabled = n >= MAX;
    changeToggle.setAttribute("aria-pressed", String(showChange));
    if (!contrast.hidden) renderContrast();
  }

  function renderContrast() {
    clear(contrast);
    contrast.append(
      drawSquareVsDouble(n),
      h("figcaption", {}, `${n}² = ${n * n} ${n === 1 ? "tile" : "tiles"}: ${n} ${n === 1 ? "row" : "rows"} of ${n}.   ${n} × 2 = ${n * 2} tiles: only 2 rows of ${n}.`),
    );
  }

  function pointToN(event) {
    const box = svg.getBoundingClientRect();
    const x = ((event.clientX - box.left) / box.width) * view;
    const y = ((event.clientY - box.top) / box.height) * view;
    const col = Math.ceil((x - PAD) / CELL);
    const row = Math.ceil((y - PAD) / CELL);
    return Math.max(col, row);
  }
  // Tap or click on the grid sets the size. Dragging uses the handle (so scrolling the page with
  // a finger over the grid still works on a tablet).
  svg.addEventListener("click", (event) => setN(pointToN(event), true));
  handle.addEventListener("pointerdown", (event) => {
    dragging = true;
    handle.setPointerCapture(event.pointerId);
    render();
  });
  handle.addEventListener("pointermove", (event) => { if (dragging) setN(pointToN(event), true); });
  const stop = () => { if (dragging) { dragging = false; render(); } };
  handle.addEventListener("pointerup", stop);
  handle.addEventListener("pointercancel", stop);
  handle.addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1 }[event.key];
    if (step) { event.preventDefault(); setN(n + step, true); }
  });

  minus.addEventListener("click", () => setN(n - 1, true));
  plus.addEventListener("click", () => setN(n + 1, true));
  range.addEventListener("input", () => setN(Number(range.value), true));
  changeToggle.addEventListener("click", () => { showChange = !showChange; render(); });

  render();
  return {
    getN: () => n,
    setN: (next) => setN(next, false),
    setShowChange(on) { showChange = on; render(); },
    setContrast(on) { contrast.hidden = !on; if (on) renderContrast(); },
    hideControls(hide) { root.classList.toggle("model--controls-hidden", hide); },
  };
}

// Side-by-side picture used in feedback: n² as a square versus n × 2 as two rows.
export function drawSquareVsDouble(size) {
  const n = Math.min(Math.max(size || 4, 1), MAX);
  const cell = 12;
  const gap = 36;
  // The picture is never drawn larger than about 1.5 times its natural size, so a small square
  // gives a small picture and its labels keep the same size.
  const x2 = Math.max(10 + n * cell + gap, 90);
  const width = Math.max(x2 + n * cell + 10, x2 + 70);
  const height = Math.max(n, 2) * cell + 36;
  const svg = s("svg", {
    class: "contrast-svg", viewBox: `0 0 ${width} ${height}`, role: "img",
    style: `--w: ${Math.round(width * 1.5)}px`,
    "aria-label": `${n} squared is a ${n} by ${n} square of ${n * n} tiles. ${n} times 2 is only two rows of ${n}, ${n * 2} tiles.`,
  });
  for (let r = 0; r < n; r += 1) {
    for (let c = 0; c < n; c += 1) {
      svg.append(s("rect", { x: 10 + c * cell, y: 24 + r * cell, width: cell - 1.5, height: cell - 1.5, class: "tile" }));
    }
  }
  for (let r = 0; r < 2; r += 1) {
    for (let c = 0; c < n; c += 1) {
      svg.append(s("rect", { x: x2 + c * cell, y: 24 + r * cell, width: cell - 1.5, height: cell - 1.5, class: "tile tile--new" }));
    }
  }
  svg.append(
    s("text", { x: 10, y: 14, class: "model-label" }, `${n}²`),
    s("text", { x: x2, y: 14, class: "model-label" }, `${n} × 2`),
  );
  return svg;
}
