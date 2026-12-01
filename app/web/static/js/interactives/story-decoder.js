// Lesson 8 interactive: decode a story. What is asked? Which tool? Then the steps.
// The stories, the right answers and the steps are authored in the lesson content.
import { h, clear } from "../ui.js";

export function createStoryDecoder(root, config, hooks) {
  const stories = config.stories;
  let current = 0;
  const completed = new Set();
  let askedOk = false;
  let toolOk = false;

  const picker = h("div", { class: "chips", role: "group", "aria-label": "Story" });
  const text = h("p", { class: "story-text" });
  const askRow = h("div", { class: "chips", role: "group", "aria-label": "What does the story ask?" });
  const toolRow = h("div", { class: "chips", role: "group", "aria-label": "Which tool will you use?" });
  const askNote = h("p", { class: "small", "aria-live": "polite" });
  const toolNote = h("p", { class: "small", "aria-live": "polite" });
  const steps = h("ol", { class: "steps", hidden: true });
  const progress = h("ul", { class: "checklist", hidden: true });

  root.append(
    h("div", { class: "model-head" }, h("p", { class: "eyebrow" }, "Your discovery lab"), h("p", { class: "small muted" }, "Decode the story")),
    picker, h("div", { class: "model-canvas story-card" }, text),
    h("p", { class: "item-prompt" }, "1. What does the story ask you to find?"), askRow, askNote,
    h("p", { class: "item-prompt" }, "2. Which tool will you use?"), toolRow, toolNote,
    h("p", { class: "item-prompt" }, "3. The steps"), steps, progress);

  stories.forEach((_, i) => {
    const chip = h("button", { type: "button", class: "chip", "data-i": i, "aria-pressed": String(i === current) }, `Story ${i + 1}`);
    chip.addEventListener("click", () => { current = i; show(); hooks.touched(); });
    picker.append(chip);
  });

  function options(row, list, correct, note, onCorrect, good, bad) {
    clear(row);
    list.forEach((label, i) => {
      const b = h("button", { type: "button", class: "chip" }, label);
      b.addEventListener("click", () => {
        hooks.touched();
        if (i === correct) {
          note.textContent = good;
          row.querySelectorAll("button").forEach((x) => { x.disabled = true; });
          b.setAttribute("aria-pressed", "true");
          onCorrect();
        } else {
          note.textContent = bad;
          b.disabled = true;
        }
      });
      row.append(b);
    });
  }

  function show() {
    const story = stories[current];
    picker.querySelectorAll(".chip").forEach((chip) => chip.setAttribute("aria-pressed", String(Number(chip.dataset.i) === current)));
    text.textContent = story.text;
    askedOk = false; toolOk = false;
    askNote.textContent = ""; toolNote.textContent = "";
    steps.hidden = true; clear(steps);
    options(askRow, story.asks, story.asks_correct, askNote, () => { askedOk = true; check(); }, "✓ Yes, that is what the last sentence asks for.", "Not quite. Read the last sentence of the story again.");
    options(toolRow, story.tools, story.tool_correct, toolNote, () => { toolOk = true; check(); }, "✓ That tool fits the clue words in the story.", "Not quite. Look at the clue words: what is given and what is asked?");
    renderProgress();
  }

  function check() {
    if (!(askedOk && toolOk)) return;
    const story = stories[current];
    clear(steps);
    story.steps.forEach((step) => steps.append(h("li", {}, step)));
    steps.hidden = false;
    completed.add(current);
    renderProgress();
    if (completed.size >= 2) hooks.done();
  }

  function renderProgress() {
    clear(progress);
    progress.append(h("li", {}, completed.size >= 2 ? "✓ " : "○ ", `Decoded two stories (${Math.min(completed.size, 2)} of 2)`));
  }

  show();
  return {
    enterStage(stage, slot) {
      progress.hidden = stage !== "interact";
      if (stage === "interact") slot.append(h("p", { class: "small muted" }, "Your progress shows under the picture."));
    },
    afterPredict() {},
    tutor: () => ({ current_n: null }),
  };
}
