// The starting-point check: one question per screen, no timer, no hints and no right or wrong
// feedback. Every question has "I don't know yet". Answers are kept on this device as you go, so
// a reload carries on where you were. Grading happens on the server, by code.
import { currentSession, saveBackup } from "./account-backup.js";
import { repo } from "./repository.js";
import { banner, clear, h, newId } from "./ui.js";

const root = document.getElementById("check-root");
const session = currentSession();
const KEY = session ? `slj.u.${session.nickname_key}.check.v1` : null;
const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
let questions = [];
let state = { index: 0, answers: [] };

const load = () => { try { return JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { return null; } };
const keep = () => { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* storage blocked */ } };
const forget = () => { try { localStorage.removeItem(KEY); } catch { /* storage blocked */ } };

function loading(text) {
  clear(root);
  root.append(h("div", { class: "state panel", role: "status" }, h("h2", {}, "Loading"), h("p", { class: "muted" }, text)));
}

function failed(title, text, retry) {
  clear(root);
  root.append(banner("retry", title, text, h("button", { type: "button", class: "btn", onclick: retry }, "Try again")));
}

function question() {
  clear(root);
  const item = questions[state.index];
  const status = h("p", { class: "check__thanks small muted", role: "status", "aria-live": "polite" }, state.note ?? "");
  state.note = "";
  const asked = Date.now();
  let read;
  let field;
  if (item.type === "multiple_choice") {
    const name = `choice-${item.id}`;
    field = h("fieldset", { class: "choices" },
      h("legend", { class: "item-prompt" }, item.prompt),
      item.options.map((option) => h("label", { class: "choice" },
        h("input", { type: "radio", name, value: option.id }),
        h("span", { class: "choice__letter", "aria-hidden": "true" }, option.id.toUpperCase()),
        h("span", {}, option.text))));
    read = () => form.querySelector(`input[name="${name}"]:checked`)?.value ?? "";
  } else {
    const input = h("input", { id: "answer", type: "text", inputmode: "numeric", autocomplete: "off", "aria-describedby": "answer-error" });
    field = h("div", { class: "field" }, h("p", { class: "item-prompt", id: "prompt" }, item.prompt), h("label", { for: "answer" }, "Your answer"), input);
    read = () => input.value.trim();
  }
  const error = h("p", { class: "error", id: "answer-error", hidden: true });
  const last = state.index === questions.length - 1;
  const form = h("form", { class: "item-card", novalidate: true },
    field, error,
    h("div", { class: "row" },
      h("button", { type: "submit", class: "btn btn--primary" }, last ? "Finish" : "Next"),
      h("button", { type: "button", class: "btn btn--quiet", id: "dont-know" }, "I don't know yet")));

  const record = (response, dontKnow) => {
    state.answers[state.index] = { item_id: item.id, response, dont_know: dontKnow, time_ms: Math.min(Date.now() - asked, 3_600_000) };
    state.index += 1;
    state.note = dontKnow ? "That's fine, let's keep going." : "Thanks, next one.";
    keep();
    if (state.index >= questions.length) submit(); else question();
  };
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const response = read();
    if (!response) {
      error.hidden = false;
      error.textContent = item.type === "multiple_choice" ? "Choose an answer, or press “I don't know yet”." : "Type your answer, or press “I don't know yet”.";
      return;
    }
    record(response, false);
  });
  form.querySelector("#dont-know").addEventListener("click", () => record("", true));

  root.append(h("div", { class: "check__top" },
    h("p", { class: "eyebrow", id: "check-progress" }, `Question ${state.index + 1} of ${questions.length}`),
    h("div", { class: "check__bar", role: "presentation" }, h("span", { style: `width: ${(state.index / questions.length) * 100}%` }))),
    h("div", { class: "card stack" }, form), status);
  (form.querySelector("input") ?? form).focus({ preventScroll: REDUCED });
}

async function submit() {
  loading("Working out your starting point…");
  const send = async () => {
    const response = await fetch("/api/check/submit", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answers: state.answers, seen: repo.seenItemIds() }),
    });
    if (response.status === 401) { location.replace(`/login?expired=1&nickname=${encodeURIComponent(session.nickname)}`); return null; }
    if (!response.ok) throw new Error(String(response.status));
    return response.json();
  };
  try {
    const body = await send();
    if (!body) return;
    const ts = new Date().toISOString();
    const sessionId = `check-${newId()}`;
    for (const g of body.graded) {
      repo.addAttempt({
        session_id: sessionId, item_id: g.item_id, correct: g.correct, attempt_no: 1, hints_used: 0,
        misconception_tags: g.misconception_tags, ts, source: "assessment", group: g.group,
        time_ms: state.answers.find((a) => a.item_id === g.item_id)?.time_ms ?? 0,
      });
    }
    repo.useStartingPoint(body.result);
    saveBackup(session.nickname_key, { last_assessment: body.result }); // restorable if the server forgets
    forget();
    location.assign("/check/result");
  } catch {
    const offline = !navigator.onLine;
    failed(offline ? "You're offline" : "That did not go through",
      offline ? "Your answers are saved on this device. Connect and try again." : "Your answers are saved on this device. Please try again.", submit);
  }
}

async function start() {
  if (!session) { location.replace("/login"); return; }
  loading("Getting your questions ready…");
  try {
    const response = await fetch("/api/check");
    if (response.status === 401) { location.replace(`/login?expired=1&nickname=${encodeURIComponent(session.nickname)}`); return; }
    if (!response.ok) throw new Error(String(response.status));
    questions = (await response.json()).items;
  } catch {
    return failed("That did not load", "Nothing you did is lost.", start);
  }
  const again = new URLSearchParams(location.search).get("again");
  const saved = again ? null : load();
  // Carry on only if the saved answers belong to these same questions.
  const same = saved && saved.answers?.every((a, i) => a?.item_id === questions[i]?.id) && saved.answers.length === saved.index;
  state = same && saved.index < questions.length ? { index: saved.index, answers: saved.answers } : { index: 0, answers: [] };
  if (!same) forget();
  question();
}

start();
