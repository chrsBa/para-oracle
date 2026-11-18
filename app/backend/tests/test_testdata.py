"""Test data mode (para_oracle/testdata/): the switch, and that the made-up answers fit the parsers."""

import json
from datetime import UTC, datetime, timedelta

import httpx2
import pytest
from fastapi.testclient import TestClient

from para_oracle import main, rain, testdata
from para_oracle.airspace import ab
from para_oracle.testdata import services, world
from para_oracle.wind import SWISS, check_forecast

TEST = {"X-Para-Data": "test"}


@pytest.fixture
def offline(monkeypatch):
    """Any request that really leaves fails the test."""

    async def refuse(self, request):
        raise AssertionError(f"went to the network: {request.url}")

    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", refuse)


@pytest.fixture
def test_stores(monkeypatch, tmp_path):
    stores = main.build_stores(tmp_path, "test-data", testdata.UnlimitedLedger(tmp_path / "ledger.json"))
    monkeypatch.setattr(main, "_test_stores", lambda: stores)
    return stores


def test_the_header_switches_a_request_to_the_test_stores_and_back(offline, test_stores, tmp_path):
    client = TestClient(main.app, base_url="http://127.0.0.1")
    tomorrow = (datetime.now(SWISS).date() + timedelta(days=1)).isoformat()
    response = client.get(f"/api/layers/wind?date={tomorrow}", headers=TEST)
    assert response.status_code == 200
    assert response.json()["date"] == tomorrow
    assert test_stores.wind_store.path.exists() and tmp_path in test_stores.wind_store.path.parents
    assert testdata.active() is False  # reset after the request


def test_routes_and_airspace_answer_offline(offline, test_stores):
    client = TestClient(main.app, base_url="http://127.0.0.1")
    tomorrow = (datetime.now(SWISS).date() + timedelta(days=1)).isoformat()
    trip = client.get(
        "/api/route-to-launch",
        params={"latitude": 46.906, "longitude": 8.6906, "name": "Ruogig", "from_place": "Zürich", "date": tomorrow, "time": "08:00"},
        headers=TEST,
    )
    assert trip.status_code == 200, trip.text
    assert [s["step"] for s in trip.json()["result"]["steps"]][:2] == ["to_the_bottom", "up"]
    airspace = client.get(f"/api/layers/airspace?date={tomorrow}", headers=TEST)
    if not (ab.CACHE / "shv-airspaces.json").exists():
        pytest.skip("no cached SHV airspaces")
    assert airspace.status_code == 200
    assert airspace.json()["dabs"]["activations"] >= 1


def form_for(points, variables, models="meteoswiss_icon_seamless"):
    first = datetime.now(UTC).date()
    return {
        "latitude": ",".join(str(lat) for lat, _ in points),
        "longitude": ",".join(str(lon) for _, lon in points),
        "hourly": ",".join(variables),
        "models": models,
        "start_date": first.isoformat(),
        "end_date": (first + timedelta(days=6)).isoformat(),
    }


def test_forecast_has_the_open_meteo_shape():
    variables = ("wind_speed_10m", "wind_direction_10m", "wind_gusts_10m", "cloud_cover_low", "cloud_base")
    many = services.forecast(form_for([(46.7, 7.8), (46.9, 8.6)], variables))
    check_forecast(many, 2)
    assert len(many[0]["hourly"]["time"]) == 7 * 24
    one = services.forecast(form_for([(46.7, 7.8)], ("wind_speed_700hPa", "geopotential_height_700hPa")))
    assert isinstance(one, dict) and one["hourly"]["geopotential_height_700hPa"][0] > 2500
    compared = services.forecast(form_for([(46.7, 7.8)], ("wind_speed_10m",), "meteoswiss_icon_ch1,dwd_icon_d2"))
    assert {"wind_speed_10m_meteoswiss_icon_ch1", "wind_speed_10m_dwd_icon_d2"} <= compared["hourly"].keys()


def test_the_week_follows_the_weekdays():
    assert [w.label for w in world.WEEK][2] == "south föhn"
    wednesday = datetime(2026, 11, 18, 13, tzinfo=SWISS).timestamp()
    lugano, zurich = world.pressure_msl(46.0, wednesday), world.pressure_msl(47.38, wednesday)
    assert lugano - zurich > 8  # a föhn gradient
    monday = datetime(2026, 11, 23, 13, tzinfo=SWISS).timestamp()
    assert world.rain(46.8, 8.2, 1000, monday)[1] >= 50


def test_rain_files_parse():
    points = rain.parse_points(services.rain_points_csv())
    assert len(points) > 500
    stamp = (datetime.now(UTC) - timedelta(hours=1)).strftime("%Y%m%d%H00")
    series = rain.parse_series(services.rain_series_csv(stamp, "jww003i0"), "jww003i0")
    assert points[0].id in series.values


def test_a_lift_connection_and_a_trail_network():
    near = services.stations_near(46.906, 8.6906)
    top = next((s for s, _ in near if s.kind == "top"), None)
    assert top is not None and top.bottom in services._stations
    answer = services.connections({"from": "Zürich", "to": top.id, "date": "2026-11-19", "time": "08:00", "limit": "3"})
    sections = answer["connections"][0]["sections"]
    assert sections[-1]["journey"]["category"] == "PB"
    assert len(answer["connections"]) == 3
    page = services.identify({"layers": "all:ch.swisstopo.swisstlm3d-wanderwege", "geometry": "8.6,46.85,8.72,46.92", "limit": "200"})
    rest = services.identify({"layers": "all:ch.swisstopo.swisstlm3d-wanderwege", "geometry": "8.6,46.85,8.72,46.92", "limit": "200", "offset": "200"})
    assert len(page["results"]) == 200 and rest["results"]


def test_dabs_ids_match_the_airspaces_they_activate():
    features = [{"properties": {"Name": "LS-R8 Test", "DABS": True}, "geometry": {"type": "Point", "coordinates": [8.0, 46.8]}}]
    today = datetime.now(SWISS).date()
    dabs = services.dabs_for(today, features, today)
    assert dabs["items"][0]["id"].replace("-", "") in ab.designators("LS-R8 Test")
    assert "error" in services.dabs_for(today + timedelta(days=3), features, today)


def test_unfaked_hosts_are_left_alone():
    assert services.answer(httpx2.Request("POST", "https://api.anthropic.com/v1/messages", content=json.dumps({}))) is None
