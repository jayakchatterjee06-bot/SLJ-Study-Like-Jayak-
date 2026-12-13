// Home: a step-by-step picker like Brilliant's welcome flow. Pick a card, then press Continue.
// Subject, then chapter, then grade level.
import { api } from "./api.js";
import { chapterIcon } from "./chapter-icons.js";
import { currentSession } from "./account-backup.js";
import { clearChoice, getChoice, setChoice } from "./choice.js";
import { banner, clear, h, s } from "./ui.js";

const root = document.getElementById("home-root");
const STEPS = ["subject", "chapter", "level"];
const COPY = {
  subject: ["What do you want to learn?", currentSession()
    ? "Pick a subject. Your progress is saved to your demo account, with a copy on this device."
    : "Pick a subject. Your progress stays on this device."],
  chapter: ["Which chapter?", "Grey chapters are still being written."],
  level: ["What level would you like?", "You choose this before every chapter, and can change it next time."],
};
let catalog = null;
const picked = { subject: null, chapter: null, grade: null };

const stepFromHash = () => {
  const step = location.hash.replace("#", "");
  return STEPS.includes(step) ? step : "subject";
};

function go(step) {
  if (location.hash.replace("#", "") !== step) history.pushState(null, "", step === "subject" ? "/" : `#${step}`);
  render();
}

// ---- pictures ----------------------------------------------------------------------------------
function mascot() {
  const svg = s("svg", { viewBox: "0 0 76 76", class: "mascot", "aria-hidden": "true", focusable: "false" },
    s("rect", { x: 4, y: 4, width: 68, height: 68, rx: 28, fill: "var(--diagram-geometry-fill)" }),
    s("rect", { x: 4, y: 4, width: 68, height: 68, rx: 28, fill: "none", stroke: "var(--diagram-geometry-outline)", "stroke-width": 2 }));
  for (const [x, y] of [[23, 23], [41, 23], [23, 41], [41, 41]]) svg.append(s("rect", { x, y, width: 13, height: 13, rx: 3, fill: "var(--surface)" }));
  return svg;
}

function subjectArt(id) {
  if (id === "maths") return mathsArt();
  const svg = s("svg", { viewBox: "0 0 80 80", width: 88, height: 88, "aria-hidden": "true", focusable: "false" });
  const line = { fill: "none", stroke: "var(--text-muted)", "stroke-width": 3, "stroke-linecap": "round", "stroke-linejoin": "round" };
  if (id === "physics") {
    svg.append(s("ellipse", { cx: 40, cy: 40, rx: 32, ry: 13, ...line }), s("ellipse", { cx: 40, cy: 40, rx: 32, ry: 13, transform: "rotate(60 40 40)", ...line }),
      s("ellipse", { cx: 40, cy: 40, rx: 32, ry: 13, transform: "rotate(-60 40 40)", ...line }), s("circle", { cx: 40, cy: 40, r: 6, fill: "var(--diagram-number-fill)" }));
  } else if (id === "chemistry") {
    svg.append(s("path", { d: "M32 10h16M35 10v20L16 62a6 6 0 0 0 5 9h38a6 6 0 0 0 5-9L45 30V10", ...line }),
      s("path", { d: "M25 52h30l7 11a3 3 0 0 1-2 5H20a3 3 0 0 1-2-5z", fill: "var(--diagram-geometry-fill)" }), s("circle", { cx: 38, cy: 42, r: 3, fill: "var(--diagram-algebra-fill)" }), s("circle", { cx: 46, cy: 36, r: 2, fill: "var(--diagram-algebra-fill)" }));
  } else {
    svg.append(s("path", { d: "M40 70V36", ...line }), s("path", { d: "M40 44C24 44 14 34 14 18c16 0 26 10 26 26z", fill: "var(--diagram-geometry-fill)", stroke: "var(--text-muted)", "stroke-width": 2 }),
      s("path", { d: "M40 52c14 0 26-8 26-24-14 0-26 8-26 24z", fill: "var(--diagram-data-fill)", stroke: "var(--text-muted)", "stroke-width": 2 }));
  }
  return svg;
}

function mathsArt() {
  const svg = s("svg", { viewBox: "0 0 80 80", width: 88, height: 88, "aria-hidden": "true", focusable: "false" });
  const fills = ["var(--diagram-number-outline)", "var(--diagram-number-fill)", "var(--diagram-algebra-fill)", "var(--diagram-geometry-fill)"];
  const tris = ["40,40 40,6 74,40", "40,40 74,40 40,74", "40,40 40,74 6,40", "40,40 6,40 40,6"];
  tris.forEach((points, i) => svg.append(s("polygon", { points, fill: fills[i], stroke: "var(--surface)", "stroke-width": 2, "stroke-linejoin": "round" })));
  return svg;
}

function tilesArt(n, lit) {
  const size = 90 / n;
  const svg = s("svg", { viewBox: "0 0 90 90", width: 96, height: 96, class: "mini-tiles", "aria-hidden": "true", focusable: "false" });
  for (let r = 0; r < n; r += 1) {
    for (let c = 0; c < n; c += 1) {
      const cls = r === n - 1 || c === n - 1 ? (lit ? "t-hi" : "t-on") : "t-on";
      svg.append(s("rect", { x: c * size + 1, y: r * size + 1, width: size - 2, height: size - 2, rx: 2, class: cls }));
    }
  }
  return svg;
}

// ---- cards -------------------------------------------------------------------------------------
function card({ key, art, title, text, pill, soon, kind, selected, onPick }) {
  const button = h("button", {
    type: "button", class: `wcard wcard--${kind}${soon ? " wcard--soon" : ""}`, "data-key": key,
    "aria-pressed": String(selected), ...(soon ? { "aria-disabled": "true" } : {}),
  },
    h("span", { class: "wcard__art" }, art),
    h("span", { class: "wcard__title" }, title),
    text ? h("span", { class: "wcard__text" }, text) : null,
    pill);
  button.addEventListener("click", () => { if (!soon) onPick(); });
  return button;
}

function pill(text, ready) {
  return h("span", { class: `wcard__pill${ready ? " wcard__pill--ready" : ""}` }, text);
}

function subjectCards() {
  return catalog.subjects.map((subject) => card({
    key: subject.id, kind: "subject", art: subjectArt(subject.id), title: subject.title, text: subject.summary,
    pill: subject.ready ? pill(`${catalog.chapters.length} chapters`, true) : pill("Coming soon", false), soon: !subject.ready, selected: picked.subject === subject.id,
    onPick: () => { picked.subject = subject.id; sync(); },
  }));
}

function chapterGroups() {
  return catalog.categories.map((category) => {
    const chapters = catalog.chapters.filter((c) => c.category === category.id);
    return h("section", { class: "wizard__group", "aria-labelledby": `cat-${category.id}` },
      h("h2", { id: `cat-${category.id}` }, category.title),
      h("div", { class: "wizard__cards" }, chapters.map((chapter) => {
        const ready = Object.values(chapter.levels).includes("ready");
        const tags = chapter.kind === "extra" ? ["Extra topic"] : chapter.books.map((b) => `Class ${b}`);
        return card({
          key: chapter.id, kind: "chapter", art: chapterIcon(chapter.icon, chapter.category), title: chapter.title, text: chapter.summary,
          pill: [h("span", { class: "tags" }, tags.map((t) => h("span", { class: "tag" }, t))), ready ? pill("Ready", true) : pill("Coming soon", false)],
          soon: !ready, selected: picked.chapter === chapter.id,
          onPick: () => { picked.chapter = chapter.id; picked.grade = null; sync(); },
        });
      })));
  });
}

function levelCards() {
  const chapter = catalog.chapters.find((c) => c.id === picked.chapter);
  const text = { "7": "I want gentler explanations and easier questions.", "8": "I'm ready for deeper ideas, shortcuts and harder questions." };
  return catalog.grades.map((grade) => {
    const ready = chapter.levels[grade.id] === "ready";
    return card({
      key: grade.id, kind: "level", art: tilesArt(grade.id === "7" ? 3 : 5, grade.id === "8"), title: grade.title, text: `${text[grade.id]}`,
      pill: ready ? pill("Ready", true) : pill("Coming soon", false), soon: !ready, selected: picked.grade === grade.id,
      onPick: () => { picked.grade = grade.id; sync(); },
    });
  });
}

// ---- the page ----------------------------------------------------------------------------------
function canContinue(step) {
  if (step === "subject") return Boolean(picked.subject);
  if (step === "chapter") return Boolean(picked.chapter);
  return Boolean(picked.grade);
}

function sync() {
  const step = stepFromHash();
  root.querySelectorAll(".wcard").forEach((el) => el.setAttribute("aria-pressed", String(
    el.dataset.key === (step === "subject" ? picked.subject : step === "chapter" ? picked.chapter : picked.grade))));
  const next = root.querySelector(".continue");
  next.disabled = !canContinue(step);
}

function advance() {
  const step = stepFromHash();
  if (!canContinue(step)) return;
  if (step === "subject") return go("chapter");
  if (step === "chapter") return go("level");
  const subject = catalog.subjects.find((x) => x.id === picked.subject);
  const chapter = catalog.chapters.find((x) => x.id === picked.chapter);
  setChoice({ subject: subject.id, subjectTitle: subject.title, chapter: chapter.id, chapterTitle: chapter.title, grade: picked.grade });
  location.href = "/learn";
}

function resumeCard() {
  const saved = getChoice();
  if (!saved) return null;
  return h("section", { class: "resume-card", "aria-labelledby": "resume-title" },
    h("p", { class: "eyebrow" }, "Pick up where you left off"),
    h("h2", { id: "resume-title" }, saved.chapterTitle),
    h("p", { class: "muted" }, `${saved.subjectTitle ?? "Maths"} · Grade ${saved.grade}`),
    h("div", { class: "row" },
      h("a", { class: "btn btn--primary", href: "/learn" }, "Continue"),
      h("a", { class: "btn", href: "/practice" }, "Practise"),
      h("a", { class: "btn", href: "/progress" }, "My progress"),
      h("button", { type: "button", class: "btn btn--quiet", onclick: () => { clearChoice(); render(); } }, "Choose something else")));
}

function render() {
  const step = stepFromHash();
  const index = STEPS.indexOf(step);
  clear(root);
  if (!catalog) return;
  const [title, hint] = COPY[step];
  const bar = h("div", { class: "wizard__bar" },
    h("button", { type: "button", class: `wizard__back${index === 0 ? " wizard__back--off" : ""}`, "aria-label": "Back", tabindex: index === 0 ? "-1" : null, "aria-hidden": index === 0 ? "true" : null, onclick: () => history.back() }, "←"),
    h("div", { class: "wizard__bars", role: "progressbar", "aria-label": `Step ${index + 1} of 3`, "aria-valuemin": 1, "aria-valuemax": 3, "aria-valuenow": index + 1 },
      STEPS.map((_, i) => h("span", { class: "wizard__seg" }, h("span", { style: `width: ${i < index ? 100 : i === index ? 28 : 0}%` })))));
  const head = h("div", { class: "wizard__head" }, mascot(), h("div", {}, h("h1", { id: "step-title", tabindex: "-1" }, title), h("p", {}, hint)));
  const body = h("div", { class: "wizard__body" },
    step === "subject" ? [resumeCard(), h("div", { class: "wizard__cards" }, subjectCards())]
      : step === "chapter" ? chapterGroups()
        : h("div", { class: "wizard__cards" }, levelCards()));
  const foot = h("div", { class: "wizard__foot" }, h("button", { type: "button", class: "continue", onclick: advance }, "Continue"));
  root.append(h("div", { class: "wizard" }, bar, head, body, foot));
  sync();
  document.getElementById("step-title")?.focus({ preventScroll: true });
}

async function load() {
  clear(root);
  root.append(h("div", { class: "state panel", role: "status" }, h("h2", {}, "Loading"), h("p", { class: "muted" }, "Getting the chapters ready…")));
  try {
    catalog = await api("/api/catalog");
  } catch {
    clear(root);
    root.append(banner("retry", "The chapters did not load.", "Nothing you did is lost.", h("button", { type: "button", class: "btn", onclick: load }, "Try again")));
    return;
  }
  // A refresh part-way through has forgotten the picks, so start from the top.
  if (stepFromHash() !== "subject") history.replaceState(null, "", "/");
  render();
}

window.addEventListener("popstate", render);
load();
