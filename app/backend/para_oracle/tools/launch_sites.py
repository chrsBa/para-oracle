"""Launch sites whose wind fits on a day: on the launch's sectors, below the wind and gust limits.

For every SHV/FSVL launch with coordinates and readable wind sectors (launch_sites.py), the 10 m
wind and gusts of MeteoSwiss ICON-CH1/CH2 (`meteoswiss_icon_seamless`) at the launch's own
coordinates, hour by hour. An hour fits when the wind blows from one of the launch's sectors, the
mean wind is below `max_wind_kmh` and the gusts are below `max_gust_kmh`; a launch is proposed
when at least one hour in the pilot's time window fits. Only full hours between the launch's
sunrise and sunset count (sun.py). The checks run here, not in the LLM.

The default limits (30 km/h wind, 35 km/h gusts) and the hours (09:00-18:00) are team heuristics
(2026-11-05) that no experienced pilot has reviewed yet; the pilot can change them.

Cost: 3 variables of one model, 1 call per launch, so about 185 for all of Switzerland, cached for
CACHE_SECONDS. Spends from the agent's budget (`agent_free_at`).

Every search draws its launches on the chat's map: the tool result carries an AG-UI CUSTOM event
(MAP_EVENT) with the launches and their coordinates from the data, not from the LLM, which the
frontend's map listens for. `show_launch_sites_on_map` redraws a result, or only some of its launches.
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
from ..launch_sites import KINDS, LaunchSite, in_sector
from ..regions import resolve_region
from ..sun import sun_times
from ..open_meteo_calls import AGENT_DAILY_CALLS, CHUNK_SIZE, CallLedger, agent_free_at, wait_for_minute
from ..wind import FIRST_HOUR, FORECAST_URL, LAST_HOUR, NOT_SENT, SWISS, TIMEOUT, USER_AGENT, utc_day, utc_iso
from .wind_near_ground import CACHE_SECONDS, FORECAST_DAYS, MAX_DAYS_AHEAD, check_locations

log = logging.getLogger(__name__)

MODEL = "meteoswiss_icon_seamless"
VARIABLES = ("wind_speed_10m", "wind_direction_10m", "wind_gusts_10m")
MAX_WIND_KMH = 30.0
MAX_GUST_KMH = 35.0
FROM_HOUR, TO_HOUR = 9, 18
"""Team heuristics (2026-11-05), not reviewed by an experienced pilot: the defaults the pilot can change."""
RADIUS_KM = 25.0
"""Default radius around a place (`near`), in km straight-line: team assumption (2026-11-05)."""
MAX_RADIUS_KM = 200.0
MAP_EVENT = "launch_sites"
"""The AG-UI CUSTOM event name the frontend's map listens for (app/frontend, launch-sites.ts)."""
SELECT_EVENT = "launch_site_selected"
"""Selects one launch in the trip panel and on the map: the one the pilot has decided on."""
KEEP_RESULTS = 20
AIRSPACE_DETAIL = 10
"""The agent gets every airspace warning for the best proposed launches; for the others the danger
warnings and counts (the map has all). Keeps a Switzerland-wide result from doubling in size."""
"""Finder results kept for `show_launch_sites_on_map`, newest last."""
SOURCE = (
    "Open-Meteo.com (CC BY 4.0), MeteoSwiss ICON-CH1/CH2 10 m wind; launch sites: SHV/FSVL Infotafeln; "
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
        "hourly": ",".join(VARIABLES),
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
    ) -> None:
        self.sites = sites
        self.airspace = airspace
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

    async def entries(self, sites: list[LaunchSite]) -> dict[str, Entry]:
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

        proposed, rejected = [], []
        # The map's hours (its time bar runs FIRST_HOUR-LAST_HOUR): per launch [wind, from, gusts, fits,
        # why not] (the reasons of hour_failures, plus "outside_hours" outside the searched hours).
        map_hours: list[str] = []
        hourly: dict[str, list[list[Any]]] = {}
        for site in checkable:
            fits, reasons = [], {"wind_direction": 0, "wind_speed": 0, "gusts": 0, "no_data": 0, "dark": 0}
            sunrise, sunset = sun_times(site.lat, site.lon, day)
            hours = site_hours(entries[site.id].location, day, min(from_hour, FIRST_HOUR), max(to_hour, LAST_HOUR))
            if not map_hours:  # the same hours for every launch
                map_hours = [at.isoformat() for hour, at, *_ in hours if FIRST_HOUR <= hour <= LAST_HOUR]
            site_hourly = []
            for hour, at, speed, direction, gust in hours:
                failing = hour_failures(site, at, speed, direction, gust, sunrise, sunset, max_wind_kmh, max_gust_kmh)
                in_window = from_hour <= hour <= to_hour
                if FIRST_HOUR <= hour <= LAST_HOUR:
                    reasons_now = failing if in_window else ["outside_hours", *failing]
                    site_hourly.append([speed, direction, gust, not reasons_now, reasons_now])
                if not in_window:
                    continue
                for reason in failing:
                    reasons[reason] += 1
                if not failing:
                    fits.append((hour, speed, direction, gust))
            hourly[site.id] = site_hourly
            daylight = f"{sunrise.astimezone(SWISS):%H:%M}-{sunset.astimezone(SWISS):%H:%M}"
            if fits:
                proposed.append(
                    {
                        **describe(site),
                        "daylight": daylight,
                        "hours_that_fit": windows([f[0] for f in fits]),
                        "wind_kmh_max": round(max(f[1] for f in fits), 1),
                        "gust_kmh_max": round(max(f[3] for f in fits), 1),
                        "wind_from_deg": direction_range([f[2] for f in fits]),
                    }
                )
            else:
                rejected.append(
                    {**describe(site), "daylight": daylight, "hours_failing": {k: v for k, v in reasons.items() if v}}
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
            "not_proposed_count": len(rejected),
            "not_checked": [{**describe(s, sectors=False), "why": s.problem} for s in wanted if s.problem],
            "notes": [
                "Model wind 10 m above ground at the launch's coordinates (ICON-CH1 ~1 km for ~33 h, then ICON-CH2 "
                "~2 km): valley wind, thermals, lee and föhn on site can differ.",
                "Sunrise and sunset assume a flat horizon: below a ridge or in a valley the sun comes later and "
                "goes earlier.",
                "Wind and airspace are checked: not rain, thunderstorms, clouds, föhn or the landing. "
                "NOTAMs outside the DABS are not seen.",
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
        result["proposed"] = [p if i < AIRSPACE_DETAIL else brief_airspace(p) for i, p in enumerate(proposed)]
        return result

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
        return {
            "result_id": result_id,
            "date": stored["date"],
            # Swiss local hours; each launch's `hourly` holds [wind km/h, from deg, gusts km/h, fits, why not].
            "hours": stored["map_hours"],
            "hours_local": stored["hours_local"],
            "limits": {k: stored["limits"][k] for k in ("wind_kmh_below", "gusts_kmh_below")},
            "fetched_at": stored["fetched_at"],
            "source": stored["source"],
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
    return out


def site_hours(
    location: dict, day: date, from_hour: int, to_hour: int
) -> list[tuple[int, datetime, float | None, float | None, float | None]]:
    """(Swiss hour, its time, wind km/h, from degrees, gusts km/h) for the hours of `day` in the window."""
    hourly = location["hourly"]
    out = []
    for i, unix in enumerate(hourly["time"]):
        local = datetime.fromtimestamp(unix, SWISS)
        if local.date() == day and from_hour <= local.hour <= to_hour:
            out.append(
                (local.hour, local, hourly["wind_speed_10m"][i], hourly["wind_direction_10m"][i], hourly["wind_gusts_10m"][i])
            )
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
        Swiss time. Only full hours between each launch's sunrise and sunset count, whatever
        the window. Checks all of Switzerland unless `region`, `near` or `area` narrow it (they
        combine); needs no coordinates.

        Returns the proposed launches (with coordinates, the hours that fit, and the strongest
        wind and gusts in those hours), how many were not proposed, and the launches that could
        not be checked and why. Each launch has its canton and municipality, and with `near`
        its distance. With a filter, also each launch not proposed and how many hours
        failed on direction, wind, gusts or darkness. Each proposed launch also has `airspace`:
        the ceiling over it and `warnings` (level danger, caution or info) about airspace and DABS
        activations over the launch and within 5 km; `airspace` at the top level gives the DABS
        used and the nationwide DABS items. The checked launches are drawn on the map
        beside the chat by themselves: those that fit in green, the others in grey.

        Costs 1 of the agent's Open-Meteo calls per launch not cached (all of Switzerland: ~185).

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

    async def select_launch_site(result_id: str, site_id: str) -> ToolReturn | dict[str, Any]:
        """Select the launch the pilot has decided on, or wants to know more about, in the trip
        panel and on the map beside the chat. The panel then shows only that launch and the trip
        to it, instead of the list of all launches, and the map opens its details. Call it as soon
        as the pilot picks one launch ("let's go to Heimatt", "tell me about Niesen").

        Args:
            result_id: The `result_id` of the `find_launch_sites` result the launch is in.
            site_id: The launch's `site_id` from that result.
        """
        try:
            sites = store.map_payload(result_id, [site_id])["sites"]
        except ValueError as error:
            return {"error": f"Invalid request: {error}."}
        return ToolReturn(
            return_value={"selected": sites[0]["name"], "shown_in_trip_panel": True},
            metadata=CustomEvent(
                type=EventType.CUSTOM,
                name=SELECT_EVENT,
                value={"result_id": result_id.strip(), "site_id": site_id},
            ),
        )

    return [find_launch_sites, show_launch_sites_on_map, select_launch_site]
