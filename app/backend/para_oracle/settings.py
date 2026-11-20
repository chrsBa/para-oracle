"""Settings from environment variables.

`uv run --env-file .env` loads app/backend/.env; nothing else reads it.
"""

import os
from dataclasses import dataclass
from pathlib import Path

# All repo paths (output/, cache/, logs/) hang off this, never off the working directory.
REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    model: str
    """A Claude model id, "ollama:<name>" for a local Ollama model, or "test" for Pydantic AI's TestModel."""
    effort: str
    """Claude's effort level, one of EFFORTS. Ollama models ignore it."""
    prompt: str
    """System prompt version, read from para_oracle/prompts/agent/<prompt>.md."""
    ollama_base_url: str
    """Ollama's OpenAI-compatible endpoint, used only for "ollama:" models."""
    ors_api_key: str | None
    """openrouteservice key for car, bike and hike routes; public transport needs none."""
    cors_origins: tuple[str, ...]


EFFORTS = ("low", "medium", "high")
OLLAMA_PREFIX = "ollama:"


def load_settings() -> Settings:
    # `or` turns an empty line in .env (PARA_EFFORT=) into the default too.
    effort = os.environ.get("PARA_EFFORT") or "low"
    if effort not in EFFORTS:
        # Fail at startup; the API would otherwise reject every turn with a 400.
        raise ValueError(f"PARA_EFFORT must be one of {', '.join(EFFORTS)}, not {effort!r}")
    return Settings(
        model=os.environ.get("PARA_MODEL") or "claude-haiku-5-5",
        effort=effort,
        prompt=os.environ.get("PARA_PROMPT") or "v11",
        ollama_base_url=os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434/v1",
        ors_api_key=os.environ.get("OPENROUTESERVICE_API_KEY") or None,
        cors_origins=("http://localhost:4200", "http://127.0.0.1:4200"),
    )
