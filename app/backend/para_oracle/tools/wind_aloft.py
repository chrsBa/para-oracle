"""Wind at heights above sea level and above ground, for a point or a region, from Open-Meteo.

Open-Meteo has no wind at chosen heights. Its DWD ICON model (`icon_seamless`) gives wind at
10, 80, 120 and 180 m above the model terrain, and on pressure levels with each level's
geopotential height, its actual height above sea level in metres for that hour. Per point and
hour we stack these into one column of heights above sea level, and each target height takes the
model height nearest to it, without interpolation (team decision, 2026-11-04); the answer names
the height a value comes from. A tie takes the higher one: wind mostly grows with height, so that
errs towards caution. Heights above ground are the point's terrain (`elevation`, Open-Meteo's
90 m elevation model) plus the offset. MeteoSwiss's ICON-CH1/CH2 are published at 10 m only
(checked 2026-11-04), so they can't be used here; wind_near_ground.py uses ICON-CH1 for 10 m.

Pressure levels count only above the highest surface level (terrain + 180 m): below that, the
model extrapolates under the real terrain (900 hPa reads ~1,070 m at an 1,834 m launch). Open-Meteo
has no level between 800 hPa (~2,040 m) and 700 hPa (~3,120 m): 2,500 m, say, takes the value
from ~2,040 m, and an inversion or shear in that layer goes unseen.

Cost: 23 variables of one model for 7 days weigh 2.3 calls per location (max(1, variables x
models / 10 x max(1, days / 14)); data-sources.md §4.1). A point costs 3 in the ledger, all of
Switzerland at 0.2° (164 points) 378. Both spend from the agent's budget (`agent_free_at`).
"""

import asyncio
import logging
import math
import statistics
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

import httpx2

from .model_compare import check_point, fetch_meta, run_label
from ..open_meteo_calls import AGENT_DAILY_CALLS, CallLedger, agent_free_at, wait_for_minute
from ..wind import (
    FORECAST_URL,
    MASK,
    NOT_SENT,
    SWISS,
    TIMEOUT,
    UNITS_PER_DEGREE,
    USER_AGENT,
    _is_number,
    local_iso,
    utc_day,
    utc_iso,
)

log = logging.getLogger(__name__)

ABOVE_SEA_M = (1000, 1500, 2000, 2500, 3000, 3500, 4000)
ABOVE_GROUND_M = (10, 100, 200, 500, 1000)
"""Team choice (2026-11-04): the heights shown to pilots."""
REGION_ABOVE_GROUND_M = (500, 1000)
"""The region summary's heights above ground; 10-200 m come from wind_near_ground.py on a finer grid."""
NEAR_GROUND_M = 200
"""On the 0.2° grid, a height above sea level less than this above a point's terrain is left out
(team decision, 2026-11-04): wind that near the ground needs the finer grid of wind_near_ground.py."""
SURFACE_M = (10, 80, 120, 180)
"""Open-Meteo's heights above the model terrain."""
PRESSURE_HPA = (900, 850, 800, 700, 600)
"""900 hPa (~1,070 m) for low valleys up to 600 hPa (~4,300 m), above the 4,000 m target."""
MODEL = "icon_seamless"
META_ID = "dwd_icon_d2"
"""icon_seamless is ICON-D2 for the first ~48 h, then ICON-EU and ICON global; the run named is
ICON-D2's."""
VARIABLES = (
    *(f"wind_{q}_{h}m" for h in SURFACE_M for q in ("speed", "direction")),
    *(f"{v}_{p}hPa" for p in PRESSURE_HPA for v in ("wind_speed", "wind_direction", "geopotential_height")),
)
WEIGHT = len(VARIABLES) / 10
"""Open-Meteo's weighted calls per location: 2.3 (7 days count as 1, up to 14 do)."""
FORECAST_DAYS = 7
CHUNK_SIZE = 250
"""Locations per request: 250 x 2.3 = 575 calls, under the minute limit of 600."""
CACHE_SECONDS = 3 * 3600
"""A point's column is reused for this long: ICON-D2 runs every 3 h."""
STEP = 8
"""Region lattice: 0.2° (in 0.025° units), the points within 10 km of Switzerland (164)."""
FIRST_HOUR, LAST_HOUR = 6, 20


def calls_for(n_points: int) -> int:
    """Whole calls to enter in the ledger for `n_points` locations, rounded up."""
    return math.ceil(round(WEIGHT * n_points, 6))


Level = tuple[float, float, float]
"""(height above sea level, speed km/h, degrees the wind blows from)."""


def column(hourly: dict[str, list], index: int, terrain: float) -> list[Level]:
    """The model heights at hour `index`, low to high."""
    levels = []
    for h in SURFACE_M:
        speed, direction = hourly[f"wind_speed_{h}m"][index], hourly[f"wind_direction_{h}m"][index]
        if speed is not None and direction is not None:
            levels.append((terrain + h, speed, direction))
    for p in PRESSURE_HPA:
        z = hourly[f"geopotential_height_{p}hPa"][index]
        speed, direction = hourly[f"wind_speed_{p}hPa"][index], hourly[f"wind_direction_{p}hPa"][index]
        if None not in (z, speed, direction) and z > terrain + SURFACE_M[-1]:
            levels.append((z, speed, direction))
    return sorted(levels)


def nearest(levels: list[Level], z: float, base: float) -> list[float] | None:
    """[speed km/h, from degrees, model height] of the level nearest to `z` (above sea level),
    the higher one on a tie; the model height is given above `base` (0: above sea level, the
    terrain: above ground). None below the terrain or without levels."""
    if not levels or z < levels[0][0] - SURFACE_M[0]:
        return None
    level_z, speed, direction = min(levels, key=lambda level: (abs(level[0] - z), -level[0]))
    return [speed, round(direction), round(level_z - base)]


def day_indices(times: list[int], day: date) -> list[int]:
    """Indices of the Swiss local hours FIRST_HOUR-LAST_HOUR of `day`."""
    out = []
    for i, unix in enumerate(times):
        local = datetime.fromtimestamp(unix, SWISS)
        if local.date() == day and FIRST_HOUR <= local.hour <= LAST_HOUR:
            out.append(i)
    return out


def profile_hours(location: dict, day: date) -> list[dict[str, Any]]:
    hourly, terrain = location["hourly"], location["elevation"]
    hours = []
    for i in day_indices(hourly["time"], day):
        levels = column(hourly, i, terrain)
        hours.append(
            {
                "time": local_iso(hourly["time"][i]),
                "above_sea_level": [nearest(levels, z, 0) for z in ABOVE_SEA_M],
                "above_ground": [nearest(levels, terrain + h, terrain) for h in ABOVE_GROUND_M],
            }
        )
    return hours


def region_hours(location: dict, day: date) -> list[dict[str, Any]]:
    """`profile_hours` with the heights above sea level within NEAR_GROUND_M of the terrain set to
    "near ground" (below the terrain they stay None)."""
    terrain = location["elevation"]
    hours = profile_hours(location, day)
    for hour in hours:
        hour["above_sea_level"] = [
            "near ground" if v is not None and z < terrain + NEAR_GROUND_M else v
            for z, v in zip(ABOVE_SEA_M, hour["above_sea_level"], strict=True)
        ]
    return hours


def level_heights(location: dict, day: date) -> dict[str, int]:
    """Median height above sea level of each pressure level over the day's hours."""
    hourly = location["hourly"]
    indices = day_indices(hourly["time"], day)
    out = {}
    for p in PRESSURE_HPA:
        values = [z for i in indices if (z := hourly[f"geopotential_height_{p}hPa"][i]) is not None]
        if values:
            out[f"{p} hPa"] = round(statistics.median(values))
    return out


def check_locations(raw: Any, n_points: int) -> list[dict]:
    """The answer as a list of locations (one location comes as an object), or ValueError."""
    locations = [raw] if isinstance(raw, dict) else raw
    if not isinstance(locations, list) or len(locations) != n_points:
        raise ValueError(f"expected {n_points} locations")
    for i, location in enumerate(locations):
        hourly = location.get("hourly") if isinstance(location, dict) else None
        if not isinstance(hourly, dict):
            raise ValueError(f"location {i} has no hourly data")
        times = hourly.get("time")
        if not isinstance(times, list) or not all(isinstance(t, int) and not isinstance(t, bool) for t in times):
            raise ValueError(f"location {i}: hourly times are not unix seconds")
        for name in VARIABLES:
            values = hourly.get(name)
            if not isinstance(values, list) or len(values) != len(times):
                raise ValueError(f"location {i} lacks hourly {name}")
            if not all(value is None or _is_number(value) for value in values):
                raise ValueError(f"location {i} has a non-numeric {name}")
        if not _is_number(location.get("elevation")):
            raise ValueError(f"location {i} lacks its elevation")
    return locations


def forecast_form(points: list[tuple[float, float]], first_day: date) -> dict[str, str]:
    return {
        "latitude": ",".join(f"{lat:.4f}" for lat, _ in points),
        "longitude": ",".join(f"{lon:.4f}" for _, lon in points),
        "hourly": ",".join(VARIABLES),
        "models": MODEL,
        "wind_speed_unit": "kmh",
        "timeformat": "unixtime",
        "timezone": "GMT",
        "start_date": first_day.isoformat(),
        "end_date": (first_day + timedelta(days=FORECAST_DAYS - 1)).isoformat(),
    }


async def post_forecast(points: list[tuple[float, float]], first_day: date) -> Any:
    """One request, without retries: a retry could charge it twice."""
    async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        response = await client.post(FORECAST_URL, data=forecast_form(points, first_day))
        response.raise_for_status()
        return response.json()


async def fetch_d2_meta() -> dict | None:
    async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        return await fetch_meta(client, META_ID)


def region_points(south: float, west: float, north: float, east: float) -> list[tuple[float, float]]:
    """The 0.2° lattice points within 10 km of Switzerland inside the box, south to north."""
    keys = sorted(
        (lat_u, lon_u)
        for lat_u, lon_u in MASK
        if lat_u % STEP == 0 and lon_u % STEP == 0
        and south <= lat_u / UNITS_PER_DEGREE <= north and west <= lon_u / UNITS_PER_DEGREE <= east
    )
    return [(round(lat_u / UNITS_PER_DEGREE, 3), round(lon_u / UNITS_PER_DEGREE, 3)) for lat_u, lon_u in keys]


class AloftUnavailable(Exception):
    """The data can't be had now; the message says why, for the agent to pass on."""


@dataclass(frozen=True)
class Entry:
    location: dict
    fetched_at: float
    meta: dict | None
    """ICON-D2's meta.json when the column was fetched."""


Key = tuple[float, float]


def key_of(lat: float, lon: float) -> Key:
    return round(lat, 3), round(lon, 3)


class WindAloft:
    """Columns per point, cached for CACHE_SECONDS, fetched within the agent's call budget."""

    def __init__(
        self,
        ledger: CallLedger,
        *,
        send: Callable[[list[tuple[float, float]], date], Awaitable[Any]] = post_forecast,
        get_meta: Callable[[], Awaitable[dict | None]] = fetch_d2_meta,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.time,
        budget: int = AGENT_DAILY_CALLS,
    ) -> None:
        self.ledger = ledger
        self._send = send
        self._get_meta = get_meta
        self._sleep = sleep
        self.clock = clock
        self.budget = budget
        self._cache: dict[Key, Entry] = {}
        self._lock = asyncio.Lock()

    def check_day(self, day: date) -> None:
        today = datetime.fromtimestamp(self.clock(), SWISS).date()
        last = today + timedelta(days=FORECAST_DAYS - 2)  # the UTC window ends a day early in Swiss time
        if not today <= day <= last:
            raise ValueError(f"the date must lie between {today.isoformat()} and {last.isoformat()}")

    def cached(self, points: list[Key]) -> dict[Key, Entry]:
        now = self.clock()
        return {k: e for k in points if (e := self._cache.get(k)) and now - e.fetched_at < CACHE_SECONDS}

    async def columns(self, points: list[tuple[float, float]]) -> dict[Key, Entry]:
        """Fresh columns for all points, fetching the missing ones. Raises AloftUnavailable."""
        keys = [key_of(lat, lon) for lat, lon in points]
        async with self._lock:  # a second, overlapping request waits and then finds them cached
            missing = [k for k in keys if k not in self.cached(keys)]
            if missing:
                calls = sum(calls_for(len(missing[i : i + CHUNK_SIZE])) for i in range(0, len(missing), CHUNK_SIZE))
                free_at = agent_free_at(self.ledger, calls, self.budget)
                if free_at is not None:
                    raise AloftUnavailable(
                        f"This needs {calls} Open-Meteo calls; the agent's budget allows that again at {utc_iso(free_at)}."
                    )
                meta = await self._get_meta()
                first_day = utc_day(self.clock())
                for i in range(0, len(missing), CHUNK_SIZE):
                    chunk = missing[i : i + CHUNK_SIZE]
                    locations = await self._fetch(chunk, first_day)
                    fetched_at = self.clock()
                    for k, location in zip(chunk, locations, strict=True):
                        self._cache[k] = Entry(location, fetched_at, meta)
            now = self.clock()
            self._cache = {k: e for k, e in self._cache.items() if now - e.fetched_at < CACHE_SECONDS}
            return {k: self._cache[k] for k in keys}

    async def _fetch(self, chunk: list[Key], first_day: date) -> list[dict]:
        async with self.ledger.lock:
            await wait_for_minute(self.ledger, self._sleep)
            # As in wind.py: an error answer costs one call, and so (to be safe) does a request
            # that never left; without an answer the server may have charged it in full.
            calls = calls_for(len(chunk))
            try:
                raw = await self._send(chunk, first_day)
            except httpx2.HTTPError as error:
                if isinstance(error, (httpx2.HTTPStatusError, *NOT_SENT)):
                    calls = 1
                log.warning("Open-Meteo wind aloft failed: %s", error)
                raise AloftUnavailable("Open-Meteo didn't answer. Try again in a minute.") from None
            finally:
                self.ledger.add(calls, "agent")
        try:
            return check_locations(raw, len(chunk))
        except ValueError as error:
            log.warning("Open-Meteo wind aloft answer rejected: %s", error)
            raise AloftUnavailable("Open-Meteo sent an answer we can't read. Try again later.") from None

    async def profile(self, lat: float, lon: float, day: date) -> dict[str, Any]:
        check_point(lat, lon)
        self.check_day(day)
        entry = (await self.columns([(lat, lon)]))[key_of(lat, lon)]
        hours = profile_hours(entry.location, day)
        if not hours:
            raise AloftUnavailable(f"No wind data for {day.isoformat()} at this point.")
        return {
            "point": {"latitude": lat, "longitude": lon, "terrain_elevation_m": entry.location["elevation"]},
            "date": day.isoformat(),
            **header(entry),
            "hours": hours,
            "pressure_level_heights_m": level_heights(entry.location, day),
        }

    async def region(
        self, south: float, west: float, north: float, east: float, day: date, limit_kmh: float | None
    ) -> dict[str, Any]:
        self.check_day(day)
        points = region_points(south, west, north, east)
        if not points:
            raise ValueError("no grid point within 10 km of Switzerland lies in that box (the grid is 0.2°)")
        entries = await self.columns(points)
        return region_summary(entries, day, limit_kmh, (south, west, north, east))

    def layer(self, day: date, height_m: int, above: str) -> dict[str, Any]:
        """The cached region points at one height, for the map; never fetches."""
        index = (ABOVE_SEA_M if above == "sea" else ABOVE_GROUND_M).index(height_m)  # profile order
        field = "above_sea_level" if above == "sea" else "above_ground"
        points, times = [], None
        for (lat, lon), entry in self.cached(region_points(-90, -180, 90, 180)).items():
            hours = region_hours(entry.location, day)
            times = times or [h["time"] for h in hours]
            values = [v if isinstance(v, list) else None for v in (h[field][index] for h in hours)]
            points.append(
                {
                    "lat": lat,
                    "lon": lon,
                    "terrain_m": entry.location["elevation"],
                    "speed_kmh": [None if v is None else v[0] for v in values],
                    "from_deg": [None if v is None else v[1] for v in values],
                    "model_height_m": [None if v is None else v[2] for v in values],
                }
            )
        return {"date": day.isoformat(), "height_m": height_m, "above": above, "hours": times or [], "points": points}


def header(entry: Entry) -> dict[str, Any]:
    return {
        "hours_local": f"{FIRST_HOUR:02d}:00-{LAST_HOUR:02d}:00 Europe/Zurich",
        "fetched_at": utc_iso(entry.fetched_at),
        "icon_d2_run": run_label(entry.meta, entry.fetched_at),
        "source": "Open-Meteo.com (CC BY 4.0); DWD ICON (ICON-D2 for ~48 h, then ICON-EU and ICON global)",
        "heights": {"above_sea_level_m": list(ABOVE_SEA_M), "above_ground_m": list(ABOVE_GROUND_M)},
        "format": (
            "each value is [speed km/h, direction the wind blows from in degrees, model height in m "
            "the value comes from, in the same reference as the target], or null below the ground"
        ),
        "notes": [
            "Not interpolated: each height takes the nearest model height (the higher one on a tie). "
            "Between the 800 and 700 hPa levels (~2,000 to ~3,100 m) there is no model level, so a "
            "target there can lie several hundred metres from its value, and an inversion or shear "
            "in that layer goes unseen.",
            "Above ground means above the point's real terrain; the model's own terrain is smoother.",
        ],
    }


def region_summary(
    entries: dict[Key, Entry], day: date, limit_kmh: float | None, box: tuple[float, float, float, float]
) -> dict[str, Any]:
    """Per height: the strongest wind (where and when) and the median, over all points and hours,
    plus the points over the pilot's limit. The full field goes to the map, not the model."""
    profiles = {k: region_hours(e.location, day) for k, e in entries.items()}
    heights = [("above_sea_level", i, f"{h} m above sea level") for i, h in enumerate(ABOVE_SEA_M)]
    heights += [
        ("above_ground", ABOVE_GROUND_M.index(h), f"{h} m above ground") for h in REGION_ABOVE_GROUND_M
    ]
    summary = []
    for field, index, label in heights:
        values = [
            (v[0], v[1], hour["time"], k, v[2])
            for k, hours in profiles.items()
            for hour in hours
            if isinstance(v := hour[field][index], list)
        ]
        near_ground = {
            k for k, hours in profiles.items() for hour in hours if hour[field][index] == "near ground"
        }
        extra = {"points_near_ground": len(near_ground)} if near_ground else {}
        if not values:
            summary.append({"height": label, "points_with_data": 0, **extra})
            continue
        speed, direction, at, (lat, lon), model_height = max(values, key=lambda value: value[0])
        row: dict[str, Any] = {
            "height": label,
            "points_with_data": len({value[3] for value in values}),
            **extra,
            "median_kmh": round(statistics.median(value[0] for value in values), 1),
            "max": {
                "speed_kmh": speed,
                "from_deg": direction,
                "model_height_m": model_height,
                "time": at,
                "latitude": lat,
                "longitude": lon,
            },
        }
        if limit_kmh is not None:
            over = {value[3] for value in values if value[0] > limit_kmh}
            row["points_over_limit"] = len(over)
        summary.append(row)
    oldest = min(entries.values(), key=lambda e: e.fetched_at)
    south, west, north, east = box
    return {
        "region": {"south": south, "west": west, "north": north, "east": east},
        "grid": "0.2° lattice within 10 km of Switzerland",
        "points": len(entries),
        "date": day.isoformat(),
        **header(oldest),
        "limit_kmh": limit_kmh,
        "per_height": summary,
        "near_ground_note": (
            f"points_near_ground counts grid points where that height lies less than {NEAR_GROUND_M} m "
            "above the terrain; they are left out here, as this grid is too coarse so near the ground. "
            "Use get_wind_near_ground for them."
        ),
        "map_layer": f"/api/layers/wind-aloft?date={day.isoformat()}&height_m=<height>&above=sea|ground",
    }


def aloft_tools(store: WindAloft) -> list[Callable[..., Awaitable[dict[str, Any]]]]:
    """The agent tools, bound to `store`."""

    async def get_wind_profile(latitude: float, longitude: float, date: str) -> dict[str, Any]:
        """Wind at heights above sea level (1,000-4,000 m in 500 m steps) and above ground (10, 100,
        200, 500 and 1,000 m) at one point, hour by hour (06:00-20:00 Swiss time). Each height takes
        the nearest model height, which the answer names.

        Costs 3 of the agent's Open-Meteo calls unless cached; prefer it for single sites.

        Args:
            latitude: WGS84 latitude of the point, as given by the pilot or a tool. Never estimate coordinates.
            longitude: WGS84 longitude of the point.
            date: Swiss local date, YYYY-MM-DD, from today up to 5 days ahead.
        """
        try:
            return await store.profile(latitude, longitude, datetime.strptime(date, "%Y-%m-%d").date())
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}
        except AloftUnavailable as error:
            return {"error": str(error)}

    async def get_wind_aloft_region(
        south: float, west: float, north: float, east: float, date: str, limit_kmh: float | None = None
    ) -> dict[str, Any]:
        """Summary of the upper wind over a region on a 0.2° grid (~20 km), at 1,000-4,000 m above sea
        level and 500 and 1,000 m above ground: per height, the strongest wind with its place and
        hour, the median, and how many grid points exceed the pilot's limit. For 10-200 m above
        ground use get_wind_near_ground. All of Switzerland is south 45.8, west 5.9, north 47.8,
        east 10.5.

        Costs ~2.3 of the agent's Open-Meteo calls per grid point not cached (all of Switzerland:
        378 of the agent's 3,000 a day), so use the smallest box that answers the question.

        Args:
            south: Southern edge, WGS84 latitude.
            west: Western edge, WGS84 longitude.
            north: Northern edge, WGS84 latitude.
            east: Eastern edge, WGS84 longitude.
            date: Swiss local date, YYYY-MM-DD, from today up to 5 days ahead.
            limit_kmh: The pilot's personal wind limit in km/h, if known.
        """
        try:
            day = datetime.strptime(date, "%Y-%m-%d").date()
            if not all(math.isfinite(v) for v in (south, west, north, east)) or not (south < north and west < east):
                raise ValueError("the box needs finite edges with south < north and west < east")
            return await store.region(south, west, north, east, day, limit_kmh)
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}
        except AloftUnavailable as error:
            return {"error": str(error)}

    return [get_wind_profile, get_wind_aloft_region]
