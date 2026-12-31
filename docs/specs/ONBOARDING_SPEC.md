# Mini spec: demo login, "about you" chat, starting-point check and recommended start

Status: approved by Anish on 13 Dec 2026 for a demo the next day. Build it in a separate session.
Everything listed in section 1a exists in the code base today; every other file named here is new.
Read `CLAUDE.md`, `docs/HANDOFF.md`, `docs/PRODUCT_SPEC.md` and `docs/DESIGN_REFERENCES.md` first;
every rule there still holds. Where this spec changes an earlier decision, it says so.

## 1. Goal

Give SLJ a new way in for the demo:

**Sign up or log in (demo) → a short scripted chat ("what do you want to do today?") → a check of
the prerequisites and of where the learner stands in the chapter → a recommended place to start
plus a short set of problems chosen from the check → the existing app (Learn, Practice, Progress).**

Everything is calm, tap-first, works on laptop, iPad and projector, and needs no AI. Whatever tutor
provider is set (`TUTOR_PROVIDER` = mock, claude, openai or groq in `app/config.py`), and even if it is
down, none of this flow is affected.

## 1a. Where this plugs into the existing code (read before building)

The spec is written against the current code base (main at 8f61239 plus the uncommitted Claude
tutor adapter in the working tree). Reuse these; do not duplicate them:

| Need | Existing code |
|---|---|
| Settings from env | `app/config.py` `Settings` (pydantic-settings). Add `slj_db_path: str = "data/slj-demo.sqlite3"` (env `SLJ_DB_PATH`). |
| Pages | `app/main.py` `_page(request, template, nav, extra)` + `templates.TemplateResponse`; templates extend `app/web/templates/base.html` (nav list, `data-page`). |
| HTTP API | `app/api.py` (`router`, prefix `/api`). Add the new routes in a sibling `app/api_identity.py` router, included in `app/main.py` next to `app.include_router(api_router)`. Domain logic goes in `app/features/identity/` (now used) and `app/features/mastery/placement.py`. |
| Current chapter and grade | `app/features/curriculum/selection.py` (`current_pack()`, `current_choice()`, cookie `slj_choice` set by `select_from_cookie`); browser side `app/web/static/js/choice.js` (`getChoice`, `setChoice`, `syncCookie`). |
| Content and items | `app/features/curriculum/models.py`: `AssessmentItem` (`role`, `group`, `variant`, `difficulty`, `answer`/`options`, `hints`, `misconceptions`, `check`), `Lesson.prerequisites` (lesson ids), `Concept.prerequisites` (text). Validator: `python -m app.features.curriculum.validate`. Content JSON: `content/cbse/class7/squares-cubes-exponents.json`, `content/cbse/class8/square-numbers.json`. |
| Grading | `app/features/practice/checker.py` `check_answer(item, response)`; `app/features/practice/service.py` `check`, `public_item`, `is_regular` (role "practice" and variant core/near/transfer). |
| Mastery | `app/features/mastery/engine.py` (`observations`, `lesson_mastery`), `rules.py` (`MasteryConfig`), `recommend.py` (`Recommendation`, `recommend_for`, `next_step`), `selection.py` (`plan_practice`, `_order`); HTTP shapes `ReportAttempt` and `MasteryRequest` in `app/api.py`, link helper `_href`. |
| Practice screen | `app/web/static/js/practice.js`: reads `?set=`, stores each set in `repo.data.practice.sets[id] = {sessionId, index, done, itemIds, reason, …}` and reloads it via `/api/practice/items?ids=…` (max 20 ids, role "practice" only today). |
| Progress storage | `app/web/static/js/repository.js` `LocalStorageProgressRepository` (`KEY`, `save()`, `addAttempt()`, `progressPayload()`). |
| Design tokens | `app/web/static/css/tokens.css`; components in `app.css` and `ui.js` (`h()`); `tests/test_app.py` forbids raw colours outside tokens and absolute asset URLs. |


## 2. Scope

In scope:
- Demo accounts: nickname + 4-digit PIN, sign up, log in, log out. Stored in **SQLite on the
  server**, with a **backup copy in the browser** that restores the account if the server's database
  was wiped (option B, chosen by Anish).
- Per-user progress: each account has its own progress, kept in the browser (as today) and synced to
  the server so it follows the user to another device while the server is up.
- Scripted profiling chat with quick-reply buttons and an optional typed answer; saved as "today's
  plan"; returning users are greeted with their last plan.
- Starting-point check: prerequisite skills + one question per core lesson, graded by code.
- Results: per-skill "Ready / Needs a little practice / Not yet", "Revise first" list, recommended
  starting lesson, and a personalised set of about 8 problems.
- Results feed the existing mastery engine and the Progress page.
- A guest path ("Continue without an account") that behaves exactly like today's app.

Out of scope (do not build): real accounts, email, passwords beyond the demo PIN, parental consent,
a permanent database, AI in the chat or the check, new chapters, analytics.

## 3. Changed decision (record in CLAUDE.md "Decided context" and HANDOFF.md)

MVP1 said "no sign-in". This adds a **demo-only** login for presentations, labelled "Demo login",
with no real personal data. It is not the pilot's account system: Phase 2 (accounts, guardian consent,
a permanent database) is still deferred. The empty `identity` domain is now used.

## 4. User journey

1. Open the site. Not signed in and not a guest → `/login`.
2. **Login page**: two tabs, "Log in" and "Create a demo account". Fields: nickname, 4-digit PIN.
   Note under the form: "Demo login. Use a made-up name, not your real full name. Your data is kept
   for this demo only." Link: "Continue without an account" (guest).
3. After sign-up (or the first login of the day) → `/welcome`, the chat (section 7).
4. Chat ends with "Shall we do a quick check to find the best place to start?" (9 short questions
   for Class 7, about 5 minutes; 12 for Class 8, about 6 minutes). Buttons: **Start the check** / **Skip for now** (skip → Home).
5. `/check`: one question per screen, a calm progress line ("Question 3 of 9", no timer). Each
   question has an **"I don't know yet"** button. No hints and no right/wrong feedback during the
   check: after answering, it just moves on ("Thanks, next one").
6. `/check/result`: "Here's your starting point" (section 9). Buttons: **Start my problems** (primary),
   **Go to the recommended lesson**, **Back to home**.
7. **My problems**: the existing practice screen with the personalised set (hints, feedback,
   misconception messages as today).
8. Home, Learn, Practice and Progress work as now, but for this user. The header shows the nickname
   and **Sign out**. Progress shows a "Starting point" card.
9. Returning later: log in → the chat greets them ("Welcome back, Riya. Last time you wanted to
   practise square roots for 20 minutes. Same plan today?") with **Yes, same plan** / **Something
   else**. They can retake the check from Progress ("Check my starting point again").

## 5. Data and storage

### 5.1 Server (SQLite, Python standard library `sqlite3`, no new dependency)

Path from `Settings.slj_db_path` (env `SLJ_DB_PATH`), default `data/slj-demo.sqlite3` (add
`data/*.sqlite3` to `.gitignore`; also add `SLJ_DB_PATH=` with a comment to `.env.example`).
Code: `app/features/identity/db.py` (connection per request, `PRAGMA foreign_keys=ON`). Create tables on startup if missing. Tests use a temp path.

```
users(id INTEGER PK, nickname TEXT, nickname_key TEXT UNIQUE,   -- key = lower-cased, trimmed
      pin_salt TEXT, pin_hash TEXT, created_at TEXT)
sessions(token_hash TEXT PK, user_id INT, created_at TEXT, expires_at TEXT)   -- 7 days
profiles(user_id INT PK, display_name TEXT, grade TEXT, chapter TEXT, updated_at TEXT)
day_plans(id INTEGER PK, user_id INT, created_at TEXT, goal TEXT, confidence TEXT,
          minutes INT, notes TEXT)              -- notes: optional typed text, max 200 chars
assessments(id INTEGER PK, user_id INT, chapter TEXT, grade TEXT, created_at TEXT,
            answers_json TEXT, result_json TEXT)
progress(user_id INT, chapter TEXT, grade TEXT, data_json TEXT, updated_at TEXT,
         PRIMARY KEY(user_id, chapter, grade))  -- the browser's progress blob, max 512 KB
```

Render's free plan wipes this file on every restart, deploy and sleep (after about 15 minutes with no
visitors). That is accepted for the demo, and the browser backup (5.2) covers it.

### 5.2 Browser

- `slj.accounts.v1`: a map from nickname key to a backup:
  `{nickname, pin_salt, pin_hash, profile, last_plan, last_assessment, updated_at}`. Written after
  sign-up, login and every profile, plan or assessment change. Never contains the PIN itself.
- `slj.session.v1`: `{nickname_key}` of who is signed in on this device (the real session is the
  cookie).
- Progress keys become per user: `slj.u.<nickname_key>.progress.v1.<chapter>.<grade>`. Guest mode
  keeps today's keys unchanged, so existing progress stays where it is. Change only the key logic in
  `repository.js` (`KEY`); keep the `ProgressRepository` interface.
- Sync: after each `save()`, debounce 2 s, then `PUT /api/me/progress/{chapter}/{grade}`. On login,
  `GET` it. If the server copy is newer (by `updated_at`), it replaces the local one; otherwise push
  the local one.

### 5.3 Restore flow (option B)

On login, the server answers `404 unknown_user` when the database was wiped. If this browser holds a
backup for that nickname, the page calls `POST /api/auth/restore` with the typed PIN and the backup.
The server checks the PIN against the backup's salt and hash; if it matches, it recreates the user,
profile, last plan and last assessment, starts a session and returns `201`. The page then pushes the
local progress up. The user sees only "Welcome back". If there is no backup: "We couldn't find that
nickname. Create a demo account?"

## 6. API (all JSON; routes in `app/api_identity.py`, prefix `/api`, logic in `app/features/identity/`)

| Method | Path | Body | Result |
|---|---|---|---|
| POST | `/api/auth/signup` | `{nickname, pin}` | 201 `{user, backup:{pin_salt,pin_hash}}`, sets cookie; 409 `nickname_taken`; 422 invalid |
| POST | `/api/auth/login` | `{nickname, pin}` | 200 `{user, backup}`; 401 `wrong_pin`; 404 `unknown_user`; 429 too many tries |
| POST | `/api/auth/restore` | `{nickname, pin, backup}` | 201 like signup; 401 if the PIN doesn't match the backup |
| POST | `/api/auth/logout` | – | 204, clears cookie and session |
| GET | `/api/me` | – | `{user, profile, last_plan, last_assessment}`; 401 if not signed in |
| PUT | `/api/me/profile` | `{display_name, grade, chapter}` | 200 |
| POST | `/api/me/plans` | `{goal, confidence, minutes, notes?}` | 201 |
| GET/PUT | `/api/me/progress/{chapter}/{grade}` | `{data, updated_at}` | 200 / 413 if over 512 KB |
| GET | `/api/check` | – (uses current chapter and grade) | `{items:[public items, no answers]}` |
| POST | `/api/check/submit` | `{answers:[{item_id, response, dont_know, time_ms}]}` | `{result}` (section 9), saved for the signed-in user |

Rules:
- Cookie `slj_session`: random `secrets.token_urlsafe(32)`, stored hashed (SHA-256), HttpOnly,
  SameSite=Lax, Secure when the request is HTTPS (proxy headers are already trusted), 7 days.
- PIN hash: `hashlib.pbkdf2_hmac("sha256", pin, salt, 200_000)` with a 16-byte random salt. Compare
  with `hmac.compare_digest`.
- Nickname: 2–20 characters, letters, digits and spaces; trimmed; case-insensitive unique.
  PIN: exactly 4 digits.
- Login rate limit: at most 5 wrong PINs per nickname per 5 minutes (in memory). Then "Too many tries.
  Wait a few minutes."
- Never log PINs, hashes, tokens or typed chat notes. Never send nickname or notes to the AI tutor.
- Grading in `/api/check/submit` uses the existing deterministic checker
  (`practice.service.check` / `checker.check_answer`), never the AI. `/api/check` returns items
  through `practice.service.public_item`, which already hides answers.

## 7. The chat (scripted, no AI)

Lives in `app/features/identity/chat.py` as data (steps, texts, buttons), served by
`GET /api/chat/script`, and rendered by `web/static/js/welcome.js`. The page shows a chat log
(`role="log"`, `aria-live="polite"`); SLJ's messages appear one by one (instant under reduced
motion). Every step has quick-reply buttons (at least 44 px, keyboard reachable) and, where marked, a
small "Or type…" box. Typed text is matched to a button by simple keywords; if nothing matches: "Thanks,
I've noted that." The text is stored only as `notes` (max 200 chars).

1. "Hi! I'm SLJ, your maths study buddy. Shall I call you **{nickname}**?" → [Yes] [Call me
   something else → small text field → display_name]
2. "Which class are you in?" → [Class 7] [Class 8] (sets the grade; Class 6 is not offered)
3. "What would you like to do today?" → [Learn something new] [Practise] [Revise] [Clear a doubt]
   [Get ready for a test] + typed
4. "We'll work on **Squares, cubes and exponents**." (the only chapter today; if more chapters are
   enabled later, show them as buttons) → [Sounds good]
5. "How do you feel about this topic?" → [It's new to me] [I know a little] [Fairly sure]
   [Very sure]
6. "How much time do you have?" → [10 minutes] [20 minutes] [30 minutes]
7. Summary: "Great, {name}: you'd like to {goal} for {minutes} minutes. Shall we do a quick check to
   find the best place to start? It's {9 or 12} short questions, about {5 or 6} minutes." →
   [Start the check] [Skip for now]

Returning user: step 0 "Welcome back, {name}. Last time: {goal}, {minutes} minutes, {lesson they were
on}. Same plan today?" → [Yes, same plan] (go to step 7) / [Something else] (step 3).

On finish: `PUT /api/me/profile`, `POST /api/me/plans`, update the browser backup, set the existing
chapter/grade choice (`choice.js`, cookie `slj_choice`) so the server picks the right content.

## 8. The check: content

### 8.1 New content: prerequisite skills (add to both chapter JSON files)

Add `prerequisite_skills` to the concept, and a new item role `"prerequisite"` whose `group` is the
skill id. **All prerequisite check questions are easy** (`difficulty: 1`, one step, short plain
wording, small numbers). Decided by Anish: **5 easy prerequisite questions for Class 7, and 6 for
Class 8** (inside his 5–7 range: Class 8 has one extra skill, factors).

Each skill has 1 or 2 check questions (`variant: "core"`, difficulty 1) and **4 practice questions**
(`variant: "near"`, difficulty 1–2, used in "My problems"). Every item needs hints (at least 2),
misconception rules where a common wrong answer exists, an explanation and `check` arithmetic facts,
as the validator already requires.

| Skill id | Title | Needed by (lesson ids) | Class 7 check questions | Class 8 check questions |
|---|---|---|---|---|
| `mult-facts` | Times tables | squares, square-roots | **2** (easy facts up to 12 × 12, e.g. 7 × 8) | **2** (easy facts up to 15 × 15, e.g. 12 × 11) |
| `area-tiles` | Area as unit tiles | squares | **2** (count the tiles in a small drawn rectangle; a 3 × 4 rectangle) | **1** (tiles in a 5 × 6 rectangle) |
| `repeated-mult` | Multiplying a number by itself again | cubes, exponents | **1** (2 × 2 × 2) | **1** (3 × 3 × 3) |
| `factors` (Class 8 only) | Factors and divisibility | prime-factors, pairing-roots | – | **2** (is 45 divisible by 5? which number is a factor of 12?) |
| **Total** | | | **5** | **6** |

New questions Anish (or a teacher) must maths-check before the demo: Class 7: 5 check + 12 practice
= **17**; Class 8: 6 check + 16 practice = **22**; **39 in total**. The `check` facts on each item are
also verified by the tests, but the wording and the "easy" level need a human look.

Model changes (`app/features/curriculum/models.py`): `ItemRole` adds `"prerequisite"`; new
`PrerequisiteSkill(id, title, plain_text, needed_by: list[str])`;
`Concept.prerequisite_skills: list[PrerequisiteSkill] = []`. The validator checks that `needed_by`
names real lessons, that each skill has 1 or 2 core items with difficulty 1 and at least 4 near items,
and that the core items per grade total 5 (Class 7) or 6 (Class 8). Regular practice sets must
not include `"prerequisite"` items (`practice.is_regular` filters them).

### 8.2 Topic part: one placement question per core lesson

Mark existing practice items with a new optional field `placement: true` (an author's choice of a
clear, difficulty-2, non-trap, non-flawed question):
- Grade 7: squares, square-roots, cubes, exponents (4 questions)
- Grade 8: squares, square-roots, prime-factors, estimating-roots, cubes, exponents (6 questions)

A placement question is then excluded from that learner's "My problems" set.

### 8.3 Check order and length

Prerequisite questions first (in skill order: times tables, area, repeated multiplication, factors),
then placement questions in lesson order. Every learner gets all of them (no skipping logic).

| | Easy prerequisite questions | Placement questions (unchanged) | Total | Time, at about 30 s each |
|---|---|---|---|---|
| Class 7 | 5 | 4 | **9** | about 4–5 minutes |
| Class 8 | 6 | 6 | **12** | about 6 minutes |

"I don't know yet": available on every question; it counts as not correct, is recorded with
`dont_know: true`, shows no message beyond "That's fine, let's keep going", and is treated in the
rules below exactly like a wrong answer (no extra penalty).

## 9. Results and recommendation (deterministic, `app/features/mastery/placement.py`)

Skill status (prerequisites). A skill has 1 or 2 easy questions; one answer alone never gives
"Not yet" (CLAUDE.md rule 8: never judge from a single wrong answer):

| Questions for the skill | All correct | Some correct | None correct (wrong or "I don't know yet") |
|---|---|---|---|
| 2 | **Ready** (2 of 2) | **Needs a little practice** (1 of 2) | **Not yet** (0 of 2) |
| 1 | **Ready** | – | **Needs a little practice** (never "Not yet") |

So "Not yet" is possible only for skills with 2 questions: Class 7 times tables and area; Class 8
times tables and factors.

Lesson status (one question each, so the wording never judges): correct → **Looks familiar**; wrong
or "I don't know yet" → **New for you**.

Recommended start (first rule that applies):
1. Any skill **Not yet** → "Start with a quick warm-up on {skill}". My problems begin with that
   skill's practice questions; the start lesson is then chosen by rules 3–4.
2. All placement questions correct → start at the chapter's last lesson's practice with harder
   questions ("You already know a lot. Let's stretch you.").
3. Otherwise the first lesson, in chapter order, that is **New for you**.
4. If that lesson's lesson-prerequisites (from content) include a lesson that is also **New for you**,
   start at the earliest such lesson instead.

The goal from the chat sets where the main button goes: Learn something new / Clear a doubt → the
lesson page (`/lesson/{id}`); Practise / Revise / Get ready for a test → My problems first. Confidence
only changes the wording (e.g. "very sure" + many New for you → "Let's make sure the basics are solid
first"), never the rules.

My problems (about 8, deterministic, no repeats, chosen in `placement.py`):
- up to 3 from weak skills (Not yet first, then Needs a little practice), using their `near` items
- the rest from the start lesson's regular practice items, difficulty 1–2, ending with one
  `transfer` item where one exists
- for rule 2: 8 items of difficulty 3 from the later lessons
- shorten to 5 when the plan says 10 minutes

Stored on the device as a practice set with the fixed id `my-start`
(`repo.data.practice.sets["my-start"] = {sessionId, index: 0, done: false, itemIds: problem_ids,
reason: result.message, strategy: "starting-point"}`) and opened with `/practice?set=my-start`.
`practice.js` must accept that id (title "My problems") without asking `/api/practice/plan` for a
new plan, and load it via the existing `/api/practice/items?ids=…` (allow role `"prerequisite"`
there; keep the 20-id limit). Practice attempts record `group` (the lesson or skill id) so mastery
works as now; for picking items, reuse `mastery/selection.py` `_order` so recently seen items go
last.

`result` JSON returned by `/api/check/submit` and saved:
```
{ "chapter", "grade", "created_at",
  "skills":  [{"id","title","status","correct","asked"}],
  "lessons": [{"id","title","status"}],
  "start":   {"lesson_id","title","reason","href"},
  "revise_first": [{"skill_id","title"}],
  "problem_ids": ["…"],
  "message": "one calm sentence" }
```

Mastery and Progress:
- Record each check answer in the browser repository (`repo.addAttempt`) as an attempt with
  `source: "assessment"` (add it to the `source` `Literal` in `ReportAttempt` in `app/api.py`, and
  make `engine.observations` treat it like a first-try practice answer) and `hints_used: 0`. Placement answers count as lesson evidence like a first-try
  practice answer; the existing rules already stop one answer from changing a state. Prerequisite
  answers are kept but don't count towards any lesson's mastery.
- Progress page: a "Starting point" card (date, skills with status, start lesson) and a "Check my
  starting point again" link. The report adds one line, e.g. "Started from Square roots after a quick
  check; times tables were ready."

Results screen layout: heading "Here's your starting point"; a "Ready to build on" list; a "Revise
first" list (only if any); "Where you stand in this chapter" (lesson list with Looks familiar / New for
you); a highlighted "Start here: {lesson}" card with the reason in one sentence; buttons. No
percentages, scores, ranks, confetti or sounds.

## 10. Screens, components and states

New templates: `login.html`, `welcome.html`, `check.html`, `check_result.html`, extending
`base.html`; new JS modules `auth.js`, `welcome.js`, `check.js`, `check-result.js`,
`account-backup.js`. Use the existing tokens and components only (no raw colours; a test enforces
this). Root-relative URLs only (`url_for(...).path`), as the tunnel/Render fix requires.

Header: when signed in, nickname + "Sign out"; when a guest, "Log in".
`/` with no session and no guest flag → `/login`. Guest flag: `slj.guest.v1` in local storage.

States to handle on every new screen: loading, offline ("You're offline. Your answers are saved on this
device and will sync later."), server error with Retry, session expired (back to `/login` with the
nickname filled in), empty states (no plan yet, no check yet).

Accessibility: every action works by keyboard and touch; visible focus; contrast at least 4.5:1;
targets at least 44 px; nothing on hover or drag; reduced motion respected; presentation mode
(existing Present button) enlarges the chat and check.

## 11. Tests (all existing tests must still pass: about 531)

Unit:
- PIN hashing and verification; nickname and PIN validation; sessions expire.
- Signup, login (wrong PIN, unknown user, rate limit), logout, restore (good PIN, bad PIN, no backup).
- Placement: the skill status table for 2-question skills (2, 1, 0 correct) and 1-question skills
  (right → Ready, wrong or "I don't know yet" → Needs a little practice, never Not yet); "I don't know
  yet" scores exactly like wrong; every recommendation rule, including the lesson-prerequisite step
  and the 10-minute shortening; the problem set has no repeats and excludes placement items.
- Content: the validator accepts the new skills and items; the check has exactly 5 easy
  (difficulty 1) prerequisite questions for Class 7 and 6 for Class 8, giving totals of 9 and 12 with
  the placement questions; every skill has 4 practice items; every new item's `check` facts are true;
  regular practice sets contain no prerequisite items.
- Progress sync: the newer copy wins; the size limit holds.

API: each endpoint's happy path and errors; `/api/check` never contains answers; cookies are HttpOnly.

End-to-end (Playwright, installed Chrome, laptop and iPad sizes):
1. Sign up → chat (buttons only) → check → result → My problems → answer one → Progress shows
   "Starting point".
2. The same with keyboard only.
3. Wipe the database file, log in again on the same browser → restored with progress.
4. Log in from a second browser context → the profile and progress appear.
5. Guest path: everything works as before, and old local progress is still there.
6. Pages contain no absolute http(s) asset links (reuse the existing test pattern).

Checks: `ruff check .`, `mypy app tests` (strict), `pytest -q`.

## 12. Acceptance criteria (demo ready)

- A new person can create a demo account, chat, take the check, see a clear starting point and solve
  personalised problems in under 10 minutes, on laptop and iPad, by touch, mouse or keyboard.
- Refreshing any page keeps the user signed in and keeps their answers.
- After the server sleeps or redeploys, logging in on the same device restores the account and its
  progress.
- Two accounts on one device keep separate progress.
- Nothing in the flow needs an AI provider; the tutor (mock, Claude, OpenAI or Groq) still works as before
  inside lessons and practice.
- No PIN, token or chat note is ever logged or sent to the AI; the page says "Demo login".
- All checks pass; the docs are updated (CLAUDE.md decision, HANDOFF.md, README "Run" pages list).

## 13. Build order (about 6–8 hours)

1. Storage and auth: `identity` domain (db, hashing, sessions), API, tests. (1.5 h)
2. Login page, header, guest path, per-user progress keys, sync, browser backup and restore. (1.5 h)
3. Chat: script data, API, page. (1 h)
4. Content: prerequisite skills and the 39 new easy items for both grades (Class 7: 17, Class 8:
   22); mark placement items; model and validator. (1.5 h)
5. Check and results: API, `placement.py` rules, pages, mastery attempts, Progress card. (1.5 h)
6. End-to-end tests, accessibility pass, docs, commit. Anish pushes; check the Render link. (1 h)

If time runs short, cut in this order: typed answers in the chat, the second-device sync (keep the
same-device restore).

## 14. Demo tips (for Anish)

- Open the Render link about 5 minutes before presenting and keep using it, so the server stays
  awake. Don't push changes just before presenting.
- Create demo users live, with made-up names (accounts from the day before will be gone from the
  server, but they restore on the same browser).
- Suggested demo: create "Riya" (Class 7, "Practise", "I know a little", 20 min) → answer two
  times-table questions wrong on purpose → the result recommends a warm-up, then Squares → solve two
  problems → open Progress.

## 15. Assumptions (confirmed or defaulted)

- English only; Classes 7 and 8; the one chapter, Squares, cubes and exponents.
- The chat is scripted (no AI) so it can't fail during the demo.
- Wording of skills and messages follows the Grade 7 plain-language rule (short sentences, no
  "perfect square", "factor" or "units digit" in Grade 7 text).
- No real student data, ever. This is a demo, not the pilot's account system.
