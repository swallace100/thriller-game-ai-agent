import pytest
import pytest_asyncio

# Mark all tests in this file as asyncio-enabled
pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def clean_state(fresh_thriller_modules):
    """
    Provides a clean in-memory game state and tools instance for each test.

    Yields:
        (state_module, tools_module): The imported state module (with
        default_state cleared) and the tools module bound to that state.
    """
    _, _, state, tools, _ = fresh_thriller_modules

    # Reset default_state before each test
    state.default_state.game_log.clear()
    state.default_state.items.clear()
    state.default_state.research_log.clear()

    yield state, tools


async def test_query_web_research_bridge(clean_state, monkeypatch):
    """
    Ensure the bridge tool calls Runner.run with the injected web agent,
    returns the agent's text, and appends a Q/A entry to research_log.
    """
    state, tools = clean_state

    # Create a fake web agent and a fake Runner.run that returns a rich-ish object
    class FakeAgent: ...

    fake_agent = FakeAgent()

    class FakeResult:
        def __init__(self, text):
            self.final_output = text

    calls = {}

    async def fake_run(agent, query, run_config=None):
        # capture the call for assertions
        calls["agent"] = agent
        calls["query"] = query
        return FakeResult("Longevity markers confirmed")

    # Patch Runner.run
    from agents import Runner

    monkeypatch.setattr(Runner, "run", fake_run, raising=True)

    # Build the bridge tool via the new factory and call it
    bridge = tools.make_query_web_research_tool(fake_agent, state.default_state)
    out = await bridge("What are FOXP2 markers?")

    # Returned text should be the agent's final_output
    assert "Longevity markers confirmed" in out

    # Bridge should have called Runner.run with our fake agent and query
    assert calls["agent"] is fake_agent
    assert calls["query"] == "What are FOXP2 markers?"

    # And persisted a Q/A entry into the research log
    assert len(state.default_state.research_log) == 1
    log_entry = state.default_state.research_log[0]
    assert "Q: What are FOXP2 markers?" in log_entry.entry
    assert "A: Longevity markers confirmed" in log_entry.entry
