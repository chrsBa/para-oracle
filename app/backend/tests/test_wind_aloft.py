"""Wind-aloft tests. They never touch the network: answers are built here."""

import asyncio
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from para_oracle import main
from para_oracle.open_meteo_calls import AGENT_DAILY_CALLS, CallLedger
from para_oracle.wind import SWISS
from para_oracle.tools.wind_aloft import (
    ABOVE_GROUND_M,
    ABOVE_SEA_M,
    CACHE_SECONDS,
    PRESSURE_HPA,
    SURFACE_M,
    VARIABLES,
    AloftUnavailable,
    WindAloft,
    aloft_tools,
    calls_for,
    column,
    nearest,
    region_points,
)

DAY = date(2026, 11, 5)
NOW = datetime(2026, 11, 4, 20, 0, tzinfo=SWISS).timestamp()
LAT, LON = 46.906, 8.6906
# Pressure level heights in metres, as Open-Meteo's geopotential heights read in November.
LEVEL_Z = {900: 1065, 850: 1538, 800: 2036, 700: 3113, 600: 4322}


def make_location(terrain: float = 1872.0, speed=lambda z: z / 100, direction=lambda z: 200.0) -> dict:
    """One location for 7 UTC days from 2026-11-04; wind given as functions of the height above sea level."""
    start = int(datetime(2026, 11, 4, 1, tzinfo=SWISS).timestamp())  # 00:00 UTC
    times = [start + h * 3600 for h in range(7 * 24)]
    hourly: dict[str, list] = {"time": times}
    for h in SURFACE_M:
        hourly[f"wind_speed_{h}m"] = [speed(terrain + h)] * len(times)
        hourly[f"wind_direction_{h}m"] = [direction(terrain + h)] * len(times)
    for p in PRESSURE_HPA:
        z = LEVEL_Z[p]
        hourly[f"wind_speed_{p}hPa"] = [speed(z)] * len(times)
        hourly[f"wind_direction_{p}hPa"] = [direction(z)] * len(times)
        hourly[f"geopotential_height_{p}hPa"] = [z] * len(times)
    return {"latitude": LAT, "longitude": LON, "elevation": terrain, "hourly": hourly}


def make_store(tmp_path, clock=None, location=None):
    sent = []

    async def send(points, first_day):
        sent.append(list(points))
        answer = [location or make_location() for _ in points]
        # Open-Meteo answers one location with an object, several with a list.
        return answer[0] if len(answer) == 1 else answer

    async def meta():
        run = int(NOW) - 4 * 3600
        return {"last_run_initialisation_time": run, "last_run_availability_time": run + 3600}

    async def sleep(_):
        pass

    clock = clock or (lambda: NOW)
    ledger = CallLedger(tmp_path / "calls.json", clock=clock)
    return WindAloft(ledger, send=send, get_meta=meta, sleep=sleep, clock=clock), sent


def test_nearest_takes_the_closest_model_height_and_the_higher_on_a_tie():
    levels = [(1010, 5, 350), (1080, 8, 355), (1120, 9, 10), (2000, 20, 200)]
    assert nearest(levels, 1100, 0) == [9, 10, 1120]  # tie between 1,080 and 1,120 m
    assert nearest(levels, 1500, 1000) == [9, 10, 120]  # above ground: height above the base
    assert nearest(levels, 5000, 0) == [20, 200, 2000]
    assert nearest(levels, 999, 0) is None  # below the terrain (the 10 m level minus 10 m)
    assert nearest([], 1500, 0) is None


def test_pressure_levels_under_the_surface_layer_are_dropped():
    location = make_location(terrain=1872.0)
    heights = [z for z, _, _ in column(location["hourly"], 0, 1872.0)]
    # 900, 850 and 800 hPa (2,036 m) lie below terrain + 180 m = 2,052 m.
    assert heights == [1882, 1952, 1992, 2052, 3113, 4322]


def test_profile_heights_and_below_ground(tmp_path):
    store, _ = make_store(tmp_path)
    result = asyncio.run(store.profile(LAT, LON, DAY))
    hours = result["hours"]
    assert [h["time"][11:16] for h in hours] == [f"{h:02d}:00" for h in range(6, 21)]
    above_sea = hours[0]["above_sea_level"]
    assert len(above_sea) == len(ABOVE_SEA_M) and len(hours[0]["above_ground"]) == len(ABOVE_GROUND_M)
    # 1,000 and 1,500 m lie under the 1,872 m terrain.
    assert above_sea[:2] == [None, None]
    # Speed is height / 100 in the test column. 2,000 m takes 1,992 m (terrain + 120), 2,500 m
    # the 180 m level at 2,052 m (448 m off; 700 hPa at 3,113 m is 613 m off).
    assert above_sea[ABOVE_SEA_M.index(2000)] == [19.92, 200, 1992]
    assert above_sea[ABOVE_SEA_M.index(2500)] == [20.52, 200, 2052]
    above_ground = hours[0]["above_ground"]
    assert above_ground[ABOVE_GROUND_M.index(100)][2] == 120  # tie between 80 and 120 m
    assert above_ground[ABOVE_GROUND_M.index(200)][2] == 180
    assert above_ground[ABOVE_GROUND_M.index(1000)] == [31.13, 200, 1241]
    assert result["pressure_level_heights_m"]["700 hPa"] == 3113
    assert result["icon_d2_run"] == "2026-11-04T15:00:00Z"


def test_costs_round_up_and_the_whole_country_is_164_points():
    assert len(VARIABLES) == 23
    assert calls_for(1) == 3
    assert calls_for(164) == 378
    assert len(region_points(45.8, 5.8, 47.8, 10.6)) == 164


def test_columns_are_cached_and_shared_between_point_and_region(tmp_path):
    now = [NOW]
    store, sent = make_store(tmp_path, clock=lambda: now[0])
    asyncio.run(store.region(46.7, 8.3, 47.1, 8.7, DAY, None))
    points = sent[0]
    assert store.ledger.used("agent", 0) == calls_for(len(points))
    # A point on the region's lattice is already cached.
    asyncio.run(store.profile(points[0][0], points[0][1], DAY))
    assert len(sent) == 1
    now[0] += CACHE_SECONDS
    asyncio.run(store.profile(points[0][0], points[0][1], DAY))
    assert len(sent) == 2


def test_region_summary_counts_points_over_the_limit(tmp_path):
    store, sent = make_store(tmp_path)
    result = asyncio.run(store.region(46.7, 8.3, 47.1, 8.7, DAY, 25))
    rows = {row["height"]: row for row in result["per_height"]}
    n = len(sent[0])
    assert rows["1000 m above sea level"] == {"height": "1000 m above sea level", "points_with_data": 0}
    assert rows["3000 m above sea level"]["points_over_limit"] == n
    assert rows["2500 m above sea level"]["points_over_limit"] == 0  # 20.5 km/h from 2,052 m
    assert rows["2000 m above sea level"]["points_near_ground"] == n  # 128 m above the terrain
    assert rows["3000 m above sea level"]["max"]["model_height_m"] == 3113
    assert set(rows) == {f"{h} m above sea level" for h in ABOVE_SEA_M} | {"500 m above ground", "1000 m above ground"}


def test_spent_budget_refuses_without_a_request(tmp_path):
    store, sent = make_store(tmp_path)
    store.ledger.add(AGENT_DAILY_CALLS - 100, "agent")
    with pytest.raises(AloftUnavailable, match="378 Open-Meteo calls"):
        asyncio.run(store.region(45.8, 5.8, 47.8, 10.6, DAY, None))
    assert sent == []


@pytest.mark.parametrize("day", [date(2026, 11, 3), date(2026, 11, 10)])
def test_days_outside_the_forecast_are_refused(tmp_path, day):
    store, sent = make_store(tmp_path)
    with pytest.raises(ValueError, match="date must lie"):
        asyncio.run(store.profile(LAT, LON, day))
    assert sent == []


def test_tools_return_errors_for_the_agent(tmp_path):
    store, _ = make_store(tmp_path)
    profile, region = aloft_tools(store)
    assert "Invalid request" in asyncio.run(profile(LAT, LON, "soon"))["error"]
    assert "Invalid request" in asyncio.run(region(47, 8, 46, 9, "2026-11-05"))["error"]
    assert "no grid point" in asyncio.run(region(40.0, 0.0, 40.5, 0.5, "2026-11-05"))["error"]


def test_layer_endpoint_serves_the_cache_and_never_fetches(monkeypatch, tmp_path):
    store, sent = make_store(tmp_path)
    monkeypatch.setattr(main, "wind_aloft_store", store)
    client = TestClient(main.app, base_url="http://127.0.0.1")
    empty = client.get("/api/layers/wind-aloft", params={"date": "2026-11-05", "height_m": 2500, "above": "sea"})
    assert empty.status_code == 200 and empty.json()["points"] == [] and sent == []
    asyncio.run(store.region(46.7, 8.3, 47.1, 8.7, DAY, None))
    body = client.get("/api/layers/wind-aloft", params={"date": "2026-11-05", "height_m": 500, "above": "ground"}).json()
    assert len(body["points"]) == len(sent[0])
    assert body["points"][0]["speed_kmh"][0] == 20.52
    assert body["points"][0]["model_height_m"][0] == 180
    bad = client.get("/api/layers/wind-aloft", params={"date": "2026-11-05", "height_m": 300, "above": "ground"})
    assert bad.status_code == 422


def test_region_leaves_out_heights_near_the_ground(tmp_path):
    # Terrain at 1,850 m: 2,000 m above sea level is 150 m above ground, 2,500 m is 650 m.
    store, _ = make_store(tmp_path, location=make_location(terrain=1850.0))
    result = asyncio.run(store.region(46.7, 8.3, 47.1, 8.7, DAY, None))
    rows = {row["height"]: row for row in result["per_height"]}
    n = result["points"]
    assert rows["2000 m above sea level"] == {"height": "2000 m above sea level", "points_with_data": 0, "points_near_ground": n}
    assert rows["1500 m above sea level"] == {"height": "1500 m above sea level", "points_with_data": 0}  # below ground
    assert rows["2500 m above sea level"]["points_with_data"] == n
    assert "points_near_ground" not in rows["2500 m above sea level"]
    # The map gets nothing there either, while the point profile keeps it.
    layer = store.layer(DAY, 2000, "sea")
    assert all(v is None for point in layer["points"] for v in point["speed_kmh"])
    profile = asyncio.run(store.profile(46.8, 8.4, DAY))
    assert profile["hours"][0]["above_sea_level"][ABOVE_SEA_M.index(2000)][2] == 2030
