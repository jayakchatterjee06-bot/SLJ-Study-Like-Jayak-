// Practice screen: choose a set, then one question at a time. Progress is saved on this device.
import { api } from "./api.js";
import { mountItem } from "./item-card.js";
import { mountTutor, wireTutorToggle } from "./tutor.js";
import { repo } from "./repository.js";
import { banner, clear, h, newId } from "./ui.js";

const wanted = new URLSearchParams(location.search).get("set");
const stage = document.getElementById("practice-stage");
const barHolder = document.getElementById("practice-bar");
let items = [];
let setInfo = null;
let current = null;

const saved = () => repo.data.practice.sets[setInfo.id];

function setBar(text) {
  clear(barHolder);
  if (!text) return;
  barHolder.append(h("div", { class: "sticky-bar__inner" },
    h("a", { class: "btn btn--quiet", href: "/practice" }, "← All sets"),
    h("p", { class: "eyebrow", id: "progress-label" }, text)));
}

function sessionAttempts() {
  return repo.data.attempts.filter((a) => a.session_id === saved().sessionId && a.source === "practice");
}

function renderQuestion() {
  clear(stage);
  const state = saved();
  if (state.done || state.index >= items.length) return renderDone();
  const item = items[state.index];
  setBar(`${setInfo.title} · Question ${state.index + 1} of ${items.length}`);
  const holder = h("div", { class: "card stack" });
  const next = h("button", { type: "button", class: "btn btn--primary", hidden: true },
    state.index === items.length - 1 ? "Finish" : "Next question");
  next.addEventListener("click", () => {
    state.index += 1;
    state.done = state.index >= items.length;
    repo.save();
    renderQuestion();
  });
  stage.append(holder);
  current = mountItem(holder, item, {
    source: "practice",
    getSessionId: () => state.sessionId,
    onAttempt: (attempt) => repo.addAttempt(attempt),
    onResolved: () => { next.hidden = false; if (!holder.contains(next)) holder.append(next); },
  });
  holder.append(next);
  current.focus();
}

function renderDone() {
  const first = new Map();
  for (const a of sessionAttempts()) if (!first.has(a.item_id)) first.set(a.item_id, a);
  const right = [...first.values()].filter((a) => a.correct).length;
  setBar(`${setInfo.title} · Finished`);
  clear(stage);
  stage.append(h("div", { class: "card stack" },
    h("h2", {}, "You finished this set."),
    h("p", {}, `${right} of ${first.size} were right on the first try. Mistakes along the way are part of learning, and your curve shows the trend over time.`),
    h("div", { class: "row" },
      h("a", { class: "btn btn--primary", href: "/progress" }, "See my learning curve"),
      h("a", { class: "btn", href: "/practice" }, "Pick another set"),
      h("button", { type: "button", class: "btn", onclick: startNew }, "Practise this set again"))));
  current = null;
}

function startNew() {
  repo.data.practice.sets[setInfo.id] = { sessionId: newId(), index: 0, done: false };
  repo.save();
  renderQuestion();
}

function loading(text) {
  clear(stage);
  stage.append(h("div", { class: "state panel", role: "status" }, h("h2", {}, "Loading"), h("p", { class: "muted" }, text)));
}

function failed(retry) {
  clear(stage);
  stage.append(banner("retry", "That did not load.", "Nothing you did is lost.", h("button", { type: "button", class: "btn", onclick: retry }, "Try again")));
}

async function showSets() {
  setBar("");
  loading("Getting the question sets ready…");
  try {
    const { sets } = await api("/api/practice/sets");
    clear(stage);
    stage.append(h("div", { class: "grid-cards" }, sets.map((s) => {
      const state = repo.practiceSet(s.id);
      const label = state?.done ? "Finished. Practise again" : state ? `Continue (question ${state.index + 1})` : "Start";
      return h("section", { class: "card stack" },
        h("h2", {}, s.title), h("p", { class: "muted" }, s.description), h("p", { class: "small muted" }, `${s.count} questions`),
        h("a", { class: "btn btn--primary", href: `/practice?set=${s.id}` }, label));
    })));
  } catch {
    failed(showSets);
  }
}

async function openSet(id) {
  loading("Getting your questions ready…");
  try {
    const { sets } = await api("/api/practice/sets");
    setInfo = sets.find((s) => s.id === id);
    if (!setInfo) return showSets();
    items = (await api(`/api/practice/items?group=${encodeURIComponent(id)}`)).items;
  } catch {
    return failed(() => openSet(id));
  }
  const state = repo.practiceSet(id);
  if (!state) {
    repo.data.practice.sets[id] = { sessionId: newId(), index: 0, done: false };
    repo.save();
  } else if (state.done) {
    startNew();
    return;
  }
  renderQuestion();
}

mountTutor(document.getElementById("tutor-root"), {
  topic: () => api(`/api/tutor/topic?lesson_id=${encodeURIComponent(wanted ?? "")}`).then((r) => r.topic),
  getContext: () => ({
    screen: "practice",
    current_n: null,
    recent_attempts: repo.recentAttempts(5),
    ...(current ? current.tutorState() : { item_id: null, hints_used: 0, item_state: "open" }),
  }),
  onBack: () => current?.focus(),
});
wireTutorToggle();
if (wanted) openSet(wanted); else showSets();
