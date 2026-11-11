"""Wind layer: MeteoSwiss ICON-CH1/ICON-CH2 10 m wind on a regular grid over Switzerland, via Open-Meteo.
The same request also brings the clouds (CLOUD_VARIABLES, for clouds.py): up to 10 variables
weigh 1 call per location, so they cost nothing more.

The base grid (757 points) costs 757 of Open-Meteo's weighted calls per fetch, one per location
(free tier: 600/min, 5,000/h, 10,000/day per IP). So the answer is cached in memory and on disk,
and fetched again only when MeteoSwiss has published a newer ICON-CH1 run, ~8 times a day.
Finer points for zoomed-in views come from wind_detail.py, on their own daily budget.
"""

import asyncio
import json
import logging
import math
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx2

from .open_meteo_calls import CHUNK_SIZE, KEEP_SECONDS, LEDGER_FILE, CallLedger, wait_for_minute

log = logging.getLogger(__name__)

SWISS = ZoneInfo("Europe/Zurich")

# --- Grid -------------------------------------------------------------------------------------

UNITS_PER_DEGREE = 40
"""Grid coordinates are integers in 0.025° units, so 0.2° steps never drift (0.1 + 0.2 != 0.3).
0.025° (~1.9 km E-W, 2.8 km N-S) is the finest spacing: the models' effective resolution is
several grid lengths (ICON-CH1 0.01°, ICON-CH2 0.02°), and we never interpolate."""
LEVEL_STEPS = (16, 8, 4, 2, 1)
"""Lattice step per level, in units: 0.4°, 0.2°, 0.1°, 0.05°, 0.025°."""
BASE_STEP = 8  # 0.2°, over the whole bbox
MASK_STEP = 4  # 0.1°, within 10 km of Switzerland
LAT_RANGE = (1832, 1912)  # 45.8° to 47.8°
LON_RANGE = (232, 424)  # 5.8° to 10.6°
MASK_FILE = Path(__file__).parent / "data" / "wind_mask_ch10km.json"


def level(lat_u: int, lon_u: int) -> int:
    """The coarsest level whose lattice holds the point."""
    return next(lvl for lvl, step in enumerate(LEVEL_STEPS) if lat_u % step == 0 and lon_u % step == 0)


@dataclass(frozen=True)
class GridPoint:
    lat: float
    lon: float
    lvl: int
    """Zoom level from which the map shows the point: 0 on the 0.4° lattice, 1 on the 0.2°,
    2 on the 0.1°, 3 on the 0.05° and 4 on the 0.025° lattice (from map zoom 7, 8, 9, 10)."""

    @property
    def units(self) -> tuple[int, int]:
        """(lat, lon) in lattice units, the point's exact identity."""
        return round(self.lat * UNITS_PER_DEGREE), round(self.lon * UNITS_PER_DEGREE)


def lattice_point(lat_u: int, lon_u: int) -> GridPoint:
    return GridPoint(
        lat=round(lat_u / UNITS_PER_DEGREE, 3), lon=round(lon_u / UNITS_PER_DEGREE, 3), lvl=level(lat_u, lon_u)
    )


def load_mask(path: Path = MASK_FILE) -> frozenset[tuple[int, int]]:
    """The 0.1° lattice points within 10 km of Switzerland, written by scripts/build_wind_mask.py
    (border © swisstopo). Read once at import; the backend never fetches the border itself."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("units_per_degree") != UNITS_PER_DEGREE:
        raise ValueError(f"{path} is not in 1/{UNITS_PER_DEGREE}° units; rerun build_wind_mask.py")
    return frozenset((lat_u, lon_u) for lat_u, lon_u in data["points"])


MASK = load_mask()


def grid_points() -> list[GridPoint]:
    """The base grid: the 0.2° lattice over the whole bbox, plus the 0.1° lattice within 10 km of
    Switzerland. South to north, then west to east; Open-Meteo answers in this order."""
    keys = set(MASK)
    for lat_u in range(LAT_RANGE[0], LAT_RANGE[1] + 1, BASE_STEP):
        for lon_u in range(LON_RANGE[0], LON_RANGE[1] + 1, BASE_STEP):
            keys.add((lat_u, lon_u))
    return [lattice_point(lat_u, lon_u) for lat_u, lon_u in sorted(keys)]


# --- Fetching ---------------------------------------------------------------------------------

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
# The forecast answer carries no run time; these files do, and fetching them is not counted.
META_URLS = {
    "ICON-CH1": "https://api.open-meteo.com/data/meteoswiss_icon_ch1/static/meta.json",
    "ICON-CH2": "https://api.open-meteo.com/data/meteoswiss_icon_ch2/static/meta.json",
}
VARIABLES = ("wind_speed_10m", "wind_direction_10m", "wind_gusts_10m")
CLOUD_VARIABLES = ("cloud_cover_low", "cloud_cover_mid", "cloud_cover_high", "cloud_base")
"""Optional in a snapshot: one fetched before the clouds were added still serves the wind, and
the next fetch brings them. Low is 800 hPa to the ground, mid 400-800 hPa, high above 400 hPa;
`cloud_base` is ICON-CH's CEILING (Open-Meteo source, MeteoSwissVariable.swift), in m above sea
level (see clouds.py)."""
USER_AGENT = "para-oracle/0.1 (UZH seminar prototype)"
TIMEOUT = httpx2.Timeout(60.0, connect=10.0)
ATTEMPTS = 3
BACKOFF_SECONDS = (1.0, 3.0)
"""Waits before the 2nd and 3rd attempt. Some requests timed out while we tested the API."""
FORECAST_DAYS = 7


def forecast_form(points: list[GridPoint], first_day: date) -> dict[str, str]:
    """Form fields for the grid request.

    POST, because a GET with hundreds of points hits HTTP 414. GMT with unix times, because
    `timezone=Europe/Zurich` applies one offset to the whole week and ignores DST changes.
    Explicit dates instead of `forecast_days`, which starts at 00:00 UTC of the day the request
    arrives: the chunks of one fetch must share one time axis even if midnight UTC falls between
    them (a start date that has just become yesterday is still served; checked 2026-11-02).
    """
    return {
        "latitude": ",".join(f"{p.lat:.3f}" for p in points),
        "longitude": ",".join(f"{p.lon:.3f}" for p in points),
        "hourly": ",".join((*VARIABLES, *CLOUD_VARIABLES)),
        "models": "meteoswiss_icon_seamless",
        "wind_speed_unit": "kmh",
        "timeformat": "unixtime",
        "timezone": "GMT",
        "start_date": first_day.isoformat(),
        "end_date": (first_day + timedelta(days=FORECAST_DAYS - 1)).isoformat(),
        "cell_selection": "nearest",
    }


def _retryable(error: Exception) -> bool:
    if isinstance(error, httpx2.HTTPStatusError):
        # Not 429: the limits are per minute, hour and day, so retrying seconds later only
        # keeps the IP blocked. WindStore waits as long as the server asks instead.
        return error.response.status_code >= 500
    return isinstance(error, httpx2.TransportError)


NOT_SENT = (httpx2.ConnectError, httpx2.ConnectTimeout)
"""No connection: the request never reached Open-Meteo, so it can't have been charged."""


def _retry_forecast(error: httpx2.HTTPError) -> bool:
    """Forecast requests are retried only where a retry can't double the cost: a 5xx (an error
    answer costs one call) or no connection. A read timeout is not retried: the server may still
    have finished and charged the whole chunk, and three tries of 599 locations would spend 1,797
    calls on nothing."""
    if isinstance(error, httpx2.HTTPStatusError):
        return error.response.status_code >= 500
    return isinstance(error, NOT_SENT)


async def _request_json(client: httpx2.AsyncClient, method: str, url: str, **kwargs: Any) -> Any:
    for attempt in range(ATTEMPTS):
        try:
            response = await client.request(method, url, **kwargs)
            response.raise_for_status()
            return response.json()
        except httpx2.HTTPError as error:
            if attempt == ATTEMPTS - 1 or not _retryable(error):
                raise
            log.warning("Open-Meteo %s failed (%s), retrying", url, error)
            await asyncio.sleep(BACKOFF_SECONDS[attempt])
    raise AssertionError("unreachable")


def _is_number(value: Any) -> bool:
    # bool is an int subclass; true/false in a wind array is a broken answer, not 1 and 0.
    # NaN and Infinity are valid in Python's json but not real wind values.
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def check_forecast(raw: Any, n_points: int) -> list[dict]:
    """Reject an answer of the wrong shape before it is cached and served for hours.

    Element types too: ISO strings instead of unix times would pass a length check, get saved,
    and then fail every request until the next run, even across restarts.
    """
    if not isinstance(raw, list) or len(raw) != n_points:
        raise ValueError(f"expected a list of {n_points} locations")
    if not all(isinstance(location, dict) and isinstance(location.get("hourly"), dict) for location in raw):
        raise ValueError("expected one object with hourly data per location")
    times = raw[0]["hourly"].get("time")
    if not isinstance(times, list) or not times:
        raise ValueError("location 0 has no hourly times")
    if not all(isinstance(t, int) and not isinstance(t, bool) for t in times):
        raise ValueError("hourly times are not unix seconds")
    for i, location in enumerate(raw):
        hourly = location["hourly"]
        if hourly.get("time") != times:
            raise ValueError(f"location {i} has different hourly times")
        for name in (*VARIABLES, *CLOUD_VARIABLES):
            values = hourly.get(name)
            if values is None and name in CLOUD_VARIABLES:
                continue
            if not isinstance(values, list) or len(values) != len(times):
                raise ValueError(f"location {i} lacks hourly {name}")
            if not all(value is None or _is_number(value) for value in values):
                raise ValueError(f"location {i} has a non-numeric {name}")
        if not all(_is_number(location.get(k)) for k in ("latitude", "longitude")):
            raise ValueError(f"location {i} lacks coordinates")
    return raw


RUN_FIELDS = ("last_run_initialisation_time", "last_run_availability_time")


def check_meta(meta: Any) -> dict | None:
    """A meta.json we can read run times from, or None (that model's run is then shown as unknown)."""
    if isinstance(meta, dict) and all(isinstance(meta.get(k), int) for k in RUN_FIELDS):
        return meta
    return None


async def _fetch_meta(client: httpx2.AsyncClient, model: str) -> dict | None:
    try:
        return check_meta(await _request_json(client, "GET", META_URLS[model]))
    except (httpx2.HTTPError, ValueError) as error:
        log.warning("Open-Meteo %s meta.json failed: %s", model, error)
        return None


async def fetch_metas() -> dict[str, dict | None]:
    """Both run descriptions, fetched in parallel; a model whose file fails is None."""
    async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        results = await asyncio.gather(*(_fetch_meta(client, model) for model in META_URLS))
    return dict(zip(META_URLS, results, strict=True))


async def post_forecast(points: list[GridPoint], first_day: date) -> Any:
    """One forecast request for at most CHUNK_SIZE points from `first_day` (UTC) on, without
    retries: `fetch_paced` retries, so that the call ledger sees every attempt."""
    async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        response = await client.post(FORECAST_URL, data=forecast_form(points, first_day))
        response.raise_for_status()
        return response.json()


Send = Callable[[list[GridPoint], date], Awaitable[Any]]
Sleep = Callable[[float], Awaitable[None]]


def utc_day(unix: float) -> date:
    return datetime.fromtimestamp(unix, UTC).date()


async def fetch_paced(
    points: list[GridPoint],
    send: Send,
    ledger: CallLedger,
    kind: str,
    sleep: Sleep = asyncio.sleep,
    *,
    first_day: date,
    attempts: int = ATTEMPTS,
) -> list[dict]:
    """Open-Meteo's answer for `points`, in request order, in chunks of at most CHUNK_SIZE
    locations, all from `first_day` (UTC) on. Each request is entered in `ledger` as `kind` and
    waits for the minute limit; a chunk is tried up to `attempts` times (see `_retry_forecast`)."""
    raw: list[dict] = []
    for start in range(0, len(points), CHUNK_SIZE):
        chunk = points[start : start + CHUNK_SIZE]
        raw.extend(await _send_chunk(chunk, send, ledger, kind, sleep, first_day, attempts))
    # Again as a whole: the chunks must share one time axis (one `first_day` makes sure of it).
    return check_forecast(raw, len(points))


async def _send_chunk(
    chunk: list[GridPoint], send: Send, ledger: CallLedger, kind: str, sleep: Sleep, first_day: date, attempts: int
) -> list[dict]:
    for attempt in range(attempts):
        async with ledger.lock:
            await wait_for_minute(ledger, sleep)
            # Counted in full unless Open-Meteo answered with an error, which costs one call, or the
            # request never left (counted as one, to be safe): without an answer (read timeout,
            # cancelled) the server may still have finished and charged it.
            calls = len(chunk)
            try:
                return check_forecast(await send(chunk, first_day), len(chunk))
            except httpx2.HTTPError as error:
                if isinstance(error, (httpx2.HTTPStatusError, *NOT_SENT)):
                    calls = 1
                if attempt == attempts - 1 or not _retry_forecast(error):
                    raise
                log.warning("Open-Meteo forecast failed (%s), retrying", error)
            finally:
                ledger.add(calls, kind)
        await sleep(BACKOFF_SECONDS[attempt])
    raise AssertionError("unreachable")


# --- Cache ------------------------------------------------------------------------------------

META_INTERVAL = 600
"""Seconds between meta.json checks."""
SETTLE_SECONDS = 600
"""Open-Meteo's servers are eventually consistent: a run counts as usable 10 min after it is."""
RETRY_AFTER_FAILURE = 60
MAX_RETRY_WAIT = 1800
# A 429 waits for its Retry-After, but never longer than this.
MAX_RATE_LIMIT_WAIT = 7200
"""After a failed refresh, answer from the cache (or 503) instead of retrying per request: 60 s,
doubled per failure in a row up to 30 min, so an Open-Meteo outage isn't hammered."""
META_DEADLINE = 20.0
GRID_DEADLINE = 180.0
"""Seconds for the whole meta / grid fetch, retries and a minute-limit wait included. httpx's
read timeout is per read, so a server that sends a byte now and then would otherwise hold a cold
start forever."""
FALLBACK_MAX_AGE = 6 * 3600
"""Without any meta.json we cannot see new runs; refetch after one ICON-CH2 interval instead."""
CH2_ALONE_MAX_AGE = 3.5 * 3600
"""A newer ICON-CH2 run alone refetches only if ICON-CH1 has stalled (meta missing, or the
snapshot older than one ICON-CH1 interval and a half); otherwise the next ICON-CH1 refetch,
at most 3 h later, brings it in. That halves the base grid's daily cost."""
CACHE_FILE = "meteoswiss-icon-ch-v3.json"
"""v3: with the clouds (CLOUD_VARIABLES), so an older cache without them is fetched again once
instead of serving the wind alone until the next run. v2 (757 points, no clouds) and v1 (275
points) are simply ignored."""
BASE_FETCHES_PER_HOUR = 2
BASE_FETCHES_PER_DAY = 9
"""Team setting: a ceiling on the base grid's spending, in whole grid fetches per rolling hour and
24 h, checked in the call ledger before each fetch. Normal is ~8 a day (one per ICON-CH1 run) and
rarely 2 in an hour; the ceiling only stops a failure loop (e.g. timeouts that may each have been
charged) from eating the IP's 5,000/h and 10,000/day that the detail and the chat agent share.
9 x 757 = 6,813, plus the detail's 2,500, stays under 10,000."""


@dataclass
class WindSnapshot:
    raw: list[dict]
    """Open-Meteo's answer as received, one object per grid point in request order."""
    metas: dict[str, dict | None]
    """meta.json of ICON-CH1 and ICON-CH2 as they were when `raw` was fetched (possibly a run
    that hadn't settled yet; `settled_metas` decides what the response may name)."""
    fetched_at: int
    """Unix seconds."""


def save_snapshot(snapshot: WindSnapshot, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    # Write then rename, so a crash mid-write never leaves a half file for the next start.
    tmp.write_text(
        json.dumps({"raw": snapshot.raw, "metas": snapshot.metas, "fetched_at": snapshot.fetched_at}),
        encoding="utf-8",
    )
    tmp.replace(path)


def load_snapshot(path: Path, n_points: int) -> WindSnapshot | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("metas"), dict):
            raise TypeError("expected an object with metas")
        return WindSnapshot(
            raw=check_forecast(data["raw"], n_points),
            # An unreadable meta counts as missing; the next check fills it in or refetches.
            metas={model: check_meta(data["metas"].get(model)) for model in META_URLS},
            fetched_at=int(data["fetched_at"]),
        )
    except FileNotFoundError:
        return None
    except (ValueError, KeyError, TypeError) as error:
        log.warning("Ignoring unreadable wind cache %s: %s", path, error)
        return None


def _usable_at(meta: dict) -> int:
    return meta["last_run_availability_time"] + SETTLE_SECONDS


def needs_refetch(snapshot: WindSnapshot | None, metas: dict[str, dict | None], now: float) -> bool:
    """True if an ICON-CH1 run newer than the cached data is usable, or if the cache can't tell.
    ICON-CH2 alone counts only while ICON-CH1 has stalled (see CH2_ALONE_MAX_AGE)."""
    if snapshot is None:
        return True
    if all(meta is None for meta in metas.values()):
        return now - snapshot.fetched_at > FALLBACK_MAX_AGE
    ch1_stalled = metas.get("ICON-CH1") is None or now - snapshot.fetched_at > CH2_ALONE_MAX_AGE
    for model, meta in metas.items():
        if meta is None or (model == "ICON-CH2" and not ch1_stalled):
            continue
        usable_at = _usable_at(meta)
        if now < usable_at:
            continue
        old = snapshot.metas.get(model)
        if (
            (old is not None and meta["last_run_initialisation_time"] > old["last_run_initialisation_time"])
            # Fetched before the run had settled: the servers may still have sent the one before.
            # A meta missing from the snapshot alone is no reason: `fill_metas` adds it for free.
            or snapshot.fetched_at < usable_at
        ):
            return True
    return False


def fill_metas(snapshot: WindSnapshot, metas: dict[str, dict | None]) -> dict[str, dict | None]:
    """The snapshot's metas, with gaps filled from `metas` where the snapshot surely holds that run
    (fetched after it settled). A meta.json that failed for a moment then costs no 757-call refetch."""
    filled = dict(snapshot.metas)
    for model, meta in metas.items():
        if filled.get(model) is None and meta is not None and snapshot.fetched_at >= _usable_at(meta):
            filled[model] = meta
    return filled


def settled_metas(metas: dict[str, dict | None], fetched_at: int) -> dict[str, dict | None]:
    """The metas whose run had settled when the grid was fetched; the others None ("ICON-CH",
    run unknown). The data may still be the run before, so naming the new one would be a guess.
    Only for labels: `needs_refetch` keeps using the raw metas, and refetches once it settles."""
    return {
        model: meta if meta is not None and fetched_at >= _usable_at(meta) else None
        for model, meta in metas.items()
    }


def rate_limit_wait(response: httpx2.Response, now: float) -> float:
    """Seconds to wait after HTTP 429: Retry-After if the server sends it, else until the next
    full hour (the free tier also has hourly and daily limits, which a minute's wait won't clear)."""
    value = response.headers.get("Retry-After", "").strip()
    if value.isdigit():
        wait = float(value)
    else:
        try:
            when = parsedate_to_datetime(value)
            # A "-0000" zone parses as naive; HTTP dates are always GMT.
            if when.tzinfo is None:
                when = when.replace(tzinfo=UTC)
            wait = when.timestamp() - now
        except (TypeError, ValueError):
            wait = 3600 - now % 3600
    # Capped, so a bogus header can't park the store for days.
    return min(max(0.0, wait), MAX_RATE_LIMIT_WAIT)


class WindUnavailable(Exception):
    """Open-Meteo didn't answer and nothing is cached."""


class BaseBudgetSpent(Exception):
    """The base grid's spending ceiling doesn't allow another fetch before `free_at`."""

    def __init__(self, free_at: float) -> None:
        self.free_at = free_at
        super().__init__(f"base grid call ceiling reached until {utc_iso(free_at)}")


class WindStore:
    """The cached forecast. At most one refresh runs at a time, so parallel requests fetch once.

    With usable data cached, a due refresh runs in the background and requests are answered from
    the cache at once; only a cold start (or a cache with no day from today on) waits for it.
    """

    def __init__(
        self,
        cache_dir: Path,
        *,
        get_metas: Callable[[], Awaitable[dict[str, dict | None]]] = fetch_metas,
        get_forecast: Send = post_forecast,
        clock: Callable[[], float] = time.time,
        sleep: Sleep = asyncio.sleep,
        ledger: CallLedger | None = None,
    ) -> None:
        self.path = cache_dir / CACHE_FILE
        self.points = grid_points()
        self.ledger = ledger or CallLedger(cache_dir / LEDGER_FILE, clock=clock)
        """Every forecast call from this backend, shared with the detail store."""
        self._get_metas = get_metas
        self._get_forecast = get_forecast
        self._clock = clock
        self._sleep = sleep
        self._refreshing: asyncio.Task[None] | None = None
        self._snapshot: WindSnapshot | None = None
        self._loaded = False
        self._stale = False
        self._failures = 0
        self._next_check = 0.0

    async def current(self) -> tuple[WindSnapshot, bool]:
        """The newest forecast and whether it is stale (a refresh failed). Raises WindUnavailable."""
        if not self._loaded:
            # Survives uvicorn --reload, which would otherwise re-spend 757 calls per restart.
            self._snapshot = load_snapshot(self.path, len(self.points))
            self._loaded = True
        now = self._clock()
        if now >= self._next_check and self._refreshing is None:
            self._refreshing = asyncio.create_task(self._refresh())
        if self._refreshing is not None and not self._has_days(now):
            # shield: a client that hangs up must not cancel the fetch the others wait for.
            await asyncio.shield(self._refreshing)
        if self._snapshot is None:
            raise WindUnavailable("Open-Meteo didn't answer and nothing is cached. Try again in a minute.")
        return self._snapshot, self._stale

    async def wait_for_refresh(self) -> None:
        """Wait for a running refresh, if any (shielded, like `current`)."""
        if self._refreshing is not None:
            await asyncio.shield(self._refreshing)

    async def refresh_now(self) -> None:
        """Refresh at once and wait for it, e.g. when the detail store has seen a newer run.
        Joins a running refresh instead of starting a second one, and does nothing while the
        store is backing off after a failure."""
        if self._refreshing is None and (self._failures == 0 or self._clock() >= self._next_check):
            self._refreshing = asyncio.create_task(self._refresh())
        await self.wait_for_refresh()

    def _has_days(self, now: float) -> bool:
        return self._snapshot is not None and bool(
            available_days(self._snapshot.raw, datetime.fromtimestamp(now, UTC))
        )

    async def _fetch_metas(self) -> dict[str, dict | None]:
        try:
            async with asyncio.timeout(META_DEADLINE):
                return await self._get_metas()
        except TimeoutError:
            log.warning("Open-Meteo meta.json took longer than %s s", META_DEADLINE)
            return dict.fromkeys(META_URLS)

    def _keep(self, snapshot: WindSnapshot) -> None:
        self._snapshot = snapshot
        try:
            save_snapshot(snapshot, self.path)
        except OSError as error:
            log.warning("Couldn't write the wind cache %s: %s", self.path, error)

    def _check_budget(self) -> None:
        """Raises BaseBudgetSpent if one more fetch would pass BASE_FETCHES_PER_HOUR or _PER_DAY."""
        n = len(self.points)
        limits = ((BASE_FETCHES_PER_HOUR * n, 3600), (BASE_FETCHES_PER_DAY * n, KEEP_SECONDS))
        free = [
            at
            for budget, window in limits
            if (at := self.ledger.budget_free_at("base", n, budget, window)) is not None
        ]
        if free:
            raise BaseBudgetSpent(max(free))

    def _backoff(self) -> float:
        wait = min(RETRY_AFTER_FAILURE * 2**self._failures, MAX_RETRY_WAIT)
        self._failures += 1
        return wait

    async def _refresh(self) -> None:
        started = self._clock()
        try:
            metas = await self._fetch_metas()
            no_metas = all(meta is None for meta in metas.values())
            if needs_refetch(self._snapshot, metas, started):
                self._check_budget()
                async with asyncio.timeout(GRID_DEADLINE):
                    raw = await fetch_paced(
                        self.points, self._get_forecast, self.ledger, "base", self._sleep, first_day=utc_day(started)
                    )
                self._keep(WindSnapshot(raw=raw, metas=metas, fetched_at=int(started)))
                self._stale = False
            else:
                if self._snapshot is not None and (filled := fill_metas(self._snapshot, metas)) != (
                    self._snapshot.metas
                ):
                    self._keep(replace(self._snapshot, metas=filled))
                # Without any meta.json we couldn't check for a newer run: say so, try again soon.
                self._stale = no_metas
            if no_metas:
                wait = self._backoff()
            else:
                self._failures = 0
                wait = META_INTERVAL
        except BaseBudgetSpent as error:
            # Not Open-Meteo's fault: keep serving the cache as it is (its runs are named) and
            # don't ask again before the ceiling allows a fetch.
            log.warning("Wind refresh skipped: %s", error)
            wait = max(self._backoff(), error.free_at - self._clock())
        except (httpx2.HTTPError, ValueError, TimeoutError) as error:
            log.warning("Wind refresh failed: %s", str(error) or type(error).__name__)
            wait = self._failed(error)
        except Exception:
            # A bug, not Open-Meteo. Still back off, or every request would start a new fetch.
            log.exception("Wind refresh failed")
            wait = self._failed(None)
        finally:
            self._refreshing = None
        # From the clock after the refresh: a slow failure (retries, deadline) must still wait.
        self._next_check = self._clock() + wait

    def _failed(self, error: Exception | None) -> float:
        self._stale = self._snapshot is not None
        wait = self._backoff()
        if isinstance(error, httpx2.HTTPStatusError) and error.response.status_code == 429:
            wait = max(wait, rate_limit_wait(error.response, self._clock()))
        return wait


# --- Day builder ------------------------------------------------------------------------------

FIRST_HOUR = 6
LAST_HOUR = 20
"""Swiss local hours shown per day, both included: the flying day."""
CH1_HOURS = 30
BLEND_HOURS = 33
"""Open-Meteo's seamless model uses ICON-CH1 up to its run + 30 h, blends for 3 h, then ICON-CH2."""


class DayUnavailable(Exception):
    def __init__(self, days: list[date]) -> None:
        self.days = days
        super().__init__(days)


def utc_iso(unix: float) -> str:
    return datetime.fromtimestamp(unix, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _has_speed(raw: list[dict], index: int) -> bool:
    # Hours past the horizon come back as null, not as an error; the pattern is the same per point.
    return any(location["hourly"]["wind_speed_10m"][index] is not None for location in raw)


def day_hours(raw: list[dict]) -> dict[date, list[int]]:
    """Indices into the hourly arrays, by Swiss local date, for 06:00-20:00 hours that have data."""
    by_day: dict[date, list[int]] = {}
    for index, unix in enumerate(raw[0]["hourly"]["time"]):
        local = datetime.fromtimestamp(unix, SWISS)
        if FIRST_HOUR <= local.hour <= LAST_HOUR and local.minute == 0 and _has_speed(raw, index):
            by_day.setdefault(local.date(), []).append(index)
    return by_day


def available_days(raw: list[dict], now: datetime) -> list[date]:
    today = now.astimezone(SWISS).date()
    return sorted(day for day in day_hours(raw) if day >= today)


def hour_model(unix: int, metas: dict[str, dict | None]) -> tuple[str, bool]:
    """(model, earlier_run) for one hour. Which model covers an hour depends on the ICON-CH1 run only."""
    ch1 = metas.get("ICON-CH1")
    if ch1 is None:
        return "ICON-CH", False
    run = ch1["last_run_initialisation_time"]
    if unix <= run + CH1_HOURS * 3600:
        model = "ICON-CH1"
    elif unix <= run + BLEND_HOURS * 3600:
        model = "ICON-CH1 + ICON-CH2"
    else:
        model = "ICON-CH2"
    # Hours before the newest run still come from the runs before it.
    return model, unix < run


def _round(value: float | None, digits: int | None) -> float | int | None:
    if value is None:
        return None
    return round(value, digits) if digits else round(value)


def local_iso(unix: int) -> str:
    return datetime.fromtimestamp(unix, SWISS).isoformat()


def run_labels(metas: dict[str, dict | None]) -> dict[str, str | None]:
    """The response's `runs`: each model's run as a UTC ISO time, or None (unknown)."""
    return {
        model: None if meta is None else utc_iso(meta["last_run_initialisation_time"])
        for model, meta in ((m, metas.get(m)) for m in META_URLS)
    }


def point_feature(location: dict, lvl: int, indices: list[int | None]) -> dict[str, Any]:
    """One arrow: the model cell's position and height, and the values at `indices` into the
    location's hourly arrays (None: no value for that hour)."""
    hourly = location["hourly"]

    def values(name: str) -> list[float | None]:
        return [None if i is None else hourly[name][i] for i in indices]

    elevation = location.get("elevation")
    return {
        "type": "Feature",
        # The model cell's own position and height (< 0.01° from the requested point).
        "geometry": {
            "type": "Point",
            "coordinates": [round(location["longitude"], 4), round(location["latitude"], 4)],
        },
        "properties": {
            "lvl": lvl,
            "elev": round(elevation) if isinstance(elevation, (int, float)) else None,
            "s": [_round(s, 1) for s in values("wind_speed_10m")],
            "d": [None if d is None else round(d) % 360 for d in values("wind_direction_10m")],
            "g": [_round(g, 1) for g in values("wind_gusts_10m")],
        },
    }


def build_day(
    raw: list[dict],
    metas: dict[str, dict | None],
    day: date | None,
    now: datetime,
    points: list[GridPoint] | None = None,
) -> dict[str, Any]:
    """The response body for one Swiss local day (None: the first available day with an hour
    still to come), without `fetched_at` and `stale`. Raises DayUnavailable if the day has no
    data or is past."""
    by_day = day_hours(raw)
    today = now.astimezone(SWISS).date()
    days = sorted(d for d in by_day if d >= today)
    times = raw[0]["hourly"]["time"]
    if day is None and days:
        # In the evening today's hours are all past: open on the next day. Today stays in `days`.
        upcoming = [d for d in days if times[by_day[d][-1]] >= now.timestamp()]
        day = upcoming[0] if upcoming else days[0]
    if day not in days:
        raise DayUnavailable(days)
    indices = by_day[day]
    points = points or grid_points()

    hours = []
    for index in indices:
        model, earlier_run = hour_model(times[index], metas)
        hours.append({"time": local_iso(times[index]), "model": model, "earlier_run": earlier_run})

    features = [point_feature(location, point.lvl, indices) for point, location in zip(points, raw, strict=True)]

    return {
        "date": day.isoformat(),
        "days": [d.isoformat() for d in days],
        "level": "10 m above ground",
        "units": {"speed": "km/h", "direction": "degrees the wind blows from (0 = north)"},
        "source": "MeteoSwiss ICON-CH1/ICON-CH2 via Open-Meteo",
        "runs": run_labels(metas),
        "hours": hours,
        "points": {"type": "FeatureCollection", "features": features},
    }


def wind_response(snapshot: WindSnapshot, stale: bool, day: date | None, now: datetime) -> dict[str, Any]:
    body = build_day(snapshot.raw, settled_metas(snapshot.metas, snapshot.fetched_at), day, now)
    body["fetched_at"] = utc_iso(snapshot.fetched_at)
    body["stale"] = stale
    return body


def utc_now() -> datetime:
    return datetime.now(UTC)
