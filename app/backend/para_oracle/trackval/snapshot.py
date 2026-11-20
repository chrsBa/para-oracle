"""The daily snapshot: ask the chat agent a pilot's question about a target date, and log what it proposed.

It runs the chat's own agent (para_oracle.main: same prompt version, model, effort and tools) with a
structured output type instead of chat text. Two layers are logged:
- the tool layer: the launches `find_launch_sites` proposed (deterministic code: wind sectors, limits, rain,
  cloud base) and the ones it checked but did not propose;
- the LLM layer: the launches the agent then recommends, ranked, with a window and a reason.
"""

import json
import sys
import uuid
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel
from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessage, ToolReturnPart
from pydantic_ai.models import Model

from ..settings import Settings
from . import DATA_DIR
from .schema import ProposalRun, ProposalSet, ToolProposal

QUERIES_JSON = DATA_DIR / "queries.json"
FIND_TOOL = "find_launch_sites"
OUTPUT_RETRIES = 3
"""Small local models sometimes return a ProposalSet that fails validation; the chat's default allows one retry."""

OUTPUT_INSTRUCTION = (
    "\n\n(Answer as structured data. List the launches you would suggest to this pilot for that day, best "
    "first, with the site_id from find_launch_sites and a rating. Give every launch you list a rank (1, 2, 3, …) "
    "and a window_start and window_end in Swiss time (HH:MM) from its hours that fit, and a reason. Leave out "
    "launches you would not suggest.)"
)


class Query(BaseModel):
    id: str
    text: str
    """The pilot's question; `{date}` is replaced by the target date, e.g. "Saturday, 2026-11-21"."""


def load_queries(path: Path = QUERIES_JSON) -> list[Query]:
    return [Query.model_validate(q) for q in json.loads(path.read_text(encoding="utf-8"))]


def find_results(messages: list[ModelMessage]) -> list[dict[str, Any]]:
    """The successful find_launch_sites results of a run, in call order."""
    return [
        part.content
        for message in messages
        for part in getattr(message, "parts", [])
        if isinstance(part, ToolReturnPart)
        and part.tool_name == FIND_TOOL
        and isinstance(part.content, dict)
        and "proposed" in part.content
    ]


async def run_snapshot(
    agent: Agent, settings: Settings, query: Query, target_date: date, model: Model | None = None
) -> ProposalRun:
    """Run the agent once. `model` overrides the agent's (tests pass a TestModel)."""
    question = query.text.replace("{date}", f"{target_date:%A, %Y-%m-%d}")
    result = await agent.run(
        question + OUTPUT_INSTRUCTION, output_type=ProposalSet, model=model, retries={"output": OUTPUT_RETRIES}
    )
    answer: ProposalSet = result.output

    finds = [r for r in find_results(result.all_messages()) if r.get("date") == target_date.isoformat()]
    tool_proposed: dict[str, ToolProposal] = {}
    checked: set[str] = set()
    for found in finds:  # the agent may search more than once (another region, other limits): keep the union
        for p in found["proposed"]:
            tool_proposed.setdefault(p["site_id"], ToolProposal(site_id=p["site_id"], hours_that_fit=p.get("hours_that_fit", [])))
        checked |= {p["site_id"] for p in [*found["proposed"], *found.get("not_proposed", [])]}

    kept, dropped = answer.proposals, []
    if finds:
        kept = [p for p in answer.proposals if p.site_id in checked]
        dropped = [p.site_id for p in answer.proposals if p.site_id not in checked]
    if dropped:
        print(f"warning: query {query.id}: the agent proposed {len(dropped)} launches it never checked", file=sys.stderr)
    if not finds:
        print(f"warning: query {query.id}: the agent did not call {FIND_TOOL} for {target_date}", file=sys.stderr)
    return ProposalRun(
        run_id=uuid.uuid4().hex[:12],
        created_at=datetime.now(UTC),
        target_date=target_date,
        query_id=query.id,
        query_text=question,
        candidates=sorted(checked),
        model=settings.model,
        effort=settings.effort,
        prompt=settings.prompt,
        tool_called=bool(finds),
        tool_proposed=list(tool_proposed.values()),
        proposals=kept,
        summary=answer.summary,
        dropped_site_ids=dropped,
    )
