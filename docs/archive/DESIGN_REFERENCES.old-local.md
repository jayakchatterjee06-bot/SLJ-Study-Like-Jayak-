# Design, research, and build references

## Source brief
Primary user-supplied source: `Feedback Report AI-Powered Visual Learning Web App.pdf` (October 26, 2026, 6 pages). Core existing capabilities: visual explanations, always-available tutor, quizzes, progress reports. Recommended additions: (1) adaptive tutor and optional thinking-path coaching; (2) misconception-focused/invalid-premise items; (3) memory-linked questions during a session. Treat the report's illustrative examples as starting points and validate authored math content before release.

## Product references (research, not cloning)
1. Brilliant — https://brilliant.org/ — visual-first, interactive exploration and compact lesson sequences. See https://brilliant.org/about/ and https://brilliant.org/faq/ for explanation of pedagogy and tutor context. Look at motion as an explanation of mathematical relationships, not decoration.
2. IXL — https://www.ixl.com/ — grade/skill taxonomy, diagnostic-based practice recommendations, mastery-oriented progression. See https://www.ixl.com/diagnostic/info and https://www.ixl.com/analytics for product examples.
3. IXL Design Principles — https://www.ixl.com/research/IXL_Design_Principles.pdf — learning science, feedback and personalized guidance; use as a conceptual source, not as permission to reuse wording/design.

## UX principles
- Explore before telling; student should manipulate something almost immediately.
- One visible cognitive task per step, minimal reading load, progressive disclosure.
- Show cause/effect with transitions and persistent, graspable diagrams.
- Design for young learners without patronizing older students: adaptive tone and layout density.
- Make mistakes safe and informative. Use encouraging, precise feedback rather than confetti or punishment.
- Show mastery as evidence, with clear next actions; distinguish activity from learning.
- Use animation as a model of change. Respect reduced motion and input alternatives.

## Suggested design file structure
`00 Foundations`, `01 Components`, `02 Landing & Onboarding`, `03 Student Shell`, `04 Curriculum`, `05 Lesson Player`, `06 Practice & Coaching`, `07 AI Tutor`, `08 Progress & Parent`, `09 Responsive & Accessibility`, `10 Prototypes & Interaction Specs`.

## Suggested frontend code domains
`src/features/curriculum`, `src/features/lesson-runtime`, `src/features/interactive-models`, `src/features/practice`, `src/features/tutor`, `src/features/mastery`, `src/features/session-memory`, `src/features/reports`, `src/features/identity`. Put shared UI in `src/components/ui`; adapters behind named interfaces; keep content authored/versioned outside components.

## Suggested source materials for content quality
- School board's official syllabus and textbooks for the chosen curriculum and grade.
- Evidence-based learning principles: retrieval practice, spaced review, formative assessment, worked-example fading and multiple representations; have a qualified educator validate application to each age band.
- W3C WCAG 2.2 for accessibility: https://www.w3.org/TR/WCAG22/
- W3C WAI APG for accessible interaction patterns: https://www.w3.org/WAI/ARIA/apg/

## Sample design review checklist
- Can a first-time student understand the core interaction without a paragraph of instructions?
- Does each transition visually explain a relationship or merely entertain?
- Can the learner make, recognize and correct a plausible misconception?
- Does the tutor respond to the actual problem state?
- Are all controls usable by keyboard and touch? Is there a reduced-motion mode?
- Can a parent identify one useful next action from the report?
- Does the design have its own identity rather than copying another product's screens?
