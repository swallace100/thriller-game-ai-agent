from __future__ import annotations

from typing import Optional

from agents import Agent

from .. import rules
from ..config import LOG_ENTRIES
from ..content import ENDINGS, GAME_STORY, NARRATOR_INTRO
from ..llm import agent_options, get_settings
from ..state import GameState
from ..story import Character, act, next_clue
from ..tools import make_query_web_research_tool

RESEARCH_HINT = """
If you require real-world facts, call the tool `query_web_research_agent` with a concise question.
Never mention tools or research in your reply.
"""


PHONE_GONE = " That includes their old phone: it never rings, buzzes or tracks them again."
LOST_ITEMS = 6

DICE = {
    "success": "it works.",
    "cost": "it works, but something goes wrong with it: noise, an injury, a loss or a delay.",
    "failure": "it fails, and the failure makes things worse.",
}

ENDING_NAMES = {
    "exposed": "getting the evidence out to the public",
    "vanished": "disappearing for good into a new life",
    "deal": "striking a bargain with the billionaire",
}


def _hunter_directions(state: GameState, outcome: rules.Outcome) -> list[str]:
    """Keeps the hunters on the page in step with the heat the player can see."""
    if state.heat < rules.COLD:
        return [
            "- The hunters have LOST the player and are far away. No agents, suits, drones, vans or "
            "SUVs appear, are heard or are hinted at this turn, and nothing tracks the player. "
            "Unless the player goes looking for them, find the tension elsewhere: strangers, "
            "money, hunger, weather, memories, what the player still doesn't know."
        ]
    lines = [f"- How close the hunters are: {rules.heat_label(state.heat)}."]
    if state.hunter_sign:
        lines.append(
            f"- The hunters' secret plan: {state.hunter_plan} If it could reach the player "
            f"where they are, let them notice a sign of it, such as: {state.hunter_sign} "
            "Never explain the plan."
        )
    lines.append(
        "- Hunters may spot, chase or grab at the player this turn if the player takes a risk near "
        "them, but must not capture them or knock them out: end with the player free to act."
        if outcome == "failure"
        else "- NO hunter sees, recognizes, reaches or chases the player this turn, unless the "
        "player walks up to one or attacks one. Hunters can be near, but they don't notice."
    )
    return lines


def _case_directions(state: GameState, outcome: rules.Outcome) -> list[str]:
    """Where proof and leads can turn up, so the mystery has one answer and can be solved."""
    case = state.case
    if state.evidence:
        lines = [f"- The billionaire is {case.villain}, who runs the hunt through {case.company}."]
    else:
        # Told the name, a small model has the player blurt it out long before they learn it
        lines = ["- Nobody here knows the billionaire's name or company. Never make one up."]
    unfound = [p for p in case.pieces if not p.found]
    if unfound and len(state.evidence) < rules.EVIDENCE_NEEDED:
        if rules.can_find_evidence(state):
            places = "; ".join(f"at {p.where}: {p.what}" for p in unfound)
            lines.append(
                f"- Proof exists ONLY in these places: {places}. If the player searches one of "
                "them, let them find it there and say exactly what it is. Nowhere else has proof."
            )
        else:
            lines.append("- The player finds no new proof this turn.")
    clue = next_clue(state)
    if clue and outcome != "failure":
        lines.append(
            "- If the player investigates, searches for answers or asks someone about the hunt, "
            f"let them learn this: {clue.hint} Otherwise don't bring it up."
        )
    return lines


def _people_directions(state: GameState, person: Optional[Character], does: str) -> list[str]:
    lines = []
    if person and does:
        lines.append(
            f"- {person.name}, {person.role}, is here and reacts like this: {does} Show it, with "
            "their words, unless the player has made it impossible."
        )
    others = [
        f"{p.name} ({p.role})" for p in state.people if p.name in state.present and p is not person
    ]
    if others:
        lines.append(f"- Also here: {', '.join(others)}.")
    return lines


def turn_directions(
    state: GameState, outcome: rules.Outcome, person: Optional[Character] = None, does: str = ""
) -> str:
    """What the rules have decided about this turn, for the narrator to act out."""
    if state.cornered and outcome == "failure":
        return (
            "- The hunters had the player cornered. Whatever they try now fails, and they are "
            f"caught.\n- This is the final scene of the game. {ENDINGS['captured'][2]}"
        )
    lines = []
    if state.cornered:
        lines.append(
            "- The hunters have the player cornered. What the player tries now barely works: "
            "they break away and get out of sight, somewhere new."
        )
        if outcome == "cost":
            lines.append("- It costs them: an injury or something they carry.")
    else:
        lines.append(
            "- The dice: if the player's action is dangerous or someone opposes it, "
            f"{DICE[outcome]} If it is ordinary, like looking or talking, ignore the dice."
        )
        lines += _hunter_directions(state, outcome)
        if rules.has_tracked_phone(state):
            lines.append("- The hunters are tracking the player's phone. Hint at it now and then.")

        lines += _people_directions(state, person, does)
        if state.beat:
            lines.append(f"- Make this happen, if it fits the player's action: {state.beat}")
        elif state.turns_here >= rules.LINGER_TURNS - 1:
            lines.append(
                "- This scene has gone on long enough. Open a clear way out to a different kind of "
                "place, such as a street, a diner, a clinic, a library or a train. If the player "
                "is already leaving, have them arrive there now."
            )

    lines += _case_directions(state, outcome)
    for ending, missing in rules.locked_endings(state).items():
        if missing:
            lines.append(f"- {ENDING_NAMES[ending].capitalize()} can't succeed yet.")
        else:
            lines.append(
                f"- If the player tries {ENDING_NAMES[ending]}, let it succeed completely, this turn, "
                "whatever the dice say. "
                "Now and then, let them notice a chance to."
            )
    return "\n".join(lines)


def _story_so_far(state: GameState) -> str:
    events = state.game_log[state.archived :][-LOG_ENTRIES:]
    recent = "\n".join(f"- {e.entry}" for e in events)
    return "\n".join(part for part in (state.chronicle, recent) if part) or "- (nothing yet)"


def make_narrator(
    state: GameState,
    outcome: rules.Outcome,
    person: Optional[Character] = None,
    does: str = "",
    web_agent: Optional[Agent] = None,
) -> Agent:
    number, title = act(state)
    instructions = f"""
You are the narrator and game master for a text thriller.

World:
{GAME_STORY}

Opening scene (the player has already read this):
{NARRATOR_INTRO}

What has happened so far (act {number}, {title}):
{_story_so_far(state)}

The player right now:
- Location: {state.location or "unknown"}
- Carrying: {", ".join(i.name for i in state.items) or "nothing"}
- No longer has: {", ".join(state.lost_items[-LOST_ITEMS:]) or "nothing lost yet"}
- Injuries: {", ".join(state.injuries) or "none"}
- Evidence found: {", ".join(state.evidence) or "none"}

This turn (secret directions; act them out, never mention them):
{turn_directions(state, outcome, person, does)}

Rules:
- Continue from the last scene. Keep names, places and facts consistent with what has happened.
- The player does only what they typed. Never make them pick something up, move, speak or
  decide on their own. Describe what is there and stop where they must choose.
- The player can only use what they carry or what is in the scene. If they try something
  impossible, narrate the attempt failing.
- Things the player no longer has are gone. They can't be used, heard or felt, and can't give the
  player away.{PHONE_GONE if not rules.has_tracked_phone(state) else ""}
- Call the player "you". Never state or assume their name, gender or age.
- Say plainly when the player gains or loses an item, gets hurt, or moves somewhere new.
- Keep replies vivid, cinematic and grounded, in at most 150 words.
- Write only the story. No notes, headings or bracketed asides.
{RESEARCH_HINT if web_agent is not None else ""}
""".strip()

    return Agent(
        name="Narrator Agent",
        instructions=instructions,
        tools=[make_query_web_research_tool(web_agent, state)] if web_agent is not None else [],
        **agent_options(get_settings().model),
    )


def make_epilogue(state: GameState, ending: str) -> Agent:
    """Writes the last scene once the rules have decided how the game ends."""
    return Agent(
        name="Epilogue Agent",
        instructions=f"""
You write the final scene of a text thriller, in the second person and present tense, at most 150 words.

World:
{GAME_STORY}

The billionaire: {state.case.villain}, of {state.case.company}

What happened:
{_story_so_far(state)}

People the player met: {", ".join(f"{p.name} ({p.role})" for p in state.people) or "nobody"}

Evidence the player found: {", ".join(state.evidence) or "none"}

How it ends: {ENDINGS[ending][2]}

Continue straight from the last scene and call back to something the player did. Close the story:
no choices, no questions, no headings.
Call the player "you". Never state or assume their name, gender or age.
""".strip(),
        **agent_options(get_settings().model),
    )
