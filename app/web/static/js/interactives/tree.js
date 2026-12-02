// Factor-tree layout and drawing, shared by the interactive and by the static illustrations.
import { s } from "../ui.js";
import { isPrime, primeFactors } from "../math.js";

export function makeNode(value) {
  return { value, children: null };
}

// Split a node by one prime (the node must be divisible by it).
export function split(node, prime) {
  node.children = [makeNode(prime), makeNode(node.value / prime)];
}

export function leaves(node) {
  return node.children ? node.children.flatMap(leaves) : [node];
}

export function fullTree(n) {
  const node = makeNode(n);
  if (!isPrime(n) && n > 1) {
    const p = primeFactors(n)[0];
    split(node, p);
    node.children[1] = fullTree(n / p);
  }
  return node;
}

const GAP_X = 64;
const GAP_Y = 62;
const R = 22;

function layout(node, depth, state) {
  node.depth = depth;
  if (!node.children) {
    node.x = state.next * GAP_X;
    state.next += 1;
  } else {
    node.children.forEach((c) => layout(c, depth + 1, state));
    node.x = (node.children[0].x + node.children[node.children.length - 1].x) / 2;
  }
  state.maxDepth = Math.max(state.maxDepth, depth);
}

// onPick(node) makes a composite leaf selectable; selected is the chosen node.
// maxDepth hides the levels below it (the layout stays put); focusDepth marks the newest level.
export function treeSvg(root, { onPick, selected, label, maxDepth = Infinity, focusDepth = -1 } = {}) {
  const state = { next: 0, maxDepth: 0 };
  layout(root, 0, state);
  const width = Math.max(1, state.next) * GAP_X + R;
  const height = (state.maxDepth + 1) * GAP_Y + R;
  const svg = s("svg", { class: "tree-svg", viewBox: `-${R} -${R} ${width + R} ${height + R}`, role: "img", "aria-label": label ?? `Factor tree of ${root.value}` });
  const draw = (node) => {
    const x = node.x;
    const y = node.depth * GAP_Y;
    if (node.children) {
      for (const child of node.children) {
        if (child.depth > maxDepth) continue;
        svg.append(s("line", { class: "tree-line", x1: x, y1: y, x2: child.x, y2: child.depth * GAP_Y }));
        draw(child);
      }
    }
    const prime = isPrime(node.value);
    const leaf = !node.children;
    const pickable = leaf && !prime && onPick;
    const g = s("g", { class: `tree-node${prime ? " tree-node--prime" : ""}${selected === node ? " tree-node--selected" : ""}${pickable ? " tree-node--pick" : ""}${node.depth === focusDepth ? " tree-node--focus" : ""}` });
    g.append(s("circle", { cx: x, cy: y, r: R }), s("text", { x, y: y + 5, "text-anchor": "middle" }, String(node.value)));
    if (pickable) {
      g.addEventListener("click", () => onPick(node));
    }
    svg.append(g);
  };
  draw(root);
  return svg;
}
