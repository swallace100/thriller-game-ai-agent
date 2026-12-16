"""Heat, dice, the hunter's knowledge, and endings, with the model calls faked."""

import random

import pytest


class Dice:
    """A d20 that always lands on the same number."""

    def __init__(self, value):
        self.value = value

    def randint(self, low, high):
        return self.value


@pytest.fixture
def hunt(fresh_thriller_modules, monkeypatch, tmp_path):
    import agents

    from game import engine, rules
    from game.agents.hunter import HunterMove
    from game.agents.referee import TurnUpdate
    from game.state import GameState

    class Hunt:
        pass

    h = Hunt()
    h.rules, h.engine, h.TurnUpdate, h.GameState = rules, engine, TurnUpdate, GameState
    h.replies = {
        "Narrator Agent": "Rain hides you.",
        "Referee Agent": TurnUpdate(summary="You waited."),
        "Hunter Agent": HunterMove(plan="Sweep the block.", sign="A van idles."),
        "Epilogue Agent": "And that was the end.",
    }
    h.seen = {}

    async def run(agent, message, run_config=None):
        h.seen[agent.name] = (agent.instructions, message)
        out = h.replies[agent.name]
        if isinstance(out, Exception):
            raise out
        return type("Result", (), {"final_output": out})()

    monkeypatch.setattr(agents.Runner, "run", staticmethod(run))
    monkeypatch.delenv("LLM_PROVIDER", raising=False)

    h.state = GameState.new_game()
    h.state.remove_item("phone")  # most tests don't want the tracking rules
    h.dice = Dice(15)
    h.game = engine.GameSession(h.state, str(tmp_path / "save.json"), h.dice)

    def play(action="I act", **changes):
        changes.setdefault("summary", "You acted.")
        h.replies["Referee Agent"] = TurnUpdate(**changes)
        return h.game.take_turn(action)

    h.play = play
    return h


# ---------- dice ----------


@pytest.mark.parametrize(
    "value, injuries, heat, expected",
    [
        (11, 0, 40, "success"),
        (10, 0, 40, "cost"),
        (5, 0, 40, "failure"),
        (11, 1, 40, "cost"),
        (11, 0, 70, "cost"),
    ],
)
def test_roll(hunt, value, injuries, heat, expected):
    hunt.state.injuries = ["cut"] * injuries
    hunt.state.heat = heat
    assert hunt.rules.roll(hunt.state, Dice(value)) == expected


# ---------- heat ----------


def test_moving_unseen_cools_the_trail(hunt):
    hunt.dice.value = 8
    hunt.play(location="rooftop")
    assert hunt.state.heat == 40 + hunt.rules.HEAT_MOVED


def test_a_clean_lucky_turn_cools_the_trail(hunt):
    hunt.play()
    assert hunt.state.heat == 40 + hunt.rules.HEAT_CLEAN


def test_renaming_the_same_place_is_not_moving(hunt):
    hunt.state.location, hunt.dice.value = "alley", 8
    hunt.play(location="the dark alley")
    assert hunt.state.heat == 40


def test_only_the_worst_mistake_counts_and_luck_halves_it(hunt):
    mistakes = dict(seen_by_hunters=True, left_trail=True, made_noise=True)
    hunt.play(**mistakes)
    assert hunt.state.heat == 40 + hunt.rules.HEAT_SEEN // 2
    hunt.state.heat, hunt.dice.value = 40, 8
    hunt.play(**mistakes)
    assert hunt.state.heat == 40 + hunt.rules.HEAT_SEEN


def test_staying_put_heats_up(hunt):
    hunt.dice.value = 8
    for _ in range(hunt.rules.LINGER_TURNS + 1):
        hunt.play()
    assert hunt.state.heat > 40


def test_phone_keeps_the_hunters_close_until_it_is_gone(hunt):
    hunt.state.add_item("phone")
    hunt.state.heat = hunt.rules.PHONE_FLOOR
    hunt.play(location="rooftop", covered_tracks=True)
    assert hunt.state.heat == hunt.rules.PHONE_FLOOR
    assert "rooftop" in hunt.state.leads[-1]

    hunt.play(location="alley", items_lost=["phone"], covered_tracks=True)
    assert hunt.state.heat < hunt.rules.PHONE_FLOOR
    assert hunt.state.last_known_location == "rooftop"


@pytest.mark.parametrize(
    "item, tracked",
    [("phone", True), ("smartphone", True), ("burner phone", False), ("phone charger", False)],
)
def test_which_phones_are_tracked(hunt, item, tracked):
    hunt.state.add_item(item)
    assert hunt.rules.has_tracked_phone(hunt.state) is tracked


# ---------- the hunter ----------


def test_hunter_never_learns_what_it_could_not_know(hunt):
    hunt.play("I sneak to the lighthouse", location="lighthouse", items_gained=["flare gun"])
    instructions, message = hunt.seen["Hunter Agent"]
    for secret in ("lighthouse", "flare gun", "Rain hides you"):
        assert secret not in instructions + message

    hunt.play(location="lighthouse", left_trail=True, trace="A card was used at the lighthouse.")
    assert "A card was used at the lighthouse." in hunt.seen["Hunter Agent"][1]
    assert "LAST KNOWN LOCATION: lighthouse" in hunt.seen["Hunter Agent"][1]


def test_narrator_acts_out_the_hunters_plan(hunt):
    hunt.play()
    hunt.play()
    assert "A van idles." in hunt.seen["Narrator Agent"][0]


def test_hunter_failure_keeps_the_old_plan(hunt):
    hunt.play()
    hunt.replies["Hunter Agent"] = ValueError("bad json")
    hunt.play()
    assert hunt.state.hunter_plan == "Sweep the block."


# ---------- cornered ----------


def test_cornered_then_caught(hunt):
    hunt.state.heat, hunt.dice.value = 90, 10
    hunt.play(seen_by_hunters=True)
    assert hunt.state.cornered and not hunt.state.ending

    hunt.dice.value = 2
    hunt.play()
    assert hunt.state.ending == "captured"
    assert "final scene" in hunt.seen["Narrator Agent"][0]
    with pytest.raises(hunt.engine.GameOver):
        hunt.play()


def test_cornered_then_away(hunt):
    hunt.state.heat, hunt.state.cornered, hunt.dice.value = 100, True, 20
    hunt.play(location="sewer", seen_by_hunters=True)
    assert not hunt.state.cornered and not hunt.state.ending
    assert hunt.state.heat == 55


def test_failed_turn_changes_nothing(hunt):
    hunt.state.heat, hunt.state.cornered, hunt.dice.value = 100, True, 1
    before = hunt.state.to_dict()
    hunt.replies["Narrator Agent"] = RuntimeError("server down")
    with pytest.raises(RuntimeError):
        hunt.play()
    assert hunt.state.to_dict() == before


# ---------- evidence and endings ----------


def test_evidence_takes_time_to_find(hunt):
    found = []
    for i in range(8):
        hunt.play(evidence_found=f"file {i}")
        found.append(len(hunt.state.evidence))
    assert found == [0, 0, 0, 1, 1, 1, 1, 2]


def test_endings_stay_locked_until_earned(hunt):
    for attempt in ("exposed", "vanished", "deal"):
        hunt.play(ending_attempt=attempt)
        assert hunt.state.ending == ""


@pytest.mark.parametrize(
    "ending, setup",
    [
        ("exposed", dict(evidence=["a", "b", "c"])),
        ("vanished", dict(turn=12, heat=10)),
        ("deal", dict(turn=8, evidence=["a"])),
        ("collapsed", dict(injuries=["a", "b", "c", "d"])),
    ],
)
def test_endings(hunt, ending, setup):
    for name, value in setup.items():
        setattr(hunt.state, name, value)
    reply = hunt.play(ending_attempt=ending if ending != "collapsed" else "none")
    assert hunt.state.ending == ending
    assert reply.endswith("And that was the end.")


def test_epilogue_failure_still_ends_the_story(hunt):
    from game.content import ENDINGS

    hunt.state.evidence = ["a", "b", "c"]
    hunt.replies["Epilogue Agent"] = RuntimeError("boom")
    reply = hunt.play(ending_attempt="exposed")
    assert hunt.state.ending == "exposed"
    assert ENDINGS["exposed"][1] in reply


def test_status_panel(hunt):
    from game.ui_shared import status_markdown

    assert "Ways out" in status_markdown(hunt.state)
    for ending in ("captured", "collapsed", "exposed", "vanished", "deal"):
        hunt.state.ending = ending
        assert "You lasted" in status_markdown(hunt.state)


def test_hunt_survives_saving_and_old_saves_still_load(hunt):
    hunt.play(location="rooftop", left_trail=True, trace="Seen on a roof camera.")
    saved = hunt.state.to_dict()
    assert hunt.GameState.from_dict(saved).to_dict() == saved

    old = {"items": [{"name": "phone"}], "location": "alley", "history": []}
    loaded = hunt.GameState.from_dict(old)
    assert loaded.heat == 40 and loaded.ending == "" and loaded.leads


def test_dice_are_fair(hunt):
    rng = random.Random(0)
    rolls = [hunt.rules.roll(hunt.state, rng) for _ in range(4000)]
    assert 0.45 < rolls.count("success") / 4000 < 0.55
    assert 0.21 < rolls.count("failure") / 4000 < 0.29
