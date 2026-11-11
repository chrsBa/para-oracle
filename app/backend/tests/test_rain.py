"""Rain tests: MeteoSwiss local forecast files, the run choice, the cache. They never touch the network."""

import asyncio
from datetime import UTC, datetime

import httpx2
import pytest

from para_oracle.rain import (
    POINTS_URL,
    REFRESH_SECONDS,
    STALE_SECONDS,
    RainStore,
    RainUnavailable,
    is_rainy,
    latest_run,
    parse_points,
    parse_series,
)
from para_oracle.wind import SWISS

POINTS = (
    "point_id;point_type_id;station_abbr;postal_code;point_name;point_type_de;point_type_fr;point_type_it;"
    "point_type_en;point_height_masl;point_coordinates_lv95_east;point_coordinates_lv95_north;"
    "point_coordinates_wgs84_lat;point_coordinates_wgs84_lon\n"
    "53;1;INT;;Interlaken;Station;Station;Stazione;Station;578.0;2633000;1169000;46.672033;7.87045\n"
    "1029;3;;;Niesen;Berg;Montagne;Montagna;Mountain;2362.0;2616000;1163000;46.646194;7.652372\n"
)
ITEM_URL = "https://data.geo.admin.ch/api/stac/v1/collections/ch.meteoschweiz.ogd-local-forecasting/items"


def series_file(parameter: str, values: dict[str, list[str]], first: str = "202611110900") -> str:
    """One parameter file: hourly values per point id from the UTC time `first`."""
    start = datetime.strptime(first, "%Y%m%d%H%M").replace(tzinfo=UTC).timestamp()
    lines = [f"point_id;point_type_id;Date;{parameter}"]
    for point, row in values.items():
        for i, value in enumerate(row):
            stamp = datetime.fromtimestamp(start + i * 3600, UTC).strftime("%Y%m%d%H%M")
            lines.append(f"{point};1;{stamp};{value}")
    return "\n".join(lines) + "\n"


def item(*runs: str, parameters=("rre150h0", "rp0003i0", "jww003i0")) -> dict:
    assets = {}
    for run in runs:
        for p in (*parameters, "fu3010h0"):
            name = f"vnut12.lssw.{run}.{p}.csv"
            assets[name] = {"href": f"https://files/{name}"}
    return {"assets": assets}


def test_parse_points():
    interlaken, niesen = parse_points(POINTS)
    assert (interlaken.id, interlaken.kind, interlaken.height_m) == (53, "weather station", 578.0)
    assert (niesen.name, niesen.kind, niesen.lat) == ("Niesen", "mountain", 46.646194)


def test_parse_series_and_lookup():
    series = parse_series(series_file("rre150h0", {"53": ["0.0", "0.4", ""], "1029": ["1.2"]}), "rre150h0")
    at = int(datetime(2026, 11, 11, 10, tzinfo=UTC).timestamp())
    assert series.at(53, at) == pytest.approx(0.4)
    assert series.at(53, at + 3600) is None  # empty value
    assert series.at(1029, at) is None  # beyond its row
    assert series.at(99, at) is None  # unknown point
    assert series.at(53, at + 60) is None  # not a full hour


def test_parse_series_rejects_other_files():
    with pytest.raises(ValueError, match="header"):
        parse_series(series_file("fu3010h0", {"53": ["3"]}), "rre150h0")
    broken = "point_id;point_type_id;Date;rre150h0\n53;1;202611111000;0\n53;1;202611110900;0\n"
    with pytest.raises(ValueError, match="hourly axis"):
        parse_series(broken, "rre150h0")


def test_latest_run_needs_every_parameter():
    found = item("202611111200", "202611111300")
    del found["assets"]["vnut12.lssw.202611111300.rp0003i0.csv"]  # 13:00 still being published
    run, urls = latest_run(found)
    assert run == "202611111200"
    assert urls["rp0003i0"] == "https://files/vnut12.lssw.202611111200.rp0003i0.csv"
    assert latest_run({}) is None


def test_is_rainy():
    assert is_rainy(0.0, 49) is False
    assert is_rainy(0.1, 0) is True
    assert is_rainy(None, 50) is True
    assert is_rainy(None, None) is None


NOW = datetime(2026, 11, 11, 14, 5, tzinfo=UTC).timestamp()


def make_store(tmp_path, runs=("202611111300",), clock=lambda: NOW):
    """A store whose STAC item holds `runs`. Interlaken: rain 0.6 mm and 80 % from 12:00 UTC.
    Niesen: dry, and a thunderstorm symbol (24) in the 3 hours up to 15:00 UTC."""
    fetched = []
    state = {"item": item(*runs), "fail": False}
    files = {
        "rre150h0": {"53": ["0.0"] * 3 + ["0.6"] * 20, "1029": ["0.0"] * 23},
        "rp0003i0": {"53": ["10"] * 3 + ["80"] * 20, "1029": ["0"] * 23},
        "jww003i0": {"53": ["17"] * 23, "1029": ["1"] * 6 + ["24"] + ["1"] * 16},
    }

    async def text(url):
        if state["fail"]:
            raise httpx2.ConnectError("down")
        fetched.append(url)
        if url == POINTS_URL:
            return POINTS
        parameter = next(p for p in files if p in url)
        return series_file(parameter, files[parameter])

    async def json(url):
        if state["fail"]:
            raise httpx2.ConnectError("down")
        fetched.append(url)
        return state["item"] if url.endswith("20261111-ch") else {}

    return RainStore(tmp_path, text=text, json=json, clock=clock), fetched, state


def test_store_loads_the_newest_run(tmp_path):
    store, fetched, _ = make_store(tmp_path, runs=("202611111200", "202611111300"))
    forecast = asyncio.run(store.current())
    assert forecast.run == datetime(2026, 11, 11, 13, tzinfo=UTC)
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "202611111300.jww003i0.csv",
        "202611111300.rp0003i0.csv",
        "202611111300.rre150h0.csv",
        "points.csv",
    ]

    point, km = forecast.nearest(46.68, 7.86)  # next to Interlaken
    assert point.name == "Interlaken" and km < 2
    assert forecast.nearest(47.5, 9.5) is None  # far from both points
    # 13:00 Swiss is 12:00 UTC: the hour before it is dry, the hour after it isn't.
    assert forecast.hour(53, datetime(2026, 11, 11, 13, tzinfo=SWISS)) == (pytest.approx(0.6), 80)
    assert forecast.hour(53, datetime(2026, 11, 11, 11, tzinfo=SWISS)) == (0.0, 10)
    # The storm symbol at 15:00 UTC covers 13:00-16:00 Swiss time: the hours 13, 14 and 15 lie in it.
    stormy = [h for h in range(9, 19) if forecast.thundery(1029, datetime(2026, 11, 11, h, tzinfo=SWISS))]
    assert stormy == [13, 14, 15]
    assert forecast.thundery(53, datetime(2026, 11, 11, 13, tzinfo=SWISS)) is False
    assert forecast.thundery(53, datetime(2026, 11, 12, 13, tzinfo=SWISS)) is None  # beyond the file
    assert len(fetched) == 5  # item, points, three files


def test_store_asks_again_only_after_the_refresh_time(tmp_path):
    now = [NOW]
    store, fetched, state = make_store(tmp_path, clock=lambda: now[0])
    asyncio.run(store.current())
    asyncio.run(store.current())
    assert len(fetched) == 5

    # An hour later the same run: only the item is asked for.
    now[0] += REFRESH_SECONDS
    asyncio.run(store.current())
    assert len(fetched) == 6

    # A newer run: its three files, not the point list again; the old run's files are deleted.
    now[0] += REFRESH_SECONDS
    state["item"] = item("202611111500")
    forecast = asyncio.run(store.current())
    assert forecast.run.hour == 15
    assert len(fetched) == 10
    assert not (tmp_path / "202611111300.rre150h0.csv").exists()


def test_store_reuses_files_on_disk(tmp_path):
    first, _, _ = make_store(tmp_path)
    asyncio.run(first.current())
    restarted, fetched, _ = make_store(tmp_path)
    asyncio.run(restarted.current())
    assert len(fetched) == 1  # only the item


def test_store_falls_back_to_a_recent_run(tmp_path):
    now = [NOW]
    store, _, state = make_store(tmp_path, clock=lambda: now[0])
    asyncio.run(store.current())
    state["fail"] = True
    now[0] += REFRESH_SECONDS
    assert asyncio.run(store.current()).run.hour == 13

    now[0] = datetime(2026, 11, 11, 13, tzinfo=UTC).timestamp() + STALE_SECONDS
    with pytest.raises(RainUnavailable):
        asyncio.run(store.current())


def test_store_without_any_run(tmp_path):
    store, _, state = make_store(tmp_path, runs=())
    with pytest.raises(RainUnavailable, match="unavailable"):
        asyncio.run(store.current())
