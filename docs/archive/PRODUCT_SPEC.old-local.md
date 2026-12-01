# Product reference — AI-powered visual learning

## Vision and boundaries
Initial audience: Classes 1–8, with age-adjusted UX, curriculum/board abstraction, and extensible domains. Product vision: compact but deep visual understanding, exploratory practice, personalized coaching and a trustworthy parent view. Initial proof-of-concept subject: mathematics; do not imply science/language are delivered until authored and tested.

## Core feature catalog and traceability to feedback PDF
| ID | Capability | Priority | Acceptance example |
| --- | --- | --- | --- |
| F01 | Visual concept explanation | P0 | Learner changes n and sees n² as a square area. |
| F02 | Always-available contextual AI tutor | P0 | Tutor knows active step, diagram state and learning objective. |
| F03 | Post-lesson quiz/practice | P0 | Answers trigger specific feedback and opportunities to retry. |
| F04 | Student and parent progress | P0 | Dashboard separates completed lessons from demonstrated mastery. |
| F05 | Adaptive mastery and recommendations | P1 | Struggling learner receives scaffolded near-neighbor items; proficient learner receives transfer tasks. |
| F06 | Optional thinking-path coaching | P1 | Learner selects an approach; tutor comments on reasoning before or after answer. |
| F07 | Deliberate misconception/trap items | P1 | Feedback pinpoints the wrong conceptual step. |
| F08 | Intentionally invalid question items | P1 | "Impossible" is accepted; visual explanation proves invalid assumptions. |
| F09 | Memory-linked questions in-session | P2 | Session remembers 12²=144 and later reuses it in 5–12–13 triangle. |
| F10 | Recall and reasoning insights | P2 | Parent sees trend and suggested support, not opaque AI labels. |

P0 = first coherent pilot. P1 = differentiation after pilot reliability. P2 = staged enhancement. The PDF recommends adaptive thinking coaching first, deliberate mistakes second, memory-linked prompts third; this prioritization preserves that sequence while shipping the original core loop first.

## Experience rules
- Every micro-lesson: hook/prediction, active model, short insight, independent application, reflection.
- Recommended time: 5–8 minute micro-lessons as a design target, not an enforced limit. Follow the learner's pace.
- Provide manipulable SVG/canvas with equivalent button or keyboard controls; expose meaningful alternative text and descriptions.
- A wrong answer is diagnostic evidence, not a penalty. Allow try again, guided hint, and complete worked explanation when needed.
- Reserve false-premise questions for occasional intentional challenges; do not accidentally introduce ambiguous or invalid exercises.
- Tutor should encourage independent thinking but respect explicit requests for an explanation, frustration and accessibility needs.

## Content model (conceptual)
- Curriculum(id, region, board, version)
- Grade(id, age_band)
- Subject(id)
- Chapter(id, subject_id, grade_id)
- Concept(id, chapter_id, objectives[], prerequisites[], misconceptions[], difficulty, version)
- Lesson(id, concept_id, stages[], interactive_model_id, author_status, version)
- InteractiveModel(id, type, props_schema, state_schema, accessible_controls)
- AssessmentItem(id, concept_id, type, prompt, valid_assumptions[], solution, rubric, misconceptions[], hints[], difficulty)
- Attempt(id, learner_id, item_id, response, timing, hints_used, misconception_tags, result, created_at)
- MasteryEvidence(learner_id, concept_id, evidence_type, outcome, confidence, timestamp)
- LearningSession(id, learner_id, stages[], scheduled_recall_items[], current_stage)
- TutorTurn(id, session_id, scoped_context, learner_input, response, safety_state)
- ParentReport(id, learner_id, period, aggregates, recommended_support)

AssessmentItem.type examples: numeric, multiple_choice, drag_manipulate, explanation, approach_choice, invalid_premise, memory_recall, transfer_problem. Keep correctness evaluation separate from rendering.

## Adaptive logic (first version)
Store concept mastery as evidence-backed, uncertainty-aware state, e.g. `new | exploring | developing | proficient | retained`. Favor transparent rubric and configurable rules initially over a black-box model. On repeated misconceptions: select a simpler visual and a near-neighbor practice item. On repeated independent success: offer a transfer challenge. Reteach when recall fades. Track hints and response time as context, not proof of low capability. All recommendations should be explainable.

## Example vertical slice: squares and Pythagoras
1. Ask "What does 12 squared look like?" Student builds/manipulates a 12x12 grid (144 tiles).
2. Ask student to predict what happens from 11² to 12²; visually highlight added row/column.
3. Show optional question "How did you get your answer?" with reasoning-choice chips.
4. Quiz 2–3 related questions; when learner confuses `12²` with `12×2`, visually contrast the operations.
5. Tag 144 as a memory bridge value; 3 questions later show a right triangle with sides 5, 12 and unknown hypotenuse. Allow independent recall, then hint, then worked explanation; answer 13.
6. Later offer invalid triangle 3, 4, 10 as a deliberate challenge; explain triangle inequality using draggable segments that cannot close.
7. Show a progress view grounded in observed answers and reasoning, not a fabricated intelligence score.

## Safety, privacy and measurement
- Require age-appropriate parental controls/consent where applicable; avoid unnecessary personal identifiers.
- Tutor inputs/outputs need safety filters, scoped context, rate limits, clear AI disclosure and teacher-reviewed curriculum grounding.
- Do not train models on children's private conversation data by default or expose it to unrelated users.
- Product metrics: lesson completion, misconception resolution, independent transfer success, retention after delay, helpfulness of hints, student frustration signals, accessibility completion; do not optimize solely for screen time/streaks.

## Open product decisions before production
Curriculum board(s) and initial country; precise grades and subjects for pilot; language/localization; direct-to-parent vs school sales; guardian account model; whether voice is in scope; infrastructure/AI budget; data retention; content authoring review ownership.
