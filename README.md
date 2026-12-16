# 🎭 Eternal Hunt: AI Agent-Powered Thriller Game

![Python](https://img.shields.io/badge/Python-3.13+-blue)
![OpenAI Agents](https://img.shields.io/badge/OpenAI-Agents-orange)
![Frameworks](https://img.shields.io/badge/FastAPI%20·%20Gradio%20·%20Streamlit-purple)
![Data Models](https://img.shields.io/badge/Pydantic%20·%20NumPy-lightblue)
![Dev Tools](https://img.shields.io/badge/Pytest%20·%20Ruff%20·%20Precommit-gray)
![License: MIT](https://img.shields.io/badge/License-MIT-green)
![Status](https://img.shields.io/badge/Status-Playable%20Prototype-yellow)

> A near-future **interactive text thriller** powered by an **AI Narrator Agent**.
> Type what you do — the world responds, logs evolve, and your inventory changes in real time.

![Eternal Hunt](assets/EternalHuntTitle.png)

<i>Generated using ChatGPT 5</i>

## 🚀 Features

- Conversational, AI-driven narrative
- Plays on OpenAI or on a local model (Ollama, LM Studio, any OpenAI-compatible server)
- A Hunter agent that plans the pursuit using only the clues you leave behind
- A new mystery every game: who is behind the hunt, and where the proof is hidden
- Characters with their own wants, memories and secrets. Some will help you; some will sell you out
- A Director agent that adds twists, and an Archivist agent that remembers long games
- Heat, dice rolls, evidence to find, and five endings
- A Tracker agent that spots what you gave away: noise, sightings, paper trails
- A referee agent tracks your inventory, injuries, location and log, shown beside the story
- Every player gets their own game, autosaved each turn and resumed on refresh
- Two UIs: Gradio (1-file, FastAPI routes) & Streamlit
- Shared UI polish (dark/light, intro seed, examples)
- Clean, testable, modular code

## 📁 Project Structure

```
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

## 🚀 Quickstart

Prefer Make? Great—everything below uses it. If you don’t have make, see manual commands in docs/DEVELOPMENT.md.

```bash
# one-time
make install         # create .venv and install deps
make pc-install      # set up pre-commit git hook

# run tests
make test            # or: make testv

# launch a UI
make run             # Gradio (http://127.0.0.1:7860)
# or
make streamlit       # Streamlit (http://localhost:8501)
```

### Environment

Copy `.env.example` to `.env` and fill in one of the options.

**OpenAI**

```txt
OPENAI_API_KEY=sk-...
```

**Local model with Ollama** (no API key, nothing leaves your machine)

```txt
LLM_PROVIDER=ollama
LLM_MODEL=qwen3.5:9b
```

LM Studio and other OpenAI-compatible servers work the same way; see `.env.example`.
Web research needs OpenAI, so local games run without it.

### 🎮 How to Play

Type actions in the chat:

- Look around
- Inventory
- Open the door
- Check phone
- Run outside

The narrator replies cinematically; the side panel keeps track of your heat, ways out,
clue board, the people you've met, location, inventory, injuries and log.

### 🔥 Surviving the hunt

- **Heat** shows how close the hunters are. Being seen, leaving a trail or making noise raises it.
  Moving on unseen and covering your tracks lowers it. Staying in one place lets them
  close in, and digging up evidence gets noticed. Hide for too long and they
  find a fresh lead, so when a way out opens, take it.
- **Your phone can be tracked.** Heat won't drop far until you get rid of it.
- At 100 heat you're **cornered**, and your next move decides whether you slip away or get caught.
- Risky actions roll dice. Injuries and high heat make them harder, and a fourth injury ends the run.

### 🕵️ Solving the mystery

Each game deals a different billionaire and company, and hides three pieces of evidence around
New York. Ask questions and search for answers: every lead you hear goes on the **clue board**.
Then go there and find the proof yourself. Hearing about it isn't enough.

### 🤝 People

Everyone you talk to has a secret. Honesty, kindness and help earn **trust**; threats and lies lose
it. Win someone over and they may give you a lead or a safe way out. But some people are paid to
report you, and if you stay around without winning them over, they'll make the call.

Ways to win:

| Ending        | What it takes                                                    |
| :------------ | :--------------------------------------------------------------- |
| Expose them   | Find 3 pieces of evidence, then get them to the press            |
| Vanish        | Survive to turn 12, get heat down to 25, then leave for good     |
| Make a deal   | Survive to turn 8 with some evidence, then bargain for your life |

## 🧠 Tech Stack

### Core

- Python 3.13+ — async-first architecture with type safety
- OpenAI Agents 0.3+ — dynamic narrator and reasoning layer
- Pydantic v2 + pydantic-settings — structured state & config validation
- NumPy 2.3+ — lightweight numerical utilities for agent memory and logs

### Web Frameworks

- FastAPI + Uvicorn — lightweight API backend (Gradio mode)
- Gradio 6+ — rapid UI prototyping, single-file web interface
- Streamlit 1.50+ — alternate UI for interactive storytelling

### Environment & Utilities

- python-dotenv — environment and key management
- pre-commit + ruff — formatting, linting, and code hygiene
- pytest — full test coverage with isolated agent stubs

## 🧪 Testing & Quality

```bash
make test      # run tests (autosets THRILLER_SAVE_PATH to a temp path)
make lint      # ruff
make fmt       # ruff --fix
make pc-run    # run pre-commit hooks across the repo
```

Tests stub the `agents` library to avoid network calls; runtime uses the real `openai-agents`.

## 📜 License

MIT — see the full text in this repository.

## 🤝 Contributing

PRs welcome! Run make pc-run and make test before opening a PR.
