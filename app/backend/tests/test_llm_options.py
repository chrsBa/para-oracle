"""The top bar's model and prompt picks and the token counter's event (llm_options.py). Never calls Claude."""

import json

from fastapi.testclient import TestClient

from para_oracle import llm_options
from para_oracle.agent import load_prompt
from para_oracle.main import agent_for, app
from para_oracle.plan import ChatState, PlanDeps
from para_oracle.settings import load_settings

client = TestClient(app, base_url="http://127.0.0.1")
STREAM = {"Accept": "text/event-stream"}


def run_input(text: str) -> dict:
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


def usage_events(body: str) -> list[dict]:
    return [e for e in sse_events(body) if e["type"] == "CUSTOM" and e["name"] == llm_options.USAGE_EVENT]


def test_the_options_list_three_claude_models_three_prompts_and_the_defaults():
    options = client.get("/api/llm-options").json()
    # The tests run on PARA_MODEL=test, which isn't one of the three, so it is offered too.
    assert [m["id"] for m in options["models"]] == ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5", "test"]
    assert options["models"][-1]["label"] == "test (.env)"
    assert [p["id"] for p in options["prompts"]] == ["v10-short", "v10", "v10-long"]
    assert options["default_model"] == "test"
    assert options["default_prompt"] == "v10"
    words = [p["words"] for p in options["prompts"]]
    assert words == sorted(words) and words[0] > 0


def test_the_long_prompt_is_v10_plus_more_context():
    # Keeps the experiment's variable clean: edit v10, then carry the edit into v10-long.md.
    assert load_prompt("v10-long").startswith(load_prompt("v10"))
    assert len(load_prompt("v10-short").split()) < len(load_prompt("v10").split()) / 3


def test_a_run_reports_its_tokens_before_it_finishes():
    response = client.post("/agent", json=run_input("Hello"), headers=STREAM)
    [usage] = usage_events(response.text)
    assert sse_events(response.text)[-1]["type"] == "RUN_FINISHED"
    value = usage["value"]
    assert value["model"] == "test" and value["prompt"] == "v10"
    assert value["requests"] == 1 and value["input_tokens"] > 0 and value["output_tokens"] > 0
    assert value["cache_read_tokens"] == value["cache_write_tokens"] == 0
    # The TestModel has no price.
    assert value["cost_usd"] is None


def test_the_prompt_header_picks_the_prompt():
    response = client.post("/agent", json=run_input("Hello"), headers={**STREAM, "X-Para-Prompt": "v10-short"})
    assert response.status_code == 200
    assert usage_events(response.text)[0]["value"]["prompt"] == "v10-short"
    result = agent_for("test", "v10-short").run_sync("Hi", deps=PlanDeps(ChatState()))
    instructions = result.all_messages()[0].instructions
    assert instructions.startswith(load_prompt("v10-short").strip()[:200])
    assert "Who you are talking to" not in instructions


def test_a_model_or_prompt_the_backend_doesnt_offer_is_refused():
    for header, value in (("X-Para-Model", "claude-fable-5-2"), ("X-Para-Prompt", "v99")):
        response = client.post("/agent", json=run_input("Hello"), headers={**STREAM, header: value})
        assert response.status_code == 400
        assert value in response.json()["detail"]


def test_a_claude_model_without_an_api_key_is_a_clear_error(monkeypatch):
    # Without a key the agent can't be made, so nothing reaches Claude.
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    response = client.post("/agent", json=run_input("Hello"), headers={**STREAM, "X-Para-Model": "claude-sonnet-5-5"})
    assert response.status_code == 503
    assert "ANTHROPIC_API_KEY" in response.json()["detail"]


def test_without_headers_a_run_uses_the_env_defaults(monkeypatch):
    monkeypatch.setenv("PARA_MODEL", "ollama:gemma4:31b")
    monkeypatch.setenv("PARA_PROMPT", "v9")
    settings = load_settings()
    assert llm_options.choice({}, settings) == ("ollama:gemma4:31b", "v9")
    assert llm_options.choice({"x-para-model": " claude-opus-5-5 ", "x-para-prompt": ""}, settings) == (
        "claude-opus-5-5",
        "v9",
    )
    # A local model and an older prompt from .env stay selectable beside the three of each.
    assert [c.id for c in llm_options.model_choices(settings)][-1] == "ollama:gemma4:31b"
    assert [c.id for c in llm_options.prompt_choices(settings)] == ["v10-short", "v10", "v10-long", "v9"]
