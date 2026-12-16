"""
The rules of the hunt: heat, dice, and how the game ends.

Agents describe and report; this module decides. Everything here is plain code with no
model calls, so the same events always cost the same and the game can be balanced and tested.
"""

from __future__ import annotations

import random
from typing import TYPE_CHECKING, Dict, List, Literal, Optional

if TYPE_CHECKING:
    from game.agents.referee import TurnUpdate
    from game.state import GameState

Outcome = Literal["success", "cost", "failure"]

# --- Heat: how close the hunters are, 0 to 100 ---
MAX_HEAT = 100
HEAT_SEEN = 25
HEAT_TRAIL = 15
HEAT_NOISE = 10
HEAT_LINGERING = 5
HEAT_MOVED = -10
HEAT_COVERED = -15
HEAT_CLEAN = -5  # a good roll and no mistakes
LINGER_TURNS = 3  # turns in one place before the search starts to close in
PHONE_FLOOR = 35  # heat can't drop below this while the phone gives the player away

# --- Endings ---
EVIDENCE_NEEDED = 3
EVIDENCE_GAP = 3  # turns between pieces of evidence, so the trail takes work to follow
MAX_INJURIES = 4
DEAL_TURN = 8
VANISH_TURN = 12
VANISH_HEAT = 20


def heat_label(heat: int) -> str:
    if heat >= 85:
        return "They're right on top of you"
    if heat >= 60:
        return "They're closing in"
    if heat >= 30:
        return "They're searching nearby"
    return "The trail is going cold"


def has_tracked_phone(state: GameState) -> bool:
    """The player's own phone can be traced. A burner can't."""
    return any(
        i.name.casefold().endswith("phone") and "burner" not in i.name.casefold()
        for i in state.items
    )


# ---------- dice ----------


def roll(state: GameState, rng: random.Random) -> Outcome:
    """A d20 for the turn. Injuries and close pursuit make everything harder."""
    total = rng.randint(1, 20) - len(state.injuries) - (2 if state.heat >= 70 else 0)
    if total >= 11:
        return "success"
    return "cost" if total >= 6 else "failure"


# ---------- heat ----------


def same_place(a: str, b: str) -> bool:
    """ "alley" and "the dark alley" are the same place; "alley" and "rooftop" are not."""
    first, second = (set(name.casefold().split()) for name in (a, b))
    return first <= second or second <= first


def heat_change(state: GameState, update: TurnUpdate, moved: bool, outcome: Outcome) -> int:
    """Heat gained or lost this turn. Call after the player's location is updated."""
    # Only the worst mistake counts, and a good roll softens it
    mistakes = [
        HEAT_SEEN if update.seen_by_hunters else 0,
        HEAT_TRAIL if update.left_trail else 0,
        HEAT_NOISE if update.made_noise else 0,
    ]
    change = max(mistakes)
    if outcome == "success":
        change = change // 2 if change else HEAT_CLEAN
    if update.covered_tracks:
        change += HEAT_COVERED
    if moved and not update.seen_by_hunters:
        change += HEAT_MOVED
    if state.turns_here >= LINGER_TURNS:
        change += HEAT_LINGERING
    return change


def update_heat(state: GameState, change: int) -> None:
    floor = PHONE_FLOOR if has_tracked_phone(state) else 0
    state.heat = max(floor, min(MAX_HEAT, state.heat + change))
    state.cornered = state.heat >= MAX_HEAT


def escape_corner(state: GameState, outcome: Outcome) -> None:
    """The player slipped out of a trap: they get breathing room, less if it cost them."""
    state.cornered = False
    state.heat = 55 if outcome == "success" else 70


# ---------- evidence and endings ----------


def can_find_evidence(state: GameState) -> bool:
    return (
        len(state.evidence) < EVIDENCE_NEEDED
        and state.turn - state.last_evidence_turn >= EVIDENCE_GAP
    )


def locked_endings(state: GameState) -> Dict[str, Optional[str]]:
    """For each ending the player can choose: what is still missing, or None if it is open."""
    found = len(state.evidence)
    vanish: List[str] = []
    if state.heat > VANISH_HEAT:
        vanish.append(f"get heat down to {VANISH_HEAT}")
    if state.turn < VANISH_TURN:
        vanish.append(f"survive to turn {VANISH_TURN}")
    deal: List[str] = []
    if not found:
        deal.append("find some evidence to bargain with")
    if state.turn < DEAL_TURN:
        deal.append(f"survive to turn {DEAL_TURN}")
    return {
        "exposed": (
            None if found >= EVIDENCE_NEEDED else f"find evidence ({found}/{EVIDENCE_NEEDED})"
        ),
        "vanished": " and ".join(vanish) or None,
        "deal": " and ".join(deal) or None,
    }


def ending_reached(state: GameState, attempt: str) -> Optional[str]:
    """The ending this turn led to, if any. `attempt` is what the referee saw the player do."""
    if len(state.injuries) >= MAX_INJURIES:
        return "collapsed"
    if attempt in locked_endings(state) and locked_endings(state)[attempt] is None:
        return attempt
    return None
