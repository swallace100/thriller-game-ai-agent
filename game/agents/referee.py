"""
The referee reads each turn after it is narrated and reports what changed.

Keeping this apart from the narrator matters most for small local models, which tell a
good story but often forget to call bookkeeping tools while doing it.
"""

from __future__ import annotations

from typing import List, Optional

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
    new_location: Optional[str] = None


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
- new_location: where the player is at the END of the turn, as a short name such as "rooftop",
  if that differs from LOCATION. Climbing, running, entering and leaving all count. Otherwise null.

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
        f"INVENTORY: {[i.name for i in state.items]}\n"
        f"INJURIES: {state.injuries}\n"
        f"LOCATION: {state.location or 'unknown'}\n\n"
        f"ACTION: {action}\n\n"
        f"NARRATION: {narration}"
    )


def apply_update(state: GameState, update: TurnUpdate) -> None:
    # Gains first, so an item grabbed and thrown in the same turn ends up gone
    for name in update.items_gained:
        state.add_item(name)
    for name in update.items_lost:
        state.remove_item(name)

    healed = {i.casefold() for i in update.injuries_healed}
    state.injuries = [i for i in state.injuries if i.casefold() not in healed]
    known = {i.casefold() for i in state.injuries}
    state.injuries += [i for i in update.injuries_gained if i.strip() and i.casefold() not in known]

    if update.new_location and update.new_location.strip():
        state.location = update.new_location.strip()
    if update.summary.strip():
        state.log(update.summary.strip())
