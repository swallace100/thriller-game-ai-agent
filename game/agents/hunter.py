"""
The hunter plans the pursuit. It is told only what the hunters could have learned: the leads
the player left behind, never the player's real position.
"""

from __future__ import annotations

from agents import Agent
from pydantic import BaseModel

from ..llm import agent_options, get_settings
from ..rules import heat_label
from ..state import GameState

LEADS_KEPT = 6


class HunterMove(BaseModel):
    """What the hunters do next."""

    plan: str
    sign: str


INSTRUCTIONS = """
You command the private agents hunting a fugitive for a dying billionaire. The fugitive must be
taken alive, quietly, without police. Your people are professionals with money, vans, hacked
cameras and paid informants, but they are not magic.

You know ONLY what is in LEADS and LAST KNOWN LOCATION. Never assume you know anything else.
React to the newest lead. If the leads are old or thin, guess, spread out, and risk being wrong.
Do not repeat your PREVIOUS PLAN: press it further or change it.

The hunters are YOUR agents; they work together and never act against each other. Write about
"the fugitive" in the third person.

- plan: one sentence. What your agents do next, and where.
- sign: one sentence. Something small the fugitive could notice if your agents got near them, such
  as a sound, a vehicle, a voice or a stranger. Do not say the fugitive is caught or hurt.
""".strip()


def make_hunter() -> Agent:
    return Agent(
        name="Hunter Agent",
        instructions=INSTRUCTIONS,
        output_type=HunterMove,
        **agent_options(get_settings().model),
    )


def hunter_input(state: GameState) -> str:
    leads = "\n".join(f"- {lead}" for lead in state.leads[-LEADS_KEPT:])
    return (
        f"LEADS, oldest first:\n{leads}\n\n"
        f"LAST KNOWN LOCATION: {state.last_known_location}\n"
        f"HOW CLOSE YOU ARE: {heat_label(state.heat)}\n"
        f"PREVIOUS PLAN: {state.hunter_plan or 'none'}"
    )
