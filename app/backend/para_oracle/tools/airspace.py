"""Agent tools for airspace: a briefing at one point, the ceilings at several points, the day's
DABS, and the airspace layer on the map (para_oracle/airspace.py does the work).

The airspace layer is drawn only on demand: by the map's "Airspace" button, or by
`show_airspace_on_map`, whose result carries an AG-UI CUSTOM event (MAP_EVENT) that switches the
layer on. The briefing tools never switch it on by themselves.
"""

from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any

from ag_ui.core import CustomEvent, EventType
from pydantic import BaseModel, Field
from pydantic_ai import ToolReturn

from ..airspace import AirspaceStore, AirspaceUnavailable, check_day, check_point

MAP_EVENT = "airspace"
"""The AG-UI CUSTOM event name the frontend's map listens for (app/frontend, airspace.ts)."""
MAX_POINTS = 25


class AirspacePoint(BaseModel):
    name: str = Field(description="A label for the point, e.g. the launch's name.")
    latitude: float
    longitude: float


def parse_day(text: str):
    day = datetime.strptime(text, "%Y-%m-%d").date()
    check_day(day)
    return day


def airspace_tools(store: AirspaceStore) -> list[Callable[..., Awaitable[Any]]]:
    """The agent tools, bound to `store`."""

    async def get_airspace_briefing(
        latitude: float, longitude: float, date: str, radius_km: float = 5.0
    ) -> dict[str, Any]:
        """Airspace briefing for one point in Switzerland on a day: how high the pilot may fly
        without a clearance (`summary.ceiling`, metres above sea level, and the airspace that sets
        it), lower ceilings that apply only at times (`summary.conditional_ceilings`: HX, MIL ON,
        DABS activations), radio requirements, every airspace overhead and within `radius_km`
        with its limits, status and frequency, DABS/NOTAM activities nearby, SHV wildlife
        agreements, and BAFU wildlife zones on the ground at the point.

        Uses the SHV/FSVL airspace data and the day's DABS. The DABS exists for today and, from
        about 16:00, for tomorrow; for later days the DABS areas have "status unknown".

        Args:
            latitude: WGS84 latitude of the point, e.g. a launch from `find_launch_sites`.
            longitude: WGS84 longitude.
            date: Swiss local date, YYYY-MM-DD, from today up to 5 days ahead.
            radius_km: Radius for the airspaces nearby, km. Default 5, at most 20.
        """
        try:
            day = parse_day(date)
            check_point(latitude, longitude)
            if not 0 <= radius_km <= 20:
                raise ValueError("radius_km must be from 0 to 20")
            return await store.briefing(latitude, longitude, day, radius_km)
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}
        except AirspaceUnavailable as error:
            return {"error": str(error)}

    async def get_airspace_ceilings(points: list[AirspacePoint], date: str) -> dict[str, Any]:
        """How high the pilot may fly without a clearance at several points in Switzerland on a
        day, to compare areas or launches: per point the ceiling (metres above sea level, and the
        airspace that sets it), the lower ceilings that apply only at times (HX, MIL ON, DABS),
        radio requirements, and airspaces from the ground within 2 km (a nearby CTR, say).
        Shorter than `get_airspace_briefing`; use that for one point in detail.

        Args:
            points: Up to 25 points, each with a name and WGS84 coordinates, e.g. launches from
                `find_launch_sites`.
            date: Swiss local date, YYYY-MM-DD, from today up to 5 days ahead.
        """
        try:
            day = parse_day(date)
            if not 1 <= len(points) <= MAX_POINTS:
                raise ValueError(f"give 1 to {MAX_POINTS} points")
            return await store.ceilings([(p.name, p.latitude, p.longitude) for p in points], day)
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}
        except AirspaceUnavailable as error:
            return {"error": str(error)}

    async def get_dabs(date: str) -> dict[str, Any]:
        """The DABS (Daily Airspace Bulletin Switzerland) of a day: every activated restricted or
        danger area and NOTAM activity in Switzerland, with Swiss local and UTC times, lower and
        upper limits, centre and radius, and the bulletin's version and issue time. Published for
        today and, from about 16:00, for tomorrow; for other days the result has an `error`.

        Args:
            date: Swiss local date, YYYY-MM-DD: today or tomorrow.
        """
        try:
            return await store.dabs_day(parse_day(date))
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}

    async def show_airspace_on_map(
        date: str, latitude: float | None = None, longitude: float | None = None
    ) -> ToolReturn | dict[str, Any]:
        """Switch on the airspace layer of the map beside the chat for a day: every airspace,
        coloured by how high the pilot may fly below it, with the day's DABS activations. Only
        when the pilot asks to see the airspace on the map. With a point, the map zooms to it.

        Args:
            date: Swiss local date, YYYY-MM-DD, from today up to 5 days ahead.
            latitude: Optional WGS84 latitude to zoom to, e.g. a launch.
            longitude: Optional WGS84 longitude to zoom to.
        """
        try:
            day = parse_day(date)
            focus = None
            if latitude is not None and longitude is not None:
                check_point(latitude, longitude)
                focus = {"latitude": latitude, "longitude": longitude}
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}
        event = CustomEvent(type=EventType.CUSTOM, name=MAP_EVENT, value={"date": day.isoformat(), "focus": focus})
        return ToolReturn(return_value={"shown_on_map": True, "date": day.isoformat()}, metadata=event)

    return [get_airspace_briefing, get_airspace_ceilings, get_dabs, show_airspace_on_map]
