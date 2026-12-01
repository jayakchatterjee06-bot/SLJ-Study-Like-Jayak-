# SLJ (Study Like Jayak)

Visual, adaptive maths learning for CBSE Classes 6 to 8. MVP1 prototype. See `CLAUDE.md` and `docs/`.

## Stack (Python)

- **Backend:** Python 3.11, FastAPI, Uvicorn. Holds the domain logic (grading, lesson state machine, tutor scope checks) and the tutor proxy, so the Gemini key stays on the server.
- **Frontend:** server-rendered Jinja2 pages plus plain JavaScript and SVG for the interactive models, with no build step. Progress is kept in the browser's local storage.
- **AI tutor:** `google-genai`, used only inside a Gemini adapter behind a provider-neutral tutor port. `TUTOR_PROVIDER=mock` runs without a key.
- **Quality:** pytest, ruff (lint and format), mypy (strict).

## First-time setup

```bash
/opt/homebrew/bin/python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env   # then add your Gemini key to .env yourself
```

## Run

```bash
source .venv/bin/activate
uvicorn app.main:app --reload --port 8001
```

Open http://127.0.0.1:8001. Pages: `/` home, `/lesson`, `/practice`, `/progress`, `/components` (component reference), `/health`.

## Checks

```bash
ruff check . && ruff format --check . && mypy app tests && pytest
python -m app.features.curriculum.validate   # validates everything in content/
```

## Layout

- `app/main.py`, `app/config.py`: app entry point and typed settings
- `app/features/<domain>/`: curriculum, lesson_runtime, interactive_models, practice, tutor, mastery, session_memory, reports, identity
- `app/web/templates`, `app/web/static`: pages and shared UI states; `css/tokens.css` is the only file with raw colours; JS/SVG interactives arrive in Phase 1
- `content/`: versioned authored content, outside app code
- `tests/`: tests
- `docs/`: spec, design references, plan (`docs/archive/` holds the older copies that were in this folder)

## Status

Phase 0 (foundations) is built: design tokens, presentation view, base components, app shell with loading, empty, error, offline and AI-unavailable states, content schema with validation and one square-numbers sample (draft, not teacher-reviewed). Lessons, practice, tutor and progress are Phase 1 and are not built.
