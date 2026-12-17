"""
Runs one player's game. A turn has two halves:

1. Narrate: roll the dice, let whoever is there react, and write the scene.
2. Resolve: work out what it changed, apply the rules, and let the hunters, director and
   archivist get ready for the next turn.

The player can read the scene while the second half runs.
"""

from __future__ import annotations

import asyncio
import logging
import random
import re
import threading
from dataclasses import dataclass
from typing import Any, Dict, Iterator, List, Optional

from agents import Agent, Runner

from game import rules, story
from game.agents.archivist import ARCHIVE_EVERY, archivist_input, make_archivist
from game.agents.character import Treatment, make_character, make_treatment_judge
from game.agents.director import Beat, director_input, make_director
from game.agents.hunter import HunterMove, hunter_input, make_hunter
from game.agents.narrator import make_epilogue, make_narrator
from game.agents.referee import PlayerReport, apply_report, make_referee, referee_input
from game.agents.scribe import SceneReport, make_scribe, scribe_input
from game.agents.tracker import HuntReport, make_tracker, tracker_input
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


@dataclass
class Scene:
    """A narrated turn that has not been resolved yet."""

    action: str
    reply: str
    outcome: rules.Outcome
    messages: List[Dict[str, str]]  # what the narrator was answering
    person: Optional[story.Character]
    reaction: str  # what that person did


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

    def play(self, action: str) -> Iterator[str]:
        """
        Play one turn. Yields the scene as soon as it is written, then the final text once the
        turn is resolved (the same, or with an epilogue if the story ended). Nothing is recorded
        until the scene has been written, so a turn that fails there can be retried. Once the
        player has seen the scene it counts, even if they close the page before the rest.
        """
        with self._lock:
            if self.state.ending:
                raise GameOver("This story has ended. Start a new game to play again.")
            scene = run_sync(self._narrate(action))
            try:
                yield scene.reply
            finally:
                reply = run_sync(self._resolve(scene))
                try:
                    self.state.save(self.save_path)
                except OSError:
                    logger.exception("Autosave failed")
            yield reply

    def take_turn(self, action: str) -> str:
        """Play one turn and wait for it to finish."""
        return list(self.play(action))[-1]

    async def _narrate(self, action: str) -> Scene:
        state = self.state
        outcome = rules.roll(state, self.rng)
        person = None if state.cornered else story.speaker(state, action)
        reaction = await self._react(person, action) if person else ""
        narrator = make_narrator(
            state,
            outcome,
            person,
            reaction,
            action=action,
            web_agent=make_web_research_agent(),
        )
        messages = [*state.history[-2 * HISTORY_TURNS :], {"role": "user", "content": action}]
        reply = await self._write(narrator, messages)
        if not reply:
            raise RuntimeError("The narrator returned an empty reply. Try again.")
        return Scene(action, reply, outcome, messages, person, reaction)

    async def _resolve(self, scene: Scene) -> str:
        state, reply = self.state, scene.reply
        if state.cornered and scene.outcome == "failure":
            state.turn += 1
            state.ending = "captured"
            state.log("You were captured.")
        else:
            await self._settle(scene)
        if state.ending:
            reply = f"{reply}\n\n{await self._epilogue(state.ending, scene)}"
        else:
            await asyncio.gather(self._move_hunters(), self._direct(), self._archive())
        state.history += [scene.messages[-1], {"role": "assistant", "content": reply}]
        return reply

    async def _settle(self, scene: Scene) -> None:
        """Record the turn and work out what it means for the hunt."""
        state, action, reply = self.state, scene.action, scene.reply
        clue = story.next_clue(state)
        player, hunt, cast, treatment = await asyncio.gather(
            self._referee(action, reply),
            self._tracker(action, reply),
            self._scribe(action, reply),
            self._treatment(scene),
        )
        before, led_here = state.location, state.lead_here
        can_find_evidence = rules.can_find_evidence(state)
        open_endings = rules.open_endings(state)

        apply_report(state, player)
        state.turn += 1
        state.beat = ""
        moved = not rules.same_place(state.location, before)
        state.turns_here = 0 if moved else state.turns_here + 1
        if moved:
            followed = [p for p in story.leads_in(state, reply) if p.known]
            state.lead_here = followed[0].area if followed else ""
        find = self._settle_find(
            hunt.evidence_found or "", reply, before, led_here, can_find_evidence
        )

        if state.cornered:
            rules.escape_corner(state, scene.outcome)
        else:
            change = rules.heat_change(state, hunt, moved, scene.outcome, find)
            rules.update_heat(state, change, exposed=rules.gave_away(hunt))
            self._add_leads(hunt)
        told = self._settle_person(scene, player.summary, treatment)
        self._update_cast(cast, reply)
        for piece in story.leads_in(state, reply):
            piece.known = True
        if told and clue:
            clue.known = True
        state.ending = rules.ending_reached(state, hunt.ending_attempt, open_endings) or ""
        if not state.ending and rules.fresh_lead(state):
            # Vague on purpose: the hunters learn the player is out there, not where
            state.leads.append("An informant swears they saw the fugitive, alive and on the move.")

    def _settle_find(
        self, name: str, reply: str, came_from: str, led_here: str, can_find_evidence: bool
    ) -> bool:
        """Record what the player found. Returns whether it is real proof."""
        state = self.state
        leads = story.leads_in(state, reply)
        if leads:
            state.false_find = ""  # the scene showed where it leads
        if not name:
            return False
        piece = story.match_find(state, name, came_from, led_here)
        if piece and can_find_evidence:
            piece.known = piece.found = True
            state.evidence.append(piece.what)
            state.last_evidence_turn = state.turn
            state.false_find = ""
            return True
        real = piece or story.match_find(state, name, came_from, led_here, found=True)
        if not real and not leads:
            # Invented proof that leads nowhere would sit in the player's pocket for ever, so the
            # narrator is told about it until a scene turns it into a real lead
            state.false_find = name
        return False

    # ---------- people ----------

    async def _react(self, person: story.Character, action: str) -> str:
        before = self.state.history[-1]["content"] if self.state.history else ""
        message = f"THE SCENE: {before}\n\nTHE PLAYER: {action}"
        reaction = await self._report(make_character(self.state, person), message)
        return _scrub_tool_meta(reaction) if isinstance(reaction, str) else ""

    async def _treatment(self, scene: Scene) -> str:
        if not scene.person:
            return "neutral"
        verdict = await self._report(make_treatment_judge(), scene.action)
        return verdict.treatment if isinstance(verdict, Treatment) else "neutral"

    def _settle_person(self, scene: Scene, summary: str, treatment: str) -> bool:
        """
        What the turn did to the person the player dealt with, and what they did about it.
        Returns whether they told the player a clue.
        """
        person, state = scene.person, self.state
        if not person or not scene.reaction:
            return False
        # Read what they decided this turn before their trust changes
        moment = story.moment(person)
        person.turns_together += 1
        person.memory.append(summary)
        step = {"kind": 1, "neutral": 0, "harsh": -1}[treatment]
        person.trust = max(0, min(story.MAX_TRUST, person.trust + step))

        if moment == "tell":
            person.told = True
            if person.secret == "helper":
                rules.update_heat(state, rules.HEAT_SHELTERED)
            return person.secret != "helper"
        if moment == "betray":
            person.betrayed = True
            rules.update_heat(state, rules.HEAT_BETRAYED, exposed=True)
            state.leads.append(f"A {person.role} called: the fugitive is at {state.location}.")
            state.last_known_location = state.location
        return False

    def _update_cast(self, cast: SceneReport, reply: str) -> None:
        state = self.state
        # A stranger becomes a character once somebody talks; the scribe sees faces in every crowd
        room = len(state.people) < story.MAX_PEOPLE and story.has_dialogue(reply)
        present: List[str] = []
        for seen in cast.people:
            if seen.at_the_end == "elsewhere" or story.is_hunter(seen.role):
                continue
            person = story.find_person(state, seen.name)
            if person and person.name not in state.present and not story.is_named(person, reply):
                continue  # left behind earlier, and nothing says they are back
            person = person or story.unmask(state, seen.name, seen.role)
            if person is None and room:
                person = story.Character(
                    name=seen.name,
                    role=seen.role,
                    manner=seen.manner,
                    wants=seen.wants,
                    secret=story.deal_secret(self.rng),
                )
                state.people.append(person)
            if person and not person.betrayed and person.name not in present:
                present.append(person.name)
        state.present = present

    # ---------- the hunt and the story ----------

    def _add_leads(self, hunt: HuntReport) -> None:
        """Tell the hunters only what this turn gave away."""
        state = self.state
        exposed = rules.gave_away(hunt)
        if exposed:
            state.leads.append(hunt.trace or f"The fugitive was active near {state.location}.")
        elif rules.has_tracked_phone(state):
            state.leads.append(f"The fugitive's phone is pinging at {state.location}.")
        if exposed or rules.has_tracked_phone(state):
            state.last_known_location = state.location

    async def _move_hunters(self) -> None:
        """Let the hunters plan. If that fails, they carry on with the previous plan."""
        move = await self._report(make_hunter(), hunter_input(self.state))
        if isinstance(move, HunterMove):
            self.state.hunter_plan = move.plan
            self.state.hunter_sign = move.sign

    async def _direct(self) -> None:
        """Every few turns, plan something to keep the story moving."""
        state = self.state
        if state.turn - state.last_beat_turn < story.BEAT_EVERY:
            return
        beat = await self._report(make_director(), director_input(state))
        if isinstance(beat, Beat) and beat.beat.strip():
            state.beat = state.last_beat = beat.beat.strip(" }\n")
            state.last_beat_turn = state.turn

    async def _archive(self) -> None:
        """Every few turns, fold old events into the chronicle."""
        state = self.state
        if len(state.game_log) - state.archived < ARCHIVE_EVERY:
            return
        summary = await self._report(make_archivist(), archivist_input(state))
        if isinstance(summary, str) and summary.strip():
            state.chronicle = _scrub_tool_meta(summary)
            state.archived = len(state.game_log)

    async def _epilogue(self, ending: str, scene: Scene) -> str:
        messages = [
            *scene.messages,
            {"role": "assistant", "content": scene.reply},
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

    # The player already has a good story beat, so a failed report never loses the turn

    async def _referee(self, action: str, reply: str) -> PlayerReport:
        report = await self._report(make_referee(), referee_input(self.state, action, reply))
        if isinstance(report, PlayerReport):
            return report
        return PlayerReport(summary=f"You tried: {action}")

    async def _tracker(self, action: str, reply: str) -> HuntReport:
        report = await self._report(make_tracker(), tracker_input(self.state, action, reply))
        return report if isinstance(report, HuntReport) else HuntReport()

    async def _scribe(self, action: str, reply: str) -> SceneReport:
        report = await self._report(make_scribe(), scribe_input(self.state, action, reply))
        return report if isinstance(report, SceneReport) else SceneReport()

    @staticmethod
    async def _report(agent: Agent, message: str) -> Any:
        """Ask an agent for its report. Returns None, with a warning, if it fails."""
        try:
            result = await Runner.run(agent, message, run_config=run_config())
        except Exception:
            logger.warning("%s failed this turn", agent.name, exc_info=True)
            return None
        return result.final_output


_DEFAULT_SESSION = GameSession(default_state)


def respond_narrator(message: str) -> str:
    """Single-player entry point for scripts and notebooks."""
    return _DEFAULT_SESSION.take_turn(message)
