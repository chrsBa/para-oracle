"""Multi-model comparison tests. They never touch the network: answers and metas are built here."""

import asyncio
from datetime import date, datetime

import httpx2
import pytest

from para_oracle.tools.model_compare import (
    AGENT_DAILY_CALLS,
    CACHE_SECONDS,
    CALLS_PER_COMPARISON,
    MODELS,
    VARIABLES,
    ComparisonUnavailable,
    ModelComparison,
    compare_hour,
    comparison_tool,
    direction_width,
    forecast_params,
)
from para_oracle.open_meteo_calls import CallLedger
from para_oracle.wind import SWISS

DAY = date(2026, 11, 5)
NOW = datetime(2026, 11, 4, 20, 0, tzinfo=SWISS).timestamp()
LAT, LON = 46.906, 8.6906


def make_answer(day: date = DAY, speed=lambda m, h: 10.0 + m, gust=None, direction=lambda m, h: 200.0) -> dict:
    """A multi-model answer for one UTC day: `speed(model_index, utc_hour)` and so on."""
    start = int(datetime(day.year, day.month, day.day, tzinfo=SWISS).timestamp()) + 3600  # 00:00 UTC in winter
    times = [start + h * 3600 for h in range(24)]
    hourly: dict[str, list] = {"time": times}
    for m, model in enumerate(MODELS):
        hourly[f"wind_speed_10m_{model.api_id}"] = [speed(m, h) for h in range(24)]
        hourly[f"wind_gusts_10m_{model.api_id}"] = [
            None if speed(m, h) is None else (gust(m, h) if gust else speed(m, h) * 2) for h in range(24)
        ]
        hourly[f"wind_direction_10m_{model.api_id}"] = [
            None if speed(m, h) is None else direction(m, h) for h in range(24)
        ]
    return {"latitude": LAT, "longitude": LON, "elevation": 1834.0, "hourly": hourly}


def make_metas(run: float = NOW - 4 * 3600) -> dict[str, dict]:
    return {
        m.meta_id: {"last_run_initialisation_time": int(run), "last_run_availability_time": int(run) + 3600}
        for m in MODELS
    }


def make_store(tmp_path, answer=None, now=NOW, clock=None, error=None):
    sent = []

    async def send(lat, lon, day):
        sent.append((lat, lon, day))
        if error:
            raise error
        return answer or make_answer(day)

    async def metas():
        return make_metas()

    async def sleep(_):
        pass

    clock = clock or (lambda: now)
    ledger = CallLedger(tmp_path / "calls.json", clock=clock)
    return ModelComparison(ledger, send=send, get_metas=metas, sleep=sleep, clock=clock), sent


def test_direction_width_wraps_around_north():
    assert direction_width([350, 10]) == 20
    assert direction_width([10, 350, 0]) == 20
    assert direction_width([90, 270]) == 180
    assert direction_width([200]) == 0


def test_compare_hour_takes_the_worst_spread():
    good = compare_hour({"a": (10, 20, 200), "b": (12, 22, 210), "c": (14, 25, 220)})
    assert good == {"speed_range_kmh": 4, "gust_range_kmh": 5, "direction_width_deg": 20, "agreement": "good"}
    # Speeds agree, but the direction spans the wrap from W to E over N: 160°.
    poor = compare_hour({"a": (10, 20, 280), "b": (12, 22, 0), "c": (14, 25, 80)})
    assert poor["direction_width_deg"] == 160
    assert poor["agreement"] == "poor"


def test_compare_hour_ignores_calm_directions_and_needs_three_models():
    calm = compare_hour({"a": (2, 5, 0), "b": (12, 22, 200), "c": (14, 25, 210)})
    assert calm["direction_width_deg"] == 10
    assert compare_hour({"a": (10, 20, 200), "b": (12, 22, 210)}) == {"agreement": "too few models"}


def test_forecast_params_ask_for_all_models_and_one_day():
    params = forecast_params(LAT, LON, DAY)
    assert params["models"].split(",") == [m.api_id for m in MODELS]
    assert params["hourly"].split(",") == list(VARIABLES)
    assert params["start_date"] == params["end_date"] == "2026-11-05"
    # Open-Meteo weighs variables x models / 10 per location: the ledger must round that up.
    assert CALLS_PER_COMPARISON >= len(VARIABLES) * len(MODELS) / 10


def test_compare_builds_swiss_hours_and_leaves_ecmwf_out_of_the_agreement(tmp_path):
    # ECMWF (last model) disagrees wildly; the four fine models agree.
    answer = make_answer(speed=lambda m, h: 60.0 if m == len(MODELS) - 1 else 10.0 + m)
    store, sent = make_store(tmp_path, answer)
    result = asyncio.run(store.compare(LAT, LON, DAY))
    assert sent == [(LAT, LON, DAY)]
    assert [h["time"][11:16] for h in result["hours"]] == [f"{h:02d}:00" for h in range(6, 21)]
    assert result["hours"][0]["time"] == "2026-11-05T06:00:00+01:00"
    assert result["agreement_hours"]["good"] == 15
    assert result["hours"][0]["wind"]["ECMWF IFS (reference)"]["speed_kmh"] == 60
    assert [m["in_agreement"] for m in result["models"]] == [True, True, True, True, False]
    assert result["models"][0]["run"] == "2026-11-04T15:00:00Z"
    assert store.ledger.used("agent", 0) == CALLS_PER_COMPARISON


def test_hours_beyond_a_models_horizon_are_left_out(tmp_path):
    # ICON-CH1 (0) and ICON-D2 (2) stop at 12 UTC: only CH2 and AROME stay in the spread.
    answer = make_answer(speed=lambda m, h: None if m in (0, 2) and h >= 12 else 10.0)
    store, _ = make_store(tmp_path, answer)
    hours = asyncio.run(store.compare(LAT, LON, DAY))["hours"]
    late = next(h for h in hours if h["time"].startswith("2026-11-05T14"))
    assert "ICON-CH1 (MeteoSwiss)" not in late["wind"]
    assert late["agreement"] == "too few models"


def test_a_comparison_is_cached_for_the_same_point_and_day(tmp_path):
    now = [NOW]
    store, sent = make_store(tmp_path, clock=lambda: now[0])
    asyncio.run(store.compare(LAT, LON, DAY))
    asyncio.run(store.compare(LAT + 0.0001, LON, DAY))
    assert len(sent) == 1
    now[0] += CACHE_SECONDS
    asyncio.run(store.compare(LAT, LON, DAY))
    assert len(sent) == 2


def test_spent_budget_refuses_without_a_request(tmp_path):
    store, sent = make_store(tmp_path)
    store.ledger.add(AGENT_DAILY_CALLS - 1, "agent")
    with pytest.raises(ComparisonUnavailable, match="budget"):
        asyncio.run(store.compare(LAT, LON, DAY))
    assert sent == []


def test_a_failed_request_costs_one_call_and_is_not_retried(tmp_path):
    error = httpx2.HTTPStatusError("boom", request=httpx2.Request("GET", "x"), response=httpx2.Response(500))
    store, sent = make_store(tmp_path, error=error)
    with pytest.raises(ComparisonUnavailable):
        asyncio.run(store.compare(LAT, LON, DAY))
    assert len(sent) == 1
    assert store.ledger.used("agent", 0) == 1


@pytest.mark.parametrize(
    ("lat", "lon", "day", "why"),
    [
        (48.5, 8.0, DAY, "must lie in"),
        (LAT, LON, date(2026, 11, 3), "date must lie"),
        (LAT, LON, date(2026, 11, 9), "date must lie"),
    ],
)
def test_points_outside_the_map_and_far_days_are_refused(tmp_path, lat, lon, day, why):
    store, sent = make_store(tmp_path)
    with pytest.raises(ValueError, match=why):
        asyncio.run(store.compare(lat, lon, day))
    assert sent == []


def test_the_tool_returns_errors_for_the_agent_to_pass_on(tmp_path):
    store, _ = make_store(tmp_path)
    tool = comparison_tool(store)
    assert "Invalid request" in asyncio.run(tool(LAT, LON, "tomorrow"))["error"]
    assert "Invalid request" in asyncio.run(tool(10.0, LON, "2026-11-05"))["error"]
    assert asyncio.run(tool(LAT, LON, "2026-11-05"))["date"] == "2026-11-05"
