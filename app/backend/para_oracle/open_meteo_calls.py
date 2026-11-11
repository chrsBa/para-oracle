"""Our own count of Open-Meteo forecast calls, kept on disk across restarts.

Open-Meteo's free tier allows 600 weighted calls per minute, 5,000 per hour and 10,000 per day
per IP, and production sends no X-RateLimit headers (checked 2026-11-02), so we count ourselves.
The base grid and the zoom-in detail both spend from this; the chat agent will too.

How Open-Meteo counts (open-meteo/open-meteo, Sources/App/Helper/Vapor/RateLimiter.swift at
commit 70a118d7): `check` (lines 126-149) rejects a request only if a window's usage has
*already reached* its limit, and `increment` (lines 191-201) adds the weight when the request
completes. The windows are fixed buckets, not sliding: a minute bucket starts at the second of a
client's first request (`resetIfNeeded`, lines 93-108), and the hour and day buckets are clock
hours and UTC days shifted by that second (lines 78-83, 104-105). We can't see that second (the
agent shares the IP), so the minute check below treats any 60 s span as a possible bucket: if no
span ending now holds 600 calls, the server's current bucket can't either.
"""

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

log = logging.getLogger(__name__)

MINUTE_LIMIT = 600
"""Open-Meteo's free calls per minute and IP."""
CHUNK_SIZE = 599
"""Locations per forecast request: one weighted call each, so one request alone never reaches
the minute limit (up to 1,000 locations per request are allowed)."""
MINUTE_MARGIN = 2.0
"""Seconds added to a minute wait, for clock differences and the time a request takes."""
KEEP_SECONDS = 24 * 3600
DAY_LIMIT = 10_000
"""Open-Meteo's free calls per day and IP."""
AGENT_DAILY_CALLS = 3_000
"""Team setting: Open-Meteo calls per rolling 24 h for the chat agent's tools (kind "agent"), all
of them together. The base grid refreshes only when the map asks, so its ~6,060 a day is a worst
case that nights without users never reach; `agent_free_at` keeps the agent from taking what the
map then needs."""
MAP_RESERVE = 2 * 757
"""Calls the agent always leaves free for two base grid fetches (757 points each, wind.py)."""
LEDGER_FILE = "open-meteo-calls.json"


class CallLedger:
    """(unix_time, calls, kind) per forecast request, pruned to the last 24 h.

    `kind` is "base", "detail" or "agent". A request is entered when it completes, as Open-Meteo charges
    it; a failed one costs a call too. `lock` lets one forecast request go out at a time, so the
    minute check never misses a request still in flight.
    """

    def __init__(self, path: Path, *, clock: Callable[[], float] = time.time) -> None:
        self.path = path
        self.lock = asyncio.Lock()
        self._clock = clock
        self._entries: list[tuple[float, int, str]] | None = None

    def _load(self) -> list[tuple[float, int, str]]:
        if self._entries is None:
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                self._entries = sorted((float(t), int(n), str(kind)) for t, n, kind in data["calls"])
            except FileNotFoundError:
                self._entries = []
            except (ValueError, KeyError, TypeError) as error:
                log.warning("Ignoring unreadable call ledger %s: %s", self.path, error)
                self._entries = []
        return self._entries

    def entries(self) -> list[tuple[float, int, str]]:
        """The last 24 h, oldest first. An entry "from the future" (the system clock was set back
        since) counts as made now: trusted as is, it would stall the minute pacing for as long as
        the clock was off, and `add` would append the next entry before it, out of order."""
        now = self._clock()
        return [(min(t, now), n, kind) for t, n, kind in self._load() if t > now - KEEP_SECONDS]

    def add(self, calls: int, kind: str) -> None:
        self._entries = [*self.entries(), (self._clock(), calls, kind)]
        tmp = self.path.with_suffix(".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # Write then rename, like the wind cache: a crash never leaves half a ledger.
            tmp.write_text(json.dumps({"calls": self._entries}), encoding="utf-8")
            tmp.replace(self.path)
        except OSError as error:
            log.warning("Couldn't write the call ledger %s: %s", self.path, error)

    def used(self, kind: str, since: float) -> int:
        return sum(n for t, n, k in self.entries() if k == kind and t > since)

    def minute_wait(self) -> float:
        """Seconds to wait before the next request so that no 60 s span holds 600 calls."""
        now = self._clock()
        recent = [(t, n) for t, n, _ in self.entries() if t > now - 60]
        total = sum(n for _, n in recent)
        free_at = now
        for t, n in recent:
            if total < MINUTE_LIMIT:
                break
            # Once this request is a minute old, the ones after it stay under the limit.
            total -= n
            free_at = t + 60 + MINUTE_MARGIN
        # Entries are never later than now (see `entries`), so this bound only guards against bugs.
        return min(free_at - now, 60 + MINUTE_MARGIN)

    def budget_free_at(self, kind: str | None, calls: int, budget: int, window: float = KEEP_SECONDS) -> float | None:
        """None if `calls` more of `kind` (None: of all kinds) fit into `budget` per `window` seconds (24 h unless
        given) right now; otherwise when enough of the calls made so far have left the window
        (more than the whole budget: a window from now). None rather than "now", so a caller
        that read its own clock earlier can't mistake a free budget for a pause."""
        now = self._clock()
        if calls > budget:
            return now + window
        entries = [(t, n) for t, n, k in self.entries() if kind in (None, k) and t > now - window]
        used = sum(n for _, n in entries)
        if used + calls <= budget:
            return None
        free_at = now
        for t, n in entries:
            if used + calls <= budget:
                break
            used -= n
            free_at = t + window
        return free_at


def agent_free_at(ledger: CallLedger, calls: int, budget: int = AGENT_DAILY_CALLS) -> float | None:
    """None if the agent may spend `calls` now: within its own budget, and leaving MAP_RESERVE of
    the IP's DAY_LIMIT after everything spent in the last 24 h. Otherwise when it may."""
    limits = (ledger.budget_free_at("agent", calls, budget), ledger.budget_free_at(None, calls, DAY_LIMIT - MAP_RESERVE))
    free = [at for at in limits if at is not None]
    return max(free) if free else None


async def wait_for_minute(ledger: CallLedger, sleep: Callable[[float], Awaitable[None]]) -> None:
    """Sleep until a request may go out without reaching Open-Meteo's minute limit (at most ~62 s)."""
    wait = ledger.minute_wait()
    if wait > 0:
        log.info("Waiting %.0f s for Open-Meteo's minute limit", wait)
        await sleep(wait)
