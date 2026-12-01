// Lesson 4 interactive: pair up the prime factors and take one from each pair.
import { h, clear } from "../ui.js";
import { pairUp, primeFactors } from "../math.js";

export function createPairingBoard(root, config, hooks) {
  const presets = config.presets ?? [324, 256, 6400, 90];
  let n = presets[0];
  let tiles = []; // { value, pair: null | id }
  let selected = null;
  let nextPair = 1;
  const solved = new Set();

  const picker = h("div", { class: "chips", role: "group", "aria-label": "Number to take the root of" });
  const board = h("div", { class: "pair-board", role: "group", "aria-label": "Prime factor tiles" });
  const message = h("p", { class: "muted", "aria-live": "polite" });
  const result = h("p", { class: "readout readout--line", "aria-live": "polite", hidden: true });
  const take = h("button", { type: "button", class: "btn btn--primary" }, "Take one from each pair");
  const auto = h("button", { type: "button", class: "btn btn--quiet" }, "Pair them for me");
  const reset = h("button", { type: "button", class: "btn" }, "Start again");
  const progress = h("ul", { class: "checklist", hidden: true });

  root.append(
    h("div", { class: "model-head" }, h("p", { class: "eyebrow" }, "Your discovery lab"), h("p", { class: "small muted" }, "Tap two equal tiles to pair them")),
    picker, h("div", { class: "model-canvas" }, board), message,
    h("div", { class: "row" }, take, auto, reset), result, progress);

  presets.forEach((p) => {
    const chip = h("button", { type: "button", class: "chip", "data-n": p, "aria-pressed": String(p === n) }, String(p));
    chip.addEventListener("click", () => { n = p; restart(); hooks.touched(); });
    picker.append(chip);
  });

  function restart() {
    tiles = primeFactors(n).map((value) => ({ value, pair: null }));
    selected = null; nextPair = 1;
    result.hidden = true;
    render();
  }

  function tap(index) {
    const tile = tiles[index];
    if (tile.pair) { // tap a paired tile to undo that pair
      tiles.forEach((t) => { if (t.pair === tile.pair) t.pair = null; });
      selected = null;
    } else if (selected === null) {
      selected = index;
    } else if (selected === index) {
      selected = null;
    } else if (tiles[selected].value === tile.value) {
      tiles[selected].pair = tile.pair = nextPair++;
      selected = null;
      hooks.touched();
    } else {
      message.textContent = `${tiles[selected].value} and ${tile.value} are different, so they cannot be a pair.`;
      selected = null;
      render(true);
      return;
    }
    render();
  }

  const alone = () => tiles.filter((t) => !t.pair);

  function render(keepMessage = false) {
    picker.querySelectorAll(".chip").forEach((chip) => chip.setAttribute("aria-pressed", String(Number(chip.dataset.n) === n)));
    clear(board);
    const ordered = [...tiles.keys()].sort((a, b) => (tiles[a].pair ?? 999) - (tiles[b].pair ?? 999) || tiles[a].value - tiles[b].value);
    ordered.forEach((i) => {
      const t = tiles[i];
      const b = h("button", { type: "button", class: `pair-tile${t.pair ? ` pair-tile--paired pair-tile--g${t.pair % 4}` : ""}${selected === i ? " pair-tile--selected" : ""}`, "aria-pressed": String(selected === i),
        "aria-label": `${t.value}${t.pair ? `, paired (pair ${t.pair})` : ", not paired"}` }, String(t.value));
      b.addEventListener("click", () => tap(i));
      board.append(b);
    });
    const left = alone();
    const complete = left.length === 0;
    take.hidden = !complete;
    if (!keepMessage) {
      message.textContent = complete
        ? `All ${tiles.length} tiles are in pairs.`
        : selected !== null ? `Now tap another ${tiles[selected].value} to pair it.` : `${left.length} tile${left.length === 1 ? "" : "s"} still without a partner.`;
    }
    renderProgress();
  }

  take.addEventListener("click", () => {
    const chosen = [];
    const seen = new Set();
    tiles.forEach((t) => { if (!seen.has(t.pair)) { seen.add(t.pair); chosen.push(t.value); } });
    const product = chosen.reduce((a, b) => a * b, 1);
    result.hidden = false;
    result.textContent = `√${n} = ${chosen.join(" × ")} = ${product}`;
    solved.add(n);
    hooks.touched();
    renderProgress();
  });

  auto.addEventListener("click", () => {
    const { pairs, alone: single } = pairUp(primeFactors(n));
    tiles = []; nextPair = 1;
    pairs.forEach(([a, b]) => { tiles.push({ value: a, pair: nextPair }, { value: b, pair: nextPair }); nextPair += 1; });
    single.forEach((value) => tiles.push({ value, pair: null }));
    selected = null; render(); hooks.touched();
    if (single.length) message.textContent = `${single.join(" and ")} ${single.length > 1 ? "have" : "has"} no partner, so ${n} is not a perfect square.`;
  });

  reset.addEventListener("click", restart);

  function renderProgress() {
    clear(progress);
    progress.append(h("li", {}, solved.size >= 2 ? "✓ " : "○ ", `Found the root of two numbers (${Math.min(solved.size, 2)} of 2)`));
    if (solved.size >= 2) hooks.done();
  }

  restart();
  return {
    enterStage(stage, slot) {
      progress.hidden = stage !== "interact";
      if (stage === "interact") slot.append(h("p", { class: "small muted" }, "Your progress shows under the picture. Try 90 as well and see what is left over."));
    },
    afterPredict() {},
    tutor: () => ({ current_n: null }),
  };
}
