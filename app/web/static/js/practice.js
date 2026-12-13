// Practice screen: choose a set, then one question at a time. Progress is saved on this device.
import { api } from "./api.js";
import { learnerSummary, loadMastery, refreshLearner } from "./learner.js";
import { mountItem } from "./item-card.js";
import { mountTutor, wireTutorToggle } from "./tutor.js";
import { repo } from "./repository.js";
import { banner, clear, h, newId } from "./ui.js";

const wanted = new URLSearchParams(location.search).get("set");
const START = "my-start"; // the personal set made from the starting-point check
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
  if (state.reason && state.index === 0) {
    stage.append(h("section", { class: "plan-note", "aria-label": "Why these questions" },
      h("p", { class: "eyebrow" }, "Why these questions"), h("p", {}, state.reason)));
  }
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
  const bridges = state.bridges ?? [];
  const asStore = bridges.find((b) => b.store_item === item.id);
  const asReuse = bridges.find((b) => b.reuse_item === item.id);
  current = mountItem(holder, item, {
    source: "practice",
    memory: asStore ? { role: "store" } : asReuse ? { role: "reuse" } : null,
    getSessionId: () => state.sessionId,
    onAttempt: (attempt) => repo.addAttempt(attempt),
    onResolved: () => { next.hidden = false; if (!holder.contains(next)) holder.append(next); refreshLearner(); },
  });
  holder.append(next);
  current.focus();
}

const isStart = wanted === START;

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
      isStart
        ? h("a", { class: "btn", href: saved().startLesson ? `/lesson/${saved().startLesson}` : "/learn" }, "Go to the recommended lesson")
        : h("a", { class: "btn", href: "/practice" }, "Pick another set"),
      isStart ? h("a", { class: "btn btn--quiet", href: "/practice" }, "All sets") : h("button", { type: "button", class: "btn", onclick: startNew }, "Practise this set again"))));
  current = null;
}

async function startNew() {
  loading("Choosing your questions…");
  const plan = await choosePlan(setInfo.id);
  items = plan.items;
  repo.data.practice.sets[setInfo.id] = { sessionId: newId(), index: 0, done: false, itemIds: items.map((i) => i.id), reason: plan.reason, strategy: plan.strategy, bridges: plan.bridges ?? [], think: plan.think ?? [] };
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
    const { sets: lessonSets } = await api("/api/practice/sets");
    const mine = repo.practiceSet(START);
    const sets = mine ? [{ id: START, title: "My problems", description: mine.reason || "Questions picked from your starting-point check.", count: mine.itemIds.length }, ...lessonSets] : lessonSets;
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

async function openStart() {
  const state = repo.practiceSet(START);
  if (!state) {
    clear(stage);
    stage.append(h("div", { class: "state panel stack" }, h("h2", {}, "No personal problems yet"),
      h("p", { class: "muted" }, "A short check finds the best place to start and picks problems for you."),
      h("a", { class: "btn btn--primary", href: "/check" }, "Start the check")));
    return;
  }
  loading("Getting your problems ready…");
  setInfo = { id: START, title: "My problems" };
  try {
    items = (await api(`/api/practice/items?ids=${state.itemIds.join(",")}&think=${(state.think ?? []).join(",")}`)).items;
  } catch {
    return failed(openStart);
  }
  renderQuestion();
}

async function openSet(id) {
  if (id === START) return openStart();
  loading("Choosing your questions…");
  let state = repo.practiceSet(id);
  try {
    const { sets } = await api("/api/practice/sets");
    setInfo = sets.find((s) => s.id === id);
    if (!setInfo) return showSets();
    if (state && !state.done && state.itemIds?.length) {
      // Resume: the same questions, in the same order.
      items = (await api(`/api/practice/items?ids=${state.itemIds.join(",")}&think=${(state.think ?? []).join(",")}`)).items;
    } else {
      const plan = await choosePlan(id);
      items = plan.items;
      repo.data.practice.sets[id] = { sessionId: newId(), index: 0, done: false, itemIds: items.map((i) => i.id), reason: plan.reason, strategy: plan.strategy, bridges: plan.bridges ?? [], think: plan.think ?? [] };
      repo.save();
      state = repo.practiceSet(id);
    }
  } catch {
    return failed(() => openSet(id));
  }
  renderQuestion();
}

// The questions depend on how this lesson is going. If the server cannot be reached the fixed
// set is used, so practice never stops.
async function choosePlan(id) {
  try {
    return await api("/api/practice/plan", { group: id, ...repo.progressPayload() });
  } catch {
    const fallback = await api(`/api/practice/items?group=${encodeURIComponent(id)}`);
    return { items: fallback.items.slice(0, 8), reason: "", strategy: "fixed" };
  }
}

mountTutor(document.getElementById("tutor-root"), {
  topic: () => api(`/api/tutor/topic?lesson_id=${encodeURIComponent(wanted ?? "")}`).then((r) => r.topic),
  getContext: () => ({
    screen: "practice",
    current_n: null,
    recent_attempts: repo.recentAttempts(5),
    learner: learnerSummary(wanted),
    // Questions already met, and the ones coming up in this set: a harder question is always new.
    seen_item_ids: [...repo.seenItemIds(), ...items.map((i) => i.id)],
    ...(current ? current.tutorState() : { item_id: null, hints_used: 0, item_state: "open" }),
  }),
  onBack: () => current?.focus(),
  // "Give me a harder question": it opens under the tutor's reply and the current question stays.
  onChallenge: (item, holder) => mountItem(holder, item, {
    source: "practice",
    getSessionId: () => (setInfo ? saved().sessionId : "challenge"),
    onAttempt: (attempt) => repo.addAttempt(attempt),
    onResolved: () => refreshLearner(),
  }),
});
wireTutorToggle();
loadMastery().catch(() => {});
if (wanted) openSet(wanted); else showSets();
