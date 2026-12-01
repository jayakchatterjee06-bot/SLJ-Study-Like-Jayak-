// Lesson 7 interactive: step through the long-division method. The steps are produced on the
// server from exact integer arithmetic, so they are always true.
import { api } from "../api.js";
import { banner, clear, h } from "../ui.js";

export function createLongDivision(root, config, hooks) {
  const presets = config.presets ?? ["529", "4096", "12.96", "7000"];
  let number = presets[0];
  let data = null;
  let index = 0;
  const finished = new Set();

  const picker = h("div", { class: "chips", role: "group", "aria-label": "Number to take the root of" });
  const header = h("div", { class: "ld-header" });
  const work = h("ol", { class: "ld-steps" });
  const message = h("p", { class: "muted", "aria-live": "polite" });
  const next = h("button", { type: "button", class: "btn btn--primary" }, "Next move");
  const back = h("button", { type: "button", class: "btn" }, "Back");
  const progress = h("ul", { class: "checklist", hidden: true });

  root.append(
    h("div", { class: "model-head" }, h("p", { class: "eyebrow" }, "Your discovery lab"), h("p", { class: "small muted" }, "One move at a time")),
    picker, h("div", { class: "model-canvas ld-canvas" }, header, work), message,
    h("div", { class: "row" }, back, next), progress);

  presets.forEach((p) => {
    const chip = h("button", { type: "button", class: "chip", "data-n": p, "aria-pressed": String(p === number) }, p);
    chip.addEventListener("click", () => { number = p; load(); hooks.touched(); });
    picker.append(chip);
  });

  async function load() {
    index = 0;
    clear(work);
    message.textContent = "Getting the steps ready…";
    try {
      data = await api(`/api/models/long-division?n=${encodeURIComponent(number)}`);
      message.textContent = "";
      render();
    } catch {
      data = null;
      clear(header);
      clear(work);
      message.replaceChildren(banner("retry", "The steps did not load.", "Check your connection and try again.", h("button", { type: "button", class: "btn", onclick: load }, "Try again")));
    }
  }

  function render() {
    if (!data) return;
    picker.querySelectorAll(".chip").forEach((chip) => chip.setAttribute("aria-pressed", String(chip.dataset.n === number)));
    clear(header);
    const found = [...data.steps.slice(0, index + 1)].reverse().find((step) => step.quotient)?.quotient ?? "";
    header.append(
      h("p", { class: "small muted" }, "√ of"),
      h("p", { class: "ld-number", "aria-label": `${number}, grouped in pairs: ${data.pairs.join(", ")}` }, ...data.pairs.map((pair, i) => h("span", { class: "ld-pair" }, pair, i < data.pairs.length - 1 ? " " : ""))),
      h("p", { class: "small muted" }, "root so far"),
      h("p", { class: "readout ld-root" }, found || "…"));
    clear(work);
    data.steps.slice(0, index + 1).forEach((step, i) => work.append(h("li", { class: i === index ? "ld-step ld-step--now" : "ld-step", "aria-current": i === index ? "step" : null }, step.text)));
    work.scrollTop = work.scrollHeight;
    back.disabled = index === 0;
    next.disabled = index >= data.steps.length - 1;
    next.textContent = index === data.steps.length - 2 ? "Finish" : "Next move";
    if (index === data.steps.length - 1) { finished.add(number); }
    renderProgress();
    if (finished.size >= 2) hooks.done();
  }

  function renderProgress() {
    clear(progress);
    progress.append(h("li", {}, finished.size >= 2 ? "✓ " : "○ ", `Reached the end for two different numbers (${Math.min(finished.size, 2)} of 2)`));
  }

  next.addEventListener("click", () => { index += 1; render(); hooks.touched(); });
  back.addEventListener("click", () => { index -= 1; render(); });
  load();

  return {
    enterStage(stage, slot) {
      progress.hidden = stage !== "interact";
      if (stage === "interact") slot.append(h("p", { class: "small muted" }, "Your progress shows under the picture."));
    },
    afterPredict() {},
    tutor: () => ({ current_n: null }),
  };
}
