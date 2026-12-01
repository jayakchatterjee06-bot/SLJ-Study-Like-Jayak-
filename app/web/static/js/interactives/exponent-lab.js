// Lesson 11 interactive: the power ladder (negative exponents) and "same base" equations.
import { h, clear } from "../ui.js";
import { powerLadderSvg } from "../illustrations.js";

const sup = (k) => String(k).split("").map((d) => ({ 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹", "-": "⁻" })[d]).join("");

export function createExponentLab(root, config, hooks) {
  const bases = config.bases ?? [2, 3, 5, 10];
  const equations = config.equations ?? [];
  let tab = "ladder";
  let base = 2;
  let lowest = 0;
  let current = 0;
  const solved = new Set();
  const lowestSeen = new Set();

  const tabs = h("div", { class: "chips", role: "group", "aria-label": "Activity" });
  const body = h("div", { class: "model-canvas pattern-body" });
  const note = h("p", { class: "readout readout--line", "aria-live": "polite" });
  const progress = h("ul", { class: "checklist", hidden: true });
  root.append(h("div", { class: "model-head" }, h("p", { class: "eyebrow" }, "Your discovery lab"), h("p", { class: "small muted" }, "Powers")), tabs, body, note, progress);
  [["ladder", "The power ladder"], ["same", "Same base"]].forEach(([id, label]) => {
    const chip = h("button", { type: "button", class: "chip", "data-tab": id, "aria-pressed": String(id === tab) }, label);
    chip.addEventListener("click", () => { tab = id; render(); });
    tabs.append(chip);
  });

  function render() {
    tabs.querySelectorAll(".chip").forEach((c) => c.setAttribute("aria-pressed", String(c.dataset.tab === tab)));
    clear(body);
    if (tab === "ladder") {
      const picker = h("div", { class: "chips", role: "group", "aria-label": "Base" });
      bases.forEach((b) => {
        const c = h("button", { type: "button", class: "chip", "data-b": b, "aria-pressed": String(b === base) }, `base ${b}`);
        c.addEventListener("click", () => { base = b; lowest = 0; render(); hooks.touched(); });
        picker.append(c);
      });
      const down = h("button", { type: "button", class: "btn btn--primary", disabled: lowest <= -3 }, "Go one step down the ladder");
      down.addEventListener("click", () => { lowest -= 1; if (lowest <= -3) lowestSeen.add(base); hooks.touched(); render(); });
      const svg = powerLadderSvg(base, Math.min(lowest, 0) === 0 ? 0 : lowest);
      body.append(picker, svg, down);
      const k = lowest;
      note.textContent = k >= 0 ? `${base}⁰ = 1. Press the button to keep going down.` : `${base}${sup(k)} = 1/${base ** -k}: every step down divides by ${base}.`;
    } else {
      const eq = equations[current];
      const picker = h("div", { class: "chips", role: "group", "aria-label": "Equation" });
      equations.forEach((e, i) => {
        const c = h("button", { type: "button", class: "chip", "aria-pressed": String(i === current) }, `${e.base}^a = ${e.c}^${e.d}`);
        c.addEventListener("click", () => { current = i; render(); });
        picker.append(c);
      });
      const chips = h("div", { class: "chips", role: "group", "aria-label": `${eq.c} is ${eq.base} to the power of…` });
      for (let e = 1; e <= 4; e += 1) {
        const b = h("button", { type: "button", class: "chip", disabled: solved.has(current) }, String(e));
        b.addEventListener("click", () => {
          hooks.touched();
          if (eq.base ** e === eq.c) {
            solved.add(current);
            note.textContent = `${eq.c} = ${eq.base}${sup(e)}, so ${eq.c}${sup(eq.d)} = (${eq.base}${sup(e)})${sup(eq.d)} = ${eq.base}${sup(e * eq.d)}. So a = ${e * eq.d}.`;
            render();
            note.textContent = `${eq.c} = ${eq.base}${sup(e)}, so ${eq.c}${sup(eq.d)} = (${eq.base}${sup(e)})${sup(eq.d)} = ${eq.base}${sup(e * eq.d)}. So a = ${e * eq.d}.`;
            if (solved.size >= 3) hooks.done();
          } else {
            note.textContent = `${eq.base}${sup(e)} = ${eq.base ** e}, not ${eq.c}. Try another power.`;
          }
        });
        chips.append(b);
      }
      body.append(picker, h("p", { class: "story-text" }, `${eq.base}^a = ${eq.c}^${eq.d}`), h("p", { class: "item-prompt" }, `Write ${eq.c} as a power of ${eq.base}: ${eq.c} = ${eq.base}^?`), chips);
      if (!solved.has(current)) note.textContent = "Pick the power that makes the bases match, then both sides use the same base.";
    }
    renderProgress();
  }

  function renderProgress() {
    clear(progress);
    progress.append(h("li", {}, solved.size >= 3 ? "✓ " : "○ ", `Solved three equations by matching the base (${Math.min(solved.size, 3)} of 3)`),
      h("li", {}, lowestSeen.size >= 1 ? "✓ " : "○ ", "Went down the ladder to a negative power"));
  }

  render();
  return {
    enterStage(stage, slot) {
      progress.hidden = stage !== "interact";
      if (stage === "interact") slot.append(h("p", { class: "small muted" }, "Your progress shows under the picture."));
    },
    afterPredict() { tab = "ladder"; base = 2; lowest = -3; render(); },
    tutor: () => ({ current_n: null }),
  };
}
