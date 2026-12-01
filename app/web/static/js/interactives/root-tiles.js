// Lesson 2 interactive: arrange tiles into a square and find the side (the square root).
import { h, s, clear } from "../ui.js";

const CELL = 24;
const MAX_SIDE = 14;

export function createRootTiles(root, config, hooks) {
  const presets = config.presets ?? [16, 25, 36, 49, 64, 81, 100, 50];
  let tiles = 36;
  let side = 4;
  const found = new Set();
  let triedNonSquare = false;

  const status = h("output", { class: "readout", "aria-live": "polite" });
  const message = h("p", { class: "muted", "aria-live": "polite" });
  const svg = s("svg", { class: "square-svg", role: "img", "aria-labelledby": "rt-desc" });
  const desc = h("p", { id: "rt-desc", class: "visually-hidden" });
  const sideLabel = h("span", { class: "side-value" });
  const minus = h("button", { type: "button", class: "btn btn--stepper", "aria-label": "Make the side one shorter" }, "−");
  const plus = h("button", { type: "button", class: "btn btn--stepper btn--accent", "aria-label": "Make the side one longer" }, "+");
  const range = h("input", { type: "range", min: 1, max: MAX_SIDE, value: side, "aria-label": "Side length" });
  const picker = h("div", { class: "chips", role: "group", "aria-label": "Number of tiles" });
  const progress = h("ul", { class: "checklist", hidden: true });

  root.append(
    h("div", { class: "model-head" }, h("p", { class: "eyebrow" }, "Your discovery lab"), status),
    picker,
    h("div", { class: "model-canvas" }, svg, desc),
    message,
    h("div", { class: "model-controls" },
      h("div", { class: "stepper-control" }, minus, h("div", { class: "side-box" }, h("span", { class: "small muted" }, "Side length"), sideLabel), plus), range),
    progress,
  );

  presets.forEach((n) => {
    const chip = h("button", { type: "button", class: "chip", "aria-pressed": String(n === tiles), "data-n": n }, `${n} tiles`);
    chip.addEventListener("click", () => { tiles = n; side = Math.min(MAX_SIDE, Math.max(1, Math.round(Math.sqrt(n)) - 1)); render(); hooks.touched(); });
    picker.append(chip);
  });

  function render() {
    clear(svg);
    const span = Math.max(side, Math.ceil(Math.sqrt(tiles))) + 1;
    const view = span * CELL + 8;
    svg.setAttribute("viewBox", `0 0 ${view} ${view}`);
    const cells = side * side;
    for (let i = 0; i < Math.max(tiles, cells); i += 1) {
      const r = Math.floor(i / side);
      const c = i % side;
      let cls = "tile";
      if (i >= tiles) cls = "tile tile--ghost"; // a missing tile
      else if (i >= cells) cls = "tile tile--new"; // a tile left over
      svg.append(s("rect", { x: 4 + c * CELL, y: 4 + r * CELL, width: CELL - 2, height: CELL - 2, rx: 3, class: cls }));
    }
    const exact = cells === tiles;
    const diff = Math.abs(cells - tiles);
    status.textContent = `${side} × ${side} = ${cells}`;
    sideLabel.textContent = `side = ${side}`;
    message.textContent = exact
      ? `All ${tiles} tiles fit exactly. The side is ${side}, so √${tiles} = ${side}.`
      : cells < tiles
        ? `${diff} tile${diff === 1 ? " is" : "s are"} left over. Try a longer side.`
        : `${diff} tile${diff === 1 ? " is" : "s are"} missing. Try a shorter side.`;
    desc.textContent = `${tiles} tiles arranged in rows of ${side}. ${message.textContent}`;
    range.value = String(side);
    minus.disabled = side <= 1;
    plus.disabled = side >= MAX_SIDE;
    picker.querySelectorAll(".chip").forEach((chip) => chip.setAttribute("aria-pressed", String(Number(chip.dataset.n) === tiles)));
    if (exact) found.add(tiles);
    else if (!presetIsSquare(tiles) && cells !== tiles) triedNonSquare = triedNonSquare || (side >= 1 && tiles === 50 && (side === 7 || side === 8));
    renderProgress();
    if (found.size >= 2 && triedNonSquare) hooks.done();
  }

  function presetIsSquare(n) { return Number.isInteger(Math.sqrt(n)); }

  function renderProgress() {
    clear(progress);
    progress.append(
      h("li", {}, found.size >= 2 ? "✓ " : "○ ", `Found the exact side for two numbers (${Math.min(found.size, 2)} of 2)`),
      h("li", {}, triedNonSquare ? "✓ " : "○ ", "Tried 50 tiles with a side of 7 and of 8"));
  }

  const set = (n) => { side = Math.min(MAX_SIDE, Math.max(1, n)); render(); hooks.touched(); };
  minus.addEventListener("click", () => set(side - 1));
  plus.addEventListener("click", () => set(side + 1));
  range.addEventListener("input", () => set(Number(range.value)));
  render();

  return {
    enterStage(stage, slot) {
      progress.hidden = stage !== "interact";
      if (stage === "interact") slot.append(h("p", { class: "small muted" }, "Your progress shows under the picture."));
      if (stage === "explain") { tiles = 81; side = 9; render(); }
    },
    afterPredict() { tiles = 81; side = 9; render(); },
    tutor: () => ({ current_n: Math.min(side, 15) }),
  };
}
