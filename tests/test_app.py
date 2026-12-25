import app as app_module


class FakeAgent:
    def chat(self, message: str) -> str:
        return f"planned: {message}"


def test_chat_rejects_empty_message(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    flask_app = app_module.create_app({"TESTING": True})

    with flask_app.test_client() as client:
        response = client.post("/chat", json={"message": "  "})

    assert response.status_code == 400
    assert "empty" in response.get_json()["error"].lower()


def test_chat_returns_response(monkeypatch):
    monkeypatch.setattr(app_module, "OutingAgent", FakeAgent)
    flask_app = app_module.create_app({"TESTING": True})

    with flask_app.test_client() as client:
        response = client.post("/chat", json={"message": "Austin for 2"})

    assert response.status_code == 200
    assert response.get_json()["response"] == "planned: Austin for 2"


def test_reset_creates_new_session(monkeypatch):
    monkeypatch.setattr(app_module, "OutingAgent", FakeAgent)
    flask_app = app_module.create_app({"TESTING": True})

    with flask_app.test_client() as client:
        first = client.post("/reset")
        second = client.post("/reset")

    assert first.status_code == 200
    assert second.status_code == 200
