# SLJ (Study Like Jayak) — product reference for AI-powered visual learning (v2.5)

## Changes in v2.5 (30 Dec 2026): merge with Quest Companion
Decided by Anish; the plan and progress are in `docs/MERGE_PLAN.md`.
- The AI provider is Claude, OpenAI or Groq (one setting chooses), with a demo tutor for running with no key. Gemini is removed.
- Features of Quest Companion are being added: problems made at run time, the learner's own world, reading a slip and a trap aimed at it, a parent note, pictures designed by the AI and checked by the engine, and later its proofs, idea lab, quiz formats, discovery games, voice, Class 7 integers and Class 9 coordinates.
- Flawed questions may also be made at run time from verified templates (F08). Authored ones stay.
- The tutor may show a picture the AI designed in the engine's drawing language, after the engine has checked every item and every sum. The checked picture library stays.
- One concept may have several pictures; the learner can switch between them.
- A named guide character is allowed, within the calm design. No XP, stars or sound effects.
- The tutor will answer any school maths at the learner's level, not only the current topic, and still decline everything that is not maths (arrives in merge phase 1; until then the scope rules below hold).
- Onboarding will be: discovery games first, then the welcome chat and the starting-point check (merge phase 11).

## Changes in v2 (1 Dec 2026)
- Pilot narrowed to Classes 6–8.
- AI tutor restricted to the subject, topic and question being studied (F02, new "Tutor scope" section).
- Student/parent dashboard cut down for the MVP to a learning curve plus a progress report generated from it (F04).
- Three features realigned with the feedback PDF: thinking-path coaching asks *before* the answer (F06), flawed questions follow the PDF's answer-then-reveal flow (F08), memory-linked questions add reminder cost, growing gaps and no scrolling back (F09).
- Tutor now uses the learner's history, per PDF Feedback 1A (F02/F05).
- P1 split into P1a/P1b so the PDF's order (adaptive first, mistakes second) is enforced.
- v2.1: visual and interaction design now lives in `docs/DESIGN_REFERENCES.md` (calm muted palette, minimal celebration, light gamification). Learning loop renamed to match `CLAUDE.md`. No points system: costs and credit are quiet marks in the learning record.
- v2.2: brought in line with `docs/PLAN.md`. Recorded the decisions made on 1 Dec 2026 (new build, India and CBSE, laptops/projectors/iPads, prototype first). Defined MVP1 and full pilot. Clarified which tutor personalization is in MVP1 and which is P1a. Relabelled the example walkthrough so it no longer looks like the MVP scope. Open decisions now match `CLAUDE.md` and the plan.
- v2.3: MVP1 saves progress on the device with no sign-in. No payment system in MVP1.
- v2.4: the MVP1 tutor uses the free tier of the Google Gemini API, so testing costs nothing. This replaces the earlier "Claude API or OpenAI API" choice for MVP1.

## Decisions and terms
- **Name:** SLJ (Study Like Jayak).
- **Build:** a new app built from scratch. The feedback PDF reviewed an earlier app; nothing from it is reused as code.
- **Country and board:** India, CBSE. Content follows the NCERT syllabus for Classes 6–8.
- **Devices:** laptops, projector screens and tablets (iPad). Phones are not a target for MVP1.
- **MVP1 (also "MVP" or "prototype"):** features F01–F04 (priority P0) for one concept, square numbers. It is a prototype with no sales model, no payments, no sign-in and no consent flow.
- **AI provider (from 31 Dec 2026):** Claude (Anthropic API), OpenAI or Groq, chosen with one setting. The key stays on the server and is never sent to the browser. The tutor sits behind one swappable interface, with a demo adapter for running with no key. (MVP1 began on the free Gemini tier; that was removed.)
- **Limits to design for:** when the provider is busy or a limit is hit, the tutor shows a calm "the tutor is resting, try again in a moment" state and the rest of the lesson keeps working. The prototype is still tested only by Anish and invited adults, with no real student data and no personal details typed in.
- **Progress storage in MVP1:** saved on the device, in the browser's local storage. No accounts, no database and no personal data collected. Limits to accept: progress stays on that one device and browser, and is lost if browser data is cleared; the parent sees the dashboard on the same device. A database and sign-in replace this for the full pilot.
- **Language:** English is assumed for MVP1 (not yet confirmed).
- **MVP1 scope as built (1 Dec 2026):** the one chapter "Squares, cubes and exponents" for Class 8, as 11 lessons with 69 practice questions, F01 to F04 plus the optional thinking prompt of F06. Phase 2 (accounts, consent, database, hosting) is deferred for MVP1. The subject, grade and chapter pickers come at the end of MVP1.
- **Stack:** Python and FastAPI, server-rendered pages, plain JavaScript and SVG. This is an implementation choice and does not change any feature.
- **Full pilot:** all of F01–F10 plus the pilot-readiness work (accounts, consent, safety, hosting, reviewed content) needed before real students use it.
- **Document order:** this spec wins if files disagree. `CLAUDE.md` holds build rules, `docs/DESIGN_REFERENCES.md` the visual design, `docs/PLAN.md` the phased build plan.

## Vision and boundaries
Pilot audience: Classes 6–8 (roughly ages 11–14) in India, following CBSE. The content model keeps grade/board abstraction so lower and higher classes can be added later, but nothing outside Classes 6–8 is designed or tested for the pilot. Product vision: compact but deep visual understanding, exploratory practice, personalized coaching and a trustworthy parent view. Initial proof-of-concept subject: mathematics; do not imply science/language are delivered until authored and tested.

## Core feature catalog and traceability to feedback PDF
| ID | Capability | Priority | Acceptance example |
| --- | --- | --- | --- |
| F01 | Visual concept explanation | P0 | Learner changes n and sees n² as a square area. |
| F02 | Always-available, topic-scoped AI tutor | P0 | Tutor knows active step, diagram state, learning objective and the learner's recent answers in the current topic; politely declines anything outside the subject being studied and steers back to the topic. |
| F03 | Post-lesson quiz/practice | P0 | Answers trigger specific feedback and opportunities to retry. |
| F04 | Learning curve and progress report (MVP) | P0 | Student and parent see one learning-curve chart per subject and a short generated report based only on that curve. |
| F05 | Adaptive mastery and recommendations, including tutor personalization | P1a | Struggling learner receives simpler steps, more visuals and near-neighbor items; proficient learner receives harder items and transfer tasks; the tutor adjusts its depth to the learner's history. |
| F06 | Optional thinking-path coaching (before answering) | P1a | Before answering, learner picks or types an approach; tutor praises what is right, corrects where reasoning breaks, and suggests a better/faster approach even when the approach is correct. |
| F07 | Deliberate misconception/trap items | P1b | Feedback pinpoints the wrong conceptual step. |
| F08 | Intentionally invalid question items | P1b | Learner answers normally, then sees a positive reveal ("Good try! This question had a hidden catch. Can you spot it?"); flagging the flaw before answering earns a "spotted the catch" mark. |
| F09 | Memory-linked questions in-session | P2 | Session asks learner to remember 12²=144, later reuses it in the 5–12–13 triangle; earlier answers are hidden; a reminder is available at a small cost. |
| F10 | Recall and reasoning insights | P2 | Parent sees trend and suggested support, not opaque AI labels (added to the report after the MVP). |

P0 = MVP1, the prototype. P1a = adaptive learning and thinking-path coaching. P1b = learning through deliberate mistakes. P2 = memory and deeper insights. P1a, P1b and P2 together complete the full pilot and are built in that order. This follows the PDF's order: adaptive thinking coaching first, deliberate mistakes second, memory-linked prompts third, after the original core loop ships.

## Experience rules
- Every micro-lesson follows the loop Explore → Predict → Interact → Explain → Apply → Reflect.
- Calm design and light gamification: no confetti, celebratory animation, XP, leagues, leaderboards, lives, timers or loss-framed streaks. Recognition is quiet and tied to evidence of learning. See `docs/DESIGN_REFERENCES.md`.
- Recommended time: 5–8 minute micro-lessons as a design target, not an enforced limit. Follow the learner's pace; no one is held back and no one is rushed.
- Design for laptop (mouse and keyboard), iPad (touch) and projector (readable from the back of a classroom). Phones are not a target for MVP1.
- Provide manipulable SVG/canvas with equivalent button or keyboard controls; expose meaningful alternative text and descriptions.
- A wrong answer is diagnostic evidence, not a penalty. Allow try again, guided hint, and complete worked explanation when needed.
- Reserve false-premise and trap questions for occasional intentional challenges, mixed in rather than constant, so learners do not start doubting every question; never introduce ambiguous or invalid exercises by accident.
- Tutor should encourage independent thinking but respect explicit requests for an explanation, frustration and accessibility needs.

## AI tutor scope (F02)
- In scope: the current question, the current topic and lesson, and prerequisite or closely related concepts within the subject the learner is studying (in the pilot, Class 6–8 mathematics).
- Out of scope: everything else, including other subjects, general knowledge, homework from outside the platform on unrelated topics, chit-chat, personal advice, coding or writing tasks, and attempts to change the tutor's role.
- Off-topic handling: a short, friendly refusal that names what the tutor can help with and offers a way back to the current topic (for example: "I can only help with what you're studying right now. Want a hint on this triangle question?"). No partial answers to off-topic requests.
- Enforcement: every tutor turn is checked by a topic-scope classifier before and after generation; the system prompt carries the current subject, topic, question and objective; off-topic attempts are logged (without storing unnecessary personal data) so the scope rules can be tuned.
- Learner context in MVP1 (P0): the tutor sees the learner's recent answers, hints used and misconceptions in the current topic, so its help fits what just happened.
- Full personalization in P1a (PDF Feedback 1A, ships with F05): the tutor also receives quiz scores over time, topics the learner struggled with and time per question, and adapts depth: simpler steps and more visuals for a struggling learner, harder questions and deeper explanations for a learner who is doing well.
- Accuracy: any number or result the tutor states is checked by the deterministic answer checker before display.

## Thinking-path coaching (F06)
- Shown occasionally and always optional, so it never slows down learners who just want to practise.
- Asked after the question is shown and **before** the learner answers: "Before you solve this, how are you thinking about it? What approach will you take, and why?"
- Learners can pick from 2–4 approach chips or type their own.
- Response rules: if the approach is wrong or partly wrong, explain where the reasoning breaks and guide toward the right path; if it is right, praise it first, then suggest a better, faster or more creative approach where one exists and explain why it is better.

## Flawed questions (F08)
- The question looks normal and can produce an answer, but is invalid in theory (e.g. triangle 3, 4, 10; Pythagoras on 5, 7, 9; a square with area −16 cm²).
- A "Something's wrong with this question" button is available on **every** item, not only flawed ones, so its presence never gives the trick away.
- If the learner answers normally, the app reveals the catch positively ("Good try! This question had a hidden catch. Can you spot it?"), then explains it visually (e.g. draggable segments that cannot close). Falling for the catch is not marked as a failure.
- If the learner flags the flaw before answering and the question is flawed, they earn a "spotted the catch" mark in their learning record, as credit for critical thinking. Flagging a valid question returns a gentle "This one is fine — take another look" without penalty.

- Decided 2 Dec 2026 (Anish): a flawed question is one that still yields an answer but has a conceptual error in it (for example a square with side −7 cm has "area" 49, but a side cannot be negative). The learner answers first; the reveal then says "nice try, but this was actually a flawed question". Before every flawed question the learner is asked for their thought (the thinking-path prompt, with a choice that notices something odd, or typed words), so they can say whether they have found the error. Choosing it or naming the catch counts as spotting it. Because the thought prompt is always shown on flawed questions and only sometimes on valid ones, it is a mild signal; hard valid questions keep showing it too.

## Tutor extras (decided 2 Dec 2026, Anish)
- **A picture with every doubt.** When the tutor explains a doubt, a step-by-step picture or small simulation opens beside the reply and shows exactly what is being explained (squares against doubling, how a square grows, roots, cubes, factor trees, powers). It comes from a library of checked pictures with the numbers filled in; the tutor never draws freehand. For a question the learner has not solved yet, it uses a different example so the answer is not given away. In lessons, the lesson's own square picture is also set to the learner's number.
- **Worked examples.** "Show me a worked example" gives a fully worked, step-by-step example of a similar question, with pictures, from authored content (never the learner's open question).
- **Harder question on request.** "Give me a harder question" adds the next harder, unseen question under the tutor's reply, without replacing the current one. Only when asked.

## Memory-linked questions (F09)
- After a question, the app says "Remember this answer, you'll need it later"; the value returns a few questions later as a value to substitute or as a hint.
- Earlier answers are hidden during the session, so the learner must recall rather than scroll back.
- If the learner cannot recall it, a reminder is available at a small cost (a "hint used" mark), so they are never stuck.
- The gap between storing and reusing starts short and lengthens as the learner's recall improves.
- Memory performance appears in the progress report once F10 ships.

- Decided 2 Dec 2026: a reuse question never names the earlier question's numbers or operation, so the learner cannot simply work the earlier sum out again; it only says "the answer you were asked to remember" and what to do with it. Each lesson has two stored pairs that take turns, and a pair does not come back in two sessions in a row.
- Decided 2 Dec 2026 (Anish): each lesson also holds 10 hidden spare questions. A set prefers questions the learner has not seen, then the ones seen longest ago, and leaves out what was in the last session unless nothing else is left, so retaking a set does not repeat itself. A flawed question is shown once only, because a revealed catch teaches nothing a second time.

## Student/parent dashboard (F04, MVP)
- Shows only the learner's learning curve: accuracy over time in MVP1 (mastery state replaces accuracy once F05 ships), per subject, with the topics covered marked on the timeline.
- Below the curve, a short progress report generated from that curve: what improved, what is flat or dropping, and one or two suggested next steps. Plain language, no opaque AI labels or intelligence scores.
- Same view for student and parent in the MVP. Detailed drill-downs, recall/reasoning insights (F10) and per-question history come after the MVP.

## Content model (conceptual)
- Curriculum(id, region, board, version)
- Grade(id, age_band)
- Subject(id)
- Chapter(id, subject_id, grade_id)
- Concept(id, chapter_id, objectives[], prerequisites[], misconceptions[], difficulty, version)
- Lesson(id, concept_id, stages[], interactive_model_id, author_status, version)
- InteractiveModel(id, type, props_schema, state_schema, accessible_controls)
- AssessmentItem(id, concept_id, type, prompt, valid_assumptions[], is_flawed, flaw_explanation, solution, rubric, misconceptions[], hints[], difficulty)
- Attempt(id, learner_id, item_id, response, timing, hints_used, flagged_flaw, recall_reminder_used, misconception_tags, result, created_at)
- MasteryEvidence(learner_id, concept_id, evidence_type, outcome, confidence, timestamp)
- LearningSession(id, learner_id, stages[], scheduled_recall_items[], recall_gap, current_stage)
- TutorTurn(id, session_id, scoped_context, learner_input, response, scope_check_result, safety_state)
- ProgressReport(id, learner_id, period, learning_curve_points[], summary, suggested_next_steps)

AssessmentItem.type examples: numeric, multiple_choice, drag_manipulate, explanation, approach_choice, invalid_premise, memory_recall, transfer_problem. Keep correctness evaluation separate from rendering.

## Adaptive logic (first version)
Store concept mastery as evidence-backed, uncertainty-aware state, e.g. `new | exploring | developing | proficient | retained`. Favor transparent rubric and configurable rules initially over a black-box model. On repeated misconceptions: select a simpler visual and a near-neighbor practice item. On repeated independent success: offer a harder item or transfer challenge. Reteach when recall fades. Track hints and response time as context, not proof of low capability. The same learner state feeds the tutor (see AI tutor scope). All recommendations should be explainable.

## Example walkthrough of the full pilot: squares and Pythagoras
This walkthrough shows every feature working together, so it covers more than MVP1. Steps 1, 2, 4 and 7 (with the tutor available throughout) are the MVP1 slice. Step 3 arrives with P1a, step 6 with P1b and step 5 with P2.

1. Ask "What does 12 squared look like?" Student builds/manipulates a 12x12 grid (144 tiles).
2. Ask student to predict what happens from 11² to 12²; visually highlight added row/column.
3. Before the next question is answered, show the optional prompt "How are you thinking about this?" with approach chips; tutor praises correct reasoning, then suggests a faster approach if one exists.
4. Quiz 2–3 related questions; when learner confuses `12²` with `12×2`, visually contrast the operations.
5. Tag 144 as a memory bridge value ("Remember this, you'll need it later"); earlier answers are hidden. 3 questions later show a right triangle with sides 5, 12 and unknown hypotenuse. Allow independent recall, then a reminder at a small cost, then worked explanation; answer 13.
6. Later offer invalid triangle 3, 4, 10 as a deliberate challenge. If the learner flags it first, record a "spotted the catch" mark; if they answer 17 cm, reveal the hidden catch positively and explain triangle inequality using draggable segments that cannot close.
7. Update the learning curve and generated progress report from observed answers, not a fabricated intelligence score.

## Safety, privacy and measurement
- The launch country is India, so the DPDP Rules 2025 apply: verifiable parental consent is required for every user under 18, which covers all pilot students. Build this before any real student data is collected, and have the consent flow legally checked. MVP1 has no sign-in and stores progress only on the device, so it does not need the consent flow yet.
- Tutor messages are sent to the AI provider that is set (Claude, OpenAI or Groq). Send no names or other identifiers with them, mask personal details typed by the learner, and show a reminder not to type personal details.
- Avoid unnecessary personal identifiers.
- Tutor inputs/outputs need safety filters, topic-scope enforcement, scoped context, rate limits, clear AI disclosure and teacher-reviewed curriculum grounding.
- Do not train models on children's private conversation data by default or expose it to unrelated users.
- Product metrics: lesson completion, misconception resolution, independent transfer success, retention after delay, helpfulness of hints, student frustration signals, accessibility completion, off-topic tutor request rate; do not optimize solely for screen time/streaks.

## Not in scope for MVP1
Phones; classes outside 6–8; subjects other than mathematics; a placement test; payments or any sales model; a dark theme; features F05–F10.

## Open product decisions
None of these blocks MVP1. Languages other than English (MVP1 is assumed to be in English; confirm); database, sign-in and hosting for the full pilot; AI budget and which provider to use for the full pilot (Claude, OpenAI and Groq are all available); parent or school sales model, including who creates accounts; whether voice is in scope; data retention policy; content authoring and review owner; whether to add a placement test; subjects beyond mathematics (after the pilot).
