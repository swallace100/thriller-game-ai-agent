"""
Plays the people the player meets. Each has a want, a secret and a memory of their own, and
knows nothing beyond that. What the secret is, and when it comes out, is decided in story.py.
"""

from __future__ import annotations

from typing import Literal

from agents import Agent
from pydantic import BaseModel

from ..llm import agent_options, get_settings
from ..state import GameState
from ..story import MEMORIES, SECRETS, Character, moment, next_clue


def _secret_direction(state: GameState, person: Character) -> str:
    """What the character does with their secret this turn."""
    now = moment(person)
    if now == "betray":
        return (
            "You have decided to report the player to the hunters, right now. Make an excuse and "
            "slip away to make the call. Do not admit it, but let one small thing look wrong."
        )
    if now != "tell":
        return "Keep your secret. You may seem to be holding something back, nothing more."
    if person.secret == "helper":
        return (
            "You have decided to trust the player. Offer them your safe way out now, and say how."
        )
    confession = (
        "Admit that the hunters pay you, and that you won't call them. "
        if person.secret == "informant"
        else ""
    )
    clue = next_clue(state)
    fact = clue.hint if clue else f"{state.case.villain} is behind the hunt."
    return (
        f"You have decided to trust the player. {confession}Tell them this, clearly, now ('you' in it "
        f"is the player): {fact}"
    )


def make_character(state: GameState, person: Character) -> Agent:
    memory = "\n".join(f"- {m}" for m in person.memory[-MEMORIES:]) or "- You have only just met."
    return Agent(
        name="Character Agent",
        instructions=f"""
You are {person.name}, {person.role}, a person in a thriller. You are not the narrator, and you
know only what is written here.

Your manner: {person.manner or "guarded"}
What you want: {person.wants or "to get through the night"}
Your secret: {SECRETS[person.secret]}
This turn: {_secret_direction(state, person)}

What you remember of the player:
{memory}

The player has just done something in front of you. React as this person would.

Write one or two sentences about what {person.name} says and does, quoting their words. Write
"{person.name}" for yourself and "the player" for the player. Never decide what the player does.
""".strip(),
        **agent_options(get_settings().model),
    )


class Treatment(BaseModel):
    treatment: Literal["kind", "neutral", "harsh"]


TREATMENT_INSTRUCTIONS = """
In a text thriller, the player has typed an action towards another person. Say how it treats them.

- "kind": gives, helps, comforts, thanks, apologizes, protects, pays, or opens up to
  them, such as telling the truth about why they are running.
- "harsh": threatens, insults, shouts, orders, shoves, robs, hurts, uses or tries to deceive them.
- "neutral": everything else, such as asking a question, looking around, moving, waiting, eating or
  resting.
""".strip()


def make_treatment_judge() -> Agent:
    """
    Decides whether the player earned or lost trust. It sees only the action: asked the same thing,
    the character (or anyone who has read the scene) just reports how tense the scene is.
    """
    return Agent(
        name="Treatment Agent",
        instructions=TREATMENT_INSTRUCTIONS,
        output_type=Treatment,
        **agent_options(get_settings().referee_model, precise=True),
    )
