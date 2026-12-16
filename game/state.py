"""
Structured game state and helpers, now with persistence utilities.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Literal, Optional

GameLogCategory = Literal["event", "discovery", "decision", "question", "item", "ambient"]
ResearchCategory = Literal["info", "symbol", "historical", "technical", "psychological", "warning"]


@dataclass
class GameLogEntry:
    category: GameLogCategory
    entry: str
    ts: float = field(default_factory=lambda: time.time())


@dataclass
class ResearchLogEntry:
    category: ResearchCategory
    entry: str
    ts: float = field(default_factory=lambda: time.time())


@dataclass
class InventoryItem:
    name: str
    description: str = ""


def _words(name: str) -> set[str]:
    return set(name.casefold().split())


@dataclass
class GameState:
    game_log: List[GameLogEntry] = field(default_factory=list)
    research_log: List[ResearchLogEntry] = field(default_factory=list)
    items: List[InventoryItem] = field(default_factory=list)
    location: str = ""
    injuries: List[str] = field(default_factory=list)
    # The story so far, as {"role": "user" | "assistant", "content": ...} messages
    history: List[Dict[str, str]] = field(default_factory=list)

    @classmethod
    def new_game(cls) -> "GameState":
        """The state that matches the opening scene in content.NARRATOR_INTRO."""
        return cls(items=[InventoryItem(name="phone")], location="your apartment in Queens")

    # ---------- changes ----------
    def add_item(self, name: str, description: str = "") -> bool:
        """Add an item. Returns False if the name is blank or already carried."""
        name = name.strip()
        if not name or any(it.name.casefold() == name.casefold() for it in self.items):
            return False
        self.items.append(InventoryItem(name=name, description=description))
        return True

    def remove_item(self, name: str) -> bool:
        """
        Remove an item. "knife" also matches "kitchen knife", but only when exactly one
        carried item fits. Returns False if nothing was removed.
        """
        item = self._find_item(name)
        if item is None:
            return False
        self.items.remove(item)
        return True

    def _find_item(self, name: str) -> Optional[InventoryItem]:
        wanted = _words(name)
        if not wanted:
            return None
        for it in self.items:
            if _words(it.name) == wanted:
                return it
        close = [it for it in self.items if wanted < _words(it.name) or _words(it.name) < wanted]
        return close[0] if len(close) == 1 else None

    def log(self, entry: str, category: GameLogCategory = "event") -> None:
        self.game_log.append(GameLogEntry(category=category, entry=entry))

    # ---------- conversion ----------
    def to_dict(self) -> Dict[str, Any]:
        return {
            "game_log": [asdict(e) for e in self.game_log],
            "research_log": [asdict(e) for e in self.research_log],
            "items": [asdict(i) for i in self.items],
            "location": self.location,
            "injuries": list(self.injuries),
            "history": [dict(m) for m in self.history],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GameState":
        state = cls()
        for e in data.get("game_log", []):
            state.game_log.append(GameLogEntry(**e))
        for e in data.get("research_log", []):
            state.research_log.append(ResearchLogEntry(**e))
        for i in data.get("items", []):
            state.items.append(InventoryItem(**i))
        state.location = data.get("location", "")
        state.injuries = list(data.get("injuries", []))
        state.history = [dict(m) for m in data.get("history", [])]
        return state

    # ---------- file I/O ----------
    def save_json(self, path: str) -> None:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        # Write to the side first, so a crash mid-save can't destroy the last good save
        tmp = f"{path}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)

    def save(self, path: str | None = None) -> str:
        """Convenience wrapper that picks up the env var at save time."""
        path = path or _get_save_path()
        self.save_json(path)
        return path

    @classmethod
    def load_json(cls, path: str) -> "GameState":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls.from_dict(data)


# ---------- default global state ----------
# For scripts and notebooks. The UIs give each player their own state (see router.py).
default_state = GameState()

# ---------- persistence helpers ----------


def _get_save_path(path: str | None = None) -> str:
    env = os.getenv("THRILLER_SAVE_PATH")  # type: str | None
    return path or env or "assets/sample_runs/session_latest.json"


def save_state(path: str | None = None) -> None:
    """Saves default_state to disk. Respects THRILLER_SAVE_PATH when path is None."""
    resolved = _get_save_path(path)
    default_state.save_json(resolved)


def load_state(path: str | None = None) -> None:
    """
    Loads game state from disk into default_state. Respects THRILLER_SAVE_PATH when None.
    Updates the existing object, so modules that imported default_state see the change.
    """
    resolved = _get_save_path(path)
    if os.path.exists(resolved):
        default_state.__dict__.update(GameState.load_json(resolved).__dict__)
    else:
        raise FileNotFoundError(f"No saved game found at {resolved}")
