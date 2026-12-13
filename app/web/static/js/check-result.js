// "Here's your starting point": what is ready, what to revise first, where you stand in this chapter
// and where to start. No scores, percentages or ranks.
import { currentSession } from "./account-backup.js";
import { repo } from "./repository.js";
import { banner, clear, h } from "./ui.js";

const root = document.getElementById("result-root");
const session = currentSession();
const SKILL = { ready: ["✓", "Ready"], needs_practice: ["•", "Needs a little practice"], not_yet: ["○", "Not yet"] };
const LESSON = { familiar: ["✓", "Looks familiar"], new: ["•", "New for you"] };

function tag([mark, label]) {
  return h("span", { class: "status-tag" }, h("span", { "aria-hidden": "true" }, `${mark} `), label);
}

function listOf(entries, labels) {
  return h("ul", { class: "result__list" }, entries.map((e) => h("li", {}, h("span", {}, e.title), " ", tag(labels[e.status]))));
}

function render(result) {
  clear(root);
  const ready = result.skills.filter((s) => s.status === "ready");
  const lessonHref = result.start.href;
  const problems = h("a", { class: `btn ${result.primary === "lesson" ? "" : "btn--primary"}`, id: "start-problems", href: "/practice?set=my-start" }, "Start my problems");
  const lesson = h("a", { class: `btn ${result.primary === "lesson" ? "btn--primary" : ""}`, id: "go-lesson", href: lessonHref }, "Go to the recommended lesson");
  root.append(h("div", { class: "stack" },
    h("h1", {}, "Here's your starting point"),
    h("p", { class: "result__message" }, result.message),
    ready.length ? h("section", { class: "card stack", "aria-labelledby": "ready-title" }, h("h2", { id: "ready-title" }, "Ready to build on"), listOf(ready, SKILL)) : null,
    result.revise_first.length
      ? h("section", { class: "card stack", "aria-labelledby": "revise-title" }, h("h2", { id: "revise-title" }, "Revise first"),
          listOf(result.skills.filter((s) => s.status !== "ready"), SKILL))
      : null,
    h("section", { class: "card stack", "aria-labelledby": "stand-title" }, h("h2", { id: "stand-title" }, "Where you stand in this chapter"), listOf(result.lessons, LESSON)),
    h("section", { class: "plan-note", "aria-labelledby": "start-title" },
      h("p", { class: "eyebrow", id: "start-title" }, "Start here"), h("p", { class: "result__start" }, result.start.title), h("p", {}, result.start.reason)),
    h("div", { class: "row" }, result.primary === "lesson" ? [lesson, problems] : [problems, lesson], h("a", { class: "btn btn--quiet", href: "/" }, "Back to home"))));
  root.querySelector(".btn--primary")?.focus();
}

async function start() {
  if (!session) { location.replace("/login"); return; }
  clear(root);
  root.append(h("div", { class: "state panel", role: "status" }, h("h2", {}, "Loading"), h("p", { class: "muted" }, "Getting your starting point…")));
  let result = repo.data.startingPoint ?? null;
  try {
    const response = await fetch("/api/me");
    if (response.status === 401) return;
    if (response.ok) {
      const me = await response.json();
      // The server's copy is the saved one. A device that never took the check learns it here.
      if (me.last_assessment && (!result || me.last_assessment.created_at >= result.created_at)) result = me.last_assessment;
    }
  } catch {
    // Offline: show what this device has.
  }
  if (!result) {
    clear(root);
    root.append(h("div", { class: "state panel stack" }, h("h2", {}, "No check yet"),
      h("p", { class: "muted" }, "A short check of 9 to 12 questions finds the best place to start."),
      h("a", { class: "btn btn--primary", href: "/check?again=1" }, "Start the check")));
    return;
  }
  repo.useStartingPoint(result); // makes sure "My problems" exists on this device
  render(result);
}

start();
