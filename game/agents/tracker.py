"""
The tracker reads each turn from the hunters' side: what did the player give away?

It only answers yes or no. How much each answer matters is decided in rules.py.
"""

from __future__ import annotations

from typing import Literal, Optional

from agents import Agent
from pydantic import BaseModel

from ..llm import agent_options, get_settings
from ..state import GameState


class HuntReport(BaseModel):
    """What one turn gave away, found out, or brought to an end."""

    seen_by_hunters: bool = False
    approached_hunters: bool = False
    made_noise: bool = False
    left_trail: bool = False
    covered_tracks: bool = False
    trace: Optional[str] = None
    evidence_found: Optional[str] = None
    ending_attempt: Literal["none", "exposed", "vanished", "deal"] = "none"


INSTRUCTIONS = """
You judge each turn of a text game about a fugitive, the player, from the side of the HUNTERS: the
agents chasing them. You get the player's ACTION and the NARRATION of what happened.

Answer true only if the narration shows it happened THIS turn. Most turns, most answers are false.

- seen_by_hunters: a hunter saw the player, spoke to them, fought them or chased them.
  False if hunters are merely nearby, outside the door, or seen by the player from hiding.
- approached_hunters: the player's ACTION was to confront, attack, rob, follow or talk to a hunter.
  False if the hunters came to the player.
- made_noise: the player did something loud enough to be heard streets away, such as a gunshot, a
  crash, an alarm or a shout. False for footsteps, crawling, whispering, doors and quiet work.
- left_trail: the player left a record the hunters can look up: they used a bank card, made a call,
  logged in, signed their real name, or the narration says a camera recorded them.
  False for talking to people, walking, taking a train, and hunters simply being close by.
- covered_tracks: the player deliberately hid their trail, such as destroying a phone, changing
  their appearance, laying a false trail, or losing someone who was following them.
  Merely hiding, waiting or walking quietly is false.
- trace: if seen_by_hunters, made_noise or left_trail is true, one short sentence saying what the hunters now know,
  including where it happened. Otherwise null.
- evidence_found: if the player now holds or has seen for themselves NEW proof of who is behind the hunt or what they have done,
  such as a document, recording or confession, a short name that says what it proves, such as
  "payment order signed by Hale". Being told something, suspicions, gear and broken objects are not proof. Otherwise null.
- ending_attempt: "exposed" if a journalist, editor or the public now has the player's evidence. It
  counts as soon as they take it, even if nothing is printed yet or hunters are closing in;
  "vanished" if the player left for good to start a new life; "deal" if the player and the
  billionaire agreed terms. Planning or talking about it is "none". Almost always "none".
""".strip()


def make_tracker() -> Agent:
    return Agent(
        name="Tracker Agent",
        instructions=INSTRUCTIONS,
        output_type=HuntReport,
        **agent_options(get_settings().referee_model, precise=True),
    )


def tracker_input(state: GameState, action: str, narration: str) -> str:
    return (
        f"EVIDENCE SO FAR: {state.evidence}\n"
        f"PLAYER WAS AT: {state.location or 'unknown'}\n\n"
        f"ACTION: {action}\n\n"
        f"NARRATION: {narration}"
    )
