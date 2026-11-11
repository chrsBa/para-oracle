"""FastAPI app. CopilotKit in the browser talks AG-UI to POST /agent; the map reads /api/layers/*."""

import math
from datetime import date
from typing import Annotated, Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse, Response

from .agent import build_agent
from .airspace import AirspaceStore, AirspaceUnavailable, check_day
from .launch_sites import load_hikeandfly, load_sites
from .clouds import CloudsUnavailable, cloud_day
from .foehn import FoehnStore
from .rain import RainStore
from .routes import RoutePlanner
from .settings import REPO_ROOT, load_settings
from .tools.airspace import airspace_tools
from .tools.launch_sites import LaunchWind, launch_sites_tools
from .geocode import GeocodeUnavailable, PlaceNotFound
from .routes import NoRoute, RouteUnavailable
from .tools.routes import plan_trip, route_tools
from .tools.model_compare import ModelComparison, comparison_tool
from .tools.wind_aloft import ABOVE_SEA_M, REGION_ABOVE_GROUND_M, WindAloft, aloft_tools
from .tools.wind_near_ground import HEIGHTS_M as NEAR_GROUND_M
from .tools.wind_near_ground import WindNearGround, near_ground_tool
from .wind import DayUnavailable, WindStore, WindUnavailable, utc_iso, utc_now, wind_response
from .wind_detail import LEVELS, DetailPaused, DetailStore, DetailUnavailable, TooManyPoints

settings = load_settings()
wind_store = WindStore(REPO_ROOT / "cache" / "wind")
wind_detail_store = DetailStore(wind_store)
# The same ledger as the map: one Open-Meteo minute limit per IP, and one request at a time.
model_comparison = ModelComparison(wind_store.ledger)
wind_aloft_store = WindAloft(wind_store.ledger)
near_ground_store = WindNearGround(wind_store.ledger, wind_store)
airspace_store = AirspaceStore()
rain_store = RainStore(REPO_ROOT / "cache" / "meteoswiss-rain")
launch_wind = LaunchWind(
    [
        *load_sites(REPO_ROOT / "output" / "sites.json"),
        *load_hikeandfly(REPO_ROOT / "output" / "hikeandfly_routes_ch.json"),
    ],
    wind_store.ledger,
    airspace=airspace_store,
    rain=rain_store,
    foehn=FoehnStore(wind_store.ledger),
)
route_planner = RoutePlanner(settings.ors_api_key)
agent = build_agent(
    settings,
    tools=[
        *launch_sites_tools(launch_wind),
        comparison_tool(model_comparison),
        *aloft_tools(wind_aloft_store),
        near_ground_tool(near_ground_store),
        *airspace_tools(airspace_store),
        *route_tools(route_planner),
    ],
)

app = FastAPI(title="Para-Oracle")
# The defaults allow only GET, so the browser's preflight for POST /agent would fail.
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)
# Binding to 127.0.0.1 keeps out other machines; checking the Host header also stops a web page
# that rebinds its own hostname to 127.0.0.1 from driving /agent and spending the API key.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
# A wind day is ~100 kB of JSON. Starlette leaves text/event-stream alone by default, so /agent
# still streams token by token.
app.add_middleware(GZipMiddleware, minimum_size=1000)


@app.post("/agent")
async def run_agent(request: Request) -> Response:
    return await AGUIAdapter.dispatch_request(request, agent=agent)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "model": settings.model, "prompt": settings.prompt}


DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"


def parse_date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise HTTPException(422, f"{text} is not a calendar date") from None


def no_day(error: DayUnavailable, date_: str) -> HTTPException:
    available = ", ".join(d.isoformat() for d in error.days) or "none"
    return HTTPException(404, f"No wind forecast for {date_}. Available days: {available}.")


@app.get("/api/layers/wind")
async def wind_layer(
    date_: Annotated[str | None, Query(alias="date", pattern=DATE_PATTERN, description="Swiss local date")] = None,
) -> dict[str, Any]:
    """10 m wind on the grid for one Swiss local day, 06:00-20:00 (no date: the next day with
    hours still to come)."""
    day = None if date_ is None else parse_date(date_)
    try:
        snapshot, stale = await wind_store.current()
    except WindUnavailable as error:
        raise HTTPException(503, str(error)) from None
    try:
        return wind_response(snapshot, stale, day, utc_now())
    except DayUnavailable as error:
        if day is None:
            # Nothing from today on (an old cache, say): missing data, not a wrong date.
            why = "The cached wind forecast has no hours from today on and Open-Meteo didn't answer."
            if not stale:
                why = "Open-Meteo's wind forecast has no hours from today on."
            raise HTTPException(503, f"{why} Try again in a minute.") from None
        raise no_day(error, date_) from None


@app.get("/api/layers/clouds")
async def clouds_layer(
    date_: Annotated[str, Query(alias="date", pattern=DATE_PATTERN, description="Swiss local date")],
) -> dict[str, Any]:
    """Low, mid and high cloud cover and the cloud base on 0.1° cells within 10 km of Switzerland,
    on the wind layer's hours. They come with the wind grid's fetch, so this never calls Open-Meteo
    by itself. The map loads it only while the cloud layer is on."""
    day = parse_date(date_)
    try:
        snapshot, stale = await wind_store.current()
    except WindUnavailable as error:
        raise HTTPException(503, str(error)) from None
    try:
        return cloud_day(snapshot, stale, day, utc_now())
    except CloudsUnavailable as error:
        raise HTTPException(503, str(error)) from None
    except DayUnavailable as error:
        available = ", ".join(d.isoformat() for d in error.days) or "none"
        raise HTTPException(404, f"No cloud forecast for {date_}. Available days: {available}.") from None


@app.get("/api/layers/wind/detail", response_model=None)
async def wind_detail_layer(
    date_: Annotated[str, Query(alias="date", pattern=DATE_PATTERN, description="Swiss local date")],
    south: float,
    west: float,
    north: float,
    east: float,
    level: Annotated[int, Query(description="3: 0.05° (map zoom 9), 4: 0.025° (zoom 10 on)")],
) -> dict[str, Any] | JSONResponse:
    """The finer points the base grid lacks, inside the box, on the base day's hours. Fetched
    on demand within a daily budget; 429 with `retry_at` when that is spent."""
    day = parse_date(date_)
    if not all(math.isfinite(v) for v in (south, west, north, east)):
        raise HTTPException(422, "The box must be finite numbers.")
    if not (south < north and west < east):
        raise HTTPException(422, "The box needs south < north and west < east.")
    if level not in LEVELS:
        raise HTTPException(422, f"level must be one of {', '.join(map(str, LEVELS))}.")
    try:
        points = wind_detail_store.points(south, west, north, east, level)
        return await wind_detail_store.day(day, points, level, utc_now())
    except TooManyPoints as error:
        raise HTTPException(422, str(error)) from None
    except WindUnavailable as error:
        raise HTTPException(503, str(error)) from None
    except DayUnavailable as error:
        raise no_day(error, date_) from None
    except DetailPaused as error:
        wait = max(1, math.ceil(error.retry_at - wind_detail_store.clock()))
        return JSONResponse(
            {"detail": str(error), "retry_at": utc_iso(error.retry_at)},
            status_code=429,
            headers={"Retry-After": str(wait)},
        )
    except DetailUnavailable as error:
        headers = None if error.retry_after is None else {"Retry-After": str(max(1, math.ceil(error.retry_after)))}
        raise HTTPException(503, str(error), headers=headers) from None


@app.get("/api/layers/wind-aloft")
def wind_aloft_layer(
    date_: Annotated[str, Query(alias="date", pattern=DATE_PATTERN, description="Swiss local date")],
    height_m: int,
    above: Annotated[str, Query(pattern="^(sea|ground)$")],
) -> dict[str, Any]:
    """Wind at one height on the points the agent has fetched: 10-200 m above ground from the fine
    grid, the other heights from the 0.2° grid. Cached points only; this never calls Open-Meteo,
    so an empty `points` means the agent hasn't asked for that area yet."""
    day = parse_date(date_)
    if above == "ground" and height_m in NEAR_GROUND_M:
        return near_ground_store.layer(day, height_m)
    heights = ABOVE_SEA_M if above == "sea" else REGION_ABOVE_GROUND_M
    if height_m not in heights:
        allowed = heights if above == "sea" else (*NEAR_GROUND_M, *REGION_ABOVE_GROUND_M)
        raise HTTPException(422, f"height_m above {above} must be one of {', '.join(map(str, allowed))}.")
    return wind_aloft_store.layer(day, height_m, above)


@app.get("/api/layers/airspace")
async def airspace_layer(
    date_: Annotated[str, Query(alias="date", pattern=DATE_PATTERN, description="Swiss local date")],
) -> dict[str, Any]:
    """Every airspace and SHV wildlife zone valid on the day, as GeoJSON with each floor in metres
    and its status from the day's DABS (`dabs.error` says why there is none). The map loads it
    only when the pilot switches the airspace layer on."""
    day = parse_date(date_)
    try:
        check_day(day)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    try:
        return await airspace_store.layer(day)
    except AirspaceUnavailable as error:
        raise HTTPException(503, str(error)) from None


@app.get("/api/route-to-launch")
async def route_to_launch(
    latitude: float,
    longitude: float,
    name: str,
    travel: str = "public_transport",
    up: str = "auto",
    from_place: str | None = None,
    from_latitude: float | None = None,
    from_longitude: float | None = None,
    date_: Annotated[str | None, Query(alias="date", pattern=DATE_PATTERN, description="Swiss local date")] = None,
    time: Annotated[str | None, Query(pattern=r"^\d{2}:\d{2}$", description="HH:MM Swiss time")] = None,
    arrive_by: bool = False,
    via_place: str | None = None,
) -> dict[str, Any]:
    """The trip panel's "Getting there": the same trip as the agent's `plan_route_to_launch`
    (to the bottom, up, the walk to the launch), with `route` for the map. No LLM involved."""
    try:
        result, route = await plan_trip(
            route_planner, travel, latitude, longitude, name, up, from_place,
            from_latitude, from_longitude, None, date_, time, arrive_by, via_place,
        )
    except (NoRoute, PlaceNotFound) as error:
        raise HTTPException(404, f"{str(error)[:1].upper()}{str(error)[1:]}.") from None
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    except (RouteUnavailable, GeocodeUnavailable) as error:
        raise HTTPException(503, str(error)) from None
    return {"result": result, "route": route}
