"""
The story's hidden structure: the case behind the hunt, the people in it, and its acts.

Like rules.py this is plain code. A new game deals a fresh case and every stranger is dealt a
secret, so the same choices don't lead to the same story twice. Agents bring these to life;
they don't decide them.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, List, Literal, Optional, Tuple

if TYPE_CHECKING:
    from game.state import GameState

# ---------- the case ----------

VILLAINS = ("Julian Thorne", "Marguerite Vane", "Conrad Ashby", "Ilse Hartmann", "Desmond Hale")
COMPANIES = ("Orpheus Labs", "Ashgrove Longevity", "Everline Institute", "Caduceon Biologics")


@dataclass
class Piece:
    """One piece of proof, where it is, and the clue that leads there."""

    what: str
    where: str
    hint: str
    area: str  # the part of town; once the story names it, the player has the clue
    places: List[str]  # words that show the player is there
    proof: List[str]  # words that show the player has it
    known: bool = False  # the clue is on the player's board
    found: bool = False


# The hunt started with a blood test, so the clinic is always part of the case
CLINIC = Piece(
    what="the lab report on your blood, sold to {company}",
    where="the clinic in Astoria that took your blood",
    hint="The clinic in Astoria that took your blood sold the results to someone.",
    area="Astoria",
    places=["clinic"],
    proof=["lab report", "blood report", "blood test"],
)
OTHER_PIECES = (
    Piece(
        what="the payment order for your capture, signed by {villain}",
        where="the office of a private airfield on Long Island",
        hint="The hunters fly out of a private airfield on Long Island. Someone signs for it.",
        area="Long Island",
        places=["airfield", "hangar"],
        proof=["payment order"],
    ),
    Piece(
        what="a recording of {villain} ordering the hunt",
        where="a luggage locker at Penn Station",
        hint="A driver who quit the hunters left something in a luggage locker at Penn Station.",
        area="Penn Station",
        places=["locker", "penn station"],
        proof=["recording"],
    ),
    Piece(
        what="the files of three people who died before you",
        where="a closed hospital wing on Roosevelt Island",
        hint="You are not the first. The others were kept in a closed hospital wing on Roosevelt "
        "Island.",
        area="Roosevelt Island",
        places=["hospital", "roosevelt"],
        proof=["patient file", "medical file", "people who died"],
    ),
    Piece(
        what="the contract between {company} and the hunters",
        where="a law office above a bakery in Chinatown",
        hint="The hunters' contract was drawn up by a lawyer above a bakery in Chinatown.",
        area="Chinatown",
        places=["law office", "lawyer", "bakery"],
        proof=["contract"],
    ),
    Piece(
        what="the diary of {villain}'s private nurse",
        where="a boarding house in Red Hook",
        hint="The billionaire's old nurse wrote everything down. She rents a room in Red Hook.",
        area="Red Hook",
        places=["boarding house", "red hook"],
        proof=["diary"],
    ),
)


@dataclass
class Case:
    villain: str
    company: str
    pieces: List[Piece]


def deal_case(rng: Optional[random.Random] = None) -> Case:
    rng = rng or random.Random()
    villain, company = rng.choice(VILLAINS), rng.choice(COMPANIES)
    pieces = [
        Piece(
            what=p.what.format(villain=villain, company=company),
            where=p.where,
            hint=p.hint,
            area=p.area,
            places=list(p.places),
            proof=list(p.proof),
        )
        for p in (CLINIC, *rng.sample(OTHER_PIECES, 2))
    ]
    return Case(villain, company, pieces)


def next_clue(state: GameState) -> Optional[Piece]:
    """The next lead the player could learn about."""
    return next((p for p in state.case.pieces if not p.known and not p.found), None)


def open_lead(state: GameState) -> Optional[Piece]:
    """A lead the player has heard but not followed yet."""
    return next((p for p in state.case.pieces if p.known and not p.found), None)


def best_lead(state: GameState) -> Optional[Piece]:
    """Where to point a player who is stuck. One lead at a time, so they don't all come at once."""
    return open_lead(state) or next_clue(state)


def leads_in(state: GameState, text: str) -> List[Piece]:
    """The leads a text gives away, by naming the part of town."""
    return [p for p in state.case.pieces if not p.found and p.area.casefold() in text.casefold()]


def proof_nearby(state: GameState, action: str) -> Optional[Piece]:
    """The proof hidden where the player is, or where they are going."""
    near = f"{state.location} {state.lead_here} {action}".casefold()
    return next(
        (
            p
            for p in state.case.pieces
            if not p.found and any(word in near for word in [*p.places, p.area.casefold()])
        ),
        None,
    )


_SEARCHING = re.compile(
    r"\b(search|rummage|read|study|examine|inspect|investigate|research|dig|go(ing)? through)\b"
    r"|\blook(ing)? (for|through|in|inside|into|at)\b"
    r"|\b(check|open)\b.*\b(pockets?|bag|case|briefcase|files?|folder|envelope|drawers?|desk|safe|"
    r"box|cabinet|jacket|computer|papers?)\b",
    re.IGNORECASE,
)
_ASKING = re.compile(r"\bask\b.*\b(about|who|why|know|knows|heard|hunt|hunting)\b", re.IGNORECASE)


def earns_lead(state: GameState, action: str, person: Optional[Character] = None) -> bool:
    """
    Whether this action should turn up a lead: the player is looking for answers and has no lead
    left to follow. Someone with something to tell keeps it until they trust the player.
    """
    if open_lead(state) or not next_clue(state):
        return False
    if _ASKING.search(action):
        return not person or person.told or person.secret not in ("witness", "informant")
    return bool(_SEARCHING.search(action))


def match_find(
    state: GameState, find: str, came_from: str = "", led_here: str = "", found: bool = False
) -> Optional[Piece]:
    """
    The proof a find turned out to be, or None if it is something the narrator made up, or
    something the player only heard about. `came_from` and `led_here` are the location and
    lead_here from before the turn. With found=True, looks among the proof they have.
    """
    here = f"{came_from} {state.location}".casefold()
    for piece in state.case.pieces:
        there = piece.area in (led_here, state.lead_here) or any(w in here for w in piece.places)
        if piece.found == found and (there or any(w in find.casefold() for w in piece.proof)):
            return piece
    return None


# ---------- people ----------

Secret = Literal["informant", "witness", "helper", "ordinary"]

SECRETS = {
    "informant": "The hunters pay you to report the fugitive. You need the money and you are "
    "ashamed of it.",
    "witness": "You know something about the hunt that the player needs, and you are scared to "
    "say it.",
    "helper": "You have hidden people before, and you know a safe way out of here.",
    "ordinary": "You have no part in this. You have troubles of your own.",
}
SECRET_WEIGHTS = {"informant": 3, "witness": 4, "helper": 3, "ordinary": 2}

START_TRUST = 3
MAX_TRUST = 6
TRUST_TELL = 5  # at this much trust they open up
BETRAY_AFTER = 3  # turns an informant who isn't won over waits before making the call
MAX_PEOPLE = 8
MEMORIES = 6


@dataclass
class Character:
    name: str
    role: str
    manner: str = ""
    wants: str = ""
    secret: Secret = "ordinary"
    trust: int = START_TRUST
    turns_together: int = 0
    told: bool = False  # their secret is out
    betrayed: bool = False
    memory: List[str] = field(default_factory=list)


def deal_secret(rng: random.Random) -> str:
    return rng.choices(list(SECRET_WEIGHTS), list(SECRET_WEIGHTS.values()))[0]


def trust_label(person: Character) -> str:
    if person.betrayed:
        return "sold you out"
    if person.trust >= TRUST_TELL:
        return "trusts you"
    return "wary of you" if person.trust >= START_TRUST else "wants you gone"


# Words that don't tell two people apart
_FILLER = {"the", "a", "an", "of", "old", "young", "mr", "mrs", "ms", "miss", "dr"}


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.casefold())) - _FILLER


def find_person(state: GameState, name: str) -> Optional[Character]:
    wanted = _words(name)
    return next((p for p in state.people if wanted & _words(p.name)), None)


_HUNTERS = {"hunter", "agent", "suit", "operative", "mercenary"}


def is_hunter(role: str) -> bool:
    """The hunters belong to the Hunter agent. They never join the cast, with secrets to share."""
    return any(word.removesuffix("s") in _HUNTERS for word in _words(role))


def has_dialogue(narration: str) -> bool:
    """Whether anyone speaks. A quoted single word is usually a sign or a label."""
    return any(len(q.split()) > 1 for q in re.split('["“”]', narration)[1::2])


def is_named(person: Character, narration: str) -> bool:
    return bool(_words(person.name) & _words(narration))


def unmask(state: GameState, name: str, role: str) -> Optional[Character]:
    """Someone already in the scene who turns out to have another name, such as "the stranger"."""
    for person in state.people:
        if person.name in state.present and _words(person.role) & _words(role):
            person.name = name
            return person
    return None


def speaker(state: GameState, action: str) -> Optional[Character]:
    """Who reacts to the player this turn: whoever they address, else whoever is there."""
    here = [p for p in state.people if p.name in state.present and not p.betrayed]
    said = _words(action)
    addressed = [p for p in here if said & (_words(p.name) | _words(p.role))]
    return next(iter(addressed or here), None)


def moment(person: Character) -> Literal["", "tell", "betray"]:
    """Whether this is the turn a person's secret comes out, one way or the other."""
    if person.told or person.betrayed or person.secret == "ordinary":
        return ""
    if person.trust >= TRUST_TELL:
        return "tell"
    if person.secret == "informant" and person.turns_together >= BETRAY_AFTER:
        return "betray"
    return ""


# ---------- acts ----------


def act(state: GameState) -> Tuple[int, str]:
    """Where the story is. Driven by what the player has achieved, or by time if they stall."""
    if len(state.evidence) >= 2 or state.turn >= 16:
        return 3, "The Reckoning"
    if state.evidence or any(p.known for p in state.case.pieces) or state.turn >= 6:
        return 2, "Underground"
    return 1, "The Escape"


ACT_GOALS = {
    1: "Get the player out of the net and give them a first reason to ask who is behind it.",
    2: "Let the player build a picture of the conspiracy while running low on places to hide.",
    3: "Drive towards a final choice: expose the billionaire, bargain, or disappear.",
}
BEAT_EVERY = 3  # turns


def wanted_beat(state: GameState) -> str:
    """The kind of scene the pace calls for."""
    if state.heat >= 70:
        return "RELIEF: a small kindness, a lucky break or a place to breathe"
    if state.heat < 30:
        return "PRESSURE: something new that forces the player to act, but not the hunters"
    return "INTRIGUE: a surprise, a temptation or a hard choice"
