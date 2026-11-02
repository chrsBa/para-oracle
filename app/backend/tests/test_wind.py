"""Wind layer tests. They never touch the network: answers and metas are built here."""

import asyncio
import json
import time
from datetime import UTC, date, datetime

import httpx2
import pytest
from fastapi.testclient import TestClient

from para_oracle import main, wind
from para_oracle.open_meteo_calls import CallLedger
from para_oracle.wind import (
    DayUnavailable,
    WindSnapshot,
    WindStore,
    available_days,
    build_day,
    check_forecast,
    day_hours,
    fill_metas,
    forecast_form,
    grid_points,
    hour_model,
    lattice_point,
    level,
    load_mask,
    load_snapshot,
    needs_refetch,
    save_snapshot,
    settled_metas,
    utc_iso,
)
from para_oracle.wind_detail import (
    DETAIL_DAILY_CALLS,
    DetailPaused,
    DetailStore,
    DetailUnavailable,
    TooManyPoints,
    detail_points,
)

client = TestClient(main.app, base_url="http://127.0.0.1")

POINTS = grid_points()
HOUR = 3600


def unix(text: str) -> int:
    """Unix seconds of an ISO time with offset, e.g. "2026-11-02T00:00:00+00:00"."""
    return int(datetime.fromisoformat(text).timestamp())


def make_location(point, p: int, times: list[int], null_from: int | None = None) -> dict:
    """One location of an Open-Meteo answer: speeds that vary by `p` and hour, and null for every
    hour from index `null_from` on (past the horizon)."""
    speed = [None if null_from is not None and i >= null_from else (p % 7) * 4.04 + i % 5 for i in range(len(times))]
    return {
        # The nearest model cell, a little off the requested point, as Open-Meteo answers.
        "latitude": point.lat + 0.00312,
        "longitude": point.lon - 0.00456,
        "elevation": 400.0 + p,
        "hourly": {
            "time": times,
            "wind_speed_10m": speed,
            "wind_direction_10m": [None if s is None else 359.6 if p == 0 else 225.4 for s in speed],
            "wind_gusts_10m": [None if s is None else s * 2.016 for s in speed],
        },
    }


def make_raw(start: str, hours: int = 168, null_from: int | None = None, points=None) -> list[dict]:
    """An Open-Meteo multi-location answer for `points` (the base grid): hourly unix times from
    `start` (UTC)."""
    times = [unix(start) + i * HOUR for i in range(hours)]
    return [make_location(point, p, times, null_from) for p, point in enumerate(points or POINTS)]


def make_metas(
    ch1_run: str | None = "2026-11-02T03:00:00+00:00", ch2_run: str | None = "2026-11-02T00:00:00+00:00"
):
    def meta(run: str | None, interval: int) -> dict | None:
        if run is None:
            return None
        init = unix(run)
        return {
            "last_run_initialisation_time": init,
            "last_run_availability_time": init + 2 * HOUR,
            "update_interval_seconds": interval,
        }

    return {"ICON-CH1": meta(ch1_run, 10800), "ICON-CH2": meta(ch2_run, 21600)}


NOW = datetime(2026, 11, 2, 6, 0, tzinfo=UTC)  # 07:00 in Zurich


# --- Grid ---


def test_base_grid_is_the_0_2_degree_lattice_plus_0_1_degree_within_10_km_of_switzerland():
    # 275 points on the 0.2° lattice, 646 on the 0.1° lattice in the mask, 164 of them on both.
    assert len(POINTS) == 757
    assert len(wind.MASK) == 646
    on_02 = {p.units for p in POINTS if p.lvl <= 1}
    assert len(on_02) == 11 * 25
    assert len(wind.MASK & on_02) == 164
    assert {p.units for p in POINTS} == on_02 | wind.MASK
    assert [p.units for p in POINTS] == sorted(p.units for p in POINTS)  # south to north, west to east
    assert (POINTS[0].lat, POINTS[0].lon) == (45.8, 5.8)
    assert (POINTS[-1].lat, POINTS[-1].lon) == (47.8, 10.6)
    # Bern is in the mask; south of Como and west of Geneva are not.
    assert (round(46.9 * 40), round(7.4 * 40)) in wind.MASK
    assert (round(45.8 * 40), round(9.2 * 40)) not in wind.MASK
    assert (round(46.0 * 40), round(5.9 * 40)) not in wind.MASK


def test_grid_has_no_float_drift():
    for p in POINTS:
        for value in (p.lat, p.lon):
            assert len(repr(value).split(".")[1]) <= 2
            assert round(value * 40) == pytest.approx(value * 40, abs=1e-9)
    finest = lattice_point(1873, 323)
    assert (finest.lat, finest.lon, finest.lvl) == (46.825, 8.075, 4)
    form = forecast_form(POINTS, date(2026, 11, 2))
    assert form["latitude"].startswith("45.800,45.800,") and form["longitude"].endswith(",10.400,10.600")
    assert len(form["latitude"].split(",")) == 757
    assert forecast_form([finest], date(2026, 11, 2))["latitude"] == "46.825"
    # One explicit week, not forecast_days: every chunk of a fetch gets the same time axis.
    assert (form["start_date"], form["end_date"]) == ("2026-11-02", "2026-11-08")
    assert "forecast_days" not in form


def test_levels_are_the_coarsest_lattice_holding_the_point():
    assert level(1840, 240) == 0  # 46.0°, 6.0°: 0.4° lattice
    assert level(1848, 240) == 1  # 46.2°: 0.2°
    assert level(1844, 240) == 2  # 46.1°: 0.1°
    assert level(1842, 240) == 3  # 46.05°: 0.05°
    assert level(1840, 241) == 4  # 6.025°: 0.025°
    lvl0 = [p for p in POINTS if p.lvl == 0]
    assert len(lvl0) == 5 * 12  # lat 46.0-47.6, lon 6.0-10.4
    for p in POINTS:
        lat_u, lon_u = p.units
        assert (p.lvl == 0) == (lat_u % 16 == 0 and lon_u % 16 == 0)
    assert {p.lvl for p in POINTS} == {0, 1, 2}
    assert all(level(*key) <= 2 for key in wind.MASK)


def test_mask_file_is_checked_on_load(tmp_path):
    assert load_mask() == wind.MASK
    old = tmp_path / "mask.json"
    old.write_text(json.dumps({"units_per_degree": 20, "points": [[920, 120]]}), encoding="utf-8")
    with pytest.raises(ValueError, match="build_wind_mask"):
        load_mask(old)
    header = json.loads(wind.MASK_FILE.read_text(encoding="utf-8"))
    assert header["copyright"] == "© swisstopo" and "swissboundaries3d" in header["source"]
    for lat_u, lon_u in wind.MASK:
        assert wind.LAT_RANGE[0] <= lat_u <= wind.LAT_RANGE[1] and wind.LON_RANGE[0] <= lon_u <= wind.LON_RANGE[1]


# --- Hours and days ---


@pytest.mark.parametrize(
    ("day", "offset"),
    [
        ("2026-01-15", "+01:00"),  # winter
        ("2026-07-15", "+02:00"),  # summer
        ("2026-03-29", "+02:00"),  # clocks go forward at 02:00
        ("2026-10-25", "+01:00"),  # clocks go back at 03:00
    ],
)
def test_swiss_local_hours_are_06_to_20(day, offset):
    raw = make_raw(f"{day}T00:00:00+00:00", hours=48)
    the_day = date.fromisoformat(day)
    body = build_day(raw, make_metas(None, None), the_day, datetime.fromisoformat(f"{day}T00:00:00+00:00"))
    times = [h["time"] for h in body["hours"]]
    assert len(times) == 15
    assert times[0] == f"{day}T06:00:00{offset}"
    assert times[-1] == f"{day}T20:00:00{offset}"
    assert [datetime.fromisoformat(t).hour for t in times] == list(range(6, 21))


def test_trailing_null_hours_are_dropped_and_empty_days_left_out():
    # 2026-11-04 13:00 UTC = 14:00 in Zurich is the first null hour.
    raw = make_raw("2026-11-02T00:00:00+00:00", null_from=2 * 24 + 13)
    assert available_days(raw, NOW) == [date(2026, 11, 2), date(2026, 11, 3), date(2026, 11, 4)]
    body = build_day(raw, make_metas(), date(2026, 11, 4), NOW)
    assert body["hours"][-1]["time"] == "2026-11-04T13:00:00+01:00"
    assert len(body["hours"]) == 8
    assert all(len(f["properties"]["s"]) == 8 for f in body["points"]["features"])
    with pytest.raises(DayUnavailable) as error:
        build_day(raw, make_metas(), date(2026, 11, 5), NOW)
    assert error.value.days[-1] == date(2026, 11, 4)


def test_past_days_are_left_out():
    raw = make_raw("2026-11-01T00:00:00+00:00")
    now = datetime(2026, 11, 2, 23, 30, tzinfo=UTC)  # already 3 November in Zurich
    assert available_days(raw, now)[0] == date(2026, 11, 3)
    assert build_day(raw, make_metas(), None, now)["date"] == "2026-11-03"


def test_in_the_evening_the_default_day_is_tomorrow_but_today_stays():
    raw = make_raw("2026-11-02T00:00:00+00:00")
    evening = datetime(2026, 11, 2, 20, 30, tzinfo=UTC)  # 21:30 in Zurich, after the 20:00 hour
    body = build_day(raw, make_metas(), None, evening)
    assert body["date"] == "2026-11-03"
    assert body["days"][0] == "2026-11-02"
    assert build_day(raw, make_metas(), date(2026, 11, 2), evening)["date"] == "2026-11-02"
    # Up to the 20:00 hour itself, today is still the default.
    at_20 = datetime(2026, 11, 2, 19, 0, tzinfo=UTC)
    assert build_day(raw, make_metas(), None, at_20)["date"] == "2026-11-02"
    # Only today left, all past: still today rather than nothing.
    only_today = make_raw("2026-11-02T00:00:00+00:00", hours=24)
    assert build_day(only_today, make_metas(), None, evening)["date"] == "2026-11-02"


def test_an_hour_with_some_data_keeps_the_other_points_null():
    raw = make_raw("2026-11-02T00:00:00+00:00")
    index = day_hours(raw)[date(2026, 11, 2)][0]
    for location in raw[1:]:
        for name in wind.VARIABLES:
            location["hourly"][name][index] = None
    body = build_day(raw, make_metas(), date(2026, 11, 2), NOW)
    assert len(body["hours"]) == 15
    first, second = body["points"]["features"][:2]
    assert first["properties"]["s"][0] is not None
    assert (second["properties"]["s"][0], second["properties"]["d"][0], second["properties"]["g"][0]) == (
        None,
    ) * 3


# --- Model labels ---


def test_model_labels_at_the_run_boundaries():
    metas = make_metas()
    run = unix("2026-11-02T03:00:00+00:00")
    assert hour_model(run - HOUR, metas) == ("ICON-CH1", True)
    assert hour_model(run, metas) == ("ICON-CH1", False)
    assert hour_model(run + 30 * HOUR, metas) == ("ICON-CH1", False)
    assert hour_model(run + 31 * HOUR, metas) == ("ICON-CH1 + ICON-CH2", False)
    assert hour_model(run + 33 * HOUR, metas) == ("ICON-CH1 + ICON-CH2", False)
    assert hour_model(run + 34 * HOUR, metas) == ("ICON-CH2", False)


def test_missing_metas_give_unknown_runs_not_guesses():
    assert hour_model(unix("2026-11-02T10:00:00+00:00"), make_metas(None, None)) == ("ICON-CH", False)
    raw = make_raw("2026-11-02T00:00:00+00:00")
    body = build_day(raw, make_metas(ch1_run="2026-11-02T03:00:00+00:00", ch2_run=None), None, NOW)
    assert body["runs"] == {"ICON-CH1": "2026-11-02T03:00:00Z", "ICON-CH2": None}


def test_runs_that_had_not_settled_at_fetch_time_are_not_named():
    metas = make_metas()  # CH1 03:00Z available 05:00Z, usable 05:10Z; CH2 usable 02:10Z
    early = WindSnapshot(
        raw=make_raw("2026-11-02T00:00:00+00:00"), metas=metas, fetched_at=unix("2026-11-02T05:05:00+00:00")
    )
    assert settled_metas(metas, early.fetched_at) == {"ICON-CH1": None, "ICON-CH2": metas["ICON-CH2"]}
    body = wind.wind_response(early, False, None, NOW)
    assert body["runs"] == {"ICON-CH1": None, "ICON-CH2": "2026-11-02T00:00:00Z"}
    assert {h["model"] for h in body["hours"]} == {"ICON-CH"}
    assert not any(h["earlier_run"] for h in body["hours"])
    # The raw metas still drive the refetch once the run has settled.
    assert needs_refetch(early, metas, unix("2026-11-02T05:10:00+00:00"))
    settled = WindSnapshot(raw=early.raw, metas=metas, fetched_at=unix("2026-11-02T05:10:00+00:00"))
    assert wind.wind_response(settled, False, None, NOW)["runs"]["ICON-CH1"] == "2026-11-02T03:00:00Z"


def test_values_are_rounded_and_directions_stay_below_360():
    raw = make_raw("2026-11-02T00:00:00+00:00")
    props = build_day(raw, make_metas(), None, NOW)["points"]["features"][0]["properties"]
    assert props["d"][0] == 0  # 359.6 rounds to 360, which is north again
    assert all(isinstance(d, int) for d in props["d"])
    assert all(s == round(s, 1) and g == round(g, 1) for s, g in zip(props["s"], props["g"], strict=True))
    assert props["elev"] == 400


# --- Cache ---


def test_disk_cache_round_trip(tmp_path):
    snapshot = WindSnapshot(
        raw=make_raw("2026-11-02T00:00:00+00:00"), metas=make_metas(), fetched_at=1_793_000_000
    )
    path = tmp_path / "wind.json"
    save_snapshot(snapshot, path)
    assert load_snapshot(path, len(POINTS)) == snapshot
    assert load_snapshot(tmp_path / "missing.json", len(POINTS)) is None
    path.write_text("{not json", encoding="utf-8")
    assert load_snapshot(path, len(POINTS)) is None


def test_answers_of_the_wrong_shape_are_rejected():
    raw = make_raw("2026-11-02T00:00:00+00:00", hours=24)
    with pytest.raises(ValueError):
        check_forecast(raw[:-1], len(POINTS))
    raw[3]["hourly"]["wind_gusts_10m"] = raw[3]["hourly"]["wind_gusts_10m"][:-1]
    with pytest.raises(ValueError):
        check_forecast(raw, len(POINTS))
    with pytest.raises(ValueError):
        check_forecast({"error": True, "reason": "x"}, len(POINTS))


def test_refetch_only_when_a_newer_run_has_settled():
    metas = make_metas()
    usable = metas["ICON-CH1"]["last_run_availability_time"] + 600
    snapshot = WindSnapshot(raw=[], metas=metas, fetched_at=usable + 60)
    assert needs_refetch(None, metas, usable)
    assert not needs_refetch(snapshot, metas, usable + 120)
    newer = make_metas(ch1_run="2026-11-02T06:00:00+00:00")
    newer_usable = newer["ICON-CH1"]["last_run_availability_time"] + 600
    assert not needs_refetch(snapshot, newer, newer_usable - 1)
    assert needs_refetch(snapshot, newer, newer_usable)
    # Fetched before the run had settled: fetch again once it has.
    early = WindSnapshot(raw=[], metas=metas, fetched_at=usable - 300)
    assert needs_refetch(early, metas, usable)
    # No meta at all: refetch only when the cache is older than one ICON-CH2 interval.
    assert not needs_refetch(snapshot, make_metas(None, None), snapshot.fetched_at + 3600)
    assert needs_refetch(snapshot, make_metas(None, None), snapshot.fetched_at + 7 * 3600)


def test_answers_with_wrong_element_types_are_rejected(tmp_path):
    def broken(change):
        raw = make_raw("2026-11-02T00:00:00+00:00", hours=24)
        change(raw)
        return raw

    def iso_times(raw):
        for location in raw:
            location["hourly"]["time"] = [utc_iso(t) for t in location["hourly"]["time"]]

    def text_speed(raw):
        raw[5]["hourly"]["wind_speed_10m"][3] = "12.3"

    def bool_gust(raw):
        raw[7]["hourly"]["wind_gusts_10m"][0] = True

    def text_latitude(raw):
        raw[2]["latitude"] = "46.0"

    for change in (iso_times, text_speed, bool_gust, text_latitude):
        with pytest.raises(ValueError):
            check_forecast(broken(change), len(POINTS))
    # null is missing data, not an error.
    check_forecast(make_raw("2026-11-02T00:00:00+00:00", hours=24, null_from=12), len(POINTS))

    path = tmp_path / "wind.json"
    path.write_text(
        json.dumps({"raw": broken(text_speed), "metas": make_metas(), "fetched_at": 1_793_000_000}),
        encoding="utf-8",
    )
    assert load_snapshot(path, len(POINTS)) is None
    path.write_text(
        json.dumps({"raw": make_raw("2026-11-02T00:00:00+00:00", hours=24), "metas": [], "fetched_at": 1}),
        encoding="utf-8",
    )
    assert load_snapshot(path, len(POINTS)) is None


def test_a_meta_missing_from_the_cache_is_filled_in_without_a_grid_call(tmp_path):
    metas = make_metas()
    usable = metas["ICON-CH1"]["last_run_availability_time"] + 600
    # The CH2 meta.json failed when the grid was fetched, after both runs had settled.
    gappy = {"ICON-CH1": metas["ICON-CH1"], "ICON-CH2": None}
    snapshot = WindSnapshot(raw=make_raw("2026-11-02T00:00:00+00:00"), metas=gappy, fetched_at=usable + 60)
    assert not needs_refetch(snapshot, metas, usable + 600)
    assert fill_metas(snapshot, metas) == metas
    # Fetched before that run had settled: the data may lack it, so that does refetch.
    early = WindSnapshot(raw=snapshot.raw, metas={"ICON-CH1": None, "ICON-CH2": None}, fetched_at=usable - 60)
    assert needs_refetch(early, metas, usable + 600)
    assert fill_metas(early, metas)["ICON-CH1"] is None

    save_snapshot(snapshot, tmp_path / wind.CACHE_FILE)
    fake = FakeOpenMeteo(metas=metas)
    store = make_store(tmp_path, fake, now=usable + 600)
    current, stale = asyncio.run(refreshed(store))
    assert fake.forecast_calls == 0 and not stale
    assert current.metas == metas and current.raw == snapshot.raw
    assert load_snapshot(tmp_path / wind.CACHE_FILE, len(POINTS)).metas == metas


class FakeOpenMeteo:
    """Stands in for the network: counts calls, or fails like a timeout (or with `error`).

    `raw` answers the base grid's points; any other point gets a location made up for it, with
    hourly times from `detail_start` and its model cell moved to `cells[units]` if given."""

    def __init__(self, raw=None, metas=None, fail=False, error=None, gate=None):
        self.raw = raw if raw is not None else make_raw("2026-11-02T00:00:00+00:00")
        self.metas = metas or make_metas()
        self.fail = fail
        self.error = error
        self.gate = gate
        """An asyncio.Event the grid fetch waits for, to hold a refresh in flight."""
        self.detail_start = "2026-11-02T00:00:00+00:00"
        self.cells: dict[tuple[int, int], tuple[float, float]] = {}
        self.forecast_calls = 0
        """Forecast requests; the base grid takes two (599 + 158 points)."""
        self.requested: list[list] = []
        self.first_days: list[date] = []
        self.meta_calls = 0
        self.sleeps: list[float] = []

    async def get_metas(self):
        self.meta_calls += 1
        if self.fail:
            raise httpx2.ConnectTimeout("timed out")
        return self.metas

    async def get_forecast(self, points, first_day):
        self.forecast_calls += 1
        self.requested.append(points)
        self.first_days.append(first_day)
        await asyncio.sleep(0.01)  # give a parallel request the chance to slip in
        if self.gate is not None:
            await self.gate.wait()
        if self.error is not None:
            raise self.error
        if self.fail:
            raise httpx2.ReadTimeout("timed out")
        base = dict(zip((p.units for p in POINTS), self.raw, strict=False))
        return [base.get(point.units) or self.detail_location(point) for point in points]

    def detail_location(self, point):
        times = [unix(self.detail_start) + i * HOUR for i in range(168)]
        location = make_location(point, sum(point.units), times)
        if point.units in self.cells:
            location["latitude"], location["longitude"] = self.cells[point.units]
        return location

    async def sleep(self, seconds):
        self.sleeps.append(seconds)


def make_store(tmp_path, fake, now: float | None = None, clock=None):
    return WindStore(
        tmp_path,
        get_metas=fake.get_metas,
        get_forecast=fake.get_forecast,
        clock=clock or (lambda: NOW.timestamp() if now is None else now),
        sleep=fake.sleep,
    )


async def refreshed(store):
    """current(), then wait for the background refresh it may have started, and ask again."""
    await store.current()
    if store._refreshing is not None:
        await store._refreshing
    return await store.current()


def test_parallel_requests_fetch_once_and_restarts_reuse_the_disk_cache(tmp_path):
    fake = FakeOpenMeteo()
    store = make_store(tmp_path, fake)

    async def twice():
        return await asyncio.gather(store.current(), store.current())

    (first, stale), (second, _) = asyncio.run(twice())
    assert first is second and not stale
    assert fake.forecast_calls == 2 and fake.meta_calls == 1
    assert [len(points) for points in fake.requested] == [599, 158]
    assert first.raw == fake.raw

    restarted = make_store(tmp_path, fake, now=NOW.timestamp() + 3600)
    snapshot, _ = asyncio.run(refreshed(restarted))
    assert snapshot == first
    assert fake.forecast_calls == 2 and fake.meta_calls == 2


def test_request_retries_timeouts_then_gives_up(monkeypatch):
    monkeypatch.setattr(wind, "BACKOFF_SECONDS", (0, 0))
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) < 3:
            raise httpx2.ReadTimeout("timed out", request=request)
        return httpx2.Response(200, json={"ok": True})

    async def run(transport):
        async with httpx2.AsyncClient(transport=transport) as http:
            return await wind._request_json(http, "GET", "https://example.invalid/meta.json")

    assert asyncio.run(run(httpx2.MockTransport(handler))) == {"ok": True}
    assert len(calls) == 3

    bad_request = httpx2.MockTransport(lambda request: httpx2.Response(400, json={"error": True}))
    with pytest.raises(httpx2.HTTPStatusError):
        asyncio.run(run(bad_request))


class Clock:
    """A clock the fake network can move forward, like a slow request does."""

    def __init__(self, start: float):
        self.now = start

    def __call__(self) -> float:
        return self.now


def test_failures_back_off_from_the_end_of_the_refresh_and_double(tmp_path):
    clock = Clock(NOW.timestamp())
    fake = FakeOpenMeteo()

    async def slow_server_error(points, first_day):
        fake.forecast_calls += 1
        clock.now += 67  # each of the three attempts gets a slow 502 (one call each)
        request = httpx2.Request("POST", wind.FORECAST_URL)
        raise httpx2.HTTPStatusError("502", request=request, response=httpx2.Response(502, request=request))

    fake.get_forecast = slow_server_error
    store = make_store(tmp_path, fake, clock=clock)
    waits = []
    for _ in range(7):
        with pytest.raises(wind.WindUnavailable):
            asyncio.run(store.current())
        waits.append(store._next_check - clock.now)
        # Not due yet: the cold store answers 503 without asking Open-Meteo again.
        clock.now = store._next_check - 1
        with pytest.raises(wind.WindUnavailable):
            asyncio.run(store.current())
        clock.now = store._next_check
    assert waits == [60, 120, 240, 480, 960, 1800, 1800]
    assert fake.forecast_calls == 7 * 3

    # One success resets the backoff.
    store._get_forecast = FakeOpenMeteo().get_forecast
    asyncio.run(store.current())
    assert store._next_check - clock.now == wind.META_INTERVAL and store._failures == 0


def rate_limited(retry_after: str | None = None) -> httpx2.HTTPStatusError:
    request = httpx2.Request("POST", wind.FORECAST_URL)
    headers = {} if retry_after is None else {"Retry-After": retry_after}
    response = httpx2.Response(429, headers=headers, request=request)
    return httpx2.HTTPStatusError("429 Too Many Requests", request=request, response=response)


def test_rate_limits_are_not_retried_and_wait_as_asked(tmp_path, monkeypatch):
    monkeypatch.setattr(wind, "BACKOFF_SECONDS", (0, 0))
    calls = []

    def handler(request):
        calls.append(request)
        return httpx2.Response(429, json={"error": True, "reason": "Too many requests"})

    async def run():
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as http:
            return await wind._request_json(http, "POST", wind.FORECAST_URL)

    with pytest.raises(httpx2.HTTPStatusError):
        asyncio.run(run())
    assert len(calls) == 1

    at_0620 = NOW.timestamp() + 20 * 60
    store = make_store(tmp_path, FakeOpenMeteo(error=rate_limited("900")), now=at_0620)
    with pytest.raises(wind.WindUnavailable):
        asyncio.run(store.current())
    assert store._next_check == at_0620 + 900

    # Without Retry-After: until the next full hour, when the hourly limit resets.
    store = make_store(tmp_path, FakeOpenMeteo(error=rate_limited()), now=at_0620)
    with pytest.raises(wind.WindUnavailable):
        asyncio.run(store.current())
    assert store._next_check == unix("2026-11-02T07:00:00+00:00")

    later = rate_limited("Mon, 02 Nov 2026 06:50:00 GMT").response
    assert wind.rate_limit_wait(later, at_0620) == 30 * 60


def test_slow_open_meteo_hits_the_deadlines(tmp_path, monkeypatch):
    monkeypatch.setattr(wind, "META_DEADLINE", 0.05)
    monkeypatch.setattr(wind, "GRID_DEADLINE", 0.05)
    fake = FakeOpenMeteo(gate=asyncio.Event())  # never set: the grid fetch hangs
    slow_metas = fake.get_metas

    async def hanging_metas():
        await asyncio.sleep(10)
        return await slow_metas()

    fake.get_metas = hanging_metas
    store = make_store(tmp_path, fake)
    started = time.monotonic()
    with pytest.raises(wind.WindUnavailable):
        asyncio.run(store.current())
    assert time.monotonic() - started < 2
    assert fake.forecast_calls == 1  # the metas timed out, counted as missing; the grid timed out too


def test_due_refresh_runs_in_the_background_while_the_cache_answers(tmp_path):
    cached = WindSnapshot(
        raw=make_raw("2026-11-02T00:00:00+00:00"),
        metas=make_metas(ch1_run="2026-11-01T21:00:00+00:00"),
        fetched_at=unix("2026-11-02T00:00:00+00:00"),
    )
    save_snapshot(cached, tmp_path / wind.CACHE_FILE)
    newer = make_raw("2026-11-02T00:00:00+00:00")
    newer[0]["hourly"]["wind_speed_10m"][7] = 99.0

    async def scenario():
        fake = FakeOpenMeteo(raw=newer, gate=asyncio.Event())
        store = make_store(tmp_path, fake)
        first, second = await asyncio.gather(store.current(), store.current())
        # Both answered from the cache while the grid fetch hangs, and only one fetch started.
        assert first[0] == cached and second[0] == cached
        await asyncio.sleep(0.05)
        assert fake.forecast_calls == 1 and store._refreshing is not None
        await store.current()
        assert fake.forecast_calls == 1
        fake.gate.set()
        await store._refreshing
        snapshot, stale = await store.current()
        assert snapshot.raw == newer and not stale and fake.forecast_calls == 2

    asyncio.run(scenario())


# --- Endpoint ---


@pytest.fixture
def use_store(monkeypatch, tmp_path):
    """Point the endpoint at a store in tmp_path that talks to a fake Open-Meteo."""
    monkeypatch.setattr(main, "utc_now", lambda: NOW)

    def install(fake):
        monkeypatch.setattr(main, "wind_store", make_store(tmp_path, fake))
        return fake

    return install


def test_wind_endpoint_shape_and_default_date(use_store):
    use_store(FakeOpenMeteo())
    response = client.get("/api/layers/wind")
    assert response.status_code == 200
    body = response.json()
    assert body["date"] == "2026-11-02"
    assert body["days"] == [f"2026-11-0{d}" for d in range(2, 9)]
    assert body["level"] == "10 m above ground"
    assert body["units"] == {"speed": "km/h", "direction": "degrees the wind blows from (0 = north)"}
    assert body["source"] == "MeteoSwiss ICON-CH1/ICON-CH2 via Open-Meteo"
    assert body["runs"] == {"ICON-CH1": "2026-11-02T03:00:00Z", "ICON-CH2": "2026-11-02T00:00:00Z"}
    assert body["fetched_at"] == "2026-11-02T06:00:00Z"
    assert body["stale"] is False
    assert body["hours"][0] == {
        "time": "2026-11-02T06:00:00+01:00",
        "model": "ICON-CH1",
        "earlier_run": False,
    }
    assert body["points"]["type"] == "FeatureCollection"
    features = body["points"]["features"]
    assert len(features) == 757
    feature = features[0]
    assert feature["geometry"] == {"type": "Point", "coordinates": [5.7954, 45.8031]}
    assert set(feature["properties"]) == {"lvl", "elev", "s", "d", "g"}
    assert all(len(f["properties"][k]) == 15 for f in features for k in ("s", "d", "g"))


def test_wind_endpoint_other_day_and_errors(use_store):
    use_store(FakeOpenMeteo())
    later = client.get("/api/layers/wind", params={"date": "2026-11-04"}).json()
    assert later["date"] == "2026-11-04"
    assert {h["model"] for h in later["hours"]} == {"ICON-CH2"}

    missing = client.get("/api/layers/wind", params={"date": "2026-12-01"})
    assert missing.status_code == 404
    assert "2026-11-02" in missing.json()["detail"] and "2026-11-08" in missing.json()["detail"]
    for bad in ("tomorrow", "2026-11-2", "2026-02-30"):
        assert client.get("/api/layers/wind", params={"date": bad}).status_code == 422


def test_wind_endpoint_serves_stale_cache_when_open_meteo_fails(use_store, tmp_path):
    save_snapshot(
        WindSnapshot(
            raw=make_raw("2026-11-02T00:00:00+00:00"),
            metas=make_metas(),
            fetched_at=unix("2026-11-02T05:00:00+00:00"),
        ),
        tmp_path / wind.CACHE_FILE,
    )
    fake = use_store(FakeOpenMeteo(fail=True))
    # The cache answers at once and refreshes in the background; let that refresh fail first.
    asyncio.run(refreshed(main.wind_store))
    body = client.get("/api/layers/wind").json()
    assert body["stale"] is True
    assert body["fetched_at"] == "2026-11-02T05:00:00Z"
    assert fake.forecast_calls == 0


def test_cache_counts_as_stale_when_no_meta_json_answers(tmp_path):
    fake = FakeOpenMeteo(metas=make_metas(None, None))
    save_snapshot(
        WindSnapshot(raw=fake.raw, metas=make_metas(), fetched_at=int(NOW.timestamp()) - 3600),
        tmp_path / wind.CACHE_FILE,
    )
    snapshot, stale = asyncio.run(refreshed(make_store(tmp_path, fake)))
    assert stale and snapshot.metas == make_metas()
    assert fake.forecast_calls == 0


def test_unreadable_meta_json_counts_as_missing():
    assert wind.check_meta(make_metas()["ICON-CH1"]) is not None
    assert wind.check_meta({"last_run_initialisation_time": "soon"}) is None
    assert wind.check_meta([]) is None


def test_wind_endpoint_answers_503_without_any_data(use_store):
    use_store(FakeOpenMeteo(fail=True))
    response = client.get("/api/layers/wind")
    assert response.status_code == 503
    # The frontend puts its own "Wind data unavailable:" in front.
    assert response.json()["detail"] == (
        "Open-Meteo didn't answer and nothing is cached. Try again in a minute."
    )


def test_wind_endpoint_without_a_day_from_today_on(use_store, tmp_path):
    old = make_raw("2026-10-20T00:00:00+00:00")  # ends 2026-10-26
    save_snapshot(
        WindSnapshot(raw=old, metas=make_metas(), fetched_at=unix("2026-10-20T05:00:00+00:00")),
        tmp_path / wind.CACHE_FILE,
    )
    fake = use_store(FakeOpenMeteo(fail=True))
    response = client.get("/api/layers/wind")
    assert response.status_code == 503
    detail = response.json()["detail"]
    assert detail == (
        "The cached wind forecast has no hours from today on and Open-Meteo didn't answer. "
        "Try again in a minute."
    )
    assert "None" not in detail
    assert fake.meta_calls == 1  # this request waited for the refresh, as on a cold start
    # An explicit date is still a wrong date: 404.
    missing = client.get("/api/layers/wind", params={"date": "2026-11-03"})
    assert missing.status_code == 404
    assert missing.json()["detail"] == "No wind forecast for 2026-11-03. Available days: none."

    # Open-Meteo answered, but with nothing from today on.
    use_store(FakeOpenMeteo(raw=old))
    response = client.get("/api/layers/wind")
    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Open-Meteo's wind forecast has no hours from today on. Try again in a minute."
    )


def test_wind_layer_is_gzipped(use_store):
    use_store(FakeOpenMeteo())
    response = client.get("/api/layers/wind", headers={"Accept-Encoding": "gzip"})
    assert response.status_code == 200
    assert response.headers["content-encoding"] == "gzip"
    assert int(response.headers["content-length"]) < len(json.dumps(response.json())) / 3


def test_agent_stream_is_not_gzipped():
    run_input = {
        "threadId": "thread-1",
        "runId": "run-1",
        "state": {},
        "messages": [{"id": "msg-1", "role": "user", "content": "Hello"}],
        "tools": [],
        "context": [],
        "forwardedProps": {},
    }
    response = client.post(
        "/agent",
        json=run_input,
        headers={"Accept": "text/event-stream", "Accept-Encoding": "gzip"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "content-encoding" not in response.headers


def test_rate_limit_waits_are_capped_and_dates_are_gmt():
    now = 1_000_000.0
    huge = httpx2.Response(429, headers={"Retry-After": "99999999"})
    assert wind.rate_limit_wait(huge, now) == wind.MAX_RATE_LIMIT_WAIT
    dated = httpx2.Response(429, headers={"Retry-After": "Mon, 12 Jan 1970 14:00:00 -0000"})
    # 1970-01-12T14:00:00Z is 1,000,800 s after the epoch.
    assert wind.rate_limit_wait(dated, now) == 800


def test_nan_values_are_rejected():
    assert not wind._is_number(float("nan"))
    assert not wind._is_number(float("inf"))
    assert wind._is_number(3.5)


# --- ICON-CH2 refetch rule ---


def test_a_newer_icon_ch2_run_alone_waits_for_the_next_icon_ch1_refetch():
    metas = make_metas()  # CH1 03:00Z, CH2 00:00Z
    fetched = metas["ICON-CH1"]["last_run_availability_time"] + 600
    snapshot = WindSnapshot(raw=[], metas=metas, fetched_at=fetched)
    newer_ch2 = make_metas(ch2_run="2026-11-02T06:00:00+00:00")  # usable 08:10Z
    ch2_usable = newer_ch2["ICON-CH2"]["last_run_availability_time"] + 600
    assert ch2_usable - fetched < wind.CH2_ALONE_MAX_AGE
    assert not needs_refetch(snapshot, newer_ch2, ch2_usable)
    # ICON-CH1 stalled: its meta.json is missing ...
    assert needs_refetch(snapshot, {"ICON-CH1": None, "ICON-CH2": newer_ch2["ICON-CH2"]}, ch2_usable)
    # ... or the snapshot is older than 3.5 h.
    assert not needs_refetch(snapshot, newer_ch2, fetched + wind.CH2_ALONE_MAX_AGE)
    assert needs_refetch(snapshot, newer_ch2, fetched + wind.CH2_ALONE_MAX_AGE + 1)
    # The "fetched before the run settled" clause follows the same rule for ICON-CH2.
    early = WindSnapshot(raw=[], metas=newer_ch2, fetched_at=ch2_usable - 60)
    assert not needs_refetch(early, newer_ch2, ch2_usable + 60)
    assert needs_refetch(early, {"ICON-CH1": None, "ICON-CH2": newer_ch2["ICON-CH2"]}, ch2_usable + 60)
    # A newer ICON-CH1 run still refetches, and brings the new ICON-CH2 run along.
    both = make_metas(ch1_run="2026-11-02T06:00:00+00:00", ch2_run="2026-11-02T06:00:00+00:00")
    assert needs_refetch(snapshot, both, both["ICON-CH1"]["last_run_availability_time"] + 600)


# --- Call ledger and pacing ---


def test_call_ledger_survives_restarts_and_forgets_after_a_day(tmp_path):
    clock = Clock(NOW.timestamp())
    path = tmp_path / "calls.json"
    ledger = CallLedger(path, clock=clock)
    ledger.add(757, "base")
    clock.now += 3600
    ledger.add(120, "detail")
    restarted = CallLedger(path, clock=clock)
    assert restarted.entries() == [(NOW.timestamp(), 757, "base"), (NOW.timestamp() + 3600, 120, "detail")]
    assert restarted.used("detail", since=0) == 120
    clock.now = NOW.timestamp() + 24 * HOUR + 1
    assert restarted.entries() == [(NOW.timestamp() + 3600, 120, "detail")]
    restarted.add(1, "detail")
    assert len(json.loads(path.read_text(encoding="utf-8"))["calls"]) == 2  # pruned on disk too
    path.write_text("{not json", encoding="utf-8")
    assert CallLedger(path, clock=clock).entries() == []


def test_failed_requests_are_counted(tmp_path, monkeypatch):
    monkeypatch.setattr(wind, "BACKOFF_SECONDS", (0, 0))
    clock = Clock(NOW.timestamp())
    fake = FakeOpenMeteo()
    points = POINTS[:10]

    def run(error):
        ledger = CallLedger(tmp_path / f"calls-{fake.forecast_calls}.json", clock=clock)
        fake.error = error
        with pytest.raises(type(error)):
            asyncio.run(
                wind.fetch_paced(points, fake.get_forecast, ledger, "base", fake.sleep, first_day=NOW.date())
            )
        return [n for _, n, _ in ledger.entries()]

    # An error answer costs one call; 5xx is retried, each attempt counted.
    server_error = httpx2.HTTPStatusError(
        "500", request=httpx2.Request("POST", wind.FORECAST_URL), response=httpx2.Response(500)
    )
    assert run(server_error) == [1, 1, 1]
    assert run(rate_limited("60")) == [1]  # not retried
    # No answer at all: the server may have finished and charged it, so count it in full, and
    # don't retry it: three tries could cost three times the chunk.
    assert run(httpx2.ReadTimeout("timed out")) == [10]
    # No connection: never reached the server, so a retry can't double the cost.
    assert run(httpx2.ConnectError("refused")) == [1, 1, 1]


def test_requests_are_chunked_and_paced_to_the_minute_limit(tmp_path):
    clock = Clock(NOW.timestamp())
    fake = FakeOpenMeteo()
    ledger = CallLedger(tmp_path / "calls.json", clock=clock)
    points = [lattice_point(lat_u, lon_u) for lat_u in range(1840, 1880) for lon_u in range(300, 330)]
    assert len(points) == 1200
    send = fake.get_forecast

    async def slow_send(chunk, first_day):
        clock.now += 1  # a request takes a second
        return await send(chunk, first_day)

    async def sleep(seconds):
        fake.sleeps.append(seconds)
        clock.now += seconds

    raw = asyncio.run(wind.fetch_paced(points, slow_send, ledger, "detail", sleep, first_day=NOW.date()))
    assert [len(chunk) for chunk in fake.requested] == [599, 599, 2]
    assert [location["latitude"] for location in raw] == [p.lat + 0.00312 for p in points]
    # Usage below 600 lets a request through (Open-Meteo checks before it charges); the third
    # waits until the first is a minute old, plus 2 s.
    assert fake.sleeps == [61]
    assert [t - NOW.timestamp() for t, _, _ in ledger.entries()] == [1, 2, 64]


def test_minute_wait_and_budget_from_the_ledger(tmp_path):
    clock = Clock(NOW.timestamp())
    ledger = CallLedger(tmp_path / "calls.json", clock=clock)
    ledger.add(300, "base")
    clock.now += 10
    ledger.add(299, "detail")
    assert ledger.minute_wait() == 0  # 599 in the last minute: still allowed
    ledger.add(1, "detail")
    assert ledger.minute_wait() == 60 - 10 + 2
    clock.now += 60
    assert ledger.minute_wait() == 0
    # The detail budget counts detail calls only, over 24 h.
    assert ledger.budget_free_at("detail", 2200, 2500) is None  # fits now
    assert ledger.budget_free_at("detail", 2201, 2500) == NOW.timestamp() + 10 + 24 * HOUR
    # Over a shorter window, only the calls inside it count.
    assert ledger.budget_free_at("base", 300, 300, window=60) is None
    clock.now -= 30
    assert ledger.budget_free_at("base", 1, 300, window=60) == NOW.timestamp() + 60


# --- Detail ---

BOX = (46.5, 8.0, 46.6, 8.1)  # south, west, north, east; central Switzerland, in the mask


def make_detail(tmp_path, fake, clock=None, budget=DETAIL_DAILY_CALLS):
    clock = clock or Clock(NOW.timestamp())
    base = make_store(tmp_path, fake, clock=clock)
    detail = DetailStore(
        base, get_metas=fake.get_metas, get_forecast=fake.get_forecast, clock=clock, sleep=fake.sleep, budget=budget
    )
    return base, detail


def detail_day(detail, box=BOX, level=3, day=date(2026, 11, 2)):
    return asyncio.run(detail.day(day, detail.points(*box, level), level, NOW))


def detail_requests(fake):
    base_keys = {p.units for p in POINTS}
    return [chunk for chunk in fake.requested if chunk[0].units not in base_keys]


def test_detail_points_are_the_finer_lattice_minus_the_base_grid():
    base = frozenset(p.units for p in POINTS)
    points = detail_points(*BOX, 3, base)
    # 0.05° lattice: lat 46.5, 46.55, 46.6 x lon 8.0, 8.05, 8.1, minus the four 0.1° mask points.
    assert sorted(p.units for p in points) == [(1860, 322), (1862, 320), (1862, 322), (1862, 324), (1864, 322)]
    assert {p.lvl for p in points} == {3}
    level4 = detail_points(*BOX, 4, base)
    assert len(level4) == 5 * 5 - 4 and {p.lvl for p in level4} == {3, 4}
    # Float edges of lattice values, and a box reaching past the bbox, which is clamped.
    assert len(detail_points(46.05, 8.05, 46.15, 8.15, 3, base)) == 9 - 1
    corner = detail_points(47.7, 10.5, 48.5, 11.5, 3, base)
    assert max(p.units for p in corner) == (1912, 422)
    assert detail_points(48.0, 11.0, 49.0, 12.0, 3, base) == []
    # Level 2 points outside the mask are detail points too.
    outside = detail_points(45.8, 9.2, 45.9, 9.4, 3, base)
    assert 2 in {p.lvl for p in outside}
    with pytest.raises(TooManyPoints):
        detail_points(45.8, 5.8, 47.8, 10.6, 4, base)


def test_detail_is_aligned_to_the_base_hours_and_cached_points_cost_nothing(tmp_path):
    fake = FakeOpenMeteo()
    # Detail locations start an hour later: values are matched by time, not position.
    fake.detail_start = "2026-11-02T06:00:00+00:00"
    base, detail = make_detail(tmp_path, fake)
    body = detail_day(detail)
    snapshot, _ = asyncio.run(base.current())
    assert body["date"] == "2026-11-02" and body["level"] == 3
    assert body["base_fetched_at"] == utc_iso(snapshot.fetched_at) == "2026-11-02T06:00:00Z"
    assert body["runs"] == {"ICON-CH1": "2026-11-02T03:00:00Z", "ICON-CH2": "2026-11-02T00:00:00Z"}
    assert body["hours"][0] == "2026-11-02T06:00:00+01:00" and len(body["hours"]) == 15
    features = body["points"]["features"]
    assert len(features) == 5
    first = features[0]
    assert set(first["properties"]) == {"lvl", "elev", "s", "d", "g"}
    # 06:00 Swiss time is 05:00 UTC, before the detail data starts; 07:00 is its first hour.
    assert first["properties"]["s"][0] is None and first["properties"]["s"][1] is not None
    units = sum((1860, 322))
    assert first["properties"]["s"][1] == round((units % 7) * 4.04, 1)
    assert len(detail_requests(fake)) == 1

    meta_calls, ledger = fake.meta_calls, list(base.ledger.entries())
    again = detail_day(detail)
    assert again == body
    assert len(detail_requests(fake)) == 1 and fake.meta_calls == meta_calls
    assert base.ledger.entries() == ledger
    assert base.ledger.used("detail", since=0) == 5


def test_detail_drops_points_that_got_the_same_model_cell(tmp_path):
    fake = FakeOpenMeteo()
    base_point = next(p for p in POINTS if p.units == (1860, 320))
    # (1862, 320) gets the base point's cell; (1862, 324) and the finer (1863, 324) share one.
    fake.cells = {
        (1862, 320): (base_point.lat + 0.00312, base_point.lon - 0.00456),
        (1863, 324): (46.55 + 0.00312, 8.1 - 0.00456),
    }
    _, detail = make_detail(tmp_path, fake)
    coordinates = [f["geometry"]["coordinates"] for f in detail_day(detail, level=4)["points"]["features"]]
    assert [round(base_point.lon - 0.00456, 4), round(base_point.lat + 0.00312, 4)] not in coordinates
    assert coordinates.count([round(8.1 - 0.00456, 4), round(46.55 + 0.00312, 4)]) == 1
    assert len(coordinates) == len(set(map(tuple, coordinates))) == 21 - 2


def test_detail_budget_refuses_all_or_nothing_with_a_retry_time(tmp_path):
    clock = Clock(NOW.timestamp())
    fake = FakeOpenMeteo()
    _, detail = make_detail(tmp_path, fake, clock=clock, budget=8)
    detail_day(detail)  # 5 calls
    clock.now += 600
    with pytest.raises(DetailPaused) as paused:
        detail_day(detail, box=(46.7, 8.0, 46.8, 8.1))  # 5 more would make 10 > 8
    assert paused.value.retry_at == NOW.timestamp() + 24 * HOUR
    assert str(paused.value) == (
        "Finer wind arrows are paused until 07:00 to stay within Open-Meteo's free daily limit."
    )
    assert len(detail_requests(fake)) == 1
    # The cached area still answers, for free.
    assert len(detail_day(detail)["points"]["features"]) == 5


def test_parallel_detail_requests_fetch_once(tmp_path):
    fake = FakeOpenMeteo()
    base, detail = make_detail(tmp_path, fake)
    asyncio.run(refreshed(base))

    async def twice():
        points = detail.points(*BOX, 3)
        return await asyncio.gather(*(detail.day(date(2026, 11, 2), points, 3, NOW) for _ in range(2)))

    first, second = asyncio.run(twice())
    assert first == second
    assert len(detail_requests(fake)) == 1


def test_detail_cache_is_dropped_when_the_base_snapshot_changes(tmp_path):
    clock = Clock(NOW.timestamp())
    fake = FakeOpenMeteo()
    _, detail = make_detail(tmp_path, fake, clock=clock)
    detail_day(detail)
    # A newer ICON-CH1 run has settled: the detail fetch refreshes the base first.
    fake.metas = make_metas(ch1_run="2026-11-02T06:00:00+00:00")
    clock.now = fake.metas["ICON-CH1"]["last_run_availability_time"] + 600
    base_requests = fake.forecast_calls - len(detail_requests(fake))
    body = detail_day(detail, box=(46.7, 8.0, 46.8, 8.1))
    assert fake.forecast_calls - len(detail_requests(fake)) == base_requests + 2
    assert body["base_fetched_at"] == utc_iso(clock.now)
    assert body["runs"]["ICON-CH1"] == "2026-11-02T06:00:00Z"
    # The first area was dropped with the old snapshot and costs calls again.
    detail_day(detail)
    assert len(detail_requests(fake)) == 3


def test_detail_cache_is_dropped_when_a_newer_run_settles(tmp_path):
    clock = Clock(NOW.timestamp())
    fake = FakeOpenMeteo()
    base, detail = make_detail(tmp_path, fake, clock=clock)
    detail_day(detail)
    # Only ICON-CH2 is newer: the base keeps its snapshot, the detail must not mix runs.
    fake.metas = make_metas(ch2_run="2026-11-02T06:00:00+00:00")
    clock.now = fake.metas["ICON-CH2"]["last_run_availability_time"] + 600
    body = detail_day(detail, box=(46.7, 8.0, 46.8, 8.1))
    assert body["runs"] == {"ICON-CH1": "2026-11-02T03:00:00Z", "ICON-CH2": "2026-11-02T06:00:00Z"}
    assert body["base_fetched_at"] == "2026-11-02T06:00:00Z"
    assert asyncio.run(base.current())[0].fetched_at == NOW.timestamp()
    detail_day(detail)
    assert len(detail_requests(fake)) == 3


def test_detail_rate_limit_leaves_the_base_backoff_alone(tmp_path):
    clock = Clock(NOW.timestamp())
    fake = FakeOpenMeteo()
    base, detail = make_detail(tmp_path, fake, clock=clock)
    asyncio.run(refreshed(base))
    next_check = base._next_check
    fake.error = rate_limited("120")
    with pytest.raises(DetailUnavailable) as busy:
        detail_day(detail)
    assert str(busy.value) == "Open-Meteo is busy; finer arrows in a minute."
    assert busy.value.retry_after == 120
    assert base._failures == 0 and base._next_check == next_check and not base._stale
    # Until the wait is over, Open-Meteo isn't asked again.
    clock.now += 60
    requests = fake.forecast_calls
    with pytest.raises(DetailUnavailable) as still:
        detail_day(detail)
    assert still.value.retry_after == 60 and fake.forecast_calls == requests


def test_detail_for_an_unavailable_day(tmp_path):
    fake = FakeOpenMeteo()
    _, detail = make_detail(tmp_path, fake)
    with pytest.raises(DayUnavailable):
        detail_day(detail, day=date(2026, 12, 1))
    assert detail_requests(fake) == []


@pytest.fixture
def use_detail(monkeypatch, tmp_path):
    """Point both wind endpoints at stores in tmp_path that talk to a fake Open-Meteo."""
    monkeypatch.setattr(main, "utc_now", lambda: NOW)

    def install(fake, budget=DETAIL_DAILY_CALLS):
        base, detail = make_detail(tmp_path, fake, budget=budget)
        monkeypatch.setattr(main, "wind_store", base)
        monkeypatch.setattr(main, "wind_detail_store", detail)
        return fake

    return install


def detail_params(**changes):
    south, west, north, east = BOX
    return {"date": "2026-11-02", "south": south, "west": west, "north": north, "east": east, "level": 3} | changes


def test_detail_endpoint_shape(use_detail):
    use_detail(FakeOpenMeteo())
    response = client.get("/api/layers/wind/detail", params=detail_params())
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"date", "level", "base_fetched_at", "runs", "fetched_at", "hours", "points"}
    assert body["fetched_at"] == "2026-11-02T06:00:00Z"
    base = client.get("/api/layers/wind", params={"date": "2026-11-02"}).json()
    assert body["hours"] == [h["time"] for h in base["hours"]]
    assert body["base_fetched_at"] == base["fetched_at"] and body["runs"] == base["runs"]
    assert body["points"]["type"] == "FeatureCollection" and len(body["points"]["features"]) == 5


def test_detail_endpoint_rejects_bad_requests(use_detail):
    use_detail(FakeOpenMeteo())
    for bad in (
        {"level": 5},
        {"level": 2},
        {"south": 46.7},
        {"east": 7.9},
        {"south": "nan"},
        {"north": "inf"},
        {"date": "2026-02-30"},
        {"south": 45.8, "west": 5.8, "north": 47.8, "east": 10.6, "level": 4},
    ):
        assert client.get("/api/layers/wind/detail", params=detail_params(**bad)).status_code == 422, bad
    too_many = client.get(
        "/api/layers/wind/detail", params=detail_params(south=45.8, west=5.8, north=47.8, east=10.6, level=4)
    )
    assert "Zoom in further" in too_many.json()["detail"]
    missing = client.get("/api/layers/wind/detail", params=detail_params(date="2026-12-01"))
    assert missing.status_code == 404 and "Available days: 2026-11-02" in missing.json()["detail"]


def test_detail_endpoint_answers_429_when_the_budget_is_spent(use_detail):
    use_detail(FakeOpenMeteo(), budget=4)
    response = client.get("/api/layers/wind/detail", params=detail_params())
    assert response.status_code == 429
    # Nothing spent yet, but 5 points never fit into 4: wait a day.
    assert response.json() == {
        "detail": "Finer wind arrows are paused until 07:00 to stay within Open-Meteo's free daily limit.",
        "retry_at": "2026-11-03T06:00:00Z",
    }
    assert response.headers["retry-after"] == str(24 * HOUR)


def test_detail_endpoint_answers_503_when_open_meteo_is_busy(use_detail):
    fake = use_detail(FakeOpenMeteo())
    assert client.get("/api/layers/wind").status_code == 200
    fake.error = rate_limited("90")
    response = client.get("/api/layers/wind/detail", params=detail_params())
    assert response.status_code == 503
    assert response.json()["detail"] == "Open-Meteo is busy; finer arrows in a minute."
    assert response.headers["retry-after"] == "90"
    # Other failures: 503 without Retry-After, like the base endpoint.
    use_detail(FakeOpenMeteo())
    assert client.get("/api/layers/wind").status_code == 200
    main.wind_store._get_forecast = FakeOpenMeteo(fail=True).get_forecast
    main.wind_detail_store._get_forecast = main.wind_store._get_forecast
    other = client.get("/api/layers/wind/detail", params=detail_params())
    assert other.status_code == 503 and "retry-after" not in other.headers
    assert other.json()["detail"] == "Open-Meteo didn't answer for the finer arrows. Try again in a minute."


# --- Budget and run consistency under real-world timing ---


class TickingClock(Clock):
    """A clock that moves on by itself, 1 ms per read, as time.time does across awaits."""

    def __call__(self) -> float:
        self.now += 0.001
        return self.now


def test_detail_budget_is_decided_on_the_ledgers_own_clock(tmp_path):
    fake = FakeOpenMeteo()
    base, detail = make_detail(tmp_path, fake, clock=TickingClock(NOW.timestamp()))
    body = detail_day(detail)  # empty ledger: must fetch, not "pause until now"
    assert len(body["points"]["features"]) == 5
    assert base.ledger.used("detail", since=0) == 5 and len(detail_requests(fake)) == 1
    # Every request of a fetch asks for the week from the UTC day the fetch started.
    assert set(fake.first_days) == {NOW.date()}


def test_base_refetches_stay_under_a_ceiling_while_open_meteo_times_out(tmp_path):
    clock = Clock(NOW.timestamp())
    fake = FakeOpenMeteo()
    sends: list[tuple[float, int]] = []

    async def slow_timeout(points, first_day):
        sends.append((clock.now, len(points)))
        clock.now += 60  # the read timeout
        raise httpx2.ReadTimeout("timed out")

    fake.get_forecast = slow_timeout
    store = make_store(tmp_path, fake, clock=clock)
    while clock.now < NOW.timestamp() + 24 * HOUR:
        with pytest.raises(wind.WindUnavailable):
            asyncio.run(store.current())
        clock.now = max(clock.now, store._next_check)
    n = len(POINTS)
    for t, _ in sends:
        hour = sum(calls for s, calls in sends if t - HOUR < s <= t)
        day = sum(calls for s, calls in sends if t - 24 * HOUR < s <= t)
        assert hour <= wind.BASE_FETCHES_PER_HOUR * n and day <= wind.BASE_FETCHES_PER_DAY * n
    # One request per refresh (no retries of a timeout), and far fewer than the ~48 backoff cycles.
    assert all(calls == 599 for _, calls in sends) and len(sends) == 11
    assert store.ledger.used("base", since=0) <= wind.BASE_FETCHES_PER_DAY * n


def test_detail_never_spends_more_than_its_budget_on_timeouts(tmp_path):
    fake = FakeOpenMeteo()
    base, detail = make_detail(tmp_path, fake, budget=8)
    asyncio.run(refreshed(base))
    fake.error = httpx2.ReadTimeout("timed out")
    with pytest.raises(DetailUnavailable):
        detail_day(detail)
    assert len(detail_requests(fake)) == 1  # not retried
    assert base.ledger.used("detail", since=0) == 5 <= 8


def test_chunks_sent_on_both_sides_of_midnight_utc_share_one_time_axis(tmp_path):
    clock = Clock(unix("2026-11-02T23:59:30+00:00"))
    ledger = CallLedger(tmp_path / "calls.json", clock=clock)
    ledger.add(599, "base")
    points = [lattice_point(lat_u, lon_u) for lat_u in range(1840, 1860) for lon_u in range(300, 335)]
    assert len(points) == 700
    sent_at = []

    async def send(chunk, first_day):
        # Open-Meteo's axis starts at 00:00 UTC of the requested start date.
        sent_at.append(clock.now)
        times = [unix(f"{first_day.isoformat()}T00:00:00+00:00") + i * HOUR for i in range(168)]
        return [make_location(point, i, times) for i, point in enumerate(chunk)]

    async def sleep(seconds):
        clock.now += seconds

    raw = asyncio.run(wind.fetch_paced(points, send, ledger, "detail", sleep, first_day=date(2026, 11, 2)))
    assert len(raw) == 700
    assert sent_at[0] < unix("2026-11-03T00:00:00+00:00") < sent_at[1]  # the minute wait crossed midnight
    assert raw[0]["hourly"]["time"][0] == raw[-1]["hourly"]["time"][0] == unix("2026-11-02T00:00:00+00:00")


def test_a_clock_set_back_neither_stalls_the_pacing_nor_unsorts_the_ledger(tmp_path):
    clock = Clock(NOW.timestamp())
    ledger = CallLedger(tmp_path / "calls.json", clock=clock)
    ledger.add(599, "base")
    clock.now += 62
    ledger.add(158, "base")
    clock.now -= 600  # the system clock is corrected backwards by ten minutes
    # The entries "from the future" count as made now: at most one minute's wait, not ten.
    assert ledger.minute_wait() == 60 + 2
    ledger.add(5, "detail")
    times = [t for t, _, _ in ledger.entries()]
    assert times == sorted(times) and max(times) == clock.now
    assert ledger.budget_free_at("detail", 5, 10) is None


def test_detail_refuses_to_fetch_when_meta_json_fails(tmp_path):
    clock = Clock(NOW.timestamp())  # base and area A at 06:00Z: ICON-CH1 03Z, ICON-CH2 00Z
    fake = FakeOpenMeteo()
    base, detail = make_detail(tmp_path, fake, clock=clock)
    detail_day(detail)
    # 08:12Z: ICON-CH1 06Z has settled (08:10Z), the base hasn't refetched yet, and ICON-CH1's
    # meta.json fails for this request. Open-Meteo may already serve 06Z for new points.
    clock.now = unix("2026-11-02T08:12:00+00:00")
    good = make_metas(ch1_run="2026-11-02T06:00:00+00:00")
    fake.metas = {"ICON-CH1": None, "ICON-CH2": good["ICON-CH2"]}
    base._next_check = clock.now + 300
    with pytest.raises(DetailUnavailable) as unavailable:
        detail_day(detail, box=(46.7, 8.0, 46.8, 8.1))
    assert unavailable.value.retry_after is None
    fake.metas = dict.fromkeys(fake.metas)  # all of meta.json timed out: the same
    with pytest.raises(DetailUnavailable):
        detail_day(detail, box=(46.7, 8.0, 46.8, 8.1))
    assert len(detail_requests(fake)) == 1
    # The cached area still answers, under its own run.
    assert detail_day(detail)["runs"]["ICON-CH1"] == "2026-11-02T03:00:00Z"
    # Once meta.json answers again, the base refreshes first and the new area gets the 06Z label.
    fake.metas = good
    body = detail_day(detail, box=(46.7, 8.0, 46.8, 8.1))
    assert body["runs"]["ICON-CH1"] == "2026-11-02T06:00:00Z"
    assert body["base_fetched_at"] == utc_iso(clock.now) == utc_iso(asyncio.run(base.current())[0].fetched_at)


def test_detail_with_an_unknown_run_in_the_cache_still_fetches(tmp_path):
    # The base was fetched while ICON-CH2's meta.json failed: its run is unknown in the cache too,
    # so a failing ICON-CH2 meta.json loses nothing and the points are labelled unknown.
    fake = FakeOpenMeteo(metas={**make_metas(), "ICON-CH2": None})
    _, detail = make_detail(tmp_path, fake)
    body = detail_day(detail)
    assert body["runs"] == {"ICON-CH1": "2026-11-02T03:00:00Z", "ICON-CH2": None}
    assert len(detail_requests(fake)) == 1


def test_detail_waits_for_a_newer_run_to_settle_and_keeps_its_cache(tmp_path):
    clock = Clock(unix("2026-11-02T08:20:00+00:00"))
    fake = FakeOpenMeteo(metas=make_metas(ch1_run="2026-11-02T06:00:00+00:00"))
    base, detail = make_detail(tmp_path, fake, clock=clock)
    detail_day(detail)
    # 09:05Z: ICON-CH2 06Z is published (09:00Z) but settles only at 09:10Z.
    clock.now = unix("2026-11-02T09:05:00+00:00")
    fake.metas = make_metas(ch1_run="2026-11-02T06:00:00+00:00", ch2_run="2026-11-02T07:00:00+00:00")
    with pytest.raises(DetailUnavailable) as waiting:
        detail_day(detail, box=(46.7, 8.0, 46.8, 8.1))
    assert str(waiting.value) == "A newer model run is on its way; finer arrows in a few minutes."
    assert waiting.value.retry_after == 300
    assert len(detail_requests(fake)) == 1
    # The cache isn't dropped meanwhile: the cached area answers for free, under its known runs.
    assert detail_day(detail)["runs"]["ICON-CH2"] == "2026-11-02T00:00:00Z"
    clock.now += 300
    body = detail_day(detail, box=(46.7, 8.0, 46.8, 8.1))
    assert body["runs"]["ICON-CH2"] == "2026-11-02T07:00:00Z" and len(detail_requests(fake)) == 2


def test_detail_waits_while_the_base_cannot_fetch_a_newer_icon_ch1_run(tmp_path):
    clock = Clock(unix("2026-11-02T08:00:00+00:00"))
    fake = FakeOpenMeteo()  # ICON-CH1 03Z
    base, detail = make_detail(tmp_path, fake, clock=clock)
    asyncio.run(refreshed(base))
    # A base refresh has just failed: the store backs off. Then ICON-CH1 06Z settles.
    base._failures, base._next_check = 1, unix("2026-11-02T08:30:00+00:00")
    fake.metas = make_metas(ch1_run="2026-11-02T06:00:00+00:00")
    clock.now = unix("2026-11-02T08:20:00+00:00")
    with pytest.raises(DetailUnavailable) as waiting:
        detail_day(detail)
    # Detail from 06Z would carry the base day's 03Z hour labels (model mix, earlier run).
    assert str(waiting.value) == "A newer model run is on its way; finer arrows in a few minutes."
    assert detail_requests(fake) == [] and asyncio.run(base.current())[0].fetched_at == unix(
        "2026-11-02T08:00:00+00:00"
    )
