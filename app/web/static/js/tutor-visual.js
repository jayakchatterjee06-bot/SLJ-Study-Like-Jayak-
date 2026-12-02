// The picture that goes with a tutor explanation. The server picks the kind and the numbers and
// writes the sentences; this file only draws them, one step at a time, so the picture and the
// words always agree.
import { drawIllustration } from "./illustrations.js";
import { h, s } from "./ui.js";

const SUP = { 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹" };
const sup = (k) => String(k).split("").map((d) => SUP[d]).join("");

function cell(x, y, size, cls) {
  return s("rect", { x: x * size + 1, y: y * size + 1, width: size - 2, height: size - 2, rx: 2, class: `tv-cell ${cls}` });
}

function grid(rows, cols, size, cls) {
  const g = s("g", {});
  for (let r = 0; r < rows; r += 1) for (let c = 0; c < cols; c += 1) g.append(cell(c, r, size, cls));
  return g;
}

function svgFor(width, height, label) {
  return s("svg", { viewBox: `0 0 ${width} ${height}`, class: "tv-svg", role: "img", "aria-label": label, focusable: "false" });
}

function squareVsDouble(n, step) {
  const size = Math.min(18, Math.floor(300 / (n * 2 + 3)));
  const gap = 2;
  const width = (n * 2 + gap) * size + 4;
  const svg = svgFor(width, n * size + 24, "n squared next to n times 2");
  if (step >= 0) svg.append(grid(n, n, size, "tv-a"));
  if (step >= 1) {
    const strip = s("g", { transform: `translate(${(n + gap) * size}, 0)` });
    strip.append(grid(2, n, size, "tv-b"));
    svg.append(strip);
  }
  svg.append(s("text", { x: (n * size) / 2, y: n * size + 18, "text-anchor": "middle", class: "tv-label" }, `${n}² = ${n * n}`));
  if (step >= 1) svg.append(s("text", { x: (n + gap) * size + (n * size) / 2, y: n * size + 18, "text-anchor": "middle", class: "tv-label" }, `${n} × 2 = ${n * 2}`));
  return svg;
}

function squareGrowth(n, step) {
  const total = n + 1;
  const size = Math.min(26, Math.floor(300 / total));
  const svg = svgFor(total * size + 2, total * size + 2, `A ${n} by ${n} square growing to ${total} by ${total}`);
  svg.append(grid(n, n, size, "tv-a"));
  const add = (x, y, cls) => svg.append(cell(x, y, size, cls));
  if (step >= 1) for (let c = 0; c < n; c += 1) add(c, n, "tv-b");
  if (step >= 2) for (let r = 0; r < n; r += 1) add(n, r, "tv-c");
  if (step >= 3) add(n, n, "tv-d");
  return svg;
}

function rootTiles(n, step) {
  const size = Math.min(26, Math.floor(280 / n));
  const svg = svgFor(n * size + 2, n * size + 30, `${n * n} tiles in a ${n} by ${n} square`);
  svg.append(grid(n, n, size, step >= 1 ? "tv-a" : "tv-b"));
  if (step >= 2) {
    svg.append(s("rect", { x: 1, y: 1, width: n * size, height: size, class: "tv-outline" }));
    svg.append(s("text", { x: (n * size) / 2, y: n * size + 22, "text-anchor": "middle", class: "tv-label" }, `one side: ${n} tiles`));
  }
  return svg;
}

function dots(count, cls, base, faded = 0) {
  return Array.from({ length: count }, (_, i) => h("span", { class: `factor-dot ${cls}${i < faded ? " factor-dot--gone" : ""}`, "aria-hidden": "true" }, String(base)));
}
const group = (items) => h("span", { class: "factor-group" }, items);

function powersMultiply({ base, m, k }, step) {
  const row = h("div", { class: "factor-row" }, group(dots(m, "factor-dot--a", base)));
  if (step >= 1) row.append(h("span", { class: "factor-times" }, "×"), group(dots(k, "factor-dot--b", base)));
  if (step >= 2) row.append(h("span", { class: "factor-times" }, "="), group([...dots(m, "factor-dot--a", base), ...dots(k, "factor-dot--b", base)]));
  return row;
}

function powersDivide({ base, m, k }, step) {
  const top = group(dots(m, "factor-dot--a", base, step >= 1 ? k : 0));
  const bottom = group(dots(k, "factor-dot--b", base, step >= 1 ? k : 0));
  const box = h("div", { class: "factor-col" }, top, h("span", { class: "factor-bar" }), bottom);
  if (step >= 2) box.append(h("p", { class: "factor-left" }, m === k ? "1" : `${base}${sup(m - k)}`));
  return box;
}

function powersNested({ base, m, k }, step) {
  const groups = Array.from({ length: k }, () => group(dots(m, "factor-dot--a", base)));
  const row = h("div", { class: "factor-row" }, step >= 2 ? group(Array.from({ length: k }, () => dots(m, "factor-dot--a", base)).flat()) : groups);
  return row;
}

export function drawStep(spec, step) {
  const p = spec.params;
  switch (spec.kind) {
    case "square_vs_double": return squareVsDouble(p.n, step);
    case "square_growth": return squareGrowth(p.n, step);
    case "root_tiles": return rootTiles(p.n, step);
    case "odd_layers": return drawIllustration({ type: "odd_sum", n: p.n, caption: "" });
    case "number_line": return drawIllustration({ type: "number_line", n: p.n, caption: "" });
    case "cube_layers": return drawIllustration({ type: "cube_stack", n: p.n, caption: "" });
    case "factor_tree": return drawIllustration({ type: "factor_tree", n: p.n, caption: "" });
    case "prime_pairs": return drawIllustration({ type: "pairs", n: p.n, caption: "" });
    case "power_ladder": return drawIllustration({ type: "power_ladder", n: p.base, caption: "" });
    case "powers_multiply": return powersMultiply(p, step);
    case "powers_divide": return powersDivide(p, step);
    case "powers_nested": return powersNested(p, step);
    default: return h("p", {}, "");
  }
}

// A card with the picture, the sentence for the current step, and Previous / Next buttons.
export function renderVisual(spec, { onClose } = {}) {
  let step = 0;
  const stage = h("div", { class: "tv-stage" });
  const sentence = h("p", { class: "tv-step", "aria-live": "polite" });
  const count = h("span", { class: "small muted" });
  const previous = h("button", { type: "button", class: "btn", onclick: () => go(step - 1) }, "Previous step");
  const next = h("button", { type: "button", class: "btn btn--primary", onclick: () => go(step + 1) }, "Next step");
  const close = h("button", { type: "button", class: "btn btn--quiet", onclick: () => onClose?.() }, "Close picture");
  const many = spec.steps.length > 1;

  function go(to) {
    step = Math.max(0, Math.min(spec.steps.length - 1, to));
    stage.replaceChildren(drawStep(spec, step));
    sentence.textContent = spec.steps[step];
    count.textContent = many ? `Step ${step + 1} of ${spec.steps.length}` : "";
    previous.disabled = step === 0;
    next.disabled = step === spec.steps.length - 1;
  }
  const card = h("figure", { class: "tutor-visual fade-in", "aria-label": `Picture: ${spec.title}` },
    h("figcaption", { class: "tv-title" }, spec.title), stage, sentence,
    spec.swapped ? h("p", { class: "small muted" }, "This picture uses a different example, so it does not give away your answer.") : null,
    h("div", { class: "row tv-controls" }, many ? [previous, next] : null, count, close));
  go(0);
  return card;
}

// A worked example: the question, then one step at a time, each with its own picture if it has one.
export function renderExample(example, { onClose } = {}) {
  let step = 0;
  const stage = h("div", { class: "tv-stage" });
  const sentence = h("p", { class: "tv-step", "aria-live": "polite" });
  const count = h("span", { class: "small muted" });
  const previous = h("button", { type: "button", class: "btn", onclick: () => go(step - 1) }, "Previous step");
  const next = h("button", { type: "button", class: "btn btn--primary", onclick: () => go(step + 1) }, "Next step");
  const total = example.steps.length;

  function go(to) {
    step = Math.max(0, Math.min(total - 1, to));
    const current = example.steps[step];
    stage.replaceChildren(...(current.show ? [drawStep(current.show, current.show.at)] : []));
    stage.hidden = !current.show;
    sentence.textContent = current.text;
    count.textContent = `Step ${step + 1} of ${total}`;
    previous.disabled = step === 0;
    next.disabled = step === total - 1;
    done.hidden = step !== total - 1;
  }
  const done = h("p", { class: "small", hidden: true }, "That is the whole example. Now try your own question the same way.");
  const card = h("figure", { class: "tutor-visual tutor-example fade-in", "aria-label": `Worked example: ${example.title}` },
    h("p", { class: "eyebrow" }, "Worked example"),
    h("figcaption", { class: "tv-title" }, example.title),
    h("p", { class: "tv-question" }, h("strong", {}, "Question: "), example.question),
    stage, sentence, done,
    h("div", { class: "row tv-controls" }, previous, next, count, h("button", { type: "button", class: "btn btn--quiet", onclick: () => onClose?.() }, "Close example")));
  go(0);
  return card;
}
