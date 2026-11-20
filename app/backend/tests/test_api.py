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
    assert client.get("/api/health").json() == {"status": "ok", "model": "test", "prompt": "v11"}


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
    assert (settings.model, settings.effort, settings.prompt) == ("claude-haiku-5-5", "low", "v11")


def test_ollama_model_builds_without_an_anthropic_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("PARA_MODEL", "ollama:gemma4:31b")
    monkeypatch.setenv("OLLAMA_BASE_URL", "")
    settings = load_settings()
    assert settings.ollama_base_url == "http://localhost:11434/v1"
    agent = build_agent(settings)
    assert agent.model_settings == {"temperature": 0.5}
    model = agent.model
    assert isinstance(model, OpenAIChatModel)
    assert model.model_name == "gemma4:31b"
    assert model.base_url.rstrip("/") == "http://localhost:11434/v1"


def test_agent_knows_the_swiss_date():
    from datetime import UTC, datetime

    from para_oracle.agent import date_instruction

    # 23:30 UTC is already the next day in Zurich.
    assert date_instruction(datetime(2026, 11, 5, 23, 30, tzinfo=UTC)) == (
        "Today is Friday 2026-11-06 in Switzerland. The next days: Saturday 2026-11-07, "
        "Sunday 2026-11-08, Monday 2026-11-09, Tuesday 2026-11-10."
    )


def test_old_tool_results_keep_only_their_ids_for_local_models():
    from pydantic_ai.messages import ModelRequest, ModelResponse, TextPart, ToolCallPart, ToolReturnPart, UserPromptPart

    from para_oracle.agent import compact_old_tool_results

    result = {
        "result_id": "ab12cd34",
        "date": "2026-11-14",
        "notes": ["long text"],
        "proposed": [
            {
                "site_id": "niesen",
                "name": "Niesen",
                "latitude": 46.6,
                "longitude": 7.65,
                "hours_that_fit": ["10:00-14:00"],
                "landings": [{"name": "Wimmis", "latitude": 46.67, "longitude": 7.64}],
            }
        ],
    }

    def turn(question: str, call_id: str) -> list:
        return [
            ModelRequest(parts=[UserPromptPart(question)]),
            ModelResponse(parts=[ToolCallPart("find_launch_sites", {}, tool_call_id=call_id)]),
            ModelRequest(parts=[ToolReturnPart("find_launch_sites", result, tool_call_id=call_id)]),
        ]

    messages = [*turn("Where can I fly?", "a"), ModelResponse(parts=[TextPart("Niesen.")]), *turn("And Sunday?", "b")]
    compacted = compact_old_tool_results(messages)
    old = compacted[2].parts[0]
    assert old.tool_call_id == "a"
    # show_launch_site, propose_plan_change and the route tools still find their inputs.
    assert old.content["kept"] == {
        "result_id": "ab12cd34",
        "date": "2026-11-14",
        "proposed": [{"site_id": "niesen", "name": "Niesen", "latitude": 46.6, "longitude": 7.65}],
    }
    # The current turn's result stays whole, and the input is not changed.
    assert compacted[-1].parts[0].content is result
    assert messages[2].parts[0].content is result


def test_the_plan_reaches_the_agent_as_state(monkeypatch):
    seen = []
    import para_oracle.plan as plan_module

    original = plan_module.describe_plan

    def spy(plan):
        seen.append(plan)
        return original(plan)

    monkeypatch.setattr(plan_module, "describe_plan", spy)
    body = run_input("Hello")
    body["state"] = {"trip_plan": {"day": {"date": "2026-11-22"}, "launch": {"site_id": "a/b", "name": "Niederhorn"}}}
    response = client.post("/agent", json=body, headers={"Accept": "text/event-stream"})
    assert response.status_code == 200
    assert seen and seen[-1].launch.name == "Niederhorn" and seen[-1].day.date == "2026-11-22"
    # The next run without state starts from an empty plan: the state is per run.
    client.post("/agent", json=run_input("Hi"), headers={"Accept": "text/event-stream"})
    assert seen[-1].launch is None
