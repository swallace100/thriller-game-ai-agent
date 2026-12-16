"""
The referee reads each turn after it is narrated and reports what changed.

Keeping this apart from the narrator matters most for small local models, which tell a
good story but often forget to call bookkeeping tools while doing it.
"""

from __future__ import annotations

from typing import List, Literal, Optional

from agents import Agent
from pydantic import BaseModel

from ..llm import agent_options, get_settings
from ..state import GameState


class TurnUpdate(BaseModel):
    """What one turn changed for the player."""

    summary: str
    items_gained: List[str] = []
    items_lost: List[str] = []
    injuries_gained: List[str] = []
    injuries_healed: List[str] = []
    location: str = ""
    seen_by_hunters: bool = False
    made_noise: bool = False
    left_trail: bool = False
    covered_tracks: bool = False
    trace: Optional[str] = None
    evidence_found: Optional[str] = None
    ending_attempt: Literal["none", "exposed", "vanished", "deal"] = "none"


INSTRUCTIONS = """
You keep the records for a text game. Compare the player's state BEFORE the turn with the
player's ACTION and the NARRATION of what happened. The narration decides what really happened:
if an action failed, it changed nothing. Report only changes to the player, never other characters.

- summary: one short sentence saying what happened, in the past tense, starting with "You".
- items_gained: every item the player picked up, pocketed or was given that is not in INVENTORY.
  This includes belongings they already owned: if INVENTORY lacks "gloves" and the player puts
  gloves in a bag, gloves are gained. Not items the player only saw. Use short names.
- items_lost: every INVENTORY item the player threw, dropped, used up, gave away or had taken.
  Copy the name exactly as INVENTORY has it.
- injuries_gained: new physical injuries the narration describes. Fear and tiredness are not injuries.
- injuries_healed: INJURIES that were treated. Copy the name exactly as INJURIES has it.
- location: where the player is at the END of the turn, as a short name such as "rooftop".
  If they left LOCATION, even just out of a window or door, give the new place.
  If they are still in LOCATION, copy it exactly.


Then judge the turn from the HUNTERS' side. The hunters are the agents chasing the player.
Answer true only if the narration shows it happened THIS turn. Most turns, most answers are false.

- seen_by_hunters: a hunter saw the player, spoke to them, fought them or chased them.
  False if hunters are merely nearby, outside the door, or seen by the player from hiding.
- made_noise: the player did something loud enough to be heard streets away, such as a gunshot, a
  crash, an alarm or a shout. False for footsteps, crawling, whispering, doors and quiet work.
- left_trail: the player did something that can be traced, such as using a bank card, making a call,
  logging in, giving a real name, or being clearly seen by a camera or a witness who will talk.
- covered_tracks: the player deliberately hid their trail, such as destroying a phone, changing
  their appearance, laying a false trail, or losing someone who was following them.
  Merely hiding, waiting or walking quietly is false.
- trace: if any of the first three is true, one short sentence saying what the hunters now know,
  including where it happened. Otherwise null.
- evidence_found: if the player obtained NEW proof of who is behind the hunt or what they have done,
  such as a document, recording or confession, a short name that says what it proves, such as
  "payment order signed by Hale". Suspicions, gear and broken objects are not proof. Otherwise null.
- ending_attempt: "exposed" if the player got their evidence out to the press or the public;
  "vanished" if the player left for good to start a new life; "deal" if the player and the
  billionaire agreed terms. Planning or talking about it is "none". Almost always "none".

Use empty lists when nothing changed.
""".strip()


def make_referee() -> Agent:
    return Agent(
        name="Referee Agent",
        instructions=INSTRUCTIONS,
        output_type=TurnUpdate,
        **agent_options(get_settings().referee_model, precise=True),
    )


def referee_input(state: GameState, action: str, narration: str) -> str:
    return (
        f"EVIDENCE SO FAR: {state.evidence}\n"
        f"INVENTORY: {[i.name for i in state.items]}\n"
        f"INJURIES: {state.injuries}\n"
        f"LOCATION: {state.location or 'unknown'}\n\n"
        f"ACTION: {action}\n\n"
        f"NARRATION: {narration}"
    )


def apply_update(state: GameState, update: TurnUpdate) -> None:
    """Record what changed for the player. What it means for the hunt is up to rules.py."""
    # Gains first, so an item grabbed and thrown in the same turn ends up gone
    for name in update.items_gained:
        state.add_item(name)
    for name in update.items_lost:
        state.remove_item(name)

    healed = {i.casefold() for i in update.injuries_healed}
    state.injuries = [i for i in state.injuries if i.casefold() not in healed]
    known = {i.casefold() for i in state.injuries}
    state.injuries += [i for i in update.injuries_gained if i.strip() and i.casefold() not in known]

    if update.location.strip():
        state.location = update.location.strip()
    if update.summary.strip():
        state.log(update.summary.strip())
