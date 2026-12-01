// Static pictures for the Explain step. Each is drawn from a few numbers so the picture and
// the text always agree.
import { h, s } from "./ui.js";
import { pairUp, primeFactors } from "./math.js";
import { fullTree, treeSvg } from "./interactives/tree.js";

function squareTiles(n) {
  const cell = 22;
  const size = n * cell + 4;
  const svg = s("svg", { class: "illus-svg", viewBox: `0 0 ${size} ${size}`, role: "img", "aria-label": `A square grid of ${n} rows with ${n} tiles in each row: ${n * n} tiles` });
  for (let r = 0; r < n; r += 1) for (let c = 0; c < n; c += 1) svg.append(s("rect", { x: 2 + c * cell, y: 2 + r * cell, width: cell - 2, height: cell - 2, rx: 2, class: "tile" }));
  return svg;
}

// Layers: the L-shaped layer k holds 2k − 1 tiles, drawn in two alternating colours.
function oddSum(n) {
  const cell = 22;
  const size = n * cell + 4;
  const svg = s("svg", { class: "illus-svg", viewBox: `0 0 ${size} ${size}`, role: "img", "aria-label": `A ${n} by ${n} square built from L-shaped layers of 1, 3, 5 and so on tiles` });
  for (let r = 0; r < n; r += 1) {
    for (let c = 0; c < n; c += 1) {
      const layer = Math.max(r, c) + 1;
      svg.append(s("rect", { x: 2 + c * cell, y: 2 + r * cell, width: cell - 2, height: cell - 2, rx: 2, class: layer % 2 ? "tile tile--a" : "tile tile--b" }));
    }
  }
  return svg;
}

function pairsPicture(n) {
  const { pairs, alone } = pairUp(primeFactors(n));
  const w = 44;
  const items = [...pairs.map((p) => ({ p, lone: false })), ...alone.map((p) => ({ p: [p], lone: true }))];
  const width = items.reduce((sum, it) => sum + it.p.length * w + 18, 0) + 10;
  const svg = s("svg", { class: "illus-svg illus-svg--wide", viewBox: `0 0 ${width} 76`, role: "img", "aria-label": `Prime factors of ${n}: ${pairs.length} pairs${alone.length ? ` and ${alone.length} alone` : ""}` });
  let x = 8;
  for (const it of items) {
    const span = it.p.length * w;
    svg.append(s("rect", { x: x - 4, y: 6, width: span + 4, height: 54, rx: 14, class: it.lone ? "pair-box pair-box--alone" : "pair-box" }));
    it.p.forEach((value, i) => {
      svg.append(s("circle", { cx: x + 20 + i * w, cy: 33, r: 18, class: "pair-dot" }), s("text", { x: x + 20 + i * w, y: 38, "text-anchor": "middle", class: "pair-text" }, String(value)));
    });
    x += span + 18;
  }
  return svg;
}

export function drawIllustration(spec) {
  let svg;
  if (spec.type === "square_tiles") svg = squareTiles(spec.n);
  else if (spec.type === "odd_sum") svg = oddSum(spec.n);
  else if (spec.type === "factor_tree") svg = treeSvg(fullTree(spec.n), { label: `Factor tree of ${spec.n}` });
  else if (spec.type === "pairs") svg = pairsPicture(spec.n);
  else svg = s("svg", { viewBox: "0 0 10 10" });
  return h("figure", { class: "illus" }, svg, h("figcaption", { class: "small muted" }, spec.caption));
}
