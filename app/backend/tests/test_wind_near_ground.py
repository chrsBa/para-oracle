"""Near-ground wind tests. They never touch the network: answers are built here."""

import asyncio
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from para_oracle import main
from para_oracle.open_meteo_calls import DAY_LIMIT, MAP_RESERVE, CallLedger, agent_free_at
from para_oracle.wind import SWISS, WindSnapshot, grid_points
from para_oracle.tools.wind_near_ground import (
    CH_MODEL,
    DWD_MODEL,
    MAX_POINTS,
    NearGroundUnavailable,
    WindNearGround,
    near_ground_tool,
    region_keys,
)

DAY = date(2026, 11, 5)
NOW = datetime(2026, 11, 4, 20, 0, tzinfo=SWISS).timestamp()
START = int(datetime(2026, 11, 4, 1, tzinfo=SWISS).timestamp())  # 00:00 UTC
TIMES = [START + h * 3600 for h in range(7 * 24)]
VALLEY = (46.85, 8.6, 47.0, 8.75)


def dwd_location() -> dict:
    n = len(TIMES)
    return {
        "elevation": 1000.0,
        "hourly": {
            "time": TIMES,
            "wind_speed_120m": [12.0] * n,
            "wind_direction_120m": [200.0] * n,
            "wind_speed_180m": [18.0] * n,
            "wind_direction_180m": [210.4] * n,
        },
    }


def ch_location(speed: float = 6.0) -> dict:
    n = len(TIMES)
    return {
        "elevation": 1000.0,
        "hourly": {
            "time": TIMES,
            "wind_speed_10m": [speed] * n,
            "wind_direction_10m": [190.0] * n,
            "wind_gusts_10m": [speed * 2] * n,
        },
    }


class FakeBase:
    """The map's WindStore: a snapshot over the base grid."""

    def __init__(self):
        self.points = grid_points()
        self.snapshot = WindSnapshot(raw=[ch_location(9.0) for _ in self.points], metas={}, fetched_at=int(NOW))

    async def current(self):
        return self.snapshot, False


def make_store(tmp_path, base=None, clock=None):
    sent = []

    async def send(model, variables, keys, first_day):
        sent.append((model, list(keys)))
        answer = [dwd_location() if model == DWD_MODEL else ch_location() for _ in keys]
        return answer[0] if len(answer) == 1 else answer

    async def sleep(_):
        pass

    clock = clock or (lambda: NOW)
    ledger = CallLedger(tmp_path / "calls.json", clock=clock)
    return WindNearGround(ledger, base, send=send, sleep=sleep, clock=clock), sent


def test_resolution_adapts_to_the_box():
    step, keys = region_keys(*VALLEY)
    assert step == 1 and len(keys) == 49  # 0.025°
    step, keys = region_keys(46.5, 8.0, 47.2, 9.0)
    assert step == 2 and len(keys) <= MAX_POINTS  # 0.05°
    step, keys = region_keys(45.8, 5.8, 47.8, 10.6)
    assert step == 4 and len(keys) == 646  # 0.1°, all of Switzerland
    assert region_keys(40.0, 0.0, 40.5, 0.5) == (1, [])


def test_heights_take_the_nearest_model_height(tmp_path):
    store, sent = make_store(tmp_path)
    result = asyncio.run(store.region(*VALLEY, DAY, 10))
    rows = {row["height"]: row for row in result["per_height"]}
    assert rows["10 m above ground"]["max"]["speed_kmh"] == 6.0
    assert rows["100 m above ground"]["model_height_m"] == 120
    assert rows["100 m above ground"]["max"]["speed_kmh"] == 12.0
    assert rows["200 m above ground"]["max"] | {"from_deg": 210} == rows["200 m above ground"]["max"]
    assert rows["200 m above ground"]["points_over_limit"] == 49
    assert rows["10 m above ground"]["points_over_limit"] == 0
    assert result["max_gust_10m"]["gust_kmh"] == 12.0
    assert result["grid_deg"] == 0.025
    # Without the map's grid, 10 m is fetched too: 49 + 49 calls.
    assert [model for model, _ in sent] == [DWD_MODEL, CH_MODEL]
    assert store.ledger.used("agent", 0) == 98


def test_10_m_comes_from_the_map_grid_where_it_has_the_point(tmp_path):
    store, sent = make_store(tmp_path, base=FakeBase())
    result = asyncio.run(store.region(45.8, 5.8, 47.8, 10.6, DAY, None))
    # Every 0.1° point within 10 km of Switzerland is on the base grid: no 10 m request. 646
    # points go out in two requests (599 at most each).
    assert [(model, len(keys)) for model, keys in sent] == [(DWD_MODEL, 599), (DWD_MODEL, 47)]
    assert store.ledger.used("agent", 0) == 646
    assert result["per_height"][0]["max"]["speed_kmh"] == 9.0
    # Finer points are not on it.
    store2, sent2 = make_store(tmp_path / "2", base=FakeBase())
    asyncio.run(store2.region(*VALLEY, DAY, None))
    assert [model for model, _ in sent2] == [DWD_MODEL, CH_MODEL]
    assert len(sent2[1][1]) < 49


def test_cached_points_cost_nothing(tmp_path):
    store, sent = make_store(tmp_path)
    asyncio.run(store.region(*VALLEY, DAY, None))
    asyncio.run(store.region(46.9, 8.65, 46.95, 8.7, DAY, None))
    assert len(sent) == 2


def test_the_agent_leaves_the_map_its_reserve(tmp_path):
    ledger = CallLedger(tmp_path / "calls.json", clock=lambda: NOW)
    ledger.add(DAY_LIMIT - MAP_RESERVE - 50, "base")
    assert agent_free_at(ledger, 50) is None
    assert agent_free_at(ledger, 51) is not None
    store, sent = make_store(tmp_path)
    store.ledger.add(DAY_LIMIT - MAP_RESERVE - 50, "detail")
    with pytest.raises(NearGroundUnavailable, match="98 Open-Meteo calls"):
        asyncio.run(store.region(*VALLEY, DAY, None))
    assert sent == []


def test_tool_errors(tmp_path):
    store, _ = make_store(tmp_path)
    tool = near_ground_tool(store)
    assert "Invalid request" in asyncio.run(tool(*VALLEY, "2026-11-10"))["error"]
    assert "no grid point" in asyncio.run(tool(40.0, 0.0, 40.5, 0.5, "2026-11-05"))["error"]
    # The whole map at 0.1° (646 points) fits MAX_POINTS, so any box gets an answer.
    assert len(region_keys(40.0, 0.0, 50.0, 20.0)[1]) == 646


def test_layer_endpoint_serves_near_ground_heights(monkeypatch, tmp_path):
    store, _ = make_store(tmp_path)
    monkeypatch.setattr(main, "near_ground_store", store)
    client = TestClient(main.app, base_url="http://127.0.0.1")
    params = {"date": "2026-11-05", "height_m": 200, "above": "ground"}
    assert client.get("/api/layers/wind-aloft", params=params).json()["points"] == []
    asyncio.run(store.region(*VALLEY, DAY, None))
    body = client.get("/api/layers/wind-aloft", params=params).json()
    assert len(body["points"]) == 49 and body["model_height_m"] == 180
    assert body["points"][0]["speed_kmh"][0] == 18.0
