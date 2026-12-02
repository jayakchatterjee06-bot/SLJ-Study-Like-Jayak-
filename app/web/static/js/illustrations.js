// Static pictures for the Explain step. Each is drawn from a few numbers so the picture and
// the text always agree.
import { h, s } from "./ui.js";
import { pairUp, primeFactors } from "./math.js";
import { fullTree, treeSvg } from "./interactives/tree.js";

export function oddSumSvg(n) { return oddSum(n); }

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

// stage 0: just the prime factors; 1: equal ones paired; 2: the result (what is alone, or all paired).
export function pairsPicture(n, stage = 1) {
  const { pairs, alone } = pairUp(primeFactors(n));
  const w = 44;
  const all = [...pairs.map((p) => ({ p, lone: false })), ...alone.map((p) => ({ p: [p], lone: true }))];
  const items = stage === 0 ? primeFactors(n).map((p) => ({ p: [p], lone: false, bare: true })) : all;
  const width = items.reduce((sum, it) => sum + it.p.length * w + 18, 0) + 10;
  const svg = s("svg", { class: "illus-svg illus-svg--wide", viewBox: `0 0 ${width} 76`, role: "img", "aria-label": `Prime factors of ${n}: ${pairs.length} pairs${alone.length ? ` and ${alone.length} alone` : ""}` });
  let x = 8;
  for (const it of items) {
    const span = it.p.length * w;
    const dimmed = stage === 2 && alone.length > 0 && !it.lone ? " tv-dim" : "";
    if (!it.bare) svg.append(s("rect", { x: x - 4, y: 6, width: span + 4, height: 54, rx: 14, class: `${it.lone ? "pair-box pair-box--alone" : "pair-box"}${dimmed}` }));
    it.p.forEach((value, i) => {
      svg.append(s("circle", { cx: x + 20 + i * w, cy: 33, r: 18, class: `pair-dot${dimmed}` }), s("text", { x: x + 20 + i * w, y: 38, "text-anchor": "middle", class: `pair-text${dimmed}` }, String(value)));
    });
    x += span + 18;
  }
  return svg;
}

// Isometric stack of unit cubes: an n by n by n cube drawn from its small cubes.
// lit(x, y, z) says which small cubes are in focus; the others are drawn faint.
export function cubeStackSvg(n, lit = () => true) {
  const u = 24;
  const c = Math.cos(Math.PI / 6) * u;
  const sn = Math.sin(Math.PI / 6) * u;
  const pt = (x, y, z) => [(x - y) * c, (x + y) * sn - z * u];
  const all = [];
  for (let x = 0; x < n; x += 1) for (let y = 0; y < n; y += 1) for (let z = 0; z < n; z += 1) all.push([x, y, z]);
  all.sort((a, b) => a[0] + a[1] + a[2] - (b[0] + b[1] + b[2]));
  const corners = [pt(0, n, 0), pt(n, 0, 0), pt(0, 0, n), pt(n, n, n), pt(0, 0, 0), pt(n, n, 0)];
  const xs = corners.map((q) => q[0]);
  const ys = corners.map((q) => q[1]);
  const minX = Math.min(...xs) - 4;
  const minY = Math.min(...ys) - 4;
  const width = Math.max(...xs) - minX + 4;
  const height = Math.max(...ys) - minY + 4;
  const svg = s("svg", { class: "illus-svg cube-svg", viewBox: `${minX} ${minY} ${width} ${height}`, role: "img",
    "aria-label": `A cube made of ${n} by ${n} by ${n} small cubes: ${n * n * n} in all` });
  const poly = (cls, pts) => s("polygon", { class: cls, points: pts.map((q) => q.join(",")).join(" ") });
  for (const [x, y, z] of all) {
    const faint = lit(x, y, z) ? "" : " tv-dim";
    svg.append(
      poly(`cube-left${faint}`, [pt(x, y + 1, z), pt(x + 1, y + 1, z), pt(x + 1, y + 1, z + 1), pt(x, y + 1, z + 1)]),
      poly(`cube-right${faint}`, [pt(x + 1, y, z), pt(x + 1, y + 1, z), pt(x + 1, y + 1, z + 1), pt(x + 1, y, z + 1)]),
      poly(`cube-top${faint}`, [pt(x, y, z + 1), pt(x + 1, y, z + 1), pt(x + 1, y + 1, z + 1), pt(x, y + 1, z + 1)]));
  }
  return svg;
}

// Powers of a base from 4 down to −3 as a ladder: each step down divides by the base.
// lit(k) says which exponents are in focus; the other rows are drawn faint.
export function powerLadderSvg(base, lowest = -3, lit = () => true) {
  const rows = [];
  for (let k = 4; k >= lowest; k -= 1) {
    const value = k >= 0 ? String(base ** k) : `1/${base ** -k}`;
    rows.push([k, value]);
  }
  const h0 = 30;
  const svg = s("svg", { class: "illus-svg illus-svg--wide ladder", viewBox: `0 0 420 ${rows.length * h0 + 12}`, role: "img",
    "aria-label": `Powers of ${base}: ${rows.map(([k, v]) => `${base} to the power ${k} is ${v}`).join("; ")}` });
  rows.forEach(([k, value], i) => {
    const y = 8 + i * h0;
    const row = s("g", { class: lit(k) ? "" : "tv-dim" });
    row.append(s("rect", { x: 6, y, width: 408, height: h0 - 4, rx: 6, class: k < 0 ? "ladder-row ladder-row--neg" : "ladder-row" }),
      s("text", { x: 20, y: y + 19, class: "pair-text" }, `${base}${superscriptInt(k)}`),
      s("text", { x: 130, y: y + 19, class: "pair-text" }, `= ${value}`));
    if (i > 0) row.append(s("text", { x: 330, y: y + 19, class: "numline-note" }, `÷ ${base}`));
    svg.append(row);
  });
  return svg;
}

function superscriptInt(k) {
  const map = { 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹", "-": "⁻" };
  return String(k).split("").map((d) => map[d]).join("");
}

// A number line from a² to (a + 1)² with N marked, and the distances to each end.
// focus "ends" rings the two square numbers; "between" marks the stretch between them.
export function numberLineSvg(N, a = Math.floor(Math.sqrt(N)), focus = "") {
  const lo = a * a;
  const hi = (a + 1) * (a + 1);
  const W = 640;
  const M = 110; // room on each side for long labels such as "83² = 6889"
  const x = (v) => M + ((Math.min(Math.max(v, lo), hi) - lo) / (hi - lo)) * (W - 2 * M);
  const inside = N >= lo && N < hi;
  const svg = s("svg", { class: "illus-svg illus-svg--wide numline", viewBox: `0 0 ${W} 130`, role: "img",
    "aria-label": `${N} on a number line between ${a}² = ${lo} and ${a + 1}² = ${hi}` });
  svg.append(s("line", { class: "numline-axis", x1: M, x2: W - M, y1: 60, y2: 60 }));
  [[lo, `${a}² = ${lo}`], [hi, `${a + 1}² = ${hi}`]].forEach(([v, label]) => {
    svg.append(s("circle", { class: "pair-dot", cx: x(v), cy: 60, r: 8 }), s("text", { class: "pair-text", x: x(v), y: 92, "text-anchor": "middle" }, label));
  });
  if (focus === "ends") svg.append(s("circle", { class: "tv-ring", cx: x(lo), cy: 60, r: 14 }), s("circle", { class: "tv-ring", cx: x(hi), cy: 60, r: 14 }));
  if (focus === "between") svg.append(s("line", { class: "tv-seg", x1: x(lo), x2: x(hi), y1: 60, y2: 60 }));
  svg.append(s("circle", { class: "numline-mark", cx: x(N), cy: 60, r: 10 }), s("text", { class: "pair-text", x: x(N), y: 36, "text-anchor": "middle" }, inside ? String(N) : `${N} (outside)`));
  if (inside) {
    // The two notes sit on their own row, each on its side of the marked number.
    svg.append(
      s("text", { class: "numline-note", x: Math.min((M + x(N)) / 2, x(N) - 8), y: 120, "text-anchor": "end" }, `subtract ${N - lo}`),
      s("text", { class: "numline-note", x: Math.max((x(N) + W - M) / 2, x(N) + 8), y: 120, "text-anchor": "start" }, `add ${hi - N}`));
  }
  return svg;
}

export function drawIllustration(spec) {
  let svg;
  if (spec.type === "square_tiles") svg = squareTiles(spec.n);
  else if (spec.type === "odd_sum") svg = oddSum(spec.n);
  else if (spec.type === "factor_tree") svg = treeSvg(fullTree(spec.n), { label: `Factor tree of ${spec.n}` });
  else if (spec.type === "pairs") svg = pairsPicture(spec.n);
  else if (spec.type === "number_line") svg = numberLineSvg(spec.n);
  else if (spec.type === "cube_stack") svg = cubeStackSvg(spec.n);
  else if (spec.type === "power_ladder") svg = powerLadderSvg(spec.n);
  else svg = s("svg", { viewBox: "0 0 10 10" });
  return h("figure", { class: "illus" }, svg, h("figcaption", { class: "small muted" }, spec.caption));
}
