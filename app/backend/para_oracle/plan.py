"""The pilot's trip plan, as the browser sends it with every run (AG-UI `state`).

The plan holds only the pilot's decisions (day, launch, landing, the way there, a checklist). The
browser owns it: it changes when the pilot clicks "Add to plan" in a card or confirms a proposal
card, or when they ask the agent to add something (`add_to_plan`, which the browser applies with an
Undo). The agent reads it here; on its own it can only propose changes (`propose_plan_change`).

The state comes from the client, so every field is optional, bounded and validated; anything
unexpected is dropped rather than failing the run.
"""

from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    ValidatorFunctionWrapHandler,
    field_validator,
)
from pydantic_ai import RunContext
from pydantic_ai.ui import StateDeps

Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]


class _Lenient(BaseModel):
    model_config = ConfigDict(extra="ignore")


class PlanDay(_Lenient):
    date: ShortText


class PlanLaunch(_Lenient):
    result_id: ShortText | None = None
    site_id: ShortText
    name: ShortText
    kind: ShortText | None = None
    latitude: float | None = None
    longitude: float | None = None
    altitude_m: float | None = None
    date: ShortText | None = None
    fit: Text | None = None
    """What the search said when the pilot added it, e.g. "fits 10:00-14:00, up to 22 km/h"."""
    added_at: ShortText | None = None


class PlanLanding(_Lenient):
    name: ShortText
    latitude: float | None = None
    longitude: float | None = None
    altitude_m: float | None = None


class PlanRoute(_Lenient):
    route_id: ShortText | None = None
    summary: Text | None = None
    from_place: ShortText | None = None
    to: ShortText | None = None


class PlanCheck(_Lenient):
    text: Text
    done: bool = False


class TripPlanState(_Lenient):
    day: PlanDay | None = None
    launch: PlanLaunch | None = None
    landing: PlanLanding | None = None
    route: PlanRoute | None = None
    checklist: list[PlanCheck] = Field(default_factory=list, max_length=30)


class ChatState(_Lenient):
    """The whole AG-UI state the browser sends; only the plan so far."""

    trip_plan: TripPlanState | None = None

    @field_validator("trip_plan", mode="wrap")
    @classmethod
    def _drop_a_broken_plan(cls, value: Any, handler: ValidatorFunctionWrapHandler) -> TripPlanState | None:
        # A malformed plan from the client must not fail the run: the agent then sees no plan.
        try:
            return handler(value)
        except ValidationError:
            return None


PlanDeps = StateDeps[ChatState]

SLOTS = ("day", "launch", "landing", "route", "checklist")


def plan_of(deps: Any) -> TripPlanState:
    """The plan in a run's deps; an empty plan when there is none (tests, a client without it)."""
    state = getattr(deps, "state", None)
    plan = getattr(state, "trip_plan", None)
    return plan if isinstance(plan, TripPlanState) else TripPlanState()


def _number(value: float | None, digits: int) -> str:
    return "?" if value is None else f"{value:.{digits}f}"


def describe_plan(plan: TripPlanState) -> str:
    """The plan as a few lines for the system prompt."""
    lines: list[str] = []
    if plan.day:
        lines.append(f"- Day: {plan.day.date}")
    if plan.launch:
        launch = plan.launch
        kind = "hike & fly route" if launch.kind == "hike_and_fly" else "SHV/FSVL launch site"
        place = f"{_number(launch.latitude, 5)}, {_number(launch.longitude, 5)}"
        height = "" if launch.altitude_m is None else f", {launch.altitude_m:.0f} m"
        ids = f"result_id {launch.result_id}, site_id {launch.site_id}" if launch.result_id else f"site_id {launch.site_id}"
        checked = f"; when the pilot added it, for {launch.date}: {launch.fit}" if launch.fit else ""
        lines.append(f"- Launch: {launch.name} ({kind}; {ids}; {place}{height}){checked}")
    if plan.landing:
        landing = plan.landing
        lines.append(f"- Landing: {landing.name} ({_number(landing.latitude, 5)}, {_number(landing.longitude, 5)})")
    if plan.route:
        route = plan.route
        parts = [p for p in (route.summary, f"from {route.from_place}" if route.from_place else None) if p]
        ids = f" (route_id {route.route_id})" if route.route_id else ""
        lines.append(f"- Getting there: {'; '.join(parts) or 'planned'}{ids}")
    if plan.checklist:
        done = sum(item.done for item in plan.checklist)
        items = "; ".join(f"[{'x' if item.done else ' '}] {item.text}" for item in plan.checklist[:10])
        lines.append(f"- Checklist ({done} of {len(plan.checklist)} done): {items}")
    if not lines:
        return "The pilot's plan is empty: nothing is decided yet."
    return (
        "The pilot's plan (their decisions so far; it changes only by the pilot's clicks or when "
        "they ask you to add something, never by itself):\n" + "\n".join(lines)
    )


def plan_instruction(ctx: RunContext[PlanDeps]) -> str:
    """The plan for this run, after the static prompt (which stays cacheable)."""
    return describe_plan(plan_of(ctx.deps))
