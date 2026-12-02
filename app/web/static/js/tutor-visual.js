// The picture that goes with a tutor explanation. The server picks the kind and the numbers and
// writes the sentences; this file only draws them, one step at a time, so the picture and the
// words always agree.
import { cubeStackSvg, numberLineSvg, pairsPicture, powerLadderSvg } from "./illustrations.js";
import { fullTree, treeSvg } from "./interactives/tree.js";
import { primeFactors } from "./math.js";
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

// In every picture the part the sentence is talking about is drawn in full colour and the rest is
// faint (tv-dim), so the eye goes where the words go.
const DIM = " tv-dim";

function squareVsDouble(n, step) {
  const size = Math.min(18, Math.floor(300 / (n * 2 + 3)));
  const gap = 2;
  const width = (n * 2 + gap) * size + 4;
  const svg = svgFor(width, n * size + 24, "n squared next to n times 2");
  svg.append(grid(n, n, size, step === 1 ? `tv-a${DIM}` : "tv-a"));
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
  // The piece that step introduces is in full colour; the ones already there fade, until the last step shows them all.
  const part = (own) => (step === own || step >= 4 ? "" : DIM);
  svg.append(grid(n, n, size, `tv-a${part(0)}`));
  const add = (x, y, cls) => svg.append(cell(x, y, size, cls));
  if (step >= 1) for (let c = 0; c < n; c += 1) add(c, n, `tv-b${part(1)}`);
  if (step >= 2) for (let r = 0; r < n; r += 1) add(n, r, `tv-c${part(2)}`);
  if (step >= 3) add(n, n, `tv-d${part(3)}`);
  return svg;
}

function rootTiles(n, step) {
  const size = Math.min(26, Math.floor(280 / n));
  if (step === 0) {
    // A loose heap: the same tiles, not yet a square.
    const cols = n + 2;
    const rows = Math.ceil((n * n) / cols);
    const svg = svgFor(cols * size + 2, rows * size + 2, `${n * n} loose tiles`);
    for (let i = 0; i < n * n; i += 1) svg.append(cell(i % cols, Math.floor(i / cols), size, "tv-b"));
    return svg;
  }
  const svg = svgFor(n * size + 2, n * size + 30, `${n * n} tiles in a ${n} by ${n} square`);
  svg.append(grid(n, n, size, step >= 2 ? `tv-a${DIM}` : "tv-a"));
  if (step >= 2) {
    svg.append(grid(1, n, size, "tv-b"));
    svg.append(s("rect", { x: 1, y: 1, width: n * size, height: size, class: "tv-outline" }));
    svg.append(s("text", { x: (n * size) / 2, y: n * size + 22, "text-anchor": "middle", class: "tv-label" }, `one side: ${n} tiles`));
  }
  return svg;
}

// Layer 1 .. n one at a time (the newest L in full colour); the last step shows them all.
function oddLayers(n, step) {
  const size = Math.min(26, Math.floor(280 / n));
  const showing = Math.min(step + 1, n);
  const svg = svgFor(n * size + 2, n * size + 30, `A ${n} by ${n} square built from L-shaped layers`);
  for (let r = 0; r < n; r += 1) {
    for (let c = 0; c < n; c += 1) {
      const layer = Math.max(r, c) + 1;
      if (layer > showing) continue;
      const fade = step < n && layer !== showing ? DIM : "";
      svg.append(cell(c, r, size, `${layer % 2 ? "tv-a" : "tv-b"}${fade}`));
    }
  }
  const sum = Array.from({ length: showing }, (_, i) => 2 * i + 1).join(" + ");
  svg.append(s("text", { x: (n * size) / 2, y: n * size + 22, "text-anchor": "middle", class: "tv-label" }, `${sum} = ${showing * showing}`));
  return svg;
}

function dots(count, cls, base, faded = 0) {
  return Array.from({ length: count }, (_, i) => h("span", { class: `factor-dot ${cls}${i < faded ? " factor-dot--gone" : ""}`, "aria-hidden": "true" }, String(base)));
}
const group = (items, extra = "") => h("span", { class: `factor-group${extra}` }, items);

function powersMultiply({ base, m, k }, step) {
  const row = h("div", { class: "factor-row" }, group(dots(m, "factor-dot--a", base), step === 1 ? DIM : ""));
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
  if (step >= 2) return h("div", { class: "factor-row" }, group(Array.from({ length: k }, () => dots(m, "factor-dot--a", base)).flat()));
  // Step 1 looks inside one group; the others fade.
  const groups = Array.from({ length: k }, (_, i) => group(dots(m, "factor-dot--a", base), step === 1 && i > 0 ? DIM : ""));
  return h("div", { class: "factor-row" }, groups);
}

// "5⁴": the base and the exponent named, then the repeated factors, then the value.
function powerMeaning({ base, m }, step) {
  const label = h("p", { class: "tv-power" }, h("span", { class: "pm-base" }, String(base)), h("sup", { class: "pm-exp" }, String(m)));
  if (step === 0) return h("div", { class: "factor-col" }, label, h("p", { class: "small muted" }, `base ${base}, exponent ${m}`));
  const row = h("div", { class: "factor-row" }, group(dots(m, "factor-dot--a", base)));
  if (step >= 2) row.append(h("span", { class: "factor-times" }, "="), h("span", { class: "factor-left" }, String(base ** m)));
  return h("div", { class: "factor-col" }, step === 1 ? label : null, row);
}

// N tiles as L-shaped layers (1, 3, 5, … from the corner). Step k takes layer k away: the layer
// being taken is gold, the ones already gone are dashed outlines, the rest stay in place.
function peelLayers(n, step) {
  const size = Math.min(26, Math.floor(280 / n));
  const gone = Math.min(step, n);
  const svg = svgFor(n * size + 2, n * size + 30, `${n * n} tiles as L-shaped layers being taken away`);
  for (let r = 0; r < n; r += 1) {
    for (let c = 0; c < n; c += 1) {
      const layer = Math.max(r, c) + 1;
      const cls = step >= 1 && layer < step ? "tv-ghost" : step >= 1 && layer === step ? "tv-d" : "tv-a";
      svg.append(cell(c, r, size, cls));
    }
  }
  const taken = gone * gone;
  const label = step === 0 ? `${n * n} tiles` : `${n * n} − ${taken} = ${n * n - taken}`;
  svg.append(s("text", { x: (n * size) / 2, y: n * size + 22, "text-anchor": "middle", class: "tv-label" }, label));
  return svg;
}

// Two squares a² and b²: apart, pushed together (a rectangle if the same size, else uneven), tiles
// tried in one square (the leftovers shown), and a pair that does or does not work for contrast.
function addSquares({ a, b }, step) {
  const total = a * a + b * b;
  const works = Number.isInteger(Math.sqrt(total));
  if (step >= 3) return addSquares(works ? { a: 2, b: 3 } : { a: 3, b: 4 }, 2);
  if (step <= 1) {
    const gap = step === 0 ? 2 : 0;
    const cols = a + b + gap;
    const size = Math.min(22, Math.floor(300 / cols));
    const svg = svgFor(cols * size + 2, Math.max(a, b) * size + 28, `A ${a} by ${a} square next to a ${b} by ${b} square`);
    const left = s("g", { transform: `translate(0, ${(Math.max(a, b) - a) * size})` });
    left.append(grid(a, a, size, "tv-a"));
    const right = s("g", { transform: `translate(${(a + gap) * size}, ${(Math.max(a, b) - b) * size})` });
    right.append(grid(b, b, size, "tv-b"));
    svg.append(left, right);
    const label = step === 0 ? `${a * a}   and   ${b * b}` : `${a * a} + ${b * b} = ${total}`;
    svg.append(s("text", { x: (cols * size) / 2, y: Math.max(a, b) * size + 20, "text-anchor": "middle", class: "tv-label" }, label));
    return svg;
  }
  // Step 2: pour the same tiles into the biggest square they can fill.
  const side = Math.floor(Math.sqrt(total));
  const left = total - side * side;
  const extra = Math.ceil(left / side);
  const size = Math.min(22, Math.floor(300 / (side + extra)));
  const svg = svgFor((side + extra) * size + 2, side * size + 28, `${total} tiles in a ${side} by ${side} square`);
  for (let i = 0; i < side * side; i += 1) svg.append(cell(i % side, Math.floor(i / side), size, i < a * a ? "tv-a" : "tv-b"));
  for (let i = 0; i < left; i += 1) svg.append(cell(side + Math.floor(i / side), i % side, size, "tv-d"));
  const label = left === 0 ? `${total} = ${side}²` : `${side}² = ${side * side}, ${left} left over`;
  svg.append(s("text", { x: ((side + extra) * size) / 2, y: side * size + 20, "text-anchor": "middle", class: "tv-label" }, label));
  return svg;
}

// a² with a b × b corner taken away; the L that is left cut and fitted into an (a − b) by (a + b) rectangle.
function subtractSquares({ a, b }, step) {
  const w = a - b;
  const cols = step === 2 ? a + b : a;
  const size = Math.min(22, Math.floor(300 / cols));
  const svg = svgFor(cols * size + 2, a * size + 28, `${a} squared take away ${b} squared`);
  if (step === 0) {
    svg.append(grid(a, a, size, "tv-a"));
    svg.append(s("text", { x: (a * size) / 2, y: a * size + 20, "text-anchor": "middle", class: "tv-label" }, `${a * a}`));
    return svg;
  }
  if (step === 2 || step === 3) {
    // The top strip stays; the left strip is turned and put beside it.
    for (let r = 0; r < w; r += 1) {
      for (let c = 0; c < a; c += 1) svg.append(cell(c, r, size, "tv-a"));
      for (let c = 0; c < b; c += 1) svg.append(cell(a + c, r, size, "tv-c"));
    }
    svg.append(s("text", { x: ((a + b) * size) / 2, y: w * size + 20, "text-anchor": "middle", class: "tv-label" }, `${w} × ${a + b} = ${a * a - b * b}`));
    svg.setAttribute("viewBox", `0 0 ${(a + b) * size + 2} ${w * size + 28}`);
    return svg;
  }
  for (let r = 0; r < a; r += 1) {
    for (let c = 0; c < a; c += 1) {
      const corner = r >= w && c >= w;
      svg.append(cell(c, r, size, corner ? "tv-ghost" : "tv-a"));
    }
  }
  svg.append(s("text", { x: (a * size) / 2, y: a * size + 20, "text-anchor": "middle", class: "tv-label" }, `${a * a} − ${b * b} = ${a * a - b * b}`));
  return svg;
}

// 1², 2², 3² … side by side; the newest in full colour until the last step shows them all.
function squareNumbers(n, step) {
  const size = 12;
  const showing = Math.min(step + 1, n);
  const gap = 1.5;
  const total = Array.from({ length: n }, (_, i) => i + 1).reduce((sum, k) => sum + k + gap, 0);
  const svg = svgFor(total * size, n * size + 22, `Squares of 1 to ${n}`);
  let x = 0;
  for (let k = 1; k <= showing; k += 1) {
    const fade = step < n && k !== showing ? DIM : "";
    const g = s("g", { transform: `translate(${x * size}, ${(n - k) * size})`, class: fade });
    g.append(grid(k, k, size, "tv-a"));
    svg.append(g, s("text", { x: (x + k / 2) * size, y: n * size + 16, "text-anchor": "middle", class: `tv-label${fade}` }, String(k * k)));
    x += k + gap;
  }
  return svg;
}

// `whole` draws the finished picture (a worked example points at a picture, not at one of its steps).
export function drawStep(spec, step, whole = false) {
  return widen(drawKind(spec, step, whole));
}

// A narrow picture is centred in a wider frame so that its labels keep a sensible size.
function widen(node) {
  const box = node.getAttribute?.("viewBox")?.split(" ").map(Number);
  if (node.classList?.contains("tv-svg") && box && box[2] < 240) {
    node.setAttribute("viewBox", `${box[0] - (240 - box[2]) / 2} ${box[1]} 240 ${box[3]}`);
  }
  return node;
}

function drawKind(spec, step, whole) {
  const p = spec.params;
  switch (spec.kind) {
    case "square_vs_double": return squareVsDouble(p.n, step);
    case "square_growth": return squareGrowth(p.n, step);
    case "root_tiles": return rootTiles(p.n, step);
    case "odd_layers": return oddLayers(p.n, whole ? p.n : step);
    case "add_squares": return addSquares(p, step);
    case "subtract_squares": return subtractSquares(p, step);
    case "peel_layers": return peelLayers(p.n, step);
    case "square_numbers": return squareNumbers(p.n, whole ? p.n : step);
    case "number_line": return picture(numberLineSvg(p.n, Math.floor(Math.sqrt(p.n)), whole ? "" : step === 0 ? "ends" : "between"));
    case "cube_layers": {
      const n = p.n;
      const lit = [(x, y, z) => y === 0 && z === 0, (x, y, z) => z === 0, () => true][Math.min(step, 2)];
      return picture(cubeStackSvg(n, lit));
    }
    case "factor_tree": {
      const splits = Math.max(1, primeFactors(p.n).length - 1);
      const all = whole || step >= splits;
      return picture(treeSvg(fullTree(p.n), { label: `Factor tree of ${p.n}`, maxDepth: all ? Infinity : step + 1, focusDepth: all ? -1 : step + 1 }));
    }
    case "prime_pairs": return picture(pairsPicture(p.n, Math.min(step, 2)));
    case "power_ladder": {
      const lit = whole ? () => true : [(k) => k >= 1, (k) => k === 0, (k) => k < 0][Math.min(step, 2)];
      return picture(powerLadderSvg(p.base, -3, lit));
    }
    case "powers_multiply": return powersMultiply(p, step);
    case "powers_divide": return powersDivide(p, step);
    case "powers_nested": return powersNested(p, step);
    case "power_meaning": return powerMeaning(p, step);
    default: return h("p", {}, "");
  }
}

function picture(svg) {
  return h("figure", { class: "illus" }, svg);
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
    stage.replaceChildren(...(current.show ? [drawStep(current.show, current.show.at, true)] : []));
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
