# SLJ hand-off (written 2 Dec 2026)

Read this first in a new session, then `CLAUDE.md`, `docs/PRODUCT_SPEC.md` and `docs/PLAN.md`.

**Current work (from 30 Dec 2026): the merge with Quest Companion.** `docs/MERGE_PLAN.md` has the
approved plan, Anish's decisions and what is done so far. Read it before anything below; where the
two differ, the merge plan is newer.
Anish (the owner) checks the maths himself and approves features before big builds. He wants plain,
short answers and a clear report after each piece of work. He does not want anything pushed
anywhere without asking: the repo has **no remote yet** (he will make a private GitHub repo later).

## What the app is
SLJ (Study Like Jayak): an AI-assisted, visual, adaptive maths learning web app for India
(CBSE, Classes 7 and 8). Prototype (MVP1): demo-only login (nickname + 4-digit PIN, SQLite on the server, browser backup for restore; guest path available), progress in the browser and copied to the demo account. No real accounts or consent flow.

## How to run and test
```bash
cd /Users/ce/Desktop/SLJ
.venv/bin/uvicorn app.main:app --reload --port 8001     # port 8000 is used by another project
.venv/bin/ruff check . && .venv/bin/mypy app tests      # both must be clean (mypy strict)
.venv/bin/pytest -q                                     # about 500 tests, 2 minutes, includes Chrome tests
.venv/bin/pytest -q tests --ignore=tests/e2e            # fast unit tests, about 3 seconds
```
Stack: Python 3.11, FastAPI + Jinja2, plain JavaScript modules with SVG (no build step), pydantic,
pytest, Playwright with the installed Google Chrome (`channel="chrome"`), ruff, mypy. The Claude key
is in `.env` (`TUTOR_PROVIDER=claude`, model `claude-sonnet-5-5`); never print or commit it.
`TUTOR_PROVIDER` can also be `openai` or `groq` (keys `OPENAI_API_KEY`, `GROQ_API_KEY`) or `mock`.
Tests force the demo tutor (`tests/conftest.py`). `*.pdf` is git-ignored (textbooks stay local).

## What is built
- **Home page**: Brilliant-style wizard (subject, chapter, level; pick a card then Continue).
  Maths is open; Physics, Chemistry, Biology are Coming soon. 24 chapters in `content/catalog.json`
  (21 from the Class 7 and 8 books plus Probability, Quadratic equations, Linear equations in two
  variables). Only one chapter is written: **Squares, cubes and exponents**, at **Grade 8**
  (`content/cbse/class8/square-numbers.json`, 11 lessons, ~290 questions) and **Grade 7**
  (`content/cbse/class7/squares-cubes-exponents.json`, 4 lessons, ~80 questions, simpler wording).
- **Choice and levels**: the home page saves `slj_choice=chapter:grade` as a cookie and in local
  storage; the server picks the content from it (`app/features/curriculum/selection.py`,
  `current_pack()`); progress is kept per chapter and grade in local storage (`repository.js`).
- **Lessons**: Explore, Predict, Interact, Explain, Apply, Reflect, with 12 interactive models
  (`web/static/js/interactives/`) and a server-side state machine.
- **Practice**: deterministic grading, hints, misconception-aware feedback, adaptive plans
  (`app/features/mastery/`): states new/exploring/developing/proficient/retained from plain rules in
  `rules.py`; trap questions; flawed questions (flag button, positive reveal, shown once); memory
  pairs (store a value, reuse it later, gap grows with recall); thought prompt before some questions;
  hidden spare questions so sets do not repeat.
- **Progress page**: learning curve from mastery, short report, recall and reasoning lines, hidden
  catches seen.
- **Tutor** (`app/features/tutor/`): topic-scoped (code checks before and after generation), demo
  adapter, Claude adapter, and one adapter for OpenAI and Groq behind one port (Gemini was
  removed on 30 Dec 2026); study notes are the source of truth; reply checks
  (wrong arithmetic, leaked answers). Extras: a step-by-step **picture** beside each explanation
  (`visuals.py`, `web/static/js/tutor-visual.js`), **worked examples** on request (content
  `worked_examples`), a **harder question** on request (`actions.py`). Requests are routed in
  `app/api.py` `_serve_action`.

- **Onboarding (built 13 Dec 2026, spec `docs/specs/ONBOARDING_SPEC.md`)**: `/login` (demo account or guest) →
  `/welcome` (scripted "about you" chat, no AI) → `/check` (9 questions Class 7, 12 Class 8: easy
  prerequisite skills + placement items, no hints, "I don't know yet") → `/check/result` (ready skills,
  revise first, where you stand, "Start here") → "My problems" (`/practice?set=my-start`, 8 questions,
  5 if the plan is 10 minutes or less). Rules are deterministic in `app/features/mastery/placement.py`;
  identity code in `app/features/identity` and `app/api_identity.py`. The DB path is `SLJ_DB_PATH`
  (default `data/slj-demo.sqlite3`, git-ignored). Render's free plan wipes it on restart; the browser
  backup (`slj.accounts.v1`) restores the account when the PIN is re-entered. The 39 new questions are
  listed for maths review in `docs/specs/ONBOARDING_QUESTIONS_FOR_REVIEW.md`. Note: the "earliest new
  prerequisite" rule can never change the result with today's content (prerequisites always come
  earlier), it is kept for later chapters.

## Where things live
`app/features/<domain>`: curriculum (models, catalog, loader, selection), lesson_runtime, practice,
tutor, mastery, session_memory (recall scheduling), reports (curve, insights). `app/api.py` is the
HTTP layer, `app/main.py` the pages. Content is versioned JSON under `content/`; the JSON is the
source of truth (old generator scripts are retired; do not regenerate over it). Design tokens only
in `web/static/css/tokens.css` (a test forbids raw colours elsewhere).

## Rules that must keep holding (also in CLAUDE.md)
Calm design, no confetti, XP, timers or leaderboards. Never state an open question's answer (hints,
tutor, pictures, examples). Never judge ability from one wrong answer. Math is graded by code, not
by the AI. Flawed questions are authored, never generated. Touch targets 44px, contrast 4.5:1,
reduced motion, nothing depends on hover or dragging. No real student data. Grade 7 content is
written in short, plain sentences (no "factor", "perfect square", "units digit").

## Decisions from Anish (latest)
- Maths only, Classes 7 and 8 only (Class 6 dropped). Two levels per chapter (Grade 7, Grade 8).
- Sources: only the files he gave: old NCERT Class 7 text, old Class 8 text, and the new
  Ganita Prakash Class 7 Chapter 1 ("Large numbers"). Edition does not matter.
- He is **pausing new chapters and subjects**. Current focus: make the one chapter's fundamentals
  strong by adding features. Priority list he gave: (1) picture beside tutor explanations (done),
  (2) worked examples (done), (3) harder question on request (done). Content review, real devices,
  live-tutor testing, progress backup and polish are explicitly **later**.
- Skipped on purpose: real accounts, consent, production database, hosting (Phase 2); the demo login is only a prototype aid, the four-subject
  structure beyond the Coming soon cards.

## Open items
- Waiting for Anish's feedback on the three tutor extras. Likely follow-ups: more hard questions
  per lesson, more phrasings for the two requests, more pictures for more kinds of doubts.
- Ideas he has not chosen: placement check, parent/student summary page, revision mode, study notes
  page, voice, other languages.
- Later: download/restore progress, GitHub repo, teacher review of content, iPad / projector /
  screen-reader checks, live Claude evaluation, the other 23 chapters (each needs both levels;
  write Grade 7 in the simple register from the start).

## Gotchas
- Page JS builds DOM with `h()` from `ui.js`: never pass `null` to native `append` (prints "null").
- The browser tests share one server per module; they clear nothing between pages, so seed state
  in the test itself.
- `tests/data/*.json` hold the scope, note and noticing evaluation sets.
- Ruff line length is 100; some files have per-file E501 ignores in `pyproject.toml`.
- Commit trailer used: `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`.
