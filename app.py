"""Flask entry point for the Outing Planner Agent web UI."""

import logging
import os
import secrets
import time
import uuid

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session

from agent.orchestrator import OutingAgent

load_dotenv()

LOGGER = logging.getLogger(__name__)
MAX_SESSIONS = int(os.getenv("MAX_SESSIONS", "1000"))
MAX_MESSAGE_LENGTH = int(os.getenv("MAX_MESSAGE_LENGTH", "4000"))
CHAT_RATE_LIMIT = int(os.getenv("CHAT_RATE_LIMIT", "30"))
CHAT_RATE_WINDOW_SECONDS = 60


class AgentSessionStore:
    """Small bounded in-memory store for one-process deployments."""

    def __init__(self, max_sessions: int = MAX_SESSIONS) -> None:
        self.max_sessions = max_sessions
        self._agents: dict[str, OutingAgent] = {}

    def get(self, session_id: str) -> OutingAgent:
        agent = self._agents.get(session_id)
        if agent is None:
            if len(self._agents) >= self.max_sessions:
                oldest_session_id = next(iter(self._agents))
                del self._agents[oldest_session_id]
            agent = OutingAgent()
            self._agents[session_id] = agent
        return agent

    def reset(self, session_id: str) -> None:
        self._agents.pop(session_id, None)


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, template_folder="ui/templates", static_folder="ui/static")
    app.secret_key = os.getenv("FLASK_SECRET_KEY") or secrets.token_hex(32)
    max_message_length = (
        test_config.get("MAX_MESSAGE_LENGTH", MAX_MESSAGE_LENGTH)
        if test_config
        else MAX_MESSAGE_LENGTH
    )
    max_sessions = (
        test_config.get("MAX_SESSIONS", MAX_SESSIONS)
        if test_config
        else MAX_SESSIONS
    )
    app.config.update(
        MAX_CONTENT_LENGTH=MAX_MESSAGE_LENGTH + 1024,
        TESTING=test_config is not None and test_config.get("TESTING", False),
        MAX_MESSAGE_LENGTH=max_message_length,
        MAX_SESSIONS=max_sessions,
    )
    if test_config:
        app.config.update(test_config)

    agent_sessions = AgentSessionStore(
        max_sessions=app.config["MAX_SESSIONS"]
    )

    @app.route("/")
    def index():
        session.setdefault("session_id", str(uuid.uuid4()))
        return render_template("index.html")

    @app.route("/chat", methods=["POST"])
    def chat():
        if not request.is_json:
            return jsonify({"error": "Request must be JSON"}), 415

        data = request.get_json(silent=True)
        if data is None:
            return jsonify({"error": "Invalid JSON"}), 400
        if not isinstance(data, dict):
            return jsonify({"error": "JSON body must be an object"}), 400

        user_message = data.get("message")
        if not isinstance(user_message, str) or not user_message.strip():
            return jsonify({"error": "Message must not be empty"}), 400

        user_message = user_message.strip()
        if len(user_message) > app.config["MAX_MESSAGE_LENGTH"]:
            return jsonify({
                "error": f"Message exceeds {app.config['MAX_MESSAGE_LENGTH']} characters"
            }), 400

        session_id = session.setdefault("session_id", str(uuid.uuid4()))
        agent = agent_sessions.get(session_id)

        try:
            response = agent.chat(user_message)
            return jsonify({"response": response})
        except Exception:
            LOGGER.exception("Unexpected chat failure")
            return jsonify({"error": "The planning service is temporarily unavailable"}), 500

    @app.route("/reset", methods=["POST"])
    def reset():
        session_id = session.get("session_id")
        if session_id:
            agent_sessions.reset(session_id)
        session["session_id"] = str(uuid.uuid4())
        return jsonify({"status": "reset"})

    @app.errorhandler(413)
    def request_too_large(_error):
        return jsonify({"error": "Request body is too large"}), 413

    app.extensions["agent_sessions"] = agent_sessions
    request_counts: dict[str, list[float]] = {}

    @app.before_request
    def rate_limit_chat():
        if request.path != "/chat" or request.method != "POST":
            return None
        session_id = session.setdefault("session_id", str(uuid.uuid4()))
        now = time.monotonic()
        timestamps = [
            timestamp
            for timestamp in request_counts.get(session_id, [])
            if now - timestamp < CHAT_RATE_WINDOW_SECONDS
        ]
        if len(timestamps) >= CHAT_RATE_LIMIT:
            return jsonify({"error": "Too many requests; please try again shortly"}), 429
        timestamps.append(now)
        request_counts[session_id] = timestamps
        return None

    return app


app = create_app()

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=int(os.getenv("PORT", "5000")),
        debug=False,
    )
