"""
Function tools used by the agents.

Inventory, injuries and the game log are not tools: the referee agent reports what
changed each turn and the engine applies it (see agents/referee.py).
"""

from __future__ import annotations

from typing import Any

from agents import Runner, function_tool

from game.llm import run_config
from game.state import GameState, ResearchLogEntry


def make_query_web_research_tool(web_agent: Any, state: GameState) -> Any:
    """Returns a tool that lets the narrator ask the research agent a question."""

    @function_tool
    async def query_web_research_agent(query: str) -> str:
        """
        Query the Web Research Agent for factual info.
        (For narrator use only; player should never see tool mechanics.)
        """
        try:
            resp = await Runner.run(web_agent, query, run_config=run_config())
        except Exception as e:
            return f"[web research error] {e}"
        text = str(resp.final_output)
        state.research_log.append(ResearchLogEntry(category="info", entry=f"Q: {query}\nA: {text}"))
        return text

    return query_web_research_agent
