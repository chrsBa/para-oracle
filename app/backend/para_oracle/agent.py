"""The chat agent: Claude, a local Ollama model, or Pydantic AI's TestModel, with a versioned system prompt and tools."""

from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from pydantic_ai import Agent
from pydantic_ai.models.anthropic import AnthropicModel, AnthropicModelSettings
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.models.test import TestModel
from pydantic_ai.providers.ollama import OllamaProvider
from pydantic_ai.settings import ModelSettings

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


def build_agent(settings: Settings, tools: Sequence[Callable[..., Any]] = ()) -> Agent:
    # The prompt file stays static (and cacheable); the date comes after it, per run.
    instructions = [load_prompt(settings.prompt), today_instruction]
    if settings.model == "test":
        # TestModel calls every tool by default, which would reach Open-Meteo from the tests.
        return Agent(TestModel(custom_output_text=TEST_REPLY, call_tools=[]), instructions=instructions, tools=tools)
    if settings.model.startswith(OLLAMA_PREFIX):
        # Ollama's OpenAI-compatible endpoint; no key, no prompt cache, and PARA_EFFORT does not apply.
        # It ignores a per-request context size (num_ctx); that is set on the Ollama server (app/README.md).
        model = OpenAIChatModel(
            settings.model.removeprefix(OLLAMA_PREFIX),
            provider=OllamaProvider(base_url=settings.ollama_base_url),
        )
        return Agent(
            model,
            instructions=instructions,
            tools=tools,
            model_settings=ModelSettings(temperature=OLLAMA_TEMPERATURE),
        )
    # AnthropicModel reads ANTHROPIC_API_KEY and fails at startup without it.
    return Agent(
        AnthropicModel(settings.model),
        instructions=instructions,
        tools=tools,
        model_settings=AnthropicModelSettings(
            anthropic_effort=settings.effort,
            anthropic_cache=True,
        ),
    )
