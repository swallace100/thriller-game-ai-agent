"""
The director watches the pace and plans the next beat, so the story builds instead of drifting.
"""

from __future__ import annotations

from agents import Agent
from pydantic import BaseModel

from ..llm import agent_options, get_settings
from ..state import GameState
from ..story import ACT_GOALS, act, wanted_beat


class Beat(BaseModel):
    beat: str


INSTRUCTIONS = """
You direct a text thriller about a fugitive, the player. You plan one thing that will happen TO the
player in the next scene, to keep the story moving. The narrator will act it out.

- Fit the KIND OF SCENE WANTED and the GOAL of this act.
- Build on what is already in the story: a person, an object, a promise, a loose end. Something
  the player did earlier coming back is better than something new.
- Make it concrete and playable where the player is now. It must leave the player a choice.
- Do not repeat the last beat. Do not capture or badly hurt the player. Do not reveal who is
  behind the hunt, hand the player proof or take proof away. Do not invent names.

- Keep it real and plain: people, weather, money, trains, doors. No gadgets, hidden devices, secret
  compartments, codes or messages from nowhere.

beat: one plain sentence of at most 30 words, saying only what happens. No dialogue.
""".strip()


def make_director() -> Agent:
    return Agent(
        name="Director Agent",
        instructions=INSTRUCTIONS,
        output_type=Beat,
        **agent_options(get_settings().model),
    )


def director_input(state: GameState) -> str:
    number, title = act(state)
    recent = "\n".join(f"- {e.entry}" for e in state.game_log[-6:]) or "- nothing yet"
    people = "\n".join(f"- {p.name}, {p.role}" for p in state.people[-4:]) or "- nobody"
    return (
        f"ACT {number}, {title}. GOAL: {ACT_GOALS[number]}\n"
        f"KIND OF SCENE WANTED: {wanted_beat(state)}\n\n"
        f"STORY SO FAR: {state.chronicle or 'It has only just begun.'}\n"
        f"LATELY:\n{recent}\n\n"
        f"PEOPLE MET:\n{people}\n"
        f"PLAYER IS AT: {state.location}\n"
        f"CARRYING: {', '.join(i.name for i in state.items) or 'nothing'}\n"
        f"LAST BEAT: {state.last_beat or 'none'}"
    )
