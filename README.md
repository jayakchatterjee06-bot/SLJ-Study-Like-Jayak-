# SLJ (Study Like Jayak)

Visual, adaptive maths learning for CBSE Classes 6 to 8. MVP1 prototype. See `CLAUDE.md` and `docs/`.

## Stack (Python)

- **Backend:** Python 3.11, FastAPI, Uvicorn. Holds the domain logic (grading, lesson state machine, tutor scope checks) and the tutor proxy, so the AI key stays on the server.
- **Frontend:** server-rendered Jinja2 pages plus plain JavaScript and SVG for the interactive models, with no build step. Progress is kept in the browser's local storage.
- **AI tutor:** Claude (`anthropic`), OpenAI or Groq (both through `httpx`), each used only inside its adapter behind a provider-neutral tutor port. `TUTOR_PROVIDER` chooses one; `mock` runs without a key.
- **Quality:** pytest, ruff (lint and format), mypy (strict).

## First-time setup

```bash
/opt/homebrew/bin/python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env   # then add the key of the provider you use to .env yourself
```

## Run

```bash
source .venv/bin/activate
uvicorn app.main:app --reload --port 8001
```

Open http://127.0.0.1:8001. Pages: `/` home, `/login`, `/welcome`, `/check`, `/check/result`, `/lesson`, `/practice`, `/progress`, `/components` (component reference), `/health`.

## Deploy to Render

`render.yaml` describes a free Render web service (a demo for invited adults only: no real student data, see `CLAUDE.md`).

1. Push this repository to GitHub.
2. In Render: New → Blueprint, connect the GitHub repository and apply `render.yaml`.
3. When asked for `ANTHROPIC_API_KEY`, `OPENAI_API_KEY` and `GROQ_API_KEY`, paste the key of the provider you want (leave the others, or all of them, empty; with no key the tutor runs in mock demo mode). Keys are stored only in Render, never in git.
4. Set `TUTOR_PROVIDER` to `claude`, `openai` or `groq` in the service's Environment tab. Each provider bills or limits use on its own terms.

Every push to the connected branch redeploys. The free plan sleeps after about 15 minutes without visitors, so the first visit after that takes up to a minute. Progress is saved in each browser per address, so it is not shared with a local or forwarded copy.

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

Phase 0 (foundations) and Phase 1 (square-numbers slice) are built:

- **Learn** (`/learn`): a path of short lessons. Each follows Explore, Predict, Interact, Explain, Apply, Reflect and has its own picture to play with: squares (tile grid), square roots (tiles into a square), prime factorisation (factor-tree builder), roots by pairing (pairing board) making a perfect square (multiply or divide board), estimating roots and what to add or subtract (number-line board), long division for big roots and decimals (step-by-step helper, with the steps computed on the server from exact arithmetic) story sums (a decoder: what is asked, which tool, then the steps), patterns and shortcuts (a lab for odd sums, last digits and gaps), cubes and cube roots (an isometric cube builder and prime triples) and exponents and powers (a power ladder and a same-base solver). The Explain step teaches the theory with worked examples, shortcuts, warnings and illustrations. Stage rules are a server-side state machine. All eleven lessons in this chapter are built. Questions for a lesson that is not built yet would stay hidden until it exists.
- **Practice** (`/practice`): one set per lesson (69 questions) at NCERT Class 8 level, with a link back to the lesson after a wrong answer, deterministic checking, misconception-aware feedback, staged hints, a worked explanation, and an authored explanation after every answer. Harder questions also ask "how are you thinking about this?" (optional) and compare the plan with a better method.
- **Tutor**: topic-scoped. Scope is checked in code before the model is called, and every reply is checked for wrong arithmetic and leaked answers. `TUTOR_PROVIDER=mock` is a labelled demo; `claude` uses the Anthropic API (default model `claude-sonnet-5-5`, with `claude-sonnet-5` as a fallback when busy); `openai` (default `gpt-5-mini`) and `groq` (default `openai/gpt-oss-120b`) use those providers, each with its own fallback model. Harder in-scope questions, such as why a negative times a negative is positive, are answered from authored notes in `content/`, and a wrong arithmetic claim from the model is replaced by the note.
- **Progress** (`/progress`): learning curve (first-try accuracy per practice set) and a short written report. Saved in this browser; a signed-in demo account also keeps a copy on the server. Also shows the starting-point result.

Not built yet (later phases): accounts and consent, adaptive mastery, thinking-path coaching, trap and flawed questions, memory-linked questions. Content is a draft and has not been reviewed by a teacher.

Run the browser tests with `pytest tests/e2e` (needs Google Chrome installed).

Content source: NCERT Class 8 mathematics, Chapter 6 (the 2008 edition reprinted for 2019-20). The current CBSE book (Ganita Prakash) arranges these topics differently, so the chapter mapping still needs a teacher's review.
