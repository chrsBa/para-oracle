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
    """A Claude model id, or "test" for Pydantic AI's TestModel (no API key, no cost)."""
    effort: str
    """Claude's effort level, one of EFFORTS."""
    prompt: str
    """System prompt version, read from para_oracle/prompts/agent/<prompt>.md."""
    cors_origins: tuple[str, ...]


EFFORTS = ("low", "medium", "high")


def load_settings() -> Settings:
    # `or` turns an empty line in .env (PARA_EFFORT=) into the default too.
    effort = os.environ.get("PARA_EFFORT") or "low"
    if effort not in EFFORTS:
        # Fail at startup; the API would otherwise reject every turn with a 400.
        raise ValueError(f"PARA_EFFORT must be one of {', '.join(EFFORTS)}, not {effort!r}")
    return Settings(
        model=os.environ.get("PARA_MODEL") or "claude-haiku-5-5",
        effort=effort,
        prompt=os.environ.get("PARA_PROMPT") or "v1",
        cors_origins=("http://localhost:4200", "http://127.0.0.1:4200"),
    )
