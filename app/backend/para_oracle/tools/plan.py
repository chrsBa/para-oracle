"""Agent tools for the pilot's plan: `propose_plan_change` (a card the pilot confirms) and
`add_to_plan` (a change the pilot asked for in words, which the browser applies at once).

The pilot's plan lives in the browser and holds only their decisions (para_oracle/plan.py). Both
tools check a change against the data (the launch and its landings from a stored
`find_launch_sites` result) and return it for a card in the chat:
- `propose_plan_change`: the card has "Add to plan" / "Replace" and "Not now"; only the pilot's
  click changes the plan.
- `add_to_plan`: only when the pilot's own message asks for the change. The browser applies it as
  the card appears, and the card offers "Undo".
The next run's state tells the agent what the plan holds.
"""

import re
import uuid
from collections.abc import Awaitable, Callable
from datetime import date as Date
from typing import Any, Literal

from pydantic_ai import RunContext

from ..plan import PlanDeps, plan_of
from .launch_sites import LaunchWind

Change = Literal["launch", "landing", "route", "day", "checklist"]

MAX_ITEMS = 5
MAX_ITEM_CHARS = 120
ROUTE_ID = re.compile(r"^[0-9a-f]{8}$")

NOTE = (
    "Shown to the pilot as a card with a button. The plan changes only if they click it: never "
    "say it was added or replaced, say it is ready to add."
)
APPLIED_NOTE = (
    "The browser puts this in the pilot's plan now and the card offers Undo. Say in a few words "
    "what was added (or replaced, and what went with it)."
)


def plan_tools(store: LaunchWind) -> list[Callable[..., Awaitable[Any]]]:
    """The agent tools, bound to `store`."""

    def check(
        ctx: RunContext[PlanDeps],
        change: Change,
        result_id: str | None,
        site_id: str | None,
        landing_name: str | None,
        route_id: str | None,
        date: str | None,
        items: list[str] | None,
    ) -> dict[str, Any]:
        plan = plan_of(ctx.deps)
        return _proposal(store, plan, change, result_id, site_id, landing_name, route_id, date, items)

    async def propose_plan_change(
        ctx: RunContext[PlanDeps],
        change: Change,
        result_id: str | None = None,
        site_id: str | None = None,
        landing_name: str | None = None,
        route_id: str | None = None,
        date: str | None = None,
        items: list[str] | None = None,
    ) -> dict[str, Any]:
        """Propose a change to the pilot's plan, shown as a card in the chat that the pilot
        confirms or declines. The plan holds only the pilot's decisions; it never changes without
        their click. Call it when the pilot decides ("let's go to Niederhorn", "we take that
        one") without asking you to put it in the plan, or to suggest checklist items; never while
        they are only exploring. When they ask you to add it, use `add_to_plan` instead.

        - change "launch": `result_id` and `site_id` from `find_launch_sites`. Replacing the
          plan's launch also removes its landing and route.
        - change "landing": `landing_name` exactly as listed for the plan's launch (or for the
          launch given by `result_id` and `site_id`).
        - change "route": `route_id` from `plan_route_to_launch`.
        - change "day": `date`, a Swiss local date YYYY-MM-DD.
        - change "checklist": `items`, at most 5 short things the pilot must check before flying,
          in the pilot's language.

        Args:
            change: Which part of the plan, see above.
            result_id: For a launch or landing: the `find_launch_sites` result.
            site_id: For a launch or landing: the launch's `site_id` in that result.
            landing_name: For a landing: its name from the launch's `landings`.
            route_id: For a route: the `route_id` from `plan_route_to_launch`.
            date: For a day: YYYY-MM-DD.
            items: For a checklist: the items to add.
        """
        try:
            proposal = check(ctx, change, result_id, site_id, landing_name, route_id, date, items)
        except ValueError as error:
            return {"error": f"Invalid proposal: {error}."}
        return {"proposal": proposal, "card_in_chat": True, "note": NOTE}

    async def add_to_plan(
        ctx: RunContext[PlanDeps],
        change: Change,
        result_id: str | None = None,
        site_id: str | None = None,
        landing_name: str | None = None,
        route_id: str | None = None,
        date: str | None = None,
        items: list[str] | None = None,
    ) -> dict[str, Any]:
        """Put something in the pilot's plan because the pilot asked you to in their latest
        message: "add Niesen to my plan", "put that connection in the plan", "add a check for the
        webcams", or "yes" to your question whether to add it. The browser applies it at once and
        shows a card with Undo. Never call it on your own initiative or while the pilot is only
        exploring or deciding; use `propose_plan_change` then. If it replaces the plan's launch,
        call it only when the pilot named the replacement ("replace Niesen with Fiesch",
        "take Fiesch instead"); otherwise propose it.

        Takes the same arguments as `propose_plan_change`:
        - change "launch": `result_id` and `site_id` from `find_launch_sites`. Replacing the
          plan's launch also removes its landing and route.
        - change "landing": `landing_name` exactly as listed for the plan's launch (or for the
          launch given by `result_id` and `site_id`).
        - change "route": `route_id` from `plan_route_to_launch`.
        - change "day": `date`, a Swiss local date YYYY-MM-DD.
        - change "checklist": `items`, at most 5 short things to check, in the pilot's words and
          language.

        Args:
            change: Which part of the plan, see above.
            result_id: For a launch or landing: the `find_launch_sites` result.
            site_id: For a launch or landing: the launch's `site_id` in that result.
            landing_name: For a landing: its name from the launch's `landings`.
            route_id: For a route: the `route_id` from `plan_route_to_launch`.
            date: For a day: YYYY-MM-DD.
            items: For a checklist: the items to add.
        """
        try:
            change_ = check(ctx, change, result_id, site_id, landing_name, route_id, date, items)
        except ValueError as error:
            return {"error": f"Not added: {error}."}
        # The id lets the browser apply each change once, however often the card is drawn.
        return {
            "applied": change_,
            "change_id": uuid.uuid4().hex[:12],
            "card_in_chat": True,
            "note": APPLIED_NOTE,
        }

    return [propose_plan_change, add_to_plan]


def _site(store: LaunchWind, result_id: str | None, site_id: str | None) -> tuple[str, dict[str, Any], str]:
    if not result_id or not site_id:
        raise ValueError("give `result_id` and `site_id` from find_launch_sites")
    payload = store.map_payload(result_id, [site_id])
    return result_id.strip(), payload["sites"][0], payload["date"]


def _proposal(
    store: LaunchWind,
    plan: Any,
    change: Change,
    result_id: str | None,
    site_id: str | None,
    landing_name: str | None,
    route_id: str | None,
    date: str | None,
    items: list[str] | None,
) -> dict[str, Any]:
    if change == "launch":
        result_id, site, day = _site(store, result_id, site_id)
        current = plan.launch
        if current and current.site_id == site["site_id"] and (current.date in (None, day)):
            raise ValueError(f"{site['name']} is already the plan's launch for {day}")
        out: dict[str, Any] = {
            "change": "launch",
            "result_id": result_id,
            "site_id": site["site_id"],
            "name": site["name"],
            "date": day,
        }
        if current:
            out["replaces"] = current.name
            out["also_removes"] = [part for part in ("landing", "route") if getattr(plan, part)]
        return out
    if change == "landing":
        if result_id or site_id:
            result_id, site, _ = _site(store, result_id, site_id)
        elif plan.launch and plan.launch.result_id:
            result_id, site, _ = _site(store, plan.launch.result_id, plan.launch.site_id)
        else:
            raise ValueError("the plan has no launch yet; propose the launch first")
        if plan.launch and plan.launch.site_id != site["site_id"]:
            raise ValueError(f"{site['name']} is not the plan's launch ({plan.launch.name}); propose the launch first")
        names = [landing["name"] for landing in site.get("landings", [])]
        if landing_name not in names:
            listed = ", ".join(names) or "none"
            raise ValueError(f"no landing {landing_name!r} on {site['name']}'s poster; its landings: {listed}")
        landing = next(l for l in site["landings"] if l["name"] == landing_name)
        if landing.get("latitude") is None:
            raise ValueError(f"{landing_name} has no usable coordinates ({landing.get('problem', 'unknown')})")
        out = {"change": "landing", "result_id": result_id, "site_id": site["site_id"], "name": landing_name}
        if plan.landing:
            out["replaces"] = plan.landing.name
        return out
    if change == "route":
        if not route_id or not ROUTE_ID.match(route_id.strip()):
            raise ValueError("give the 8-character `route_id` from plan_route_to_launch")
        out = {"change": "route", "route_id": route_id.strip()}
        if plan.route:
            out["replaces"] = plan.route.summary or "the planned route"
        return out
    if change == "day":
        try:
            day = Date.fromisoformat(date or "")
        except ValueError:
            raise ValueError("give `date` as YYYY-MM-DD") from None
        out = {"change": "day", "date": day.isoformat()}
        if plan.day:
            if plan.day.date == day.isoformat():
                raise ValueError(f"the plan's day is already {day.isoformat()}")
            out["replaces"] = plan.day.date
        return out
    # checklist
    texts = [" ".join(item.split()) for item in items or [] if item and item.strip()]
    if not texts:
        raise ValueError("give at least one item")
    if len(texts) > MAX_ITEMS or any(len(text) > MAX_ITEM_CHARS for text in texts):
        raise ValueError(f"at most {MAX_ITEMS} items of at most {MAX_ITEM_CHARS} characters")
    return {"change": "checklist", "items": texts}
