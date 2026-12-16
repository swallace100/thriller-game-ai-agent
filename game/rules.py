"""
The rules of the hunt: heat, dice, and how the game ends.

Agents describe and report; this module decides. Everything here is plain code with no
model calls, so the same events always cost the same and the game can be balanced and tested.
"""

from __future__ import annotations

import random
from typing import TYPE_CHECKING, Dict, List, Literal, Optional

if TYPE_CHECKING:
    from game.agents.tracker import HuntReport
    from game.state import GameState

Outcome = Literal["success", "cost", "failure"]

# --- Heat: how close the hunters are, 0 to 100 ---
MAX_HEAT = 100
COLD = 30  # below this the hunters have lost the player and stay out of the story
HEAT_SEEN = 25
HEAT_GLIMPSED = 10  # seen on a turn when the dice were on the player's side
HEAT_TRAIL = 15
HEAT_NOISE = 10
HEAT_EVIDENCE = 10  # digging up the truth gets noticed
HEAT_LINGERING = 5
HEAT_SEARCH = 2  # the search widens a little every turn
HEAT_MOVED = -10
HEAT_COVERED = -15
HEAT_CLEAN = -5  # a good roll and no mistakes
COLD_TURNS = 4  # cold turns in a row before the hunters turn up a fresh lead
FRESH_LEAD_HEAT = 40
HEAT_BETRAYED = 20
HEAT_SHELTERED = -20
MAX_COOLING = -15  # per turn, and half that once the trail is cold
LINGER_TURNS = 3  # turns in one place before the search starts to close in
PHONE_FLOOR = 35  # heat can't drop below this while the phone gives the player away

# --- Endings ---
EVIDENCE_NEEDED = 3
EVIDENCE_GAP = 2  # no two finds back to back, so one lucky scene can't win the game
MAX_INJURIES = 4
DEAL_TURN = 8
VANISH_TURN = 12
VANISH_HEAT = 25


def heat_label(heat: int) -> str:
    if heat >= 85:
        return "They're right on top of you"
    if heat >= 60:
        return "They're closing in"
    if heat >= COLD:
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


def can_be_seen(outcome: Outcome, report: HuntReport) -> bool:
    """Hunters fully spot the player only on a failed roll, or if the player goes to them."""
    return outcome == "failure" or report.approached_hunters


def heat_change(
    state: GameState, report: HuntReport, moved: bool, outcome: Outcome, found_evidence: bool
) -> int:
    """Heat gained or lost this turn. Call after the player's location is updated."""
    # Only the worst mistake counts, and a good roll softens it
    seen = HEAT_SEEN if can_be_seen(outcome, report) else HEAT_GLIMPSED
    mistake = max(
        seen if report.seen_by_hunters else 0,
        HEAT_TRAIL if report.left_trail else 0,
        HEAT_NOISE if report.made_noise else 0,
    )

    cooling = 0
    if outcome == "success":
        cooling += 0 if mistake else HEAT_CLEAN
        mistake //= 2
    if report.covered_tracks:
        cooling += HEAT_COVERED
    if moved and not report.seen_by_hunters:
        cooling += HEAT_MOVED
    cooling = max(cooling, MAX_COOLING)
    if state.heat < COLD:
        cooling = -(-cooling // 2)

    change = HEAT_SEARCH + mistake + cooling
    if found_evidence:
        change += HEAT_EVIDENCE
    if state.turns_here >= LINGER_TURNS:
        change += HEAT_LINGERING
    return change


def gave_away(report: HuntReport) -> bool:
    """Whether the player did something this turn that shows the hunters where they are."""
    return report.seen_by_hunters or report.made_noise or report.left_trail


def update_heat(state: GameState, change: int, exposed: bool = False) -> None:
    """
    Change the heat. Only a turn that exposed the player can corner them: without that, heat
    stops just short, so a quiet scene never ends with hunters springing from nowhere.
    """
    floor = PHONE_FLOOR if has_tracked_phone(state) else 0
    ceiling = MAX_HEAT if exposed else MAX_HEAT - 1
    state.heat = max(floor, min(ceiling, state.heat + change))
    state.cornered = state.heat >= MAX_HEAT


def fresh_lead(state: GameState) -> bool:
    """
    Hiding well buys time, not safety: after a few cold turns the hunters pick up the trail
    again. Keeps the game in waves of danger and relief, and makes a way out worth taking.
    """
    state.cold_turns = state.cold_turns + 1 if state.heat < COLD else 0
    if state.cold_turns < COLD_TURNS:
        return False
    state.cold_turns = 0
    state.heat = FRESH_LEAD_HEAT
    return True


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


def open_endings(state: GameState) -> List[str]:
    return [ending for ending, missing in locked_endings(state).items() if missing is None]


def ending_reached(state: GameState, attempt: str, open_before: List[str]) -> Optional[str]:
    """
    The ending this turn led to, if any. `attempt` is what the tracker saw the player do, and
    `open_before` is what was open when they chose to do it: a way out never shuts mid-step.
    """
    if len(state.injuries) >= MAX_INJURIES:
        return "collapsed"
    return attempt if attempt in open_before else None
