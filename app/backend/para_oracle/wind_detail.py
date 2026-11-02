"""Finer wind arrows for a zoomed-in map: the lattice points of levels 2-4 that the base grid lacks.

They are fetched on demand for the visible box, cached in memory, and spend from their own
daily budget (DETAIL_DAILY_CALLS), so panning around can never eat the base grid's calls. All
cached points come from one set of model runs: the cache is dropped when the base snapshot
changes or MeteoSwiss publishes a newer run, so arrows next to each other never mix runs.
"""

import asyncio
import logging
import math
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

import httpx2

from .wind import (
    LAT_RANGE,
    LEVEL_STEPS,
    LON_RANGE,
    META_DEADLINE,
    META_URLS,
    SWISS,
    UNITS_PER_DEGREE,
    DayUnavailable,
    GridPoint,
    Send,
    Sleep,
    WindSnapshot,
    WindStore,
    _usable_at,
    available_days,
    day_hours,
    fetch_metas,
    fetch_paced,
    lattice_point,
    local_iso,
    point_feature,
    post_forecast,
    rate_limit_wait,
    run_labels,
    settled_metas,
    utc_day,
    utc_iso,
)

log = logging.getLogger(__name__)

DETAIL_DAILY_CALLS = 2_500
"""Team setting: Open-Meteo calls per rolling 24 h for finer arrows. The base grid takes ~6,060
a day (~8 fetches of 757), so ~1,450 of the free 10,000 stay for the chat agent."""
MAX_DETAIL_POINTS = 2_000
"""More points than this in one view: zoom in further. Also keeps one request within the budget."""
DETAIL_DEADLINE = 240.0
"""Seconds for one detail fetch: up to 4 requests of 599 points and minute-limit waits."""
LEVELS = (3, 4)
"""Detail levels the map asks for: 3 at zoom 9 (0.05°), 4 from zoom 10 (0.025°)."""
EPSILON = 1e-6
"""Box edges are lattice values the browser sends as floats (46.05 * 40 = 1842.0000000000002)."""

BUSY = "Open-Meteo is busy; finer arrows in a minute."
UNAVAILABLE = "Open-Meteo didn't answer for the finer arrows. Try again in a minute."
NEW_RUN = "A newer model run is on its way; finer arrows in a few minutes."


class TooManyPoints(Exception):
    pass


class DetailPaused(Exception):
    """The daily detail budget doesn't cover the missing points; nothing was fetched."""

    def __init__(self, retry_at: float) -> None:
        self.retry_at = retry_at
        until = datetime.fromtimestamp(retry_at, SWISS).strftime("%H:%M")
        super().__init__(
            f"Finer wind arrows are paused until {until} to stay within Open-Meteo's free daily limit."
        )


class DetailUnavailable(Exception):
    """Open-Meteo failed. `retry_after`: seconds, after an Open-Meteo 429."""

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        self.retry_after = retry_after
        super().__init__(message)


def detail_points(
    south: float, west: float, north: float, east: float, level: int, base: frozenset[tuple[int, int]]
) -> list[GridPoint]:
    """The lattice points of level <= `level` inside the box (clamped to the grid's bbox) that
    the base grid lacks. Raises TooManyPoints above MAX_DETAIL_POINTS."""
    step = LEVEL_STEPS[level]

    def span(low: float, high: float, bounds: tuple[int, int]) -> range:
        first = max(bounds[0], math.ceil(low * UNITS_PER_DEGREE - EPSILON))
        last = min(bounds[1], math.floor(high * UNITS_PER_DEGREE + EPSILON))
        return range(-(-first // step) * step, last + 1, step)

    keys = [
        (lat_u, lon_u)
        for lat_u in span(south, north, LAT_RANGE)
        for lon_u in span(west, east, LON_RANGE)
        if (lat_u, lon_u) not in base
    ]
    if len(keys) > MAX_DETAIL_POINTS:
        raise TooManyPoints(f"{len(keys)} finer points in view, more than {MAX_DETAIL_POINTS}. Zoom in further.")
    return [lattice_point(lat_u, lon_u) for lat_u, lon_u in keys]


@dataclass
class DetailCache:
    base_fetched_at: int
    """`fetched_at` of the base snapshot the points were fetched alongside."""
    metas: dict[str, dict | None]
    """The settled metas when the points were fetched: one set of runs for all of them."""
    fetched_at: int
    """Unix seconds of the latest fetch into this cache."""
    points: dict[tuple[int, int], dict] = field(default_factory=dict)
    """Open-Meteo's location object per lattice point (in units)."""


def _cell(location: dict) -> tuple[float, float]:
    return round(location["latitude"], 4), round(location["longitude"], 4)


def detail_response(
    snapshot: WindSnapshot, cache: DetailCache, points: list[GridPoint], day: date, level: int
) -> dict[str, Any]:
    """The response body: `points` on the base day's hours, from `cache`."""
    times = snapshot.raw[0]["hourly"]["time"]
    hours = [times[i] for i in day_hours(snapshot.raw)[day]]
    # Two requested points can get the same model cell back (cell centres are irregular in
    # lat/lon): same data, stacked arrows. Keep the base point, else the coarsest detail point.
    seen = {_cell(location) for location in snapshot.raw}
    features = []
    for point in sorted(points, key=lambda p: (p.lvl, p.units)):
        location = cache.points[point.units]
        if (cell := _cell(location)) in seen:
            continue
        seen.add(cell)
        # By unix time, not position: a detail fetch may start at another hour than the base's.
        index = {unix: i for i, unix in enumerate(location["hourly"]["time"])}
        features.append(point_feature(location, point.lvl, [index.get(unix) for unix in hours]))
    return {
        "date": day.isoformat(),
        "level": level,
        "base_fetched_at": utc_iso(snapshot.fetched_at),
        "runs": run_labels(cache.metas),
        "fetched_at": utc_iso(cache.fetched_at),
        "hours": [local_iso(unix) for unix in hours],
        "points": {"type": "FeatureCollection", "features": features},
    }


def _newer(meta: dict, than: dict | None) -> bool:
    return than is None or meta["last_run_initialisation_time"] > than["last_run_initialisation_time"]


def check_runs(metas: dict[str, dict | None], cache: DetailCache, now: float) -> None:
    """Raises DetailUnavailable unless points fetched now surely come from the runs that `metas`
    name, so they can be labelled with them (or join `cache`, if those are its runs).

    - A meta.json that failed while the cache names that model's run: Open-Meteo may serve a newer
      run by now, and reusing the cache's label could name the wrong one.
    - A run newer than the cache's that hasn't settled: the servers may still send the one before.
      Wait until it has (Retry-After); the cache keeps answering for free meanwhile.
    """
    for model, meta in metas.items():
        old = cache.metas.get(model)
        if meta is None:
            if old is not None:
                raise DetailUnavailable(UNAVAILABLE)
        elif now < _usable_at(meta) and _newer(meta, old):
            raise DetailUnavailable(NEW_RUN, _usable_at(meta) - now)


class DetailStore:
    """The detail cache. One fetch at a time; a request recomputes what is missing once it gets
    its turn, so parallel requests for the same area fetch once."""

    def __init__(
        self,
        base: WindStore,
        *,
        get_metas: Callable[[], Awaitable[dict[str, dict | None]]] = fetch_metas,
        get_forecast: Send = post_forecast,
        clock: Callable[[], float] = time.time,
        sleep: Sleep = asyncio.sleep,
        budget: int = DETAIL_DAILY_CALLS,
    ) -> None:
        self._base = base
        self.base_keys = frozenset(point.units for point in base.points)
        self._get_metas = get_metas
        self._get_forecast = get_forecast
        self.clock = clock
        self._sleep = sleep
        self._budget = budget
        self._lock = asyncio.Lock()
        self._cache: DetailCache | None = None
        self._paused_until = 0.0
        """After an Open-Meteo 429: don't ask again before this (unix seconds)."""

    def points(self, south: float, west: float, north: float, east: float, level: int) -> list[GridPoint]:
        return detail_points(south, west, north, east, level, self.base_keys)

    async def day(self, day: date, points: list[GridPoint], level: int, now: datetime) -> dict[str, Any]:
        """The response for `points` on `day`. Raises WindUnavailable, DayUnavailable, DetailPaused
        or DetailUnavailable."""
        task = asyncio.create_task(self._fill(points, day, now))
        # Read the outcome even if nobody waits for it any more (no "never retrieved" warning).
        task.add_done_callback(lambda t: t.cancelled() or t.exception())
        # shield: a client that hangs up must not cancel the fetch the others wait for.
        snapshot, cache = await asyncio.shield(task)
        return detail_response(snapshot, cache, points, day, level)

    async def _base_snapshot(self, day: date, now: datetime) -> WindSnapshot:
        await self._base.current()
        await self._base.wait_for_refresh()
        snapshot, _ = await self._base.current()
        if day not in (days := available_days(snapshot.raw, now)):
            raise DayUnavailable(days)
        return snapshot

    def _cache_for(self, snapshot: WindSnapshot) -> DetailCache:
        if self._cache is None or self._cache.base_fetched_at != snapshot.fetched_at:
            # A new base snapshot: the old detail may be from other runs.
            self._cache = DetailCache(
                base_fetched_at=snapshot.fetched_at,
                metas=settled_metas(snapshot.metas, snapshot.fetched_at),
                fetched_at=snapshot.fetched_at,
            )
        return self._cache

    async def _fetch_metas(self) -> dict[str, dict | None]:
        try:
            async with asyncio.timeout(META_DEADLINE):
                return await self._get_metas()
        except TimeoutError:
            log.warning("Open-Meteo meta.json took longer than %s s", META_DEADLINE)
            return dict.fromkeys(META_URLS)

    async def _fill(self, points: list[GridPoint], day: date, now: datetime) -> tuple[WindSnapshot, DetailCache]:
        async with self._lock:
            snapshot = await self._base_snapshot(day, now)
            cache = self._cache_for(snapshot)
            if all(point.units in cache.points for point in points):
                return snapshot, cache
            clock = self.clock()
            if clock < self._paused_until:
                raise DetailUnavailable(BUSY, self._paused_until - clock)

            metas = await self._fetch_metas()
            clock = self.clock()
            ch1 = metas.get("ICON-CH1")
            if ch1 is not None and clock >= _usable_at(ch1) and _newer(ch1, snapshot.metas.get("ICON-CH1")):
                # The base refresh is due anyway; fetching detail first would mix runs.
                await self._base.refresh_now()
                snapshot = await self._base_snapshot(day, now)
                cache = self._cache_for(snapshot)
                if _newer(ch1, snapshot.metas.get("ICON-CH1")):
                    # The base couldn't fetch it (backing off after a failure, say). Detail points
                    # from the new run would get the base day's hour labels (model, earlier run),
                    # which follow the ICON-CH1 run, of the old one.
                    raise DetailUnavailable(NEW_RUN)
                clock = self.clock()
            check_runs(metas, cache, clock)
            # Every model's run is now known and settled, or unknown in the cache too.
            settled = settled_metas(metas, int(clock))
            if settled != cache.metas:
                cache = DetailCache(base_fetched_at=snapshot.fetched_at, metas=settled, fetched_at=int(clock))
            missing = [point for point in points if point.units not in cache.points]

            ledger = self._base.ledger
            # Decided by the ledger's own clock (None: fits now), not by `clock` read before awaits.
            if (free_at := ledger.budget_free_at("detail", len(missing), self._budget)) is not None:
                raise DetailPaused(free_at)  # all or nothing: never half a view
            try:
                async with asyncio.timeout(DETAIL_DEADLINE):
                    # One attempt per chunk: a retry could charge a chunk twice and pass the budget
                    # checked above. The map asks again on its next move.
                    raw = await fetch_paced(
                        missing,
                        self._get_forecast,
                        ledger,
                        "detail",
                        self._sleep,
                        first_day=utc_day(clock),
                        attempts=1,
                    )
            except httpx2.HTTPStatusError as error:
                log.warning("Wind detail fetch failed: %s", error)
                if error.response.status_code == 429:
                    wait = rate_limit_wait(error.response, self.clock())
                    self._paused_until = self.clock() + wait
                    raise DetailUnavailable(BUSY, wait) from None
                raise DetailUnavailable(UNAVAILABLE) from None
            except (httpx2.HTTPError, ValueError, TimeoutError) as error:
                log.warning("Wind detail fetch failed: %s", str(error) or type(error).__name__)
                raise DetailUnavailable(UNAVAILABLE) from None
            cache.points.update(zip((point.units for point in missing), raw, strict=True))
            cache.fetched_at = int(clock)
            self._cache = cache
            return snapshot, cache
