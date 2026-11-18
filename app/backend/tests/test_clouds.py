"""Cloud layer tests: cells, values and the endpoint. They never touch the network."""

from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient

from para_oracle import main
from para_oracle.clouds import CloudsUnavailable, cloud_day
from para_oracle.wind import MASK, DayUnavailable, WindSnapshot, check_forecast, grid_points

client = TestClient(main.app, base_url="http://127.0.0.1")

POINTS = grid_points()
START = int(datetime(2026, 11, 2, tzinfo=UTC).timestamp())
TIMES = [START + h * 3600 for h in range(7 * 24)]
NOW = datetime(2026, 11, 2, 6, 0, tzinfo=UTC)  # 07:00 in Zurich


def location(point, clouds: bool = True) -> dict:
    hourly = {
        "time": TIMES,
        "wind_speed_10m": [10.0] * len(TIMES),
        "wind_direction_10m": [200.0] * len(TIMES),
        "wind_gusts_10m": [20.0] * len(TIMES),
    }
    if clouds:
        hourly |= {
            "cloud_cover_low": [80.4] * len(TIMES),
            "cloud_cover_mid": [20.0] * len(TIMES),
            "cloud_cover_high": [None] * len(TIMES),
            # 20,900 m: no layer covers half the sky, every other hour.
            "cloud_base": [1234.6 if i % 2 else 20900.0 for i in range(len(TIMES))],
        }
    return {"latitude": point.lat, "longitude": point.lon, "elevation": 812.4, "hourly": hourly}


def snapshot(clouds: bool = True) -> WindSnapshot:
    raw = check_forecast([location(p, clouds) for p in POINTS], len(POINTS))
    return WindSnapshot(raw=raw, metas={"ICON-CH1": None, "ICON-CH2": None}, fetched_at=int(NOW.timestamp()))


def test_cells_tile_the_mask_on_the_wind_hours():
    body = cloud_day(snapshot(), False, date(2026, 11, 2), NOW)
    cells = body["cells"]["features"]
    assert len(cells) == len(MASK)
    assert len(body["hours"]) == 15 and body["hours"][0]["time"] == "2026-11-02T06:00:00+01:00"
    first = cells[0]
    point = POINTS[first["properties"]["i"]]
    assert point.units in MASK
    ring = first["geometry"]["coordinates"][0]
    assert ring[0] == [round(point.lon - 0.05, 3), round(point.lat - 0.05, 3)]
    assert ring[2] == [round(point.lon + 0.05, 3), round(point.lat + 0.05, 3)]
    props = first["properties"]
    assert props["elev"] == 812
    assert props["low"][:2] == [80, 80] and props["mid"][0] == 20 and props["high"][0] is None
    # 06:00 Swiss is 05:00 UTC, an odd hour: a real base; 07:00 has none.
    assert props["base"][:2] == [1235, None]
    assert all(len(c["properties"][k]) == 15 for c in cells for k in ("low", "mid", "high", "base"))


def test_old_snapshots_serve_the_wind_but_no_clouds():
    old = snapshot(clouds=False)  # check_forecast accepts it
    with pytest.raises(CloudsUnavailable, match="next model run"):
        cloud_day(old, False, date(2026, 11, 2), NOW)


def test_past_and_missing_days():
    with pytest.raises(DayUnavailable):
        cloud_day(snapshot(), False, date(2026, 11, 1), NOW)
    with pytest.raises(DayUnavailable):
        cloud_day(snapshot(), False, date(2026, 12, 1), NOW)


class Store:
    def __init__(self, snap: WindSnapshot) -> None:
        self.snap = snap

    async def current(self):
        return self.snap, True


def test_endpoint(monkeypatch):
    monkeypatch.setattr(main, "utc_now", lambda: NOW)
    monkeypatch.setattr(main, "wind_store", Store(snapshot()))
    body = client.get("/api/layers/clouds", params={"date": "2026-11-03"}).json()
    assert body["date"] == "2026-11-03" and body["stale"] is True
    assert body["cells"]["type"] == "FeatureCollection"
    assert client.get("/api/layers/clouds", params={"date": "2026-12-01"}).status_code == 404
    assert client.get("/api/layers/clouds", params={"date": "soon"}).status_code == 422

    monkeypatch.setattr(main, "wind_store", Store(snapshot(clouds=False)))
    response = client.get("/api/layers/clouds", params={"date": "2026-11-03"})
    assert response.status_code == 503 and "next model run" in response.json()["detail"]


class FakeWindStore:
    def __init__(self, snap: WindSnapshot):
        self.snap = snap

    async def current(self):
        return self.snap, False


def test_show_clouds_on_map_checks_the_day_and_sends_the_map_event(monkeypatch):
    import asyncio

    from para_oracle.tools import clouds as clouds_tool

    monkeypatch.setattr(clouds_tool, "utc_now", lambda: NOW)
    show = clouds_tool.clouds_tools(FakeWindStore(snapshot()))[0]
    result = asyncio.run(show("2026-11-03", view="base", latitude=46.7, longitude=7.8))
    assert result.return_value == {"shown_on_map": True, "date": "2026-11-03", "view": "base"}
    assert result.metadata.name == clouds_tool.MAP_EVENT == "clouds"
    assert result.metadata.value == {"date": "2026-11-03", "view": "base", "focus": {"latitude": 46.7, "longitude": 7.8}}

    # A day the forecast doesn't have, a point abroad, and a forecast without clouds.
    assert "Days with one: 2026-11-02" in asyncio.run(show("2026-11-20"))["error"]
    assert "outside Switzerland" in asyncio.run(show("2026-11-03", latitude=48.5, longitude=7.8))["error"]
    assert "Invalid request" in asyncio.run(show("tomorrow"))["error"]
    old = clouds_tool.clouds_tools(FakeWindStore(snapshot(clouds=False)))[0]
    assert "cloud layer" in asyncio.run(old("2026-11-03"))["error"]
