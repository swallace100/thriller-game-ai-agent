"""
What the UIs talk to: finds each player's game and turns failures into messages.
"""

from __future__ import annotations

import logging
import os
import re
import threading
import uuid
from dataclasses import dataclass
from typing import Dict, Iterator, Optional, Tuple

from game.engine import GameOver, GameSession
from game.llm import config_problem, explain_error
from game.state import GameState
from game.ui_shared import TIP_TEXT

logger = logging.getLogger(__name__)

# Ids come back from the browser and end up in a file name, so accept only our own format
_GAME_ID = re.compile(r"[0-9a-f]{32}")


def _save_path(game_id: str) -> str:
    return os.path.join(os.getenv("THRILLER_SAVE_DIR") or "saves", f"{game_id}.json")


@dataclass
class Turn:
    """Progress on a turn: the scene so far, or why there isn't one."""

    scene: str = ""
    problem: str = ""


class Router:
    def __init__(self) -> None:
        self._sessions: Dict[str, GameSession] = {}
        self._lock = threading.Lock()

    def open(self, game_id: Optional[str] = None) -> Tuple[str, GameState]:
        """Resume a game by id, or start a new one if there is nothing to resume."""
        with self._lock:
            if isinstance(game_id, str) and _GAME_ID.fullmatch(game_id):
                session = self._sessions.get(game_id) or self._load(game_id)
                if session is not None:
                    self._sessions[game_id] = session
                    return game_id, session.state
            game_id = uuid.uuid4().hex
            session = GameSession(GameState.new_game(), _save_path(game_id))
            self._sessions[game_id] = session
            return game_id, session.state

    @staticmethod
    def _load(game_id: str) -> Optional[GameSession]:
        path = _save_path(game_id)
        try:
            return GameSession(GameState.load_json(path), path)
        except FileNotFoundError:
            return None
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            logger.exception("Could not read save %s; starting a new game", path)
            return None

    def play(self, game_id: str, message: str) -> Iterator[Turn]:
        """
        Play one turn. Yields the scene as soon as it is written, then again when the turn is
        resolved and saved. If the turn can't be played, yields the problem instead.
        """
        text = (message or "").strip()
        problem = config_problem()
        session = self._sessions.get(game_id)
        if not text:
            yield Turn(problem=f"Say something like: {TIP_TEXT}")
        elif problem:
            yield Turn(problem=f"⚠️ {problem}")
        elif session is None:
            yield Turn(problem="⚠️ This game is no longer open. Reload the page to continue.")
        else:
            try:
                for scene in session.play(text):
                    yield Turn(scene=scene)
            except GameOver as e:
                yield Turn(problem=str(e))
            except Exception as e:
                logger.exception("Turn failed")
                yield Turn(problem=f"⚠️ {explain_error(e)}")

    def handle(self, game_id: str, message: str) -> Optional[str]:
        """Play one turn to the end. Returns None, or the problem if it could not be played."""
        return list(self.play(game_id, message))[-1].problem or None


# One per process, shared by every player
ROUTER = Router()
