# SLJ (Study Like Jayak) — phased build plan (v1.5, 1 Dec 2026)

> **30 Dec 2026:** this plan covers the build up to the onboarding work. What comes next is in `docs/MERGE_PLAN.md` (the merge with Quest Companion). One decision below has changed since: the AI provider is now Claude, OpenAI or Groq, and Gemini is removed.

Decided 1 Dec 2026: SLJ is a **new app built from scratch** (no existing code), the launch country is **India** and the curriculum board is **CBSE**. Target devices are **laptops, projector screens and tablets (iPad)**. This is a **prototype (MVP1)**: no sales model and no payments. The MVP1 tutor uses the **free tier of the Google Gemini API**, so testing costs nothing; the Claude or OpenAI API can replace it later. MVP1 saves progress **on the device** (browser local storage) with no sign-in. English is assumed for MVP1.

Planning document only. Source of truth: `PRODUCT_SPEC.md` (v2.4, wins on conflict), `CLAUDE.md` and `DESIGN_REFERENCES.md` (v2.1), all in this folder. This version of the plan was cross-checked against those versions; the conflicts found earlier are now resolved in the files themselves (see "Resolved conflicts" below). Feature IDs (F01 to F10) and priority tiers (P0, P1a, P1b, P2) come from the spec. Phase order follows the build order in `CLAUDE.md`. No time estimates are given: they depend on the open decisions below.

Rules that hold in every phase: Classes 6 to 8 mathematics only; the tutor answers only about the current question and topic; maths correctness is checked by code, never by the AI alone; calm muted palette, minimal celebration, light gamification (no points, XP, leagues, lives, timers or streak pressure); touch, keyboard and reduced-motion support in the same phase as each feature.

## Status (end of 1 Dec 2026)

| Phase | State |
| --- | --- |
| 0 Foundations | **Done.** Python 3.11, FastAPI, Jinja2, plain JavaScript with SVG; design tokens in one file; component reference at `/components`; content schema with validation; ruff, mypy, pytest, Playwright. |
| 1 MVP slice | **Done, and larger than first planned.** One chapter ("Squares, cubes and exponents") as 11 lessons, each with its own interactive picture and the loop Explore, Predict, Interact, Explain, Apply, Reflect; 69 practice questions in one set per lesson; an authored explanation after every answer; the optional "how are you thinking?" prompt on hard questions; a tutor with a scope check before and after, authored study notes, and checks on arithmetic and leaked answers; a learning curve and report per lesson. |
| 2 Pilot readiness | **Deferred** (decided 1 Dec 2026). No accounts, database, consent or hosting for MVP1. Needed before real students use the app. |
| 3 Adaptive and coaching | **Built (1 Dec 2026), awaiting your review.** F05: mastery states (new, exploring, developing, proficient, retained) from several signals in `app/features/mastery/rules.py`, never from one wrong answer; a reason for every recommendation; one "Do this next" step on the Learn page; adaptive practice sets (gentle start, rebuild with near questions, stretch with transfer questions) with a "Why these questions" note; the learning curve now plots mastery; the tutor adjusts its depth from the learner's state, hint use and repeated mix-ups. F06 adaptive half: the thinking-path choices count as evidence. Not yet checked: real iPad, projector and screen reader. |
| 4 Mistakes and traps | **Built (2 Dec 2026), awaiting your review.** F07: 10 trap questions (one per lesson) built around one tempting mix-up each, with feedback that names the exact wrong step and a note on the trap once solved. F08: 10 authored flawed questions, a "Something's wrong with this question" button on every question, a thought prompt before every flawed question, and a positive reveal with a picture. Spotting the catch earns a quiet mark; falling for it is never counted against the learner. Mixed in occasionally by the practice plan. Content needs your maths review. |
| 5 Memory and insights | **Built (2 Dec 2026), awaiting your review.** F09: 11 remember-and-reuse pairs (one per lesson). After a question is solved, a "Remember this answer" card shows the value; a few questions later a reuse question needs it, with the value hidden. "Remind me" shows it again for a small hint mark. The gap starts at 2 questions and grows to 5 as values are recalled without help, and shrinks one step after a miss. F10: the Progress page gains recall lines (how many values were remembered, the trend, the current gap) and reasoning lines (what the plans chosen before answering show), all supportive. The tutor will not state a remembered value. Content needs your maths review. |
| Fixes and spare questions (2 Dec 2026) | **Built.** Typed thoughts count as spotting a catch only when they state an objection next to what the catch is about. Reuse questions cannot be recalculated. The thought prompt has one wording and the same options (including "something looks odd") on every question that asks, and about a third of ordinary questions ask it. 110 hidden spare questions (10 per lesson), a second trap and a second memory pair per lesson, flawed questions shown once only. Still one flawed question per lesson: more are a content task. |
| New direction, step 1: home page (2 Dec 2026) | **Built.** Classes 7 and 8 only. Three boxes like Brilliant: subject (Maths), then one of 24 chapters (21 from the Class 7 and 8 books plus probability, quadratic equations and linear equations in two variables), then the grade level (7 or 8), asked before every chapter. The catalogue is `content/catalog.json`. Only squares, cubes and exponents at Grade 8 is open; every other chapter and level shows Coming soon. Step 2 is the multi-chapter content engine and writing the chapters. |
| New direction, step 2a: multi-chapter engine (2 Dec 2026) | **Built.** The home page choice is saved in a cookie (`slj_choice`, "chapter:grade") and every page and API call teaches that chapter at that level; progress is kept separately for each chapter and level (the first chapter at Grade 8 keeps the original storage key). The catalogue (`content/catalog.json`) names the content file for each ready level. First test: the Grade 7 level of squares, cubes and exponents (`content/cbse/class7/squares-cubes-exponents.json`): 4 lessons (squares, square roots, cubes, exponents) and 77 questions, with a new powers lab for the Class 7 exponents laws (no negative powers). Most of its squares, square-roots and cubes questions are the easier Grade 8 ones; the exponents lesson is new. |
| 4 Deliberate mistakes | Not started. |
| 5 Memory and insights | Not started. |

Decisions since v1.4: the stack is Python, not Next.js; MVP1 covers one whole chapter, not only square numbers; the subject, grade and chapter pickers come at the end of MVP1; other maths chapters and the four-subject structure come after this chapter is finished and reviewed; progress persists in the browser.

## At a glance

| Phase | Name | Features | Spec tier |
| --- | --- | --- | --- |
| 0 | Foundations | (enables all) | – |
| 1 | MVP vertical slice: square numbers | F01, F03, F02, F04 | P0 |
| 2 | Pilot readiness (gate before real students) | hardening of F01 to F04 | P0 (see note) |
| 3 | Adaptive learning and thinking-path coaching | F05, F06 | P1a |
| 4 | Learning through deliberate mistakes | F07, F08 | P1b |
| 5 | Memory and deeper insights | F09, F10 | P2 |
| C | Content track (runs alongside phases 1 to 5) | content for all features | – |

Phases 3, 4 and 5 must run in this order: the spec and the feedback PDF put adaptive coaching first, deliberate mistakes second and memory third.

---

## Phase 0 — Foundations

**Goal:** a working skeleton that every later feature plugs into, with the look and feel already right.

**What gets built**
- Development environment on Anish's computer in VS Code: Python 3.11 with a virtual environment, Git, a FastAPI project with server-rendered Jinja2 pages and plain JavaScript modules, recommended VS Code extensions (Python, Ruff), and a GitHub repository when Anish asks for one. (Changed from Node.js and Next.js at Anish's request.)
- New repository with `CLAUDE.md` at the root and `PRODUCT_SPEC.md`, `DESIGN_REFERENCES.md` and this plan in `docs/`.
- Design tokens from `DESIGN_REFERENCES.md` (colour, type, spacing, radius, motion) defined once; base component library (buttons, cards, inputs, feedback banners, hint panel, modal, chart wrapper) with focus states, 44px touch targets and reduced-motion handling.
- App shell: home, lesson screen, practice screen, dashboard screen, with loading, empty, error, offline and "AI unavailable" states.
- Content schema as versioned data outside the app code: Curriculum, Grade, Subject, Chapter, Concept, Lesson, InteractiveModel, AssessmentItem (spec "Content model"), plus validation that rejects incomplete content.
- Sample curriculum data for one Class 6 to 8 concept (square numbers), with no real student data.
- Code organised by the domains in `CLAUDE.md`: curriculum, lesson-runtime, interactive-models, practice, tutor, mastery, session-memory, reports, identity.
- Test, lint and type-check setup; CI if a GitHub repo is used.

**Depends on:** nothing still open. New build and target devices are decided.

**Device notes:** design for laptop (mouse and keyboard), iPad (touch, portrait and landscape, Safari) and projector (large text, layouts readable from the back of a room, a full-screen or presentation view for lessons). `DESIGN_REFERENCES.md` defines the presentation view (larger type, stronger colours) because pale colours wash out on a projector; test it in a lit classroom. Phones are not a target for MVP1.

**Done when:** the project opens and runs from VS Code, the app runs with the shell and tokens, sample content loads and passes validation, no colour is hardcoded in components, and lint, type-check and tests pass.

---

## Phase 1 — MVP vertical slice: square numbers (P0)

**Goal:** one concept, end to end, done properly. This is the spec's MVP: a student can discover square numbers visually, practise with hints, ask the tutor, and see their learning curve and report.

Built in this order (from `CLAUDE.md` build order steps 2 to 5):

**1a. Visual concept lesson (F01)**
- Lesson state machine for the loop Explore → Predict → Interact → Explain → Apply → Reflect.
- Fully manipulable square-number model: change n and watch n² build as a square of tiles; highlight the added row and column from 11² to 12². Buttons and keyboard controls as well as drag; meaningful alt text.

**1b. Practice with specific feedback (F03)**
- Deterministic answer checker for numeric and multiple-choice items.
- Misconception-aware feedback (e.g. 12² confused with 12×2, shown visually side by side), staged hints, try again, and a full worked explanation when needed.
- Every attempt recorded (answer, time, hints used, misconception tags).

**1c. Topic-scoped AI tutor (F02)**
- Tutor panel available on lesson and practice screens.
- Mock adapter first (clearly labelled demo mode), then the real AI behind the same interface.
- Scope check before and after every answer; short friendly refusal for anything off-topic, with a way back to the current question.
- Tutor knows the current step, diagram state, objective and the learner's recent answers, hints used and misconceptions in the current topic; guides with questions and does not give final answers by default. Full personalization from learner history comes in Phase 3.
- Any number the tutor states is checked by the deterministic checker before display.
- Fixed evaluation set: correct, partly correct and confused learner, off-topic (other subject, general knowledge, chit-chat), role-change attempt, inappropriate prompt, hallucinated claim, uncertainty, and "just tell me the answer".

**1d. Learning curve and progress report (F04)**
- One learning-curve chart per subject (accuracy over time in MVP1, topics marked on the timeline; mastery state replaces accuracy in Phase 3).
- Short generated report below it, based only on the curve: what improved, what is flat or dropping, one or two next steps. Plain language, no AI labels or scores.
- Same view for student and parent. Nothing else on the dashboard.
- Progress saved on the device (browser local storage, behind a replaceable interface) so the student can come back and resume on the same device. No sign-in.

**Depends on:** Phase 0. 1c needs a free Gemini API key from Google AI Studio before the real AI goes in (the mock lets work continue until then). No billing is set up. Free-tier limits are handled as the "AI unavailable" state, and MVP1 is tested without real student data because Google uses free-tier content to improve its products.

**Done when (spec MVP definition):** a Class 6 to 8 student can discover square numbers visually, practise with hints and specific feedback, ask the tutor about it and be politely declined on anything off-topic, resume their progress, and see their learning curve with a short report and a sensible next step. The whole flow works by touch, keyboard and with reduced motion, and is covered by unit, component and end-to-end tests. The tutor passes its evaluation set.

---

## Phase 2 — Pilot readiness (gate before real students) — DEFERRED for MVP1

> Deferred on 1 Dec 2026: MVP1 has no accounts, no database and no hosting, and is tested only by Anish and invited adults with no real student data. Everything below is still required before real students use SLJ.

**Goal:** make the MVP safe and solid enough to put in front of real Class 6 to 8 students and parents.

> Note: this phase is the "gate before real students" in the `CLAUDE.md` build order. The spec and `CLAUDE.md` both require consent, privacy, safety and accessibility before real children use the app, and those need their own work. It adds no new features.

**What gets built**
- Accounts: student and guardian sign-in, verifiable parental consent for all students (India's DPDP Rules 2025 require it for everyone under 18), minimal data collection, data retention and deletion. Legal check of the consent flow before launch.
- Tutor safety: rate limits, safety filters, clear "you are talking to an AI" disclosure, logging of off-topic attempts without unnecessary personal data. Tutor conversations are not shown to parents by default.
- Accessibility pass on the full flow (contrast ≥4.5:1, focus, screen reader labels, touch targets).
- Hosting, monitoring and error reporting.
- Enough authored content for a meaningful pilot (from the Content track), mapped to CBSE (NCERT textbook chapters) for Classes 6 to 8.
- Basic product metrics from the spec: lesson completion, misconception resolution, hint helpfulness, off-topic request rate. No screen-time or streak metrics.

**Prototype note:** MVP1 is a prototype, so this phase is only needed before real students' data is collected. A demo with no sign-in and no stored personal data can skip it.

**Depends on:** Phase 1 (India and CBSE are already decided). Still needs the sales model, which decides whether a school or a parent creates the account, plus the database, sign-in, hosting, data retention and budget decisions. On-device progress from MVP1 is replaced by accounts and a database here.

**Done when:** a guardian can create an account and give consent, a student can use the full MVP flow on the chosen devices, data can be exported or deleted on request, the tutor safety checks pass, and the pilot content set has passed review.

---

## Phase 3 — Adaptive learning and thinking-path coaching (P1a)

**Goal:** the app responds to how each student is actually learning, and helps them think about their approach.

**What gets built**
- **F05 Adaptive mastery and recommendations:** per-concept mastery states (new, exploring, developing, proficient, retained) built from evidence (accuracy, misconceptions, hint use, time), never from one wrong answer. Struggling learners get simpler steps, more visuals and near-neighbour items; proficient learners get harder items and transfer tasks. Every recommendation can be explained. Transparent, configurable rules, not a black-box model.
- **Full tutor personalisation:** beyond the current-topic context it has in MVP1, the tutor receives scores over time, weak topics, hints used and time per question, and adjusts depth.
- **F06 Thinking-path coaching:** occasional, optional, skippable prompt shown after the question appears and before the learner answers ("How are you thinking about this?"), with 2 to 4 approach chips or free typing. Tutor praises correct reasoning first, then suggests a better or faster method where one exists; if the reasoning is wrong it shows where it breaks.
- Learning curve now drawn from mastery state rather than raw accuracy.

**Depends on:** Phase 1 (attempt records, tutor). Content track must supply approach chips, near-neighbour items and transfer items per concept.

**Done when (spec acceptance):** a struggling learner is given simpler steps, more visuals and near-neighbour items, and a proficient learner gets harder and transfer items, with the reason visible. Before answering, a learner can pick or type an approach and get praise plus a better method, or a correction showing where the reasoning breaks. The prompt never blocks a learner who skips it. Tests cover mastery updates and coaching responses.

---

## Phase 4 — Learning through deliberate mistakes (P1b)

**Goal:** students learn from common mistakes and practise spotting questions that cannot be right.

**What gets built**
- **F07 Trap items:** questions built around specific misconceptions; feedback names the exact wrong step.
- **F08 Flawed questions:** explicitly authored and verified invalid items (e.g. triangle 3, 4, 10; a square with area −16 cm²). A "Something's wrong with this question" button on every item. Answering normally leads to a positive reveal ("Good try! This question had a hidden catch. Can you spot it?") and a visual explanation (e.g. segments that cannot close into a triangle). Flagging a flawed question before answering earns a quiet "spotted the catch" mark; flagging a valid one gets "This one is fine, take another look" with no penalty.
- Mixing rules so trap and flawed items appear occasionally, never constantly.

**Depends on:** Phase 3 (adaptive selection decides when to mix these in); Content track (every flawed item authored, verified and reviewed, never generated on the fly).

**Done when (spec acceptance):** trap-item feedback pinpoints the wrong step; a learner who answers a flawed question sees the positive reveal and visual explanation and is not marked as failing; flagging works on every item as described; the full-pilot path "meet a flawed question" works end to end and is tested.

---

## Phase 5 — Memory and deeper insights (P2)

**Goal:** build recall within a session and give parents richer, supportive insight.

**What gets built**
- **F09 Memory-linked questions:** "Remember this answer, you'll need it later" (e.g. 12² = 144), reused a few questions later (the 5, 12, 13 triangle). Earlier answers hidden so the learner must recall. A reminder is available at a small cost (a "hint used" mark). The gap between storing and reusing starts short and grows as recall improves. No shaming.
- **F10 Recall and reasoning insights:** the progress report gains recall trends and reasoning patterns with suggested support, in plain language. After the MVP, the dashboard can also add drill-downs and per-question history.

**Depends on:** Phases 3 and 4 (session state, mastery evidence, coaching data); Content track (memory-bridge pairs per concept).

**Done when (spec full-pilot definition):** in addition to the MVP, a student can explain their thinking before answering, make and correct a misconception, meet a flawed question, and reuse a remembered value later in the session; parents see recall and reasoning trends with suggested support. Recall scheduling is unit-tested.

---

## Content track (runs alongside phases 1 to 5)

The build order covers software for one concept. A real Class 6 to 8 pilot needs many concepts, each with objectives, prerequisites, a mental model, a visual interactive, misconceptions, practice items, hints and a transfer question (`CLAUDE.md` rule 2). That work is separate from app code and needs its own owner.

- Phase 1: square numbers only (the vertical slice).
- Phase 2: the pilot topic list for Classes 6 to 8, mapped to CBSE / NCERT chapters, with each concept reviewed by a maths teacher before publishing.
- Phase 3: approach chips, near-neighbour and transfer items per concept.
- Phase 4: trap items and verified flawed questions per concept.
- Phase 5: memory-bridge pairs per concept.

New interactive models (fractions, ratios, angles, algebra tiles and so on) are built in the app as each topic needs them.

---

## Resolved conflicts (as of spec v2.4)

1. **Tutor personalisation timing.** Resolved: the spec and `CLAUDE.md` now both say the MVP1 tutor sees the learner's recent answers in the current topic, and full personalisation from learner history ships with F05 in Phase 3.
2. **The spec's example included F06, F08 and F09.** Resolved: the spec now labels it a full-pilot walkthrough and marks which steps are the MVP1 slice.
3. **No pilot-readiness or content step in the build order.** Resolved: `CLAUDE.md` now lists the pilot-readiness gate (Phase 2 here) and the Content track.
4. **"Resume progress" in the MVP1 definition.** Resolved for MVP1: progress is saved on the device with no sign-in. A database and sign-in are still to be chosen for the full pilot.

## Still open

- **Placement test.** Not in the spec and listed there as an open decision. Not planned until you decide.

## Open decisions and which phase they affect

| Decision | Affects | Why |
| --- | --- | --- |
| ~~New build or extend an existing app~~ | Phase 0 | **Decided:** new build from scratch, set up in VS Code. |
| ~~Primary device~~ | Phase 0, 1 | **Decided:** laptops, projector screens and iPad-style tablets. Phones not targeted for MVP1. |
| ~~Where MVP1 saves progress~~ | Phase 1 | **Decided:** on the device, in browser local storage, no sign-in. |
| Database, sign-in and hosting for the full pilot | Phase 2 | Needed to run a pilot with real students across devices. |
| ~~AI provider for MVP1~~ | Phase 1c | **Decided:** Google Gemini API free tier, behind a swappable interface. A free key from Google AI Studio is needed when the real tutor goes in. |
| AI provider and budget for the full pilot | Phase 2, 3 | The free Gemini tier is for MVP1 testing only: it has usage limits and Google uses its content to improve products. Real students need a paid tier or another provider (Claude or OpenAI), billed per use. |
| ~~Country and curriculum board~~ | Phase 2, Content track | **Decided:** India, CBSE. DPDP Rules 2025 apply; topics follow NCERT Classes 6 to 8. |
| Languages other than English | Phase 2, Content track | English is assumed for MVP1 (confirm); the app is built to allow localisation. |
| Parent or school sales model | Phase 2 | Not decided; not needed for the MVP1 prototype. Decides who creates accounts and gives consent later. |
| Voice in scope | Phase 3 onwards if yes | Would add speech input for the tutor and thinking-path prompts. |
| Data retention policy | Phase 2 | Needed for consent and deletion workflows. |
| Content review owner | Content track | Every concept and flawed question needs teacher review before release. |
| Placement test | Phase 3 if yes | Would let students start at the right level; not in the spec today. |
| Subjects beyond mathematics | After the pilot | Each new subject needs its own content and interactive models. |
