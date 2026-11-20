"""Launch-site tests: wind-sector parsing and the finder. They never touch the network."""

import asyncio
import json
from array import array
from datetime import UTC, date, datetime

import pytest

from para_oracle.launch_sites import Landing, LaunchSite, Unclear, in_sector, load_sites, parse_wind
from para_oracle.open_meteo_calls import CallLedger
from para_oracle.settings import REPO_ROOT
from para_oracle.sun import sun_times
from para_oracle.airspace import AirspaceUnavailable
from para_oracle.rain import RainForecast, RainPoint, RainUnavailable, Series
from para_oracle.tools.launch_sites import (
    AIRSPACE_DETAIL,
    LaunchWind,
    direction_range,
    from_behind,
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
from para_oracle.open_meteo_calls import AGENT_DAILY_CALLS
from para_oracle.wind import FIRST_HOUR, SWISS
from test_wind_aloft import make_location as make_aloft_location, make_store as make_aloft_store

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


def make_store(tmp_path, sites, answers, aloft=None):
    """Landings ("landing:lat,lon") not in `answers` get a calm wind; `aloft` is a WindAloft or None."""
    sent = []

    async def send(chunk, first_day):
        sent.append([s.id for s in chunk])
        answer = [answers.get(s.id) or location(5, 0, 8) if s.id.startswith("landing:") else answers[s.id] for s in chunk]
        return answer[0] if len(answer) == 1 else answer

    async def sleep(_):
        pass

    ledger = CallLedger(tmp_path / "calls.json", clock=lambda: NOW)
    return LaunchWind(sites, ledger, send=send, sleep=sleep, clock=lambda: NOW, aloft=aloft), sent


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


def with_clouds(loc: dict, base_by_hour: dict[int, float], default_base: float, low: float) -> dict:
    """`loc` with a cloud base (m above sea level) per Swiss hour, `default_base` elsewhere."""
    hours = [datetime.fromtimestamp(t, SWISS).hour for t in TIMES]
    loc["hourly"]["cloud_base"] = [base_by_hour.get(h, default_base) for h in hours]
    loc["hourly"]["cloud_cover_low"] = [low] * len(TIMES)
    return loc


def test_find_fails_hours_with_a_low_cloud_base(tmp_path):
    sites = [site("Cloudy"), site("Clear"), site("Lowbase", area="Nebel")]
    answers = {
        # The launch is at 1,500 m: 1,650 m is too close, 1,800 m is clear by 300 m.
        "test/cloudy": with_clouds(location(12, 180, 20), {9: 1650, 10: 1650}, 1800, 40),
        # Open-Meteo sends 20,900 m where no layer covers half the sky.
        "test/clear": with_clouds(location(12, 180, 20), {}, 20900, 0),
        "test/lowbase": with_clouds(location(12, 180, 20), {}, 1400, 100),
    }
    store, _ = make_store(tmp_path, sites, answers)
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05"))

    clear, cloudy = sorted(result["proposed"], key=lambda p: p["name"])
    assert cloudy["hours_that_fit"] == ["11:00-17:00"]
    assert cloudy["clouds"] == {"cloud_base_m_min": 1800, "low_cloud_pct_max": 40, "cloud_base_above_launch_m_min": 300}
    assert clear["hours_that_fit"] == ["09:00-17:00"]
    assert clear["clouds"]["cloud_base_m_min"] is None
    assert "no cloud layer" in clear["clouds"]["cloud_base"]
    assert result["not_proposed_count"] == 1

    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05", area="nebel"))
    assert result["not_proposed"][0]["hours_failing"] == {"cloud_base": 9, "dark": 1}


def test_find_without_cloud_data_checks_the_wind_only(tmp_path):
    store, _ = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)})
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05"))
    good = result["proposed"][0]
    assert good["hours_that_fit"] == ["09:00-17:00"]
    assert good["clouds"] == {"cloud_base_m_min": None, "low_cloud_pct_max": None, "hours_without_cloud_data": 9}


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


def test_show_launch_site_focuses_the_launch(tmp_path):
    store, _ = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)})
    find, _, show_site = launch_sites_tools(store)
    result_id = asyncio.run(find(date="2026-11-05")).return_value["result_id"]
    assert "test/other" in asyncio.run(show_site(result_id=result_id, site_id="test/other"))["error"]
    shown = asyncio.run(show_site(result_id=result_id, site_id="test/good"))
    assert shown.metadata.name == "launch_site_focus"
    assert shown.metadata.value == {"result_id": result_id, "site_id": "test/good"}
    assert shown.return_value == {"shown": "Good", "card_in_chat": True, "landings": []}


def test_scaled_image_url():
    from para_oracle.launch_sites import scaled_image_url

    assert scaled_image_url("https://cdn.shopify.com/s/files/a.jpg?v=1", 2000) == "https://cdn.shopify.com/s/files/a.jpg?v=1&width=2000"
    assert scaled_image_url("https://example.org/a.jpg", 2000) == "https://example.org/a.jpg"


def test_photos_go_to_the_map_but_never_to_the_agent(tmp_path):
    from dataclasses import replace

    photo = {"url": "https://cdn.example/good.jpg", "credit": None, "page": "https://x.example", "source": "test"}
    store, _ = make_store(tmp_path, [replace(site("Good"), photos=(photo,))], {"test/good": location(12, 180, 20)})
    find, _, show_site = launch_sites_tools(store)
    found = asyncio.run(find(date="2026-11-05"))
    assert "cdn.example" not in json.dumps(found.return_value)
    assert found.metadata.value["sites"][0]["photos"] == [photo]
    shown = asyncio.run(show_site(result_id=found.return_value["result_id"], site_id="test/good"))
    assert "cdn.example" not in json.dumps(shown.return_value)


# --- Landings -----------------------------------------------------------------------------------


def test_committed_landings():
    sites = {s.id: s for s in load_sites(REPO_ROOT / "output" / "sites.json")}
    assert sum(len(s.landings) > 0 for s in sites.values()) == 189
    ruogig = sites["210928-eggberge/1-ruogig-1870m"]
    assert [l.name for l in ruogig.landings] == ["A Schattdorf 480m", "B Altdorf 437m", "C Bürglen 686m"]
    assert (ruogig.landings[0].altitude_m, ruogig.landings[0].difficulty) == (480, "mittel")
    # Lenk's landings lie near Lake Lucerne (data-pipeline.md §5); Klewenalp's B has no coordinates.
    lenk = sites["lenk-low/1-betelberg-mulkerblatten-1980-m"]
    assert {l.problem for l in lenk.landings} == {"coordinates known to be wrong"}
    klewenalp = next(s for s in sites.values() if s.source == "Klewenalp.pdf")
    assert [l.problem for l in klewenalp.landings] == [None, "no coordinates on the poster"]


def landing(name, lat=46.69, lon=8.0, altitude_m=600, problem=None):
    return Landing(name, lat, lon, altitude_m, "einfach", "Im Sommer starker Talwind!", None, problem)


def test_find_lists_landings_nearest_first(tmp_path):
    landings = (
        landing("A Far", lat=46.6),
        landing("B Near"),
        landing("C Unknown", None, None, None, "no coordinates on the poster"),
    )
    good = LaunchSite(**{**site("Good").__dict__, "landings": landings})
    store, _ = make_store(tmp_path, [good], {"test/good": location(12, 180, 20)})
    find, show, show_site = launch_sites_tools(store)
    result = asyncio.run(find(date="2026-11-05")).return_value
    listed = result["proposed"][0]["landings"]
    assert [l["name"] for l in listed] == ["B Near", "A Far", "C Unknown"]
    assert listed[0] == {
        "name": "B Near",
        "latitude": 46.69,
        "longitude": 8.0,
        "altitude_m": 600,
        "distance_km": 1.1,
        "height_below_launch_m": 900,
        "difficulty": "einfach",
        "remarks": "Im Sommer starker Talwind!",
    }
    assert listed[2]["latitude"] is None and "distance_km" not in listed[2]
    # The map gets them too, and showing the launch gives them to the agent.
    assert asyncio.run(show(result_id=result["result_id"])).metadata.value["sites"][0]["landings"] == listed
    picked = asyncio.run(show_site(result_id=result["result_id"], site_id="test/good"))
    assert picked.return_value["landings"] == listed


def test_find_counts_the_landings_of_the_other_launches(tmp_path):
    sites = [
        LaunchSite(**{**site(f"L{i:02d}").__dict__, "landings": (landing("A"),)}) for i in range(AIRSPACE_DETAIL + 1)
    ]
    store, _ = make_store(tmp_path, sites, {s.id: location(12, 180, 20) for s in sites})
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05"))
    assert "landings" in result["proposed"][0]
    last = result["proposed"][AIRSPACE_DETAIL]
    assert "landings" not in last and last["landings_count"] == 1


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
                 "flight_gain_m": 1200, "image_url": "https://cdn.example/gipfel.jpg", "photo_credit": "@pilot"},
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
    photos = tmp_path / "photos.json"
    photos.write_text(json.dumps({"photos": {"https://cdn.example/gipfel.jpg": {"aspect": 5.0, "panels": [[0, 0.5], [0.51, 1]]}}}))
    gipfel, lost = load_hikeandfly(routes, located, photos)
    assert (gipfel.kind, gipfel.id, gipfel.name, gipfel.canton) == ("hike_and_fly", "hikeandfly/gipfel", "Gipfel, 2000 m", "OW")
    assert gipfel.sectors == ((112.5, 157.5), (157.5, 202.5))  # SO = Südost
    assert gipfel.hike["hike_gain_m"] == 800 and gipfel.hike["located_as"] == "Gipfel Gipfel (OW)"
    assert gipfel.problem is None
    assert gipfel.photos == ({"url": "https://cdn.example/gipfel.jpg", "credit": "@pilot",
                              "page": "https://hikeandfly.com/de-ch/pages/gipfel", "source": "hikeandfly.com",
                              "aspect": 5.0, "panels": [[0, 0.5], [0.51, 1]],
                              "thumb": "https://cdn.example/gipfel.jpg", "large": "https://cdn.example/gipfel.jpg"},)
    assert lost.problem.startswith("launch not located")
    assert lost.photos == ()


def test_committed_hikeandfly():
    from para_oracle.launch_sites import load_hikeandfly

    routes = load_hikeandfly(REPO_ROOT / "output" / "hikeandfly_routes_ch.json")
    assert len(routes) == 73
    assert all(r.kind == "hike_and_fly" for r in routes)
    located = [r for r in routes if r.problem is None]
    assert len(located) >= 50
    # Located launches lie in Switzerland, at the route's height (± 150 m, the script's rule).
    assert all(r.canton for r in located)
    # Every route's collage is split into its photos, and the cards load a smaller copy.
    assert all(len(r.photos) == 1 and 3 <= len(r.photos[0]["panels"]) <= 6 for r in routes)
    assert all("width=2000" in r.photos[0]["thumb"] for r in routes)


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


# --- Rain ---------------------------------------------------------------------------------------


class FakeRain:
    """A rain store over one forecast point next to the test launches (46.7 N, 8.0 E): from the
    Swiss hour `wet_from` on 0.8 mm and 90 % per hour, before that dry with 20 %; a thunderstorm
    symbol (24) for the 3 hours up to the Swiss hour `storm_at`, else symbol 2."""

    def __init__(self, wet_from=None, storm_at=None, fail=False, far=False):
        self.wet_from, self.storm_at, self.fail, self.far = wet_from, storm_at, fail, far

    async def current(self):
        if self.fail:
            raise RainUnavailable("MeteoSwiss's rain forecast is unavailable right now.")
        point = RainPoint(7, "Testdorf", "postcode", 900.0, 46.5 if self.far else 46.71, 8.0)
        stamps = TIMES + [TIMES[-1] + 3600]
        mm, pct, symbol = array("d"), array("d"), array("d")
        for unix in stamps:
            # A file's value at T covers the hour (or 3 hours) up to T.
            local = datetime.fromtimestamp(unix, SWISS)
            wet = self.wet_from is not None and datetime.fromtimestamp(unix - 3600, SWISS).hour >= self.wet_from
            mm.append(0.8 if wet else 0.0)
            pct.append(90 if wet else 20)
            symbol.append(24 if local.date() == DAY and local.hour == self.storm_at else 2)
        return RainForecast(
            datetime(2026, 11, 4, 18, tzinfo=UTC),
            NOW,
            [point],
            Series(stamps[0], {7: mm}),
            Series(stamps[0], {7: pct}),
            Series(stamps[0], {7: symbol}),
        )


def test_find_leaves_out_rainy_hours(tmp_path):
    store, _ = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)})
    store.rain = FakeRain(wet_from=13)
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05", area="good"))
    # 12:00 counts the hours 11-12 and 12-13; 13:00 already has rain from 13:00 on.
    (good,) = result["proposed"]
    assert good["hours_that_fit"] == ["09:00-12:00"]
    assert good["local_forecast"] == {
        "forecast_point": "Testdorf (postcode, 900 m)",
        "distance_km": 1.1,
        "rain_mm_max": 0.0,
        "rain_probability_max_pct": 20,
        "thunderstorm_risk_hours": [],
    }
    assert result["local_forecast"]["forecast_run"] == "2026-11-04T18:00:00Z"
    assert "team heuristics" in result["local_forecast"]["rules"]

    store.rain = FakeRain(wet_from=0)
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05", area="good"))
    assert result["proposed"] == []
    assert result["not_proposed"][0]["hours_failing"] == {"rain": 9, "dark": 1}
    payload = store.map_payload(result["result_id"], None)
    noon = payload["hours"].index("2026-11-05T12:00:00+01:00")
    assert payload["sites"][0]["hourly"][noon][3:] == [False, ["rain"]]


def test_find_leaves_out_hours_with_thunderstorm_risk(tmp_path):
    store, _ = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)})
    store.rain = FakeRain(storm_at=15)  # thunderstorms forecast for 12:00-15:00
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05", area="good"))
    (good,) = result["proposed"]
    assert good["hours_that_fit"] == ["09:00-11:00", "15:00-17:00"]
    assert good["local_forecast"]["thunderstorm_risk_hours"] == ["12:00-14:00"]

    store.rain = FakeRain(storm_at=15)
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05", area="good", from_hour=12, to_hour=14))
    assert result["not_proposed"][0]["hours_failing"] == {"thunderstorm": 3}


def test_find_without_a_forecast_point_proposes_nothing(tmp_path):
    store, _ = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)})
    store.rain = FakeRain(far=True)  # 22 km away
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05", area="good"))
    assert result["proposed"] == []
    assert result["not_proposed"][0]["hours_failing"] == {"no_local_forecast": 9, "dark": 1}


def test_find_without_local_forecast_still_checks_wind(tmp_path):
    store, _ = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)})
    store.rain = FakeRain(fail=True)
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05"))
    assert result["proposed"][0]["hours_that_fit"] == ["09:00-17:00"]
    assert "local_forecast" not in result["proposed"][0]
    assert "were not checked" in result["local_forecast"]["error"]


# --- Wind above the launch, lee and the nearest landing -------------------------------------------


def aloft_store(tmp_path, speed=lambda z: 10.0, direction=lambda z: 180.0, budget=AGENT_DAILY_CALLS):
    """A WindAloft whose columns stand on the test launch's terrain (1,500 m). Above it the model
    heights are 1,620 m (100 m above the launch), 1,680 m (200 m) and 800 hPa at 2,036 m (500 and 1,000 m)."""
    store, sent = make_aloft_store(tmp_path, location=make_aloft_location(1500.0, speed, direction))
    store.budget = budget
    return store, sent


def test_from_behind():
    assert from_behind(0, SOUTH)  # a north wind over a south launch
    assert not from_behind(260, SOUTH)  # 57.5° past the sector's edge: a crosswind, not from behind
    assert from_behind(300, SOUTH)  # 97.5° past it
    assert not from_behind(0, ((0, 360),))  # "alle"
    assert not from_behind(0, ((90, 270),))  # widened by 90° on both sides: the full circle


def test_find_fails_hours_with_too_much_wind_above_the_launch(tmp_path):
    aloft, _ = aloft_store(tmp_path, speed=lambda z: 10.0 if z < 1900 else 40.0)
    store, _ = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)}, aloft=aloft)
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05", area="Testgebiet"))
    assert result["proposed"] == []
    assert result["not_proposed"][0]["hours_failing"] == {"wind_aloft": 9, "dark": 1}  # 18:00 is dark
    assert "100, 200, 500 m above the launch" in result["wind_above_launch"]["an_hour_fails_when"]
    # The pilot's higher limit lets the launch through.
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05", max_wind_kmh=45, max_gust_kmh=50))
    above = result["proposed"][0]["wind_above_launch"]
    assert above == [
        {"above_launch_m": 100, "wind_kmh_max": 10.0, "from_deg": 180, "model_height_above_launch_m": 120},
        {"above_launch_m": 200, "wind_kmh_max": 10.0, "from_deg": 180, "model_height_above_launch_m": 180},
        {"above_launch_m": 500, "wind_kmh_max": 40.0, "from_deg": 180, "model_height_above_launch_m": 536},
    ]
    assert result["wind_above_launch"]["icon_d2_run"]


def test_find_warns_of_lee_but_still_proposes(tmp_path):
    aloft, _ = aloft_store(
        tmp_path, speed=lambda z: 10.0 if z < 1900 else 20.0, direction=lambda z: 180.0 if z < 1900 else 0.0
    )
    store, _ = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)}, aloft=aloft)
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05"))
    assert result["proposed"][0]["lee_warning"] == {
        "hours": ["09:00-17:00"],
        "wind_kmh_max": 20.0,
        "from_deg": 0,
        "above_launch_m": 500,
        "model_height_above_launch_m": 536,
    }
    # The same wind from the launch's side, or too weak from behind, gives no warning.
    for speed, direction in ((20.0, 180.0), (10.0, 0.0)):
        aloft, _ = aloft_store(tmp_path, speed=lambda z, s=speed: s, direction=lambda z, d=direction: d)
        store, _ = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)}, aloft=aloft)
        assert "lee_warning" not in asyncio.run(launch_sites_tool(store)(date="2026-11-05"))["proposed"][0]


def test_find_fetches_the_wind_above_only_where_an_hour_passes(tmp_path):
    aloft, sent = aloft_store(tmp_path)
    sites = [site("Good"), LaunchSite(**{**site("Tailwind").__dict__, "lat": 46.8})]
    answers = {"test/good": location(12, 180, 20), "test/tailwind": location(12, 0, 20)}
    store, _ = make_store(tmp_path, sites, answers, aloft=aloft)
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05"))
    assert [p["name"] for p in result["proposed"]] == ["Good"]
    assert sent == [[(46.7, 8.0)]]


def test_find_without_the_wind_above_still_checks_the_rest(tmp_path):
    aloft, sent = aloft_store(tmp_path, budget=0)
    store, _ = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)}, aloft=aloft)
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05"))
    assert [p["name"] for p in result["proposed"]] == ["Good"]
    assert "wind_above_launch" not in result["proposed"][0]
    assert "not checked" in result["wind_above_launch"]["error"]
    assert sent == []


def landing_location(strong_from: int) -> dict:
    """Calm at the landing until the Swiss hour `strong_from`, then 15 km/h with 40 km/h gusts."""
    loc = location(5, 0, 8)
    strong = [datetime.fromtimestamp(t, SWISS).hour >= strong_from for t in TIMES]
    loc["hourly"]["wind_speed_10m"] = [15.0 if s else 5.0 for s in strong]
    loc["hourly"]["wind_gusts_10m"] = [40.0 if s else 8.0 for s in strong]
    return loc


def test_find_checks_the_wind_at_the_nearest_landing(tmp_path):
    landings = (landing("A Far", lat=46.6), landing("B Near"))
    good = LaunchSite(**{**site("Good").__dict__, "landings": landings})
    # Gusty at B Near from 14:00: 13:00 fails too, as the pilot lands in the next hour. A Far is not checked.
    answers = {"test/good": location(12, 180, 20), "landing:46.6900,8.0000": landing_location(14)}
    store, sent = make_store(tmp_path, [good], answers)
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05", area="Testgebiet"))
    assert sent == [["test/good"], ["landing:46.6900,8.0000"]]
    proposed = result["proposed"][0]
    assert proposed["hours_that_fit"] == ["09:00-12:00"]
    assert proposed["landing_wind"] == {
        "checked": True,
        "landing": "B Near",
        "distance_km": 1.1,
        "wind_kmh_max": 5.0,
        "gust_kmh_max": 8.0,
    }
    hourly = asyncio.run(launch_sites_tools(store)[1](result_id=result["result_id"])).metadata.value["sites"][0]["hourly"]
    assert hourly[13 - FIRST_HOUR][4] == ["landing_wind"]
    # Gusty all day: never proposed.
    answers["landing:46.6900,8.0000"] = landing_location(0)
    store, _ = make_store(tmp_path, [good], answers)
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05", area="Testgebiet"))
    assert result["not_proposed"][0]["hours_failing"] == {"landing_wind": 9, "dark": 1}


def test_find_says_when_a_launch_has_no_landing_to_check(tmp_path):
    store, sent = make_store(tmp_path, [site("Good")], {"test/good": location(12, 180, 20)})
    result = asyncio.run(launch_sites_tool(store)(date="2026-11-05"))
    assert result["proposed"][0]["landing_wind"] == {"checked": False, "why": "no landing with coordinates in the data"}
    assert sent == [["test/good"]]
