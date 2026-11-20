"""Launch sites whose wind fits on a day: on the launch's sectors, below the wind and gust limits.

For every SHV/FSVL launch with coordinates and readable wind sectors (launch_sites.py), the 10 m
wind and gusts of MeteoSwiss ICON-CH1/CH2 (`meteoswiss_icon_seamless`) at the launch's own
coordinates, hour by hour. An hour fits when the wind blows from one of the launch's sectors, the
mean wind is below `max_wind_kmh` and the gusts are below `max_gust_kmh`; a launch is proposed
when at least one hour in the pilot's time window fits. Only full hours between the launch's
sunrise and sunset count (sun.py). An hour with rain or a thunderstorm risk in MeteoSwiss's local
forecast doesn't fit either (rain.py; no Open-Meteo calls), nor does an hour whose cloud base
(ICON-CH CEILING, the lowest layer covering more than half the sky) is less than
CLOUD_CLEARANCE_M above the launch. The checks run here, not in the LLM.

The 10 m wind alone misses what the pilot meets right after launch (2026-11-20). For the launches
with an hour that passes the checks above:
- Wind above the launch: an hour fails when the wind ABOVE_LAUNCH_M above the launch reaches
  `max_wind_kmh`. DWD ICON's column (wind_aloft.py: 80-180 m above the model terrain and pressure
  levels, the nearest model height, not interpolated), shared with `get_wind_profile`'s cache.
- Lee: a warning, never a reason an hour fails, when the wind LEE_ABOVE_LAUNCH_M above the launch
  blows over the ridge from behind (`from_behind`).
- The nearest landing: an hour fails when the 10 m wind or gusts at the launch's nearest landing
  with coordinates (`closest_landing`) reach the limits in that hour or the next, when the pilot
  lands. Same model as the launch.
A failure of either fetch leaves the result intact and says what was not checked, as for rain.

The default limits (30 km/h wind, 35 km/h gusts) and the hours (09:00-18:00) are team heuristics
(2026-11-05) that no experienced pilot has reviewed yet; the pilot can change them.

Cost: 5 variables of one model (wind, and the cloud base and low cloud cover), 1 call per launch, so about 185 for all of Switzerland, cached for
CACHE_SECONDS; for the launches with a passing hour, 1 more per nearest landing not cached and ~2.3
per wind column above the launch (cached 3 h). Spends from the agent's budget (`agent_free_at`).

Every search draws its launches on the chat's map: the tool result carries an AG-UI CUSTOM event
(MAP_EVENT) with the launches and their coordinates from the data, not from the LLM, which the
frontend's map listens for. `show_launch_sites_on_map` redraws a result, or only some of its launches.

Each SHV/FSVL launch carries the landings on its poster (`landings`), nearest first, with the
straight-line distance and height difference computed here. Only the nearest one's wind is checked.
"""

import asyncio
import logging
import math
import time
import unicodedata
import uuid
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

import httpx2
from ag_ui.core import CustomEvent, EventType
from pydantic_ai import ToolReturn

from ..airspace import AirspaceStore, AirspaceUnavailable
from ..geocode import GeocodeUnavailable, Place, distance_km, find_place
from ..launch_sites import KINDS, Landing, LaunchSite, in_sector
from ..regions import resolve_region
from ..sun import sun_times
from ..foehn import FoehnStore, FoehnUnavailable, exposed_to
from ..rain import RAIN_MM, RAIN_PROBABILITY_PCT, RainForecast, RainPoint, RainStore, RainUnavailable, is_rainy
from ..open_meteo_calls import AGENT_DAILY_CALLS, CHUNK_SIZE, CallLedger, agent_free_at, wait_for_minute
from ..clouds import NO_CEILING_M
from ..wind import FIRST_HOUR, FORECAST_URL, LAST_HOUR, NOT_SENT, SWISS, TIMEOUT, USER_AGENT, utc_day, utc_iso
from .model_compare import run_label
from .wind_aloft import AloftUnavailable, WindAloft, column, key_of, nearest
from .wind_near_ground import CACHE_SECONDS, FORECAST_DAYS, MAX_DAYS_AHEAD, check_locations

log = logging.getLogger(__name__)

MODEL = "meteoswiss_icon_seamless"
VARIABLES = ("wind_speed_10m", "wind_direction_10m", "wind_gusts_10m")
CLOUD_VARIABLES = ("cloud_base", "cloud_cover_low")
"""Requested with the wind, but not required in the answer: without them the clouds are not checked
and the wind still is. `cloud_base` is ICON-CH's CEILING in m above sea level (see clouds.py)."""
MAX_WIND_KMH = 30.0
MAX_GUST_KMH = 35.0
FROM_HOUR, TO_HOUR = 9, 18
"""Team heuristics (2026-11-05), not reviewed by an experienced pilot: the defaults the pilot can change."""
CLOUD_CLEARANCE_M = 200
"""An hour fails when the cloud base is less than this above the launch: launching into or just under
the cloud. Team heuristic (2026-11-11), not reviewed by an experienced pilot."""
ABOVE_LAUNCH_M = (100, 200, 500)
"""An hour fails when the wind this far above the launch reaches `max_wind_kmh`: the pilot gets blown
back or into the lee right after launch, though the 10 m wind fits. Team heuristic (2026-11-20), not
reviewed by an experienced pilot."""
LEE_ABOVE_LAUNCH_M = (500, 1000)
LEE_MIN_KMH = 15.0
LEE_MARGIN_DEG = 90.0
"""A lee warning when the wind this far above the launch blows at LEE_MIN_KMH or more from more than
LEE_MARGIN_DEG outside the launch's sectors: over the ridge from behind, while the 10 m wind (often a
thermal or valley breeze) can still blow up the slope. Never a reason an hour fails. Team heuristics
(2026-11-20), not reviewed by an experienced pilot."""
REASONS = (
    "wind_direction",
    "wind_speed",
    "gusts",
    "wind_aloft",
    "landing_wind",
    "rain",
    "thunderstorm",
    "cloud_base",
    "no_local_forecast",
    "no_aloft_data",
    "no_landing_data",
    "no_data",
    "dark",
)
"""Why an hour fails, as counted in `hours_failing` and listed on the map."""
RADIUS_KM = 25.0
"""Default radius around a place (`near`), in km straight-line: team assumption (2026-11-05)."""
MAX_RADIUS_KM = 200.0
MAP_EVENT = "launch_sites"
"""The AG-UI CUSTOM event name the frontend's map listens for (app/frontend, launch-sites.ts)."""
FOCUS_EVENT = "launch_site_focus"
"""Opens one launch's card on the map: the one the pilot asks about. Never changes the plan."""
KEEP_RESULTS = 20
AIRSPACE_DETAIL = 10
"""The agent gets every airspace warning for the best proposed launches; for the others the danger
warnings and counts (the map has all). Keeps a Switzerland-wide result from doubling in size."""
"""Finder results kept for `show_launch_sites_on_map`, newest last."""
SOURCE = (
    "Open-Meteo.com (CC BY 4.0), MeteoSwiss ICON-CH1/CH2 10 m wind at the launch and its nearest landing, cloud base and "
    "low cloud; wind above the launch: Open-Meteo.com (CC BY 4.0), DWD ICON; rain and thunderstorms: Source: MeteoSwiss, "
    "local forecasts; "
    "föhn: Open-Meteo.com (CC BY 4.0), MeteoSwiss ICON-CH1/CH2 pressure and 10 m wind, DWD ICON 700 hPa wind; "
    "launch and landing sites: SHV/FSVL Infotafeln; "
    "hike & fly routes: hikeandfly.com (launches located by us, best effort); "
    "cantons, districts and place search: © swisstopo"
)


class LaunchWindUnavailable(Exception):
    """The data can't be had now; the message says why, for the agent to pass on."""


async def post_forecast(sites: list[LaunchSite], first_day: date) -> Any:
    """One request, without retries: a retry could charge it twice."""
    form = {
        "latitude": ",".join(f"{s.lat:.4f}" for s in sites),
        "longitude": ",".join(f"{s.lon:.4f}" for s in sites),
        "hourly": ",".join((*VARIABLES, *CLOUD_VARIABLES)),
        "models": MODEL,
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
    location: dict
    fetched_at: float


@dataclass(frozen=True)
class LandingPoint:
    """A launch's nearest landing, fetched and cached like a launch (same model and variables)."""

    id: str
    lat: float
    lon: float


@dataclass
class HourCheck:
    """One hour at one launch: the forecast there and why it fails so far."""

    hour: int
    at: datetime
    speed: float | None
    direction: float | None
    gust: float | None
    base: float | None
    low: float | None
    failing: list[str]
    wet: tuple[float | None, float | None] | None


@dataclass
class SiteCheck:
    launch_m: float | None
    sunrise: datetime
    sunset: datetime
    point: tuple[RainPoint, float] | None
    storm_hours: list[int]
    hours: list[HourCheck]


def _fold(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()


def windows(hours: list[int]) -> list[str]:
    """Consecutive hours as "10:00-13:00" (from the first to the last fitting hour), or "10:00"."""
    out = []
    start = prev = None
    for hour in [*hours, None]:
        if start is not None and hour != prev + 1:
            out.append(f"{start:02d}:00" if start == prev else f"{start:02d}:00-{prev:02d}:00")
            start = None
        if start is None:
            start = hour
        prev = hour
    return out


def direction_range(directions: list[float]) -> list[int]:
    """[from, to] clockwise, the smallest arc that holds all directions."""
    ds = sorted(d % 360 for d in directions)
    gaps = [((ds[(i + 1) % len(ds)] - d) % 360, i) for i, d in enumerate(ds)]
    _, i = max(gaps)
    return [round(ds[(i + 1) % len(ds)]), round(ds[i])]


class LaunchWind:
    """10 m wind at each launch, cached for CACHE_SECONDS, within the agent's call budget."""

    def __init__(
        self,
        sites: list[LaunchSite],
        ledger: CallLedger,
        *,
        send: Callable[[list[LaunchSite], date], Awaitable[Any]] = post_forecast,
        geocode: Callable[[str], Awaitable[Place]] = find_place,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.time,
        budget: int = AGENT_DAILY_CALLS,
        airspace: AirspaceStore | None = None,
        rain: RainStore | None = None,
        foehn: FoehnStore | None = None,
        aloft: WindAloft | None = None,
    ) -> None:
        self.sites = sites
        self._photos = {site.id: list(site.photos) for site in sites if site.photos}
        self.airspace = airspace
        self.rain = rain
        self.foehn = foehn
        self.aloft = aloft
        self.ledger = ledger
        self._send = send
        self._geocode = geocode
        self._sleep = sleep
        self.clock = clock
        self.budget = budget
        self._cache: dict[str, Entry] = {}
        self._lock = asyncio.Lock()
        self._results: OrderedDict[str, dict[str, Any]] = OrderedDict()

    def check_day(self, day: date) -> None:
        today = datetime.fromtimestamp(self.clock(), SWISS).date()
        last = today + timedelta(days=MAX_DAYS_AHEAD)
        if not today <= day <= last:
            raise ValueError(f"the date must lie between {today.isoformat()} and {last.isoformat()}")

    async def entries(self, sites: list[LaunchSite] | list[LandingPoint]) -> dict[str, Entry]:
        async with self._lock:
            now = self.clock()
            self._cache = {k: e for k, e in self._cache.items() if now - e.fetched_at < CACHE_SECONDS}
            missing = [s for s in sites if s.id not in self._cache]
            if missing:
                free_at = agent_free_at(self.ledger, len(missing), self.budget)
                if free_at is not None:
                    raise LaunchWindUnavailable(
                        f"This needs {len(missing)} Open-Meteo calls; the agent's budget allows that again at "
                        f"{utc_iso(free_at)}. Ask for a smaller area."
                    )
                first_day = utc_day(now)
                for start in range(0, len(missing), CHUNK_SIZE):
                    chunk = missing[start : start + CHUNK_SIZE]
                    locations = await self._fetch(chunk, first_day)
                    fetched_at = self.clock()
                    for site, location in zip(chunk, locations, strict=True):
                        self._cache[site.id] = Entry(location, fetched_at)
            return {s.id: self._cache[s.id] for s in sites}

    async def _fetch(self, chunk: list[LaunchSite], first_day: date) -> list[dict]:
        async with self.ledger.lock:
            await wait_for_minute(self.ledger, self._sleep)
            # As in wind.py: an error answer costs one call, and so (to be safe) does a request
            # that never left; without an answer the server may have charged it in full.
            calls = len(chunk)
            try:
                raw = await self._send(chunk, first_day)
            except httpx2.HTTPError as error:
                if isinstance(error, (httpx2.HTTPStatusError, *NOT_SENT)):
                    calls = 1
                log.warning("Open-Meteo launch wind failed: %s", error)
                raise LaunchWindUnavailable("Open-Meteo didn't answer. Try again in a minute.") from None
            finally:
                self.ledger.add(calls, "agent")
        try:
            return check_locations(raw, len(chunk), VARIABLES)
        except ValueError as error:
            log.warning("Open-Meteo launch wind answer rejected: %s", error)
            raise LaunchWindUnavailable("Open-Meteo sent an answer we can't read. Try again later.") from None

    async def find(
        self,
        day: date,
        max_wind_kmh: float,
        max_gust_kmh: float,
        from_hour: int,
        to_hour: int,
        area: str | None = None,
        region: str | None = None,
        near: str | None = None,
        radius_km: float = RADIUS_KM,
        kind: str = "all",
    ) -> dict[str, Any]:
        self.check_day(day)
        if not 0 <= from_hour <= to_hour <= 23:
            raise ValueError("the hours need 0 <= from_hour <= to_hour <= 23")
        if not (math.isfinite(max_wind_kmh) and math.isfinite(max_gust_kmh) and max_wind_kmh > 0 and max_gust_kmh > 0):
            raise ValueError("the limits must be positive numbers")
        wanted = self.sites
        if kind != "all":
            if kind not in KINDS:
                raise ValueError(f"kind must be one of all, {', '.join(KINDS)}")
            wanted = [s for s in wanted if s.kind == kind]
        if area:
            needle = _fold(area.strip())
            wanted = [s for s in wanted if needle in _fold(f"{s.area} {s.name} {s.source}")]
            if not wanted:
                raise ValueError(f"no launch site's name or area contains {area!r}")
        filters: dict[str, Any] = {"area": area} if area else {}
        if kind != "all":
            filters["kind"] = kind
        if region:
            resolved = resolve_region(region)
            # Launches without a known canton (bad coordinates) never count as inside a region.
            wanted = [s for s in wanted if resolved.contains(s.canton, s.district)]
            filters["region"] = resolved.label
            if not wanted:
                raise ValueError(f"no launch site lies in {resolved.label}")
        distances: dict[str, float] = {}
        if near:
            if not (math.isfinite(radius_km) and 0 < radius_km <= MAX_RADIUS_KM):
                raise ValueError(f"radius_km must lie between 0 and {MAX_RADIUS_KM:g}")
            place = await self._geocode(near)
            distances = {
                s.id: distance_km(place.lat, place.lon, s.lat, s.lon)
                for s in wanted
                if s.lat is not None and s.lon is not None and s.problem != "coordinates known to be wrong"
            }
            wanted = [s for s in wanted if distances.get(s.id, math.inf) <= radius_km]
            filters["near"] = {
                "place_found": place.label,
                "latitude": round(place.lat, 4),
                "longitude": round(place.lon, 4),
                "radius_km": radius_km,
                "distance": "straight line, not by road or public transport",
            }
            if not wanted:
                raise ValueError(f"no launch site lies within {radius_km:g} km of {place.label}")
        checkable = [s for s in wanted if s.problem is None]
        entries = await self.entries(checkable) if checkable else {}
        rain, local_forecast = await self._rain(checkable)
        foehn = await self._foehn(day, from_hour, to_hour) if checkable else None

        # First the checks at the launch itself (no more calls), then the wind above the launch and
        # at its nearest landing, fetched only for the launches with an hour that passes the first.
        checks: dict[str, SiteCheck] = {}
        for site in checkable:
            # Without an altitude on the poster, the terrain at the launch (Open-Meteo's 90 m elevation model).
            launch_m = site.altitude_m or entries[site.id].location.get("elevation")
            sunrise, sunset = sun_times(site.lat, site.lon, day)
            point = rain.nearest(site.lat, site.lon) if rain else None
            check = SiteCheck(launch_m, sunrise, sunset, point, [], [])
            hours = site_hours(entries[site.id].location, day, min(from_hour, FIRST_HOUR), max(to_hour, LAST_HOUR))
            for hour, at, speed, direction, gust, base, low in hours:
                failing = hour_failures(site, at, speed, direction, gust, sunrise, sunset, max_wind_kmh, max_gust_kmh)
                if failing not in (["dark"], ["no_data"]) and cloud_too_low(base, launch_m):
                    failing.append("cloud_base")
                thundery = rain.thundery(point[0].id, at) if point else None
                if thundery and FIRST_HOUR <= hour <= LAST_HOUR:
                    check.storm_hours.append(hour)
                wet = None
                if rain and failing not in (["dark"], ["no_data"]):
                    wet = rain.hour(point[0].id, at) if point else (None, None)
                    rainy = is_rainy(*wet)
                    if rainy:
                        failing.append("rain")
                    if thundery:
                        failing.append("thunderstorm")
                    if rainy is None or thundery is None:
                        failing.append("no_local_forecast")
                check.hours.append(HourCheck(hour, at, speed, direction, gust, base, low, failing, wet))
            checks[site.id] = check
        candidates = [
            s
            for s in checkable
            if any(
                not h.failing and (from_hour <= h.hour <= to_hour or FIRST_HOUR <= h.hour <= LAST_HOUR)
                for h in checks[s.id].hours
            )
        ]
        aloft, aloft_info = await self._aloft(candidates)
        landing_of = {s.id: closest_landing(s) for s in candidates}
        landing_points = {
            p.id: p for found in landing_of.values() if found for p in [landing_point(found[0])]
        }
        landing_winds, landing_info = await self._landing_winds(list(landing_points.values()))

        proposed, rejected = [], []
        # The map's hours (its time bar runs FIRST_HOUR-LAST_HOUR): per launch [wind, from, gusts, fits,
        # why not] (REASONS, plus "outside_hours" outside the searched hours).
        map_hours: list[str] = []
        hourly: dict[str, list[list[Any]]] = {}
        for site in checkable:
            check = checks[site.id]
            if not map_hours:  # the same hours for every launch
                map_hours = [h.at.isoformat() for h in check.hours if FIRST_HOUR <= h.hour <= LAST_HOUR]
            above = None
            if aloft is not None and site.id in aloft:
                location = aloft[site.id].location
                above = winds_above(location, check.launch_m or location["elevation"])
            landing = landing_of.get(site.id)
            at_landing = None
            if landing_winds is not None and landing is not None:
                at_landing = landing_winds[landing_point(landing[0]).id]
            fits = []
            reasons = dict.fromkeys(REASONS, 0)
            fit_clouds: list[tuple[float | None, float | None]] = []
            rain_hours: list[tuple[float | None, float | None]] = []
            fit_above: list[dict[int, list[float] | None]] = []
            lee_hours: list[tuple[int, list[float]]] = []
            fit_landing: list[tuple[float, float]] = []
            site_hourly = []
            for h in check.hours:
                failing = h.failing
                lee, landing_now = None, None
                if failing not in (["dark"], ["no_data"]):
                    unix = int(h.at.timestamp())
                    if above is not None:
                        values = above.get(unix)
                        failing += aloft_failures(values, max_wind_kmh)
                        lee = lee_wind(values, site.sectors) if values else None
                    if at_landing is not None:
                        landing_failing, landing_now = landing_failures(at_landing, unix, max_wind_kmh, max_gust_kmh)
                        failing += landing_failing
                in_window = from_hour <= h.hour <= to_hour
                if FIRST_HOUR <= h.hour <= LAST_HOUR:
                    reasons_now = failing if in_window else ["outside_hours", *failing]
                    site_hourly.append([h.speed, h.direction, h.gust, not reasons_now, reasons_now])
                if not in_window:
                    continue
                for reason in failing:
                    reasons[reason] += 1
                if not failing:
                    fits.append((h.hour, h.speed, h.direction, h.gust))
                    fit_clouds.append((h.base, h.low))
                    if rain:
                        rain_hours.append(h.wet)
                    if above is not None:
                        fit_above.append(above[unix])
                    if lee:
                        lee_hours.append((h.hour, lee))
                    if landing_now:
                        fit_landing.append(landing_now)
            hourly[site.id] = site_hourly
            daylight = f"{check.sunrise.astimezone(SWISS):%H:%M}-{check.sunset.astimezone(SWISS):%H:%M}"
            if fits:
                proposed.append(
                    {
                        **describe(site),
                        "daylight": daylight,
                        "hours_that_fit": windows([f[0] for f in fits]),
                        "wind_kmh_max": round(max(f[1] for f in fits), 1),
                        "gust_kmh_max": round(max(f[3] for f in fits), 1),
                        "wind_from_deg": direction_range([f[2] for f in fits]),
                        **({"wind_above_launch": above_launch_at(fit_above)} if above is not None else {}),
                        **lee_warning(lee_hours),
                        **({"landing_wind": landing_wind_at(landing, fit_landing)} if landing_winds is not None else {}),
                        **(
                            {"local_forecast": local_forecast_at(check.point, rain_hours, check.storm_hours)}
                            if rain
                            else {}
                        ),
                        "clouds": clouds_at(fit_clouds, check.launch_m),
                        **foehn_warning(site, foehn),
                    }
                )
            else:
                rejected.append(
                    {
                        **describe(site),
                        "daylight": daylight,
                        "hours_failing": {k: v for k, v in reasons.items() if v},
                        **foehn_warning(site, foehn),
                    }
                )
        for entry in (*proposed, *rejected):
            if entry["site_id"] in distances:
                entry["distance_km"] = round(distances[entry["site_id"]], 1)
        proposed.sort(key=lambda p: (-sum(_window_length(w) for w in p["hours_that_fit"]), p["name"]))
        airspace = await self._airspace(proposed, day, entries)

        result_id = uuid.uuid4().hex[:8]
        result: dict[str, Any] = {
            "result_id": result_id,
            "date": day.isoformat(),
            "hours_local": f"{from_hour:02d}:00-{to_hour:02d}:00 Europe/Zurich, only full hours between each "
            "launch's sunrise and sunset (`daylight`)",
            "limits": {
                "wind_kmh_below": max_wind_kmh,
                "gusts_kmh_below": max_gust_kmh,
                "wind_from": "one of the launch's sectors on the SHV/FSVL poster",
                "defaults": f"{MAX_WIND_KMH:g} km/h wind, {MAX_GUST_KMH:g} km/h gusts, {FROM_HOUR:02d}:00-{TO_HOUR:02d}:00 "
                "(team heuristics, not reviewed by an experienced pilot)",
            },
            "filters": filters or None,
            "launches_checked": len(checkable),
            "fetched_at": utc_iso(min(e.fetched_at for e in entries.values())) if entries else None,
            "source": SOURCE,
            "kinds": KINDS,
            "proposed_by_kind": {k: sum(p["kind"] == k for p in proposed) for k in KINDS},
            "proposed": proposed,
            # Each proposed launch has its own `airspace` (ceiling and warnings); this is what applies to all.
            "airspace": airspace,
            "wind_above_launch": aloft_info,
            "landing_wind": landing_info,
            "local_forecast": local_forecast,
            "clouds": {
                "an_hour_fails_when": f"the cloud base is less than {CLOUD_CLEARANCE_M} m above the launch",
                "cloud_base": "m above sea level, the base of the lowest cloud layer covering more than half the sky "
                "(ICON-CH CEILING) at the launch's model cell; null where no layer covers half the sky",
                "low_cloud": "% of the sky covered by cloud from the ground up to ~2,000 m (800 hPa), fog and "
                "stratus included; it can lie below the launch, over the landing",
                "rules": "team heuristics, not reviewed by an experienced pilot",
            },
            # Never fails a launch: a warning for the day, and `foehn_warning` on each launch it falls on.
            "foehn": foehn,
            "not_proposed_count": len(rejected),
            "not_checked": [{**brief_landings(describe(s, sectors=False)), "why": s.problem} for s in wanted if s.problem],
            "notes": [
                "Model wind 10 m above ground at the launch's coordinates (ICON-CH1 ~1 km for ~33 h, then ICON-CH2 "
                "~2 km), and above the launch from DWD ICON (`wind_above_launch`): valley wind, thermals, lee and "
                "föhn on site can differ.",
                "Lee (`lee_warning`) is a warning, never a reason an hour fails: the wind above the launch blows "
                "over the ridge from behind. No warning does not mean no lee: side valleys and nearby ridges are "
                "not checked.",
                "Sunrise and sunset assume a flat horizon: below a ridge or in a valley the sun comes later and "
                "goes earlier.",
                "Wind at and above the launch, the wind at its nearest landing, rain, thunderstorm risk, the cloud "
                "base at the launch and airspace are checked: not the clouds or fog at the landing, thermals or "
                "visibility. The model cloud base is coarse (~1-2 km cells, smoothed terrain) and can be off by a "
                "few hundred metres. NOTAMs outside the DABS are not seen.",
                "`landings` are the landing fields on the launch's SHV/FSVL poster, nearest first, with the "
                "straight-line distance and height below the launch; the poster doesn't say which launch lands "
                "where. Only the nearest landing's wind is checked (`landing_wind`), at the model point, not the "
                "others'; a hike & fly launch's landing has no coordinates and is not checked. Remarks are in the "
                "poster's language. Launches past the best few give only `landings_count`: `show_launch_site` "
                "gives their landings.",
                "Föhn (`foehn`) is a warning for the day, never a reason an hour fails: launches on the side the "
                "föhn falls on stay proposed but carry `foehn_warning`. No warning does not mean no föhn.",
                "Rain and thunderstorms are MeteoSwiss's local forecast at the nearest forecast point "
                "(local_forecast.forecast_point, a weather station, postcode centre or mountain), not at the launch "
                "itself; showers and storms can be very local and can come earlier than forecast.",
                "Wind sectors are read from the poster text by code; each named direction covers ±22.5°.",
                "Hike & fly launches were placed by matching the route's summit name and height to swisstopo's "
                "map (hike.located_as); the route itself has no coordinates. Their wind is the model wind at that "
                "point; the hike, its time and its conditions (snow, glacier) are not checked.",
            ],
        }
        self._results[result_id] = {**result, "not_proposed": rejected, "map_hours": map_hours, "hourly": hourly}
        while len(self._results) > KEEP_RESULTS:
            self._results.popitem(last=False)
        if filters:
            # Few enough to list, so the agent can explain why a launch it was asked about is missing.
            result["not_proposed"] = rejected
        result["proposed"] = [
            p if i < AIRSPACE_DETAIL else brief_landings(brief_airspace(p)) for i, p in enumerate(proposed)
        ]
        if "not_proposed" in result:
            result["not_proposed"] = [brief_landings(r) for r in rejected]
        return result

    async def _rain(self, sites: list[LaunchSite]) -> tuple[RainForecast | None, dict[str, Any] | None]:
        """The local forecast and the result's top-level `local_forecast`. A failure leaves the wind
        result intact and says that rain and thunderstorms were not checked."""
        if self.rain is None or not sites:
            return None, None
        try:
            forecast = await self.rain.current()
        except RainUnavailable as error:
            return None, {
                "error": f"{error} Rain and thunderstorms were not checked: tell the pilot to check the "
                "forecast and the thunderstorm risk."
            }
        return forecast, {
            "forecast_run": utc_iso(forecast.run.timestamp()),
            "an_hour_fails_for_rain_at": f"{RAIN_MM:g} mm rain in the hour before or after it, or a "
            f"{RAIN_PROBABILITY_PCT} % probability of rain over 3 hours",
            "an_hour_fails_for_thunderstorm_when": "MeteoSwiss's 3-hour weather symbol shows thunderstorms in a "
            "3-hour period that includes the hour, so up to 2 hours before a forecast storm",
            "rules": "team heuristics, not reviewed by an experienced pilot",
            "source": "Source: MeteoSwiss, local forecasts (open data)",
        }

    async def _aloft(self, sites: list[LaunchSite]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        """The wind column above each launch (wind_aloft.Entry) and the result's `wind_above_launch`.
        None for the columns when they can't be had: the result stays intact and says so."""
        if self.aloft is None:
            return None, None
        heights = ", ".join(str(h) for h in ABOVE_LAUNCH_M)
        info: dict[str, Any] = {
            "an_hour_fails_when": f"the wind {heights} m above the launch reaches max_wind_kmh",
            "lee_warning_when": f"the wind {' or '.join(str(h) for h in LEE_ABOVE_LAUNCH_M)} m above the launch blows "
            f"at {LEE_MIN_KMH:g} km/h or more from more than {LEE_MARGIN_DEG:g}° outside the launch's sectors "
            "(over the ridge from behind); never a reason an hour fails",
            "method": "DWD ICON 80-180 m above the model terrain and pressure levels; each height takes the "
            "nearest model height (named in the launch's `wind_above_launch`), not interpolated. Between ~2,000 and "
            "~3,100 m there is no model level.",
            "rules": "team heuristics, not reviewed by an experienced pilot",
            "source": "Open-Meteo.com (CC BY 4.0); DWD ICON (ICON-D2 for ~48 h, then ICON-EU and ICON global)",
        }
        if not sites:
            return {}, info
        try:
            columns = await self.aloft.columns([(s.lat, s.lon) for s in sites])
        except AloftUnavailable as error:
            return None, {
                "error": f"{error} The wind above the launches was not checked: tell the pilot to check the upper "
                "wind (get_wind_profile at the launch) before flying."
            }
        by_site = {s.id: columns[key_of(s.lat, s.lon)] for s in sites}
        oldest = min(by_site.values(), key=lambda e: e.fetched_at)
        info["fetched_at"] = utc_iso(oldest.fetched_at)
        info["icon_d2_run"] = run_label(oldest.meta, oldest.fetched_at)
        return by_site, info

    async def _landing_winds(
        self, points: list[LandingPoint]
    ) -> tuple[dict[str, dict[int, tuple[float | None, float | None]]] | None, dict[str, Any]]:
        """Per nearest landing, {unix hour: (wind, gusts)}, and the result's `landing_wind`. None for
        the winds when they can't be had: the result stays intact and says so."""
        try:
            got = await self.entries(points) if points else {}
        except LaunchWindUnavailable as error:
            return None, {
                "error": f"{error} The wind at the landings was not checked: tell the pilot to check it before flying."
            }
        winds = {}
        for point_id, entry in got.items():
            hourly = entry.location["hourly"]
            winds[point_id] = dict(zip(hourly["time"], zip(hourly["wind_speed_10m"], hourly["wind_gusts_10m"])))
        return winds, {
            "an_hour_fails_when": "at the launch's nearest landing with coordinates, the 10 m wind reaches "
            "max_wind_kmh or the gusts reach max_gust_kmh, in that hour or the next (when the pilot lands)",
            "rules": "team heuristics, not reviewed by an experienced pilot",
            "source": "Open-Meteo.com (CC BY 4.0), MeteoSwiss ICON-CH1/CH2 10 m wind",
        }

    async def _foehn(self, day: date, from_hour: int, to_hour: int) -> dict[str, Any] | None:
        """The day's föhn risk (foehn.FoehnStore.day). A failure leaves the result intact and says
        that föhn was not checked."""
        if self.foehn is None:
            return None
        try:
            return await self.foehn.day(day, from_hour, to_hour)
        except FoehnUnavailable as error:
            return {"error": f"{error} Föhn was not checked: tell the pilot to check the föhn situation."}

    async def _airspace(
        self, proposed: list[dict[str, Any]], day: date, entries: dict[str, Entry]
    ) -> dict[str, Any] | None:
        """Adds `airspace` (ceiling and warnings, airspace.site_airspace) to each proposed launch;
        returns what applies to all. A failure leaves the wind result intact and says why."""
        if self.airspace is None or not proposed:
            return None
        # Without an altitude on the poster, the terrain at the launch from Open-Meteo's 90 m elevation model.
        launches = [
            (p["site_id"], p["latitude"], p["longitude"], p["altitude_m"] or entries[p["site_id"]].location.get("elevation"))
            for p in proposed
        ]
        try:
            per_launch, common = await self.airspace.launch_warnings(launches, day)
        except AirspaceUnavailable as error:
            return {"error": f"{error}. Airspace was not checked: tell the pilot to check it and the DABS."}
        for p in proposed:
            p["airspace"] = per_launch[p["site_id"]]
        return common

    def map_payload(self, result_id: str, site_ids: list[str] | None) -> dict[str, Any]:
        """The launches of a stored result for the map: proposed ones as "fits", the others as
        "no_fit"; with `site_ids`, only those."""
        stored = self._results.get(result_id.strip())
        if stored is None:
            raise ValueError(f"no result {result_id!r}; call find_launch_sites again and use its result_id")
        sites = [{**p, "status": "fits"} for p in stored["proposed"]]
        sites += [{**r, "status": "no_fit"} for r in stored["not_proposed"]]
        if site_ids:
            unknown = sorted(set(site_ids) - {s["site_id"] for s in sites})
            if unknown:
                raise ValueError(f"not in result {result_id}: {', '.join(unknown)}")
            sites = [s for s in sites if s["site_id"] in site_ids]
        for site in sites:
            site["hourly"] = stored["hourly"].get(site["site_id"], [])
            # For the cards only: the agent's results never carry the photos.
            if site["site_id"] in self._photos:
                site["photos"] = self._photos[site["site_id"]]
        return {
            "result_id": result_id,
            "date": stored["date"],
            # Swiss local hours; each launch's `hourly` holds [wind km/h, from deg, gusts km/h, fits, why not].
            "hours": stored["map_hours"],
            "hours_local": stored["hours_local"],
            "limits": {k: stored["limits"][k] for k in ("wind_kmh_below", "gusts_kmh_below")},
            "fetched_at": stored["fetched_at"],
            "source": stored["source"],
            # For the search card's föhn banner: the day's föhn risk, or an error, or None if not checked.
            "foehn": stored.get("foehn"),
            "sites": sites,
        }


def hour_failures(
    site: LaunchSite,
    at: datetime,
    speed: float | None,
    direction: float | None,
    gust: float | None,
    sunrise: datetime,
    sunset: datetime,
    max_wind_kmh: float,
    max_gust_kmh: float,
) -> list[str]:
    """Why an hour doesn't fit: "dark" or "no_data" alone, else any of "wind_direction",
    "wind_speed" and "gusts". Empty when it fits."""
    if not sunrise <= at <= sunset:
        return ["dark"]
    if speed is None or direction is None or gust is None:
        return ["no_data"]
    failing = []
    if not any(in_sector(direction, sector) for sector in site.sectors):
        failing.append("wind_direction")
    if speed >= max_wind_kmh:
        failing.append("wind_speed")
    if gust >= max_gust_kmh:
        failing.append("gusts")
    return failing


def winds_above(location: dict, launch_m: float) -> dict[int, dict[int, list[float] | None]]:
    """Per unix hour of a wind_aloft column, per height above the launch (ABOVE_LAUNCH_M and
    LEE_ABOVE_LAUNCH_M), [speed km/h, from degrees, model height above the launch] of the nearest
    model height, or None."""
    hourly, terrain = location["hourly"], location["elevation"]
    heights = sorted({*ABOVE_LAUNCH_M, *LEE_ABOVE_LAUNCH_M})
    out = {}
    for i, unix in enumerate(hourly["time"]):
        levels = column(hourly, i, terrain)
        out[unix] = {h: nearest(levels, launch_m + h, launch_m) for h in heights}
    return out


def aloft_failures(values: dict[int, list[float] | None] | None, max_wind_kmh: float) -> list[str]:
    """["wind_aloft"] when the wind at any of ABOVE_LAUNCH_M reaches the limit, ["no_aloft_data"]
    when one is missing, else []."""
    if values is None or any(values.get(h) is None for h in ABOVE_LAUNCH_M):
        return ["no_aloft_data"]
    if any(values[h][0] >= max_wind_kmh for h in ABOVE_LAUNCH_M):
        return ["wind_aloft"]
    return []


def from_behind(direction: float, sectors: tuple[tuple[float, float], ...]) -> bool:
    """Whether a wind from `direction` lies more than LEE_MARGIN_DEG outside every sector; never for
    a sector that the margin widens to the full circle ("alle")."""
    for frm, to in sectors:
        span = (to - frm) % 360 or 360
        if span + 2 * LEE_MARGIN_DEG >= 360 or (direction - frm + LEE_MARGIN_DEG) % 360 <= span + 2 * LEE_MARGIN_DEG:
            return False
    return True


def lee_wind(values: dict[int, list[float] | None], sectors: tuple[tuple[float, float], ...]) -> list[float] | None:
    """The strongest wind at LEE_ABOVE_LAUNCH_M that blows from behind at LEE_MIN_KMH or more, as
    [speed, from, model height above the launch, height above the launch], or None."""
    behind = [
        [*v, h]
        for h in LEE_ABOVE_LAUNCH_M
        if (v := values.get(h)) is not None and v[0] >= LEE_MIN_KMH and from_behind(v[1], sectors)
    ]
    return max(behind, key=lambda v: v[0], default=None)


def closest_landing(site: LaunchSite) -> tuple[Landing, float] | None:
    """The launch's nearest landing with coordinates and its straight-line km, or None."""
    options = [
        (landing, distance_km(site.lat, site.lon, landing.lat, landing.lon))
        for landing in site.landings
        if landing.problem is None and landing.lat is not None and landing.lon is not None
    ]
    return min(options, key=lambda option: option[1], default=None)


def landing_point(landing: Landing) -> LandingPoint:
    return LandingPoint(f"landing:{landing.lat:.4f},{landing.lon:.4f}", landing.lat, landing.lon)


def landing_failures(
    winds: dict[int, tuple[float | None, float | None]], unix: int, max_wind_kmh: float, max_gust_kmh: float
) -> tuple[list[str], tuple[float, float] | None]:
    """(why the landing fails, (wind, gusts)) for the hour at `unix` and the next, when the pilot
    lands; the next hour counts only where the forecast has it."""
    values = [v for t in (unix, unix + 3600) if (v := winds.get(t)) is not None]
    if unix not in winds or any(None in v for v in values):
        return ["no_landing_data"], None
    speed, gust = max(v[0] for v in values), max(v[1] for v in values)
    return (["landing_wind"] if speed >= max_wind_kmh or gust >= max_gust_kmh else []), (speed, gust)


def above_launch_at(hours: list[dict[int, list[float] | None]]) -> list[dict[str, Any]]:
    """Per height of ABOVE_LAUNCH_M, the strongest wind in the hours that fit."""
    out = []
    for h in ABOVE_LAUNCH_M:
        speed, direction, model_height = max((values[h] for values in hours), key=lambda v: v[0])
        out.append(
            {
                "above_launch_m": h,
                "wind_kmh_max": round(speed, 1),
                "from_deg": direction,
                "model_height_above_launch_m": model_height,
            }
        )
    return out


def lee_warning(hours: list[tuple[int, list[float]]]) -> dict[str, Any]:
    """`lee_warning` with the fitting hours that have lee and the strongest wind from behind; else nothing."""
    if not hours:
        return {}
    speed, direction, model_height, height = max((wind for _, wind in hours), key=lambda v: v[0])
    return {
        "lee_warning": {
            "hours": windows([hour for hour, _ in hours]),
            "wind_kmh_max": round(speed, 1),
            "from_deg": direction,
            "above_launch_m": height,
            "model_height_above_launch_m": model_height,
        }
    }


def landing_wind_at(landing: tuple[Landing, float] | None, hours: list[tuple[float, float]]) -> dict[str, Any]:
    """The nearest landing and its strongest wind and gusts in the hours that fit (and the hour after each)."""
    if landing is None:
        return {"checked": False, "why": "no landing with coordinates in the data"}
    where, km = landing
    return {
        "checked": True,
        "landing": where.name,
        "distance_km": round(km, 1),
        "wind_kmh_max": round(max(h[0] for h in hours), 1),
        "gust_kmh_max": round(max(h[1] for h in hours), 1),
    }


def foehn_warning(site: LaunchSite, foehn: dict[str, Any] | None) -> dict[str, Any]:
    """`foehn_warning` for a launch on the side a likely or possible föhn falls on; else nothing.
    The worst direction if both apply."""
    if not foehn or not foehn.get("level"):
        return {}
    sides = [s for s in foehn["sides"] if s["level"] and exposed_to(site, s["foehn"].split()[0])]
    if not sides:
        return {}
    worst = min(sides, key=lambda s: s["level"] != "likely")
    return {
        "foehn_warning": {
            "foehn": worst["foehn"],
            "level": worst["level"],
            "hours": sorted(worst["hours_likely"] + worst["hours_possible"]),
        }
    }


def local_forecast_at(
    point: tuple[RainPoint, float] | None, hours: list[tuple[float | None, float | None]], storm_hours: list[int]
) -> dict[str, Any]:
    """The forecast point a launch's rain and thunderstorm risk come from, the most rain and the
    highest rain probability in the hours that fit (all below the limits, or they wouldn't fit),
    and the day's hours with a thunderstorm risk, 06:00-20:00."""
    if point is None:
        return {"forecast_point": None}
    where, km = point
    mm = [h[0] for h in hours if h[0] is not None]
    pct = [h[1] for h in hours if h[1] is not None]
    return {
        "forecast_point": f"{where.name} ({where.kind}, {where.height_m:g} m)" if where.height_m else f"{where.name} ({where.kind})",
        "distance_km": round(km, 1),
        "rain_mm_max": round(max(mm), 1) if mm else None,
        "rain_probability_max_pct": round(max(pct)) if pct else None,
        "thunderstorm_risk_hours": windows(storm_hours),
    }


def _window_length(window: str) -> int:
    first, _, last = window.partition("-")
    return 1 + (int(last[:2]) - int(first[:2]) if last else 0)


def brief_airspace(launch: dict[str, Any]) -> dict[str, Any]:
    """The launch with its airspace warnings cut to the danger ones and counts of the others."""
    airspace = launch.get("airspace")
    if not airspace:
        return launch
    warnings = airspace["warnings"]
    short = {k: v for k, v in airspace.items() if k != "warnings"}
    short["danger"] = [w["text"] for w in warnings if w["level"] == "danger"]
    for level in ("caution", "info"):
        count = sum(w["level"] == level for w in warnings)
        if count:
            short[f"{level}_count"] = count
    if len(short["danger"]) < len(warnings):
        short["more"] = "get_airspace_briefing at the launch's coordinates gives the other warnings"
    return {**launch, "airspace": short}


def brief_landings(launch: dict[str, Any]) -> dict[str, Any]:
    """The launch with its landings cut to a count (`show_launch_site` gives them)."""
    if "landings" not in launch:
        return launch
    out = {k: v for k, v in launch.items() if k != "landings"}
    out["landings_count"] = len(launch["landings"])
    return out


def describe_landing(landing: Landing, site: LaunchSite) -> dict[str, Any]:
    """A landing with the straight-line distance and the height below its launch, where both are known."""
    drawable = landing.problem is None
    out: dict[str, Any] = {
        "name": landing.name,
        "latitude": landing.lat if drawable else None,
        "longitude": landing.lon if drawable else None,
        "altitude_m": landing.altitude_m,
    }
    if drawable and site.lat is not None and site.lon is not None and site.problem != "coordinates known to be wrong":
        out["distance_km"] = round(distance_km(site.lat, site.lon, landing.lat, landing.lon), 1)
    if landing.altitude_m is not None and site.altitude_m is not None:
        out["height_below_launch_m"] = site.altitude_m - landing.altitude_m
    for key in ("difficulty", "remarks", "landing_pattern", "problem"):
        if getattr(landing, key):
            out[key] = getattr(landing, key)
    return out


def describe(site: LaunchSite, sectors: bool = True) -> dict[str, Any]:
    out: dict[str, Any] = {
        "site_id": site.id,
        "kind": site.kind,
        "name": site.name,
        "area": site.area,
        "canton": site.canton,
        "municipality": site.municipality,
        "latitude": site.lat,
        "longitude": site.lon,
        "altitude_m": site.altitude_m,
        "difficulty": site.difficulty,
        "wind_on_poster": site.wind_text,
    }
    if site.hike:
        out["hike"] = site.hike
    if site.access:
        out["access"] = site.access
    if sectors and site.sectors is not None:
        out["sectors_from_deg"] = [[round(a, 1), round(b, 1)] for a, b in site.sectors]
    if site.landings:
        landings = [describe_landing(landing, site) for landing in site.landings]
        out["landings"] = sorted(landings, key=lambda landing: landing.get("distance_km", math.inf))
    return out


def site_hours(
    location: dict, day: date, from_hour: int, to_hour: int
) -> list[tuple[int, datetime, float | None, float | None, float | None, float | None, float | None]]:
    """(Swiss hour, its time, wind km/h, from degrees, gusts km/h, cloud base m, low cloud %) for the
    hours of `day` in the window. The cloud base is math.inf where no layer covers half the sky, and
    None, like the low cloud, where the answer has no cloud value."""
    hourly = location["hourly"]
    times = hourly["time"]
    base = cloud_values(hourly, "cloud_base", len(times))
    low = cloud_values(hourly, "cloud_cover_low", len(times))
    out = []
    for i, unix in enumerate(times):
        local = datetime.fromtimestamp(unix, SWISS)
        if local.date() == day and from_hour <= local.hour <= to_hour:
            out.append(
                (
                    local.hour,
                    local,
                    hourly["wind_speed_10m"][i],
                    hourly["wind_direction_10m"][i],
                    hourly["wind_gusts_10m"][i],
                    math.inf if base[i] is not None and base[i] >= NO_CEILING_M else base[i],
                    low[i],
                )
            )
    return out


def cloud_values(hourly: dict, name: str, n: int) -> list[float | None]:
    """An optional cloud variable, None for every hour when it is missing or unreadable."""
    values = hourly.get(name)
    if not isinstance(values, list) or len(values) != n:
        return [None] * n
    return [v if isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v) else None for v in values]


def cloud_too_low(base: float | None, launch_m: float | None) -> bool:
    """The cloud base less than CLOUD_CLEARANCE_M above the launch; False when either is unknown."""
    return base is not None and launch_m is not None and base < launch_m + CLOUD_CLEARANCE_M


def clouds_at(hours: list[tuple[float | None, float | None]], launch_m: float | None) -> dict[str, Any]:
    """The lowest cloud base and the most low cloud in the hours that fit."""
    bases = [b for b, _ in hours if b is not None]
    lows = [low for _, low in hours if low is not None]
    lowest = min(bases) if bases else None
    out: dict[str, Any] = {
        # None either way: no cloud data, or no layer covering half the sky (then `cloud_base` says so).
        "cloud_base_m_min": round(lowest) if lowest is not None and math.isfinite(lowest) else None,
        "low_cloud_pct_max": round(max(lows)) if lows else None,
    }
    if lowest is not None and math.isfinite(lowest) and launch_m is not None:
        out["cloud_base_above_launch_m_min"] = round(lowest - launch_m)
    if lowest == math.inf:
        out["cloud_base"] = "no cloud layer covers more than half the sky in the hours that fit"
    if len(bases) < len(hours):
        out["hours_without_cloud_data"] = len(hours) - len(bases)
    if launch_m is None:
        out["cloud_base"] = "not checked: the launch's altitude is unknown"
    return out


def map_event(store: LaunchWind, result_id: str, site_ids: list[str] | None = None) -> CustomEvent:
    """The AG-UI event that draws a stored result's launches on the frontend's map."""
    return CustomEvent(type=EventType.CUSTOM, name=MAP_EVENT, value=store.map_payload(result_id, site_ids))


def launch_sites_tools(store: LaunchWind) -> list[Callable[..., Awaitable[Any]]]:
    """The agent tools, bound to `store`."""

    async def find_launch_sites(
        date: str,
        max_wind_kmh: float = MAX_WIND_KMH,
        max_gust_kmh: float = MAX_GUST_KMH,
        from_hour: int = FROM_HOUR,
        to_hour: int = TO_HOUR,
        region: str | None = None,
        near: str | None = None,
        radius_km: float = RADIUS_KM,
        area: str | None = None,
        kind: str = "all",
    ) -> ToolReturn | dict[str, Any]:
        """Launch sites in Switzerland where the forecast wind fits on a day, of two kinds:
        SHV/FSVL launch sites (posters) and hike & fly routes (hikeandfly.com), whose launch is
        reached on foot. Each launch says its `kind`; hike & fly ones also give the trailhead,
        landing and metres of ascent. The wind must
        blow from one of the launch's wind sectors, the mean wind must be below `max_wind_kmh` and
        the gusts are below `max_gust_kmh`, in at least one hour from `from_hour` to `to_hour`
        Swiss time, and that hour must be dry and without thunderstorm risk in MeteoSwiss's local
        forecast (below 0.1 mm rain and a 50 % probability of rain; no thunderstorm symbol in a
        3-hour period that includes the hour), and the cloud base must be at least 200 m above the
        launch (MeteoSwiss ICON-CH model cloud base). The wind 100, 200 and 500 m above the launch
        must also be below `max_wind_kmh` (DWD ICON), and at the launch's nearest landing the 10 m
        wind and gusts must be below the limits in that hour and the next. Lee never fails an hour:
        a launch whose wind 500 or 1,000 m above it blows over the ridge from behind has
        `lee_warning`. Föhn never fails an hour either: the result's `foehn` gives the
        day's föhn risk (likely, possible or none) per direction with its evidence, and each launch on the
        side the föhn falls on has `foehn_warning`. Only full hours between each launch's sunrise and sunset
        count, whatever the window. Checks all of Switzerland unless `region`, `near` or `area` narrow it (they
        combine); needs no coordinates.

        Returns the proposed launches (with coordinates, the hours that fit, and the strongest
        wind and gusts in those hours), how many were not proposed, and the launches that could
        not be checked and why. Each launch has its canton and municipality, and with `near`
        its distance. With a filter, also each launch not proposed and how many hours
        failed on direction, wind, gusts, wind above the launch, wind at the landing, rain,
        thunderstorms, a low cloud base or darkness. Each proposed launch has `wind_above_launch`
        (the strongest wind per height in its fitting hours, with the model height it comes from)
        and `landing_wind` (the nearest landing, its distance and strongest wind and gusts). Each proposed launch has
        `local_forecast`: the forecast point used, the most rain and highest rain probability in its
        fitting hours, and the day's hours with a thunderstorm risk. Each proposed launch has `clouds`: the
        lowest cloud base in its fitting hours (m above sea level and above the launch) and the most
        low cloud (fog, stratus; it may lie below the launch). Each proposed launch also has `airspace`:
        the ceiling over it and `warnings` (level danger, caution or info) about airspace and DABS
        activations over the launch and within 5 km; `airspace` at the top level gives the DABS
        used and the nationwide DABS items. The best proposed SHV/FSVL launches list the
        `landings` on their poster (nearest first, distance, height below the launch, remarks);
        the others give `landings_count`. Only the nearest landing's wind is checked. The checked launches
        are drawn on the map beside the chat by themselves: those that fit in green, the others in grey.

        Costs 1 of the agent's Open-Meteo calls per launch not cached (all of Switzerland: ~185),
        plus, for launches with an hour that passes the checks at the launch, 1 per nearest landing
        and ~2.3 per wind column above the launch not cached.

        Args:
            date: Swiss local date, YYYY-MM-DD, from today up to 4 days ahead.
            max_wind_kmh: Mean wind must be below this, km/h. Default 30; use the pilot's limit if given.
            max_gust_kmh: Gusts must be below this, km/h. Default 35; use the pilot's limit if given.
            from_hour: First Swiss hour to check, 0-23. Default 9.
            to_hour: Last Swiss hour to check, 0-23. Default 18.
            region: Only launches in this region, matched by the launch's canton and district:
                a canton ("Glarus", "GL", "Wallis", "Valais"), a large region ("Ostschweiz",
                "Eastern Switzerland", "Zentralschweiz", "Westschweiz", "Nordwestschweiz",
                "Espace Mittelland", "Lake Geneva region"), "Berner Oberland", "Oberwallis",
                "Unterwallis" or "Engadin"; several joined with "and" ("Glarus and St. Gallen").
                German, French, Italian and English names work.
            near: Only launches within `radius_km` of this Swiss place (municipality, postcode or
                named place, e.g. "Interlaken", "8750", "Bern"), found with swisstopo's search.
            radius_km: Straight-line radius around `near`, in km. Default 25, at most 200.
            area: Only launches whose own name, flying area or poster file contains this text,
                for one flying area: "Pilatus", "Niesen", "Fiesch". Not for regions or towns.
            kind: "all" (default), "launch_site" for SHV/FSVL launches only, or "hike_and_fly"
                for hike & fly routes only.
        """
        try:
            day = datetime.strptime(date, "%Y-%m-%d").date()
            result = await store.find(
                day,
                max_wind_kmh,
                max_gust_kmh,
                from_hour,
                to_hour,
                area=area,
                region=region,
                near=near,
                radius_km=radius_km,
                kind=kind,
            )
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}
        except (LaunchWindUnavailable, GeocodeUnavailable) as error:
            return {"error": str(error)}
        return ToolReturn(return_value={**result, "drawn_on_map": True}, metadata=map_event(store, result["result_id"]))

    async def show_launch_sites_on_map(result_id: str, site_ids: list[str] | None = None) -> ToolReturn | dict[str, Any]:
        """Draw the launches of a `find_launch_sites` result on the map beside the chat again,
        or only some of them. Not needed after a search: `find_launch_sites` draws its result
        by itself. Use it when the pilot wants only some launches on the map, or an earlier result.

        Args:
            result_id: The `result_id` of the `find_launch_sites` result to draw.
            site_ids: Only these launches (their `site_id` from that result); leave it out for all.
        """
        try:
            event = map_event(store, result_id, site_ids)
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}
        sites = event.value["sites"]
        fits = sum(s["status"] == "fits" for s in sites)
        return ToolReturn(
            return_value={"shown_on_map": len(sites), "fit": fits, "do_not_fit": len(sites) - fits, "date": event.value["date"]},
            metadata=event,
        )

    async def show_launch_site(result_id: str, site_id: str) -> ToolReturn | dict[str, Any]:
        """Show one launch of a `find_launch_sites` result to the pilot: its card in the chat
        (forecast, airspace, landings, how to get there, an "Add to plan" button) and on the map
        beside the chat, with the landings on its poster. It does not change the pilot's plan.
        Call it when the pilot asks about one launch ("tell me about Niesen", "what about
        Fiesch?") or decides on one (then also `propose_plan_change`). Returns the launch's
        landings (SHV/FSVL poster), nearest first, with distance, height below the launch,
        difficulty and remarks.

        Args:
            result_id: The `result_id` of the `find_launch_sites` result the launch is in.
            site_id: The launch's `site_id` from that result.
        """
        try:
            sites = store.map_payload(result_id, [site_id])["sites"]
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}
        return ToolReturn(
            return_value={
                "shown": sites[0]["name"],
                "card_in_chat": True,
                "landings": sites[0].get("landings", []),
            },
            metadata=CustomEvent(
                type=EventType.CUSTOM,
                name=FOCUS_EVENT,
                value={"result_id": result_id.strip(), "site_id": site_id},
            ),
        )

    return [find_launch_sites, show_launch_sites_on_map, show_launch_site]
