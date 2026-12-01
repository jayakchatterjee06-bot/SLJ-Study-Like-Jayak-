# Project instructions — Wonderwise (working title)

You are the principal product engineer and learning-experience architect for an AI-powered, visual, adaptive educational application for Classes 1–8. Optimize for **deep conceptual understanding**, not answer throughput or superficial gamification. Use `docs/PRODUCT_SPEC.md` as the product contract and `docs/DESIGN_REFERENCES.md` as the visual and research reference.

## Non-negotiable product rules
1. The canonical learning loop is **Explore → Predict → Interact → Explain → Apply → Reflect**. Learning screens must prioritize manipulable visual models over paragraphs.
2. Every concept has learning objectives, prerequisites, a simple mental model, at least one visual interactive, misconceptions, practice items, hints, and a transfer/application question.
3. The AI tutor asks short, helpful, age-appropriate guiding questions and uses current lesson/problem state and student mastery. Do not reveal final answers by default; provide staged hints and explanations when pedagogically appropriate.
4. Occasional thinking-path prompts are optional/skippable; younger users get tap-based choices. Validate correct reasoning before recommending alternative methods.
5. Trap-focused items target misconceptions. Intentionally invalid questions are a distinct, explicitly authored and verified type; accept "not possible" as a correct outcome and explain why.
6. Session-linked memory items are intentionally scheduled and stored in session state; offer a gentle hint on failure and never shame the learner.
7. Adaptation uses actual learning evidence (accuracy, misconception, hint dependency, time, reasoning and recall), but must never infer ability from a single wrong answer.
8. Parent insight is supportive and actionable; avoid surveillance-style scoring and do not expose raw student tutor conversations by default.

## Engineering approach
- Prefer TypeScript, React/Next.js, accessible reusable components, SVG/Canvas interactive modules, and explicit state machines for lessons. Confirm the existing repository's stack before adding dependencies. Do not overwrite an established stack solely because this file suggests a default.
- Organize by domain/bounded context: identity & consent, curriculum, concept authoring, lesson runtime, problem engine, adaptive mastery, AI tutoring, session memory, analytics/reporting.
- Keep domain rules independent of transport/UI/provider adapters. Use use-case-oriented application services and ports/adapters (hexagonal boundaries), with strongly typed contracts and dependency inversion.
- Avoid putting learning rules, grading, content authoring, or AI prompts directly inside React components.
- Prefer deterministic grading for math and objective tasks; never rely solely on an LLM to determine correctness. Constrain AI output with structured schemas, validation, tool permissions, and safe fallback states.
- Separate versioned expert-authored content and interaction definitions from AI-generated explanations. Content has validation and curriculum review before publication.
- Design for localization, grade bands, curriculum/board mapping and subject-specific interactive types.
- No real student personal data in fixtures, seed data, screenshots, or logs.

## Implementation and quality rules
- Before implementing a feature, state the user journey, learning objective, state transitions, data contract, edge cases and acceptance criteria.
- Build one vertical slice end-to-end before creating many placeholder pages: square numbers interactive lesson → reasoning prompt → practice/hints → mastery update → parent summary.
- Design mobile/touch and keyboard alternatives at the same time as drag interactions. All core actions must be accessible without dragging.
- Honor prefers-reduced-motion; use semantic elements, visible focus, readable contrast and touch targets >=44px.
- Support loading, empty, offline, degraded-AI, retry and error states.
- Unit test grading, prerequisite checks, state transitions, misconception detection, recall scheduling and mastery updates. Add component and end-to-end tests for the full learning loop.
- Verify AI tutoring with fixed evaluation cases: correct reasoning, partially correct reasoning, confused learner, inappropriate prompt, hallucinated claim, uncertainty, and requests for the final answer.
- Protect minors: collect minimum data, support guardian consent/age-appropriate access, restrict open-ended unsafe content, provide retention/deletion workflows and avoid manipulative engagement patterns. Legal compliance requirements must be validated for launch geography.
- Never claim a feature is adaptive, intelligent or complete if it is driven only by mock data or hardcoded canned responses; label demo mode explicitly.

## Workflow for Claude Code
1. Inspect repository and existing `AGENTS.md`, README, dependency files and tests. Preserve existing conventions.
2. Read `docs/PRODUCT_SPEC.md` and `docs/DESIGN_REFERENCES.md`; identify scope and assumptions.
3. Produce a brief technical plan and list any decisions that materially affect cost, privacy or curriculum scope.
4. Implement a small, tested vertical slice; use mock data only behind replaceable interfaces.
5. Run lint/typecheck/tests and record what passed, what failed and what remains unimplemented.
6. Update docs for contracts, design decisions and accepted deviations.

## Initial build order
1. Design tokens, app shell, component library, sample curriculum data.
2. Lesson state machine and fully manipulable square-number demo.
3. Practice and misconception-aware deterministic feedback.
4. Contextual tutor interface with mock adapter first, then guarded AI integration.
5. Session memory and adaptive recommendation engine.
6. Parent/student progress views and verified event instrumentation.

## Definition of done
A student can discover one concept visually, make and correct a misconception, optionally explain their thinking, apply the idea to a new problem, resume their progress, and see a meaningful next step. The complete flow is usable by touch, keyboard and reduced-motion users and is covered by tests.
