// Lesson 9 interactive: three number patterns to play with.
import { h, clear } from "../ui.js";
import { oddSumSvg } from "../illustrations.js";

const TABS = [["odd", "Odd numbers build squares"], ["digits", "Last digits"], ["gaps", "Gaps between squares"]];

export function createPatternLab(root, config, hooks) {
  let tab = "odd";
  let n = 5;
  let gap = 4;
  const used = { odd: false, digits: new Set(), gaps: false };

  const tabs = h("div", { class: "chips", role: "group", "aria-label": "Pattern" });
  const body = h("div", { class: "model-canvas pattern-body" });
  const note = h("p", { class: "readout readout--line", "aria-live": "polite" });
  const progress = h("ul", { class: "checklist", hidden: true });
  root.append(h("div", { class: "model-head" }, h("p", { class: "eyebrow" }, "Your discovery lab"), h("p", { class: "small muted" }, "Three patterns")), tabs, body, note, progress);
  TABS.forEach(([id, label]) => {
    const chip = h("button", { type: "button", class: "chip", "data-tab": id, "aria-pressed": String(id === tab) }, label);
    chip.addEventListener("click", () => { tab = id; render(); });
    tabs.append(chip);
  });

  function stepper(value, set, label, max) {
    const minus = h("button", { type: "button", class: "btn btn--stepper", "aria-label": `${label} one smaller`, disabled: value <= 1 }, "−");
    const plus = h("button", { type: "button", class: "btn btn--stepper btn--accent", "aria-label": `${label} one bigger`, disabled: value >= max }, "+");
    minus.addEventListener("click", () => { set(value - 1); hooks.touched(); });
    plus.addEventListener("click", () => { set(value + 1); hooks.touched(); });
    return h("div", { class: "stepper-control" }, minus, h("div", { class: "side-box" }, h("span", { class: "small muted" }, label), h("span", { class: "side-value" }, `n = ${value}`)), plus);
  }

  function render() {
    tabs.querySelectorAll(".chip").forEach((c) => c.setAttribute("aria-pressed", String(c.dataset.tab === tab)));
    clear(body);
    if (tab === "odd") {
      const odds = Array.from({ length: n }, (_, i) => 2 * i + 1);
      body.append(oddSumSvg(n), stepper(n, (v) => { n = v; used.odd = true; render(); }, "number of odd numbers", 10));
      note.textContent = `${odds.join(" + ")} = ${n * n} = ${n}²`;
    } else if (tab === "digits") {
      const grid = h("div", { class: "pair-board" });
      for (let d = 0; d <= 9; d += 1) {
        const b = h("button", { type: "button", class: `pair-tile${used.digits.has(d) ? " pair-tile--paired pair-tile--g0" : ""}`, "aria-label": `A number ending in ${d}` }, String(d));
        b.addEventListener("click", () => { used.digits.add(d); note.textContent = `A number ending in ${d} has a square ending in ${(d * d) % 10}  (${d} × ${d} = ${d * d}).`; hooks.touched(); render(); note.textContent = `A number ending in ${d} has a square ending in ${(d * d) % 10}  (${d} × ${d} = ${d * d}).`; });
        grid.append(b);
      }
      body.append(h("p", { class: "small muted" }, "Tap a last digit to see what the square ends in."), grid);
      if (!used.digits.size) note.textContent = "Squares can only end in 0, 1, 4, 5, 6 or 9. Tap digits and see why.";
    } else {
      const lo = gap * gap;
      const hi = (gap + 1) * (gap + 1);
      const between = hi - lo - 1;
      const list = between <= 12 ? Array.from({ length: between }, (_, i) => lo + 1 + i).join(", ") : `${lo + 1}, …, ${hi - 1}`;
      body.append(h("p", {}, `${gap}² = ${lo} and ${gap + 1}² = ${hi}`), h("p", { class: "muted" }, `Numbers between: ${list}`), stepper(gap, (v) => { gap = v; used.gaps = true; render(); }, "n", 15));
      note.textContent = `There are ${between} numbers between ${lo} and ${hi}, which is 2 × ${gap} = ${2 * gap}.`;
    }
    renderProgress();
    if (used.odd && used.digits.size >= 3 && used.gaps) hooks.done();
  }

  function renderProgress() {
    clear(progress);
    progress.append(
      h("li", {}, used.odd ? "✓ " : "○ ", "Changed the number of odd numbers"),
      h("li", {}, used.digits.size >= 3 ? "✓ " : "○ ", `Tapped three last digits (${Math.min(used.digits.size, 3)} of 3)`),
      h("li", {}, used.gaps ? "✓ " : "○ ", "Moved the gap between squares"));
  }

  render();
  return {
    enterStage(stage, slot) {
      progress.hidden = stage !== "interact";
      if (stage === "interact") slot.append(h("p", { class: "small muted" }, "Your progress shows under the picture."));
    },
    afterPredict() { tab = "odd"; n = 7; render(); },
    tutor: () => ({ current_n: null }),
  };
}
