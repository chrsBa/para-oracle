"""Airspace tests: floors, map categories, the layer, the tools. They never touch the network: the
SHV files come from a temporary cache, and the DABS, terrain and ground zones are stubbed."""

import asyncio
import json
import os
import time
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from para_oracle import airspace
from para_oracle.airspace import AirspaceStore, ab, floor_of, map_category, utc_windows
from para_oracle.tools.airspace import MAP_EVENT, AirspacePoint, airspace_tools
from para_oracle.wind import SWISS

TODAY = datetime.now(SWISS).date()


def alt(kind: str, value: int) -> dict:
    return {"Type": kind, "Altitude": value}


def limits(*alts: dict) -> dict:
    metric = {"Alt": alts[0]}
    if len(alts) > 1:
        metric["Alt2"] = alts[1]
    return {"Metric": metric}


def square(west: float, south: float, size: float = 0.2) -> dict:
    ring = [[west, south], [west + size, south], [west + size, south + size], [west, south + size], [west, south]]
    return {"type": "Polygon", "coordinates": [ring]}


def area(name: str, as_type: str, lower: dict, geometry: dict, **flags) -> dict:
    return {
        "type": "Feature",
        "geometry": geometry,
        "properties": {
            "Name": name,
            "ASType": as_type,
            "HX": False,
            "DABS": False,
            "InactiveByAgreement": False,
            "Informational": False,
            "Frequency": None,
            "Callsign": None,
            "AdditionalInfos": "",
            "Upper": limits(alt("m STD", 4550)),
            "Lower": lower,
            **flags,
        },
    }


# Around 46.9, 8.2: a TMA from 1700 m and a DABS area from 2750 m overhead, inside a big CTA from FL150.
AIRSPACES = [
    area("CTA Test Alps", "CTA", limits(alt("FL", 150)), square(7.5, 46.5, 1.0)),
    area("TMA Test 1", "TMA", limits(alt("m QNH", 1700), alt("m AGL", 300)), square(8.1, 46.8)),
    area("LSR99 TESTBERG", "R", limits(alt("m QNH", 2750)), square(8.15, 46.85, 0.3), DABS=True),
    area("CTA Test Alps MIL ON", "CTA", limits(alt("FL", 130)), square(7.5, 46.5, 1.0)),
    area("CTR Test HX", "CTR", limits(alt("m AGL", 0)), square(8.4, 46.8), HX=True),
    area("TESTFELD", "Airfield", limits(alt("m AGL", 0)), square(7.6, 46.6, 0.05)),
    area("CTR Test", "CTR", limits(alt("m AGL", 0)), square(7.6, 47.2, 0.1)),
]
WILDLIFE = [
    {
        "type": "Feature",
        "geometry": square(8.0, 46.6, 0.05),
        "properties": {
            "Name": "Adlerhorst Test",
            "ASType": "Wildschutzvereinbarung",
            "AdditionalInfos": "Schutzzeit 1.3-31.5.",
            "Upper": limits(alt("m QNH", 2000)),
            "Lower": limits(alt("m AGL", 0)),
        },
    }
]
DABS = {
    "date": None,
    "version": 3,
    "generated_utc": "05.11.2026 14:45",
    "url": "https://www.skybriefing.com/o/dabs?today",
    "items": [
        {
            "id": "LSR99",
            "new": False,
            "times_utc": ["1300 - 1500"],
            "lower": "2750m / 9000ft",
            "upper": "FL130",
            "lat": 46.9,
            "lon": 8.2,
            "radius_km": 10.0,
            "notam": "W1234/26",
            "text": "R-AREA LSR99 TESTBERG ACT.",
        },
        {
            "id": "W2997/26",
            "new": True,
            "times_utc": ["1741 - 2200"],
            "lower": "GND",
            "upper": "FL130",
            "lat": 46.8,
            "lon": 8.2,
            "radius_km": 181.5,
            "notam": "W2997/26",
            "text": "MIL NGT FLT.",
        },
    ],
}


@pytest.fixture
def offline(tmp_path, monkeypatch):
    """Fresh SHV files in a temporary cache, the DABS above for any day, terrain 2000 m."""
    for name, features in (("shv-airspaces.json", AIRSPACES), ("shv-wildlife.json", WILDLIFE)):
        (tmp_path / name).write_text(json.dumps({"type": "FeatureCollection", "features": features}))
    monkeypatch.setattr(ab, "CACHE", tmp_path)
    monkeypatch.setattr(ab, "http_get", lambda *a, **k: pytest.fail("network call in a test"))
    monkeypatch.setattr(ab, "dabs_for", lambda day, refresh=False: {**DABS, "date": day.isoformat()})
    monkeypatch.setattr(ab, "terrain_m", lambda e, n: 2000)
    monkeypatch.setattr(ab, "ground_zones", lambda lat, lon: [])


def run(coro):
    return asyncio.run(coro)


# --- Floors and categories ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("lower", "floor"),
    [
        (limits(alt("m AGL", 0)), {"m": 0, "agl_m": None}),
        (limits(alt("m QNH", 1700)), {"m": 1700, "agl_m": None}),
        (limits(alt("FL", 130)), {"m": 3962, "agl_m": None}),
        (limits(alt("m QNH", 1150), alt("m AGL", 300)), {"m": 1150, "agl_m": 300}),
        (limits(alt("m AGL", 600)), {"m": None, "agl_m": 600}),
        (limits(alt("ft AGL", 1000)), {"m": None, "agl_m": 305}),
        (limits(alt("NOTAM", 0)), {"m": None, "agl_m": None}),
    ],
)
def test_floor_in_metres(lower, floor):
    assert floor_of(lower) == floor


@pytest.mark.parametrize(
    ("flags", "as_type", "limiting", "hits", "category"),
    [
        ({}, "TMA", "always", [], "always"),
        ({"DABS": True}, "R", "14:00–16:00 LT", [{"id": "LSR99"}], "dabs_active"),
        ({"DABS": True}, "R", None, [], "inactive"),
        ({"DABS": True}, "R", "when activated by DABS", [], "conditional"),
        ({"HX": True}, "CTR", "when active (HX)", [], "conditional"),
        ({}, "FIZ", None, [], "radio"),
        ({}, "Airfield", None, [], "info"),
        ({"DABS": True, "InactiveByAgreement": True}, "R", None, [], "info"),
    ],
)
def test_map_category(flags, as_type, limiting, hits, category):
    assert map_category({"ASType": as_type, **flags}, limiting, hits) == category


def test_utc_windows_cross_midnight():
    assert utc_windows(["1300 - 1500", "2200 - 2400"], date(2026, 11, 5)) == [
        ["2026-11-05T13:00:00+00:00", "2026-11-05T15:00:00+00:00"],
        ["2026-11-05T22:00:00+00:00", "2026-11-06T00:00:00+00:00"],
    ]


def test_day_range():
    airspace.check_day(TODAY)
    airspace.check_day(TODAY + timedelta(days=5))
    for day in (TODAY - timedelta(days=1), TODAY + timedelta(days=6)):
        with pytest.raises(ValueError):
            airspace.check_day(day)


# --- The store ---------------------------------------------------------------------------------


def test_layer_draws_lowest_floors_on_top(offline):
    layer = run(AirspaceStore().layer(TODAY))
    features = layer["features"]["features"]
    assert len(features) == len(AIRSPACES) + len(WILDLIFE)
    assert [f["id"] for f in features] == list(range(len(features)))
    floors = [f["properties"]["floor_m"] for f in features if "floor_m" in f["properties"]]
    assert floors == sorted(floors, reverse=True)
    by_name = {f["properties"]["name"]: f["properties"] for f in features}
    assert by_name["TMA Test 1"]["floor_agl_m"] == 300
    assert by_name["TMA Test 1"]["category"] == "always"
    r = by_name["LSR99 TESTBERG"]
    assert r["category"] == "dabs_active"
    assert r["dabs_windows"] == [[f"{TODAY}T13:00:00+00:00", f"{TODAY}T15:00:00+00:00"]]
    assert by_name["CTR Test HX"]["category"] == "conditional"
    assert by_name["TESTFELD"]["category"] == "info"
    assert by_name["Adlerhorst Test"]["category"] == "wildlife"
    assert layer["dabs"]["version"] == 3
    assert layer["dabs"]["activations"] == 2


def test_briefing_gives_the_ceiling_and_the_dabs_lowering(offline):
    b = run(AirspaceStore().briefing(46.9, 8.2, TODAY, 5.0))
    # TMA from 1700 m AMSL or 300 m above the 2000 m terrain, whichever is higher.
    assert b["summary"]["ceiling"] == {"m": 2300, "text": "1700 m AMSL or 300 m AGL, whichever is higher", "by": "TMA Test 1"}
    assert b["summary"]["dabs_active_overhead"] == ["LSR99 TESTBERG"]
    assert b["dabs_other"][0]["nationwide"] is True
    assert b["disclaimer"].startswith("This briefing may be incomplete")
    assert "lv95" not in b["query"]


def test_ceilings_name_a_ctr_nearby_once(offline):
    result = run(AirspaceStore().ceilings([("A", 46.9, 8.39), ("B", 46.6, 7.7)], TODAY))
    a, b = result["points"]
    assert a["from_ground_within_2_km"] == [
        {"name": "CTR Test HX", "status": "HX: may be activated at any time, ask by radio", "distance_km": 0.8}
    ]
    # East of the TMA, so only the CTA overhead.
    assert a["ceiling"]["by"] == "CTA Test Alps"
    assert "from_ground_within_2_km" not in b
    assert result["sources"]["dabs"]["version"] == 3


def test_stale_shv_file_is_used_when_the_shv_is_down(offline, tmp_path, monkeypatch):
    old = time.time() - 30 * 86400
    for name in ("shv-airspaces.json", "shv-wildlife.json"):
        os.utime(tmp_path / name, (old, old))

    def down(*args, **kwargs):
        raise OSError("connection refused")

    monkeypatch.setattr(ab, "http_get", down)
    layer = run(AirspaceStore().layer(TODAY))
    assert len(layer["features"]["features"]) == len(AIRSPACES) + len(WILDLIFE)


def test_missing_shv_file_and_shv_down_is_unavailable(offline, tmp_path, monkeypatch):
    (tmp_path / "shv-airspaces.json").unlink()
    monkeypatch.setattr(ab, "http_get", lambda *a, **k: (_ for _ in ()).throw(OSError("down")))
    with pytest.raises(airspace.AirspaceUnavailable):
        run(AirspaceStore().layer(TODAY))


# --- Warnings for proposed launches ------------------------------------------------------------


def warnings_at(latitude, longitude, launch_m, day=TODAY):
    per, common = run(AirspaceStore().launch_warnings([("x", latitude, longitude, launch_m)], day))
    return per["x"], common


def texts(airspace_, level):
    return [w["text"] for w in airspace_["warnings"] if w["level"] == level]


def test_launch_under_an_active_dabs_area_and_a_low_ceiling(offline):
    found, common = warnings_at(46.9, 8.2, 1500)
    # TMA from 1700 m AMSL or 300 m above the 1500 m launch: 1800 m.
    assert (found["ceiling_m"], found["ceiling_by"]) == (1800, "TMA Test 1")
    assert texts(found, "caution")[0] == (
        "Low ceiling: TMA Test 1 from 1700 m AMSL or 300 m AGL, whichever is higher, 300 m above the launch."
    )
    # Active per DABS, but above the TMA: named, as a caution.
    [dabs] = texts(found, "caution")[1:]
    assert dabs.startswith("LSR99 TESTBERG over the launch from 2750 m AMSL, 1250 m above the launch "
                           "(above the ceiling of TMA Test 1): active per DABS 1")
    assert texts(found, "danger") == []
    # Under the CTA only, the same activation lowers the ceiling: a danger.
    [danger] = texts(warnings_at(47.1, 8.35, 1500)[0], "danger")
    assert danger.startswith("LSR99 TESTBERG over the launch from 2750 m AMSL, 1250 m above the launch: active per DABS")
    # The nationwide DABS item is named once for the whole result, not per launch.
    assert common["dabs_nationwide"][0].startswith("W2997/26")
    assert common["dabs"]["version"] == 3


def test_launch_inside_an_airspace_from_the_ground(offline):
    found, _ = warnings_at(47.25, 7.65, 600)
    assert texts(found, "danger") == ["Launch inside CTR Test (from GND, always active): no flying without a clearance."]


def test_launch_in_an_hx_ctr_and_one_next_to_it(offline):
    inside, _ = warnings_at(46.9, 8.5, 1000)
    assert texts(inside, "danger") == [
        "CTR Test HX over the launch from GND, at launch height: HX: may be activated at any time, ask by radio."
    ]
    # Without the launch's altitude, a zone from the ground over it is still a danger.
    unknown, _ = warnings_at(46.9, 8.5, None)
    assert texts(unknown, "danger") == [
        "CTR Test HX over the launch from GND: HX: may be activated at any time, ask by radio."
    ]
    assert unknown["note"].startswith("launch altitude unknown")
    near, _ = warnings_at(46.9, 8.37, 1000)
    assert (
        "CTR Test HX (Control zone) 2.3 km E of the launch, from GND: HX: may be activated at any time, ask by radio."
        in texts(near, "caution")
    )
    assert near["ceiling_by"] == "CTA Test Alps"


def test_wildlife_zone_at_the_launch(offline):
    found, _ = warnings_at(46.62, 8.02, 1500)
    assert texts(found, "info") == ["Wildlife agreement Adlerhorst Test (launch inside): Schutzzeit 1.3-31.5."]


def test_without_a_dabs_a_high_dabs_area_stays_a_number(offline, monkeypatch):
    monkeypatch.setattr(ab, "dabs_for", lambda day, refresh=False: {"date": day.isoformat(), "error": "no DABS", "items": []})
    high, common = warnings_at(47.1, 8.35, 1500)
    assert high["conditional_ceilings"] == [
        {"m": 2750, "by": "LSR99 TESTBERG", "when": "when activated by DABS"},
        {"m": 3962, "by": "CTA Test Alps MIL ON", "when": "when MIL ON"},
    ]
    assert high["warnings"] == []
    assert "dabs_missing" in common
    # Within 1000 m of the launch it is a warning: unknown status, check the DABS on the day.
    low, _ = warnings_at(47.1, 8.35, 2000)
    assert texts(low, "caution") == [
        "LSR99 TESTBERG over the launch from 2750 m AMSL, 750 m above the launch: DABS area of unknown status: "
        "no DABS for this day yet, check it on the day."
    ]


# --- The tools ---------------------------------------------------------------------------------


def tools():
    return {tool.__name__: tool for tool in airspace_tools(AirspaceStore())}


def test_tools_refuse_bad_requests(offline):
    t = tools()
    assert "outside Switzerland" in run(t["get_airspace_briefing"](45.0, 8.0, TODAY.isoformat()))["error"]
    assert "date must be" in run(t["get_airspace_briefing"](46.9, 8.2, "2020-01-01"))["error"]
    assert "radius_km" in run(t["get_airspace_briefing"](46.9, 8.2, TODAY.isoformat(), 50))["error"]
    many = [AirspacePoint(name=str(i), latitude=46.9, longitude=8.2) for i in range(26)]
    assert "1 to 25" in run(t["get_airspace_ceilings"](many, TODAY.isoformat()))["error"]


def test_dabs_tool_lists_activations_in_swiss_time(offline):
    result = run(tools()["get_dabs"](TODAY.isoformat()))
    assert result["count"] == 2
    first = result["activations"][0]
    assert first["id"] == "LSR99"
    assert first["times"][0].endswith("LT")
    assert result["activations"][1]["nationwide"] is True


def test_show_airspace_on_map_sends_the_map_event(offline):
    result = run(tools()["show_airspace_on_map"](TODAY.isoformat(), 46.9, 8.2))
    assert result.return_value == {"shown_on_map": True, "date": TODAY.isoformat()}
    assert result.metadata.name == MAP_EVENT
    assert result.metadata.value == {"date": TODAY.isoformat(), "focus": {"latitude": 46.9, "longitude": 8.2}}


# --- The API -----------------------------------------------------------------------------------


def test_layer_endpoint(offline, monkeypatch):
    from para_oracle import main

    monkeypatch.setattr(main, "airspace_store", AirspaceStore())
    client = TestClient(main.app, base_url="http://127.0.0.1")
    response = client.get("/api/layers/airspace", params={"date": TODAY.isoformat()})
    assert response.status_code == 200
    assert response.json()["features"]["type"] == "FeatureCollection"
    too_late = (TODAY + timedelta(days=9)).isoformat()
    assert client.get("/api/layers/airspace", params={"date": too_late}).status_code == 422
