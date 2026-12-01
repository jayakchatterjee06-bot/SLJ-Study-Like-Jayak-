// Practice screen: one question at a time, with progress saved on this device.
import { api } from "./api.js";
import { mountItem } from "./item-card.js";
import { mountTutor, wireTutorToggle } from "./tutor.js";
import { repo } from "./repository.js";
import { banner, clear, h, newId } from "./ui.js";

const stage = document.getElementById("practice-stage");
let items = [];
let current = null;

function progressState() {
  return repo.data.practice;
}

function sessionAttempts() {
  return repo.data.attempts.filter((a) => a.session_id === progressState().sessionId && a.source === "practice");
}

function render() {
  clear(stage);
  const state = progressState();
  if (state.done || state.index >= items.length) return renderDone();
  const item = items[state.index];
  stage.append(h("p", { class: "eyebrow", id: "progress-label" }, `Question ${state.index + 1} of ${items.length}`));
  const holder = h("div", { class: "card stack" });
  stage.append(holder);
  const next = h("button", { type: "button", class: "btn btn--primary", hidden: true },
    state.index === items.length - 1 ? "Finish" : "Next question");
  next.addEventListener("click", () => {
    state.index += 1;
    state.done = state.index >= items.length;
    repo.save();
    render();
  });
  current = mountItem(holder, item, {
    source: "practice",
    getSessionId: () => state.sessionId,
    onAttempt: (attempt) => repo.addAttempt(attempt),
    onResolved: () => { next.hidden = false; next.focus(); },
  });
  holder.append(next);
  current.focus();
}

function renderDone() {
  const first = sessionAttempts().filter((a) => a.attempt_no === 1);
  const right = first.filter((a) => a.correct).length;
  clear(stage);
  stage.append(h("div", { class: "card stack" },
    h("h2", {}, "You finished this set."),
    h("p", {}, `${right} of ${first.length} were right on the first try. Mistakes along the way are part of learning, and your curve shows the trend over time.`),
    h("div", { class: "row" },
      h("a", { class: "btn btn--primary", href: "/progress" }, "See my learning curve"),
      h("a", { class: "btn", href: "/lesson" }, "Back to the lesson"),
      h("button", { type: "button", class: "btn", onclick: startNew }, "Practise again"))));
  current = null;
}

function startNew() {
  Object.assign(progressState(), { sessionId: newId(), index: 0, done: false });
  repo.save();
  render();
}

async function init() {
  stage.append(h("div", { class: "state panel", role: "status" }, h("h2", {}, "Loading"), h("p", { class: "muted" }, "Getting your questions ready…")));
  try {
    items = (await api("/api/practice/items")).items;
  } catch {
    clear(stage);
    stage.append(banner("retry", "The questions did not load.", "Nothing you did is lost.",
      h("button", { type: "button", class: "btn", onclick: () => { clear(stage); init(); } }, "Try again")));
    return;
  }
  if (!progressState().sessionId) {
    Object.assign(progressState(), { sessionId: newId(), index: 0, done: false });
    repo.save();
  }
  render();
}

mountTutor(document.getElementById("tutor-root"), {
  topic: "Square numbers",
  getContext: () => ({
    screen: "practice",
    current_n: null,
    recent_attempts: repo.recentAttempts(5),
    ...(current ? current.tutorState() : { item_id: null, hints_used: 0, item_state: "open" }),
  }),
  onBack: () => current?.focus(),
});
wireTutorToggle();
init();
