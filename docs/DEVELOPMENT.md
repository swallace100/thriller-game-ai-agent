# Eternal Hunt — Development Guide

This doc covers local setup, commands, and common fixes for running the **Eternal Hunt: AI Agent Powered Game** apps (Gradio & Streamlit) and tests.

---

## Prerequisites

- **Python** 3.13. Verify with:
  - PowerShell (Windows): `python -V`
  - macOS/Linux: `python3 -V`
- **Make** (optional on Windows; we use it to call the venv tools)
  - If `make` isn’t available on Windows, you can run the commands shown in the “What `make` does” notes.

> **Model:** copy `.env.example` to `.env` and set either an OpenAI key or a local model.

---

## Quickstart

To just play, follow the README. This is the setup for working on the code.

```bash
# one-time
make install         # create venv and install deps
make pc-install      # install pre-commit and set up the git hook

# run pre-commit hooks against the repo
make pc-run

# run tests
make test

# Gradio UI
make run

# Streamlit UI
make streamlit
```

Gradio defaults to http://127.0.0.1:7860 and Streamlit to http://localhost:8501.

## Make targets (reference)

| Target               |                            What it does                             |
| :------------------- | :-----------------------------------------------------------------: |
| `make venv`          |                  Create .venv virtual environment.                  |
| `make install`       | Upgrade pip, install requirements\*.txt, optional editable install. |
| `make dev`           |                         Alias for install.                          |
| `make install-tools` |   Ensure pytest/ruff/black/pre-commit are installed in the venv.    |
| `make test`          |            Run tests quietly (sets THRILLER_SAVE_PATH).             |
| `make testv`         |                        Run tests verbosely.                         |
| `make cov`           |            Coverage run (installs coverage if missing).             |
| `make lint`          |                             Ruff check.                             |
| `make fmt`           |                              Ruff fix.                              |
| `make typecheck`     |                 (If you add mypy) run type checks.                  |
| `make run`           |                 Launch Gradio app (app_gradio.py).                  |
| `make streamlit`     |              Launch Streamlit app (app_streamlit.py).               |
| `make reset-state`   |                    Delete the default save file.                    |
| `make pc-install`    |                    Install pre-commit git hook.                     |
| `make pc-run`        |                       Run hooks on all files.                       |
| `make pc-update`     |                        Update hook versions.                        |
| `make clean`         |                   Remove caches/build artifacts.                    |

Windows note: If you see errors like THRILLER_SAVE_PATH is not recognized, use the provided Makefile.win approach (the Makefile already branches to PowerShell-compatible syntax).

## Configuration

Most app/UI constants live in game/config.py.

### Environment variables

Copy `.env.example` to `.env`. `resources/openaiApiKey.env` is still read too.

| Variable               | Meaning                                                                          |
| :--------------------- | :------------------------------------------------------------------------------- |
| `OPENAI_API_KEY`       | Required when the provider is `openai`.                                          |
| `LLM_PROVIDER`         | `openai` (default), `ollama`, `lmstudio` or `custom`.                            |
| `LLM_MODEL`            | Required for local models. For OpenAI, unset means the Agents SDK's default.     |
| `LLM_BASE_URL`         | Required for `custom`; overrides the default address of the others.              |
| `LLM_API_KEY`          | Only if a non-OpenAI server needs one.                                           |
| `LLM_REFEREE_MODEL`    | A different model for the referee, tracker, scribe and treatment agents.         |
| `LLM_REASONING_EFFORT` | Defaults to `none` for Ollama, because hidden thinking makes turns much slower.  |
| `THRILLER_SAVE_DIR`    | Where players' games are saved. Defaults to `saves/`.                            |
| `THRILLER_SAVE_PATH`   | Save file for `engine.respond_narrator`, the script and notebook entry point.    |
| `PORT`                 | Gradio port. Defaults to 7860.                                                   |

### Local model tips

- The model must support structured output (JSON schema), which the referee relies on.
- Each turn sends only the last few turns, a summary and the recent log (`HISTORY_TURNS` and
  `LOG_ENTRIES` in `game/config.py`). At turn 20 that was about 2,700 tokens, which fits Ollama's
  default 4,096. If a model forgets recent events, raise the server's context window
  (for Ollama, `OLLAMA_CONTEXT_LENGTH=8192`).

## How a turn works

**Narrate**

1. `rules.roll` rolls the dice. If the player is cornered, this decides whether they are caught.
2. If someone is with the player, a character agent says how they react. Their secret, and whether
   it comes out this turn, is decided in `story.py`.
3. The narrator gets the story, the player's state, recent turns and secret directions (the dice,
   the character's reaction, the hunters, the Director's twist, where proof can be found, which
   endings are open), and writes the scene. The UI shows it straight away.

**Resolve**, while the player reads

4. Up to four agents report side by side. The referee returns a `PlayerReport`: a verdict on every
   item, plus injuries and location. The tracker returns a `HuntReport`: yes/no answers about what
   the player gave away. The scribe returns a `SceneReport`: who is in the scene. The treatment
   agent says whether the player was kind or harsh to the person they are with.
5. `rules.py` and `story.py` turn that into heat, trust, clues, evidence and endings. If the story
   ended, an epilogue is added.
6. Otherwise the Hunter plans its next move. Every few turns the Director also plans a twist, and
   the Archivist folds old log entries into `state.chronicle`.
7. The game is saved.

If the narrator fails, nothing changes and the player can retry. If any other agent fails, the story
continues without it and a warning is logged. If the player leaves after reading the scene, the
turn still counts.

### Design rules worth keeping

- **Agents describe, code decides.** Models answered "was the player seen?" reliably but rated
  danger badly, so every number lives in `rules.py`. Change the constants there to tune difficulty.
- **Ask for a verdict on every item, not for changes.** Asked "what changed?", a 9B model missed
  items in about one turn in six. Asked to judge each item in turn, it got nearly all of them right.
- **The Hunter must not cheat.** It sees only `leads` and `last_known_location`, which
  `GameSession._add_leads` fills in when the player gives something away. Don't pass it anything else.

- **Give a judge only what it should judge.** Asked how it felt about the player, a character just
  echoed how tense the scene was (68% right). An agent that sees only the player's action was right
  44 times out of 47.
- **Check claims in code when you can.** A clue is learned when the scene names its part of town, and
  proof counts only where the case put it. Agents marked clues nobody had mentioned.
- **Ask which, not whether.** Asked "did the player leave a trail?", the tracker said yes to paying
  cash. Asked to pick the kind of record from a list, it stopped inventing them.
- **Tell the narrator only what this scene needs.** Given every hiding place and "if the player
  searches", it put proof in random cars and let most searches find nothing. Now code decides when a
  search earns a lead (`story.earns_lead`) and mentions proof only where it is. Anything invented
  that still looks like proof is kept in `state.false_find`, and the next scene explains it away.
- **Only a mistake corners the player.** Heat stops at 99 unless the player was seen, made noise,
  left a record or was betrayed that turn, so a quiet scene never ends in an ambush.
- **Don't tell the narrator what the player mustn't know yet.** Given the villain's name, it had the
  player blurt it out on turn 6.

## Project layout (high level)

```bash
.
├─ app_gradio.py             # Gradio web app (with manifest/robots/sitemap routes)
├─ app_streamlit.py          # Streamlit web app
├─ game/
│  ├─ config.py              # Names, URLs, example commands, env loading
│  ├─ llm.py                 # Model provider settings (OpenAI, Ollama, LM Studio, custom)
│  ├─ content.py             # Story text + NARRATOR_INTRO
│  ├─ state.py               # GameState + save/load helpers
│  ├─ tools.py               # Research tool for the narrator
│  ├─ rules.py               # Heat, dice, evidence and endings (plain code, no AI)
│  ├─ story.py               # The case, characters' secrets and the acts (plain code, no AI)
│  ├─ engine.py              # GameSession: plays a turn from dice to save
│  ├─ runtime.py             # Shared event loop for agent calls
│  ├─ router.py              # Finds each player's game for the UIs
│  ├─ ui_shared.py           # Shared CSS/HTML helpers for both UIs
│  └─ agents/
│     ├─ narrator.py         # Tells the story
│     ├─ character.py        # Plays the people you meet, and judges how you treat them
│     ├─ referee.py          # Records items, injuries and location
│     ├─ tracker.py          # Spots what the player gave away to the hunters
│     ├─ scribe.py           # Keeps track of who is in the scene
│     ├─ hunter.py           # Plans the pursuit from what the hunters know
│     ├─ director.py         # Plans the next twist to keep the pace up
│     ├─ archivist.py        # Sums up old events so long games fit in memory
│     └─ web_research.py     # Looks up real-world facts (OpenAI only)
├─ assets/                   # sample runs, favicon, etc.
├─ docs/
│  └─ DEVELOPMENT.md         # Dev setup, commands, troubleshooting
├─ tests/                    # pytest suite + fixtures
├─ requirements.txt          # runtime deps
├─ requirements-dev.txt      # test/lint/dev deps (optional)
└─ .pre-commit-config.yaml   # formatting/lint hooks

```

## Running without make (manual commands)

Create & use the venv

- Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

- macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

### Run apps

```bash
# Gradio
python app_gradio.py

# Streamlit
streamlit run app_streamlit.py
```

## Testing

```bash
make test # quick
make testv # verbose
make cov # with coverage
```

Behind the scenes we set THRILLER_SAVE_PATH so tests write to a temp path.
Fixtures also supply a fake agents module so the suite doesn’t need network/model calls.

GitHub runs the lint check and tests on Linux and Windows for every pull request and every push to
`main` (`.github/workflows/tests.yml`). It also checks that both apps load with the real Agents SDK.

## Code quality

```bash
make lint # ruff
make fmt # ruff --fix and black
make pc-run # pre-commit hooks on entire repo
```

Add more hooks in .pre-commit-config.yaml as you like (black, ruff, mypy, etc.).

## Troubleshooting

### “No module named game”

Run from the repo root (so Python sees the package), e.g. python app_gradio.py.

### “Couldn't reach the model server”

Start it (`ollama serve`, or the server tab in LM Studio) and check `LLM_BASE_URL`.

### White/washed-out text in dark mode

We ship a dark-mode CSS override in game/ui_shared.py (GRADIO_CSS & STREAMLIT_CSS).
Hard refresh after changes: Ctrl/Cmd + Shift + R.

### Binary wheels fail to import (numpy, Pillow, orjson, \_brotli)

Upgrade pip, then reinstall those packages without cache:

```bash
python -m pip install -U pip
pip install --no-cache-dir --only-binary=:all: numpy pillow orjson brotli
```

### Pydantic / pydantic-core mismatch

Reinstall pydantic and let it pick the matching core:

```bash
pip install --no-cache-dir --force-reinstall pydantic
```

### Reset state / clean run

```bash
make reset-state
```

## Security/Keys

- Never commit .env or keys.
- The game reads OPENAI_API_KEY from .env or resources/openaiApiKey.env.
- Pre-commit has a “detect-private-key” hook enabled by default.

## Release checklist

- `make pc-run` (clean lints)
- `make test`
- Verify both UIs:
  - Intro message seeds correctly
  - Saves occur in THRILLER_SAVE_DIR, and a refresh resumes the game
  - No tool-call chatter in output (engine scrubber active)
  - Update APP_VERSION in game/config.py if needed
