# Merge plan: bringing Quest Companion (nslj) into SLJ

Written 30 Dec 2026. Status: **approved by Anish on 30 Dec 2026**, with his changes to C2 and C3
and the leave-out list in section 5 accepted. Progress is recorded in section 8.

Source: `~/Desktop/nslj/quest-demo` (Quest Companion v68.3; identical to `quest-for-slj-v68.3.zip`).
Its `FOR_SLJ.md` and `SPEC.md` are treated as the main files. Target: this repository. The source
folder is never edited.

## 1. Decisions (Anish, 30 Dec 2026)

| # | Question | Decision |
|---|---|---|
| 1 | Look and feel | Keep SLJ's calm style and add a named guide. No XP, no sound effects. |
| 2 | How much of nslj | Everything nslj has, not only the eight features in `FOR_SLJ.md`. |
| 3 | Generated detective questions and AI-designed pictures | Allow both, behind the engine's checks. Keep SLJ's authored ones too. |
| 4 | What to remove from SLJ | Nothing until each conflict in section 4 is approved. |
| 5 | AI provider | Claude, OpenAI or Groq, chosen by one setting, plus the demo tutor for running with no key. Gemini stays removed. (First answer on 30 Dec was Claude only; changed by Anish on 31 Dec 2026.) |

These change rules written in `CLAUDE.md`, `docs/PRODUCT_SPEC.md` and `docs/DESIGN_REFERENCES.md`
(flawed questions "never generated", the tutor "never draws", "no mascots", Gemini free tier).
Phase 0 updates those files so they say what is now true.

## 2. How the two apps fit together

nslj cannot be dropped in. Three differences shape the whole plan.

1. **Screens.** nslj is React; SLJ is Jinja pages with plain JavaScript and SVG. Every nslj screen
   that comes across is rewritten in SLJ's style, using SLJ's design tokens.
2. **Where state lives.** nslj keeps one `Controller` per child in server memory (never cleared,
   lost on restart). SLJ's server keeps no lesson state: the browser holds progress and posts it.
   **Plan: keep SLJ's way.** A generated problem is described by its kind, its numbers and its look
   (world, object, colour). The browser holds that description; the server works the answer out
   again from the numbers each time, so the answer is never sent to the browser.
3. **Where questions come from.** SLJ's questions are written by hand in JSON. nslj's are made at
   run time from 44 "kinds" in `concepts.py` plus YAML texts. **Plan: both.** SLJ's lessons and
   authored practice stay. nslj's engine arrives as a second source ("fresh problems"), mapped to
   the SLJ lesson each kind belongs to.

What can be copied nearly as it is (each gets type hints so `mypy --strict` still passes):
`understand.py`, `flaws.py`, `safety.py`, `scope.py`, `rootdiv.py`, `scene.py`, `memory.py`,
`lesson_check.py`, `quick_answers.py`, `composer.py`, `scenes.py`, `traps.py`, `concepts.py`,
`content.py` with the YAML folder, `formats.py`, `mcq.py`, `bank.py`, `concept_check.py`,
`perspectives.py`, `approach.py`, `examples.py`, `explore.py`, `journey.py`, `profile.py`.
What must be rebuilt: everything in `controller.py` (6,000 lines of session logic) and every screen.

New home for the copied code: `app/features/engine/` (a new domain, added to the list in
`CLAUDE.md`). New dependency: PyYAML.

## 3. Phases

Each phase is one vertical slice, ends with `ruff`, `mypy` and `pytest` clean, and a short report.
nslj's own tests for a module are ported with it. Nothing is committed or pushed unless asked.
Sizes are relative: S (a session), M (a few), L (many).

| Phase | What arrives | Size |
|---|---|---|
| 0 | **Groundwork.** Record the decisions in the docs. Providers: Claude, OpenAI, Groq and the demo tutor; Gemini removed (see conflict C1). Copy the engine modules into `app/features/engine/` with their tests. Mask personal details in typed text before it is stored or sent to the AI. | M |
| 1 | **Features 1 and 5: number checks and hidden answers.** Every sum in AI text is recomputed; board lines are flagged or corrected, not only replaced. `hide_secret` joins SLJ's existing leak check. | S |
| 2 | **Features 2 and 3: fresh problems in the child's own world.** A "fresh problems" practice mode for the squares chapter (nslj's 14 Class 8 kinds mapped to SLJ lessons). Engine templates with no key; the AI writes the story with a key, checked. "Make it about cricket", "red tiles", "bigger numbers" typed in the tutor panel rebuild the problem. | L |
| 3 | **Feature 4: reading the slip.** After a known mix-up: how the learner was probably thinking, why it is tempting, and "Try one aimed at my trap". Works on authored and fresh questions. Mix-ups remembered on the device. | M |
| 4 | **Feature 6: generated detective questions**, mixed in beside SLJ's authored flawed questions, with SLJ's flag button and positive reveal, plus nslj's four "facts as a picture" drawings. | S |
| 5 | **Feature 7: parent note** on the Progress page: what was solved, the trap beaten, what to watch, one dinner question. Copy, Share, WhatsApp. | S |
| 6 | **Feature 8: ask anything, see it drawn.** The AI designs a step-by-step picture in nslj's drawing language; the engine checks every item and sum; a plain-JS player draws it beside the tutor's reply. SLJ's 17 fixed pictures stay as the fallback. Save a picture on the device. | M |
| 7 | **The guide.** One named guide beside tutor messages and feedback, drawn flat and still in SLJ's style. Which character, and whether the learner picks one, is asked at this phase. | S |
| 8 | **Evidence Room and Idea lab.** nslj's nine animated proofs with sliders and its six explorable ideas, redrawn in SLJ's SVG style. | L |
| 9 | **More ways to learn.** "See it another way" on lesson boards and tutor pictures: SLJ's picture and nslj's picture of the same idea, side by side to choose from (C2; first case: estimating roots). Plan-first replies for fresh problems, "explain it another way" (four views per kind), the idea-builder before a new kind, back to basics, worked examples on other numbers, the long-division board. | L |
| 10 | **Quizzes and checks.** Nine question formats (order, match, odd one out, fill the step, number line and so on), the concept check (tricky claim, spot the mistake, make your own), a chapter test, notes page, textbook view. | L |
| 11 | **Discovery and profile.** nslj's onboarding games and learner profile (interests, how the learner likes to learn), a "how they like to learn" card for parents. The games run first; SLJ's welcome chat and starting-point check follow (C3). | L |
| 12 | **Voice.** Read-aloud with the browser's own voice, off by default with a visible toggle, captions always shown. | S |
| 13 | **New chapters.** Class 7 integers and Class 9 coordinates from nslj's engine, with its number-line, token and grid pictures and labs. Class 9 is new to SLJ. | L |
| 14 | **Hosting safeguards.** Shared access code, per-visitor rate limit, AI usage and cost per session. | S |

Order: phases 0 to 6 are the eight features and come first. Phases 7 to 14 can be reordered.

## 4. Conflicts between SLJ and nslj's files (all eight settled on 30 Dec 2026)

| ID | SLJ today | nslj says | Suggested action |
|---|---|---|---|
| C1 | Tutor can run on Gemini's free tier, which uses content to improve Google's products (`tutor/gemini.py`, `google-genai`, settings, `render.yaml`, `.env.example`). | "Use an API tier with no training on our data" (SPEC §2). Decision 5: Claude, OpenAI or Groq. | **Remove** the Gemini adapter and its settings. Keep the demo (mock) tutor for tests and for running with no key. Before real students use the app, check that the chosen provider's API terms keep their messages out of training. |
| C2 | Number-line picture for estimating roots (`root_estimator` lesson board, `number_line` tutor picture and illustration). | No number lines in the squares chapter (README v67.1, v68; `scenes.py`). | **Decided: keep both.** SLJ's number line stays. Where nslj pictures the same idea differently, its picture is added beside SLJ's, and the learner can switch with a "See it another way" control. This is a general rule: one concept, several pictures. nslj's no-number-line rule applies only to AI-designed pictures. |
| C3 | Scripted welcome chat asks directly: goal, confidence, minutes (`identity/chat.py`). | "Never ask a questionnaire. Observe, don't interrogate" (SPEC §1, §3). | **Decided: keep both, games first.** nslj's discovery games open the first visit to hook the learner; SLJ's welcome chat and starting-point check follow. |
| C4 | Starting-point check: 9 or 12 questions with no feedback (`/check`). | "Every answer gets a verdict before anything else" (DESIGN §6 rule 8); questions are "challenges, not tests" (SPEC §3A). | **Keep**, your call. It is how SLJ finds the starting lesson; nslj has no equal. |
| C5 | Demo accounts on the server: nickname, PIN hash, profile, plans, progress in SQLite. The child signs up. | "Parent signs up, not the child"; a child's memory stays on the device (SPEC §2, DEPLOY §3). | **Keep** as a demo aid, labelled as now. Real parent accounts and consent stay deferred (both specs agree they are needed before real students). |
| C6 | Tutor is scoped to the current topic and refuses the rest with no partial answer. | Any maths question is answered (other chapters, history, careers); off-topic gets a kind redirect linked to the child's interest (README v18, v25). | **Widen** to all school maths at the learner's level in phase 1. Still refuse non-maths. |
| C7 | Stack: Jinja, plain JavaScript, no build step. | React, TypeScript, Tailwind, Framer Motion (SPEC §9.1). | **Keep SLJ's stack.** That table is nslj's investor-demo choice, and SLJ's look is the one being kept. |
| C8 | Calm design: no XP, stars, streaks, certificates, sound effects. | XP, stars, a certificate, sound effects. | **Keep SLJ's rule** (decision 1). Bring the certificate only if you want it. |

## 5. Parts of nslj I suggest leaving out, even under "everything"

- XP, streaks, stars and sound effects (decision 1).
- OpenAI voice, ElevenLabs voice, and AI video (kie.ai, Pruna, fal.ai, Veo, OpenAI picture
  video). Since 31 Dec 2026 an OpenAI key is allowed for the tutor, so OpenAI voice and the
  picture video have become possible; they still stay out for now. nslj's text clients for
  OpenAI and Groq are no longer left out: SLJ has its own adapter for both.
- nslj's automatic backup from one provider to another (OpenAI, then Groq). SLJ uses the one
  provider that is set, with that provider's own fallback model.
- The "GPT canvas": a web page written by the AI and run in the browser. The engine can check its
  text but not what its code does.
- Test-only endpoints that return answers, the `/classic` old screens, the investor panel, the
  demo-child shortcut, and the Windows `.bat` tools.
- The run log of full chats on the server (nslj itself turns it off when hosted).

Accepted by Anish on 30 Dec 2026: these stay out **for now**. They can be revisited later.

## 6. Known limits carried over from nslj (to fix or accept in the phase that meets them)

The port keeps nslj's behaviour exactly, so its weak spots came along. None of this code is reached
by a learner yet; each item is to be fixed, with a test, in the phase that wires the feature in.

**Could show a learner something wrong or give an answer away**
- `hide_secret` hides only whole-number answers of two or more digits. SLJ's own leak check is
  stricter and stays in front. (Phases 1, 2)
- Quick answers: "what is the last digit of 14 squared" is answered with 196, which shows the
  last digit even when that digit is the learner's open answer. (Phase 1)
- Idea-builder for last digits: when the learner's number ends in 8, the example can use a number
  whose squares end in the same digit, so an option states the answer. (Phase 9)
- Concept check: "make your own" placeholder examples can be correct answers; "spot the mistake"
  lines can contain the wording of the mistake. (Phase 10)
- Class 9 distance along a line: at the easiest level the worked steps can show a wrong sum
  ("Distance: 5 + 1 = 4"). Midpoint: one known wrong answer can equal the right one. (Phase 13)
- nslj's audit flags a wrong sum but does not always correct it. (Phase 1)
- Plan-first replies and the AI plan judge catch an answer written in digits, not in words. (Phase 9)

**Could crash on unusual input** (each must be guarded where it is called)
- `concept_check.build` raises an error for many kinds when given the learner's own problem;
  also for a class outside 7 to 9; "make your own" fails on a negative number such as -36. (Phase 10)
- Idea lab: the roots picture with a negative number and the powers picture with base 0 and a
  negative power; a typed power like 2^-100000. (Phase 8)
- Offline story for the `ai_multi` puzzle kind (it has no templates); `formats.mix` with no kinds. (Phases 2, 10)

**State held in memory** (SLJ's server keeps none today)
- `journey._AVOID` is shared by all callers, so two learners at once could affect each other. (Phase 9)
- `formats.Store` keeps question cards with their answers in memory, at most 60. (Phase 10)

**Other**
- The second AI review of a designed problem lets the problem through if the review call fails.
- Personal-detail masking covers emails, phone numbers in the usual written shapes and "my school
  is…". A bare number of 10 to 13 digits is masked as a phone number (accepted). A phone number
  typed inside a list of other numbers is not masked.
- Free text passed to the story writer (`theme_hint`, `asked`) must be masked by the caller. (Phase 2)
- The AI interface has no timeout of its own; the adapter behind it must set one. (Phase 2)
- Worked examples for some kinds vary between server restarts (seeded from Python's `hash`).
- Many wrong plans get no worked counter-example (seven kinds have none written). (Phase 9)
- Model names are settings, not code. Claude: `claude-sonnet-5-5` (SLJ's existing default).
  OpenAI: `gpt-5-mini`, then `gpt-4.1-mini`. Groq: `openai/gpt-oss-120b`, then
  `llama-3.3-70b-versatile`. The OpenAI and Groq names are the ones nslj uses; none has been
  tried against a live key from SLJ yet.

**Changed on purpose during the port** (SLJ differs from nslj here)
- The learner's nickname is no longer sent to the AI by the story writer.
- A designed-problem step written with `**` (as in `12**2`) is refused; nslj would read it as 122.
- The phone pattern is SLJ's own; nslj's masked lists of numbers such as 1 4 9 16 25 36.
- AI calls go through one small interface (`app/features/engine/llm.py`), not an Anthropic client.

## 7. What is not known yet

- Neither app was run and no tests were run while studying them.
- 39 of nslj's 44 question-kind files and most of SLJ's two content files were sampled, not read
  in full. They are read fully in the phase that uses them.
- New chapters (phase 13) have no SLJ lessons (Explore to Reflect). Whether to write lessons for
  them or run them problem-first, as nslj does, is asked at that phase.

## 8. Progress

| Date | Done | Checks |
|---|---|---|
| 30 Dec 2026 | Plan approved. Decisions recorded in `CLAUDE.md`, `docs/PRODUCT_SPEC.md` (v2.5), `docs/DESIGN_REFERENCES.md`, `docs/HANDOFF.md`, `docs/PLAN.md`, `README.md`. | – |
| 30 Dec 2026 | Phase 0, part 1 (conflict C1): Gemini adapter, settings, dependency and tests removed. A host still set to `TUTOR_PROVIDER=gemini` gets the demo tutor and a warning. `requirements.lock.txt` still lists `google-genai` and `google-auth` as unused pins. | ruff, mypy, 585 unit tests pass |
| 31 Dec 2026 | Decision 5 changed: OpenAI and Groq added as tutor providers beside Claude and the demo tutor (`app/features/tutor/openai_compatible.py`, settings, `/health`, `.env.example`, `render.yaml`). `httpx` is now a runtime dependency (it was already pinned in the lock file). Not tried against live OpenAI or Groq keys. | ruff, mypy, 606 unit tests and 76 browser tests pass |
| 31 Dec 2026 | **Phase 0 finished.** 27 modules ported into `app/features/engine/` (built by Sonnet agents, reviewed here): `audit`, `lesson_check`, `quick_answers`, `scene`, `scenes`, `composer`, `understand`, `flaws`, `rootdiv`, `memory`, `scope`, `mcq`, `safety`, `content`, `concepts`, `traps`, `profile`, `generator`, `practice`, `examples`, `bank`, `journey`, `formats`, `concept_check`, `explore`, `perspectives`, `approach`; plus `llm.py` and `yaml_io.py`. nslj's YAML texts copied unchanged to `content/engine/`. Each module was compared with nslj's on the same inputs and seeds (over 480,000 cases, all equal apart from the changes listed in section 6). Personal details are masked in tutor messages and history, typed plans, day-plan notes and the synced own-words explanations; the tutor says so calmly when it masks something. Nothing ported is wired into a page yet. | ruff, mypy, 1,950 unit tests (three random seeds) and 76 browser tests pass |

Phase 0 is complete. Next: Phase 1 (number checks and hidden answers; wider tutor scope).
