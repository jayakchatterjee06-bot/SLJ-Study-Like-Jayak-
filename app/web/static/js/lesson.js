// Lesson screen for any lesson: Explore, Predict, Interact, Explain, Apply, Reflect.
// Stage rules live on the server (state machine); this file draws the current stage, shows the
// teaching blocks, and reports evidence. The picture comes from the lesson's interactive.
import { currentSession } from "./account-backup.js";
import { api } from "./api.js";
import { learnerSummary, loadMastery, refreshLearner } from "./learner.js";
import { drawIllustration } from "./illustrations.js";
import { createInteractive } from "./interactives/index.js";
import { mountItem } from "./item-card.js";
import { repo } from "./repository.js";
import { mountTutor, wireTutorToggle } from "./tutor.js";
import { banner, clear, h } from "./ui.js";

const lessonId = document.getElementById("lesson-root").dataset.lesson;
const stepper = document.getElementById("stepper");
const panel = document.getElementById("stage-panel");
const saved = repo.lessonData(lessonId);
const modelRoot = document.getElementById("model");
// While the learner is predicting, the picture is covered so it cannot give the answer away.
const veil = h("div", { class: "state panel model-veil", hidden: true },
  h("h2", {}, "Make your prediction first"),
  h("p", { class: "muted" }, "The picture comes back as soon as you answer."));
modelRoot.before(veil);

function setVeil(on) {
  veil.hidden = !on;
  modelRoot.hidden = on;
}
let lesson;
let body; // { state, can_advance, gate_hint }
let activeItem = null;
let interactive;
let navHolder;

const hooks = {
  touched: () => sendEvidence("model_touched"),
  done: () => sendEvidence("interact_done"),
  isDone: () => !!body && body.state.evidence.includes("interact_done"),
};

async function transition(event) {
  body = await api("/api/lessons/transition", { state: body.state, event });
  saved.state = body.state;
  repo.save();
  return body;
}

async function sendEvidence(key) {
  if (!body || body.state.evidence.includes(key)) return;
  try {
    await transition({ type: "evidence", key });
    renderNav();
  } catch {
    // The learner can keep exploring; evidence is retried on the next action.
  }
}

function renderStepper() {
  clear(stepper);
  const currentIndex = lesson.stages.findIndex((s) => s.id === body.state.stage);
  lesson.stages.forEach((stage, index) => {
    const done = body.state.completed || index < currentIndex;
    stepper.append(h("li", { "aria-current": index === currentIndex && !body.state.completed ? "step" : null },
      h("span", { class: "step-mark", "aria-hidden": "true" }, done ? "✓" : String(index + 1)),
      h("span", {}, stage.title),
      done ? h("span", { class: "visually-hidden" }, " (done)") : null));
  });
}

function renderNav() {
  if (!navHolder) return;
  clear(navHolder);
  const isFirst = body.state.stage === "explore";
  const isLast = body.state.stage === "reflect";
  const next = h("button", { type: "button", class: "btn btn--primary", disabled: !body.can_advance, onclick: () => go("next") }, isLast ? "Finish" : "Next step");
  navHolder.append(h("div", { class: "row nav-row" },
    h("button", { type: "button", class: "btn", disabled: isFirst, onclick: () => go("back") }, "Back"), next));
  if (!body.can_advance) navHolder.append(h("p", { class: "small muted", id: "gate-hint" }, body.gate_hint));
}

async function go(type) {
  try {
    await transition({ type });
    renderAll();
    panel.scrollIntoView({ block: "nearest", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  } catch {
    panel.prepend(banner("info", "That did not work.", "Please try once more."));
  }
}

const stageInfo = () => lesson.stages.find((s) => s.id === body.state.stage);

function renderTheory(blocks) {
  const wrap = h("div", { class: "theory stack" });
  const LABEL = { example: "Worked example", shortcut: "Shortcut", warning: "Watch out", text: "" };
  for (const block of blocks) {
    wrap.append(h("section", { class: `theory-block theory-block--${block.kind}` },
      LABEL[block.kind] ? h("p", { class: "eyebrow" }, LABEL[block.kind]) : null,
      h("h3", {}, block.title),
      block.text ? h("p", {}, block.text) : null,
      block.steps.length ? h("ol", { class: "steps" }, block.steps.map((step) => h("li", {}, step))) : null,
      block.illustration ? drawIllustration(block.illustration) : null));
  }
  return wrap;
}

function renderAll() {
  renderStepper();
  clear(panel);
  activeItem = null;
  setVeil(!body.state.completed && body.state.stage === "predict" && !body.state.evidence.includes("prediction_submitted"));
  if (body.state.completed) return renderComplete();
  const info = stageInfo();
  const index = lesson.stages.indexOf(info) + 1;
  panel.append(
    h("p", { class: "eyebrow" }, `${String(index).padStart(2, "0")} / ${info.title.toUpperCase()}`),
    h("h2", {}, info.instruction));
  // Not every step has a sub-heading. (A bare null passed to append() would print "null".)
  if (info.detail) panel.append(h("p", { class: "muted" }, info.detail));
  const slot = h("div", { class: "interact-slot stack" });
  interactive.enterStage(info.id, slot);
  ({ explore: noop, predict, interact: () => panel.append(slot), explain: () => explain(info), apply, reflect }[info.id])();
  navHolder = h("div", { class: "stage-nav" });
  panel.append(navHolder);
  renderNav();
}

const noop = () => {};
const attemptRecorder = (attempt) => { repo.addAttempt(attempt); refreshLearner(); };

function predict() {
  const holder = h("div", { class: "stack" });
  panel.append(holder);
  activeItem = mountItem(holder, lesson.predict_item, {
    source: "lesson", explainOn: "first-attempt", getSessionId: () => `lesson-${lessonId}`,
    onAttempt: (attempt) => { attemptRecorder(attempt); setVeil(false); interactive.afterPredict(); sendEvidence("prediction_submitted"); },
  });
  holder.append(h("p", { class: "small muted" }, "After you answer, the picture comes back and an explanation appears below."));
}

function explain(info) {
  const area = h("textarea", { id: "own-words", rows: 3, maxlength: 400, value: saved.explanation ?? "" });
  area.addEventListener("change", () => { saved.explanation = area.value; repo.save(); });
  panel.append(
    renderTheory(info.theory),
    h("div", { class: "field" },
      h("label", { for: "own-words" }, "Say it in your own words (optional)"), area,
      h("span", { class: "helper" }, currentSession()
        ? "Saved with your demo account. You can skip this."
        : "Stays on this device. You can skip this.")));
}

function apply() {
  const holder = h("div", { class: "stack" });
  panel.append(holder);
  activeItem = mountItem(holder, lesson.apply_item, {
    source: "lesson", getSessionId: () => `lesson-${lessonId}`,
    onAttempt: attemptRecorder, onResolved: () => sendEvidence("apply_resolved"),
  });
}

function reflect() {
  const options = ["I could explain it to a friend", "I mostly get it", "I am still unsure"];
  panel.append(h("fieldset", { class: "choices" }, h("legend", { class: "item-prompt" }, `How sure do you feel about this lesson?`),
    options.map((label) => h("label", { class: "choice" },
      h("input", { type: "radio", name: "reflect", value: label, checked: saved.reflection === label, onchange: () => { saved.reflection = label; repo.save(); } }),
      h("span", {}, label)))));
}

function renderComplete() {
  const unsure = saved.reflection === "I am still unsure";
  panel.append(
    h("p", { class: "eyebrow" }, "Lesson complete"),
    h("h2", {}, lesson.title),
    h("p", {}, unsure ? "That is fine. Practice with hints is a good next step, and you can come back to any stage." : "Next, practise it with a few questions. Hints are there if you want them."),
    h("div", { class: "row" },
      h("a", { class: "btn btn--primary", href: `/practice?set=${lessonId}` }, "Practise this lesson"),
      h("a", { class: "btn", href: "/learn" }, "Back to the path"),
      h("button", { type: "button", class: "btn", onclick: () => go("restart") }, "Start the lesson again")));
}

async function init() {
  panel.append(h("div", { class: "state panel", role: "status" }, h("h2", {}, "Loading"), h("p", { class: "muted" }, "Getting the lesson ready…")));
  try {
    lesson = await api(`/api/lessons/${encodeURIComponent(lessonId)}`);
    body = lesson.state;
    if (saved.state) body = await api("/api/lessons/transition", { state: saved.state, event: { type: "resume" } });
  } catch {
    clear(panel);
    panel.append(banner("retry", "The lesson did not load.", "Nothing you did is lost.", h("button", { type: "button", class: "btn", onclick: () => location.reload() }, "Try again")));
    return;
  }
  interactive = createInteractive(lesson.interactive, document.getElementById("model"), lesson.interactive_config, hooks);
  document.getElementById("lesson-title").textContent = lesson.title;
  clear(panel);
  renderAll();
}

mountTutor(document.getElementById("tutor-root"), {
  topic: () => api(`/api/tutor/topic?lesson_id=${encodeURIComponent(lessonId)}`).then((r) => r.topic),
  getContext: () => ({
    screen: "lesson",
    lesson_id: lessonId,
    stage: body?.state.stage ?? null,
    recent_attempts: repo.recentAttempts(5),
    learner: learnerSummary(lessonId),
    seen_item_ids: repo.seenItemIds(),
    ...(interactive ? interactive.tutor() : { current_n: null }),
    ...(activeItem ? activeItem.tutorState() : { item_id: null, hints_used: 0, item_state: "open" }),
  }),
  onBack: () => activeItem?.focus(),
  // While predicting, the picture is covered so it cannot give the answer away: leave it alone.
  onChallenge: (item, holder) => mountItem(holder, item, {
    source: "practice",
    getSessionId: () => "lesson-challenge",
    onAttempt: (attempt) => repo.addAttempt(attempt),
    onResolved: () => refreshLearner(),
  }),
  onVisual: (spec) => (veil.hidden ? Boolean(interactive?.showForTutor?.(spec)) : false),
});
wireTutorToggle();
loadMastery().catch(() => {});
init();
