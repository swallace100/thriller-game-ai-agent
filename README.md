# Eternal Hunt

![Eternal Hunt](assets/EternalHuntTitle.png)

A text thriller you play by typing whatever you want to do.

It's 3:12 a.m. in Queens. You carry a gene that could let you live a thousand years, and a dying
billionaire has sent people to take it. Get out, find out who is behind it, and end the hunt
before they catch you.

![A game in progress: the story on the left, and heat, clues and people on the right](assets/screenshot.png)

## Start playing

You need [Python 3.13](https://www.python.org/downloads/) or newer and
[Git](https://git-scm.com/downloads).

### 1. Get the game

**Windows**

```powershell
git clone https://github.com/swallace100/thriller-game-ai-agent.git
cd thriller-game-ai-agent
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

**macOS or Linux**

```bash
git clone https://github.com/swallace100/thriller-game-ai-agent.git
cd thriller-game-ai-agent
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

On Ubuntu or Debian, if the third line fails, install the `venv` package it names and try again.

### 2. Choose an AI model

Create a file called `.env` in the game's folder, using one of these two options.

**Run it on your own computer.** Free and private, but you need a decent graphics card (it was
tested on one with 8 GB of memory). Install [Ollama](https://ollama.com/download), run
`ollama pull qwen3.5:9b` (a 6.6 GB download), and put this in `.env`:

```txt
LLM_PROVIDER=ollama
LLM_MODEL=qwen3.5:9b
```

**Use OpenAI.** No graphics card needed, but you pay OpenAI for what you use, and each turn makes
several requests. Create an [API key](https://platform.openai.com/api-keys) and put this in `.env`:

```txt
OPENAI_API_KEY=your-key-here
```

LM Studio and other OpenAI-compatible servers work too. See [.env.example](.env.example).

### 3. Play

**Windows**

```powershell
.venv\Scripts\python app_gradio.py
```

**macOS or Linux**

```bash
.venv/bin/python app_gradio.py
```

Open <http://127.0.0.1:7860> and type your first move. To stop, press Ctrl+C in the terminal. Your
game is saved after every turn, so you can come back to it in the same browser.

If something goes wrong, see [Troubleshooting](docs/DEVELOPMENT.md#troubleshooting).

## How to play

Type what you do in plain words: *I leave the phone and climb out of the window*, or *I tell the
waitress the truth and ask for help*. The panel beside the story keeps track of everything else.

**Stay ahead of the hunters.** Heat shows how close they are. It rises when you're seen, make noise,
leave a trail or stay in one place too long. It falls when you move on unseen or cover your tracks.
Your phone can be tracked, so lose it early. When heat is high, one mistake gets you cornered,
and your next move decides whether you get away.

**Solve the mystery.** Each game picks a villain and hides three pieces of evidence around New York.
Ask around, and leads go on your clue board. Then go and find the proof yourself.

**Be careful who you trust.** The people you talk to have secrets. Kindness and honesty win them
over, and they may share a lead or a safe way out. Some are paid to report you.

**Take risks, but not too many.** Dangerous actions depend on a dice roll. Injuries and high heat
make them harder, and a fourth injury ends the game.

There are three ways to win:

| Ending      | What it takes                                               |
| :---------- | :---------------------------------------------------------- |
| Expose them | Find all 3 pieces of evidence and get them to the press     |
| Vanish      | Reach turn 12, get heat down to 25, then leave for good     |
| Make a deal | Reach turn 8 with some evidence, then bargain for your life |

## How it works

The story is written by a team of AI agents built with the
[OpenAI Agents SDK](https://github.com/openai/openai-agents-python). One narrates. Others play the
people you meet, plan the hunters' next move, add twists, and keep track of what happened. The
Hunter agent only knows what you've given away, so it can't cheat.

Heat, dice, evidence and endings are decided by ordinary code.

There is also a Streamlit version: run `.venv\Scripts\streamlit run app_streamlit.py` on Windows,
or `.venv/bin/streamlit run app_streamlit.py` on macOS or Linux.

## Is AI a good storyteller?

Building this game was partly a way to find out. These notes come from playing it on a small local
model (`qwen3.5:9b`); a larger one may do better.

**What works**

- You can type anything, and the story goes along with it.
- Characters come alive from very little. Told only that a priest was a paid informant, the AI had
  him slip away "for prayer" shortly before an engine started idling outside.
- No two games are the same, and nobody had to write every branch.

**What doesn't**

- It can't keep a secret. Once it knew the villain's name, it had the player blurt it out.
- It sets things up and forgets to pay them off, like a "vital" file that never mattered again.
- It's a poor referee. It once decided that paying in cash left a digital trail.
- Every turn takes several model calls, so it is slower than an ordinary text game, and costs money
  on a paid service.

**The trade-off**

Each problem can be fixed with a rule, but every rule takes away some of the surprise that makes AI
worth using. With too few, the mystery has no answer and your choices don't matter. With too many,
you have an ordinary adventure game with fancier descriptions.

This game draws the line here: code decides what is true and what it costs you, and the AI decides
how it happens. The villain, the hiding places, people's secrets and the endings are fixed or drawn
at random by code. Who you meet, what they say and how a scene plays out are left to the AI. That
makes the game fair and possible to solve, but some of the wilder turns a story could have taken are
lost.

## Working on the code

[docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) covers setup, tests, settings and how a turn works. The
[notebook](notebooks/ThrillerGameAgent.ipynb) is the original prototype, kept for reference.
Pull requests are welcome; please run `make lint` and `make test` first.

## License

[MIT](LICENSE). The title image was made with ChatGPT.
