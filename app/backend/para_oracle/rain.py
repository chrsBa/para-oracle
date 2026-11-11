"""Rain and thunderstorms at the launch sites from MeteoSwiss's local forecasts (open data,
data-sources.md §4.2).

MeteoSwiss publishes an hourly point forecast for ~5,800 points: weather stations, postcode
centres and mountain POIs (collection `ch.meteoschweiz.ogd-local-forecasting` on the FSDI STAC
API). Every run is one CSV per parameter for all points (~30 MB, `point_id;point_type_id;Date;
value`, UTC times, Latin-1). We use three:

- `rre150h0`: precipitation, hourly total in mm, for the hour up to the timestamp;
- `rp0003i0`: probability of precipitation in the 3 hours up to the timestamp, %;
- `jww003i0`: MeteoSwiss's weather symbol for the 3 hours up to the timestamp. THUNDER_SYMBOLS
  are the ones with thunderstorms.

Unlike Open-Meteo, the files have no call limit, so they spare the agent's Open-Meteo budget. The
terms forbid re-downloading the same content at high frequency, so the backend downloads a run
once (kept in `cache/meteoswiss-rain/`, which also survives restarts) and asks the STAC API for a
newer run at most every REFRESH_SECONDS. MeteoSwiss runs hourly.

Each launch takes the forecast of its nearest point (straight line, at most MAX_POINT_KM away),
whatever its type and height. An hour at a launch counts as rainy when the forecast for the hour
before or after its full hour reaches RAIN_MM or RAIN_PROBABILITY_PCT: the cautious reading of
an hourly check at hh:00. An hour has a thunderstorm risk when any 3-hour symbol that includes
it is a thunderstorm symbol, so a storm up to 2 hours later already counts: the pilot needs time
to fly and land, and storms often come early. The thresholds and that margin are team heuristics
(2026-11-11), not reviewed by an experienced pilot.
"""

import asyncio
import logging
import math
import re
import time
from array import array
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx2

from .geocode import distance_km

log = logging.getLogger(__name__)

STAC_ITEMS_URL = "https://data.geo.admin.ch/api/stac/v1/collections/ch.meteoschweiz.ogd-local-forecasting/items"
POINTS_URL = "https://data.geo.admin.ch/ch.meteoschweiz.ogd-local-forecasting/ogd-local-forecasting_meta_point.csv"
USER_AGENT = "para-oracle/0.1 (UZH seminar prototype)"
TIMEOUT = httpx2.Timeout(60.0, connect=10.0)
PARAMETERS = ("rre150h0", "rp0003i0", "jww003i0")
"""Hourly precipitation (mm), 3-hour precipitation probability (%) and 3-hour weather symbol."""
THUNDER_SYMBOLS = frozenset({12, 13, 23, 24, 25, 36, 37, 38, 39, 40, 41, 42}) | frozenset(
    {112, 113, 123, 124, 125, 136, 137, 138, 139, 140, 141, 142}
)
"""Weather symbols whose German text has "gewitterhaft" or "Gewitter" (thunderstorms), day (1-42)
and night (101-142), in MeteoSwiss's symbol table (2022-02-14-Wetter-Icons-inkl-beschreibung-v1-
an-website.xlsx, linked from https://www.meteoswiss.admin.ch/weather/weather-and-climate-from-a-to-z/
weather-symbols.html; read 2026-11-11). Its English texts for the night symbols are shifted, so the
German ones decide."""
RAIN_MM = 0.1
RAIN_PROBABILITY_PCT = 50
"""Team heuristics (2026-11-11), not reviewed by an experienced pilot: an hour with this much rain
or this probability of rain doesn't fit. 0.1 mm is the smallest amount the files give."""
MAX_POINT_KM = 10.0
"""Team assumption (2026-11-11): a farther forecast point says too little about the launch."""
REFRESH_SECONDS = 3600
"""How often to look for a newer run."""
STALE_SECONDS = 6 * 3600
"""If MeteoSwiss doesn't answer, a run up to this old is still used."""
POINTS_SECONDS = 7 * 24 * 3600
"""The point list changes rarely (last on 2026-10-28)."""
SOURCE = "Source: MeteoSwiss, local forecasts (open data, CC BY 4.0)"
POINT_TYPES = {"1": "weather station", "2": "postcode", "3": "mountain"}
RUN_FILE = re.compile(r"^vnut12\.lssw\.(\d{12})\.(\w+)\.csv$")


class RainUnavailable(Exception):
    """The rain forecast can't be had now; the message says why, for the agent to pass on."""


@dataclass(frozen=True)
class RainPoint:
    id: int
    name: str
    kind: str
    height_m: float | None
    lat: float
    lon: float


@dataclass(frozen=True)
class Series:
    """One parameter: hourly values per point from `start` (unix seconds), NaN where missing."""

    start: int
    values: dict[int, array]

    def at(self, point_id: int, unix: int) -> float | None:
        values = self.values.get(point_id)
        index, rest = divmod(unix - self.start, 3600)
        if values is None or rest or not 0 <= index < len(values) or math.isnan(values[index]):
            return None
        return values[index]


@dataclass(frozen=True)
class RainForecast:
    run: datetime
    """The run's time, UTC."""
    checked_at: float
    """When the STAC API last said this is the newest run, or when it was loaded."""
    points: list[RainPoint]
    rain_mm: Series
    probability: Series
    symbol: Series

    def nearest(self, lat: float, lon: float) -> tuple[RainPoint, float] | None:
        """The nearest point and its distance in km, or None beyond MAX_POINT_KM."""
        scale = math.cos(math.radians(lat)) ** 2
        point = min(self.points, key=lambda p: (p.lat - lat) ** 2 + scale * (p.lon - lon) ** 2)
        km = distance_km(lat, lon, point.lat, point.lon)
        return (point, km) if km <= MAX_POINT_KM else None

    def hour(self, point_id: int, at: datetime) -> tuple[float | None, float | None]:
        """(mm, %) for the full hour `at`: the larger value of the hours before and after it, None
        when both are missing."""
        unix = int(at.timestamp())
        out = []
        for series in (self.rain_mm, self.probability):
            values = [v for v in (series.at(point_id, unix), series.at(point_id, unix + 3600)) if v is not None]
            out.append(max(values) if values else None)
        return out[0], out[1]


    def thundery(self, point_id: int, at: datetime) -> bool | None:
        """Whether a 3-hour symbol that includes the full hour `at` is a thunderstorm symbol:
        those at the next 3 full hours. None when all three are missing."""
        unix = int(at.timestamp())
        symbols = [self.symbol.at(point_id, unix + h * 3600) for h in (1, 2, 3)]
        known = [int(s) for s in symbols if s is not None]
        return any(s in THUNDER_SYMBOLS for s in known) if known else None


def is_rainy(rain_mm: float | None, probability: float | None) -> bool | None:
    """Whether an hour doesn't fit for rain; None when neither value is known."""
    if rain_mm is None and probability is None:
        return None
    return (rain_mm or 0) >= RAIN_MM or (probability or 0) >= RAIN_PROBABILITY_PCT


def parse_points(text: str) -> list[RainPoint]:
    lines = text.splitlines()
    header = lines[0].split(";")
    col = {name: i for i, name in enumerate(header)}
    points = []
    for line in lines[1:]:
        if not line.strip():
            continue
        f = line.split(";")
        height = f[col["point_height_masl"]]
        points.append(
            RainPoint(
                id=int(f[col["point_id"]]),
                name=f[col["point_name"]],
                kind=POINT_TYPES.get(f[col["point_type_id"]], "point"),
                height_m=float(height) if height else None,
                lat=float(f[col["point_coordinates_wgs84_lat"]]),
                lon=float(f[col["point_coordinates_wgs84_lon"]]),
            )
        )
    if not points:
        raise ValueError("the point list is empty")
    return points


def parse_series(text: str, parameter: str) -> Series:
    """One parameter file. Times are UTC "YYYYMMDDHHMM"; each point's hours may start later than
    the file's first line, never earlier."""
    lines = iter(text.splitlines())
    header = next(lines, "").strip()
    if header != f"point_id;point_type_id;Date;{parameter}":
        raise ValueError(f"unexpected header {header[:80]!r}")
    start: int | None = None
    values: dict[int, array] = {}
    times: dict[str, int] = {}  # a run has ~220 distinct times; strptime per line would take seconds
    for line in lines:
        if not line:
            continue
        point, _, stamp, value = line.split(";")
        unix = times.get(stamp)
        if unix is None:
            unix = times[stamp] = int(datetime.strptime(stamp, "%Y%m%d%H%M").replace(tzinfo=UTC).timestamp())
        if start is None:
            start = unix
        index, rest = divmod(unix - start, 3600)
        if rest or index < 0:
            raise ValueError(f"time {stamp} is off the hourly axis from the first line")
        row = values.setdefault(int(point), array("d"))
        if index >= len(row):
            row.extend([math.nan] * (index + 1 - len(row)))
        row[index] = float(value) if value else math.nan
    if start is None:
        raise ValueError("no data lines")
    return Series(start, values)


async def get_text(url: str) -> str:
    async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        response = await client.get(url)
        response.raise_for_status()
        return response.content.decode("latin-1")


async def get_json(url: str) -> dict:
    async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        response = await client.get(url)
        if response.status_code == 404:
            return {}
        response.raise_for_status()
        return response.json()


def latest_run(item: dict) -> tuple[str, dict[str, str]] | None:
    """The newest run in a STAC item that has every parameter: ("YYYYMMDDHHMM", {parameter: url})."""
    runs: dict[str, dict[str, str]] = {}
    for name, asset in item.get("assets", {}).items():
        match = RUN_FILE.match(name)
        if match and match.group(2) in PARAMETERS:
            runs.setdefault(match.group(1), {})[match.group(2)] = asset["href"]
    complete = [run for run, urls in runs.items() if len(urls) == len(PARAMETERS)]
    return (max(complete), runs[max(complete)]) if complete else None


class RainStore:
    """The newest MeteoSwiss local forecast run, in memory and in `cache_dir`."""

    def __init__(self, cache_dir: Path, *, text=get_text, json=get_json, clock=time.time) -> None:
        self.cache_dir = cache_dir
        self._text = text
        self._json = json
        self.clock = clock
        self._forecast: RainForecast | None = None
        self._points: tuple[float, list[RainPoint]] | None = None
        """(fetched at, points)."""
        self._lock = asyncio.Lock()

    async def current(self) -> RainForecast:
        async with self._lock:
            now = self.clock()
            kept = self._forecast
            if kept is not None and now - kept.checked_at < REFRESH_SECONDS:
                return kept
            try:
                self._forecast = await self._load(now)
            except (httpx2.HTTPError, ValueError, KeyError, OSError) as error:
                log.warning("MeteoSwiss local forecast failed: %s", error)
                if kept is not None and now - kept.run.timestamp() < STALE_SECONDS:
                    # Ask again in a few minutes, not at once on every search.
                    self._forecast = replace(kept, checked_at=now - REFRESH_SECONDS + 300)
                    return self._forecast
                raise RainUnavailable("MeteoSwiss's rain forecast is unavailable right now.") from None
            return self._forecast

    async def _load(self, now: float) -> RainForecast:
        found = None
        today = datetime.fromtimestamp(now, UTC).date()
        for day in (today, today - timedelta(days=1)):  # items are UTC days; just after 00:00 the new one is empty
            found = latest_run(await self._json(f"{STAC_ITEMS_URL}/{day:%Y%m%d}-ch"))
            if found:
                break
        if not found:
            raise ValueError("no complete run in the last two days")
        run, urls = found
        run_time = datetime.strptime(run, "%Y%m%d%H%M").replace(tzinfo=UTC)
        kept = self._forecast
        if kept is not None and kept.run == run_time:
            return replace(kept, checked_at=now)
        points = await self._point_list(now)
        texts = [await self._file(f"{run}.{p}.csv", urls[p]) for p in PARAMETERS]
        series = await asyncio.to_thread(lambda: [parse_series(t, p) for t, p in zip(texts, PARAMETERS)])
        self._prune(run)
        return RainForecast(run_time, now, points, *series)

    async def _point_list(self, now: float) -> list[RainPoint]:
        """From the disk cache for POINTS_SECONDS, then downloaded again."""
        if self._points is not None and now - self._points[0] < POINTS_SECONDS:
            return self._points[1]
        path = self.cache_dir / "points.csv"
        if path.exists() and now - path.stat().st_mtime < POINTS_SECONDS:
            text, fetched_at = path.read_text(encoding="utf-8"), path.stat().st_mtime
        else:
            text, fetched_at = await self._text(POINTS_URL), now
            self._write(path, text)
        self._points = (fetched_at, parse_points(text))
        return self._points[1]

    async def _file(self, name: str, url: str) -> str:
        """A run's file, from the disk cache or downloaded once."""
        path = self.cache_dir / name
        if path.exists():
            return path.read_text(encoding="utf-8")
        text = await self._text(url)
        self._write(path, text)
        return text

    def _write(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)

    def _prune(self, run: str) -> None:
        """Drops the files of older runs."""
        for path in self.cache_dir.glob("*.csv"):
            match = re.match(r"^(\d{12})\.", path.name)
            if match and match.group(1) != run:
                path.unlink(missing_ok=True)

