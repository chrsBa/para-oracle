"""Route tests: the climb and time maths, and the trip in steps for each way to travel. They never touch the network:
openrouteservice, transport.opendata.ch, swisstopo's profile and the place search are stubbed."""

import asyncio

import pytest

from para_oracle import routes, trails
from para_oracle.geocode import Place
from para_oracle.routes import RoutePlanner, climb, parse_duration, swiss_time, thin, to_lv95, walking_minutes
from para_oracle.tools import routes as route_tool
from para_oracle.tools.routes import MAP_EVENT, route_tools

LAUNCH = {"to_latitude": 46.9793, "to_longitude": 8.2552, "to_name": "Pilatus Kulm"}


class FakeResponse:
    def __init__(self, data, status_code=200):
        self.data = data
        self.status_code = status_code

    def json(self):
        return self.data

    def raise_for_status(self):
        pass


class FakeClient:
    """Answers by URL: `answers` maps a URL fragment to a JSON body or a FakeResponse."""

    answers: dict = {}
    calls: list = []

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def _answer(self, url, **kwargs):
        FakeClient.calls.append((url, kwargs))
        for fragment, body in FakeClient.answers.items():
            if fragment in url:
                if callable(body):
                    body = body(kwargs)
                return body if isinstance(body, FakeResponse) else FakeResponse(body)
        raise AssertionError(f"unexpected request {url}")

    async def get(self, url, **kwargs):
        return await self._answer(url, **kwargs)

    async def post(self, url, **kwargs):
        return await self._answer(url, **kwargs)


@pytest.fixture
def fake_http(monkeypatch):
    FakeClient.answers = {}
    FakeClient.calls = []
    # routes and trails share the httpx2 module, so this patches both.
    monkeypatch.setattr(routes.httpx2, "AsyncClient", FakeClient)
    trails._cache.items.clear()

    async def find_place(name, near=None):
        return Place(f"{name} (OW)", 46.9555, 8.2772)

    monkeypatch.setattr(route_tool, "find_place", find_place)
    return FakeClient


def ors_feature(line, distance, duration, extras=None):
    properties = {"summary": {"distance": distance, "duration": duration}}
    if extras:
        properties["extras"] = extras
    return {"features": [{"geometry": {"coordinates": line}, "properties": properties}]}


def tool(key="test-key"):
    return route_tools(RoutePlanner(key))[0]


def run(coroutine):
    return asyncio.run(coroutine)


def test_lv95_of_the_bern_origin():
    east, north = to_lv95(46.95108, 7.43864)
    assert abs(east - 2600000) < 5 and abs(north - 1200000) < 5


def test_climb_counts_up_and_down():
    assert climb([500, 600, 550, 900]) == (450, 50)


def test_walking_time_din_33466():
    # 12 km: 3 h flat; 600 m up and down: 2 h + 1.2 h = 3.2 h; 3.2 + 3 / 2 = 4.7 h.
    assert walking_minutes(12000, 600, 600) == 282
    # Steep and short: the vertical time leads.
    assert walking_minutes(2000, 900, 0) == 195


def test_parsers():
    assert parse_duration("00d02:14:00") == 134
    assert parse_duration("01d00:05:00") == 1445
    assert swiss_time("2026-11-08T08:10:00+0100") == "08:10"
    assert swiss_time(None) is None


def test_thin_keeps_ends():
    line = [[i, i] for i in range(100)]
    thinned = thin(line, 10)
    assert len(thinned) == 10 and thinned[0] == line[0] and thinned[-1] == line[-1]


def calls_to(fake_http, fragment):
    return [kwargs for url, kwargs in fake_http.calls if fragment in url]


def station(name, lat, lon, id_=None, **times):
    return {"station": {"id": id_, "name": name, "coordinate": {"x": lat, "y": lon}}, **times}


def ride(category, number, frm, to, dep, arr):
    return {
        "journey": {"category": category, "number": number, "operator": "X", "to": to[0], "passList": [station(*frm), station(*to)]},
        "departure": {**station(*frm), "departure": f"2026-11-08T{dep}:00+0100"},
        "arrival": {**station(*to), "arrival": f"2026-11-08T{arr}:00+0100"},
    }


def walk(frm, to, dep, arr, seconds):
    return {
        "journey": None,
        "walk": {"duration": seconds},
        "departure": {**station(*frm), "departure": f"2026-11-08T{dep}:00+0100"},
        "arrival": {**station(*to), "arrival": f"2026-11-08T{arr}:00+0100"},
    }


LUZERN = ("Luzern", 47.050, 8.310, "8505000")
ALPNACHSTAD = ("Alpnachstad", 46.955, 8.278, "8508450")
VALLEY = ("Alpnachstad PB", 46.9555, 8.2772, "8508458")
KULM = ("Pilatus Kulm", 46.9794, 8.2559, "8508456")
AT_LAUNCH = ("46.9793,8.2552", 46.9793, 8.2552)


def connection(sections, arrival="09:14"):
    first, last = sections[0]["departure"], sections[-1]["arrival"]
    return {
        "duration": "00d01:02:00",
        "transfers": 1,
        "from": {**first},
        "to": {**last, "arrival": f"2026-11-08T{arrival}:00+0100", "arrivalTimestamp": int(arrival.replace(":", ""))},
        "sections": sections,
    }


TO_PILATUS = connection(
    [
        ride("S", "5", LUZERN, ALPNACHSTAD, "08:12", "08:28"),
        walk(ALPNACHSTAD, VALLEY, "08:28", "08:32", 240),
        ride("CC", "R83", VALLEY, KULM, "08:45", "09:12"),
        walk(KULM, AT_LAUNCH, "09:12", "09:14", 120),
    ]
)
UP_PILATUS = connection(
    [ride("CC", "R83", VALLEY, KULM, "09:20", "09:47"), walk(KULM, AT_LAUNCH, "09:47", "09:49", 120)], "09:49"
)


def timetable(kwargs):
    """The whole way from Luzern; the lift alone from the valley station."""
    if kwargs["params"]["from"] == VALLEY[3]:
        return {"connections": [UP_PILATUS]}
    return {"from": {"name": "Luzern"}, "connections": [TO_PILATUS]}


def test_needs_a_start(fake_http):
    result = run(tool()(travel="car", **LAUNCH))
    assert result["error"] == "No start given."
    assert "ask_device_location" in result["next_step"]
    assert not fake_http.calls


def test_launch_outside_switzerland(fake_http):
    result = run(tool()(travel="car", to_latitude=40.0, to_longitude=8.0, to_name="X", from_place="Luzern"))
    assert "outside Switzerland" in result["error"]


def test_bad_time_is_rejected(fake_http):
    result = run(tool()(travel="public_transport", from_place="Bern", time="9 Uhr", **LAUNCH))
    assert result["error"].startswith("Invalid request")


def test_public_transport_goes_to_the_valley_station_then_up_by_lift(fake_http):
    fake_http.answers = {"transport.opendata.ch": timetable}
    result = run(tool(key=None)(travel="public_transport", from_place="Luzern", date="2026-11-08", time="08:00", **LAUNCH))
    value = result.return_value
    assert value["bottom"]["name"] == "Alpnachstad PB" and value["bottom"]["kind"] == "lift valley station"
    to_bottom, up = value["steps"]
    assert (to_bottom["step"], to_bottom["by"], to_bottom["departure"], to_bottom["arrival"]) == ("to_the_bottom", "public_transport", "08:12", "08:32")
    assert (up["by"], up["departure"], up["arrival"]) == ("lift", "08:45", "09:14")
    assert up["sections"][0]["lift"] is True and up["sections"][-1]["to"] == "Pilatus Kulm"
    assert any("operator" in note for note in value["notes"])
    # One timetable call answers the whole way.
    assert len(calls_to(fake_http, "transport")) == 1
    params = calls_to(fake_http, "transport")[0]["params"]
    assert params["to"] == "46.97930,8.25520" and (params["date"], params["time"]) == ("2026-11-08", "08:00")
    legs = result.metadata.value["legs"]
    assert [leg["mode"] for leg in legs] == ["transit", "walk", "cableway", "walk"]
    assert result.metadata.value["trails"] is None
    # The trip panel shows the same steps the agent got.
    trip = result.metadata.value["trip"]
    assert trip["steps"] == value["steps"] and trip["route_id"] == result.metadata.value["route_id"]
    assert "drawn_on_map" not in trip


def test_car_drives_to_the_valley_station_and_takes_the_lift_after_arriving(fake_http):
    fake_http.answers = {
        "transport.opendata.ch": timetable,
        "driving-car": ors_feature([[8.31, 47.05], [8.2772, 46.9555]], 15300, 1260),
    }
    result = run(tool()(travel="car", from_place="Luzern", date="2026-11-08", time="08:00", **LAUNCH))
    drive, up = result.return_value["steps"]
    assert (drive["by"], drive["to"], drive["distance_km"], drive["duration"]) == ("car", "Alpnachstad PB", 15.3, "21 min")
    assert (drive["leave_at"], drive["at_the_bottom"]) == ("08:00", "08:21")
    # The car goes to the valley station, not to the launch on the mountain.
    car_body = calls_to(fake_http, "driving-car")[0]["json"]
    assert car_body["coordinates"][-1] == [8.2772, 46.9555]
    # The lift from the station itself (its id), after the car arrives.
    lift_params = calls_to(fake_http, "transport")[1]["params"]
    assert (lift_params["from"], lift_params["time"]) == (VALLEY[3], "08:21")
    assert (up["by"], up["departure"]) == ("lift", "09:20")
    assert [leg["mode"] for leg in result.metadata.value["legs"]] == ["car", "cableway", "walk"]


def test_car_arrive_by_says_when_to_leave(fake_http):
    fake_http.answers = {
        "transport.opendata.ch": timetable,
        "driving-car": ors_feature([[8.31, 47.05], [8.2772, 46.9555]], 15300, 1260),
    }
    result = run(tool()(travel="car", from_place="Luzern", date="2026-11-08", time="10:00", arrive_by=True, **LAUNCH))
    drive = result.return_value["steps"][0]
    # The lift leaves at 09:20; 21 min by car before that.
    assert (drive["leave_by"], drive["at_the_bottom_by"]) == ("08:59", "09:20")
    assert all(call["params"]["isArrivalTime"] == 1 for call in calls_to(fake_http, "transport"))


def test_car_via_a_place_routes_through_it(fake_http):
    fake_http.answers = {
        "transport.opendata.ch": timetable,
        "driving-car": ors_feature([[8.31, 47.05], [8.2772, 46.9555]], 25300, 2160),
    }
    result = run(tool()(travel="car", from_place="Luzern", via_place="Stans", **LAUNCH))
    drive = result.return_value["steps"][0]
    assert drive["via"] == "Stans (OW)" and result.return_value["via_found"] == "Stans (OW)"
    car_body = calls_to(fake_http, "driving-car")[0]["json"]
    assert len(car_body["coordinates"]) == len(car_body["radiuses"]) == 3
    # The timetable only finds the bottom for a car; the via is the road's.
    assert all("via[]" not in call["params"] for call in calls_to(fake_http, "transport"))


def test_public_transport_via_a_place_asks_the_timetable_for_it(fake_http):
    fake_http.answers = {"transport.opendata.ch": timetable}
    run(tool()(travel="public_transport", from_place="Luzern", via_place="Bern", **LAUNCH))
    assert calls_to(fake_http, "transport")[0]["params"]["via[]"] == "Bern"


def test_via_needs_a_way_to_the_bottom(fake_http):
    result = run(tool()(travel="none", up="hike", from_place="Alpnachstad", via_place="Stans", **LAUNCH))
    assert "via" in result["error"]


def test_without_a_key_the_lift_is_still_planned(fake_http):
    fake_http.answers = {"transport.opendata.ch": timetable}
    result = run(tool(key=None)(travel="car", from_place="Luzern", **LAUNCH))
    drive, up = result.return_value["steps"]
    assert "OPENROUTESERVICE_API_KEY" in drive["error"]
    assert up["by"] == "lift"
    assert calls_to(fake_http, "openrouteservice") == []


def test_bike_types_pick_the_profile(fake_http):
    fake_http.answers = {
        "transport.opendata.ch": timetable,
        "cycling-mountain": ors_feature([[8.31, 47.05], [8.2772, 46.9555]], 20000, 5400),
    }
    result = run(tool()(travel="mountain_bike", from_place="Luzern", **LAUNCH))
    assert result.return_value["steps"][0]["duration"] == "1 h 30 min"
    assert result.metadata.value["mode"] == "bike"


def test_no_road_route_is_a_failed_step_and_the_way_up_still_shows(fake_http):
    fake_http.answers = {
        "transport.opendata.ch": timetable,
        "driving-car": FakeResponse({"error": {"code": 2009, "message": "Route could not be found"}}, 404),
    }
    result = run(tool()(travel="car", from_place="Luzern", date="2026-11-08", time="08:00", **LAUNCH))
    drive, up = result.return_value["steps"]
    assert "found no car route" in drive["error"] and up["by"] == "lift"


HIKE_LINE = [[8.2772, 46.9555, 440], [8.27, 46.97, 1200], [8.2553, 46.9793, 2090]]
HIKE = {
    "foot-hiking": ors_feature(
        HIKE_LINE, 4500, 9000, {"traildifficulty": {"summary": [{"value": 2, "distance": 3000}, {"value": 3, "distance": 1500}]}}
    ),
    "profile.json": [{"alts": {"COMB": h}} for h in (440, 800, 760, 1500, 2090)],
    # Two trail sections: one along the hike, one 5 km away.
    "identify": {
        "results": [
            {"geometry": {"type": "LineString", "coordinates": [[8.2772, 46.9556], [8.27, 46.9701]]}, "properties": {"hikingtype": None}},
            {"geometry": {"type": "LineString", "coordinates": [[8.33, 46.99], [8.34, 47.0]]}, "properties": {"hikingtype": "Alpinwanderweg"}},
        ]
    },
}


def test_hike_up_from_the_valley_station(fake_http):
    fake_http.answers = {"transport.opendata.ch": timetable, **HIKE}
    result = run(tool()(travel="public_transport", up="hike", from_place="Luzern", date="2026-11-08", time="08:00", **LAUNCH))
    value = result.return_value
    to_bottom, hike = value["steps"]
    assert to_bottom["by"] == "public_transport"
    assert (hike["by"], hike["from"], hike["ascent_m"], hike["descent_m"]) == ("hike", "Alpnachstad PB", 1690, 40)
    assert (hike["lowest_m"], hike["highest_m"]) == (440, 2090)
    # 4.5 km: 1.125 h flat; 1690/300 + 40/500 = 5.713 h; 5.713 + 0.5625 = 6.276 h.
    assert hike["walking_time_minutes"] == 377
    assert hike["trail_grades"][0]["grade"].startswith("T3")
    hike_body = calls_to(fake_http, "foot-hiking")[0]["json"]
    assert hike_body["coordinates"] == [[8.2772, 46.9555], [8.2552, 46.9793]]
    # swisstopo's profile wants LV95.
    form = calls_to(fake_http, "profile.json")[0]["data"]
    assert form["sr"] == "2056" and "2662" in form["geom"]
    event = result.metadata.value
    # Only the trail along the hike, not the one 5 km away.
    assert len(event["trails"]["features"]) == 1 and "swisstopo" in event["source"]
    assert value["trails_on_map"]["sections"] == 1 and value["trails_on_map"]["alpine_km"] == 0
    assert [leg["mode"] for leg in event["legs"]][-1] == "foot"


def test_already_at_the_bottom_hikes_from_there(fake_http):
    fake_http.answers = dict(HIKE)
    result = run(tool()(travel="none", up="hike", from_place="Alpnachstad", **LAUNCH))
    value = result.return_value
    assert value["bottom"]["kind"] == "where the pilot starts" and value["bottom"]["name"] == "Alpnachstad (OW)"
    assert [step["step"] for step in value["steps"]] == ["up"]
    assert calls_to(fake_http, "transport") == []


def test_without_a_lift_the_bottom_is_the_last_stop_and_auto_hikes(fake_http):
    village = ("Hergiswil, Brunni", 46.98, 8.29, "8590000")
    no_lift = connection(
        [ride("B", "1", LUZERN, village, "08:00", "08:20"), walk(village, AT_LAUNCH, "08:20", "10:20", 7200)], "10:20"
    )
    fake_http.answers = {"transport.opendata.ch": {"connections": [no_lift]}, **HIKE}
    result = run(tool()(travel="public_transport", from_place="Luzern", **LAUNCH))
    value = result.return_value
    assert value["bottom"]["name"] == "Hergiswil, Brunni" and value["bottom"]["kind"].startswith("last public transport stop")
    assert [step["by"] for step in value["steps"]] == ["public_transport", "hike"]


def test_arrive_by_takes_the_latest_connection_in_time(fake_http):
    early = connection(
        [ride("CC", "R83", VALLEY, KULM, "06:45", "07:12"), walk(KULM, AT_LAUNCH, "07:12", "07:14", 120)], "07:14"
    )
    fake_http.answers = {"transport.opendata.ch": {"connections": [early, TO_PILATUS]}}
    result = run(tool()(travel="public_transport", from_place="Luzern", time="09:30", arrive_by=True, **LAUNCH))
    assert result.return_value["steps"][-1]["arrival"] == "09:14"


def test_no_connection(fake_http):
    fake_http.answers = {"transport.opendata.ch": {"connections": []}}
    result = run(tool()(travel="public_transport", from_place="Nowhere", **LAUNCH))
    assert "no connection" in result["error"]


TOP = {"id": "8509276", "name": "Muottas Muragl", "distance": 781, "coordinate": {"x": 46.5217, "y": 9.9019}}
VALLEY_STOP = {"id": "8509275", "name": "Punt Muragl (Talstation)", "distance": 2585, "coordinate": {"x": 46.5090, "y": 9.8829}}
MUOTTAS = {"to_latitude": 46.5208, "to_longitude": 9.912, "to_name": "1 Muottas Muragl Sommer"}
TO_VALLEY_STOP = connection(
    [ride("R", "15", ("Samedan", 46.537, 9.872, "1"), ("Punt Muragl", 46.5098, 9.8812, "8509254"), "09:00", "09:10")],
    "09:10",
)


def closed_lift_timetable(kwargs):
    # No connection reaches the launch or the top station: the funicular is closed.
    return {"connections": [TO_VALLEY_STOP]} if kwargs["params"]["to"] == VALLEY_STOP["id"] else {"connections": []}


def test_closed_lift_goes_to_the_nearest_reachable_stop_and_says_why(fake_http):
    fake_http.answers = {
        "/connections": closed_lift_timetable,
        "/locations": {"stations": [{"id": None, "name": "an address", "distance": 10, "coordinate": {"x": 46.52, "y": 9.91}}, TOP, VALLEY_STOP]},
        "/stationboard": {"stationboard": [{"stop": {"departure": "2026-12-20T07:45:00+0100"}}]},
        **HIKE,
    }
    result = run(tool()(travel="public_transport", from_place="Samedan", date="2026-11-07", time="09:00", **MUOTTAS))
    value = result.return_value
    assert value["bottom"]["name"] == "Punt Muragl (Talstation)"
    assert value["bottom"]["kind"] == "nearest stop the timetable reaches that day"
    assert [step["by"] for step in value["steps"]] == ["public_transport", "hike"]
    assert any("no departures from Muottas Muragl on 2026-11-07" in note for note in value["notes"])
    # Only the station by the launch is checked for service, on that day.
    boards = calls_to(fake_http, "/stationboard")
    assert [b["params"]["id"] for b in boards] == [TOP["id"]] and boards[0]["params"]["datetime"].startswith("2026-11-07")


OTHER_VALLEY = ("Kriens Talstation", 46.9555, 8.2772, "V1")
OTHER_TOP = ("Fräkmüntegg", 46.968, 8.268, "T1")
NO_SNAP = FakeResponse({"error": {"code": 2010, "message": "Could not find routable point within a radius of 1000.0 meters"}}, 404)


def other_lift_timetable(kwargs):
    # The launch's own lift is closed; another lift reaches a top station 2 km from the launch.
    params = kwargs["params"]
    if params["to"] != OTHER_TOP[3]:
        return {"connections": []}
    up = ride("PB", "11", OTHER_VALLEY, OTHER_TOP, "09:30", "09:40")
    if params["from"] == OTHER_VALLEY[3]:
        return {"connections": [connection([up], "09:40")]}
    return {"connections": [connection([ride("B", "1", LUZERN, OTHER_VALLEY, "08:10", "08:30"), up], "09:40")]}


def test_closed_lift_by_car_drives_to_another_lifts_valley_station_and_hikes_from_its_top(fake_http):
    fake_http.answers = {
        "/connections": other_lift_timetable,
        "/locations": {"stations": [{"id": OTHER_TOP[3], "name": OTHER_TOP[0], "distance": 2100, "coordinate": {"x": OTHER_TOP[1], "y": OTHER_TOP[2]}}]},
        # The valley station lies on a road closed to cars: only the wider snap finds a route, ending 1.8 km short.
        "driving-car": lambda kwargs: NO_SNAP if kwargs["json"]["radiuses"][-1] == 1000 else ors_feature([[8.31, 47.05], [8.30, 46.96]], 14000, 1200),
        **HIKE,
    }
    result = run(tool()(travel="car", from_place="Luzern", date="2026-11-08", time="08:00", **LAUNCH))
    value = result.return_value
    # The car goes to the lift's valley station, never to its top station.
    assert value["bottom"]["name"] == "Kriens Talstation" and "Fräkmüntegg" in value["bottom"]["kind"]
    drive, lift, hike = value["steps"]
    assert (drive["by"], drive["to"], drive["ends_before_bottom_m"]) == ("car", "Kriens Talstation", 1801)
    assert [body["json"]["radiuses"] for body in calls_to(fake_http, "driving-car")] == [[1000, 1000], [1000, 5000]]
    assert (lift["by"], lift["departure"], lift["sections"][-1]["to"]) == ("lift", "09:30", "Fräkmüntegg")
    assert (hike["by"], hike["from"], hike["to"]) == ("hike", "Fräkmüntegg", "Pilatus Kulm")
    assert any("ends 1.8 km before Kriens Talstation" in note for note in value["notes"])
    assert any("as far as Fräkmüntegg" in note for note in value["notes"])
    assert [leg["mode"] for leg in result.metadata.value["legs"]][:3] == ["car", "gap", "cableway"]


def test_nothing_reachable_is_an_error_naming_the_closed_lift(fake_http):
    fake_http.answers = {
        "/connections": {"connections": []},
        "/locations": {"stations": [TOP, VALLEY_STOP]},
        "/stationboard": {"stationboard": []},
    }
    result = run(tool()(travel="public_transport", from_place="Samedan", date="2026-11-07", **MUOTTAS))
    assert "no connection" in result["error"] and "Muottas Muragl" in result["error"]


def test_lv95_round_trip():
    from para_oracle.routes import to_wgs84

    lat, lon = to_wgs84(*to_lv95(46.9793, 8.2552))
    assert abs(lat - 46.9793) < 1e-5 and abs(lon - 8.2552) < 1e-5


def test_trails_around_a_point_are_clipped_to_the_radius(fake_http):
    from para_oracle.tools.routes import TRAILS_EVENT

    # A 2.3 km east-west trail through the centre.
    page = {"results": [{"geometry": {"type": "LineString", "coordinates": [[8.24, 46.9793], [8.27, 46.9793]]}, "properties": {"hikingtype": None}}]}
    fake_http.answers = {"identify": page}
    show = route_tools(RoutePlanner(None))[1]
    result = run(show(latitude=46.9793, longitude=8.2552, name="Pilatus", radius_km=0.5))
    value = result.return_value
    # Clipped to the 1 km across the circle, not the trail's full 2.3 km.
    assert value["sections"] == 1 and 0.95 <= value["km"] <= 1.05
    assert result.metadata.name == TRAILS_EVENT
    coordinates = result.metadata.value["trails"]["features"][0]["geometry"]["coordinates"]
    assert all(abs(lon - 8.2552) < 0.0075 for lon, _ in coordinates)


def test_trails_radius_is_limited(fake_http):
    show = route_tools(RoutePlanner(None))[1]
    assert "radius_km" in run(show(latitude=46.98, longitude=8.25, name="X", radius_km=50))["error"]


def section(coordinates, alpine=False):
    return {"geometry": {"type": "LineString", "coordinates": coordinates}, "properties": {"hikingtype": "Alpinwanderweg" if alpine else None}}


# A small trail network from the valley station (8.2772, 46.9555) up to the launch (8.2552, 46.9793):
# a direct way via a junction, a long detour, and an alpine last bit.
JUNCTION = [8.266, 46.967]
NETWORK = {
    "results": [
        section([[8.2772, 46.9556], JUNCTION]),
        section([JUNCTION, [8.2553, 46.9792]], alpine=True),
        section([[8.2772, 46.9556], [8.30, 46.98], [8.2553, 46.9792]]),  # the detour
        section([[8.40, 47.10], [8.41, 47.11]]),  # elsewhere, not connected
    ]
}


def test_hike_follows_the_official_trails_without_a_key(fake_http):
    fake_http.answers = {"identify": NETWORK, "profile.json": HIKE["profile.json"]}
    result = run(tool(key=None)(travel="none", up="hike", from_place="Alpnachstad", **LAUNCH))
    hike = result.return_value["steps"][0]
    assert hike["routed_on"].startswith("swisstopo")
    # The direct way (~3.1 km), not the detour (~6 km).
    assert 2.8 <= hike["distance_km"] <= 3.4
    assert hike["trail_grades"][0]["grade"].startswith("alpine")
    assert calls_to(fake_http, "openrouteservice") == []
    foot = next(leg for leg in result.metadata.value["legs"] if leg["mode"] == "foot")
    assert any(abs(lon - JUNCTION[0]) < 1e-4 and abs(lat - JUNCTION[1]) < 1e-4 for lon, lat in foot["coordinates"])
    assert "swissTLM3D" in result.metadata.value["source"]


def test_hike_without_connected_trails_or_key_says_so(fake_http):
    fake_http.answers = {"identify": {"results": [section([[8.40, 47.10], [8.41, 47.11]])]}}
    result = run(tool(key=None)(travel="none", up="hike", from_place="Alpnachstad", **LAUNCH))
    step = result.return_value["steps"][0]
    assert "official hiking trail" in step["error"]


def test_place_names_must_really_match():
    from para_oracle.geocode import fold, matches

    assert fold("Hüttenberg") == fold("Huettenberg") == "huttenberg"
    assert matches("Hüttenberg", {"label": "Hüttenberg (SG) - Eschenbach (SG)", "detail": ""})
    assert not matches("Hüttenberg", {"label": "Péry-La Heutte (BE)", "detail": "pery-la heutte be"})
    assert matches("Zurich", {"label": "<b>Zürich (ZH)</b>", "detail": "zuerich zh"})
    # Whole words only: "Pilatus" is not the bus stop "Pilatusplatz".
    assert not matches("Pilatus", {"label": "Luzern, Pilatusplatz", "detail": ""})
    assert matches("Pilatus", {"label": "Pilatus Kulm", "detail": ""})


def test_of_several_places_the_one_nearest_the_launch(monkeypatch):
    from para_oracle import geocode

    def result(label, lat, lon):
        return {"attrs": {"label": label, "lat": lat, "lon": lon, "detail": label.lower()}}

    answers = {
        "gazetteer": [result("Hüttenberg (TG) - Eschenz", 47.64, 8.86), result("Hüttenberg (GL) - Glarus Süd", 46.94, 8.99)],
    }

    class Client(FakeClient):
        async def get(self, url, **kwargs):
            if "origins" not in kwargs["params"]:
                return FakeResponse({"stations": []})  # the timetable's station search
            return FakeResponse({"results": answers.get(kwargs["params"]["origins"], [])})

    monkeypatch.setattr(geocode.httpx2, "AsyncClient", Client)
    geocode._cache.clear()
    near = run(geocode.find_place("Hüttenberg", near=(46.96, 8.9867)))
    assert "GL" in near.label
    first = run(geocode.find_place("Hüttenberg"))
    assert "TG" in first.label


def test_several_municipalities_of_a_name_are_ambiguous(monkeypatch):
    from para_oracle import geocode

    def result(label, lat, lon):
        return {"attrs": {"label": f"<b>{label}</b>", "lat": lat, "lon": lon}}

    answers = {
        "Rapperswil": [result("Rapperswil (BE)", 47.07, 7.41), result("Rapperswil-Jona (SG)", 47.23, 8.86)],
        "Rapperswil-Jona": [result("Rapperswil-Jona (SG)", 47.23, 8.86)],
        "Bern": [result("Bern (BE)", 46.95, 7.45), result("Muri bei Bern (BE)", 46.93, 7.49)],
    }

    class Client(FakeClient):
        async def get(self, url, **kwargs):
            if kwargs["params"].get("origins") != "gg25":
                return FakeResponse({"results": [], "stations": []})
            return FakeResponse({"results": answers.get(kwargs["params"]["searchText"], [])})

    monkeypatch.setattr(geocode.httpx2, "AsyncClient", Client)
    geocode._cache.clear()
    with pytest.raises(geocode.AmbiguousPlace, match="Rapperswil-Jona"):
        run(geocode.find_place("Rapperswil"))
    assert run(geocode.find_place("Rapperswil-Jona")).label == "Rapperswil-Jona (SG)"
    assert run(geocode.find_place("Bern")).label == "Bern (BE)"


def test_route_endpoint_plans_like_the_tool(fake_http):
    from fastapi.testclient import TestClient

    from para_oracle.main import app

    fake_http.answers = {"transport.opendata.ch": timetable}
    client = TestClient(app, base_url="http://127.0.0.1")
    params = {"latitude": 46.9793, "longitude": 8.2552, "name": "Pilatus Kulm", "travel": "public_transport", "from_place": "Luzern", "date": "2026-11-08", "time": "08:00"}
    answer = client.get("/api/route-to-launch", params=params)
    assert answer.status_code == 200
    body = answer.json()
    assert [step["by"] for step in body["result"]["steps"]] == ["public_transport", "lift"]
    assert body["route"]["to"]["name"] == "Pilatus Kulm" and body["route"]["legs"]
    assert client.get("/api/route-to-launch", params={**params, "travel": "plane"}).status_code == 422
    fake_http.answers = {"transport.opendata.ch": {"connections": []}}
    missing = client.get("/api/route-to-launch", params={**params, "from_place": "Nowhere"})
    assert missing.status_code == 404 and "connection" in missing.json()["detail"]


def test_launches_carry_the_posters_access_text():
    from para_oracle.launch_sites import load_sites
    from para_oracle.settings import REPO_ROOT
    from para_oracle.tools.launch_sites import describe

    sites = {s.name: s for s in load_sites(REPO_ROOT / "output" / "sites.json")}
    assert "Bergstation" in describe(sites["1 Ruogig 1870m"])["access"]
