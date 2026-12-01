// Lesson 6 interactive: trap a number between two consecutive squares.
import { h, clear } from "../ui.js";
import { numberLineSvg } from "../illustrations.js";

export function createRootEstimator(root, config, hooks) {
  const presets = config.presets ?? [50, 200, 750, 2000, 3000];
  let n = presets[0];
  let a = 5;
  const trapped = new Set();

  const picker = h("div", { class: "chips", role: "group", "aria-label": "Number to trap" });
  const line = h("div", { class: "model-canvas" });
  const status = h("p", { class: "readout readout--line", "aria-live": "polite" });
  const detail = h("p", { class: "muted", "aria-live": "polite" });
  const minus = h("button", { type: "button", class: "btn btn--stepper", "aria-label": "Make the lower number one smaller" }, "−");
  const plus = h("button", { type: "button", class: "btn btn--stepper btn--accent", "aria-label": "Make the lower number one bigger" }, "+");
  const aLabel = h("span", { class: "side-value" });
  const progress = h("ul", { class: "checklist", hidden: true });

  root.append(
    h("div", { class: "model-head" }, h("p", { class: "eyebrow" }, "Your discovery lab"), h("p", { class: "small muted" }, "Which two squares trap the number?")),
    picker, line, status, detail,
    h("div", { class: "model-controls" }, h("div", { class: "stepper-control" }, minus, h("div", { class: "side-box" }, h("span", { class: "small muted" }, "lower number a"), aLabel), plus)),
    progress);

  presets.forEach((p) => {
    const chip = h("button", { type: "button", class: "chip", "data-n": p, "aria-pressed": String(p === n) }, String(p));
    chip.addEventListener("click", () => { n = p; a = Math.max(1, Math.floor(Math.sqrt(n)) - 3); render(); hooks.touched(); });
    picker.append(chip);
  });

  function render() {
    picker.querySelectorAll(".chip").forEach((chip) => chip.setAttribute("aria-pressed", String(Number(chip.dataset.n) === n)));
    clear(line);
    line.append(numberLineSvg(n, a));
    aLabel.textContent = `a = ${a}`;
    const lo = a * a;
    const hi = (a + 1) * (a + 1);
    if (n >= lo && n < hi) {
      trapped.add(n);
      status.textContent = `${a}² = ${lo} ≤ ${n} < ${hi} = ${a + 1}², so ${a} < √${n} < ${a + 1}.`;
      detail.textContent = `To subtract down to a perfect square: ${n} − ${lo} = ${n - lo}. To add up to the next one: ${hi} − ${n} = ${hi - n}.`;
    } else if (n < lo) {
      status.textContent = `${a}² = ${lo} is already more than ${n}. Make a smaller.`;
      detail.textContent = "";
    } else {
      status.textContent = `${a + 1}² = ${hi} is still not more than ${n}. Make a bigger.`;
      detail.textContent = "";
    }
    minus.disabled = a <= 1;
    plus.disabled = a >= 120;
    renderProgress();
    if (trapped.size >= 3) hooks.done();
  }

  function renderProgress() {
    clear(progress);
    progress.append(h("li", {}, trapped.size >= 3 ? "✓ " : "○ ", `Trapped three different numbers (${Math.min(trapped.size, 3)} of 3)`));
  }

  minus.addEventListener("click", () => { a -= 1; render(); hooks.touched(); });
  plus.addEventListener("click", () => { a += 1; render(); hooks.touched(); });
  render();

  return {
    enterStage(stage, slot) {
      progress.hidden = stage !== "interact";
      if (stage === "interact") slot.append(h("p", { class: "small muted" }, "Your progress shows under the picture."));
    },
    afterPredict() { n = 50; a = 7; render(); },
    tutor: () => ({ current_n: null }),
  };
}
