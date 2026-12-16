"""
Runs one player's game: narrate the turn, let the referee record it, then save.
"""

from __future__ import annotations

import logging
import re
import threading
from typing import Optional

from agents import Runner

from game.agents.narrator import make_narrator
from game.agents.referee import TurnUpdate, apply_update, make_referee, referee_input
from game.agents.web_research import make_web_research_agent
from game.config import HISTORY_TURNS
from game.llm import run_config
from game.runtime import run_sync
from game.state import GameState, default_state

logger = logging.getLogger(__name__)

_TOOL_LEAK_PATTERNS = (
    # Reasoning that some local servers leave in the reply
    r"(?is)<think>.*?</think>",
    # Common function-call “narration”
    r"(?mi)^\s*Functions?\.[\w\.]+\s*-.*$",  # Functions.update_game_log - ...
    r"(?mi)^\s*(?:Tool|Function)\s*(?:Call|Result):.*$",  # Tool Call: ..., Function Result: ...
    # JSON-y function call blobs that sometimes get printed
    r"(?mi)^\s*\{\s*\"(?:tool|function)\".*?\}\s*$",
    r"(?mi)^\s*args\s*:\s*\{.*?\}\s*$",
    # stray bracketed asides like “[Assistant has added …]”
    r"(?mi)^\s*\[.*?(?:added|saved|update).*?\]\s*$",
)


def _scrub_tool_meta(text: str) -> str:
    for pat in _TOOL_LEAK_PATTERNS:
        text = re.sub(pat, "", text)
    # collapse extra blank lines
    return re.sub(r"\n{3,}", "\n\n", text).strip()


class GameSession:
    """One player's game. Turns in the same session run one at a time."""

    def __init__(self, state: GameState, save_path: Optional[str] = None) -> None:
        self.state = state
        self.save_path = save_path  # None: use THRILLER_SAVE_PATH
        self._lock = threading.Lock()

    def take_turn(self, action: str) -> str:
        with self._lock:
            reply = run_sync(self._play(action))
            try:
                self.state.save(self.save_path)
            except OSError:
                logger.exception("Autosave failed")
            return reply

    async def _play(self, action: str) -> str:
        state = self.state
        turn = {"role": "user", "content": action}
        narrator = make_narrator(state, web_agent=make_web_research_agent())
        recent = state.history[-2 * HISTORY_TURNS :]
        result = await Runner.run(narrator, [*recent, turn], run_config=run_config())
        reply = _scrub_tool_meta(str(result.final_output or ""))
        if not reply:
            raise RuntimeError("The narrator returned an empty reply. Try again.")

        # Nothing is recorded until the narration succeeds, so a failed turn can be retried
        apply_update(state, await self._referee(action, reply))
        state.history += [turn, {"role": "assistant", "content": reply}]
        return reply

    async def _referee(self, action: str, reply: str) -> TurnUpdate:
        try:
            result = await Runner.run(
                make_referee(), referee_input(self.state, action, reply), run_config=run_config()
            )
            if isinstance(result.final_output, TurnUpdate):
                return result.final_output
            logger.warning("Referee returned no structured update")
        except Exception:
            # The player already has a good story beat; don't lose it over bookkeeping
            logger.warning("Referee failed; inventory not updated this turn", exc_info=True)
        return TurnUpdate(summary=f"You tried: {action}")


_DEFAULT_SESSION = GameSession(default_state)


def respond_narrator(message: str) -> str:
    """Single-player entry point for scripts and notebooks."""
    return _DEFAULT_SESSION.take_turn(message)
