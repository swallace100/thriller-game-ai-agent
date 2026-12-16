"""Heat, dice, the hunter's knowledge, and endings, with the model calls faked."""

import random

import pytest


class Dice:
    """A d20 that always lands on the same number."""

    def __init__(self, value):
        self.value = value

    def randint(self, low, high):
        return self.value

    def choices(self, options, weights):
        return ["ordinary"]


@pytest.fixture
def hunt(fresh_thriller_modules, monkeypatch, tmp_path):
    import agents

    from game import engine, rules
    from game.agents.character import Treatment
    from game.agents.director import Beat
    from game.agents.hunter import HunterMove
    from game.agents.referee import PlayerReport
    from game.agents.scribe import SceneReport
    from game.agents.tracker import HuntReport
    from game.state import GameState

    class Hunt:
        pass

    h = Hunt()
    h.rules, h.engine, h.GameState = rules, engine, GameState
    h.replies = {
        "Narrator Agent": "Rain hides you.",
        "Referee Agent": PlayerReport(summary="You waited."),
        "Tracker Agent": HuntReport(),
        "Hunter Agent": HunterMove(plan="Sweep the block.", sign="A van idles."),
        "Epilogue Agent": "And that was the end.",
        "Scribe Agent": SceneReport(),
        "Character Agent": "Rosa shrugs.",
        "Treatment Agent": Treatment(treatment="neutral"),
        "Director Agent": Beat(beat="The lights go out."),
        "Archivist Agent": "You ran, and you kept running.",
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
        gained, lost = changes.pop("items_gained", []), changes.pop("items_lost", [])
        items = [{"name": n, "after_turn": "carried"} for n in gained]
        items += [{"name": n, "after_turn": "gone"} for n in lost]
        if changes.pop("left_trail", False):
            changes["record"] = "camera"
        hunt = {k: changes.pop(k) for k in list(changes) if k in HuntReport.model_fields}
        h.replies["Referee Agent"] = PlayerReport(summary="You acted.", items=items, **changes)
        h.replies["Tracker Agent"] = HuntReport(**hunt)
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
    assert hunt.state.heat == 40 + hunt.rules.HEAT_SEARCH + hunt.rules.HEAT_MOVED


def test_a_clean_lucky_turn_cools_the_trail(hunt):
    hunt.play()
    assert hunt.state.heat == 40 + hunt.rules.HEAT_SEARCH + hunt.rules.HEAT_CLEAN


def test_renaming_the_same_place_is_not_moving(hunt):
    hunt.state.location, hunt.dice.value = "alley", 8
    hunt.play(location="the dark alley")
    assert hunt.state.heat == 40 + hunt.rules.HEAT_SEARCH


def test_only_the_worst_mistake_counts_and_luck_halves_it(hunt):
    mistakes = dict(seen_by_hunters=True, left_trail=True, made_noise=True)
    rules = hunt.rules
    hunt.play(**mistakes)
    assert hunt.state.heat == 40 + rules.HEAT_SEARCH + rules.HEAT_TRAIL // 2
    hunt.state.heat, hunt.dice.value = 40, 8
    hunt.play(**mistakes)
    assert hunt.state.heat == 40 + rules.HEAT_SEARCH + rules.HEAT_TRAIL


@pytest.mark.parametrize("dice, approached, cost", [(2, False, 25), (8, False, 10), (8, True, 25)])
def test_the_dice_limit_sightings(hunt, dice, approached, cost):
    hunt.dice.value = dice
    hunt.play(seen_by_hunters=True, approached_hunters=approached)
    assert hunt.state.heat == 40 + hunt.rules.HEAT_SEARCH + cost


def test_hiding_for_long_gives_the_hunters_a_fresh_lead(hunt):
    heat = []
    hunt.state.heat = 25
    for i in range(8):
        hunt.play(location=f"hideout{i}")
        heat.append(hunt.state.heat)
    cold = hunt.rules.COLD_TURNS
    assert all(h < hunt.rules.COLD for h in heat[: cold - 1])
    assert heat[cold - 1] == hunt.rules.FRESH_LEAD_HEAT
    assert "hideout" not in hunt.seen["Hunter Agent"][1]


def test_cooling_slows_once_the_trail_is_cold(hunt):
    hunt.state.heat = 20
    hunt.play(location="rooftop", covered_tracks=True)
    rules = hunt.rules
    assert hunt.state.heat == 20 + rules.HEAT_SEARCH - (-rules.MAX_COOLING // 2)


def test_an_open_way_out_does_not_shut_as_the_player_takes_it(hunt):
    hunt.state.turn, hunt.state.heat, hunt.dice.value = 12, 25, 2
    hunt.play(ending_attempt="vanished", seen_by_hunters=True)
    assert hunt.state.ending == "vanished"


def test_digging_up_evidence_gets_noticed(hunt):
    hunt.state.turn, hunt.dice.value = 5, 8
    hunt.play(evidence_found="a lab report")
    assert hunt.state.heat == 40 + hunt.rules.HEAT_SEARCH + hunt.rules.HEAT_EVIDENCE
    hunt.play(evidence_found=hunt.state.case.pieces[1].proof[0])  # too soon
    assert hunt.state.heat == 40 + 2 * hunt.rules.HEAT_SEARCH + hunt.rules.HEAT_EVIDENCE


def test_hunters_leave_the_story_when_the_trail_is_cold(hunt):
    hunt.play()  # the hunters now have a plan
    hunt.state.heat = 10
    hunt.play()
    told = hunt.seen["Narrator Agent"][0]
    assert "A van idles." not in told and "LOST the player" in told


def test_lost_items_stay_lost(hunt):
    hunt.state.add_item("phone")
    hunt.play(items_lost=["phone"])
    hunt.play()
    told = hunt.seen["Narrator Agent"][0]
    assert "No longer has: phone" in told and "never rings" in told
    hunt.state.add_item("Phone")
    assert hunt.state.lost_items == []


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


def test_tracker_failure_keeps_the_players_changes(hunt):
    hunt.replies["Referee Agent"] = type(hunt.replies["Referee Agent"])(
        summary="You took it.", items=[{"name": "map", "after_turn": "carried"}]
    )
    hunt.replies["Tracker Agent"] = ValueError("bad json")
    hunt.game.take_turn("I take the map")
    assert [i.name for i in hunt.state.items] == ["map"]
    assert hunt.state.heat <= 42


def test_hunter_failure_keeps_the_old_plan(hunt):
    hunt.play()
    hunt.replies["Hunter Agent"] = ValueError("bad json")
    hunt.play()
    assert hunt.state.hunter_plan == "Sweep the block."


# ---------- cornered ----------


def test_a_quiet_turn_cannot_corner_the_player(hunt):
    hunt.state.heat, hunt.state.turns_here, hunt.dice.value = 99, 5, 10
    hunt.play()
    assert hunt.state.heat == 99 and not hunt.state.cornered


@pytest.mark.parametrize("mistake", ["seen_by_hunters", "made_noise", "left_trail"])
def test_one_mistake_at_high_heat_corners_the_player(hunt, mistake):
    hunt.state.heat, hunt.dice.value = 99, 10
    hunt.play(**{mistake: True})
    assert hunt.state.heat == 100 and hunt.state.cornered


def test_cornered_then_caught(hunt):
    hunt.state.heat, hunt.dice.value = 90, 10
    hunt.play(seen_by_hunters=True)
    assert hunt.state.cornered and not hunt.state.ending

    hunt.dice.value = 2
    hunt.play()
    assert hunt.state.ending == "captured"
    assert "final scene" in hunt.seen["Narrator Agent"][0]
    assert hunt.state.history[-1]["content"].endswith("And that was the end.")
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
    for _ in range(8):
        piece = next(p for p in hunt.state.case.pieces if not p.found)
        hunt.play(evidence_found=piece.proof[0])
        found.append(len(hunt.state.evidence))
    assert found == [0, 0, 1, 1, 1, 2, 2, 2]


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
