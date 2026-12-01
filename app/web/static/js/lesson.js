// Lesson screen: Explore, Predict, Interact, Explain, Apply, Reflect. Stage rules live on the
// server (state machine); this file only draws the current stage and reports evidence.
import { api } from "./api.js";
import { mountItem } from "./item-card.js";
import { createSquareModel } from "./squares.js";
import { mountTutor, wireTutorToggle } from "./tutor.js";
import { repo } from "./repository.js";
import { banner, clear, h } from "./ui.js";

const stepper = document.getElementById("stepper");
const panel = document.getElementById("stage-panel");
const lessonData = { current: null };
let lesson;
let body; // { state, can_advance, gate_hint }
let activeItem = null;

const model = createSquareModel(document.getElementById("model"), {
  value: 4,
  onChange: ({ touched, userChange }) => { if (userChange && touched) sendEvidence("model_touched"); },
});

async function transition(event) {
  body = await api("/api/lesson/transition", { state: body.state, event });
  repo.data.lesson.state = body.state;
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
  const order = lesson.stages.map((s) => s.id);
  const currentIndex = order.indexOf(body.state.stage);
  lesson.stages.forEach((stage, index) => {
    const done = body.state.completed || index < currentIndex;
    stepper.append(h("li", { "aria-current": index === currentIndex && !body.state.completed ? "step" : null },
      h("span", { class: "step-mark", "aria-hidden": "true" }, done ? "✓" : String(index + 1)),
      h("span", {}, stage.title),
      done ? h("span", { class: "visually-hidden" }, " (done)") : null));
  });
}

let navHolder;
function renderNav() {
  if (!navHolder) return;
  clear(navHolder);
  const isFirst = body.state.stage === "explore";
  const isLast = body.state.stage === "reflect";
  const next = h("button", { type: "button", class: "btn btn--primary", disabled: !body.can_advance, onclick: () => go("next") },
    isLast ? "Finish" : "Next step");
  navHolder.append(
    h("div", { class: "row nav-row" },
      h("button", { type: "button", class: "btn", disabled: isFirst, onclick: () => go("back") }, "Back"), next));
  if (!body.can_advance) navHolder.append(h("p", { class: "small muted", id: "gate-hint" }, body.gate_hint));
}

async function go(type) {
  try {
    await transition({ type });
    renderAll();
  } catch {
    panel.prepend(banner("info", "That did not work.", "Please try once more."));
  }
}

function stageInfo() {
  return lesson.stages.find((s) => s.id === body.state.stage);
}

function renderAll() {
  renderStepper();
  clear(panel);
  activeItem = null;
  model.setContrast(false);
  if (body.state.completed) return renderComplete();
  const info = stageInfo();
  const index = lesson.stages.indexOf(info) + 1;
  panel.append(
    h("p", { class: "eyebrow" }, `${String(index).padStart(2, "0")} / ${info.title.toUpperCase()}`),
    h("h2", {}, info.instruction),
    h("p", { class: "muted" }, info.detail));
  const draw = { explore, predict, interact, explain, apply, reflect }[info.id];
  draw();
  navHolder = h("div", { class: "stage-nav" });
  panel.append(navHolder);
  renderNav();
}

function attemptRecorder(attempt) {
  repo.addAttempt(attempt);
}

function explore() {
  // The instruction and detail text already explain the controls.
}

function predict() {
  const holder = h("div", { class: "stack" });
  panel.append(holder);
  activeItem = mountItem(holder, lesson.predict_item, {
    source: "lesson",
    explainOn: "first-attempt",
    getSessionId: () => "lesson",
    onAttempt: (attempt) => {
      attemptRecorder(attempt);
      model.setN(12);
      model.setShowChange(true);
      sendEvidence("prediction_submitted");
    },
  });
  holder.append(h("p", { class: "small muted" }, "After you answer, the grid shows 11² growing into 12². The highlighted tiles are the new ones."));
}

function interact() {
  model.setN(12);
  const button = h("button", { type: "button", class: "btn btn--primary", "aria-pressed": "false" }, "Compare 12² with 12 × 2");
  button.addEventListener("click", () => {
    model.setN(12);
    model.setContrast(true);
    button.setAttribute("aria-pressed", "true");
    sendEvidence("contrast_viewed");
  });
  panel.append(button);
  if (body.state.evidence.includes("contrast_viewed")) { model.setContrast(true); button.setAttribute("aria-pressed", "true"); }
}

function explain() {
  model.setN(12);
  model.setShowChange(true);
  const saved = repo.data.lesson.explanation ?? "";
  const area = h("textarea", { id: "own-words", rows: 3, maxlength: 400, value: saved });
  area.addEventListener("change", () => { repo.data.lesson.explanation = area.value; repo.save(); });
  panel.append(
    h("p", {}, lesson.mental_model),
    h("div", { class: "field" },
      h("label", { for: "own-words" }, "Say it in your own words (optional)"),
      area,
      h("span", { class: "helper" }, "Stays on this device. You can skip this.")));
}

function apply() {
  const holder = h("div", { class: "stack" });
  panel.append(holder);
  activeItem = mountItem(holder, lesson.apply_item, {
    source: "lesson",
    getSessionId: () => "lesson",
    onAttempt: attemptRecorder,
    onResolved: () => sendEvidence("apply_resolved"),
  });
}

function reflect() {
  const options = ["I could explain it to a friend", "I mostly get it", "I am still unsure"];
  const saved = repo.data.lesson.reflection;
  const group = h("fieldset", { class: "choices" }, h("legend", { class: "item-prompt" }, "How sure do you feel about square numbers?"),
    options.map((label) => h("label", { class: "choice" },
      h("input", { type: "radio", name: "reflect", value: label, checked: saved === label, onchange: () => { repo.data.lesson.reflection = label; repo.save(); } }),
      h("span", {}, label))));
  panel.append(group);
}

function renderComplete() {
  const feeling = repo.data.lesson.reflection;
  panel.append(
    h("p", { class: "eyebrow" }, "Lesson complete"),
    h("h2", {}, "You have built the idea of a square number."),
    h("p", {}, feeling === "I am still unsure"
      ? "That is fine. Practice with hints is a good next step, and you can come back to any stage."
      : "Next, practise it with a few questions. Hints are there if you want them."),
    h("div", { class: "row" },
      h("a", { class: "btn btn--primary", href: "/practice" }, "Go to practice"),
      h("button", { type: "button", class: "btn", onclick: () => go("restart") }, "Start the lesson again")));
}

async function init() {
  panel.append(h("div", { class: "state panel", role: "status" }, h("h2", {}, "Loading"), h("p", { class: "muted" }, "Getting the lesson ready…")));
  try {
    lesson = await api("/api/lesson");
    body = lesson.state;
    if (repo.data.lesson.state) body = await api("/api/lesson/transition", { state: repo.data.lesson.state, event: { type: "resume" } });
  } catch {
    clear(panel);
    panel.append(banner("retry", "The lesson did not load.", "Nothing you did is lost.",
      h("button", { type: "button", class: "btn", onclick: () => location.reload() }, "Try again")));
    return;
  }
  clear(panel);
  renderAll();
}

mountTutor(document.getElementById("tutor-root"), {
  topic: "Square numbers",
  getContext: () => ({
    screen: "lesson",
    stage: body?.state.stage ?? null,
    current_n: model.getN(),
    recent_attempts: repo.recentAttempts(5),
    ...(activeItem ? activeItem.tutorState() : { item_id: null, hints_used: 0, item_state: "open" }),
  }),
  onBack: () => activeItem?.focus(),
});
wireTutorToggle();
init();
