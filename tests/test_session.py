"""Turns, the referee, saves and model settings, with the model calls faked."""

import asyncio

import pytest


@pytest.fixture
def game(fresh_thriller_modules, monkeypatch, tmp_path):
    """Fresh modules, a temp save folder, and a script for what the agents say."""
    import agents

    from game import llm, router
    from game.agents.referee import PlayerReport

    monkeypatch.setenv("THRILLER_SAVE_DIR", str(tmp_path / "saves"))
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    for name in ("LLM_MODEL", "LLM_BASE_URL", "LLM_REFEREE_MODEL", "LLM_REASONING_EFFORT"):
        monkeypatch.delenv(name, raising=False)

    class Game:
        calls = []
        update = PlayerReport(summary="You waited.")
        narration = "The stairwell goes quiet."

    Game.llm, Game.router, Game.PlayerReport = llm, router, PlayerReport
    Game.calls = []

    async def run(agent, message, run_config=None):
        Game.calls.append((agent, message, asyncio.get_running_loop()))
        out = Game.update if agent.name == "Referee Agent" else Game.narration
        if isinstance(out, Exception):
            raise out
        return type("Result", (), {"final_output": out})()

    monkeypatch.setattr(agents.Runner, "run", staticmethod(run))
    return Game


def carried_or_gone(items):
    return [{"name": n, "after_turn": a} for n, a in items.items()]


def names(state):
    return [i.name for i in state.items]


def test_narrator_gets_recent_history_and_state(game):
    r = game.router.Router()
    gid, state = r.open()
    assert r.handle(gid, "I hide") is None
    game.calls.clear()
    assert r.handle(gid, "I wait") is None

    narrator, messages, _ = game.calls[0]
    assert [m["content"] for m in messages] == ["I hide", game.narration, "I wait"]
    assert "phone" in narrator.instructions
    assert "You waited." in narrator.instructions


def test_long_games_send_only_recent_turns(game):
    from game.config import HISTORY_TURNS

    r = game.router.Router()
    gid, state = r.open()
    for i in range(HISTORY_TURNS + 3):
        r.handle(gid, f"action {i}")
    messages = [m for a, m, _ in game.calls if a.name == "Narrator Agent"][-1]
    assert len(messages) == 2 * HISTORY_TURNS + 1
    assert messages[0]["role"] == "user"
    assert len(state.history) == 2 * (HISTORY_TURNS + 3)


def test_every_turn_uses_the_same_event_loop(game):
    r = game.router.Router()
    gid, _ = r.open()
    r.handle(gid, "one")
    r.handle(gid, "two")
    assert len({id(loop) for _, _, loop in game.calls}) == 1
    assert not game.calls[0][2].is_closed()


def test_referee_update_is_applied(game):
    r = game.router.Router()
    gid, state = r.open()
    game.update = game.PlayerReport(
        summary="You fought your way out.",
        injuries_gained=["cut hand"],
        location="fire escape",
        items=carried_or_gone({"kitchen knife": "carried", "Phone": "carried", "flare": "gone"}),
    )
    r.handle(gid, "fight")
    assert names(state) == ["phone", "kitchen knife"]
    assert state.injuries == ["cut hand"]
    assert state.location == "fire escape"
    assert state.game_log[-1].entry == "You fought your way out."

    game.update = game.PlayerReport(
        summary="You patched up.",
        injuries_healed=["Cut hand"],
        items=carried_or_gone({"knife": "gone"}),
    )
    r.handle(gid, "bandage")
    assert names(state) == ["phone"]
    assert state.injuries == []
    assert state.location == "fire escape"


def test_ambiguous_item_name_removes_nothing(game):
    from game.state import GameState

    state = GameState()
    state.add_item("car key")
    state.add_item("house key")
    assert not state.remove_item("key")
    assert state.remove_item("House Key")
    assert names(state) == ["car key"]


def test_referee_failure_keeps_the_story(game):
    r = game.router.Router()
    gid, state = r.open()
    game.update = ValueError("not json")
    assert r.handle(gid, "I hide") is None
    assert state.history[-1]["content"] == game.narration
    assert names(state) == ["phone"]
    assert "I hide" in state.game_log[-1].entry


def test_failed_narration_changes_nothing(game):
    r = game.router.Router()
    gid, state = r.open()
    before = state.to_dict()
    game.narration = RuntimeError("boom")
    assert "boom" in r.handle(gid, "I hide")
    assert state.to_dict() == before


def test_players_do_not_share_state(game):
    r = game.router.Router()
    a, state_a = r.open()
    b, state_b = r.open()
    game.update = game.PlayerReport(
        summary="You grabbed it.", items=carried_or_gone({"keycard": "carried"})
    )
    r.handle(a, "grab keycard")
    assert "keycard" in names(state_a)
    assert names(state_b) == ["phone"] and state_b.history == []


def test_game_resumes_after_restart(game):
    r = game.router.Router()
    gid, state = r.open()
    r.handle(gid, "I hide")
    resumed_id, resumed = game.router.Router().open(gid)
    assert resumed_id == gid
    assert resumed.to_dict() == state.to_dict()


@pytest.mark.parametrize("bad", [None, "", "../../secret", "a" * 32, 5])
def test_unknown_or_unsafe_ids_start_a_new_game(game, bad):
    gid, state = game.router.Router().open(bad)
    assert gid != bad and names(state) == ["phone"]


def test_corrupt_save_is_left_alone(game, tmp_path):
    gid = "b" * 32
    save = tmp_path / "saves" / f"{gid}.json"
    save.parent.mkdir()
    save.write_text("{oops", encoding="utf-8")
    new_id, _ = game.router.Router().open(gid)
    assert new_id != gid
    assert save.read_text(encoding="utf-8") == "{oops"


def test_config_problems(game, monkeypatch):
    assert game.llm.config_problem() is None
    monkeypatch.delenv("OPENAI_API_KEY")
    assert "OPENAI_API_KEY" in game.llm.config_problem()
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    assert "LLM_MODEL" in game.llm.config_problem()
    monkeypatch.setenv("LLM_MODEL", "some-model")
    assert game.llm.config_problem() is None
    monkeypatch.setenv("LLM_PROVIDER", "custom")
    assert "LLM_BASE_URL" in game.llm.config_problem()
    monkeypatch.setenv("LLM_PROVIDER", "nope")
    assert "Unknown" in game.llm.config_problem()


def test_local_provider_stays_local(game, monkeypatch):
    pytest.importorskip("openai")
    from game.agents.web_research import make_web_research_agent

    assert make_web_research_agent() is not None
    assert game.llm.run_config().tracing_disabled is False
    assert game.llm.agent_options(None) == {}

    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.setenv("LLM_MODEL", "some-model")
    assert make_web_research_agent() is None
    assert game.llm.run_config().tracing_disabled is True
    options = game.llm.agent_options("some-model")
    assert "localhost:11434" in str(options["model"].openai_client.base_url)
    assert options["model_settings"].reasoning.effort == "none"
