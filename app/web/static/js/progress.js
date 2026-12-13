// Progress screen: the learning curve and a short report built from it. Nothing else.
import { currentSession } from "./account-backup.js";
import { api } from "./api.js";
import { repo } from "./repository.js";
import { banner, clear, h, s } from "./ui.js";

const root = document.getElementById("progress-root");
const STATE_WORD = { new: "not started", exploring: "getting started", developing: "building", proficient: "strong", retained: "has stuck" };
const fmt = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short" });

// One chart for the subject. Each lesson's sessions are joined by their own line, so sessions
// on different lessons are never drawn as one trend. Lesson names sit under the sessions they
// cover and are shortened to fit, so labels cannot overlap.
function chart(points) {
  const W = 900;
  const H = 340;
  const L = 64;
  const R = 40;
  const T = 24;
  const B = 84;
  const n = points.length;
  const step = n > 1 ? (W - L - R) / (n - 1) : W - L - R;
  const x = (i) => (n === 1 ? (L + W - R) / 2 : L + i * step);
  const y = (value) => T + (1 - value) * (H - T - B);
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-labelledby": "curve-title curve-desc" },
    s("title", { id: "curve-title" }, "Learning curve: mastery after each practice session"),
    s("desc", { id: "curve-desc" }, points.map((p, i) => `Session ${i + 1}, ${p.topic}: ${Math.round(p.mastery * 100)} percent mastery.`).join(" ")));
  [0, 0.5, 1].forEach((tick) => {
    svg.append(s("line", { class: "chart-axis", x1: L, x2: W - R, y1: y(tick), y2: y(tick) }),
      s("text", { class: "chart-label", x: L - 8, y: y(tick) + 4, "text-anchor": "end" }, `${tick * 100}%`));
  });
  const byLesson = new Map();
  points.forEach((p, i) => { if (!byLesson.has(p.group)) byLesson.set(p.group, []); byLesson.get(p.group).push(i); });
  for (const indexes of byLesson.values()) {
    if (indexes.length > 1) svg.append(s("polyline", { class: "chart-line", points: indexes.map((i) => `${x(i)},${y(points[i].mastery)}`).join(" ") }));
  }
  const every = Math.max(1, Math.ceil(28 / Math.max(step, 1)));
  points.forEach((p, i) => {
    const dot = s("circle", { class: "chart-point", cx: x(i), cy: y(p.mastery), r: 7 }, s("title", {}, `Session ${i + 1}: ${p.topic}, ${p.first_try_correct} of ${p.items}`));
    svg.append(dot);
    if (i % every === 0) svg.append(s("text", { class: "chart-label chart-label--tick", x: x(i), y: H - B + 22, "text-anchor": "middle" }, String(i + 1)));
  });
  // Lesson names under each run of consecutive sessions on the same lesson.
  let start = 0;
  for (let i = 1; i <= n; i += 1) {
    if (i < n && points[i].group === points[start].group) continue;
    const from = n === 1 ? L : Math.max(L - 20, x(start) - step / 2);
    const to = n === 1 ? W - R : Math.min(W - R + 20, x(i - 1) + step / 2);
    const room = Math.floor((to - from - 12) / 7.5);
    const name = points[start].topic;
    const label = name.length <= room ? name : room >= 5 ? `${name.slice(0, room - 1).trimEnd()}…` : "";
    svg.append(s("line", { class: "chart-axis chart-run", x1: from + 6, x2: to - 6, y1: H - B + 34, y2: H - B + 34 }));
    if (label) svg.append(s("text", { class: "chart-label chart-label--run", x: (from + to) / 2, y: H - B + 52, "text-anchor": "middle" }, label, s("title", {}, name)));
    start = i;
  }
  svg.append(s("text", { class: "chart-label", x: (L + W - R) / 2, y: H - 8, "text-anchor": "middle" }, "Practice sessions, oldest to newest"));
  return svg;
}

function table(points) {
  return h("table", { class: "data-table" },
    h("thead", {}, h("tr", {}, ["Session", "Date", "Lesson", "Mastery", "Right first try", "Hints used"].map((t) => h("th", { scope: "col" }, t)))),
    h("tbody", {}, points.map((p, i) => h("tr", {},
      h("td", {}, String(i + 1)), h("td", {}, fmt.format(new Date(p.date))), h("td", {}, p.topic),
      h("td", {}, `${Math.round(p.mastery * 100)}% (${STATE_WORD[p.state] ?? p.state})`),
      h("td", {}, `${p.first_try_correct} of ${p.items} (${Math.round((p.first_try_correct / p.items) * 100)}%)`), h("td", {}, String(p.hints))))));
}

function list(title, lines) {
  return lines.length ? h("div", {}, h("h3", {}, title), h("ul", {}, lines.map((l) => h("li", {}, l)))) : null;
}

function resetControl() {
  const dialog = h("dialog", { class: "modal", "aria-labelledby": "reset-title" },
    h("h2", { id: "reset-title" }, "Clear saved progress?"),
    h("p", {}, currentSession()
      ? "This removes your lesson position, answers and learning curve from this device and from your demo account. It cannot be undone."
      : "This removes your lesson position, answers and learning curve from this device. It cannot be undone."),
    h("form", { method: "dialog", class: "row" },
      h("button", { class: "btn", value: "cancel" }, "Keep my progress"),
      h("button", { class: "btn btn--primary", value: "clear" }, "Clear it")));
  dialog.addEventListener("close", () => {
    if (dialog.returnValue === "clear") { repo.reset(); load(); }
  });
  return h("div", {}, dialog,
    h("button", { type: "button", class: "btn btn--quiet", onclick: () => dialog.showModal() }, currentSession() ? "Clear my saved progress" : "Clear saved progress on this device"));
}

const SKILL_WORD = { ready: "Ready", needs_practice: "Needs a little practice", not_yet: "Not yet" };
const LESSON_WORD = { familiar: "Looks familiar", new: "New for you" };

// What the starting-point check found, with a way to take it again. Only for a signed-in learner
// who has taken it.
function startingPoint(result) {
  return h("section", { class: "card stack", "aria-labelledby": "start-card-title" },
    h("h2", { id: "start-card-title" }, "Starting point"),
    h("p", { class: "small muted" }, `Checked on ${fmt.format(new Date(result.created_at))}. Start here: ${result.start.title}.`),
    h("ul", { class: "result__list" },
      result.skills.map((s) => h("li", {}, s.title, h("span", { class: "status-tag" }, SKILL_WORD[s.status] ?? s.status))),
      result.lessons.map((l) => h("li", {}, l.title, h("span", { class: "status-tag" }, LESSON_WORD[l.status] ?? l.status)))),
    h("div", { class: "row" },
      h("a", { class: "btn", href: "/check/result" }, "See my starting point"),
      h("a", { class: "btn btn--quiet", href: "/check?again=1" }, "Check my starting point again")));
}

async function load() {
  clear(root);
  root.append(h("div", { class: "state panel", role: "status" }, h("h2", {}, "Loading"), h("p", { class: "muted" }, "Drawing your curve…")));
  try {
    const attempts = repo.data.attempts.filter((a) => ["practice", "flawed", "spot"].includes(a.source)).map(({ response, ...rest }) => rest);
    const start = repo.data.startingPoint ?? null;
    const starting_point = start ? { start_lesson: start.start.lesson_id, skills: Object.fromEntries(start.skills.map((s) => [s.id, s.status])) } : undefined;
    const { points, report, catches, insights } = await api("/api/report", { attempts, starting_point });
    clear(root);
    root.append(h("div", { class: "stack" },
      repo.persistent ? null : banner("info", "Progress will not be kept.", "This browser is blocking storage, so progress is only kept until you close the page."),
      points.length
        ? h("figure", { class: "chart-frame" }, chart(points),
            h("figcaption", {}, "Mastery of each lesson after each practice session, built from accuracy, hints and repeated mix-ups. Lines join sessions on the same lesson."),
            h("details", {}, h("summary", {}, "View as a table"), table(points)))
        : h("div", { class: "state panel" }, h("h2", {}, "Your curve will appear after practice"),
            h("p", { class: "muted" }, "Finish a practice set of at least four questions and your first point appears here."),
            h("a", { class: "btn btn--primary", href: "/practice" }, "Start practising")),
      h("section", { class: "card stack", "aria-labelledby": "report-title" },
        h("h2", { id: "report-title" }, report.headline),
        report.started ? h("p", {}, report.started) : null,
        list("What improved", report.improved), list("Flat or dropping", report.flat_or_dropping), list("Next steps", report.next_steps)),
      start ? startingPoint(start) : null,
      insights && (insights.recall.lines.length || insights.reasoning.lines.length)
        ? h("section", { class: "card stack", "aria-labelledby": "insights-title" },
            h("h2", { id: "insights-title" }, "Recall and reasoning"),
            insights.recall.lines.length ? list("Remembering values", insights.recall.lines) : null,
            insights.reasoning.lines.length ? list("Thinking before answering", insights.reasoning.lines) : null)
        : null,
      catches && catches.met
        ? h("section", { class: "card stack", "aria-labelledby": "catches-title" },
            h("h2", { id: "catches-title" }, "Hidden catches"),
            h("p", {}, `You have met ${catches.met} question${catches.met === 1 ? "" : "s"} with a hidden catch and spotted ${catches.spotted} of them before answering.`),
            h("p", { class: "small muted" }, "Falling for a catch is normal and does not lower your curve. Spotting one shows careful thinking."))
        : null,
      resetControl()));
  } catch {
    clear(root);
    root.append(banner("retry", "Your progress did not load.", currentSession() ? "It is still saved in your demo account and on this device." : "It is still saved on this device.",
      h("button", { type: "button", class: "btn", onclick: load }, "Try again")));
  }
}

load();
