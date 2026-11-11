"""Föhn tests: the side of the Alps, the scoring, the store and the finder's warning. They never
touch the network."""

import asyncio
from dataclasses import replace
from datetime import date, datetime

import httpx2
import pytest

from para_oracle.foehn import (
    CALLS,
    NORTH_AXIS,
    SOUTH_AXIS,
    SURFACE_POINTS,
    FoehnStore,
    FoehnUnavailable,
    exposed_to,
    side_of,
)
from para_oracle.launch_sites import LaunchSite
from para_oracle.open_meteo_calls import CallLedger
from para_oracle.tools.launch_sites import LaunchWind
from para_oracle.wind import SWISS

DAY = date(2026, 11, 5)
NOW = datetime(2026, 11, 4, 20, 0, tzinfo=SWISS).timestamp()
START = int(datetime(2026, 11, 4, 1, tzinfo=SWISS).timestamp())  # 00:00 UTC
TIMES = [START + h * 3600 for h in range(7 * 24)]


def launch(canton=None, district=None, municipality=None) -> LaunchSite:
    return LaunchSite(
        id="test/launch",
        name="Launch",
        area="Testgebiet",
        source="Test.pdf",
        lat=46.7,
        lon=8.0,
        altitude_m=1500,
        difficulty="leicht",
        wind_text="S",
        sectors=((157.5, 202.5),),
        problem=None,
        canton=canton,
        district=district,
        municipality=municipality,
    )


@pytest.mark.parametrize(
    ("canton", "district", "municipality", "side"),
    [
        ("BE", "Interlaken-Oberhasli", "Beatenberg", "north"),
        ("VS", "Brig", "Naters", "north"),
        ("VS", "Brig", "Simplon", "south"),
        ("TI", "Lugano", "Lema", "south"),
        ("GR", "Moesa", "Santa Maria in Calanca", "south"),
        ("GR", "Maloja", "Samedan", "inner"),
        ("GR", "Maloja", "Bregaglia", "south"),
        ("GR", "Engiadina Bassa/Val Müstair", "Scuol", "inner"),
        ("GR", "Engiadina Bassa/Val Müstair", "Val Müstair", "south"),
        ("GR", "Surselva", "Disentis/Mustér", "north"),
        (None, None, None, "unknown"),
    ],
)
def test_side_of(canton, district, municipality, side):
    assert side_of(launch(canton, district, municipality)) == side


def test_exposed_to():
    north, south = launch("BE"), launch("TI")
    engadin, unknown = launch("GR", "Maloja", "Samedan"), launch()
    assert exposed_to(north, "south") and not exposed_to(north, "north")
    assert exposed_to(south, "north") and not exposed_to(south, "south")
    for both in (engadin, unknown):
        assert exposed_to(both, "south") and exposed_to(both, "north")


# --- Fake Open-Meteo answers ---------------------------------------------------------------------


def surface(gradient: float, axis: dict[str, tuple[float, float]] | None = None) -> list[dict]:
    """SURFACE_POINTS' answers: Lugano `gradient` hPa above Zurich every hour, calm valleys except
    `axis` {station name: (from deg, gusts km/h)}."""
    axis = axis or {}
    out = []
    for i, station in enumerate([None, *SOUTH_AXIS, *NORTH_AXIS]):
        pressure = 1010.0 if station is None else 1010.0 + gradient if station.name == "Lugano" else 1005.0
        direction, gust = axis.get(station.name, (0.0, 5.0)) if station else (0.0, 5.0)
        out.append(
            {
                "hourly": {
                    "time": TIMES,
                    "pressure_msl": [pressure] * len(TIMES),
                    "wind_speed_10m": [gust / 2] * len(TIMES),
                    "wind_direction_10m": [direction] * len(TIMES),
                    "wind_gusts_10m": [gust] * len(TIMES),
                }
            }
        )
    assert len(out) == len(SURFACE_POINTS)
    return out


def aloft(direction: float, speed: float) -> dict:
    return {
        "hourly": {
            "time": TIMES,
            "wind_speed_700hPa": [speed] * len(TIMES),
            "wind_direction_700hPa": [direction] * len(TIMES),
        }
    }


def make_store(tmp_path, surface_answer, aloft_answer, fail=False):
    sent = []

    async def send(model, variables, points, first_day):
        sent.append((model, len(points)))
        if fail:
            raise httpx2.ReadTimeout("slow")
        return surface_answer if model == "meteoswiss_icon_seamless" else aloft_answer

    async def sleep(_):
        pass

    ledger = CallLedger(tmp_path / "calls.json", clock=lambda: NOW)
    return FoehnStore(ledger, send=send, sleep=sleep, clock=lambda: NOW), sent


def day(store, from_hour=9, to_hour=18):
    return asyncio.run(store.day(DAY, from_hour, to_hour))


# --- Scoring -------------------------------------------------------------------------------------


def test_calm_day(tmp_path):
    store, sent = make_store(tmp_path, surface(0.5), aloft(270, 20))
    result = day(store)
    assert result["level"] is None
    assert [s["level"] for s in result["sides"]] == [None, None]
    assert result["sides"][0]["gradient_hpa_max"] == 0.5
    assert sent == [("meteoswiss_icon_seamless", len(SURFACE_POINTS)), ("icon_seamless", 1)]
    assert store.ledger.used("agent", 0) == CALLS == 12


def test_gradient_alone_is_only_possible(tmp_path):
    store, _ = make_store(tmp_path, surface(4.5), aloft(270, 20))
    south, north = day(store)["sides"]
    assert south["level"] == "possible"
    assert south["hours_possible"] == ["09:00-18:00"] and south["hours_likely"] == []
    assert north["level"] is None and north["gradient_hpa_max"] == -4.5


def test_valley_wind_and_stream_make_south_foehn_likely(tmp_path):
    store, _ = make_store(tmp_path, surface(4.5, {"Altdorf (Reuss valley)": (170, 55)}), aloft(200, 60))
    result = day(store, 10, 12)
    south = result["sides"][0]
    assert result["level"] == south["level"] == "likely"
    assert south["hours_likely"] == ["10:00-12:00"]
    assert south["valleys_with_foehn_wind"] == ["Altdorf (Reuss valley)"]
    assert south["stream_700hpa_max"] == "60 km/h from 200° over the Gotthard"


def test_weak_gradient_with_both_signals_is_likely(tmp_path):
    # The DHV shows a föhn day with only ~2 hPa: the wind makes the difference.
    store, _ = make_store(tmp_path, surface(2.5, {"Chur (Rhine valley)": (200, 45)}), aloft(190, 50))
    assert day(store)["sides"][0]["level"] == "likely"


def test_up_valley_wind_and_weak_stream_do_not_count(tmp_path):
    # Daytime valley wind blows up the Reuss valley, from the north: not föhn.
    store, _ = make_store(tmp_path, surface(2.5, {"Altdorf (Reuss valley)": (350, 55)}), aloft(200, 30))
    south = day(store)["sides"][0]
    assert south["level"] is None


def test_north_foehn(tmp_path):
    store, _ = make_store(tmp_path, surface(-6.0, {"Biasca (Riviera)": (10, 40)}), aloft(0, 70))
    south, north = day(store)["sides"]
    assert south["level"] is None
    assert north["level"] == "likely"
    assert north["gradient_hpa_max"] == 6.0
    assert north["valleys_with_foehn_wind"] == ["Biasca (Riviera)"]


def test_only_the_days_hours_count(tmp_path):
    store, _ = make_store(tmp_path, surface(5.0), aloft(200, 60))
    assert day(store, 9, 9)["sides"][0]["hours_likely"] == ["09:00"]


# --- The store -----------------------------------------------------------------------------------


def test_store_caches(tmp_path):
    store, sent = make_store(tmp_path, surface(0.0), aloft(0, 0))
    day(store)
    day(store, 12, 14)
    assert len(sent) == 2


def test_store_failure(tmp_path):
    store, _ = make_store(tmp_path, None, None, fail=True)
    with pytest.raises(FoehnUnavailable, match="didn't answer"):
        day(store)


def test_store_rejects_a_bad_answer(tmp_path):
    bad = surface(0.0)
    bad[3]["hourly"]["pressure_msl"] = bad[3]["hourly"]["pressure_msl"][:-1]
    store, _ = make_store(tmp_path, bad, aloft(0, 0))
    with pytest.raises(FoehnUnavailable, match="can't read"):
        day(store)


def test_store_respects_the_budget(tmp_path):
    store, sent = make_store(tmp_path, surface(0.0), aloft(0, 0))
    store.budget = CALLS - 1
    with pytest.raises(FoehnUnavailable, match="budget"):
        day(store)
    assert sent == []


# --- In the finder -------------------------------------------------------------------------------


def wind(speed: float, direction: float, gust: float) -> dict:
    return {
        "elevation": 1500.0,
        "hourly": {
            "time": TIMES,
            "wind_speed_10m": [speed] * len(TIMES),
            "wind_direction_10m": [direction] * len(TIMES),
            "wind_gusts_10m": [gust] * len(TIMES),
        },
    }


def finder(tmp_path, foehn: FoehnStore | None):
    sites = [
        replace(launch("BE", "Interlaken-Oberhasli", "Beatenberg"), id="test/north", name="North"),
        replace(launch("TI", "Lugano", "Lema"), id="test/south", name="South"),
        replace(launch("BE"), id="test/tailwind", name="Tailwind", sectors=((337.5, 22.5),)),
    ]

    async def send(chunk, first_day):
        answer = [wind(12, 180, 20) for _ in chunk]
        return answer[0] if len(answer) == 1 else answer

    async def sleep(_):
        pass

    ledger = CallLedger(tmp_path / "wind-calls.json", clock=lambda: NOW)
    return LaunchWind(sites, ledger, send=send, sleep=sleep, clock=lambda: NOW, foehn=foehn)


def test_finder_warns_but_never_fails(tmp_path):
    foehn, _ = make_store(tmp_path, surface(5.0, {"Glarus (Linth valley)": (180, 50)}), aloft(200, 60))
    store = finder(tmp_path, foehn)
    result = asyncio.run(store.find(DAY, 30, 35, 9, 18))
    assert result["foehn"]["level"] == "likely"
    proposed = {p["name"]: p for p in result["proposed"]}
    assert set(proposed) == {"North", "South"}  # föhn removes no launch
    assert proposed["North"]["foehn_warning"] == {"foehn": "south föhn", "level": "likely", "hours": ["09:00-18:00"]}
    assert "foehn_warning" not in proposed["South"]  # the other side of the Alps
    assert any("No warning does not mean no föhn" in note for note in result["notes"])

    payload = store.map_payload(result["result_id"], None)
    assert payload["foehn"]["level"] == "likely"
    tailwind = next(s for s in payload["sites"] if s["name"] == "Tailwind")
    assert tailwind["status"] == "no_fit" and tailwind["foehn_warning"]["level"] == "likely"


def test_finder_without_foehn(tmp_path):
    foehn, _ = make_store(tmp_path, None, None, fail=True)
    result = asyncio.run(finder(tmp_path, foehn).find(DAY, 30, 35, 9, 18))
    assert "Föhn was not checked" in result["foehn"]["error"]
    assert len(result["proposed"]) == 2
    assert all("foehn_warning" not in p for p in result["proposed"])

    result = asyncio.run(finder(tmp_path, None).find(DAY, 30, 35, 9, 18))
    assert result["foehn"] is None
