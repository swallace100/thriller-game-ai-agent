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
    record: Literal["none", "card payment", "phone call", "login", "real name", "camera"] = "none"
    covered_tracks: bool = False
    trace: Optional[str] = None
    evidence_found: Optional[str] = None
    ending_attempt: Literal["none", "exposed", "vanished", "deal"] = "none"

    @property
    def left_trail(self) -> bool:
        return self.record != "none"


INSTRUCTIONS = """
You judge each turn of a text game about a fugitive, the player, from the side of the HUNTERS: the
agents chasing them. You get the player's ACTION and the NARRATION of what happened.

Answer true only if the narration shows it happened THIS turn. Most turns, most answers are false.

- seen_by_hunters: a hunter saw the player, spoke to them, fought them or chased them.
  False if hunters are merely nearby, outside the door, or seen by the player from hiding.
- approached_hunters: the player's ACTION was to confront, attack, rob, follow or talk to a hunter.
  False if the hunters came to the player.
- made_noise: the player did something loud enough to be heard streets away, such as a gunshot, a
  crash, an alarm or a shout. False for footsteps, crawling, whispering, doors and quiet work, and
  for sounds the player didn't make, such as sirens, engines, storms, voices or a power cut.
- record: a record the player left this turn that the hunters can look up later.
  "card payment": paid or withdrew money with a bank card. Cash leaves no record.
  "phone call": called or texted someone.
  "login": signed in to an account or a computer system.
  "real name": wrote their own real name on a form or register. A made-up name, or telling someone
    their name, doesn't count.
  "camera": the narration says a camera filmed them.
  "none": anything else. Almost always "none".
- covered_tracks: the player deliberately hid their trail, such as destroying a phone, changing
  their appearance, laying a false trail, or losing someone who was following them.
  Merely hiding, waiting or walking quietly is false.
- trace: if seen_by_hunters or made_noise is true, or there is a record, one short sentence saying what the hunters now know,
  including where it happened. Otherwise null.
- evidence_found: a short name for NEW proof the player found, took, copied or read this turn: a
  document, file, recording or signed confession that shows who is behind the hunt or what they have
  done, such as "payment order signed by Hale". Null if they were only told something, or found
  suspicions, gear or broken objects.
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
