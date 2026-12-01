// Grade 7 powers lab: see why a^m × a^n = a^(m+n) and (a^m)^n = a^(m×n) by counting the factors.
import { h, clear } from "../ui.js";

const SUP = { 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹" };
const sup = (k) => String(k).split("").map((d) => SUP[d]).join("");
const times = (base, count) => Array(count).fill(base).join(" × ");

export function createPowersLab(root, config, hooks) {
  const bases = config.bases ?? [2, 3, 5, 10];
  let tab = "multiply";
  let base = bases[0];
  let m = 3;
  let n = 2;
  const seenPairs = new Set();
  const seenNested = new Set();

  const tabs = h("div", { class: "chips", role: "group", "aria-label": "Activity" });
  const body = h("div", { class: "model-canvas pattern-body" });
  const note = h("p", { class: "readout readout--line", "aria-live": "polite" });
  const progress = h("ul", { class: "checklist", hidden: true });
  root.append(h("div", { class: "model-head" }, h("p", { class: "eyebrow" }, "Your discovery lab"), h("p", { class: "small muted" }, "Powers")), tabs, body, note, progress);
  [["multiply", "Multiplying powers"], ["nested", "A power of a power"]].forEach(([id, label]) => {
    const chip = h("button", { type: "button", class: "chip", "data-tab": id, "aria-pressed": String(id === tab) }, label);
    chip.addEventListener("click", () => { tab = id; render(); hooks.touched(); });
    tabs.append(chip);
  });

  const dots = (count, cls) => Array.from({ length: count }, () => h("span", { class: `factor-dot ${cls}`, "aria-hidden": "true" }, String(base)));

  function stepper(label, value, set) {
    const minus = h("button", { type: "button", class: "btn", "aria-label": `Less ${label}`, disabled: value <= 1 }, "−");
    const plus = h("button", { type: "button", class: "btn", "aria-label": `More ${label}`, disabled: value >= 5 }, "+");
    minus.addEventListener("click", () => { set(value - 1); render(); hooks.touched(); });
    plus.addEventListener("click", () => { set(value + 1); render(); hooks.touched(); });
    return h("div", { class: "row stepper" }, h("span", { class: "stepper__label" }, label), minus, h("strong", { class: "stepper__value" }, String(value)), plus);
  }

  function render() {
    tabs.querySelectorAll(".chip").forEach((c) => c.setAttribute("aria-pressed", String(c.dataset.tab === tab)));
    clear(body);
    const picker = h("div", { class: "chips", role: "group", "aria-label": "Base" });
    bases.forEach((b) => {
      const c = h("button", { type: "button", class: "chip", "aria-pressed": String(b === base) }, `base ${b}`);
      c.addEventListener("click", () => { base = b; render(); hooks.touched(); });
      picker.append(c);
    });
    const value = (k) => base ** k;
    if (tab === "multiply") {
      seenPairs.add(`${base}-${m}-${n}`);
      body.append(picker,
        stepper("first power", m, (v) => { m = v; }), stepper("second power", n, (v) => { n = v; }),
        h("p", { class: "story-text" }, `${base}${sup(m)} × ${base}${sup(n)}`),
        h("div", { class: "factor-row", role: "img", "aria-label": `${m} factors of ${base}, then ${n} more factors of ${base}` },
          h("span", { class: "factor-group" }, dots(m, "factor-dot--a")), h("span", { class: "factor-times" }, "×"), h("span", { class: "factor-group" }, dots(n, "factor-dot--b"))));
      note.textContent = `${base}${sup(m)} × ${base}${sup(n)} = (${times(base, m)}) × (${times(base, n)}) = ${base}${sup(m + n)}. Count the factors: ${m} + ${n} = ${m + n}. The value is ${value(m + n)}.`;
    } else {
      seenNested.add(`${base}-${m}-${n}`);
      const groups = Array.from({ length: n }, () => h("span", { class: "factor-group" }, dots(m, "factor-dot--a")));
      body.append(picker,
        stepper("power inside", m, (v) => { m = v; }), stepper("groups", n, (v) => { n = v; }),
        h("p", { class: "story-text" }, `(${base}${sup(m)})${sup(n)}`),
        h("div", { class: "factor-row", role: "img", "aria-label": `${n} groups of ${m} factors of ${base}` }, groups));
      note.textContent = `(${base}${sup(m)})${sup(n)} means ${n} groups of ${base}${sup(m)}. That is ${n} groups of ${m} factors, so ${n} × ${m} = ${m * n} factors: ${base}${sup(m * n)} = ${value(m * n)}.`;
    }
    renderProgress();
    if (seenPairs.size >= 3 && seenNested.size >= 2) hooks.done();
  }

  function renderProgress() {
    clear(progress);
    progress.append(
      h("li", {}, seenPairs.size >= 3 ? "✓ " : "○ ", `Tried three different pairs of powers to multiply (${Math.min(seenPairs.size, 3)} of 3)`),
      h("li", {}, seenNested.size >= 2 ? "✓ " : "○ ", `Looked at a power of a power twice (${Math.min(seenNested.size, 2)} of 2)`));
  }

  render();
  return {
    enterStage(stage, slot) {
      progress.hidden = stage !== "interact";
      if (stage === "interact") slot.append(h("p", { class: "small muted" }, "Your progress shows under the picture."));
    },
    afterPredict() { tab = "multiply"; base = bases[0]; m = 3; n = 2; render(); },
    tutor: () => ({ current_n: null }),
  };
}
