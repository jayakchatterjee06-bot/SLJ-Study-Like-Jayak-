// The "about you" chat: scripted, no AI, tap-first. The script (texts, buttons, keywords) comes from
// /api/chat/script. At the end the answers become the profile and "today's plan", and the learner
// goes to the starting-point check (or home).
import { currentSession, saveBackup } from "./account-backup.js";
import { setChoice } from "./choice.js";
import { banner, clear, h } from "./ui.js";

const root = document.getElementById("chat-root");
const session = currentSession();
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
const PAUSE = REDUCED ? 0 : 450;

const sleep = (ms) => (ms ? new Promise((resolve) => setTimeout(resolve, ms)) : Promise.resolve());
const fill = (text, values) => text.replace(/\{(\w+)\}/g, (_, key) => values[key] ?? "");

let script = null;
let log = null;
let controls = null;

function say(text) {
  const bubble = h("p", { class: "chat__msg chat__msg--slj" }, text);
  log.append(bubble);
  bubble.scrollIntoView({ block: "nearest", behavior: REDUCED ? "auto" : "smooth" });
}

function reply(text) {
  log.append(h("p", { class: "chat__msg chat__msg--you" }, text));
}

// Offer buttons (and, when asked, a typed answer). Resolves with { value, text, typed }.
function ask({ choices, typed = false, field = null, placeholder = "Or type…" }) {
  return new Promise((resolve) => {
    clear(controls);
    const done = (answer) => { clear(controls); resolve(answer); };
    const buttons = h("div", { class: "chat__choices", role: "group", "aria-label": "Quick replies" },
      choices.map((choice) => h("button", { type: "button", class: "btn", "data-value": choice.value, onclick: () => done({ value: choice.value, text: choice.label, typed: false }) }, choice.label)));
    controls.append(buttons);
    if (typed) {
      const input = h("input", { id: "chat-typed", type: "text", maxlength: 200, autocomplete: "off", placeholder, "aria-label": "Type your answer instead" });
      const form = h("form", { class: "chat__typed row" }, input, h("button", { type: "submit", class: "btn" }, "Send"));
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        const text = input.value.trim();
        if (!text) return;
        const lower = text.toLowerCase();
        const hit = choices.find((choice) => choice.keywords.some((word) => lower.includes(word)));
        done({ value: hit?.value ?? null, text, typed: true });
      });
      controls.append(form);
    }
    buttons.querySelector("button")?.focus();
  });
}

// A free text field, used when the learner wants to be called something else.
function askName(current) {
  return new Promise((resolve) => {
    clear(controls);
    const input = h("input", { id: "chat-name", type: "text", maxlength: 20, autocomplete: "off", "aria-label": "Your name", value: "" });
    const note = h("p", { class: "helper", role: "status" });
    const form = h("form", { class: "chat__typed row" }, input, h("button", { type: "submit", class: "btn btn--primary" }, "That's my name"));
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      const name = input.value.trim().split(/\s+/).join(" ");
      if (!/^[A-Za-z0-9 ]{2,20}$/.test(name)) {
        note.textContent = "Please use 2 to 20 letters or numbers.";
        return;
      }
      clear(controls);
      resolve(name);
    });
    controls.append(form, note);
    input.focus();
  });
}

const stepById = (id) => script.steps.find((step) => step.id === id);

async function turn(step, values, extra = {}) {
  await sleep(PAUSE);
  say(fill(step.text, values));
  await sleep(PAUSE / 2);
  return ask({ choices: step.choices, typed: !!step.typed, ...extra });
}

async function run(me, catalog) {
  const values = { name: me.profile?.display_name ?? session.nickname, chapter: "", goal: "", minutes: "", count: "", mins: "" };
  const plan = { goal: null, confidence: null, minutes: null, notes: [] };
  let grade = me.profile?.grade ?? null;
  let chapter = me.profile?.chapter ?? null;
  let skipToSummary = false;

  const remember = (step, answer) => {
    reply(answer.text);
    if (answer.typed && !answer.value) {
      plan.notes.push(answer.text);
      say(script.unmatched);
    } else if (answer.typed) plan.notes.push(answer.text);
  };

  if (me.last_plan) {
    const last = me.last_plan;
    const lesson = me.last_assessment?.start?.title ? `, starting with ${me.last_assessment.start.title}` : "";
    const step = { text: script.returning.text, choices: script.returning.choices };
    const answer = await turn(step, { ...values, goal: script.goal_phrases[last.goal] ?? last.goal, minutes: String(last.minutes), lesson });
    reply(answer.text);
    if (answer.value === "same") {
      Object.assign(plan, { goal: last.goal, confidence: last.confidence, minutes: last.minutes });
      skipToSummary = true;
    }
  }

  if (!skipToSummary) {
    if (!me.last_plan) {
      const nameStep = stepById("name");
      const answer = await turn(nameStep, values);
      reply(answer.text);
      if (answer.value === "other") {
        say("Sure. What should I call you?");
        values.name = await askName(values.name);
        reply(values.name);
      }
      const gradeStep = stepById("grade");
      const g = await turn(gradeStep, values);
      reply(g.text);
      grade = g.value ?? grade ?? "8";
    }
    grade = grade ?? "8";
    for (const id of ["goal"]) {
      const step = stepById(id);
      const answer = await turn(step, values);
      remember(step, answer);
      plan.goal = answer.value ?? "learn";
    }
    // The chapter: a statement when only one is ready, buttons when there are several.
    const ready = catalog.chapters.filter((c) => c.levels[grade] === "ready");
    const chosen = ready.find((c) => c.id === chapter) ?? ready[0];
    if (ready.length > 1) {
      const step = { text: "Which chapter shall we work on?", choices: ready.map((c) => ({ value: c.id, label: c.title, keywords: [] })) };
      const answer = await turn(step, values);
      reply(answer.text);
      chapter = answer.value;
    } else {
      chapter = chosen.id;
      values.chapter = chosen.title;
      const answer = await turn(stepById("chapter"), values);
      reply(answer.text);
    }
    for (const id of ["confidence", "minutes"]) {
      const step = stepById(id);
      const answer = await turn(step, values);
      remember(step, answer);
      if (id === "confidence") plan.confidence = answer.value ?? "little";
      else plan.minutes = Number(answer.value ?? 20);
    }
  }

  grade = grade ?? "8";
  const ready = catalog.chapters.filter((c) => c.levels[grade] === "ready");
  const picked = ready.find((c) => c.id === chapter) ?? ready[0];
  chapter = picked.id;
  const size = script.check_size[grade];
  const summary = stepById("summary");
  const answer = await turn(summary, {
    ...values, chapter: picked.title, goal: script.goal_phrases[plan.goal] ?? plan.goal,
    minutes: String(plan.minutes), count: String(size.count), mins: String(size.minutes),
  });
  reply(answer.text);
  return { displayName: values.name, grade, chapter: picked, plan, next: answer.value === "start" ? "/check" : "/" };
}

async function finish(result) {
  const notes = result.plan.notes.join(" · ").slice(0, 200);
  const profile = { display_name: result.displayName, grade: result.grade, chapter: result.chapter.id };
  const plan = { goal: result.plan.goal, confidence: result.plan.confidence, minutes: result.plan.minutes, notes };
  // The chapter and level are set first, so the server picks the right content on the next page.
  setChoice({ subject: "maths", subjectTitle: "Maths", chapter: result.chapter.id, chapterTitle: result.chapter.title, grade: result.grade });
  saveBackup(session.nickname_key, { profile, last_plan: { ...plan, created_at: new Date().toISOString() } });
  const send = (path, method, body) => fetch(path, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const [a, b] = await Promise.all([send("/api/me/profile", "PUT", profile), send("/api/me/plans", "POST", plan)]);
  if (!a.ok || !b.ok) throw new Error("save failed");
}

async function start() {
  if (!session) { location.replace("/login"); return; }
  clear(root);
  root.append(h("div", { class: "state panel", role: "status" }, h("h2", {}, "Loading"), h("p", { class: "muted" }, "Getting the chat ready…")));
  let me;
  let catalog;
  try {
    const [s, m, c] = await Promise.all([fetch("/api/chat/script"), fetch("/api/me"), fetch("/api/catalog")]);
    if (m.status === 401) return; // the page shell sends the learner back to the login page
    if (!s.ok || !m.ok || !c.ok) throw new Error("load failed");
    [script, me, catalog] = [await s.json(), await m.json(), await c.json()];
  } catch {
    clear(root);
    root.append(banner("retry", "That did not load", "Nothing you did is lost.", h("button", { type: "button", class: "btn", onclick: start }, "Try again")));
    return;
  }
  clear(root);
  log = h("div", { class: "chat__log", role: "log", "aria-live": "polite", "aria-label": "Chat with SLJ" });
  controls = h("div", { class: "chat__controls" });
  root.append(h("h1", { class: "chat__title" }, "Let's get to know you"), log, controls);
  const result = await run(me, catalog);
  const status = h("div", { role: "status" });
  controls.append(status);
  const attempt = async () => {
    clear(status);
    try {
      await finish(result);
      location.assign(result.next);
    } catch {
      status.append(banner("retry", "Couldn't save just now", "Your answers are kept on this device. Check your connection and try again.",
        h("button", { type: "button", class: "btn", onclick: attempt }, "Try again"),
        h("a", { class: "btn btn--quiet", href: result.next }, "Carry on anyway")));
    }
  };
  attempt();
}

start();
