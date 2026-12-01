// The learning path: every lesson in order, with where you are and what comes next.
import { api } from "./api.js";
import { loadMastery } from "./learner.js";
import { repo } from "./repository.js";
import { banner, clear, h } from "./ui.js";

const root = document.getElementById("path-root");

const STATE_LABEL = { new: "Not started", exploring: "Getting started", developing: "Building", proficient: "Strong", retained: "Has stuck" };

function masteryBlock(m) {
  const rec = m.recommendation;
  return h("div", { class: "mastery" },
    h("p", {}, h("span", { class: `mastery-chip mastery-chip--${m.state}` }, STATE_LABEL[m.state]),
      m.questions ? h("span", { class: "small muted" }, ` ${m.questions} question${m.questions === 1 ? "" : "s"} so far`) : null),
    h("p", { class: "small" }, h("strong", {}, "Why: "), m.reasons[0] ?? ""),
    m.repeated.length ? h("p", { class: "small" }, h("strong", {}, "Mix-up to watch: "), m.repeated[0]) : null,
    h("p", { class: "small muted" }, h("strong", {}, "Suggestion: "), rec.reason));
}

function status(lessonId) {
  const data = repo.data.lessons[lessonId];
  if (!data || !data.state) return "new";
  return data.state.completed ? "done" : "started";
}

async function load() {
  clear(root);
  root.append(h("div", { class: "state panel", role: "status" }, h("h2", {}, "Loading"), h("p", { class: "muted" }, "Getting the path ready…")));
  let data;
  try {
    data = await api("/api/lessons");
  } catch {
    clear(root);
    root.append(banner("retry", "The path did not load.", "Nothing you did is lost.", h("button", { type: "button", class: "btn", onclick: load }, "Try again")));
    return;
  }
  let mastery = null;
  try { mastery = await loadMastery(); } catch { /* the path still works without the recommendations */ }
  clear(root);
  const info = Object.fromEntries((mastery?.lessons ?? []).map((m) => [m.lesson_id, m]));
  const titleOf = Object.fromEntries(data.lessons.map((l) => [l.id, l.title]));
  if (mastery) {
    const n = mastery.next;
    root.append(h("section", { class: "card next-card", "aria-labelledby": "next-title" },
      h("p", { class: "eyebrow" }, "Do this next"),
      h("h2", { id: "next-title" }, n.title),
      h("p", {}, n.reason),
      h("a", { class: "btn btn--primary", href: n.href }, n.action)));
  }
  root.append(h("ol", { class: "path" },
    data.lessons.map((lesson, i) => {
      const state = status(lesson.id);
      const label = { new: "Start", started: "Continue", done: "Review" }[state];
      return h("li", { class: `path-item path-item--${state}` },
        h("span", { class: "path-mark", "aria-hidden": "true" }, state === "done" ? "✓" : String(i + 1)),
        h("div", { class: "path-body stack" },
          h("h2", {}, lesson.title),
          h("p", { class: "muted" }, lesson.summary),
          lesson.prerequisites.length ? h("p", { class: "small muted" }, `Builds on: ${lesson.prerequisites.map((p) => titleOf[p]).join(", ")}`) : null,
          h("p", { class: "small muted" }, `About ${lesson.estimated_minutes} minutes`),
          info[lesson.id] ? masteryBlock(info[lesson.id]) : null,
          h("div", { class: "row" },
            h("a", { class: "btn btn--primary", href: `/lesson/${lesson.id}` }, label),
            h("a", { class: "btn", href: `/practice?set=${lesson.id}` }, "Practise"))));
    }),
    data.planned.map((p, i) => h("li", { class: "path-item path-item--planned" },
      h("span", { class: "path-mark", "aria-hidden": "true" }, String(data.lessons.length + i + 1)),
      h("div", { class: "path-body stack" },
        h("h2", {}, p.title), h("p", { class: "muted" }, p.summary),
        h("p", { class: "small muted" }, "Coming in a later update" + (p.questions_waiting ? `. ${p.questions_waiting} practice question${p.questions_waiting === 1 ? " is" : "s are"} waiting for this lesson, and stay hidden until it exists.` : ".")))))));
}

load();
