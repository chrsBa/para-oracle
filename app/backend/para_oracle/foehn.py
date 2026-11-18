"""Föhn risk for a day, from three signals in the forecast (data-sources.md §5).

1. The pressure difference Lugano minus Zurich-Kloten (`pressure_msl`, MeteoSwiss ICON-CH1/CH2):
   positive pushes air from south to north (south föhn), negative the other way (north föhn).
2. Strong wind along the föhn axes: 10 m wind in the valleys the föhn falls into (Urseren, Reuss,
   Linth, Rhine, Hasli; for north föhn Leventina, Riviera, Misox, Lugano), blowing down the valley.
3. A south (or north) stream over the main Alpine ridge: 700 hPa wind (~3,100 m) at the Gotthard
   from DWD ICON (`icon_seamless`; MeteoSwiss's ICON has 10 m only).

Scoring per hour and side: the gradient gives 2 points at >= GRADIENT_STRONG_HPA, 1 at
>= GRADIENT_WEAK_HPA; the valley wind and the stream aloft 1 each. 3 or more is "likely", 2
"possible". The gradient alone at 4 hPa is only "possible": the SHV warns that föhn-protected sites
are flown well above 4 hPa, and wind in the axis or aloft is what makes it likely. All thresholds,
valleys and sectors are team heuristics (2026-11-11), not reviewed by an experienced pilot.

The result never fails a launch (team decision, 2026-11-11): the search card shows a banner, and
each launch on the side the föhn falls on carries a warning. The SHV also warns that föhn has broken
through at under 4 hPa, so no level here means "no föhn": it means these signals don't show it.

Which side a launch is on comes from its canton, district and municipality (SIDE_* below): the
south side drains to the Po or the Adige, the Engadin is inner-Alpine and counts for both, and a
launch without a known canton counts for both too.

Cost: 11 locations with 4 variables of one model (1 Open-Meteo call each) and 1 with 2 variables:
12 calls per refresh, cached for CACHE_SECONDS, from the agent's budget.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

import httpx2

from .launch_sites import LaunchSite, in_sector
from .open_meteo_calls import AGENT_DAILY_CALLS, CallLedger, agent_free_at, wait_for_minute
from .wind import FORECAST_URL, NOT_SENT, SWISS, TIMEOUT, USER_AGENT, utc_day, utc_iso
from .tools.wind_near_ground import CACHE_SECONDS, FORECAST_DAYS, check_locations

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Station:
    name: str
    lat: float
    lon: float
    sector: tuple[float, float]
    """Clockwise [from, to] of a föhn wind blowing down this valley."""


LUGANO = (46.004, 8.960)
ZURICH = (47.480, 8.536)
"""The DHV/SHV gradient's two places (Lugano, Zurich-Kloten)."""
SOUTH_AXIS = (
    Station("Andermatt (Urseren)", 46.634, 8.594, (180.0, 270.0)),
    Station("Altdorf (Reuss valley)", 46.880, 8.640, (135.0, 225.0)),
    Station("Glarus (Linth valley)", 47.040, 9.068, (135.0, 225.0)),
    Station("Chur (Rhine valley)", 46.853, 9.529, (157.5, 247.5)),
    Station("Bad Ragaz (Rhine valley)", 47.006, 9.502, (157.5, 247.5)),
    Station("Meiringen (Hasli valley)", 46.727, 8.188, (90.0, 180.0)),
)
NORTH_AXIS = (
    Station("Airolo (Leventina)", 46.528, 8.611, (247.5, 22.5)),
    Station("Biasca (Riviera)", 46.358, 8.970, (315.0, 45.0)),
    Station("Roveredo (Misox)", 46.236, 9.124, (337.5, 67.5)),
    Station("Lugano", *LUGANO, (315.0, 45.0)),
)
"""Team heuristics (2026-11-11): the valleys and the directions a föhn blows down them. Airolo
includes W: north föhn also comes down the Bedretto valley."""
RIDGE = ("Gotthard", 46.559, 8.562)
"""Where the stream over the main ridge is read."""
SOUTH_STREAM = (135.0, 247.5)
NORTH_STREAM = (292.5, 45.0)

GRADIENT_STRONG_HPA = 4.0
GRADIENT_WEAK_HPA = 2.0
"""The DHV's rule of thumb is 3-4 hPa, the SHV's reference 4 hPa; the north-föhn value (the same,
negative) has no source. Team heuristics (2026-11-11)."""
AXIS_GUST_KMH = 30.0
"""Model gusts down a föhn valley from this strength count. Team heuristic (2026-11-11): the
model smooths valley gusts (ICON-CH1 at Airolo gave 33-37 km/h with a 14 hPa north-föhn gradient on
2026-11-13). Up-valley daytime wind blows the other way, so the sectors keep it out."""
STREAM_KMH = 40.0
"""700 hPa wind from the föhn side from this strength counts. Team heuristic (2026-11-11)."""
LIKELY_POINTS, POSSIBLE_POINTS = 3, 2

SURFACE_MODEL = "meteoswiss_icon_seamless"
SURFACE_VARIABLES = ("pressure_msl", "wind_speed_10m", "wind_direction_10m", "wind_gusts_10m")
ALOFT_MODEL = "icon_seamless"
ALOFT_VARIABLES = ("wind_speed_700hPa", "wind_direction_700hPa")
SURFACE_POINTS = (ZURICH, *((s.lat, s.lon) for s in (*SOUTH_AXIS, *NORTH_AXIS)))
"""Lugano is in NORTH_AXIS, so its pressure comes with it."""
CALLS = len(SURFACE_POINTS) + 1

SOURCE = (
    "Föhn: Open-Meteo.com (CC BY 4.0): MeteoSwiss ICON-CH1/CH2 pressure and 10 m wind, DWD ICON 700 hPa wind"
)
CAVEAT = (
    "The föhn check is a rule of thumb, not a forecast of föhn: föhn has broken through with less than "
    "4 hPa and with no warning here, and föhn-protected launches are flown with more (SHV, \"Schwer "
    "erkennbare Föhnlagen\"). Check the MeteoSwiss föhn bulletin and the live wind at the launch."
)

# --- Sides of the Alps ---------------------------------------------------------------------------

SIDE_SOUTH_CANTONS = frozenset({"TI"})
SIDE_SOUTH_DISTRICTS = frozenset({"Moesa", "Bernina"})
SIDE_SOUTH_MUNICIPALITIES = frozenset({"Bregaglia", "Val Müstair", "Simplon", "Zwischbergen"})
SIDE_INNER_DISTRICTS = frozenset({"Maloja", "Engiadina Bassa/Val Müstair"})
"""The Engadin: south föhn spills over the Maloja and Bernina, north föhn over the Flüela. Its
south-side municipalities are in SIDE_SOUTH_MUNICIPALITIES and win."""
AFFECTS = {
    "south": "launches north of the main Alpine ridge and in the Engadin",
    "north": "launches south of the main Alpine ridge (Ticino, Misox, Bregaglia, Val Müstair, Simplon "
    "south) and in the Engadin",
}


def side_of(site: LaunchSite) -> str:
    """"north", "south", "inner" (the Engadin) or "unknown" (no canton)."""
    if site.municipality in SIDE_SOUTH_MUNICIPALITIES:
        return "south"
    if site.canton in SIDE_SOUTH_CANTONS or site.district in SIDE_SOUTH_DISTRICTS:
        return "south"
    if site.district in SIDE_INNER_DISTRICTS:
        return "inner"
    return "north" if site.canton else "unknown"


def exposed_to(site: LaunchSite, foehn: str) -> bool:
    """Whether a south ("south") or north ("north") föhn falls on the launch's side."""
    side = side_of(site)
    return side in ("inner", "unknown") or side == ("north" if foehn == "south" else "south")


# --- Scoring -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Hour:
    """One hour's signals for one föhn direction."""

    at: datetime
    """Swiss local time."""
    gradient_hpa: float | None
    """Lugano minus Zurich, signed for this direction: positive pushes the föhn's way."""
    axis: tuple[str, ...]
    """Valleys with a föhn wind."""
    stream: tuple[float, float] | None
    """700 hPa (from deg, km/h) when it blows from the föhn side at STREAM_KMH or more."""

    @property
    def points(self) -> int:
        g = self.gradient_hpa or 0
        return (2 if g >= GRADIENT_STRONG_HPA else 1 if g >= GRADIENT_WEAK_HPA else 0) + bool(self.axis) + bool(self.stream)

    @property
    def level(self) -> str | None:
        return "likely" if self.points >= LIKELY_POINTS else "possible" if self.points >= POSSIBLE_POINTS else None


def hours_of(locations: list[dict], aloft: dict, day: date, from_hour: int, to_hour: int, foehn: str) -> list[Hour]:
    """The hours of `day` from `from_hour` to `to_hour` (Swiss time) for south or north föhn.
    `locations` are SURFACE_POINTS' answers in order, `aloft` the ridge's."""
    zurich, *axes = locations
    stations = dict(zip((*SOUTH_AXIS, *NORTH_AXIS), axes, strict=True))
    lugano = stations[NORTH_AXIS[-1]]
    axis = SOUTH_AXIS if foehn == "south" else NORTH_AXIS
    stream_sector = SOUTH_STREAM if foehn == "south" else NORTH_STREAM
    sign = 1 if foehn == "south" else -1
    aloft_at = {t: i for i, t in enumerate(aloft["hourly"]["time"])}
    out = []
    for i, unix in enumerate(zurich["hourly"]["time"]):
        at = datetime.fromtimestamp(unix, SWISS)
        if at.date() != day or not from_hour <= at.hour <= to_hour:
            continue
        p_lug, p_zrh = lugano["hourly"]["pressure_msl"][i], zurich["hourly"]["pressure_msl"][i]
        gradient = None if p_lug is None or p_zrh is None else sign * (p_lug - p_zrh)
        windy = []
        for station in axis:
            hourly = stations[station]["hourly"]
            direction, gust = hourly["wind_direction_10m"][i], hourly["wind_gusts_10m"][i]
            if direction is not None and gust is not None and gust >= AXIS_GUST_KMH and in_sector(direction, station.sector):
                windy.append(station.name)
        stream = None
        j = aloft_at.get(unix)
        if j is not None:
            direction, speed = aloft["hourly"]["wind_direction_700hPa"][j], aloft["hourly"]["wind_speed_700hPa"][j]
            if direction is not None and speed is not None and speed >= STREAM_KMH and in_sector(direction, stream_sector):
                stream = (direction, speed)
        out.append(Hour(at, gradient, tuple(windy), stream))
    return out


def summarise(hours: list[Hour], foehn: str) -> dict[str, Any]:
    """One föhn direction's day: its worst level, the hours at each level and the evidence."""
    flagged = [h for h in hours if h.level]
    level = "likely" if any(h.level == "likely" for h in flagged) else "possible" if flagged else None
    gradients = [h.gradient_hpa for h in hours if h.gradient_hpa is not None]
    streams = [h.stream for h in hours if h.stream]
    out: dict[str, Any] = {
        "foehn": f"{foehn} föhn",
        "level": level,
        "affects": AFFECTS[foehn],
        "gradient_hpa_max": round(max(gradients), 1) if gradients else None,
        "gradient": "Lugano minus Zurich" if foehn == "south" else "Zurich minus Lugano",
    }
    if level:
        out["hours_likely"] = _windows([h.at.hour for h in flagged if h.level == "likely"])
        out["hours_possible"] = _windows([h.at.hour for h in flagged if h.level == "possible"])
        out["valleys_with_foehn_wind"] = sorted({name for h in flagged for name in h.axis})
        if streams:
            direction, speed = max(streams, key=lambda s: s[1])
            out["stream_700hpa_max"] = f"{speed:.0f} km/h from {direction:.0f}° over the {RIDGE[0]}"
    return out


def _windows(hours: list[int]) -> list[str]:
    """Consecutive hours as "10:00-13:00" windows (as tools.launch_sites.windows)."""
    out: list[str] = []
    for hour in sorted(hours):
        if out and int(out[-1][-5:-3]) == hour - 1:
            out[-1] = f"{out[-1][:5]}-{hour:02d}:00"
        else:
            out.append(f"{hour:02d}:00")
    return out


# --- Fetching ------------------------------------------------------------------------------------


class FoehnUnavailable(Exception):
    """The föhn signals can't be had now; the message says why, for the agent to pass on."""


async def post_forecast(model: str, variables: tuple[str, ...], points: list[tuple[float, float]], first_day: date) -> Any:
    """One request, without retries: a retry could charge it twice."""
    form = {
        "latitude": ",".join(f"{lat:.3f}" for lat, _ in points),
        "longitude": ",".join(f"{lon:.3f}" for _, lon in points),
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
class Signals:
    surface: list[dict]
    aloft: dict
    fetched_at: float


class FoehnStore:
    """The föhn signals for the next days, cached for CACHE_SECONDS, within the agent's budget."""

    def __init__(
        self,
        ledger: CallLedger,
        *,
        send: Callable[[str, tuple[str, ...], list[tuple[float, float]], date], Awaitable[Any]] = post_forecast,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.time,
        budget: int = AGENT_DAILY_CALLS,
    ) -> None:
        self.ledger = ledger
        self._send = send
        self._sleep = sleep
        self.clock = clock
        self.budget = budget
        self._signals: Signals | None = None
        self._lock = asyncio.Lock()

    async def day(self, day: date, from_hour: int, to_hour: int) -> dict[str, Any]:
        """The day's föhn risk for the hours `from_hour`-`to_hour` (Swiss time), for the agent and
        the search card: the worst `level` and one entry per direction."""
        signals = await self._current()
        sides = [
            summarise(hours_of(signals.surface, signals.aloft, day, from_hour, to_hour, foehn), foehn)
            for foehn in ("south", "north")
        ]
        levels = [s["level"] for s in sides]
        return {
            "level": "likely" if "likely" in levels else "possible" if "possible" in levels else None,
            "hours_local": f"{from_hour:02d}:00-{to_hour:02d}:00",
            "sides": sides,
            "rules": f"per hour: Lugano-Zurich gradient >= {GRADIENT_STRONG_HPA:g} hPa 2 points, >= "
            f"{GRADIENT_WEAK_HPA:g} hPa 1; gusts >= {AXIS_GUST_KMH:g} km/h down a föhn valley 1; 700 hPa wind "
            f">= {STREAM_KMH:g} km/h from the föhn side over the {RIDGE[0]} 1; {LIKELY_POINTS}+ likely, "
            f"{POSSIBLE_POINTS} possible (team heuristics, not reviewed by an experienced pilot)",
            "caveat": CAVEAT,
            "fetched_at": utc_iso(signals.fetched_at),
            "source": SOURCE,
        }

    async def _current(self) -> Signals:
        async with self._lock:
            now = self.clock()
            if self._signals is not None and now - self._signals.fetched_at < CACHE_SECONDS:
                return self._signals
            free_at = agent_free_at(self.ledger, CALLS, self.budget)
            if free_at is not None:
                raise FoehnUnavailable(f"The agent's Open-Meteo budget allows the föhn check again at {utc_iso(free_at)}.")
            first_day = utc_day(now)
            surface = await self._fetch(SURFACE_MODEL, SURFACE_VARIABLES, list(SURFACE_POINTS), first_day)
            aloft = await self._fetch(ALOFT_MODEL, ALOFT_VARIABLES, [RIDGE[1:]], first_day)
            if any(location["hourly"]["time"] != surface[0]["hourly"]["time"] for location in surface):
                raise FoehnUnavailable("Open-Meteo sent different hours for the föhn places. Try again later.")
            self._signals = Signals(surface, aloft[0], self.clock())
            return self._signals

    async def _fetch(self, model: str, variables: tuple[str, ...], points: list[tuple[float, float]], first_day: date) -> list[dict]:
        async with self.ledger.lock:
            await wait_for_minute(self.ledger, self._sleep)
            # As in wind.py: an error answer costs one call, and so (to be safe) does a request
            # that never left; without an answer the server may have charged it in full.
            calls = len(points)
            try:
                raw = await self._send(model, variables, points, first_day)
            except httpx2.HTTPError as error:
                if isinstance(error, (httpx2.HTTPStatusError, *NOT_SENT)):
                    calls = 1
                log.warning("Open-Meteo föhn signals failed: %s", error)
                raise FoehnUnavailable("Open-Meteo didn't answer. Try again in a minute.") from None
            finally:
                self.ledger.add(calls, "agent")
        try:
            return check_locations(raw, len(points), variables)
        except ValueError as error:
            log.warning("Open-Meteo föhn answer rejected: %s", error)
            raise FoehnUnavailable("Open-Meteo sent an answer we can't read. Try again later.") from None
