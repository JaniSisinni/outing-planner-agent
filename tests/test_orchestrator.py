

from agent.orchestrator import OutingAgent


def test_execute_tool_rejects_unknown_name(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("OPENWEATHERMAP_API_KEY", "test")
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "test")
    agent = OutingAgent()

    result = agent._execute_tool("unknown", {})

    assert result == {"error": "Unknown tool: unknown"}


def test_trim_history_bounds_conversation(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("OPENWEATHERMAP_API_KEY", "test")
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "test")
    monkeypatch.setenv("MAX_HISTORY_MESSAGES", "4")
    agent = OutingAgent()
    agent.history = [{"role": "user", "content": str(index)} for index in range(8)]

    agent._trim_history()

    assert len(agent.history) == 4
