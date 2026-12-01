// Home: three boxes, one at a time, like Brilliant. Subject, then chapter, then grade level.
import { api } from "./api.js";
import { chapterIcon } from "./chapter-icons.js";
import { clearChoice, getChoice, setChoice } from "./choice.js";
import { banner, clear, h } from "./ui.js";

const root = document.getElementById("home-root");
const STEPS = [["subject", "Subject"], ["chapter", "Chapter"], ["level", "Level"]];
let catalog = null;
const picked = { subject: null, chapter: null };

function stepFromHash() {
  const step = location.hash.replace("#", "");
  return STEPS.some(([id]) => id === step) ? step : "subject";
}

function go(step) {
  if (location.hash.replace("#", "") !== step) history.pushState(null, "", step === "subject" ? "/" : `#${step}`);
  render();
}

function progress(step) {
  const index = STEPS.findIndex(([id]) => id === step);
  return h("ol", { class: "steps", "aria-label": "Your choices" },
    STEPS.map(([id, label], i) => h("li", { class: `steps__item${i < index ? " steps__item--done" : ""}`, ...(i === index ? { "aria-current": "step" } : {}) },
      h("span", { class: "steps__mark", "aria-hidden": "true" }, i < index ? "✓" : String(i + 1)), label)));
}

function heading(text, hint) {
  const title = h("h1", { tabindex: "-1", id: "step-title" }, text);
  return [title, hint ? h("p", { class: "muted" }, hint) : null];
}

function back(step) {
  return h("button", { type: "button", class: "btn btn--quiet", onclick: () => history.back() }, `← ${step}`);
}

// ---- 1. subject ------------------------------------------------------------------------------
function subjectStep() {
  const resume = getChoice();
  const cards = catalog.subjects.map((subject) => {
    const count = catalog.chapters.length;
    return h("button", {
      type: "button", class: "choice-card choice-card--big", disabled: !subject.ready,
      onclick: () => { picked.subject = subject.id; go("chapter"); },
    },
      h("span", { class: "choice-card__title" }, subject.title),
      h("span", { class: "choice-card__text" }, subject.summary),
      h("span", { class: "choice-card__meta" }, `${count} chapters · Grades 7 and 8`));
  });
  return [
    ...heading("What would you like to study?", "Pick a subject. Your progress is saved on this device only."),
    resume ? h("section", { class: "card resume", "aria-labelledby": "resume-title" },
      h("p", { class: "eyebrow" }, "Pick up where you left off"),
      h("h2", { id: "resume-title" }, resume.chapterTitle),
      h("p", { class: "muted" }, `${resume.subjectTitle ?? "Maths"} · Grade ${resume.grade}`),
      h("div", { class: "row" },
        h("a", { class: "btn btn--primary", href: "/learn" }, "Continue"),
        h("a", { class: "btn", href: "/practice" }, "Practise"),
        h("button", { type: "button", class: "btn btn--quiet", onclick: () => { clearChoice(); render(); } }, "Choose something else"))) : null,
    h("div", { class: "choice-grid" }, cards),
  ];
}

// ---- 2. chapter ------------------------------------------------------------------------------
function chapterCard(chapter) {
  const ready = Object.values(chapter.levels).includes("ready");
  const tags = chapter.kind === "extra" ? ["Extra topic"] : chapter.books.map((b) => `Class ${b}`);
  const attrs = ready
    ? { onclick: () => { picked.chapter = chapter.id; go("level"); } }
    : { "aria-disabled": "true", onclick: (e) => e.preventDefault() };
  return h("button", { type: "button", class: `choice-card${ready ? "" : " choice-card--soon"}`, "data-chapter": chapter.id, ...attrs },
    chapterIcon(chapter.icon, chapter.category),
    h("span", { class: "choice-card__title" }, chapter.title),
    h("span", { class: "choice-card__text" }, chapter.summary),
    h("span", { class: "choice-card__meta" },
      h("span", { class: "tags" }, tags.map((t) => h("span", { class: "tag" }, t))),
      ready ? h("span", { class: "status status--ready" }, "Ready") : h("span", { class: "status" }, "Coming soon")));
}

function chapterStep() {
  const groups = catalog.categories.map((category) => {
    const chapters = catalog.chapters.filter((c) => c.category === category.id);
    return h("section", { class: "group", "aria-labelledby": `cat-${category.id}` },
      h("h2", { id: `cat-${category.id}` }, category.title),
      h("div", { class: "choice-grid" }, chapters.map(chapterCard)));
  });
  const ready = catalog.chapters.filter((c) => Object.values(c.levels).includes("ready")).length;
  return [
    back("Subject"),
    ...heading("Which chapter?", `${catalog.chapters.length} chapters. ${ready} ${ready === 1 ? "is" : "are"} ready to open, and the rest are being written.`),
    ...groups,
  ];
}

// ---- 3. grade level --------------------------------------------------------------------------
function levelStep() {
  const chapter = catalog.chapters.find((c) => c.id === picked.chapter);
  if (!chapter) return [h("p", {}, "Pick a chapter first."), h("button", { type: "button", class: "btn", onclick: () => go("chapter") }, "Choose a chapter")];
  const cards = catalog.grades.map((grade) => {
    const ready = chapter.levels[grade.id] === "ready";
    const attrs = ready
      ? { onclick: () => {
          const subject = catalog.subjects.find((s) => s.id === (picked.subject ?? "maths"));
          setChoice({ subject: subject.id, subjectTitle: subject.title, chapter: chapter.id, chapterTitle: chapter.title, grade: grade.id });
          location.href = "/learn";
        } }
      : { "aria-disabled": "true", onclick: (e) => e.preventDefault() };
    return h("button", { type: "button", class: `choice-card choice-card--big${ready ? "" : " choice-card--soon"}`, "data-grade": grade.id, ...attrs },
      h("span", { class: "choice-card__title" }, grade.title),
      h("span", { class: "choice-card__text" }, grade.blurb),
      h("span", { class: "choice-card__meta" }, ready ? h("span", { class: "status status--ready" }, "Open this level") : h("span", { class: "status" }, "Coming soon")));
  });
  return [
    back("Chapter"),
    ...heading(chapter.title, "Which level should the lessons and questions be at?"),
    h("p", { class: "small muted" }, "You choose this before every chapter. A lower grade means simpler pictures and easier questions; a higher grade goes deeper."),
    h("div", { class: "choice-grid choice-grid--two" }, cards),
  ];
}

function render() {
  const step = stepFromHash();
  clear(root);
  if (!catalog) return;
  const body = { subject: subjectStep, chapter: chapterStep, level: levelStep }[step]();
  root.append(progress(step), h("div", { class: "stack" }, body));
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
  picked.subject = "maths";
  // A refresh on the level box has lost which chapter was picked, so start from the top.
  if (stepFromHash() === "level" && !picked.chapter) history.replaceState(null, "", "/");
  render();
}

window.addEventListener("popstate", render);
load();
