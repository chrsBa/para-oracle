"""Agent tool for the way to a launch: to the bottom of the mountain by car, bike or public transport,
then up by lift or on foot (para_oracle/routes.py does the work). The result carries an AG-UI CUSTOM event (MAP_EVENT) that draws the route on the
chat's map, with coordinates from the routing services, not from the LLM.
"""

import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any, Literal, get_args

from ag_ui.core import CustomEvent, EventType
from pydantic_ai import ToolReturn

from ..geocode import GeocodeUnavailable, PlaceNotFound, find_place
from ..routes import NoRoute, Point, RoutePlanner, RouteUnavailable
from ..trails import MAX_RADIUS_KM, trails_around, trails_near
from ..trails import SOURCE as TRAILS_SOURCE
from ..wind import SWISS

MAP_EVENT = "route"
"""The AG-UI CUSTOM event name the frontend's map listens for (app/frontend, route.ts)."""
LOCATION_TOOL = "ask_device_location"
"""The frontend's tool that asks for the device's location (app/frontend, device-location.ts)."""
TRAILS_EVENT = "hiking_trails"
"""The event that draws the official trails around a point (app/frontend, route.ts)."""
SOUTH, NORTH, WEST, EAST = 45.6, 48.0, 5.7, 10.7
"""Switzerland with a margin: the services and swisstopo's terrain cover it."""

Travel = Literal["car", "bike", "road_bike", "mountain_bike", "e_bike", "public_transport", "none"]
Up = Literal["auto", "lift", "hike"]
TRAVELS = get_args(Travel)
UPS = get_args(Up)


def check_point(lat: float, lon: float, what: str) -> None:
    if not (SOUTH <= lat <= NORTH and WEST <= lon <= EAST):
        raise ValueError(f"{what} {lat}, {lon} lies outside Switzerland")


async def resolve(
    name: str | None, lat: float | None, lon: float | None, what: str, near: Point
) -> Point | None:
    """A point from coordinates, or from a Swiss place name via swisstopo's search: of several
    places of that name, the one nearest the launch."""
    if lat is not None and lon is not None:
        check_point(lat, lon, what)
        return Point(name or what, lat, lon)
    if name:
        place = await find_place(name, near=(near.lat, near.lon))
        return Point(place.label, place.lat, place.lon)
    return None


async def plan_trip(
    planner: RoutePlanner,
    travel: str,
    to_latitude: float,
    to_longitude: float,
    to_name: str,
    up: str = "auto",
    from_place: str | None = None,
    from_latitude: float | None = None,
    from_longitude: float | None = None,
    bottom_place: str | None = None,
    date: str | None = None,
    time: str | None = None,
    arrive_by: bool = False,
    via_place: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The trip for the agent's tool and for the launch card (`GET /api/route-to-launch`): the
    result, and the map's route (the CUSTOM event's value). Raises ValueError, NoRoute,
    PlaceNotFound, RouteUnavailable or GeocodeUnavailable."""
    if travel not in TRAVELS:
        raise ValueError(f"travel must be one of {', '.join(TRAVELS)}")
    if up not in UPS:
        raise ValueError(f"up must be one of {', '.join(UPS)}")
    check_point(to_latitude, to_longitude, "The launch")
    launch = Point(to_name, to_latitude, to_longitude)
    if not from_place and (from_latitude is None or from_longitude is None):
        raise ValueError("give `from_place`, or `from_latitude` and `from_longitude`")
    day = datetime.strptime(date, "%Y-%m-%d").date() if date else datetime.now(SWISS).date()
    clock = datetime.strptime(time, "%H:%M").time() if time else datetime.now(SWISS).time()
    when = datetime.combine(day, clock.replace(second=0, microsecond=0), tzinfo=SWISS)
    # The timetable searches the pilot's words itself; the map and openrouteservice need a point.
    origin = f"{from_latitude:.5f},{from_longitude:.5f}" if from_latitude is not None else from_place
    start = await resolve(from_place, from_latitude, from_longitude, "The start", launch)
    bottom = await resolve(bottom_place, None, None, "The bottom", launch)
    via = None
    if via_place and travel not in ("public_transport", "none"):
        # Not the nearest to the launch: "via Bern" means the town, not a Bern street near the launch.
        place = await find_place(via_place)
        via = Point(place.label, place.lat, place.lon)
    elif via_place and travel == "none":
        raise ValueError("a via place needs a way to the bottom (car, bike or public transport)")
    plan = await planner.trip(
        None if travel == "none" else travel, up, start, origin, launch, bottom, when, arrive_by, via, via_place
    )

    # Only the official trails along the hike, not the whole country's.
    trails = None
    foot = next((leg for leg in plan["legs"] if leg["mode"] == "foot"), None)
    if foot is not None:
        try:
            trails = await trails_near(foot["coordinates"])
        except RouteUnavailable as error:
            plan["result"]["notes"].append(f"The official hiking trails can't be shown: {error}")

    start_point = plan["start"]
    route_id = uuid.uuid4().hex[:8]
    value = {
        "route_id": route_id,
        "mode": "bike" if travel.endswith("bike") else "hike" if travel == "none" else travel,
        "from": start_point.as_dict(),
        "to": launch.as_dict(),
        "legs": plan["legs"],
        "summary": plan["summary"],
        "trails": trails["geojson"] if trails else None,
        "source": plan["source"] + (f"; {TRAILS_SOURCE}" if trails else ""),
    }
    result = {
        **({"from_found": start_point.name} if from_place else {}),
        **({"via_found": via.name} if via else {"via": via_place} if via_place else {}),
        **plan["result"],
        "route_id": route_id,
        "drawn_on_map": True,
        "source": value["source"],
    }
    if trails:
        result["trails_on_map"] = {k: trails[k] for k in ("sections", "km", "alpine_km", "buffer_m")}
    # The steps for the route card, so a route the agent plans shows like one planned in a launch card.
    value["trip"] = {k: v for k, v in result.items() if k not in ("drawn_on_map", "trails_on_map")}
    return result, value


def route_tools(planner: RoutePlanner) -> list[Callable[..., Awaitable[Any]]]:
    """The agent tools, bound to `planner`."""

    async def plan_route_to_launch(
        travel: Travel,
        to_latitude: float,
        to_longitude: float,
        to_name: str,
        up: Up = "auto",
        from_place: str | None = None,
        from_latitude: float | None = None,
        from_longitude: float | None = None,
        bottom_place: str | None = None,
        date: str | None = None,
        time: str | None = None,
        arrive_by: bool = False,
        via_place: str | None = None,
    ) -> ToolReturn | dict[str, Any]:
        """The way from the pilot's start to a launch in Switzerland, drawn on the map beside the
        chat, in steps: to the bottom of the mountain, up, and the walk to the launch.

        The bottom is found by the tool: the valley station of the lift on the Swiss timetable's
        best connection to the launch (cable car, cog railway, funicular, chair lift), or, where no
        lift goes, the last stop before the launch. Pass `bottom_place` only when the pilot names
        one (a car park, a trailhead, a valley station).

        - travel (to the bottom): "car" or a bike ("bike", "road_bike", "mountain_bike", "e_bike"):
          openrouteservice road route with distance and time. "public_transport": the timetable
          (transport.opendata.ch) with lines, times, platforms and walks. "none": the pilot is
          already at the bottom, which is then `from_place`.
        - up: "lift" (the timetable's lift from the bottom, after the arrival there), "hike"
          (openrouteservice foot-hiking path from the bottom, ascent and descent from swisstopo's
          terrain, DIN 33466 walking time without breaks, SAC trail grades from OpenStreetMap,
          often unknown), or "auto" (the lift where there is one, else the hike).

        Each step says where it starts and ends, and its times; `notes` say what is not checked.

        Args:
            travel: How the pilot gets to the bottom, see above.
            to_latitude: WGS84 latitude of the launch, from `find_launch_sites`.
            to_longitude: WGS84 longitude of the launch.
            to_name: The launch's name, for the map.
            up: How the pilot goes up, see above. Default "auto".
            from_place: Where the pilot starts, as a Swiss place, station or address in the pilot's
                words ("Zürich HB", "Luzern"). Give this, or `from_latitude` and `from_longitude`.
                If the pilot hasn't said where they start, leave all three out instead of asking:
                the tool then tells you to call `ask_device_location`.
            from_latitude: WGS84 latitude of the start, only from the pilot or a tool result.
            from_longitude: WGS84 longitude of the start.
            bottom_place: Only when the pilot names it: the place to go up from.
            date: Swiss local date, YYYY-MM-DD; leave out for today.
            time: HH:MM Swiss time to leave the start; leave out for now.
            arrive_by: True when `time` is when the pilot wants to be at the launch.
            via_place: Only when the pilot wants to pass through a place on the way to the bottom
                ("via Bern", "über Luzern", "en passant par Thoune"): that place in the pilot's
                words. Car, bike and public transport; not with travel "none".
        """
        if not from_place and (from_latitude is None or from_longitude is None):
            # Small models ask "where do you start?" in text despite the prompt; the tool result
            # steers them to the location prompt, which offers the device's location first.
            return {
                "error": "No start given.",
                "next_step": (
                    f"Call `{LOCATION_TOOL}` now, before asking the pilot anything. If it returns "
                    "`shared: true`, call this tool again with its `latitude` and `longitude` as "
                    "`from_latitude` and `from_longitude` and `from_place` \"your location\". If "
                    "`shared: false`, ask the pilot where they start, and pass it as `from_place`."
                ),
            }
        try:
            result, value = await plan_trip(
                planner, travel, to_latitude, to_longitude, to_name, up, from_place,
                from_latitude, from_longitude, bottom_place, date, time, arrive_by, via_place,
            )
        except (NoRoute, PlaceNotFound) as error:
            return {"error": f"{error}."}
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}
        except (RouteUnavailable, GeocodeUnavailable) as error:
            return {"error": str(error)}
        event = CustomEvent(type=EventType.CUSTOM, name=MAP_EVENT, value=value)
        return ToolReturn(return_value=result, metadata=event)

    async def show_hiking_trails(
        latitude: float, longitude: float, name: str, radius_km: float = 2.0
    ) -> ToolReturn | dict[str, Any]:
        """Draw the official Swiss hiking trails (swisstopo) within `radius_km` of a point on the
        map beside the chat, for when the pilot wants more trails than those along a planned hike
        (other ways up, trails around a launch or a landing). Replaces the trails shown before.
        Alpine trails (blue-white) are marked; swisstopo's data doesn't tell hiking trails from
        mountain trails.

        Args:
            latitude: WGS84 latitude of the centre, e.g. a launch from `find_launch_sites`.
            longitude: WGS84 longitude of the centre.
            name: What the centre is, for the map ("Pilatus Kulm launch").
            radius_km: Radius in km, default 2, at most 10.
        """
        try:
            check_point(latitude, longitude, "The point")
            if not 0.2 <= radius_km <= MAX_RADIUS_KM:
                raise ValueError(f"radius_km must be from 0.2 to {MAX_RADIUS_KM:g}")
            trails = await trails_around(latitude, longitude, radius_km)
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}
        except RouteUnavailable as error:
            return {"error": str(error)}
        event = CustomEvent(
            type=EventType.CUSTOM,
            name=TRAILS_EVENT,
            value={
                "center": {"name": name, "latitude": latitude, "longitude": longitude},
                "radius_km": radius_km,
                "trails": trails["geojson"],
                "source": TRAILS_SOURCE,
            },
        )
        result = {k: trails[k] for k in ("sections", "km", "alpine_km", "radius_km")}
        if trails["cut"]:
            result["note"] = "Too many trails in this area: only part is shown. Use a smaller radius."
        return ToolReturn(return_value={**result, "drawn_on_map": True, "source": TRAILS_SOURCE}, metadata=event)

    return [plan_route_to_launch, show_hiking_trails]
