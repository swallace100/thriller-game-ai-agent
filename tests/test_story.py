"""The case, the people, the pace and the story's memory, with the model calls faked."""

import random

import pytest

from tests.test_hunt import hunt  # noqa: F401  (fixture)


@pytest.fixture
def meet(hunt):  # noqa: F811
    """Put someone in the scene, with a secret of our choosing."""
    from game.agents.scribe import SceneReport
    from game.story import Character

    def _meet(secret="ordinary", **changes):
        person = Character(name="Rosa", role="night-shift waitress", secret=secret, **changes)
        hunt.state.people.append(person)
        hunt.state.present = ["Rosa"]
        hunt.replies["Scribe Agent"] = SceneReport(people=[{"name": "Rosa", "role": "waitress"}])
        return person

    return _meet


def _treat(hunt, treatment):  # noqa: F811
    hunt.replies["Treatment Agent"].treatment = treatment


def _known(state):
    return [p.known for p in state.case.pieces]


# ---------- the case ----------


def test_every_case_can_be_solved(hunt):  # noqa: F811
    from game.story import deal_case, match_find

    for seed in range(50):
        hunt.state.case = deal_case(random.Random(seed))
        pieces = hunt.state.case.pieces
        assert len(pieces) == hunt.rules.EVIDENCE_NEEDED
        for piece in pieces:
            assert "{" not in piece.what + piece.hint + piece.where
            assert piece.area in piece.hint and piece.area in piece.where
            # Being in the right place, or naming the proof, is enough, and never finds another
            hunt.state.location = piece.where
            assert match_find(hunt.state, "an envelope") is piece
            hunt.state.location = ""
            assert match_find(hunt.state, piece.what) is piece


def test_made_up_proof_does_not_count(hunt):  # noqa: F811
    hunt.state.turn = 5
    hunt.play(evidence_found="a matchbook")
    assert hunt.state.evidence == [] and not any(_known(hunt.state))


def test_made_up_proof_is_turned_into_a_lead(hunt):  # noqa: F811
    hunt.state.turn = 5
    piece = hunt.state.case.pieces[0]

    def told():
        return hunt.seen["Narrator Agent"][0]

    hunt.play(evidence_found="a leather file")
    assert "a leather file" not in told()
    hunt.dice.value = 2  # even a bad roll must not leave the player holding a mystery
    hunt.play()
    assert "a leather file" in told() and piece.hint in told()
    hunt.replies["Narrator Agent"] = f"It proves nothing, but a stamp says {piece.area}."
    hunt.play()  # the last scene didn't get round to it, so the narrator is told again
    assert "a leather file" in told() and piece.known
    hunt.play()
    assert "a leather file" not in told()


def test_real_proof_is_never_called_fake(hunt):  # noqa: F811
    proof = hunt.state.case.pieces[0].proof[0]
    hunt.play(evidence_found=proof)  # too early to count, but it is the real thing
    assert hunt.state.evidence == [] and hunt.state.false_find == ""
    hunt.play()
    hunt.play(evidence_found=proof)
    assert len(hunt.state.evidence) == 1 and hunt.state.false_find == ""


def test_a_find_that_names_a_lead_is_not_a_dead_end(hunt):  # noqa: F811
    hunt.replies["Narrator Agent"] = "A receipt from a clinic in Astoria."
    hunt.play(evidence_found="a receipt")
    assert hunt.state.false_find == "" and _known(hunt.state) == [True, False, False]


@pytest.mark.parametrize(
    "action, dice, lead",
    [
        ("I search the van for papers", 15, True),
        ("I open the dead man's briefcase", 15, True),
        ("I ask the driver who is hunting me", 15, True),
        ("I ask the driver his name", 15, False),
        ("I look around", 15, False),
        ("I run", 15, False),
        ("I search the van for papers", 2, False),
    ],
)
def test_looking_for_answers_turns_up_a_lead(hunt, action, dice, lead):  # noqa: F811
    hunt.dice.value = dice
    hunt.play(action)
    assert (hunt.state.case.pieces[0].hint in hunt.seen["Narrator Agent"][0]) is lead


def test_hunters_never_join_the_cast(hunt):  # noqa: F811
    from game.agents.scribe import SceneReport

    hunt.replies["Narrator Agent"] = '"Check the alley," one of them says.'
    people = [{"name": "Silas", "role": "suit in dark coat"}, {"name": "Roy", "role": "agents"}]
    hunt.replies["Scribe Agent"] = SceneReport(people=people)
    hunt.play()
    assert hunt.state.people == []


def test_leads_come_one_at_a_time(hunt):  # noqa: F811
    first, second, _ = hunt.state.case.pieces
    first.known = True
    hunt.play("I search the van")
    assert second.hint not in hunt.seen["Narrator Agent"][0]
    first.found = True
    hunt.play("I search the van")
    assert second.hint in hunt.seen["Narrator Agent"][0]


def test_a_witness_keeps_their_secret_until_they_trust_you(hunt, meet):  # noqa: F811
    rosa = meet("witness")
    hunt.play("I ask Rosa who is hunting me")
    assert hunt.state.case.pieces[0].hint not in hunt.seen["Narrator Agent"][0]
    hunt.play("I search the lost-and-found box")  # but she can't stop the player looking
    assert hunt.state.case.pieces[0].hint in hunt.seen["Narrator Agent"][0]
    rosa.secret = "ordinary"
    hunt.play("I ask Rosa who is hunting me")
    assert hunt.state.case.pieces[0].hint in hunt.seen["Narrator Agent"][0]


def test_proof_must_be_found_not_heard_about(hunt):  # noqa: F811
    hunt.state.turn = 5
    hunt.play(location="laundromat", evidence_found="he says the clinic sold the results")
    assert hunt.state.evidence == []
    hunt.play(location="clinic")
    hunt.play(location="records room", evidence_found="a torn page with your name")
    assert hunt.state.evidence == [hunt.state.case.pieces[0].what]


def test_the_board_lists_the_leads_the_story_named(hunt):  # noqa: F811
    from game.ui_shared import status_markdown

    first, second, _ = hunt.state.case.pieces
    hunt.replies["Narrator Agent"] = f"Go to {second.area.upper()}, she says."
    hunt.play()
    assert _known(hunt.state) == [False, True, False]
    panel = status_markdown(hunt.state)
    assert second.hint in panel and first.hint not in panel


def test_the_narrator_only_hears_of_proof_where_it_is(hunt):  # noqa: F811
    piece = hunt.state.case.pieces[0]

    def told():
        return hunt.seen["Narrator Agent"][0]

    hunt.play("I go to the clinic")
    assert piece.what not in told()  # too early
    hunt.state.turn = 5
    hunt.play("I search the alley")
    assert piece.what not in told()
    hunt.play("I go to the clinic")
    assert piece.what in told()
    hunt.play(location="the clinic")
    hunt.play("I search the desk")
    assert piece.what in told()


def test_the_narrator_knows_where_a_lead_goes(hunt):  # noqa: F811
    piece = hunt.state.case.pieces[0]
    piece.known, hunt.state.turn = True, 5

    def told():
        return hunt.seen["Narrator Agent"][0]

    hunt.replies["Narrator Agent"] = f"You reach {piece.where}."
    hunt.play("I go where she told me", location="back office")
    assert piece.where in told() and piece.what not in told()
    hunt.replies["Narrator Agent"] = "Dust. Drawers."
    for _ in range(2):  # they are still there, whatever the scene or the location calls it
        hunt.play("I search the desk", location="back office")
        assert piece.what in told()
    hunt.play(location="cold room", evidence_found="three folders")  # no words code would know
    assert hunt.state.evidence == [piece.what] and hunt.state.false_find == ""
    piece.found, hunt.state.evidence = False, []
    hunt.play("I leave", location="river")
    hunt.play("I search the desk", location="river")
    assert piece.what not in told()


# ---------- people ----------


def test_the_cast_is_remembered(hunt):  # noqa: F811
    from game.agents.scribe import SceneReport

    seen = [{"name": "Rosa Diaz", "role": "waitress"}, {"name": "Dr. Chen", "role": "vet"}]
    hunt.replies["Scribe Agent"] = SceneReport(people=seen)
    hunt.replies["Narrator Agent"] = 'A sign says "OPEN".'
    hunt.play()
    assert hunt.state.people == []  # nobody has spoken yet
    hunt.replies["Narrator Agent"] = '"You look cold," she says.'
    hunt.play()
    hunt.replies["Scribe Agent"] = SceneReport(
        people=[{"name": "Rosa", "role": "cook"}, {"name": "Dr. Wells", "role": "surgeon"}]
    )
    hunt.play()
    assert [p.name for p in hunt.state.people] == ["Rosa Diaz", "Dr. Chen", "Dr. Wells"]
    assert hunt.state.present == ["Rosa Diaz", "Dr. Wells"]


def test_people_left_behind_are_remembered_but_not_present(hunt, meet):  # noqa: F811
    meet()
    hunt.replies["Scribe Agent"].people[0].at_the_end = "elsewhere"
    hunt.play("I run")
    assert [p.name for p in hunt.state.people] == ["Rosa"] and hunt.state.present == []
    hunt.replies["Scribe Agent"].people[0].at_the_end = "with the player"
    hunt.play()  # the scribe thinks she is here, but the scene never mentions her
    assert hunt.state.present == []
    hunt.replies["Narrator Agent"] = "Rosa waves from across the street."
    hunt.play()
    assert hunt.state.present == ["Rosa"]


def test_the_person_addressed_is_the_one_who_reacts(hunt, meet):  # noqa: F811
    from game.story import Character, speaker

    rosa = meet()
    vet = Character(name="Dr. Chen", role="tired vet")
    hunt.state.people.append(vet)
    assert speaker(hunt.state, "I ask Chen for help") is rosa  # Chen isn't here
    hunt.state.present.append(vet.name)
    assert speaker(hunt.state, "I ask Chen for help") is vet
    assert speaker(hunt.state, "I talk to the vet") is vet
    assert speaker(hunt.state, "I wait") is rosa


def test_reactions_reach_the_narrator_but_secrets_do_not(hunt, meet):  # noqa: F811
    from game.story import SECRETS

    meet("informant")
    hunt.play("I sit down")
    assert "Rosa shrugs." in hunt.seen["Narrator Agent"][0]
    assert SECRETS["informant"] in hunt.seen["Character Agent"][0]
    assert SECRETS["informant"] not in hunt.seen["Narrator Agent"][0]


def test_a_witness_who_is_won_over_gives_a_clue(hunt, meet):  # noqa: F811
    rosa = meet("witness")
    _treat(hunt, "kind")
    hunt.play()
    hunt.play()
    assert rosa.trust == 5 and not rosa.told
    hunt.play()
    assert rosa.told and _known(hunt.state) == [True, False, False]
    assert hunt.state.case.pieces[0].hint in hunt.seen["Character Agent"][0]
    hunt.play()
    assert _known(hunt.state) == [True, False, False]


def test_a_helper_cools_the_trail(hunt, meet):  # noqa: F811
    meet("helper", trust=5)
    hunt.state.heat = 60
    hunt.play()
    rules = hunt.rules
    assert hunt.state.heat == 60 + rules.HEAT_SEARCH + rules.HEAT_CLEAN + rules.HEAT_SHELTERED
    assert not any(_known(hunt.state))


def test_an_informant_sells_out_a_player_who_stays(hunt, meet):  # noqa: F811
    from game.story import BETRAY_AFTER, trust_label

    rosa = meet("informant")
    hunt.state.location = "diner"
    for _ in range(BETRAY_AFTER):
        hunt.play()
    assert not rosa.betrayed
    heat = hunt.state.heat
    hunt.play()
    assert rosa.betrayed and trust_label(rosa) == "sold you out"
    assert hunt.state.heat > heat and hunt.state.last_known_location == "diner"
    assert "diner" in hunt.seen["Hunter Agent"][1]
    assert hunt.state.present == []


def test_a_betrayal_can_corner_the_player(hunt, meet):  # noqa: F811
    meet("informant", turns_together=9)
    hunt.state.heat = 90
    hunt.play()
    assert hunt.state.cornered


def test_an_informant_who_is_won_over_does_not_call(hunt, meet):  # noqa: F811
    rosa = meet("informant")
    _treat(hunt, "kind")
    for _ in range(6):
        hunt.play()
    assert rosa.told and not rosa.betrayed


def test_a_silent_character_changes_nothing(hunt, meet):  # noqa: F811
    rosa = meet("informant", turns_together=9)
    hunt.replies["Character Agent"] = ValueError("bad json")
    hunt.play()
    assert not rosa.betrayed and rosa.turns_together == 9


def test_a_stranger_who_gives_their_name_is_still_the_same_person(hunt, meet):  # noqa: F811
    from game.agents.scribe import SceneReport

    rosa = meet()
    rosa.name, hunt.state.present = "The stranger", ["The stranger"]
    hunt.replies["Scribe Agent"] = SceneReport(people=[{"name": "Rosa", "role": "waitress"}])
    hunt.play()
    assert [p.name for p in hunt.state.people] == ["Rosa"] == hunt.state.present


# ---------- pace and memory ----------


def test_the_directors_beat_is_played_once(hunt):  # noqa: F811
    from game.story import BEAT_EVERY

    for _ in range(BEAT_EVERY):
        hunt.play()
        assert "The lights go out." not in hunt.seen["Narrator Agent"][0]
    hunt.play()
    assert "The lights go out." in hunt.seen["Narrator Agent"][0]
    hunt.play()
    assert "The lights go out." not in hunt.seen["Narrator Agent"][0]


def test_the_story_moves_through_its_acts(hunt):  # noqa: F811
    from game.story import act

    assert act(hunt.state)[0] == 1
    hunt.state.case.pieces[0].known = True
    assert act(hunt.state)[0] == 2
    hunt.state.evidence = ["a", "b"]
    assert act(hunt.state)[0] == 3


def test_old_events_are_folded_into_the_chronicle(hunt):  # noqa: F811
    from game.agents.archivist import ARCHIVE_EVERY

    for _ in range(ARCHIVE_EVERY):
        hunt.play()
    assert hunt.state.chronicle == "You ran, and you kept running."
    hunt.play()
    told = hunt.seen["Narrator Agent"][0]
    assert "You ran, and you kept running." in told and "- You acted." not in told


def test_a_failed_archivist_loses_nothing(hunt):  # noqa: F811
    from game.agents.archivist import ARCHIVE_EVERY

    hunt.replies["Archivist Agent"] = RuntimeError("boom")
    for _ in range(ARCHIVE_EVERY + 1):
        hunt.play()
    assert hunt.state.archived == 0
    assert "- You acted." in hunt.seen["Narrator Agent"][0]


# ---------- the two halves of a turn ----------


def test_the_scene_comes_before_its_consequences(hunt):  # noqa: F811
    turn = hunt.game.play("I wait")
    assert next(turn) == "Rain hides you."
    assert hunt.state.turn == 0 and "Referee Agent" not in hunt.seen
    assert next(turn) == "Rain hides you."
    assert hunt.state.turn == 1


def test_a_scene_the_player_has_read_counts_even_if_they_leave(hunt, tmp_path):  # noqa: F811
    turn = hunt.game.play("I wait")
    next(turn)
    turn.close()
    saved = hunt.GameState.load_json(str(tmp_path / "save.json"))
    assert saved.turn == 1 and len(saved.history) == 2
    hunt.play()  # and the game isn't stuck
    assert hunt.state.turn == 2


def test_the_story_survives_saving(hunt, meet):  # noqa: F811
    meet("witness", trust=5, memory=["You paid."])
    for _ in range(3):
        hunt.play()
    saved = hunt.state.to_dict()
    assert hunt.GameState.from_dict(saved).to_dict() == saved
