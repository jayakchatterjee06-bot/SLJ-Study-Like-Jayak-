// Small calm pictures for the chapter cards. Drawn from simple shapes, coloured by tokens.
import { s } from "./ui.js";

const L = "ico-line";
const F = "ico-fill";
const SHAPES = {
  bars: [["rect", { x: 8, y: 28, width: 8, height: 12, class: F }], ["rect", { x: 20, y: 20, width: 8, height: 20, class: F }], ["rect", { x: 32, y: 8, width: 8, height: 32, class: F }]],
  plusminus: [["circle", { cx: 16, cy: 16, r: 10, class: F }], ["path", { d: "M11 16h10M16 11v10", class: L }], ["circle", { cx: 32, cy: 32, r: 10, class: F }], ["path", { d: "M27 32h10", class: L }]],
  pie: [["circle", { cx: 24, cy: 24, r: 16, class: F }], ["path", { d: "M24 24V8M24 24l13.9 8", class: L }]],
  numberline: [["path", { d: "M6 30h36", class: L }], ["circle", { cx: 12, cy: 30, r: 3.5, class: F }], ["circle", { cx: 24, cy: 30, r: 3.5, class: F }], ["circle", { cx: 36, cy: 30, r: 3.5, class: F }], ["path", { d: "M12 20v6M36 20v6", class: L }]],
  squares: [["rect", { x: 6, y: 6, width: 22, height: 22, rx: 2, class: F }], ["rect", { x: 20, y: 20, width: 22, height: 22, rx: 2, class: `${F} ico-fill--b` }]],
  digits: [["text", { x: 24, y: 32, "text-anchor": "middle", class: "ico-text" }, "12"], ["rect", { x: 5, y: 8, width: 38, height: 32, rx: 6, class: L }]],
  percent: [["circle", { cx: 15, cy: 15, r: 6, class: F }], ["circle", { cx: 33, cy: 33, r: 6, class: F }], ["path", { d: "M36 10L12 38", class: L }]],
  proportion: [["path", { d: "M8 38L40 10", class: L }], ["path", { d: "M8 10L40 38", class: `${L} ico-line--b` }]],
  balance: [["path", { d: "M24 12v26M16 40h16M8 18h32", class: L }], ["rect", { x: 6, y: 22, width: 12, height: 8, class: F }], ["rect", { x: 30, y: 22, width: 12, height: 8, class: F }]],
  expression: [["rect", { x: 5, y: 8, width: 38, height: 32, rx: 6, class: F }], ["text", { x: 24, y: 31, "text-anchor": "middle", class: "ico-text ico-text--on" }, "x + 2"]],
  factors: [["text", { x: 24, y: 31, "text-anchor": "middle", class: "ico-text" }, "(  )(  )"]],
  twolines: [["path", { d: "M6 38L38 8", class: L }], ["path", { d: "M6 12L40 36", class: `${L} ico-line--b` }], ["circle", { cx: 22, cy: 24, r: 4, class: F }]],
  parabola: [["path", { d: "M8 8Q24 54 40 8", class: L }], ["path", { d: "M6 38h36", class: `${L} ico-line--b` }]],
  angle: [["path", { d: "M8 38h32M8 38L34 12", class: L }], ["path", { d: "M20 38a12 12 0 0 0-4-9", class: `${L} ico-line--b` }]],
  triangle: [["path", { d: "M24 8L42 38H6Z", class: F }]],
  twotriangles: [["path", { d: "M6 38L16 12L26 38Z", class: F }], ["path", { d: "M22 38L32 12L42 38Z", class: `${F} ico-fill--b` }]],
  symmetry: [["path", { d: "M24 6V42", class: `${L} ico-dash` }], ["path", { d: "M24 12L10 24L24 38Z", class: F }], ["path", { d: "M24 12L38 24L24 38Z", class: `${F} ico-fill--b` }]],
  quad: [["path", { d: "M12 12H42L36 38H6Z", class: F }]],
  compass: [["path", { d: "M24 8L12 40M24 8L36 40", class: L }], ["circle", { cx: 24, cy: 8, r: 3, class: F }], ["path", { d: "M12 40a14 14 0 0 1 24 0", class: `${L} ico-line--b` }]],
  cube: [["path", { d: "M24 6L40 15V33L24 42L8 33V15Z", class: F }], ["path", { d: "M8 15L24 24L40 15M24 24V42", class: L }]],
  area: [["rect", { x: 8, y: 10, width: 32, height: 28, class: F }], ["path", { d: "M8 24h32M24 10v28", class: L }]],
  chart: [["path", { d: "M8 8V40H42", class: L }], ["rect", { x: 14, y: 26, width: 6, height: 14, class: F }], ["rect", { x: 25, y: 16, width: 6, height: 24, class: F }], ["rect", { x: 36, y: 22, width: 6, height: 18, class: F }]],
  graph: [["path", { d: "M8 8V40H42", class: L }], ["path", { d: "M8 36L20 24L28 30L42 12", class: `${L} ico-line--b` }]],
  dice: [["rect", { x: 7, y: 7, width: 34, height: 34, rx: 7, class: F }], ["circle", { cx: 17, cy: 17, r: 3, class: "ico-dot" }], ["circle", { cx: 24, cy: 24, r: 3, class: "ico-dot" }], ["circle", { cx: 31, cy: 31, r: 3, class: "ico-dot" }]],
};

export function chapterIcon(key, category) {
  const svg = s("svg", { viewBox: "0 0 48 48", class: `chapter-icon chapter-icon--${category}`, "aria-hidden": "true", focusable: "false" });
  for (const [tag, attrs, text] of SHAPES[key] ?? SHAPES.squares) svg.append(s(tag, attrs, text));
  return svg;
}
export const ICON_KEYS = Object.keys(SHAPES);
