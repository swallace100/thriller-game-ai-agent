from __future__ import annotations

from typing import Optional

from agents import Agent, WebSearchTool

from ..llm import agent_options, get_settings


def make_web_research_agent() -> Optional[Agent]:
    """
    Returns the research agent, or None when there is no way to search the web.
    Web search is a tool hosted by OpenAI, so local models play without it.
    """
    settings = get_settings()
    if not settings.is_openai:
        return None
    return Agent(
        name="Web Research Agent",
        instructions=(
            "You are the Research Agent that supports the narrator of a text thriller. "
            "Search the web to answer the question accurately, in three sentences or fewer. "
            "If you cannot find the answer, say so."
        ),
        tools=[WebSearchTool()],
        **agent_options(settings.model),
    )
