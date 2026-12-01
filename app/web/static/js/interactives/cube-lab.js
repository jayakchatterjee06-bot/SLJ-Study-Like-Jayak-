// Lesson 10 interactive: build a cube from unit cubes, and group prime factors in threes.
import { h, clear } from "../ui.js";
import { cubeStackSvg } from "../illustrations.js";
import { primeFactors } from "../math.js";

export function createCubeLab(root, config, hooks) {
  const presets = config.presets ?? [216, 1728, 3375, 500];
  // Grade 7 only builds cubes; the prime-factor grouping tab is for Grade 8.
  const activities = config.tabs ?? ["build", "group"];
  let tab = "build";
  let side = 3;
  let number = presets[0];
  let tiles = [];
  let chosen = [];
  let nextGroup = 1;
  const solved = new Set();
  const built = new Set();

  const tabs = h("div", { class: "chips", role: "group", "aria-label": "Activity" });
  const body = h("div", { class: "model-canvas pattern-body" });
  const note = h("p", { class: "readout readout--line", "aria-live": "polite" });
  const progress = h("ul", { class: "checklist", hidden: true });
  root.append(h("div", { class: "model-head" }, h("p", { class: "eyebrow" }, "Your discovery lab"), h("p", { class: "small muted" }, "Cubes and cube roots")), tabs, body, note, progress);
  [["build", "Build a cube"], ["group", "Group in threes"]].filter(([id]) => activities.includes(id)).forEach(([id, label]) => {
    const chip = h("button", { type: "button", class: "chip", "data-tab": id, "aria-pressed": String(id === tab) }, label);
    chip.addEventListener("click", () => { tab = id; render(); });
    tabs.append(chip);
  });

  function restart() { tiles = primeFactors(number).map((value) => ({ value, group: null })); chosen = []; nextGroup = 1; }
  restart();

  function render() {
    tabs.querySelectorAll(".chip").forEach((c) => c.setAttribute("aria-pressed", String(c.dataset.tab === tab)));
    clear(body);
    if (tab === "build") {
      const minus = h("button", { type: "button", class: "btn btn--stepper", "aria-label": "Make the cube one smaller", disabled: side <= 1 }, "−");
      const plus = h("button", { type: "button", class: "btn btn--stepper btn--accent", "aria-label": "Make the cube one bigger", disabled: side >= 6 }, "+");
      minus.addEventListener("click", () => { side -= 1; built.add(side); hooks.touched(); render(); });
      plus.addEventListener("click", () => { side += 1; built.add(side); hooks.touched(); render(); });
      body.append(cubeStackSvg(side), h("div", { class: "stepper-control" }, minus, h("div", { class: "side-box" }, h("span", { class: "small muted" }, "edge"), h("span", { class: "side-value" }, `${side}`)), plus));
      note.textContent = `${side} × ${side} × ${side} = ${side ** 3} small cubes. One layer is ${side} × ${side} = ${side * side}, and there are ${side} layers.`;
    } else {
      const picker = h("div", { class: "chips", role: "group", "aria-label": "Number to take the cube root of" });
      presets.forEach((p) => {
        const c = h("button", { type: "button", class: "chip", "data-n": p, "aria-pressed": String(p === number) }, String(p));
        c.addEventListener("click", () => { number = p; restart(); hooks.touched(); render(); });
        picker.append(c);
      });
      const board = h("div", { class: "pair-board", role: "group", "aria-label": "Prime factor tiles" });
      const order = [...tiles.keys()].sort((a, b) => (tiles[a].group ?? 999) - (tiles[b].group ?? 999) || tiles[a].value - tiles[b].value);
      order.forEach((i) => {
        const t = tiles[i];
        const b = h("button", { type: "button", class: `pair-tile${t.group ? ` pair-tile--paired pair-tile--g${t.group % 4}` : ""}${chosen.includes(i) ? " pair-tile--selected" : ""}`, "aria-pressed": String(chosen.includes(i)), "aria-label": `${t.value}${t.group ? `, in triple ${t.group}` : ", not grouped"}` }, String(t.value));
        b.addEventListener("click", () => tap(i));
        board.append(b);
      });
      const alone = tiles.filter((t) => !t.group);
      const take = h("button", { type: "button", class: "btn btn--primary", hidden: alone.length > 0 }, "Take one from each triple");
      const auto = h("button", { type: "button", class: "btn btn--quiet" }, "Group them for me");
      const reset = h("button", { type: "button", class: "btn" }, "Start again");
      take.addEventListener("click", () => {
        const seen = new Set(); const picks = [];
        tiles.forEach((t) => { if (!seen.has(t.group)) { seen.add(t.group); picks.push(t.value); } });
        const product = picks.reduce((a, b) => a * b, 1);
        solved.add(number);
        note.textContent = `∛${number} = ${picks.join(" × ")} = ${product}`;
        renderProgress();
        if (solved.size >= 2) hooks.done();
      });
      auto.addEventListener("click", () => {
        const counts = new Map(); tiles.forEach((t) => counts.set(t.value, (counts.get(t.value) ?? 0) + 1));
        tiles = []; nextGroup = 1;
        for (const [value, count] of [...counts.entries()].sort((a, b) => a[0] - b[0])) {
          for (let k = 0; k < Math.floor(count / 3); k += 1) { for (let r = 0; r < 3; r += 1) tiles.push({ value, group: nextGroup }); nextGroup += 1; }
          for (let r = 0; r < count % 3; r += 1) tiles.push({ value, group: null });
        }
        chosen = []; hooks.touched(); render();
        const left = tiles.filter((t) => !t.group).map((t) => t.value);
        if (left.length) note.textContent = `${[...new Set(left)].join(" and ")} cannot be grouped in threes, so ${number} is not a perfect cube.`;
      });
      reset.addEventListener("click", () => { restart(); render(); });
      body.append(picker, board, h("div", { class: "row" }, take, auto, reset));
      if (!note.textContent.startsWith("∛")) note.textContent = alone.length ? `${alone.length} tile${alone.length === 1 ? "" : "s"} not in a triple yet. Tap three equal tiles.` : "Every tile is in a triple.";
    }
    renderProgress();
  }

  function tap(i) {
    const t = tiles[i];
    if (t.group) { tiles.forEach((x) => { if (x.group === t.group) x.group = null; }); chosen = []; }
    else if (chosen.includes(i)) chosen = chosen.filter((c) => c !== i);
    else if (chosen.length && tiles[chosen[0]].value !== t.value) { note.textContent = `${tiles[chosen[0]].value} and ${t.value} are different. A triple needs three equal primes.`; chosen = []; render(); return; }
    else chosen.push(i);
    if (chosen.length === 3) { chosen.forEach((c) => { tiles[c].group = nextGroup; }); nextGroup += 1; chosen = []; hooks.touched(); }
    render();
  }

  function renderProgress() {
    clear(progress);
    const need = activities.includes("group") ? 2 : 3;
    progress.append(h("li", {}, built.size >= need ? "✓ " : "○ ", `Built cubes of ${need === 2 ? "two" : "three"} different sizes (${Math.min(built.size, need)} of ${need})`));
    if (activities.includes("group")) progress.append(h("li", {}, solved.size >= 2 ? "✓ " : "○ ", `Found the cube root of two numbers (${Math.min(solved.size, 2)} of 2)`));
    else if (built.size >= need) hooks.done();
  }

  render();
  return {
    enterStage(stage, slot) {
      progress.hidden = stage !== "interact";
      if (stage === "interact") slot.append(h("p", { class: "small muted" }, "Your progress shows under the picture."));
    },
    afterPredict() { tab = "build"; side = 3; render(); },
    tutor: () => ({ current_n: null }),
  };
}
