"""
The referee reads each turn after it is narrated and records what changed for the player.

Keeping this apart from the narrator matters most for small local models, which tell a
good story but often forget to call bookkeeping tools while doing it. For the same reason it
gives a verdict on every item instead of listing changes: asked only "what changed?", small
models skip things.
"""

from __future__ import annotations

from typing import List, Literal

from agents import Agent
from pydantic import BaseModel

from ..llm import agent_options, get_settings
from ..state import GameState


class ItemReport(BaseModel):
    name: str
    after_turn: Literal["carried", "gone", "not_obtained"]


class PlayerReport(BaseModel):
    """Where one turn left the player."""

    summary: str
    location: str = ""
    items: List[ItemReport] = []
    injuries_gained: List[str] = []
    injuries_healed: List[str] = []


INSTRUCTIONS = """
You keep the records for a text game: what the player carries, their injuries and where they are.
You get the player's state BEFORE the turn, the player's ACTION, and the NARRATION of what happened.

What the player says in ACTION happened, unless NARRATION shows it failing. NARRATION often leaves
out small things; that does not undo them. Never report on other characters.

- summary: one short sentence saying what happened, in the past tense, starting with "You".
- location: where the player is at the END of the turn, as a short name such as "rooftop". Follow
  ACTION when NARRATION is unclear. If they left LOCATION, even just out of a window or door, or off
  a vehicle, give the new place. If they are still there, copy LOCATION exactly.
- items: go through ACTION word by word, then INVENTORY, then NARRATION. Give one entry for every
  portable object the player takes, packs, puts on, buys, is handed, uses, leaves or loses, and one
  for every item in INVENTORY. Never merge two objects into one entry. For INVENTORY items, copy the
  name exactly. Skip furniture, vehicles, and objects the player only sees. For each, after_turn is:
    "carried": the player has it with them now. Their own belongings count.
    "gone": it was left behind, hidden somewhere, dropped, thrown, destroyed, used up, given away
      or taken. INVENTORY items that nothing happened to are "carried".
    "not_obtained": the player tried to get it and NARRATION shows they failed.
- injuries_gained: new physical injuries NARRATION describes. Fear and tiredness are not injuries.
- injuries_healed: INJURIES that were treated. Copy the name exactly as INJURIES has it.

Example: INVENTORY ['map'], ACTION "I pack my gloves and torch and leave the map on the desk" gives
items gloves: carried, torch: carried, map: gone.
""".strip()


def make_referee() -> Agent:
    return Agent(
        name="Referee Agent",
        instructions=INSTRUCTIONS,
        output_type=PlayerReport,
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


def apply_report(state: GameState, report: PlayerReport) -> None:
    """Record what changed for the player. What it means for the hunt is up to rules.py."""
    for item in report.items:
        if item.after_turn == "gone":
            state.remove_item(item.name)
    for item in report.items:
        if item.after_turn == "carried":
            state.add_item(item.name)

    healed = {i.casefold() for i in report.injuries_healed}
    state.injuries = [i for i in state.injuries if i.casefold() not in healed]
    known = {i.casefold() for i in state.injuries}
    state.injuries += [i for i in report.injuries_gained if i.strip() and i.casefold() not in known]

    if report.location.strip():
        state.location = report.location.strip()
    if report.summary.strip():
        state.log(report.summary.strip())
