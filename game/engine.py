"""
Runs one player's game: narrate the turn, let the referee record it, apply the rules,
let the hunters respond, then save.
"""

from __future__ import annotations

import logging
import random
import re
import threading
from typing import Dict, List, Optional

from agents import Agent, Runner

from game import rules
from game.agents.hunter import HunterMove, hunter_input, make_hunter
from game.agents.narrator import make_epilogue, make_narrator
from game.agents.referee import TurnUpdate, apply_update, make_referee, referee_input
from game.agents.web_research import make_web_research_agent
from game.config import HISTORY_TURNS
from game.content import ENDINGS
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


class GameOver(Exception):
    """The story has ended; the player needs a new game."""


class GameSession:
    """One player's game. Turns in the same session run one at a time."""

    def __init__(
        self,
        state: GameState,
        save_path: Optional[str] = None,
        rng: Optional[random.Random] = None,
    ) -> None:
        self.state = state
        self.save_path = save_path  # None: use THRILLER_SAVE_PATH
        self.rng = rng or random.Random()
        self._lock = threading.Lock()

    def take_turn(self, action: str) -> str:
        with self._lock:
            if self.state.ending:
                raise GameOver("This story has ended. Start a new game to play again.")
            reply = run_sync(self._play(action))
            try:
                self.state.save(self.save_path)
            except OSError:
                logger.exception("Autosave failed")
            return reply

    async def _play(self, action: str) -> str:
        state = self.state
        outcome = rules.roll(state, self.rng)
        turn = {"role": "user", "content": action}
        recent = state.history[-2 * HISTORY_TURNS :]

        narrator = make_narrator(state, outcome, web_agent=make_web_research_agent())
        reply = await self._write(narrator, [*recent, turn])
        if not reply:
            raise RuntimeError("The narrator returned an empty reply. Try again.")

        # Nothing is recorded until the narration succeeds, so a failed turn can be retried
        if state.cornered and outcome == "failure":
            state.turn += 1
            state.ending = "captured"
            state.log("You were captured.")
        else:
            await self._settle(action, reply, outcome)
            if state.ending:
                reply = f"{reply}\n\n{await self._epilogue(state.ending, [*recent, turn], reply)}"
            else:
                await self._move_hunters()
        state.history += [turn, {"role": "assistant", "content": reply}]
        return reply

    async def _settle(self, action: str, reply: str, outcome: rules.Outcome) -> None:
        """Record the turn and work out what it means for the hunt."""
        state = self.state
        update = await self._referee(action, reply)
        before = state.location
        can_find_evidence = rules.can_find_evidence(state)

        apply_update(state, update)
        state.turn += 1
        moved = not rules.same_place(state.location, before)
        state.turns_here = 0 if moved else state.turns_here + 1
        if update.evidence_found and can_find_evidence:
            state.evidence.append(update.evidence_found)
            state.last_evidence_turn = state.turn

        if state.cornered:
            rules.escape_corner(state, outcome)
        else:
            rules.update_heat(state, rules.heat_change(state, update, moved, outcome))
            self._add_leads(update)
        state.ending = rules.ending_reached(state, update.ending_attempt) or ""

    def _add_leads(self, update: TurnUpdate) -> None:
        """Tell the hunters only what this turn gave away."""
        state = self.state
        exposed = update.seen_by_hunters or update.left_trail or update.made_noise
        if exposed:
            state.leads.append(update.trace or f"The fugitive was active near {state.location}.")
        elif rules.has_tracked_phone(state):
            state.leads.append(f"The fugitive's phone is pinging at {state.location}.")
        if exposed or rules.has_tracked_phone(state):
            state.last_known_location = state.location

    async def _move_hunters(self) -> None:
        state = self.state
        try:
            result = await Runner.run(make_hunter(), hunter_input(state), run_config=run_config())
            if isinstance(result.final_output, HunterMove):
                state.hunter_plan = result.final_output.plan
                state.hunter_sign = result.final_output.sign
                return
            logger.warning("Hunter returned no structured move")
        except Exception:
            logger.warning("Hunter failed; keeping the previous plan", exc_info=True)

    async def _epilogue(self, ending: str, messages: List[Dict[str, str]], reply: str) -> str:
        messages = [
            *messages,
            {"role": "assistant", "content": reply},
            {"role": "user", "content": "Write the final scene."},
        ]
        try:
            text = await self._write(make_epilogue(self.state, ending), messages)
            if text:
                return text
        except Exception:
            logger.warning("Epilogue failed; using the short ending", exc_info=True)
        return ENDINGS[ending][1]

    @staticmethod
    async def _write(agent: Agent, messages: List[Dict[str, str]]) -> str:
        result = await Runner.run(agent, messages, run_config=run_config())
        return _scrub_tool_meta(str(result.final_output or ""))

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
