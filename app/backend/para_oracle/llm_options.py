"""The model and system prompt of a chat run, as picked in the top bar, and the tokens each run used.

Development only, for the token-efficiency tests (prompt length x model); remove it before real
users see the app, like the test data switch.

- The browser sends its picks with every run as `X-Para-Model` and `X-Para-Prompt`. A run without
  them uses PARA_MODEL and PARA_PROMPT, as before.
- Only MODELS and PROMPTS (and those two defaults) are accepted, so a page can't run another,
  dearer model on the key.
- After each run the backend sends the tokens the run used as an AG-UI CUSTOM event (USAGE_EVENT),
  with the model and prompt; the top bar adds them up for the chat on screen.
"""

from collections.abc import AsyncIterator, Callable, Mapping
from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import Any

from ag_ui.core import CustomEvent, EventType
from pydantic_ai.agent import AgentRunResult
from pydantic_ai.messages import ModelResponse

from .agent import load_prompt
from .settings import Settings

MODEL_HEADER = "x-para-model"
PROMPT_HEADER = "x-para-prompt"
USAGE_EVENT = "token_usage"
"""The AG-UI CUSTOM event name the top bar's token counter listens for (app/frontend, token-usage.ts)."""


@dataclass(frozen=True)
class Choice:
    id: str
    """A Claude model id, or a prompt version (para_oracle/prompts/agent/<id>.md)."""
    label: str
    note: str
    """One line for the option's tooltip."""


# The current generation's three tiers. Every run uses PARA_EFFORT, whichever model it is, so the
# models are compared at the same effort.
MODELS = (
    Choice("claude-haiku-5-5", "Haiku 5.5", "Smallest, fastest and cheapest Claude"),
    Choice("claude-sonnet-5-5", "Sonnet 5.5", "The middle tier: speed and capability"),
    Choice("claude-opus-5-5", "Opus 5.5", "The most capable and dearest of the three"),
)

# More or less context to decide what to do; the tools and their descriptions are the same in all three.
PROMPTS = (
    Choice("v10-short", "Short", "Only v10's rules; the tool descriptions say the rest"),
    Choice("v10", "Standard", "The current prompt, v10"),
    Choice("v10-long", "Long", "v10 plus who the pilots are, how to decide, a playbook and examples"),
)


def _with_default(choices: tuple[Choice, ...], default: str, variable: str) -> tuple[Choice, ...]:
    """The listed choices, plus the .env default when it isn't one of them (a local model, say)."""
    if any(choice.id == default for choice in choices):
        return choices
    return (*choices, Choice(default, f"{default} (.env)", f"{variable} in app/backend/.env"))


def model_choices(settings: Settings) -> tuple[Choice, ...]:
    return _with_default(MODELS, settings.model, "PARA_MODEL")


def prompt_choices(settings: Settings) -> tuple[Choice, ...]:
    return _with_default(PROMPTS, settings.prompt, "PARA_PROMPT")


def options(settings: Settings) -> dict[str, Any]:
    """GET /api/llm-options: what the top bar offers, and what a run without the headers uses."""
    return {
        "models": [asdict(choice) for choice in model_choices(settings)],
        "prompts": [
            {**asdict(choice), "words": len(load_prompt(choice.id).split())} for choice in prompt_choices(settings)
        ],
        "default_model": settings.model,
        "default_prompt": settings.prompt,
    }


def choice(headers: Mapping[str, str], settings: Settings) -> tuple[str, str]:
    """The run's model and prompt from its headers, the .env defaults where one is missing.
    Raises ValueError for a model or prompt the backend doesn't offer."""
    model = headers.get(MODEL_HEADER, "").strip() or settings.model
    prompt = headers.get(PROMPT_HEADER, "").strip() or settings.prompt
    for value, offered, what in ((model, model_choices(settings), "model"), (prompt, prompt_choices(settings), "prompt")):
        ids = [c.id for c in offered]
        if value not in ids:
            raise ValueError(f"The backend doesn't offer the {what} {value!r}; it offers {', '.join(ids)}.")
    return model, prompt


def estimated_cost(result: AgentRunResult[Any]) -> float | None:
    """The run's price in USD at list prices (genai-prices), summed per model response, as price
    tiers and cache prices apply per request; None when a response has no price (TestModel, Ollama)."""
    total = Decimal(0)
    for message in result.new_messages():
        if isinstance(message, ModelResponse):
            try:
                total += message.cost().total_price
            except LookupError:
                return None
    return float(total)


def usage_payload(result: AgentRunResult[Any], model: str, prompt: str) -> dict[str, Any]:
    """What one run used. `input_tokens` counts everything sent, cache reads and writes included."""
    usage = result.usage
    return {
        "model": model,
        "prompt": prompt,
        "requests": usage.requests,
        "tool_calls": usage.tool_calls,
        "input_tokens": usage.input_tokens,
        "cache_read_tokens": usage.cache_read_tokens,
        "cache_write_tokens": usage.cache_write_tokens,
        "output_tokens": usage.output_tokens,
        "cost_usd": estimated_cost(result),
    }


def usage_reporter(model: str, prompt: str) -> Callable[[AgentRunResult[Any]], AsyncIterator[CustomEvent]]:
    """An `on_complete` callback for the AG-UI adapter: after a run, a CUSTOM event with its usage.
    A run that fails or is stopped sends none."""

    async def report(result: AgentRunResult[Any]) -> AsyncIterator[CustomEvent]:
        yield CustomEvent(type=EventType.CUSTOM, name=USAGE_EVENT, value=usage_payload(result, model, prompt))

    return report
