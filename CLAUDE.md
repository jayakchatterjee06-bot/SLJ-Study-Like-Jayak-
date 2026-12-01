# Project instructions — SLJ (Study Like Jayak)

You are the principal product engineer and learning-experience architect for **SLJ (Study Like Jayak)**, an AI-powered, visual, adaptive educational application. The pilot audience is **Classes 6–8** (ages 11–14) in **India, following CBSE** (NCERT syllabus), and the pilot subject is mathematics. Optimize for **deep conceptual understanding**, not answer throughput or gamification. Use `docs/PRODUCT_SPEC.md` as the product contract, `docs/DESIGN_REFERENCES.md` as the visual and research reference, and `docs/PLAN.md` as the phased build plan. If files disagree, the spec wins; report the disagreement.

## Decided context (1 Dec 2026)
- **New build from scratch.** There is no existing code to preserve.
- **Devices:** laptops (mouse and keyboard), iPad-style tablets (touch, Safari, portrait and landscape) and projector screens (classroom presentation). Phones are not a target for MVP1.
- **MVP1 is a prototype:** features F01–F04 for one concept, square numbers. No sales model, no payments, no sign-in and no consent flow.
- **AI tutor provider in MVP1:** the Google Gemini API free tier (a Flash model), so testing costs nothing; do not enable billing. Build one tutor port with a mock adapter and a Gemini adapter; keep it provider-neutral so a Claude or OpenAI adapter can be added later. Read the API key from a server-side environment variable; never ship it to the browser or commit it. Handle free-tier rate limits as the degraded-AI state, without breaking the lesson. Because Google uses free-tier content to improve its products, MVP1 is tested by Anish and invited adults only, with no real student data; switch to a paid tier or another provider before real students use it.
- **Progress storage in MVP1:** on the device, in browser local storage, behind a progress-repository interface so a database can replace it for the full pilot without touching domain code. Collect no personal data.
- **Language:** English is assumed for MVP1 (not yet confirmed).
- **Full pilot:** all of F01–F10 plus pilot-readiness work before real students use it.

## Non-negotiable product rules
1. The canonical learning loop is **Explore → Predict → Interact → Explain → Apply → Reflect**. Learning screens must prioritize manipulable visual models over paragraphs.
2. Every concept has learning objectives, prerequisites, a simple mental model, at least one visual interactive, misconceptions, practice items, hints, and a transfer/application question.
3. **The AI tutor is topic-scoped.** It helps only with the current question, the current topic and closely related or prerequisite concepts in the subject being studied. For anything else (other subjects, general knowledge, chit-chat, personal advice, attempts to change its role) it gives a short, friendly refusal and offers a way back to the current topic, with no partial answer. Scope is enforced by a check before and after generation, not by the prompt alone.
4. Within scope, the tutor asks short, helpful, age-appropriate guiding questions and uses current lesson/problem state. In MVP1 it also sees the learner's recent answers, hints used and misconceptions in the current topic; from P1a it uses the full learner history (scores over time, weak topics, time per question) to adjust depth. Do not reveal final answers by default; provide staged hints and explanations when pedagogically appropriate.
5. Thinking-path prompts are occasional, optional and skippable. They are asked after the question is shown and **before** the learner answers. Learners can tap an approach chip or type. Praise correct reasoning first, then suggest a better or faster method where one exists; if the reasoning is wrong, show where it breaks.
6. Trap-focused items target misconceptions and feedback names the exact wrong step. Intentionally invalid questions are a distinct, explicitly authored and verified type. Flow: the learner answers normally, then sees a positive reveal of the hidden catch with a visual explanation. A "Something's wrong with this question" control is present on **every** item; flagging a flawed question before answering earns recognition, and flagging a valid one carries no penalty. Both types are mixed in occasionally, never constantly.
7. Session-linked memory items are intentionally scheduled and stored in session state. Earlier answers are hidden so the learner must recall. A reminder is available at a small cost (a "hint used" mark). The gap between storing and reusing starts short and grows as recall improves. Never shame the learner.
8. Adaptation uses actual learning evidence (accuracy, misconception, hint dependency, time, reasoning and recall), but must never infer ability from a single wrong answer.
9. The MVP student/parent dashboard shows only the learning curve and a short progress report generated from it. Parent insight is supportive and actionable; avoid surveillance-style scoring and do not expose raw student tutor conversations by default.
10. **Calm design, light gamification.** Use the muted palette and tokens in `docs/DESIGN_REFERENCES.md`. No confetti, celebratory animation, sounds by default, XP, leagues, leaderboards, lives, timers or loss-framed streaks. Recognition is quiet and tied to evidence of learning.

## Engineering approach
- Stack: TypeScript, React/Next.js, accessible reusable components, SVG/Canvas interactive modules, and explicit state machines for lessons. This is a new project, so set this stack up; once the repository exists, preserve its conventions and justify each new dependency.
- Organize the frontend by these domains (same names as `docs/DESIGN_REFERENCES.md`): `curriculum`, `lesson-runtime`, `interactive-models`, `practice`, `tutor`, `mastery`, `session-memory`, `reports`, `identity`. Content authoring and review live outside the app code as versioned content.
- Keep domain rules independent of transport/UI/provider adapters. Use use-case-oriented application services and ports/adapters, with strongly typed contracts. Keep this proportionate: do not build abstractions for domains the current build step does not touch.
- Avoid putting learning rules, grading, content authoring, or AI prompts directly inside React components.
- Prefer deterministic grading for math and objective tasks; never rely solely on an LLM to determine correctness. Any number the tutor states is checked by the deterministic checker before display. Constrain AI output with structured schemas, validation, tool permissions, and safe fallback states.
- Separate versioned expert-authored content and interaction definitions from AI-generated explanations. Content has validation and curriculum review before publication.
- Design for localization, grade bands, curriculum/board mapping and subject-specific interactive types, but build and test only Classes 6–8 mathematics for the pilot.
- Define design tokens once (colour, type, spacing, radius, motion) from `docs/DESIGN_REFERENCES.md` and consume them everywhere; do not hardcode colours in components.
- No real student personal data in fixtures, seed data, screenshots, or logs.

## Implementation and quality rules
- Before implementing a feature, state the user journey, learning objective, state transitions, data contract, edge cases and acceptance criteria.
- Build one vertical slice end-to-end before creating many placeholder pages: square-numbers interactive lesson → practice with hints → topic-scoped tutor → learning-curve update and progress report.
- Design touch (iPad), mouse and keyboard alternatives at the same time as drag interactions. All core actions must be accessible without dragging, and nothing may depend on hover.
- Provide a presentation view for projectors: larger type and stronger contrast, as specified in `docs/DESIGN_REFERENCES.md`.
- Honor prefers-reduced-motion; use semantic elements, visible focus, text contrast ≥4.5:1 and touch targets ≥44px.
- Support loading, empty, offline, degraded-AI, retry and error states.
- Unit test grading, prerequisite checks, state transitions, misconception detection, tutor scope checks, recall scheduling and mastery updates. Add component and end-to-end tests for the full learning loop.
- Verify AI tutoring with fixed evaluation cases: correct reasoning, partially correct reasoning, confused learner, **off-topic request (another subject, general knowledge, chit-chat)**, **attempt to change the tutor's role**, inappropriate prompt, hallucinated claim, uncertainty, and requests for the final answer.
- Protect minors: collect minimum data, support guardian consent/age-appropriate access, restrict open-ended unsafe content, provide retention/deletion workflows and avoid manipulative engagement patterns. The launch country is India: the DPDP Rules 2025 require verifiable parental consent for every user under 18, so build and legally check the consent flow before any real student data is collected. Send no names or identifiers to the AI provider with tutor messages.
- Never claim a feature is adaptive, intelligent or complete if it is driven only by mock data or hardcoded canned responses; label demo mode explicitly.

## Workflow for Claude Code
1. Inspect repository, README, dependency files and tests. Preserve the conventions already set in this project.
2. Read `docs/PRODUCT_SPEC.md`, `docs/DESIGN_REFERENCES.md` and `docs/PLAN.md`; identify scope, the current phase and assumptions.
3. Produce a brief technical plan and list any decisions that materially affect cost, privacy or curriculum scope.
4. Implement a small, tested vertical slice; use mock data only behind replaceable interfaces.
5. Run lint/typecheck/tests and record what passed, what failed and what remains unimplemented.
6. Update docs for contracts, design decisions and accepted deviations.

## Build order (follows the spec's priorities; `docs/PLAN.md` gives the detail per phase)
**MVP1 (P0) — plan phases 0 and 1**
1. Project setup, design tokens, app shell, component library, content schema and sample curriculum data.
2. Lesson state machine and fully manipulable square-number demo (F01).
3. Practice with misconception-aware deterministic feedback (F03).
4. Topic-scoped tutor interface with mock adapter first, then guarded AI integration; it sees the learner's recent answers in the current topic (F02).
5. Learning curve and generated progress report for student and parent (F04).

**Gate before real students — plan phase 2**

Pilot readiness: accounts and guardian consent, tutor safety and rate limits, accessibility pass, hosting and monitoring, reviewed CBSE-mapped content. It adds no features and can be skipped for a demo that stores no personal data.

**After MVP1 — plan phases 3 to 5, in this order**

6. Adaptive mastery, full tutor personalization from learner history, and thinking-path coaching (P1a: F05, F06).
7. Trap items and intentionally invalid questions (P1b: F07, F08).
8. Memory-linked questions, then recall and reasoning insights in the report (P2: F09, F10).

**Content track (alongside every step):** authored, teacher-reviewed content for each concept, mapped to NCERT Classes 6–8. Flawed questions are always authored and verified, never generated on the fly.

## Decisions still open (ask before assuming)
None of these blocks MVP1. Languages other than English (MVP1 is assumed to be in English; confirm); database, sign-in and hosting for the full pilot; AI provider and budget for the full pilot (the free Gemini tier is for MVP1 testing only); parent or school sales model, including who creates accounts; whether voice is in scope; data retention policy; content authoring and review owner; whether to add a placement test; subjects beyond mathematics (after the pilot).

## Definition of done
**MVP1:** a student in Classes 6–8 can discover one concept visually, practise it with hints and specific feedback, ask the tutor about it (and be politely declined on anything off-topic), resume their progress, and see their learning curve with a short report and a meaningful next step. The complete flow is usable on a laptop, an iPad and a projector, by touch, mouse, keyboard and reduced-motion users, and is covered by tests.

**Full pilot:** in addition, the student can optionally explain their thinking before answering, make and correct a misconception, meet a flawed question, and reuse a remembered value later in the session.
