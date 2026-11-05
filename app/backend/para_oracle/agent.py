"""The chat agent: Claude, a local Ollama model, or Pydantic AI's TestModel, with a versioned system prompt and tools."""

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from pydantic_ai import Agent
from pydantic_ai.models.anthropic import AnthropicModel, AnthropicModelSettings
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.models.test import TestModel
from pydantic_ai.providers.ollama import OllamaProvider

from .settings import OLLAMA_PREFIX, Settings

PROMPTS_DIR = Path(__file__).parent / "prompts" / "agent"

# Identifiers in backticks: the chat's markdown renderer reads a bare "_" as the start of italics.
TEST_REPLY = (
    "This is a test reply from Pydantic AI's TestModel. "
    "Set `PARA_MODEL` to a Claude or `ollama:` model in `app/backend/.env` for real answers."
)


def load_prompt(version: str) -> str:
    return (PROMPTS_DIR / f"{version}.md").read_text(encoding="utf-8")


def build_agent(settings: Settings, tools: Sequence[Callable[..., Any]] = ()) -> Agent:
    instructions = load_prompt(settings.prompt)
    if settings.model == "test":
        # TestModel calls every tool by default, which would reach Open-Meteo from the tests.
        return Agent(TestModel(custom_output_text=TEST_REPLY, call_tools=[]), instructions=instructions, tools=tools)
    if settings.model.startswith(OLLAMA_PREFIX):
        # Ollama's OpenAI-compatible endpoint; no key, no prompt cache, and PARA_EFFORT does not apply.
        model = OpenAIChatModel(
            settings.model.removeprefix(OLLAMA_PREFIX),
            provider=OllamaProvider(base_url=settings.ollama_base_url),
        )
        return Agent(model, instructions=instructions, tools=tools)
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
