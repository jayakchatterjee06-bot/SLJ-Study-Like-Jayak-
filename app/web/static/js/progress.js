// Progress screen: the learning curve and a short report built from it. Nothing else.
import { api } from "./api.js";
import { repo } from "./repository.js";
import { banner, clear, h, s } from "./ui.js";

const root = document.getElementById("progress-root");
const SET_NAMES = { squares: "Squares", "square-roots": "Square roots", "prime-factors": "Prime factors", "pairing-roots": "Roots by pairing", "perfect-square-fix": "Making a perfect square", warmup: "Warm-up", patterns: "Patterns", roots: "Roots" };
const fmt = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short" });

function chart(points) {
  const W = 900;
  const H = 320;
  const L = 64;
  const R = 90;
  const T = 24;
  const B = 64;
  const x = (i) => (points.length === 1 ? (L + W - R) / 2 : L + (i * (W - L - R)) / (points.length - 1));
  const y = (value) => T + (1 - value) * (H - T - B);
  const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-labelledby": "curve-title curve-desc" },
    s("title", { id: "curve-title" }, "Learning curve for square numbers"),
    s("desc", { id: "curve-desc" }, points.map((p, i) => `Session ${i + 1}: ${Math.round(p.accuracy * 100)} percent right on the first try.`).join(" ")));
  [0, 0.5, 1].forEach((tick) => {
    svg.append(s("line", { class: "chart-axis", x1: L, x2: W - R, y1: y(tick), y2: y(tick) }),
      s("text", { class: "chart-label", x: L - 8, y: y(tick) + 4, "text-anchor": "end" }, `${tick * 100}%`));
  });
  if (points.length > 1) {
    svg.append(s("polyline", { class: "chart-line", points: points.map((p, i) => `${x(i)},${y(p.accuracy)}`).join(" ") }));
  }
  points.forEach((p, i) => {
    svg.append(s("circle", { class: "chart-point", cx: x(i), cy: y(p.accuracy), r: 7 }),
      s("text", { class: "chart-label", x: x(i), y: H - 36, "text-anchor": "middle" }, fmt.format(new Date(p.date))),
      s("text", { class: "chart-label", x: x(i), y: H - 14, "text-anchor": "middle" }, p.topic));
  });
  return svg;
}

function table(points) {
  return h("table", { class: "data-table" },
    h("thead", {}, h("tr", {}, ["Session", "Date", "Set", "Right first try", "Hints used"].map((t) => h("th", { scope: "col" }, t)))),
    h("tbody", {}, points.map((p, i) => h("tr", {},
      h("td", {}, String(i + 1)), h("td", {}, fmt.format(new Date(p.date))), h("td", {}, SET_NAMES[p.group] ?? ""),
      h("td", {}, `${p.first_try_correct} of ${p.items} (${Math.round(p.accuracy * 100)}%)`), h("td", {}, String(p.hints))))));
}

function list(title, lines) {
  return lines.length ? h("div", {}, h("h3", {}, title), h("ul", {}, lines.map((l) => h("li", {}, l)))) : null;
}

function resetControl() {
  const dialog = h("dialog", { class: "modal", "aria-labelledby": "reset-title" },
    h("h2", { id: "reset-title" }, "Clear saved progress?"),
    h("p", {}, "This removes your lesson position, answers and learning curve from this device. It cannot be undone."),
    h("form", { method: "dialog", class: "row" },
      h("button", { class: "btn", value: "cancel" }, "Keep my progress"),
      h("button", { class: "btn btn--primary", value: "clear" }, "Clear it")));
  dialog.addEventListener("close", () => {
    if (dialog.returnValue === "clear") { repo.reset(); load(); }
  });
  return h("div", {}, dialog,
    h("button", { type: "button", class: "btn btn--quiet", onclick: () => dialog.showModal() }, "Clear saved progress on this device"));
}

async function load() {
  clear(root);
  root.append(h("div", { class: "state panel", role: "status" }, h("h2", {}, "Loading"), h("p", { class: "muted" }, "Drawing your curve…")));
  try {
    const attempts = repo.data.attempts.filter((a) => a.source === "practice").map(({ time_ms, response, approach, ...rest }) => rest);
    const { points, report } = await api("/api/report", { attempts });
    clear(root);
    root.append(h("div", { class: "stack" },
      repo.persistent ? null : banner("info", "Progress will not be kept.", "This browser is blocking storage, so progress is only kept until you close the page."),
      points.length
        ? h("figure", { class: "chart-frame" }, chart(points),
            h("figcaption", {}, "Answers right on the first try in each practice set."),
            h("details", {}, h("summary", {}, "View as a table"), table(points)))
        : h("div", { class: "state panel" }, h("h2", {}, "Your curve will appear after practice"),
            h("p", { class: "muted" }, "Finish a practice set of at least four questions and your first point appears here."),
            h("a", { class: "btn btn--primary", href: "/practice" }, "Start practising")),
      h("section", { class: "card stack", "aria-labelledby": "report-title" },
        h("h2", { id: "report-title" }, report.headline),
        list("What improved", report.improved), list("Flat or dropping", report.flat_or_dropping), list("Next steps", report.next_steps)),
      resetControl()));
  } catch {
    clear(root);
    root.append(banner("retry", "Your progress did not load.", "It is still saved on this device.",
      h("button", { type: "button", class: "btn", onclick: load }, "Try again")));
  }
}

load();
