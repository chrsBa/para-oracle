"""The chat agent: Claude, or Pydantic AI's TestModel, with a versioned system prompt."""

from pathlib import Path

from pydantic_ai import Agent
from pydantic_ai.models.anthropic import AnthropicModel, AnthropicModelSettings
from pydantic_ai.models.test import TestModel

from .settings import Settings

PROMPTS_DIR = Path(__file__).parent / "prompts" / "agent"

# Identifiers in backticks: the chat's markdown renderer reads a bare "_" as the start of italics.
TEST_REPLY = (
    "This is a test reply from Pydantic AI's TestModel. "
    "Set `PARA_MODEL` to a Claude model in `app/backend/.env` for real answers."
)


def load_prompt(version: str) -> str:
    return (PROMPTS_DIR / f"{version}.md").read_text(encoding="utf-8")


def build_agent(settings: Settings) -> Agent:
    instructions = load_prompt(settings.prompt)
    if settings.model == "test":
        return Agent(TestModel(custom_output_text=TEST_REPLY), instructions=instructions)
    # AnthropicModel reads ANTHROPIC_API_KEY and fails at startup without it.
    return Agent(
        AnthropicModel(settings.model),
        instructions=instructions,
        model_settings=AnthropicModelSettings(
            anthropic_effort=settings.effort,
            anthropic_cache=True,
        ),
    )
