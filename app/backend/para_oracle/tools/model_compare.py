"""Multi-model wind comparison at one point: how far the weather models disagree, hour by hour.

Disagreement is a reliability signal. When the high-resolution models tell the same story, the
forecast is more trustworthy; when they don't, the pilot should check again closer to the day.
The chat agent calls this as a tool (`compare_wind_models`).

One Open-Meteo request asks for 3 variables from 5 models at one location. Open-Meteo weighs a
request as max(1, variables x models / 10) per location for up to 14 days (open-meteo/open-meteo,
Sources/App/Helper/Writer/ForecastApiResult.swift, `calculateQueryWeight`, checked 2026-11-04):
1.5 calls, entered in the ledger as 2. It spends from the agent's own budget (AGENT_DAILY_CALLS).
"""

import asyncio
import logging
import math
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

import httpx2

from ..open_meteo_calls import AGENT_DAILY_CALLS, CallLedger, agent_free_at, wait_for_minute
from ..wind import (
    FORECAST_URL,
    LAT_RANGE,
    LON_RANGE,
    NOT_SENT,
    SWISS,
    TIMEOUT,
    UNITS_PER_DEGREE,
    USER_AGENT,
    _is_number,
    _request_json,
    _usable_at,
    check_meta,
    local_iso,
    utc_iso,
)

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Model:
    api_id: str
    """Open-Meteo's `models=` value; also the suffix of the hourly keys in the answer."""
    meta_id: str
    """Folder of the model's meta.json under https://api.open-meteo.com/data/."""
    name: str
    grid_km: float
    in_spread: bool
    """Counted in the agreement. ECMWF's 25 km terrain is smoothed so much that it often differs
    from the fine models in the mountains for that reason alone; it is shown as a reference."""


MODELS = (
    Model("meteoswiss_icon_ch1", "meteoswiss_icon_ch1", "ICON-CH1 (MeteoSwiss)", 1.0, True),
    Model("meteoswiss_icon_ch2", "meteoswiss_icon_ch2", "ICON-CH2 (MeteoSwiss)", 2.1, True),
    Model("icon_d2", "dwd_icon_d2", "ICON-D2 (DWD)", 2.2, True),
    Model("meteofrance_arome_france_hd", "meteofrance_arome_france_hd", "AROME HD (Météo-France)", 1.5, True),
    Model("ecmwf_ifs025", "ecmwf_ifs025", "ECMWF IFS (reference)", 25.0, False),
)
VARIABLES = ("wind_speed_10m", "wind_gusts_10m", "wind_direction_10m")
CALLS_PER_COMPARISON = 2
"""1.5 weighted calls (see the module docstring), rounded up: the ledger counts whole calls."""
CACHE_SECONDS = 1800
"""A comparison is reused for the same point and day for this long. New runs come every 3-6 h."""
MAX_DAYS_AHEAD = 4
"""ICON-CH2 reaches 5 days; ICON-CH1 only ~33 h, ICON-D2 and AROME ~48 h."""
FIRST_HOUR, LAST_HOUR = 6, 20
"""Swiss local hours compared, as on the map's time bar."""

# Team heuristics, not flying limits; have an experienced pilot review them.
CALM_KMH = 5.0
"""Below this speed a model's wind direction says little and is left out of the direction width."""
MIN_MODELS = 3
"""Fewer models with data at an hour (beyond ICON-CH1's horizon, say): no agreement rating."""
THRESHOLDS = {
    # (good up to, fair up to); above: poor.
    "speed_range_kmh": (10.0, 20.0),
    "gust_range_kmh": (15.0, 30.0),
    "direction_width_deg": (45.0, 90.0),
}
RATINGS = ("good", "fair", "poor")


class ComparisonUnavailable(Exception):
    """The comparison can't be made now; the message says why, for the agent to pass on."""


def direction_width(directions: list[float]) -> float:
    """Width in degrees of the smallest arc holding all directions, across the 360°/0° wrap:
    350° and 10° are 20° apart, not 340°."""
    if len(directions) < 2:
        return 0.0
    ordered = sorted(d % 360 for d in directions)
    gaps = [b - a for a, b in zip(ordered, ordered[1:])] + [ordered[0] + 360 - ordered[-1]]
    return round(360 - max(gaps), 1)


def rate(value: float, limits: tuple[float, float]) -> str:
    good, fair = limits
    return "good" if value <= good else "fair" if value <= fair else "poor"


def compare_hour(values: dict[str, tuple[float, float | None, float | None]]) -> dict[str, Any]:
    """Spread and agreement among the spread models at one hour. `values` maps a model name to
    (speed, gust, direction), all from that model."""
    if len(values) < MIN_MODELS:
        return {"agreement": "too few models"}
    speeds = [speed for speed, _, _ in values.values()]
    gusts = [gust for _, gust, _ in values.values() if gust is not None]
    directions = [d for speed, _, d in values.values() if d is not None and speed >= CALM_KMH]
    spread = {"speed_range_kmh": round(max(speeds) - min(speeds), 1)}
    if len(gusts) >= MIN_MODELS:
        spread["gust_range_kmh"] = round(max(gusts) - min(gusts), 1)
    if len(directions) >= 2:
        spread["direction_width_deg"] = direction_width(directions)
    worst = max(RATINGS.index(rate(value, THRESHOLDS[key])) for key, value in spread.items())
    return {**spread, "agreement": RATINGS[worst]}


def check_answer(raw: Any) -> dict[str, list]:
    """The hourly arrays of a multi-model answer, or ValueError if its shape is wrong."""
    if not isinstance(raw, dict) or not isinstance(raw.get("hourly"), dict):
        raise ValueError("expected an object with hourly data")
    hourly = raw["hourly"]
    times = hourly.get("time")
    if not isinstance(times, list) or not all(isinstance(t, int) and not isinstance(t, bool) for t in times):
        raise ValueError("hourly times are not unix seconds")
    for model in MODELS:
        for variable in VARIABLES:
            values = hourly.get(f"{variable}_{model.api_id}")
            if not isinstance(values, list) or len(values) != len(times):
                raise ValueError(f"no hourly {variable} for {model.api_id}")
            if not all(value is None or _is_number(value) for value in values):
                raise ValueError(f"non-numeric {variable} for {model.api_id}")
    return hourly


def build_comparison(
    raw: dict, lat: float, lon: float, day: date, metas: dict[str, dict | None], fetched_at: float
) -> dict[str, Any]:
    hourly = check_answer(raw)
    hours = []
    for index, unix in enumerate(hourly["time"]):
        local = datetime.fromtimestamp(unix, SWISS)
        if local.date() != day or not FIRST_HOUR <= local.hour <= LAST_HOUR:
            continue
        wind: dict[str, dict[str, float | None]] = {}
        spread_values: dict[str, tuple[float, float | None, float | None]] = {}
        for model in MODELS:
            speed, gust, direction = (hourly[f"{v}_{model.api_id}"][index] for v in VARIABLES)
            if speed is None:
                continue
            wind[model.name] = {"speed_kmh": speed, "gust_kmh": gust, "from_deg": direction}
            if model.in_spread:
                spread_values[model.name] = (speed, gust, direction)
        hours.append({"time": local_iso(unix), "wind": wind, **compare_hour(spread_values)})
    if not any(hour["wind"] for hour in hours):
        raise ComparisonUnavailable(f"No model has wind for {day.isoformat()} at this point.")
    summary = {rating: sum(hour["agreement"] == rating for hour in hours) for rating in (*RATINGS, "too few models")}
    return {
        "point": {"latitude": lat, "longitude": lon, "terrain_elevation_m": raw.get("elevation")},
        "date": day.isoformat(),
        "hours_local": f"{FIRST_HOUR:02d}:00-{LAST_HOUR:02d}:00 Europe/Zurich",
        "fetched_at": utc_iso(fetched_at),
        "source": "Open-Meteo.com (CC BY 4.0); models by MeteoSwiss, DWD, Météo-France and ECMWF",
        "models": [
            {
                "name": model.name,
                "grid_km": model.grid_km,
                "in_agreement": model.in_spread,
                # Only a run that had settled before the fetch surely is the one in the answer.
                "run": run_label(metas.get(model.meta_id), fetched_at),
            }
            for model in MODELS
        ],
        "hours": hours,
        "agreement_hours": summary,
        "thresholds": {
            "values": {key: {"good_up_to": good, "fair_up_to": fair} for key, (good, fair) in THRESHOLDS.items()},
            "note": (
                "Team heuristics, not reviewed by a pilot. Agreement uses the models with "
                "in_agreement true and needs at least 3 of them; direction width leaves out "
                f"models below {CALM_KMH:g} km/h. The worst of the three spreads decides."
            ),
        },
        "notes": [
            "10 m wind over each model's own smoothed terrain, not at launch height on the real slope.",
            "Agreement says how sure the models are, not whether it is flyable. Models can agree and all be wrong.",
            "Hours without a model's value lie beyond that model's horizon.",
        ],
    }


def run_label(meta: dict | None, fetched_at: float) -> str | None:
    if meta is None or fetched_at < _usable_at(meta):
        return None
    return utc_iso(meta["last_run_initialisation_time"])


def check_point(lat: float, lon: float) -> None:
    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise ValueError("latitude and longitude must be numbers")
    lat_ok = LAT_RANGE[0] <= lat * UNITS_PER_DEGREE <= LAT_RANGE[1]
    lon_ok = LON_RANGE[0] <= lon * UNITS_PER_DEGREE <= LON_RANGE[1]
    if not (lat_ok and lon_ok):
        south, north = (u / UNITS_PER_DEGREE for u in LAT_RANGE)
        west, east = (u / UNITS_PER_DEGREE for u in LON_RANGE)
        raise ValueError(f"the point must lie in lat {south}-{north}, lon {west}-{east} (Switzerland and around)")


def forecast_params(lat: float, lon: float, day: date) -> dict[str, str]:
    # Swiss 06:00-20:00 is 04:00-19:00 UTC at most, so one UTC day covers it.
    return {
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "hourly": ",".join(VARIABLES),
        "models": ",".join(model.api_id for model in MODELS),
        "wind_speed_unit": "kmh",
        "timeformat": "unixtime",
        "timezone": "GMT",
        "start_date": day.isoformat(),
        "end_date": day.isoformat(),
        "cell_selection": "land",
    }


async def get_forecast(lat: float, lon: float, day: date) -> Any:
    """One forecast request, without retries: a retry could charge it twice."""
    async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        response = await client.get(FORECAST_URL, params=forecast_params(lat, lon, day))
        response.raise_for_status()
        return response.json()


async def fetch_meta(client: httpx2.AsyncClient, meta_id: str) -> dict | None:
    url = f"https://api.open-meteo.com/data/{meta_id}/static/meta.json"
    try:
        return check_meta(await _request_json(client, "GET", url))
    except (httpx2.HTTPError, ValueError) as error:
        log.warning("Open-Meteo %s meta.json failed: %s", meta_id, error)
        return None


async def fetch_metas() -> dict[str, dict | None]:
    """The run descriptions of all models (free, not counted); a model whose file fails is None."""
    ids = [model.meta_id for model in MODELS]
    async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        results = await asyncio.gather(*(fetch_meta(client, meta_id) for meta_id in ids))
    return dict(zip(ids, results, strict=True))


class ModelComparison:
    """Comparisons per point and day, cached for CACHE_SECONDS, within the agent's call budget."""

    def __init__(
        self,
        ledger: CallLedger,
        *,
        send: Callable[[float, float, date], Awaitable[Any]] = get_forecast,
        get_metas: Callable[[], Awaitable[dict[str, dict | None]]] = fetch_metas,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.time,
        budget: int = AGENT_DAILY_CALLS,
    ) -> None:
        self.ledger = ledger
        self._send = send
        self._get_metas = get_metas
        self._sleep = sleep
        self.clock = clock
        self.budget = budget
        self._cache: dict[tuple[float, float, date], dict[str, Any]] = {}
        self._fetched: dict[tuple[float, float, date], float] = {}

    async def compare(self, lat: float, lon: float, day: date) -> dict[str, Any]:
        """Raises ValueError for a point or day we can't compare, ComparisonUnavailable otherwise."""
        check_point(lat, lon)
        today = datetime.fromtimestamp(self.clock(), SWISS).date()
        if not today <= day <= today + timedelta(days=MAX_DAYS_AHEAD):
            raise ValueError(f"the date must lie between {today.isoformat()} and {(today + timedelta(days=MAX_DAYS_AHEAD)).isoformat()}")
        key = (round(lat, 3), round(lon, 3), day)
        now = self.clock()
        if key in self._cache and now - self._fetched[key] < CACHE_SECONDS:
            return self._cache[key]
        free_at = agent_free_at(self.ledger, CALLS_PER_COMPARISON, self.budget)
        if free_at is not None:
            raise ComparisonUnavailable(f"The agent's Open-Meteo budget is spent until {utc_iso(free_at)}.")
        metas = await self._get_metas()
        raw = await self._fetch(lat, lon, day)
        fetched_at = self.clock()
        try:
            result = build_comparison(raw, lat, lon, day, metas, fetched_at)
        except ValueError as error:
            log.warning("Open-Meteo multi-model answer rejected: %s", error)
            raise ComparisonUnavailable("Open-Meteo sent an answer we can't read. Try again later.") from None
        self._cache = {k: v for k, v in self._cache.items() if fetched_at - self._fetched[k] < CACHE_SECONDS}
        self._fetched = {k: self._fetched[k] for k in self._cache}
        self._cache[key], self._fetched[key] = result, fetched_at
        return result

    async def _fetch(self, lat: float, lon: float, day: date) -> Any:
        async with self.ledger.lock:
            await wait_for_minute(self.ledger, self._sleep)
            # As in wind.py: an error answer costs one call, and so (to be safe) does a request
            # that never left; without an answer the server may have charged it in full.
            calls = CALLS_PER_COMPARISON
            try:
                return await self._send(lat, lon, day)
            except httpx2.HTTPError as error:
                if isinstance(error, (httpx2.HTTPStatusError, *NOT_SENT)):
                    calls = 1
                log.warning("Open-Meteo multi-model forecast failed: %s", error)
                raise ComparisonUnavailable("Open-Meteo didn't answer. Try again in a minute.") from None
            finally:
                self.ledger.add(calls, "agent")


def comparison_tool(store: ModelComparison) -> Callable[..., Awaitable[dict[str, Any]]]:
    """The agent tool, bound to `store`."""

    async def compare_wind_models(latitude: float, longitude: float, date: str) -> dict[str, Any]:
        """Compare the 10 m wind forecasts of several weather models at one point, hour by hour
        (06:00-20:00 Swiss time), to judge how reliable the forecast is.

        Returns each model's speed, gusts (km/h) and direction (degrees the wind blows from) per
        hour, the spread between the high-resolution models and an agreement rating (good, fair,
        poor) per hour, plus the model runs, the source and the fetch time to cite.

        Args:
            latitude: WGS84 latitude of the point, e.g. a launch site's coordinates as given
                by the pilot or a tool. Never estimate coordinates.
            longitude: WGS84 longitude of the point.
            date: Swiss local date, YYYY-MM-DD, from today up to 4 days ahead.
        """
        try:
            day = datetime.strptime(date, "%Y-%m-%d").date()
            return await store.compare(latitude, longitude, day)
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}
        except ComparisonUnavailable as error:
            return {"error": str(error)}

    return compare_wind_models
