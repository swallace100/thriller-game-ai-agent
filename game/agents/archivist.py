"""
The archivist folds old events into a short summary. Without it, long games outgrow a local
model's context window and the story silently loses its beginning.
"""

from __future__ import annotations

from agents import Agent

from ..llm import agent_options, get_settings
from ..state import GameState

ARCHIVE_EVERY = 8  # turns

INSTRUCTIONS = """
You keep the memory of a long story about a fugitive, the player. You get the SUMMARY so far and the
NEW EVENTS since. Write one updated summary that replaces both.

Keep what could matter later: names and who they are, promises and debts, what was hidden or left
behind and where, injuries, what the player has learned, and what they intend. Drop routine movement
and atmosphere. Say only what the events say: don't explain them, link them or guess motives.

Plain sentences, past tense, calling the player "you". At most 120 words. Write only the summary.
""".strip()


def make_archivist() -> Agent:
    return Agent(
        name="Archivist Agent",
        instructions=INSTRUCTIONS,
        **agent_options(get_settings().model),
    )


def archivist_input(state: GameState) -> str:
    events = "\n".join(f"- {e.entry}" for e in state.game_log[state.archived :])
    return f"SUMMARY: {state.chronicle or 'nothing yet'}\n\nNEW EVENTS:\n{events}"
