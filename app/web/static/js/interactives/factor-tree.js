// Lesson 3 interactive: build a factor tree by choosing which prime to split by.
import { h, clear } from "../ui.js";
import { indexForm, isPrime } from "../math.js";
import { leaves, makeNode, split, treeSvg } from "./tree.js";

const PRIMES = [2, 3, 5, 7, 11, 13];

export function createFactorTree(root, config, hooks) {
  const presets = config.presets ?? [36, 84, 360, 1764];
  let n = presets[0];
  let tree = makeNode(n);
  let selected = null;
  const completed = new Set();

  const picker = h("div", { class: "chips", role: "group", "aria-label": "Number to factorise" });
  const holder = h("div", { class: "model-canvas tree-holder" });
  const pickRow = h("div", { class: "chips", role: "group", "aria-label": "Numbers you can split" });
  const primeRow = h("div", { class: "chips", role: "group", "aria-label": "Choose a prime to split by" });
  const message = h("p", { class: "muted", "aria-live": "polite" });
  const result = h("p", { class: "readout readout--line", "aria-live": "polite", hidden: true });
  const progress = h("ul", { class: "checklist", hidden: true });
  const reset = h("button", { type: "button", class: "btn" }, "Start again");
  const help = h("button", { type: "button", class: "btn btn--quiet" }, "Show me the next split");

  root.append(
    h("div", { class: "model-head" }, h("p", { class: "eyebrow" }, "Your discovery lab"), h("p", { class: "small muted" }, "Tap a number, then a prime")),
    picker, holder, message,
    h("p", { class: "small muted", id: "pick-label" }, "Pick a number to split"), pickRow,
    h("p", { class: "small muted" }, "Then pick a prime that divides it"), primeRow,
    h("div", { class: "row" }, reset, help), result, progress);

  presets.forEach((p) => {
    const chip = h("button", { type: "button", class: "chip", "data-n": p, "aria-pressed": String(p === n) }, String(p));
    chip.addEventListener("click", () => { n = p; restart(); hooks.touched(); });
    picker.append(chip);
  });

  const composites = () => leaves(tree).filter((node) => !isPrime(node.value));

  function render() {
    clear(holder);
    holder.append(treeSvg(tree, { selected, onPick: (node) => { selected = node; render(); } }));
    picker.querySelectorAll(".chip").forEach((chip) => chip.setAttribute("aria-pressed", String(Number(chip.dataset.n) === n)));
    clear(pickRow);
    composites().forEach((node) => {
      const b = h("button", { type: "button", class: "chip", "aria-pressed": String(selected === node) }, String(node.value));
      b.addEventListener("click", () => { selected = node; render(); });
      pickRow.append(b);
    });
    if (!composites().length) pickRow.append(h("span", { class: "small muted" }, "Nothing left to split"));
    clear(primeRow);
    PRIMES.forEach((p) => {
      const ok = selected && selected.value % p === 0;
      const b = h("button", { type: "button", class: "chip", disabled: !ok }, String(p));
      b.addEventListener("click", () => choose(p));
      primeRow.append(b);
    });
    const done = composites().length === 0;
    result.hidden = !done;
    if (done) {
      const factors = leaves(tree).map((l) => l.value).sort((a, b) => a - b);
      const plain = factors.join(" × ");
      const compact = indexForm(factors);
      result.textContent = `${n} = ${plain}${compact !== plain ? ` = ${compact}` : ""}`;
      message.textContent = "Every end of every branch is a prime. That is the prime factorisation.";
      completed.add(n);
    } else {
      message.textContent = selected ? `Which prime divides ${selected.value}?` : "Tap one of the numbers that can still be split.";
    }
    renderProgress();
    if (completed.size >= 2) hooks.done();
  }

  function choose(p) {
    if (!selected || selected.value % p !== 0) return;
    split(selected, p);
    selected = null;
    hooks.touched();
    render();
  }

  function restart() { tree = makeNode(n); selected = null; render(); }
  reset.addEventListener("click", restart);
  help.addEventListener("click", () => {
    const target = selected ?? composites()[0];
    if (!target) return;
    const p = PRIMES.find((q) => target.value % q === 0) ?? target.value;
    selected = target;
    choose(p);
  });

  function renderProgress() {
    clear(progress);
    progress.append(h("li", {}, completed.size >= 2 ? "✓ " : "○ ", `Finished the tree for two different numbers (${Math.min(completed.size, 2)} of 2)`));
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
