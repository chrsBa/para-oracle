"""Agent tool `show_clouds_on_map`: switches on the map's cloud layer (para_oracle/clouds.py).

The cloud layer is drawn only on demand: by the map's "Show clouds" button, or by this tool, whose
result carries an AG-UI CUSTOM event (MAP_EVENT) that switches the layer on, on a day and in a view
(cloud cover per layer, or the cloud base). The tool checks that the forecast has the day first,
so the agent never promises a map the browser can't draw.
"""

from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any, Literal

from ag_ui.core import CustomEvent, EventType
from pydantic_ai import ToolReturn

from ..airspace import EAST, NORTH, SOUTH, WEST
from ..clouds import CloudsUnavailable, cloud_day
from ..wind import DayUnavailable, WindStore, WindUnavailable, utc_now

MAP_EVENT = "clouds"
"""The AG-UI CUSTOM event name the frontend's map listens for (app/frontend, clouds.ts)."""

View = Literal["cover", "base"]


def clouds_tools(wind_store: WindStore) -> list[Callable[..., Awaitable[Any]]]:
    """The agent tools, bound to the wind layer's store (the clouds come with its forecast)."""

    async def show_clouds_on_map(
        date: str,
        view: View = "cover",
        latitude: float | None = None,
        longitude: float | None = None,
    ) -> ToolReturn | dict[str, Any]:
        """Switch on the cloud layer of the map beside the chat for a day, hour by hour on the
        map's time bar: "cover" shows how much of the sky low, mid and high clouds cover; "base"
        shows the cloud base in metres above sea level. Only when the pilot asks to see the clouds
        on the map. With a point, the map zooms to it. The pilot reads the map; you get no cloud
        values from this tool (`find_launch_sites` checks the cloud base at each launch).

        Args:
            date: Swiss local date, YYYY-MM-DD, a day of the wind forecast (today and the next days).
            view: "cover" (default) for the cloud cover, "base" for the cloud base.
            latitude: Optional WGS84 latitude to zoom to, e.g. a launch.
            longitude: Optional WGS84 longitude to zoom to.
        """
        try:
            day = datetime.strptime(date, "%Y-%m-%d").date()
            focus = None
            if latitude is not None and longitude is not None:
                if not (SOUTH <= latitude <= NORTH and WEST <= longitude <= EAST):
                    raise ValueError(f"{latitude}, {longitude} lies outside Switzerland")
                focus = {"latitude": latitude, "longitude": longitude}
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}
        try:
            snapshot, stale = await wind_store.current()
            cloud_day(snapshot, stale, day, utc_now())
        except WindUnavailable as error:
            return {"error": f"The cloud forecast is unavailable: {error}"}
        except CloudsUnavailable as error:
            return {"error": str(error)}
        except DayUnavailable as error:
            days = ", ".join(d.isoformat() for d in error.days) or "none"
            return {"error": f"No cloud forecast for {day.isoformat()}. Days with one: {days}."}
        event = CustomEvent(
            type=EventType.CUSTOM,
            name=MAP_EVENT,
            value={"date": day.isoformat(), "view": view, "focus": focus},
        )
        return ToolReturn(
            return_value={"shown_on_map": True, "date": day.isoformat(), "view": view},
            metadata=event,
        )

    return [show_clouds_on_map]
