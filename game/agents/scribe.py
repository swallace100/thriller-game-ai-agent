"""
The scribe keeps track of who is in the scene.
"""

from __future__ import annotations

from typing import List, Literal

from agents import Agent
from pydantic import BaseModel

from ..llm import agent_options, get_settings
from ..state import GameState


class Person(BaseModel):
    name: str
    role: str
    manner: str = ""
    wants: str = ""
    at_the_end: Literal["with the player", "elsewhere"] = "with the player"


class SceneReport(BaseModel):
    people: List[Person] = []


INSTRUCTIONS = """
You keep the cast list for a text thriller about a fugitive, the player. You get the KNOWN PEOPLE,
the player's ACTION and the NARRATION of what happened.

- people: the people who speak with the player or deal with them directly in the narration. Leave
  out: the player, the hunters and anyone working with them in the scene (agents, suits, guards,
  voices on radios), crowds, passers-by, and anyone only mentioned. Most scenes have nobody, or one
  person.
    name: for KNOWN PEOPLE, copy the name exactly. Otherwise the name the narration gives them. If it
      gives none, make up a first name; never write "Stranger" or "Unknown".
    role: what they are, in two to four words, such as "night-shift waitress".
    manner: how they talk and act, in a few words.
    wants: one ordinary thing they want tonight, in a few words.
    at_the_end: where they are when the narration stops. "elsewhere" if the player has walked away,
      driven off or gone somewhere new without them, or if they have left. "with the player" if they
      are still in the same place, or came along.
""".strip()


def make_scribe() -> Agent:
    return Agent(
        name="Scribe Agent",
        instructions=INSTRUCTIONS,
        output_type=SceneReport,
        **agent_options(get_settings().referee_model, precise=True),
    )


def scribe_input(state: GameState, action: str, narration: str) -> str:
    known = "\n".join(f"- {p.name}, {p.role}" for p in state.people) or "- nobody yet"
    return f"KNOWN PEOPLE:\n{known}\n\n" f"ACTION: {action}\n\n" f"NARRATION: {narration}"
