"""Wind 10, 100 and 200 m above ground over a region, on a grid as fine as 0.025°.

Wind near the ground follows the terrain, so it needs a finer grid than the upper wind in
wind_aloft.py. The resolution adapts to the box: the finest of 0.025°, 0.05° and 0.1° whose
points (within 10 km of Switzerland) number at most MAX_POINTS; all of Switzerland is 646 points
at 0.1°. 0.025° (~2-3 km) is ICON-D2's own resolution (2.2 km), so finer would add nothing.

No interpolation (team decision, 2026-11-04): each height takes the nearest model height.
- 10 m: MeteoSwiss ICON-CH1/CH2 (`meteoswiss_icon_seamless`), the map's model. Points on the map's
  base grid (every 0.1° point here) are read from its cache at no cost; others are fetched.
- 100 m: DWD ICON's 120 m (80 and 120 m are equally near; the higher one errs towards caution).
- 200 m: DWD ICON's 180 m (`icon_seamless`, ICON-D2 for ~48 h, then ICON-EU and ICON global).

Cost: each request has at most 4 variables of one model, so 1 call per location. A point costs
1 (on the base grid) or 2; all of Switzerland 646. Spends from the agent's budget (`agent_free_at`).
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

from ..open_meteo_calls import AGENT_DAILY_CALLS, CHUNK_SIZE, CallLedger, agent_free_at, wait_for_minute
from ..wind import (
    FORECAST_URL,
    LAT_RANGE,
    LON_RANGE,
    MASK,
    NOT_SENT,
    SWISS,
    TIMEOUT,
    UNITS_PER_DEGREE,
    USER_AGENT,
    WindStore,
    WindUnavailable,
    _is_number,
    local_iso,
    utc_day,
    utc_iso,
)
from .wind_aloft import FIRST_HOUR, LAST_HOUR, day_indices

log = logging.getLogger(__name__)

HEIGHTS_M = (10, 100, 200)
"""Team choice (2026-11-04): the heights above ground on the fine grid."""
SOURCE_M = {10: 10, 100: 120, 200: 180}
"""The model height each height takes (nearest; the higher one on a tie)."""
CH_MODEL, CH_VARIABLES = "meteoswiss_icon_seamless", ("wind_speed_10m", "wind_direction_10m", "wind_gusts_10m")
DWD_MODEL = "icon_seamless"
DWD_VARIABLES = tuple(f"wind_{q}_{h}m" for h in (120, 180) for q in ("speed", "direction"))
STEPS = (1, 2, 4)
"""Lattice steps in 0.025° units, finest first: 0.025°, 0.05°, 0.1°."""
MAX_POINTS = 700
"""Points per request at most: all of Switzerland at 0.1° (646) fits, at 0.05° (~2,600) not."""
FORECAST_DAYS = 7
MAX_DAYS_AHEAD = 4
"""ICON-CH2 reaches 5 days, so the 10 m wind does up to 4 Swiss days ahead."""
CACHE_SECONDS = 3 * 3600


class TooLarge(ValueError):
    pass


class NearGroundUnavailable(Exception):
    """The data can't be had now; the message says why, for the agent to pass on."""


Key = tuple[int, int]
"""A point in 0.025° units."""


def in_switzerland(lat_u: int, lon_u: int) -> bool:
    """Whether the nearest 0.1° point lies within 10 km of Switzerland (the map's mask)."""
    return ((lat_u + 2) // 4 * 4, (lon_u + 2) // 4 * 4) in MASK


def region_keys(south: float, west: float, north: float, east: float) -> tuple[int, list[Key]]:
    """The step and the points of the finest lattice with at most MAX_POINTS points in the box."""
    for step in STEPS:
        lats = range(
            max(LAT_RANGE[0], math.ceil(south * UNITS_PER_DEGREE / step) * step),
            min(LAT_RANGE[1], math.floor(north * UNITS_PER_DEGREE)) + 1,
            step,
        )
        lons = range(
            max(LON_RANGE[0], math.ceil(west * UNITS_PER_DEGREE / step) * step),
            min(LON_RANGE[1], math.floor(east * UNITS_PER_DEGREE)) + 1,
            step,
        )
        keys = [(a, b) for a in lats for b in lons if in_switzerland(a, b)]
        if len(keys) <= MAX_POINTS:
            return step, keys
    raise TooLarge(f"the box holds more than {MAX_POINTS} points even at 0.1°")  # can't happen with the mask (646)


def coords(key: Key) -> tuple[float, float]:
    return round(key[0] / UNITS_PER_DEGREE, 3), round(key[1] / UNITS_PER_DEGREE, 3)


def check_locations(raw: Any, n_points: int, variables: tuple[str, ...]) -> list[dict]:
    locations = [raw] if isinstance(raw, dict) else raw
    if not isinstance(locations, list) or len(locations) != n_points:
        raise ValueError(f"expected {n_points} locations")
    for i, location in enumerate(locations):
        hourly = location.get("hourly") if isinstance(location, dict) else None
        times = hourly.get("time") if isinstance(hourly, dict) else None
        if not isinstance(times, list) or not all(isinstance(t, int) and not isinstance(t, bool) for t in times):
            raise ValueError(f"location {i}: no hourly unix times")
        for name in variables:
            values = hourly.get(name)
            if not isinstance(values, list) or len(values) != len(times):
                raise ValueError(f"location {i} lacks hourly {name}")
            if not all(value is None or _is_number(value) for value in values):
                raise ValueError(f"location {i} has a non-numeric {name}")
    return locations


async def post_forecast(model: str, variables: tuple[str, ...], points: list[Key], first_day: date) -> Any:
    """One request, without retries: a retry could charge it twice."""
    form = {
        "latitude": ",".join(f"{coords(k)[0]:.3f}" for k in points),
        "longitude": ",".join(f"{coords(k)[1]:.3f}" for k in points),
        "hourly": ",".join(variables),
        "models": model,
        "wind_speed_unit": "kmh",
        "timeformat": "unixtime",
        "timezone": "GMT",
        "start_date": first_day.isoformat(),
        "end_date": (first_day + timedelta(days=FORECAST_DAYS - 1)).isoformat(),
        "cell_selection": "nearest",
    }
    async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        response = await client.post(FORECAST_URL, data=form)
        response.raise_for_status()
        return response.json()


@dataclass(frozen=True)
class Entry:
    dwd: dict
    """icon_seamless at 120 and 180 m."""
    ch: dict | None
    """meteoswiss_icon_seamless at 10 m: the map's base grid location or our own fetch."""
    fetched_at: float


def point_hours(entry: Entry, day: date) -> list[dict[str, Any]]:
    """Per Swiss hour of `day`: {"time", "values": [[speed, from_deg] or None per HEIGHTS_M], "gust_10m"}."""
    dwd = entry.dwd["hourly"]
    ch_index = {} if entry.ch is None else {t: i for i, t in enumerate(entry.ch["hourly"]["time"])}
    hours = []
    for i in day_indices(dwd["time"], day):
        unix = dwd["time"][i]
        values: list[list[float] | None] = []
        gust = None
        for height in HEIGHTS_M:
            source = SOURCE_M[height]
            if height == 10:
                j = ch_index.get(unix)
                ch = entry.ch["hourly"] if entry.ch is not None else None
                speed = None if j is None or ch is None else ch["wind_speed_10m"][j]
                direction = None if speed is None else ch["wind_direction_10m"][j]
                gust = None if speed is None else ch["wind_gusts_10m"][j]
            else:
                speed, direction = dwd[f"wind_speed_{source}m"][i], dwd[f"wind_direction_{source}m"][i]
            values.append(None if speed is None or direction is None else [speed, round(direction)])
        hours.append({"time": local_iso(unix), "values": values, "gust_10m": gust})
    return hours


class WindNearGround:
    """Fine-grid columns per point, cached for CACHE_SECONDS, within the agent's call budget."""

    def __init__(
        self,
        ledger: CallLedger,
        base: WindStore | None = None,
        *,
        send: Callable[[str, tuple[str, ...], list[Key], date], Awaitable[Any]] = post_forecast,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.time,
        budget: int = AGENT_DAILY_CALLS,
    ) -> None:
        self.ledger = ledger
        self._base = base
        self._send = send
        self._sleep = sleep
        self.clock = clock
        self.budget = budget
        self._cache: dict[Key, Entry] = {}
        self._lock = asyncio.Lock()

    def check_day(self, day: date) -> None:
        today = datetime.fromtimestamp(self.clock(), SWISS).date()
        last = today + timedelta(days=MAX_DAYS_AHEAD)
        if not today <= day <= last:
            raise ValueError(f"the date must lie between {today.isoformat()} and {last.isoformat()}")

    def cached(self, keys: list[Key]) -> dict[Key, Entry]:
        now = self.clock()
        return {k: e for k in keys if (e := self._cache.get(k)) and now - e.fetched_at < CACHE_SECONDS}

    async def _base_locations(self) -> dict[Key, dict]:
        """The map's base grid locations by key, or nothing if it has no data."""
        if self._base is None:
            return {}
        try:
            snapshot, _ = await self._base.current()
        except WindUnavailable:
            return {}
        return dict(zip((p.units for p in self._base.points), snapshot.raw, strict=True))

    async def entries(self, keys: list[Key]) -> dict[Key, Entry]:
        async with self._lock:
            missing = [k for k in keys if k not in self.cached(keys)]
            if missing:
                base = await self._base_locations()
                ch_missing = [k for k in missing if k not in base]
                calls = len(missing) + len(ch_missing)
                free_at = agent_free_at(self.ledger, calls, self.budget)
                if free_at is not None:
                    raise NearGroundUnavailable(
                        f"This needs {calls} Open-Meteo calls; the agent's budget allows that again at {utc_iso(free_at)}."
                    )
                first_day = utc_day(self.clock())
                dwd = await self._fetch(DWD_MODEL, DWD_VARIABLES, missing, first_day)
                ch = dict(base)
                ch.update(await self._fetch(CH_MODEL, CH_VARIABLES, ch_missing, first_day))
                fetched_at = self.clock()
                for k in missing:
                    self._cache[k] = Entry(dwd[k], ch.get(k), fetched_at)
            now = self.clock()
            self._cache = {k: e for k, e in self._cache.items() if now - e.fetched_at < CACHE_SECONDS}
            return {k: self._cache[k] for k in keys}

    async def _fetch(self, model: str, variables: tuple[str, ...], keys: list[Key], first_day: date) -> dict[Key, dict]:
        out: dict[Key, dict] = {}
        for start in range(0, len(keys), CHUNK_SIZE):
            chunk = keys[start : start + CHUNK_SIZE]
            async with self.ledger.lock:
                await wait_for_minute(self.ledger, self._sleep)
                # As in wind.py: an error answer costs one call, and so (to be safe) does a request
                # that never left; without an answer the server may have charged it in full.
                calls = len(chunk)
                try:
                    raw = await self._send(model, variables, chunk, first_day)
                except httpx2.HTTPError as error:
                    if isinstance(error, (httpx2.HTTPStatusError, *NOT_SENT)):
                        calls = 1
                    log.warning("Open-Meteo near-ground %s failed: %s", model, error)
                    raise NearGroundUnavailable("Open-Meteo didn't answer. Try again in a minute.") from None
                finally:
                    self.ledger.add(calls, "agent")
            try:
                locations = check_locations(raw, len(chunk), variables)
            except ValueError as error:
                log.warning("Open-Meteo near-ground answer rejected: %s", error)
                raise NearGroundUnavailable("Open-Meteo sent an answer we can't read. Try again later.") from None
            out.update(zip(chunk, locations, strict=True))
        return out

    async def region(
        self, south: float, west: float, north: float, east: float, day: date, limit_kmh: float | None
    ) -> dict[str, Any]:
        self.check_day(day)
        step, keys = region_keys(south, west, north, east)
        if not keys:
            raise ValueError("no grid point within 10 km of Switzerland lies in that box")
        entries = await self.entries(keys)
        return summary(entries, day, limit_kmh, step, (south, west, north, east))

    def layer(self, day: date, height_m: int) -> dict[str, Any]:
        """The cached points at one height, for the map; never fetches."""
        index = HEIGHTS_M.index(height_m)
        points, times = [], None
        for key, entry in self._cache.items():
            if key not in self.cached([key]):
                continue
            hours = point_hours(entry, day)
            times = times or [h["time"] for h in hours]
            values = [h["values"][index] for h in hours]
            lat, lon = coords(key)
            points.append(
                {
                    "lat": lat,
                    "lon": lon,
                    "speed_kmh": [None if v is None else v[0] for v in values],
                    "from_deg": [None if v is None else v[1] for v in values],
                }
            )
        return {
            "date": day.isoformat(),
            "height_m": height_m,
            "above": "ground",
            "model_height_m": SOURCE_M[height_m],
            "hours": times or [],
            "points": points,
        }


def summary(
    entries: dict[Key, Entry], day: date, limit_kmh: float | None, step: int, box: tuple[float, float, float, float]
) -> dict[str, Any]:
    hours_by_key = {k: point_hours(e, day) for k, e in entries.items()}
    rows = []
    for index, height in enumerate(HEIGHTS_M):
        values = [
            (v[0], v[1], hour["time"], k)
            for k, hours in hours_by_key.items()
            for hour in hours
            if (v := hour["values"][index]) is not None
        ]
        row: dict[str, Any] = {"height": f"{height} m above ground", "model_height_m": SOURCE_M[height]}
        if not values:
            rows.append({**row, "points_with_data": 0})
            continue
        speed, direction, at, key = max(values, key=lambda value: value[0])
        lat, lon = coords(key)
        row |= {
            "points_with_data": len({value[3] for value in values}),
            "median_kmh": round(statistics.median(value[0] for value in values), 1),
            "max": {"speed_kmh": speed, "from_deg": direction, "time": at, "latitude": lat, "longitude": lon},
        }
        if limit_kmh is not None:
            row["points_over_limit"] = len({value[3] for value in values if value[0] > limit_kmh})
        rows.append(row)
    gusts = [
        (hour["gust_10m"], hour["time"], k)
        for k, hours in hours_by_key.items()
        for hour in hours
        if hour["gust_10m"] is not None
    ]
    max_gust = None
    if gusts:
        gust, at, key = max(gusts, key=lambda g: g[0])
        lat, lon = coords(key)
        max_gust = {"gust_kmh": gust, "time": at, "latitude": lat, "longitude": lon}
    south, west, north, east = box
    return {
        "region": {"south": south, "west": west, "north": north, "east": east},
        "grid_deg": step / UNITS_PER_DEGREE,
        "points": len(entries),
        "date": day.isoformat(),
        "hours_local": f"{FIRST_HOUR:02d}:00-{LAST_HOUR:02d}:00 Europe/Zurich",
        "fetched_at": utc_iso(min(e.fetched_at for e in entries.values())),
        "source": (
            "Open-Meteo.com (CC BY 4.0); 10 m: MeteoSwiss ICON-CH1/CH2; 100 and 200 m: DWD ICON "
            "(ICON-D2 for ~48 h, then ICON-EU and ICON global)"
        ),
        "limit_kmh": limit_kmh,
        "per_height": rows,
        "max_gust_10m": max_gust,
        "notes": [
            "Not interpolated: 100 m takes the model's 120 m wind and 200 m its 180 m wind.",
            "Model wind over smoothed terrain on a ~2 km grid: valley wind, lee and slope effects can differ.",
        ],
        "map_layer": f"/api/layers/wind-aloft?date={day.isoformat()}&height_m=<10|100|200>&above=ground",
    }


def near_ground_tool(store: WindNearGround) -> Callable[..., Awaitable[dict[str, Any]]]:
    """The agent tool, bound to `store`."""

    async def get_wind_near_ground(
        south: float, west: float, north: float, east: float, date: str, limit_kmh: float | None = None
    ) -> dict[str, Any]:
        """Summary of the wind 10, 100 and 200 m above ground over a region, hour by hour from
        06:00 to 20:00 Swiss time, on the finest grid that fits: 0.025° (~2.5 km) for a valley,
        0.05° for a larger area, 0.1° for all of Switzerland (south 45.8, west 5.9, north 47.8,
        east 10.5). Per height: the strongest wind with its place and hour, the median, and how
        many grid points exceed the pilot's limit; plus the strongest 10 m gust.

        Costs up to 2 of the agent's Open-Meteo calls per grid point not cached (all of
        Switzerland: 646 of 3,000 a day), so use the smallest box that answers the question. For
        a single site, use a box of about 0.05° around it.

        Args:
            south: Southern edge, WGS84 latitude.
            west: Western edge, WGS84 longitude.
            north: Northern edge, WGS84 latitude.
            east: Eastern edge, WGS84 longitude.
            date: Swiss local date, YYYY-MM-DD, from today up to 4 days ahead.
            limit_kmh: The pilot's personal wind limit in km/h, if known.
        """
        try:
            day = datetime.strptime(date, "%Y-%m-%d").date()
            if not all(math.isfinite(v) for v in (south, west, north, east)) or not (south < north and west < east):
                raise ValueError("the box needs finite edges with south < north and west < east")
            return await store.region(south, west, north, east, day, limit_kmh)
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}
        except NearGroundUnavailable as error:
            return {"error": str(error)}

    return get_wind_near_ground
