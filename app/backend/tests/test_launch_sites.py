"""Launch-site tests: wind-sector parsing and the finder. They never touch the network."""

import asyncio
import json
from datetime import date, datetime

import pytest

from para_oracle.launch_sites import LaunchSite, Unclear, in_sector, load_sites, parse_wind
from para_oracle.open_meteo_calls import CallLedger
from para_oracle.settings import REPO_ROOT
from para_oracle.sun import sun_times
from para_oracle.airspace import AirspaceUnavailable
from para_oracle.tools.launch_sites import (
    AIRSPACE_DETAIL,
    LaunchWind,
    direction_range,
    launch_sites_tools,
    windows,
)


def launch_sites_tool(store):
    """The finder, unwrapped: its result without the map event (errors come as plain dicts)."""
    find = launch_sites_tools(store)[0]

    async def call(**kwargs):
        result = await find(**kwargs)
        return result if isinstance(result, dict) else result.return_value

    return call
from para_oracle.wind import SWISS

DAY = date(2026, 11, 5)
NOW = datetime(2026, 11, 4, 20, 0, tzinfo=SWISS).timestamp()
START = int(datetime(2026, 11, 4, 1, tzinfo=SWISS).timestamp())  # 00:00 UTC
TIMES = [START + h * 3600 for h in range(7 * 24)]

SOUTH = ((157.5, 202.5),)


# --- Parsing -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "lang", "sectors"),
    [
        ("SW-W", "de", [(202.5, 292.5)]),
        ("N-NW", "de", [(292.5, 22.5)]),  # wraps through 0°
        # The language trap: the same letters, opposite sides.
        ("SO–SW", "de", [(112.5, 247.5)]),  # Braunwald: Südost to Südwest
        ("SE – SO", "fr", [(112.5, 247.5)]),  # Val de Bagnes: sud-est to sud-ouest
        ("NO", "de", [(22.5, 67.5)]),
        ("NO", "fr", [(292.5, 337.5)]),
        ("O", "it", [(247.5, 292.5)]),
        ("SW-S-O", "de", [(67.5, 247.5)]),  # W next to O: German, whatever the poster says
        # Ranges take the shorter way round, either way written.
        ("SW-SO", "de", [(112.5, 247.5)]),
        ("O-N", "de", [(337.5, 112.5)]),
        # Full words in German, French and Italian.
        ("Nord-Ost bis Süd-Ost", "de", [(22.5, 157.5)]),
        ("Ouest / SudSudOuest", "fr", [(180.0, 225.0), (247.5, 292.5)]),
        ("West bis Nord-Nordwest", "de", [(247.5, 0.0)]),
        ("Sud a sud-est; Süd bis Südost", "it", [(112.5, 202.5)]),
        # Bilingual: the French part says W, so its O means Ouest.
        ("W NW N | O NO N", None, [(247.5, 292.5), (292.5, 337.5), (337.5, 22.5)]),
        ("S SW | S SO", "de", [(157.5, 202.5), (202.5, 247.5)]),
        ("alle", "de", [(0.0, 360.0)]),
        ("Alle ausser NW", "de", [(337.5, 292.5)]),
        ("Bise NO-O", "de", [(22.5, 112.5)]),
    ],
)
def test_parse_wind(text, lang, sectors):
    assert parse_wind(text, lang) == sectors


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("NO", None),  # Ost or Ouest, and no poster language
        ("SO, SW", "fr"),  # W says German, the poster says French
        ("SE - NW", "fr"),  # 180°: no shorter way round
        ("schwachwindig", "de"),
        ("Nur bei Föhn", "de"),  # unknown words are never skipped
        ("", "de"),
        (None, "de"),
        ("S | N", "de"),  # the parts disagree
    ],
)
def test_parse_wind_refuses(text, lang):
    with pytest.raises(Unclear):
        parse_wind(text, lang)


def test_in_sector_wraps():
    assert in_sector(250, (202.5, 292.5))
    assert not in_sector(200, (202.5, 292.5))
    assert in_sector(10, (315, 45))
    assert in_sector(350, (315, 45))
    assert not in_sector(90, (315, 45))
    assert in_sector(123, (0, 360))


def test_committed_sites():
    sites = {s.id: s for s in load_sites(REPO_ROOT / "output" / "sites.json")}
    assert len(sites) == 197  # 220 launches less the (1)/(2) re-downloads
    assert sum(s.problem is None for s in sites.values()) == 184
    # Each poster's language decides O: Braunwald is German, Chaumont French.
    assert sites["braunwald/1-gumengrat-2064-m"].sectors == ((112.5, 247.5),)
    assert sites["chaumontnord/1-chaumont-1140-m"].sectors == ((292.5, 337.5),)
    assert sites["26-gstaad-web/1-wispile-ost-1930-m"].sectors == ((22.5, 157.5),)
    assert sites["valdebagnes/1-la-croix-de-cur-2164-m"].sectors == ((112.5, 247.5),)
    assert sites["lenk-low/2-metschstand-2100-m"].problem == "coordinates known to be wrong"
    assert sites["lenk-low/3-seewlen-2100-m"].problem == "coordinates known to be wrong"
    assert sites["lenk-low/1-betelberg-mulkerblatten-1980-m"].problem is None
    assert sites["jaman-a4/3-sonchaux-1420m"].sectors is None  # "SE - NW": 180° either way


def test_windows_and_direction_range():
    assert windows([9, 10, 11, 14, 16, 17]) == ["09:00-11:00", "14:00", "16:00-17:00"]
    assert windows([]) == []
    assert direction_range([350, 10, 5]) == [350, 10]
    assert direction_range([170, 200]) == [170, 200]


# --- The finder ---------------------------------------------------------------------------------


def site(name: str, sectors=SOUTH, problem=None, area="Testgebiet") -> LaunchSite:
    return LaunchSite(
        id=f"test/{name.lower()}",
        name=name,
        area=area,
        source="Test.pdf",
        lat=46.7,
        lon=8.0,
        altitude_m=1500,
        difficulty="leicht",
        wind_text="S",
        sectors=sectors,
        problem=problem,
    )


def location(speed: float, direction: float, gust: float, calm_from: int | None = None) -> dict:
    """Hourly wind for every hour; from the Swiss hour `calm_from` on, 5 km/h from the same side."""
    hours = [datetime.fromtimestamp(t, SWISS).hour for t in TIMES]
    late = [calm_from is not None and h >= calm_from for h in hours]
    return {
        "elevation": 1500.0,
        "hourly": {
            "time": TIMES,
            "wind_speed_10m": [5.0 if c else speed for c in late],
            "wind_direction_10m": [direction] * len(TIMES),
            "wind_gusts_10m": [8.0 if c else gust for c in late],
        },
    }


def make_store(tmp_path, sites, answers):
    sent = []

    async def send(chunk, first_day):
        sent.append([s.id for s in chunk])
        answer = [answers[s.id] for s in chunk]
        return answer[0] if len(answer) == 1 else answer

    async def sleep(_):
        pass

    ledger = CallLedger(tmp_path / "calls.json", clock=lambda: NOW)
    return LaunchWind(sites, ledger, send=send, sleep=sleep, clock=lambda: NOW), sent


def test_find_proposes_launches_that_fit(tmp_path):
    sites = [
        site("Good"),
        site("Tailwind"),
        site("Gusty"),
        site("Strong"),
        site("Afternoon"),
        site("Unclear", sectors=None, problem="wind directions unclear: x"),
    ]
    answers = {
        "test/good": location(12, 180, 20),
        "test/tailwind": location(12, 0, 20),
        "test/gusty": location(20, 180, 35),  # 35 is not below 35
        "test/strong": location(30, 180, 33),
        "test/afternoon": location(40, 180, 50, calm_from=15),
    }
    store, sent = make_store(tmp_path, sites, answers)
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05"))

    assert [p["name"] for p in result["proposed"]] == ["Good", "Afternoon"]
    good, afternoon = result["proposed"]
    assert good["hours_that_fit"] == ["09:00-17:00"]  # sunset 17:08: 18:00 is dark
    assert good["daylight"] == "07:14-17:08"
    assert (good["wind_kmh_max"], good["gust_kmh_max"], good["wind_from_deg"]) == (12, 20, [180, 180])
    assert afternoon["hours_that_fit"] == ["15:00-17:00"]
    assert result["not_proposed_count"] == 3
    assert "not_proposed" not in result  # only with an area
    assert result["not_checked"][0]["name"] == "Unclear"
    assert result["launches_checked"] == 5
    assert sent == [[s.id for s in sites[:5]]]  # one request, never the unclear launch
    assert store.ledger.used("agent", 0) == 5


def test_find_with_pilot_limits_and_area(tmp_path):
    sites = [site("Gusty", area="Nord"), site("Other", area="Süd")]
    answers = {"test/gusty": location(20, 180, 35), "test/other": location(10, 0, 12)}
    store, sent = make_store(tmp_path, sites, answers)
    tool = launch_sites_tool(store)

    result = asyncio.run(tool(date="2026-11-05", max_gust_kmh=40, area="nord"))
    assert [p["name"] for p in result["proposed"]] == ["Gusty"]
    assert sent == [["test/gusty"]]

    result = asyncio.run(tool(date="2026-11-05", area="SUD", from_hour=10, to_hour=12))
    assert result["proposed"] == []
    assert result["not_proposed"][0]["hours_failing"] == {"wind_direction": 3}

    # Cached: the second call for the same launch costs nothing.
    asyncio.run(tool(date="2026-11-05", area="nord"))
    assert sent == [["test/gusty"], ["test/other"]]


def test_find_rejects_bad_requests(tmp_path):
    store, sent = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)})
    tool = launch_sites_tool(store)
    assert "between 2026-11-04 and 2026-11-08" in asyncio.run(tool(date="2026-11-09"))["error"]
    assert "hours" in asyncio.run(tool(date="2026-11-05", from_hour=18, to_hour=9))["error"]
    assert "contains 'Davos'" in asyncio.run(tool(date="2026-11-05", area="Davos"))["error"]
    assert "positive" in asyncio.run(tool(date="2026-11-05", max_wind_kmh=0))["error"]
    assert sent == []


def test_find_respects_the_budget(tmp_path):
    store, sent = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)})
    store.budget = 0
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05"))
    assert "budget" in result["error"]
    assert sent == []


def test_find_counts_only_daylight_hours(tmp_path):
    store, _ = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)})
    tool = launch_sites_tool(store)
    result = asyncio.run(tool(date="2026-11-05", from_hour=5, to_hour=8))
    assert result["proposed"][0]["hours_that_fit"] == ["08:00"]  # sunrise 07:14

    result = asyncio.run(tool(date="2026-11-05", from_hour=18, to_hour=21, area="good"))
    assert result["proposed"] == []
    assert result["not_proposed"][0]["hours_failing"] == {"dark": 4}


@pytest.mark.parametrize(
    ("day", "sunrise", "sunset"),
    [
        # Zurich, 47.377 N 8.542 E; published times (timeanddate.com) within 3 minutes.
        (date(2026, 6, 21), "05:28", "21:25"),
        (date(2026, 12, 21), "08:09", "16:37"),
    ],
)
def test_sun_times(day, sunrise, sunset):
    rise, set_ = sun_times(47.377, 8.542, day)
    assert (rise.astimezone(SWISS).strftime("%H:%M"), set_.astimezone(SWISS).strftime("%H:%M")) == (sunrise, sunset)


def test_show_on_map_sends_the_launches_as_an_ag_ui_event(tmp_path):
    """Through the real AG-UI adapter: the search alone draws the map."""
    from fastapi import FastAPI, Request
    from fastapi.testclient import TestClient
    from pydantic_ai import Agent
    from pydantic_ai.messages import ToolReturnPart
    from pydantic_ai.models.function import DeltaToolCall, FunctionModel
    from pydantic_ai.ui.ag_ui import AGUIAdapter

    sites = [site("Good"), site("Tailwind")]
    answers = {"test/good": location(12, 180, 20), "test/tailwind": location(12, 0, 20)}
    store, _ = make_store(tmp_path, sites, answers)

    async def model(messages, info):  # AG-UI streams, so a stream function
        returns = {p.tool_name: p.content for m in messages for p in m.parts if isinstance(p, ToolReturnPart)}
        if "find_launch_sites" not in returns:
            yield {0: DeltaToolCall(name="find_launch_sites", json_args=json.dumps({"date": "2026-11-05"}), tool_call_id="call-1")}
        else:
            yield "They are on the map."

    agent = Agent(FunctionModel(stream_function=model), tools=launch_sites_tools(store))
    app = FastAPI()

    @app.post("/agent")
    async def run(request: Request):
        return await AGUIAdapter.dispatch_request(request, agent=agent)

    body = {
        "threadId": "t",
        "runId": "r",
        "state": {},
        "messages": [{"id": "m", "role": "user", "content": "Where can I fly tomorrow?"}],
        "tools": [],
        "context": [],
        "forwardedProps": {},
    }
    response = TestClient(app).post("/agent", json=body)
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    custom = [e for e in events if e["type"] == "CUSTOM"]
    assert len(custom) == 1 and custom[0]["name"] == "launch_sites"
    value = custom[0]["value"]
    assert value["date"] == "2026-11-05"
    # The map's hours, 06:00-20:00, with each launch's wind; the 18:00 hour is dark.
    assert value["hours"][0] == "2026-11-05T06:00:00+01:00" and len(value["hours"]) == 15
    good = value["sites"][0]["hourly"]
    assert len(good) == 15
    assert good[3] == [12.0, 180.0, 20.0, True, []]  # 09:00
    assert good[1][3:] == [False, ["outside_hours", "dark"]]  # 07:00: before the search and sunrise
    assert good[2][3:] == [False, ["outside_hours"]]  # 08:00
    assert good[12][3:] == [False, ["dark"]]  # 18:00
    # Tailwind (from the north on a south launch) never fits, and says why.
    tailwind = value["sites"][1]["hourly"]
    assert tailwind[3][3:] == [False, ["wind_direction"]]
    assert not any(hour[3] for hour in tailwind)
    assert [(s["name"], s["status"]) for s in value["sites"]] == [("Good", "fits"), ("Tailwind", "no_fit")]
    assert (value["sites"][0]["latitude"], value["sites"][0]["longitude"]) == (46.7, 8.0)
    found = next(e for e in events if e["type"] == "TOOL_CALL_RESULT")
    assert json.loads(found["content"])["drawn_on_map"] is True


def test_show_on_map_checks_its_arguments(tmp_path):
    store, _ = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)})
    find, show, _ = launch_sites_tools(store)
    result_id = asyncio.run(find(date="2026-11-05")).return_value["result_id"]
    assert "no result 'nope'" in asyncio.run(show(result_id="nope"))["error"]
    assert "test/other" in asyncio.run(show(result_id=result_id, site_ids=["test/other"]))["error"]
    shown = asyncio.run(show(result_id=result_id, site_ids=["test/good"]))
    assert [s["site_id"] for s in shown.metadata.value["sites"]] == ["test/good"]
    # The model sees a short summary, not the payload again.
    assert shown.return_value == {"shown_on_map": 1, "fit": 1, "do_not_fit": 0, "date": "2026-11-05"}


def test_select_sends_the_picked_launch(tmp_path):
    store, _ = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)})
    find, _, select = launch_sites_tools(store)
    result_id = asyncio.run(find(date="2026-11-05")).return_value["result_id"]
    assert "test/other" in asyncio.run(select(result_id=result_id, site_id="test/other"))["error"]
    picked = asyncio.run(select(result_id=result_id, site_id="test/good"))
    assert picked.metadata.name == "launch_site_selected"
    assert picked.metadata.value == {"result_id": result_id, "site_id": "test/good"}
    assert picked.return_value == {"selected": "Good", "shown_in_trip_panel": True}


# --- Regions and places -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "cantons", "districts"),
    [
        ("Glarus", {"GL"}, 0),
        ("Kanton Glarus", {"GL"}, 0),
        ("canton of Glarus", {"GL"}, 0),
        ("Glaris", {"GL"}, 0),
        ("gl", {"GL"}, 0),
        ("Eastern Switzerland", {"GL", "SH", "AR", "AI", "SG", "GR", "TG"}, 0),
        ("Ostschweiz", {"GL", "SH", "AR", "AI", "SG", "GR", "TG"}, 0),
        ("Suisse orientale", {"GL", "SH", "AR", "AI", "SG", "GR", "TG"}, 0),
        ("Zentralschweiz", {"LU", "UR", "SZ", "OW", "NW", "ZG"}, 0),
        ("Tessin", {"TI"}, 0),
        ("Valais", {"VS"}, 0),
        ("Berner Oberland", set(), 4),
        ("Glarus und St. Gallen", {"GL", "SG"}, 0),
        ("Graubünden, Tessin", {"GR", "TI"}, 0),
    ],
)
def test_resolve_region(text, cantons, districts):
    from para_oracle.regions import resolve_region

    region = resolve_region(text)
    assert set(region.cantons) == cantons
    assert len(region.districts) == districts


def test_resolve_region_refuses_unknown_names():
    from para_oracle.regions import resolve_region

    for text in ("Berner Alpen", "eastern", "Mittelland"):
        with pytest.raises(ValueError, match="unknown region"):
            resolve_region(text)


def test_committed_site_regions():
    sites = {s.id: s for s in load_sites(REPO_ROOT / "output" / "sites.json")}
    assert sites["braunwald/1-gumengrat-2064-m"].canton == "GL"
    assert (sites["interlaken/1-chalet-1310-m"].canton, sites["interlaken/1-chalet-1310-m"].district) == (
        "BE",
        "Interlaken-Oberhasli",
    )
    assert sum(s.canton == "GL" for s in sites.values()) == 7
    # Every launch with usable coordinates has a canton.
    assert all(s.canton for s in sites.values() if s.problem is None)


def regional_site(name, canton, district=None, lat=46.7, lon=8.0):
    from dataclasses import replace

    return replace(site(name), canton=canton, district=district, lat=lat, lon=lon)


def test_find_by_region_and_place(tmp_path):
    from para_oracle.geocode import Place

    sites = [
        regional_site("Braunwald", "GL", lat=46.94, lon=9.0),
        regional_site("Amden", "SG", "See-Gaster", lat=47.15, lon=9.15),
        regional_site("Chalet", "BE", "Interlaken-Oberhasli", lat=46.70, lon=7.82),
    ]
    answers = {s.id: location(12, 180, 20) for s in sites}
    store, sent = make_store(tmp_path, sites, answers)

    async def geocode(name):
        return Place("Glarus (GL)", 47.025, 8.974)

    store._geocode = geocode
    tool = launch_sites_tool(store)

    result = asyncio.run(tool(date="2026-11-05", region="Kanton Glarus"))
    assert [p["name"] for p in result["proposed"]] == ["Braunwald"]
    assert result["filters"] == {"region": "canton Glarus (GL)"}
    assert result["proposed"][0]["canton"] == "GL"

    result = asyncio.run(tool(date="2026-11-05", region="Ostschweiz"))
    assert sorted(p["name"] for p in result["proposed"]) == ["Amden", "Braunwald"]

    result = asyncio.run(tool(date="2026-11-05", region="Berner Oberland"))
    assert [p["name"] for p in result["proposed"]] == ["Chalet"]

    # Braunwald lies ~10 km from Glarus, Amden ~15 km, Interlaken ~90 km.
    result = asyncio.run(tool(date="2026-11-05", near="Glarus", radius_km=12))
    assert [p["name"] for p in result["proposed"]] == ["Braunwald"]
    assert result["filters"]["near"]["place_found"] == "Glarus (GL)"
    assert 9 < result["proposed"][0]["distance_km"] < 12
    result = asyncio.run(tool(date="2026-11-05", near="Glarus"))
    assert sorted(p["name"] for p in result["proposed"]) == ["Amden", "Braunwald"]

    assert "unknown region" in asyncio.run(tool(date="2026-11-05", region="Narnia"))["error"]
    assert "no launch site lies in canton Tessin" in asyncio.run(tool(date="2026-11-05", region="Ticino"))["error"]
    assert "radius_km" in asyncio.run(tool(date="2026-11-05", near="Glarus", radius_km=0))["error"]


# --- Hike & fly --------------------------------------------------------------------------------


def test_hikeandfly_reads_o_as_ost():
    # hikeandfly.com mixes English letters with German O: the poster rule would read W here.
    assert parse_wind("N, NE, O, SE, S", "de", o_means="E") == [
        (22.5, 67.5),
        (67.5, 112.5),
        (112.5, 157.5),
        (157.5, 202.5),
        (337.5, 22.5),
    ]
    with pytest.raises(Unclear):
        parse_wind("N, NE, O, SE, S", "de")  # without the source rule: refused, never guessed
    assert parse_wind("NO, NW", "de", o_means="E") == [(22.5, 67.5), (292.5, 337.5)]
    assert parse_wind("360°", "de", o_means="E") == [(0.0, 360.0)]


def test_load_hikeandfly(tmp_path):
    from para_oracle.launch_sites import load_hikeandfly

    routes = tmp_path / "routes.json"
    routes.write_text(
        json.dumps(
            [
                {"name": "Gipfel", "url": "https://hikeandfly.com/de-ch/pages/gipfel", "height_m": 2000,
                 "start": "Dorf", "landing": "Tal", "launch_direction": "SO, S", "hike_gain_m": 800,
                 "flight_gain_m": 1200},
                {"name": "Lost", "url": "https://hikeandfly.com/de-ch/pages/lost", "height_m": 1500,
                 "start": "X", "landing": "Y", "launch_direction": "W", "hike_gain_m": 500, "flight_gain_m": 900},
            ]
        )
    )  # fmt: skip
    located = tmp_path / "located.json"
    located.write_text(
        json.dumps(
            {"routes": {
                "gipfel": {"lat": 46.9, "lon": 8.5, "matched": "Gipfel Gipfel (OW)", "canton": "OW",
                           "district": None, "municipality": "Kerns"},
                "lost": {"unmatched": "no single place"},
            }}
        )
    )  # fmt: skip
    gipfel, lost = load_hikeandfly(routes, located)
    assert (gipfel.kind, gipfel.id, gipfel.name, gipfel.canton) == ("hike_and_fly", "hikeandfly/gipfel", "Gipfel, 2000 m", "OW")
    assert gipfel.sectors == ((112.5, 157.5), (157.5, 202.5))  # SO = Südost
    assert gipfel.hike["hike_gain_m"] == 800 and gipfel.hike["located_as"] == "Gipfel Gipfel (OW)"
    assert gipfel.problem is None
    assert lost.problem.startswith("launch not located")


def test_committed_hikeandfly():
    from para_oracle.launch_sites import load_hikeandfly

    routes = load_hikeandfly(REPO_ROOT / "output" / "hikeandfly_routes_ch.json")
    assert len(routes) == 73
    assert all(r.kind == "hike_and_fly" for r in routes)
    located = [r for r in routes if r.problem is None]
    assert len(located) >= 50
    # Located launches lie in Switzerland, at the route's height (± 150 m, the script's rule).
    assert all(r.canton for r in located)


def test_find_tells_the_kinds_apart(tmp_path):
    from dataclasses import replace

    sites = [
        site("Poster"),
        replace(site("Summit"), kind="hike_and_fly", hike={"start": "Dorf", "hike_gain_m": 800}),
    ]
    answers = {s.id: location(12, 180, 20) for s in sites}
    store, _ = make_store(tmp_path, sites, answers)
    tool = launch_sites_tool(store)

    result = asyncio.run(tool(date="2026-11-05"))
    assert {p["name"]: p["kind"] for p in result["proposed"]} == {"Poster": "launch_site", "Summit": "hike_and_fly"}
    assert result["proposed_by_kind"] == {"launch_site": 1, "hike_and_fly": 1}
    summit = next(p for p in result["proposed"] if p["name"] == "Summit")
    assert summit["hike"]["hike_gain_m"] == 800
    assert "hike" not in next(p for p in result["proposed"] if p["name"] == "Poster")

    result = asyncio.run(tool(date="2026-11-05", kind="hike_and_fly"))
    assert [p["name"] for p in result["proposed"]] == ["Summit"]
    assert result["filters"] == {"kind": "hike_and_fly"}
    assert "kind must be one of" in asyncio.run(tool(date="2026-11-05", kind="paraglider"))["error"]


class FakeAirspace:
    """Every launch gets one danger, one caution and one info warning."""

    def __init__(self, down: bool = False):
        self.down = down

    async def launch_warnings(self, launches, day):
        if self.down:
            raise AirspaceUnavailable("The SHV/FSVL airspace data is unavailable: down")
        warnings = [{"level": level, "text": level} for level in ("danger", "caution", "info")]
        return {i: {"ceiling_m": 3950, "ceiling_by": "AWY", "warnings": warnings} for i, *_ in launches}, {"dabs": {"version": 1}}


def test_proposed_launches_carry_their_airspace_warnings(tmp_path):
    sites = [site(f"L{i:02d}") for i in range(AIRSPACE_DETAIL + 2)]
    store, _ = make_store(tmp_path, sites, {s.id: location(12, 180, 20) for s in sites})
    store.airspace = FakeAirspace()
    found = launch_sites_tools(store)[0]
    result = asyncio.run(found(date="2026-11-05"))
    proposed = result.return_value["proposed"]
    assert result.return_value["airspace"] == {"dabs": {"version": 1}}
    assert len(proposed[0]["airspace"]["warnings"]) == 3
    # Past the best few, the agent gets the danger warnings and counts; the map gets everything.
    last = proposed[-1]["airspace"]
    assert (last["danger"], last["caution_count"], last["info_count"]) == (["danger"], 1, 1)
    assert "warnings" not in last
    assert all(len(s["airspace"]["warnings"]) == 3 for s in result.metadata.value["sites"] if s["status"] == "fits")


def test_wind_result_survives_an_airspace_failure(tmp_path):
    store, _ = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)})
    store.airspace = FakeAirspace(down=True)
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05"))
    assert [p["name"] for p in result["proposed"]] == ["Good"]
    assert "Airspace was not checked" in result["airspace"]["error"]
    assert "airspace" not in result["proposed"][0]
