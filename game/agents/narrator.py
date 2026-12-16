from __future__ import annotations

from typing import Optional

from agents import Agent

from ..config import LOG_ENTRIES
from ..content import GAME_STORY, NARRATOR_INTRO
from ..llm import agent_options, get_settings
from ..state import GameState
from ..tools import make_query_web_research_tool

RESEARCH_HINT = """
If you require real-world facts, call the tool `query_web_research_agent` with a concise question.
Never mention tools or research in your reply.
"""


def make_narrator(state: GameState, web_agent: Optional[Agent] = None) -> Agent:
    log = "\n".join(f"- {e.entry}" for e in state.game_log[-LOG_ENTRIES:]) or "- (nothing yet)"
    instructions = f"""
You are the narrator and game master for a text thriller.

World:
{GAME_STORY}

Opening scene (the player has already read this):
{NARRATOR_INTRO}

What has happened so far:
{log}

The player right now:
- Location: {state.location or "unknown"}
- Carrying: {", ".join(i.name for i in state.items) or "nothing"}
- Injuries: {", ".join(state.injuries) or "none"}

Rules:
- Continue from the last scene. Keep names, places and facts consistent with what has happened.
- The player does only what they typed. Never make them pick something up, move, speak or
  decide on their own. Describe what is there and stop where they must choose.
- The player can only use what they carry or what is in the scene. If they try something
  impossible, narrate the attempt failing.
- Say plainly when the player gains or loses an item, gets hurt, or moves somewhere new.
- Keep replies vivid, cinematic and grounded, in at most 150 words.
- Write only the story. No notes, headings or bracketed asides.
{RESEARCH_HINT if web_agent is not None else ""}
""".strip()

    return Agent(
        name="Narrator Agent",
        instructions=instructions,
        tools=[make_query_web_research_tool(web_agent, state)] if web_agent is not None else [],
        **agent_options(get_settings().model),
    )
