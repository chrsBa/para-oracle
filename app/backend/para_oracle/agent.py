"""The chat agent: Claude, a local Ollama model, or Pydantic AI's TestModel, with a versioned system prompt and tools."""

from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from pydantic_ai import Agent
from pydantic_ai.capabilities import ProcessHistory
from pydantic_ai.messages import ModelMessage, ModelRequest, ToolReturnPart, UserPromptPart
from pydantic_ai.models.anthropic import AnthropicModel, AnthropicModelSettings
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.models.test import TestModel
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.settings import ModelSettings

from .plan import PlanDeps, plan_instruction
from .settings import OLLAMA_PREFIX, Settings
from .wind import SWISS

PROMPTS_DIR = Path(__file__).parent / "prompts" / "agent"

# Identifiers in backticks: the chat's markdown renderer reads a bare "_" as the start of italics.
TEST_REPLY = (
    "This is a test reply from Pydantic AI's TestModel. "
    "Set `PARA_MODEL` to a Claude or `ollama:` model in `app/backend/.env` for real answers."
)

# Without it Ollama uses the model's own default, often 1.0, at which small models drift, e.g. into
# the German of the launch-site data.
OLLAMA_TEMPERATURE = 0.5

# Tool results from earlier turns (forecast tables, site lists) fill a local model's 64k context
# after a few questions, and Ollama then rejects the request. They are cut down to what later tool
# calls take as input: the ids, names and coordinates of results, launches and routes.
COMPACTED_NOTE = (
    "Result from an earlier turn, cut down to its ids, names and coordinates to save context. "
    "Use them as they are; call the tool again for anything else, e.g. the wind."
)
KEPT_KEYS = frozenset({"result_id", "route_id", "site_id", "name", "date", "latitude", "longitude", "altitude_m"})
# Landings come back from show_launch_site; keeping them would keep most of the size.
DROPPED_KEYS = frozenset({"landings"})


def load_prompt(version: str) -> str:
    return (PROMPTS_DIR / f"{version}.md").read_text(encoding="utf-8")


def date_instruction(now: datetime) -> str:
    today = now.astimezone(SWISS).date()
    days = ", ".join(f"{d:%A} {d.isoformat()}" for d in (today + timedelta(days=n) for n in range(1, 5)))
    return f"Today is {today:%A} {today.isoformat()} in Switzerland. The next days: {days}."


def today_instruction() -> str:
    """Today's Swiss date, re-read on every run, so the agent can resolve "tomorrow" or "Saturday".
    No parameters: Pydantic AI would pass a RunContext to one."""
    return date_instruction(datetime.now(SWISS))


def keep_ids(value: Any) -> Any:
    """The `KEPT_KEYS` of a tool result, at any depth; None where nothing is left."""
    if isinstance(value, dict):
        kept = {k: v for k, v in value.items() if k in KEPT_KEYS and not isinstance(v, dict | list)}
        for k, v in value.items():
            if isinstance(v, dict | list) and k not in DROPPED_KEYS and (inner := keep_ids(v)) is not None:
                kept[k] = inner
        return kept or None
    if isinstance(value, list):
        kept_items = [inner for v in value if (inner := keep_ids(v)) is not None]
        return kept_items or None
    return None


def compact_old_tool_results(messages: list[ModelMessage]) -> list[ModelMessage]:
    """Cut down the tool results before the latest user message; the current turn's stay whole."""
    last_user = max(
        (i for i, m in enumerate(messages) if isinstance(m, ModelRequest) and any(isinstance(p, UserPromptPart) for p in m.parts)),
        default=0,
    )

    def compact(part: Any) -> Any:
        if not isinstance(part, ToolReturnPart):
            return part
        return replace(part, content={"note": COMPACTED_NOTE, "kept": keep_ids(part.content)})

    return [
        replace(m, parts=[compact(p) for p in m.parts]) if i < last_user and isinstance(m, ModelRequest) else m
        for i, m in enumerate(messages)
    ]


def build_agent(settings: Settings, tools: Sequence[Callable[..., Any]] = ()) -> Agent:
    # The prompt file stays static (and cacheable); the date and the pilot's plan come after it, per run.
    instructions = [load_prompt(settings.prompt), today_instruction, plan_instruction]
    if settings.model == "test":
        # TestModel calls every tool by default, which would reach Open-Meteo from the tests.
        return Agent(
            TestModel(custom_output_text=TEST_REPLY, call_tools=[]),
            deps_type=PlanDeps,
            instructions=instructions,
            tools=tools,
        )
    if settings.model.startswith(OLLAMA_PREFIX):
        # Ollama's OpenAI-compatible endpoint; no key, no prompt cache, and PARA_EFFORT does not apply.
        # It ignores a per-request context size (num_ctx); that is set on the Ollama server (app/README.md).
        model = OpenAIChatModel(
            settings.model.removeprefix(OLLAMA_PREFIX),
            provider=OllamaProvider(base_url=settings.ollama_base_url),
        )
        return Agent(
            model,
            deps_type=PlanDeps,
            instructions=instructions,
            tools=tools,
            model_settings=ModelSettings(temperature=OLLAMA_TEMPERATURE),
            capabilities=[ProcessHistory(compact_old_tool_results)],
        )
    # AnthropicModel reads ANTHROPIC_API_KEY and fails at startup without it.
    return Agent(
        AnthropicModel(settings.model),
        deps_type=PlanDeps,
        instructions=instructions,
        tools=tools,
        model_settings=AnthropicModelSettings(
            anthropic_effort=settings.effort,
            anthropic_cache=True,
        ),
    )
