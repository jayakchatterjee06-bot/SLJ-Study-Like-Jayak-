# SLJ (Study Like Jayak) — design, research, and build references (v2.1)

## Changes in v2 (1 Dec 2026)
- Added a concrete visual direction: calm, muted palette; typography; shape; motion; feedback states.
- Added explicit rules for celebration (minimal) and gamification (light).
- Retargeted from Classes 1–8 to the pilot audience, Classes 6–8.
- Aligned with `docs/PRODUCT_SPEC.md`: topic-scoped tutor, MVP dashboard, and the three PDF features.
- v2.1: brought in line with `docs/PLAN.md`. Devices are now laptops, iPads and projectors (phones are not a target for MVP1), with a presentation view for projectors. Launch is India with CBSE.
- Colour, type and motion values below are proposed starting tokens. Contrast ratios were calculated; the look itself has not been tested with students yet.

## Source brief
Primary user-supplied source: `Feedback Report AI-Powered Visual Learning Web App.pdf` (October 26, 2026, 6 pages). The report reviewed an earlier app whose core capabilities were visual explanations, an always-available tutor, quizzes and progress reports; SLJ rebuilds these from scratch as features F01–F04. Recommended additions: (1) adaptive tutor and optional thinking-path coaching; (2) misconception-focused/invalid-premise items; (3) memory-linked questions during a session. Treat the report's illustrative examples as starting points and validate authored math content before release.

## Product references (research, not cloning)
1. Brilliant — https://brilliant.org/ — visual-first, interactive exploration and compact lesson sequences. https://brilliant.org/about/ gives a high-level overview of its method; https://brilliant.org/faq/ describes its tutor (Koji), which guides step by step without simply revealing answers. **Take from Brilliant:** direct manipulation, one idea per screen, and motion that explains a mathematical relationship. **Do not take:** its brighter palette, celebratory animation, streak mechanics or leagues.
2. IXL — https://www.ixl.com/ — grade/skill taxonomy, diagnostic-based practice recommendations, mastery-oriented progression. See https://www.ixl.com/diagnostic/info and https://www.ixl.com/analytics for product examples.
3. IXL Design Principles — https://www.ixl.com/research/IXL_Design_Principles.pdf — a 2021 IXL white paper on learning science, feedback and personalized guidance; use as a conceptual source, not as permission to reuse wording/design.

## Design direction: calm, clear, focused
The product should feel like a quiet, well-lit study desk, not a game. Colour is used sparingly and always carries meaning. The diagram is the most colourful thing on any screen; the interface around it stays neutral. The audience is Classes 6–8 (ages 11–14), so the tone is respectful and uncluttered, never childish.

## Colour tokens (light theme)
All text pairings below meet WCAG 2.2 AA (4.5:1) on the page background and on white.

| Token | Hex | Use | Contrast on background |
| --- | --- | --- | --- |
| `bg` | `#FAF8F5` | Page background (warm paper) | — |
| `surface` | `#FFFFFF` | Cards, lesson canvas | — |
| `surface-muted` | `#F1EEE9` | Secondary panels, tutor bubble | — |
| `border` | `#E2DDD5` | Decorative dividers only | 1.3:1 (not for controls) |
| `border-control` | `#8A8F98` | Input and button outlines | 3.1:1 |
| `text` | `#2B2F36` | Body and headings | 12.7:1 |
| `text-muted` | `#5E6672` | Captions, helper text | 5.5:1 |
| `primary` | `#3F6F73` | Primary buttons, links, focus ring (muted teal) | 5.3:1 |
| `primary-soft` | `#DCE9E8` | Selected state, highlights | — |
| `correct` | `#3E7C5A` | Correct-answer icon, border, label (sage) | 4.7:1 |
| `correct-soft` | `#E0EEE5` | Correct-answer panel fill | — |
| `correct-text` | `#2F6347` | Label text on `correct-soft` (darker sage) | 5.9:1 on `correct-soft` |
| `retry` | `#A55A30` | "Take another look" icon, border, label (terracotta) | 4.8:1 |
| `retry-soft` | `#F6E7DC` | "Take another look" panel fill | — |
| `retry-text` | `#8A4721` | Label text on `retry-soft` (darker terracotta) | 5.8:1 on `retry-soft` |
| `info` | `#4E6C9A` | Hints, tutor accents (dusty blue) | 5.0:1 |
| `info-soft` | `#E1E8F2` | Hint panel fill | — |
| `info-text` | `#3D5887` | Label text on `info-soft` (darker dusty blue) | 5.8:1 on `info-soft` |

Rules:
- No pure red for wrong answers. A wrong answer uses `retry` (terracotta) and the words "take another look", in line with "a wrong answer is evidence, not a penalty".
- On any `*-soft` fill, body text uses `text` (≥10.7:1). The strong colour is for the icon and border only. Short coloured labels on a `*-soft` fill use the darker `*-text` variant below, because the strong colours reach only 4.1 to 4.3:1 on their own soft fill.
- Never signal state by colour alone: pair it with an icon and a word.
- No gradients, glows or neon. At most one accent colour per screen besides the diagram.
- Dark theme is out of scope for the pilot.

### Diagram colours (one per concept family)
Muted fills with a darker outline of the same hue. Fills alone are below 3:1 on the background, so every shape has a 1.5–2px outline and an ink label.

| Family (example) | Fill | Outline |
| --- | --- | --- |
| Number and arithmetic | `#6F8FBF` | `#4E6C9A` |
| Geometry and measurement | `#7FA98C` | `#4F7D62` |
| Algebra | `#9A7FA8` | `#6F5680` |
| Data and ratio | `#C9A45C` | `#8F6F2A` |
| Highlight / "what changed" | `#C48A72` | `#9A5C44` |

## Typography, shape and layout
- One humanist sans-serif for interface and body (suggested: Inter); a math renderer (suggested: KaTeX) for expressions; tabular numerals in tables and scores.
- Body 16–18px, line height 1.5, maximum line length about 65 characters. Headings are medium weight, not heavy.
- Corner radius 8px for controls, 12px for cards. Shadows are minimal: one soft level for raised cards, none for flat panels.
- Illustration style: flat, geometric, thin consistent outlines. One named guide character is allowed (decided 30 Dec 2026): flat, still, in the same outline style, shown beside the tutor's words. No other mascots or decorative characters, and the guide never reacts with animation.
- Layout: the interactive model takes the largest area; one question or instruction is visible at a time; generous whitespace.
- Touch targets ≥44px on every device. Nothing depends on hover.

## Devices and layouts
Target devices are laptops, iPad-style tablets and projector screens. Phones are not a target for MVP1: the layout should not break below 768px, but it is not designed or tested there.

| Device | Width | Input | Layout |
| --- | --- | --- | --- |
| iPad, portrait | 768–1023px | Touch | Interactive model on top, question and tutor below; tutor opens as a sheet. |
| iPad landscape and laptop | 1024–1439px | Touch, or mouse and keyboard | Interactive model on the left, question on the right; tutor as a side panel. |
| Large screen and projector | ≥1440px, or presentation view | Teacher's mouse and keyboard | Presentation view (below). |

Test on iPad Safari in both orientations and on a typical school laptop.

### Presentation view (projectors)
Projectors wash out pale colours and are read from the back of a room, so the calm palette needs a stronger variant there. A "Present" control switches the lesson to full screen with these changes:
- Type scale ×1.5 (body at least 24px); diagram labels at least 28px; outlines 3px.
- Page background becomes `surface` (white) for maximum brightness.
- Diagram shapes are filled with their outline colour at full strength, with white labels (all five outline colours give ≥4.5:1 against white).
- `border` is replaced by `border-control`, and every `*-soft` panel gains a 2px border in its strong colour.
- Tutor panel and secondary controls are hidden unless opened; one question on screen at a time.
- Still no celebratory effects. These values are calculated, not yet tested on a real projector; check them in a lit classroom before the pilot.

## Motion
- Purpose: animation exists to show how one state becomes another (for example, the extra row and column that turn 11² into 12²). If a transition does not explain something, remove it.
- Interface transitions: 150–250ms, ease-out. Explanatory diagram transitions: 400–700ms, and replayable.
- No bounce, overshoot, shake, flashing or looping idle animation.
- `prefers-reduced-motion`: replace movement with a cross-fade or a stepped before/after view; never lose the explanation.
- Target smooth playback (60fps) on an iPad and a typical school laptop.

## Feedback and celebration (minimal)
| Moment | What the learner sees |
| --- | --- |
| Correct answer | A small check icon, the `correct-soft` panel and one precise sentence on why it works. One 200ms fade. No sound by default. |
| Wrong answer | The `retry-soft` panel, "take another look", and the specific step to revisit. No shake, no buzzer, no lost lives. |
| Hint used | The hint slides in on the `info-soft` panel; a small "hint used" mark is recorded quietly. |
| Flawed-question reveal | "Good try! This question had a hidden catch. Can you spot it?" followed by the visual explanation. Calm, slightly playful tone in the words, not in animation. |
| Catch spotted before answering | A short line of recognition ("Well spotted, this question can't be solved as written") and a "spotted the catch" mark in the learning record. |
| Concept mastered | One quiet moment: the learning-curve point draws in and a single sentence names what was learned and what comes next. |

Never use: confetti, fireworks, full-screen celebrations, cheering sounds, animated characters reacting, or countdown timers.

## Gamification (light)
- Not included: XP, coins, leagues, leaderboards, lives or hearts, loss-framed streaks, timers, unlockable cosmetics, or re-engagement nagging.
- Included: a learning path that shows where the learner is; the learning curve; quiet marks in the learning record ("hint used", "spotted the catch", "recalled without a reminder"); an optional neutral count of days studied this week that never resets as a punishment.
- Recognition is tied to evidence of learning, never to time spent or taps made.

## UX principles
- Explore before telling; the student should manipulate something almost immediately.
- One visible cognitive task per step, minimal reading load, progressive disclosure.
- Show cause/effect with transitions and persistent, graspable diagrams.
- Respect the age group (11–14): clear and direct, not cute; adjust layout density, not tone, for struggling learners.
- Make mistakes safe and informative. Use encouraging, precise feedback rather than celebration or punishment.
- Show mastery as evidence, with clear next actions; distinguish activity from learning.
- Use animation as a model of change. Respect reduced motion and input alternatives.

## Feature-specific design notes (match `docs/PRODUCT_SPEC.md`)
- **AI tutor (F02):** a side panel on `surface-muted`. Its header always shows the current topic, so it is clear what the tutor can help with. Off-topic requests get a short, friendly refusal with a button back to the current question.
- **Thinking-path prompt (F06):** appears before the answer field is active; 2–4 approach chips plus "type my own"; a clear "Skip" control.
- **Flawed questions (F08):** a quiet "Something's wrong with this question" text button sits in the same place on every question.
- **Memory-linked questions (F09):** a small "Remember this" tag on the stored value; earlier answers are hidden; a "Remind me" button states its cost ("uses a hint") before it is pressed.
- **Dashboard (F04, MVP):** one learning-curve chart per subject and a short generated report beneath it. No other widgets in the MVP.

## Suggested design file structure
`00 Foundations`, `01 Components`, `02 Landing & Onboarding`, `03 Student Shell`, `04 Curriculum`, `05 Lesson Player`, `06 Practice & Coaching`, `07 AI Tutor`, `08 Progress & Parent`, `09 Responsive & Accessibility`, `10 Prototypes & Interaction Specs`.

## Frontend code domains
`app/features/curriculum`, `app/features/lesson_runtime`, `app/features/interactive_models`, `app/features/practice`, `app/features/tutor`, `app/features/mastery`, `app/features/session_memory`, `app/features/reports`, `app/features/identity` (the Python stack, with underscores). Pages are in `app/web/templates`; page scripts and the interactive pictures are in `app/web/static/js`; design tokens are in one file, `app/web/static/css/tokens.css`, consumed by all styles; adapters sit behind named interfaces; authored content lives outside the code in `content/`. `CLAUDE.md` uses these same names.

## Suggested source materials for content quality
- The CBSE syllabus and NCERT mathematics textbooks for Classes 6–8.
- Evidence-based learning principles: retrieval practice, spaced review, formative assessment, worked-example fading and multiple representations; have a qualified educator validate application to Classes 6–8.
- W3C WCAG 2.2 for accessibility: https://www.w3.org/TR/WCAG22/
- W3C WAI APG for accessible interaction patterns: https://www.w3.org/WAI/ARIA/apg/

## Design review checklist
- Can a first-time student understand the core interaction without a paragraph of instructions?
- Does each transition visually explain a relationship, or merely entertain? (Remove it if the latter.)
- Is the screen calm? No more than one accent colour besides the diagram, and no celebratory effects.
- Is every state shown with an icon and words, not colour alone, and does all text meet 4.5:1?
- Can the learner make, recognize and correct a plausible misconception?
- Does the tutor respond to the actual problem state, and decline off-topic requests gracefully?
- Are all controls usable by keyboard, mouse and touch, with nothing hidden behind hover? Is there a reduced-motion mode?
- Does the screen work on an iPad in both orientations, on a laptop, and in presentation view on a projector?
- Can a parent identify one useful next action from the report?
- Is anything on the screen rewarding time spent instead of learning? (Remove it.)
- Does the design have its own identity rather than copying another product's screens?
