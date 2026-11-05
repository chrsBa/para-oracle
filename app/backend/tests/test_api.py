import json

import pytest
from fastapi.testclient import TestClient

from pydantic_ai.models.openai import OpenAIChatModel

from para_oracle.agent import TEST_REPLY, build_agent
from para_oracle.main import app
from para_oracle.settings import load_settings

# The backend only answers to its own host names (TestClient would send "testserver").
client = TestClient(app, base_url="http://127.0.0.1")


def run_input(text: str) -> dict:
    """A minimal AG-UI RunAgentInput, shaped like CopilotKit's POST."""
    return {
        "threadId": "thread-1",
        "runId": "run-1",
        "state": {},
        "messages": [{"id": "msg-1", "role": "user", "content": text}],
        "tools": [],
        "context": [],
        "forwardedProps": {},
    }


def sse_events(body: str) -> list[dict]:
    return [json.loads(line.removeprefix("data: ")) for line in body.splitlines() if line.startswith("data: ")]


def test_agent_streams_a_reply():
    response = client.post(
        "/agent", json=run_input("Hello"), headers={"Accept": "text/event-stream"}
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = sse_events(response.text)
    assert events[0]["type"] == "RUN_STARTED"
    assert events[-1]["type"] == "RUN_FINISHED"
    reply = "".join(e["delta"] for e in events if e["type"] == "TEXT_MESSAGE_CONTENT")
    assert reply == TEST_REPLY


def test_cors_preflight_allows_the_angular_dev_server():
    response = client.options(
        "/agent",
        headers={
            "Origin": "http://localhost:4200",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:4200"


def test_cors_rejects_other_origins():
    response = client.options(
        "/agent",
        headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in response.headers


def test_health_reports_model_and_prompt():
    assert client.get("/api/health").json() == {"status": "ok", "model": "test", "prompt": "v1"}


def test_other_host_names_are_rejected():
    # A DNS-rebinding page reaches 127.0.0.1 with its own name in the Host header.
    assert client.get("/api/health", headers={"Host": "evil.example:8000"}).status_code == 400


def test_unknown_effort_fails_at_startup(monkeypatch):
    monkeypatch.setenv("PARA_EFFORT", "Low")
    with pytest.raises(ValueError, match="PARA_EFFORT"):
        load_settings()


def test_empty_settings_fall_back_to_defaults(monkeypatch):
    for name in ("PARA_MODEL", "PARA_EFFORT", "PARA_PROMPT"):
        monkeypatch.setenv(name, "")
    settings = load_settings()
    assert (settings.model, settings.effort, settings.prompt) == ("claude-haiku-5-5", "low", "v1")


def test_ollama_model_builds_without_an_anthropic_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("PARA_MODEL", "ollama:gemma4:31b")
    monkeypatch.setenv("OLLAMA_BASE_URL", "")
    settings = load_settings()
    assert settings.ollama_base_url == "http://localhost:11434/v1"
    model = build_agent(settings).model
    assert isinstance(model, OpenAIChatModel)
    assert model.model_name == "gemma4:31b"
    assert model.base_url.rstrip("/") == "http://localhost:11434/v1"
