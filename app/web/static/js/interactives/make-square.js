// Lesson 5 interactive: multiply or divide by a prime until every prime factor has a partner.
import { h, clear } from "../ui.js";
import { pairUp, primeFactors } from "../math.js";

const PRIMES = [2, 3, 5, 7, 11, 13];

export function createMakeSquare(root, config, hooks) {
  const presets = config.presets ?? [48, 252, 396, 1620];
  let start = presets[0];
  let value = start;
  const ops = [];
  const used = { multiply: false, divide: false };
  const made = new Set();

  const picker = h("div", { class: "chips", role: "group", "aria-label": "Starting number" });
  const board = h("div", { class: "pair-board", role: "group", "aria-label": "Prime factors with pairs and lonely tiles" });
  const current = h("output", { class: "readout", "aria-live": "polite" });
  const message = h("p", { class: "muted", "aria-live": "polite" });
  const mult = h("div", { class: "chips", role: "group", "aria-label": "Multiply by a prime" });
  const div = h("div", { class: "chips", role: "group", "aria-label": "Divide by a prime" });
  const reset = h("button", { type: "button", class: "btn" }, "Start again");
  const progress = h("ul", { class: "checklist", hidden: true });

  root.append(
    h("div", { class: "model-head" }, h("p", { class: "eyebrow" }, "Your discovery lab"), current),
    picker, h("div", { class: "model-canvas" }, board), message,
    h("p", { class: "small muted" }, "Multiply by"), mult, h("p", { class: "small muted" }, "Or divide by"), div,
    h("div", { class: "row" }, reset), progress);

  presets.forEach((p) => {
    const chip = h("button", { type: "button", class: "chip", "data-n": p, "aria-pressed": String(p === start) }, String(p));
    chip.addEventListener("click", () => { start = p; restart(); hooks.touched(); });
    picker.append(chip);
  });

  function render() {
    picker.querySelectorAll(".chip").forEach((chip) => chip.setAttribute("aria-pressed", String(Number(chip.dataset.n) === start)));
    const factors = primeFactors(value);
    const { pairs, alone } = pairUp(factors);
    clear(board);
    pairs.forEach(([a], i) => {
      board.append(h("span", { class: `pair-tile pair-tile--paired pair-tile--g${i % 4}` }, String(a)), h("span", { class: `pair-tile pair-tile--paired pair-tile--g${i % 4}` }, String(a)));
    });
    alone.forEach((p) => board.append(h("span", { class: "pair-tile pair-tile--alone", "aria-label": `${p}, alone` }, String(p))));
    current.textContent = `${ops.length ? `${start} ${ops.join(" ")} = ` : ""}${value}`;
    const perfect = alone.length === 0;
    message.textContent = perfect
      ? `${value} is a perfect square: √${value} = ${pairs.reduce((a, [p]) => a * p, 1)}. Every prime has a partner.`
      : `Alone: ${alone.join(", ")}. Multiply or divide to fix ${alone.length > 1 ? "them" : "it"}.`;
    clear(mult); clear(div);
    PRIMES.forEach((p) => {
      const m = h("button", { type: "button", class: "chip" }, `× ${p}`);
      m.addEventListener("click", () => apply("multiply", p));
      mult.append(m);
      const d = h("button", { type: "button", class: "chip", disabled: value % p !== 0 || value / p < 1 }, `÷ ${p}`);
      d.addEventListener("click", () => apply("divide", p));
      div.append(d);
    });
    if (perfect && ops.length) { made.add(`${start}:${ops.join("")}`); used[ops.some((o) => o.startsWith("×")) ? "multiply" : "divide"] = true; }
    renderProgress();
    if (made.size >= 2 && used.multiply && used.divide) hooks.done();
  }

  function apply(kind, p) {
    if (kind === "multiply") { value *= p; ops.push(`× ${p}`); } else { value /= p; ops.push(`÷ ${p}`); }
    hooks.touched();
    render();
  }

  function restart() { value = start; ops.length = 0; render(); }
  reset.addEventListener("click", restart);

  function renderProgress() {
    clear(progress);
    progress.append(
      h("li", {}, made.size >= 2 ? "✓ " : "○ ", `Made two numbers into perfect squares (${Math.min(made.size, 2)} of 2)`),
      h("li", {}, used.multiply && used.divide ? "✓ " : "○ ", "Used both multiplying and dividing"));
  }

  restart();
  return {
    enterStage(stage, slot) {
      progress.hidden = stage !== "interact";
      if (stage === "interact") slot.append(h("p", { class: "small muted" }, "Your progress shows under the picture."));
    },
    afterPredict() {},
    tutor: () => ({ current_n: null }),
  };
}
