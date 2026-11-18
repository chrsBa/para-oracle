"""Test data: made-up answers from every outside service, for testing the app without them.

For development only; remove it before anything goes to real users. Nothing of it reaches the
agent: the prompt, the tools and their results have the same shape either way, so a test run
shows how the agent behaves on live data.

A request with the header `X-Para-Data: test` (the frontend's toggle sets it) runs in test mode:
`TestDataSwitch` sets ACTIVE for it, main.py answers it from a second set of stores (its own
caches under cache/test-data/, so test and live data never mix), and every outside call made
for it gets its answer from services.py instead of the network:

- httpx2 clients made in test mode send through FakeTransport. Hosts we don't fake (the LLM
  provider) still go out.
- The airspace script's urllib calls (`ab.http_get`, `ab.dabs_for`) are wrapped the same way. The
  SHV airspace polygons come from the script's cached copy: static data, not a forecast.
- The two module-level caches (geocode._cache, trails._cache) keep one store per mode.

`install()` puts these in place once, at import of main.py.
"""

import json
import logging
from contextvars import ContextVar
from datetime import date, datetime
from typing import Any

import httpx2

from ..open_meteo_calls import KEEP_SECONDS, CallLedger

log = logging.getLogger(__name__)

HEADER = b"x-para-data"
VALUE = b"test"
ACTIVE: ContextVar[bool] = ContextVar("para_test_data", default=False)


def active() -> bool:
    return ACTIVE.get()


class TestDataSwitch:
    """ASGI middleware: a request with `X-Para-Data: test` runs in test mode, its streamed
    answer and the tasks it starts included (they inherit the context)."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] == "http" and any(k == HEADER and v.strip().lower() == VALUE for k, v in scope["headers"]):
            token = ACTIVE.set(True)
            try:
                await self.app(scope, receive, send)
            finally:
                ACTIVE.reset(token)
            return
        await self.app(scope, receive, send)


class FakeTransport(httpx2.AsyncBaseTransport):
    """Answers faked hosts from services.py while in test mode; passes everything else on."""

    def __init__(self, wrapped: httpx2.AsyncBaseTransport) -> None:
        self.wrapped = wrapped

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        if active():
            from . import services

            await request.aread()
            response = services.answer(request)
            if response is not None:
                return response
        return await self.wrapped.handle_async_request(request)

    async def aclose(self) -> None:
        await self.wrapped.aclose()


_RealAsyncClient = httpx2.AsyncClient


class _SwitchingClient(_RealAsyncClient):
    """httpx2.AsyncClient that, made in test mode without a transport of its own, fakes."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        if active() and kwargs.get("transport") is None:
            limits = kwargs.get("limits")
            real = httpx2.AsyncHTTPTransport(**({"limits": limits} if limits is not None else {}))
            kwargs["transport"] = FakeTransport(real)
        super().__init__(*args, **kwargs)


class _PerMode:
    """A module-level cache with one store per mode: dict-like (geocode) or get/put (trails)."""

    def __init__(self, live: Any, test: Any) -> None:
        self._stores = (live, test)

    def _store(self) -> Any:
        return self._stores[active()]

    def __contains__(self, key: Any) -> bool:
        return key in self._store()

    def __getitem__(self, key: Any) -> Any:
        return self._store()[key]

    def __setitem__(self, key: Any, value: Any) -> None:
        self._store()[key] = value

    def get(self, key: Any, *default: Any) -> Any:
        return self._store().get(key, *default)

    def put(self, key: Any, value: Any) -> None:
        self._store().put(key, value)

    def __getattr__(self, name: str) -> Any:
        # Anything else (clear, items) goes to this mode's store.
        return getattr(self._store(), name)


class UnlimitedLedger(CallLedger):
    """The test stores' Open-Meteo ledger: the made-up service has no limits, so nothing waits."""

    def minute_wait(self) -> float:
        return 0.0

    def budget_free_at(self, kind: str | None, calls: int, budget: int, window: float = KEEP_SECONDS) -> float | None:
        return None


_installed = False


def install() -> None:
    """Put the test mode switches in place (idempotent). Live requests behave as before."""
    global _installed
    if _installed:
        return
    _installed = True
    from .. import geocode, trails
    from ..airspace import ab
    from ..routes import _Cache

    httpx2.AsyncClient = _SwitchingClient  # type: ignore[misc]
    geocode._cache = _PerMode(geocode._cache, {})  # type: ignore[assignment]
    trails._cache = _PerMode(trails._cache, _Cache(24 * 3600))  # type: ignore[assignment]

    real_get, real_dabs = ab.http_get, ab.dabs_for

    def http_get(url: str, timeout: float = 30) -> bytes:
        if active():
            from . import services

            return services.http_get(url, timeout)
        return real_get(url, timeout)

    def dabs_for(day: date, refresh: bool = False) -> dict[str, Any]:
        if not active():
            return real_dabs(day, refresh)
        from ..wind import SWISS
        from . import services

        try:
            features = json.loads((ab.CACHE / "shv-airspaces.json").read_text(encoding="utf-8"))["features"]
        except (OSError, ValueError, KeyError) as error:
            log.warning("Test data: no cached SHV airspaces for the DABS: %s", error)
            features = []
        return services.dabs_for(day, features, datetime.now(SWISS).date())

    ab.http_get = http_get
    ab.dabs_for = dabs_for
