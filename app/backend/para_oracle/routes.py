"""The way to a launch, in three steps: to the bottom of the mountain, up, and the walk to the launch.

Launches sit on meadows and summits, not on roads, so a route straight to the launch fails or ends on
a farm track. The trip goes instead:
1. To the bottom: by car or bike (openrouteservice) or public transport (transport.opendata.ch). The
   bottom is the lift's valley station on the timetable's best connection to the launch, else that
   connection's last stop, or a place the pilot names (car park, trailhead).
2. Up: by lift (cable car, cog railway, funicular, chair lift, from the timetable, after the arrival
   at the bottom) or on foot (openrouteservice foot-hiking, with the climb from swisstopo's terrain).
3. The walk from the top station to the launch, as the timetable gives it.

Why not Google: the Google Maps Platform terms forbid using its services in an app with a
non-Google map, and our map is swisstopo's (checked 2026-11-07). openrouteservice routes on
OpenStreetMap and may be drawn on any map.

The hike's ascent, descent and walking time are computed here, not by the LLM: the climb from
swisstopo's profile service along the route (swissALTI3D), the time with DIN 33466 (4 km/h on the
flat, 300 m/h up, 500 m/h down; the larger of flat and vertical time plus half the smaller). The
trail grade (SAC scale) comes from OpenStreetMap tags via openrouteservice and is often missing.

Keys and limits: openrouteservice needs OPENROUTESERVICE_API_KEY (free plan: 2,000 routes a day,
40 a minute; checked 2026-11-07); transport.opendata.ch and swisstopo need none. Answers are cached
in memory: routes for a day, timetables for ten minutes.
"""

import json
import re
import time
from collections import OrderedDict
from dataclasses import dataclass
from datetime import date as Date
from datetime import datetime, timedelta
from typing import Any

import httpx2

from .geocode import distance_km
from .wind import SWISS, TIMEOUT, USER_AGENT

ORS_URL = "https://api.openrouteservice.org/v2/directions/{profile}/geojson"
TRANSPORT_URL = "https://transport.opendata.ch/v1/connections"
LOCATIONS_URL = "https://transport.opendata.ch/v1/locations"
STATIONBOARD_URL = "https://transport.opendata.ch/v1/stationboard"
TOP_STATION_M = 1500
"""A station this close to the launch counts as the lift's top station (team assumption, 2026-11-07)."""
FALLBACK_TRIES = 3
"""Stops near the launch tried, nearest first, when no connection reaches the launch itself."""
SNAP_M = 1000
"""How far a start or a bottom may lie off the openrouteservice network, in metres."""
FAR_SNAP_M = 5000
"""How far the ride may end before a bottom that lies off the car or bike network, in metres."""
PROFILE_URL = "https://api3.geo.admin.ch/rest/services/profile.json"

ORS_PROFILES = {
    "car": "driving-car",
    "bike": "cycling-regular",
    "road_bike": "cycling-road",
    "mountain_bike": "cycling-mountain",
    "e_bike": "cycling-electric",
    "hike": "foot-hiking",
}
ORS_DAILY_CALLS = 1_900
"""Below the free plan's 2,000 a day, so a burst of tests or a restart doesn't hit the hard limit."""
ROUTE_CACHE_SECONDS = 24 * 3600
TIMETABLE_CACHE_SECONDS = 600
CACHE_SIZE = 200

FLAT_KMH, UP_M_PER_H, DOWN_M_PER_H = 4.0, 300.0, 500.0
"""DIN 33466 walking-time rule (German and Austrian alpine clubs); a planning estimate, not a
measured time. Team assumption (2026-11-07) that it suits the pilots; no pilot has reviewed it."""

SAC_SCALE = {
    0: "unknown (no SAC grade in OpenStreetMap)",
    1: "T1 hiking",
    2: "T2 mountain hiking",
    3: "T3 demanding mountain hiking",
    4: "T4 alpine hiking",
    5: "T5 demanding alpine hiking",
    6: "T6 difficult alpine hiking",
}
"""openrouteservice's `traildifficulty` values for foot profiles (OSM sac_scale)."""

ORS_SOURCE = "© openrouteservice.org by HeiGIT, map data © OpenStreetMap contributors (ODbL)"
TRANSPORT_SOURCE = "Timetable data: opentransportdata.swiss, via transport.opendata.ch"
SWISSTOPO_SOURCE = "Terrain: © swisstopo (swissALTI3D)"

TRANSIT_CABLEWAYS = {"CC", "FUN", "GB", "PB", "SL", "ASC"}
"""transport.opendata.ch categories of mountain transport: cog railway, funicular, gondola, aerial
cableway, chair lift, lift."""


class RouteUnavailable(Exception):
    """A routing service can't answer now; the message says why, for the agent to pass on."""


class NoRoute(ValueError):
    """The service answered, but found no route."""


@dataclass(frozen=True)
class Point:
    name: str
    lat: float
    lon: float
    station: str | None = None
    """The timetable's station id, so the timetable starts there, not at a street address nearby."""

    def as_dict(self) -> dict[str, Any]:
        return {"name": self.name, "latitude": round(self.lat, 5), "longitude": round(self.lon, 5)}


def to_lv95(lat: float, lon: float) -> tuple[float, float]:
    """WGS84 to Swiss LV95 (E, N) with swisstopo's approximate formulas, about 1 m accurate."""
    phi = (lat * 3600 - 169028.66) / 10000
    lam = (lon * 3600 - 26782.5) / 10000
    east = 2600072.37 + 211455.93 * lam - 10938.51 * lam * phi - 0.36 * lam * phi**2 - 44.54 * lam**3
    north = (
        1200147.07
        + 308807.95 * phi
        + 3745.25 * lam**2
        + 76.63 * phi**2
        - 194.56 * lam**2 * phi
        + 119.79 * phi**3
    )
    return east, north


def to_wgs84(east: float, north: float) -> tuple[float, float]:
    """Swiss LV95 (E, N) to WGS84 (lat, lon) with swisstopo's approximate formulas, about 1 m accurate."""
    y = (east - 2600000) / 1e6
    x = (north - 1200000) / 1e6
    lon = 2.6779094 + 4.728982 * y + 0.791484 * y * x + 0.1306 * y * x**2 - 0.0436 * y**3
    lat = 16.9023892 + 3.238272 * x - 0.270978 * y**2 - 0.002528 * x**2 - 0.0447 * y**2 * x - 0.0140 * x**3
    return lat * 100 / 36, lon * 100 / 36


def climb(heights: list[float]) -> tuple[int, int]:
    """Metres up and down along a profile."""
    up = down = 0.0
    for a, b in zip(heights, heights[1:]):
        if b > a:
            up += b - a
        else:
            down += a - b
    return round(up), round(down)


def walking_minutes(distance_m: float, up_m: float, down_m: float) -> int:
    """DIN 33466: the larger of the flat and the vertical time, plus half the smaller."""
    flat = distance_m / 1000 / FLAT_KMH
    vertical = up_m / UP_M_PER_H + down_m / DOWN_M_PER_H
    return round(60 * (max(flat, vertical) + min(flat, vertical) / 2))


def thin(coordinates: list[list[float]], keep: int) -> list[list[float]]:
    """At most `keep` vertices, evenly picked, first and last kept."""
    if len(coordinates) <= keep:
        return coordinates
    step = (len(coordinates) - 1) / (keep - 1)
    return [coordinates[round(i * step)] for i in range(keep)]


def duration_text(minutes: float) -> str:
    minutes = round(minutes)
    return f"{minutes // 60} h {minutes % 60:02d} min" if minutes >= 60 else f"{minutes} min"


def parse_duration(text: str) -> int:
    """transport.opendata.ch's "00d02:14:00" in minutes."""
    days, clock = text.split("d")
    hours, minutes, _ = clock.split(":")
    return int(days) * 1440 + int(hours) * 60 + int(minutes)


def swiss_time(text: str | None) -> str | None:
    """"2026-11-08T08:10:00+0100" -> "08:10"."""
    if not text:
        return None
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S%z").astimezone(SWISS).strftime("%H:%M")


class _Cache:
    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self.items: OrderedDict[str, tuple[float, Any]] = OrderedDict()

    def get(self, key: str) -> Any:
        hit = self.items.get(key)
        if hit and time.monotonic() - hit[0] < self.seconds:
            self.items.move_to_end(key)
            return hit[1]
        return None

    def put(self, key: str, value: Any) -> None:
        self.items[key] = (time.monotonic(), value)
        self.items.move_to_end(key)
        while len(self.items) > CACHE_SIZE:
            self.items.popitem(last=False)


class RoutePlanner:
    def __init__(self, ors_key: str | None) -> None:
        self.ors_key = ors_key
        self.routes = _Cache(ROUTE_CACHE_SECONDS)
        self.timetables = _Cache(TIMETABLE_CACHE_SECONDS)
        self.ors_calls: list[float] = []

    # openrouteservice: car, bike, hike

    async def ors_route(
        self, mode: str, start: Point, end: Point, via: Point | None = None, end_snap: int = SNAP_M
    ) -> dict[str, Any]:
        """The route's GeoJSON feature, through `via` if given. Each point may lie up to SNAP_M off
        the network, the end up to `end_snap`."""
        if not self.ors_key:
            raise NoKey(
                "Car, bike and hiking routes need an openrouteservice key (OPENROUTESERVICE_API_KEY in "
                "app/backend/.env), and none is set."
            )
        points = [start, via, end] if via else [start, end]
        key = json.dumps([mode, *[(p.lat, p.lon) for p in points], end_snap])
        if cached := self.routes.get(key):
            return cached
        now = time.time()
        self.ors_calls = [t for t in self.ors_calls if now - t < 86400]
        if len(self.ors_calls) >= ORS_DAILY_CALLS:
            raise RouteUnavailable("Today's openrouteservice budget is spent. Try again tomorrow.")
        body: dict[str, Any] = {
            "coordinates": [[p.lon, p.lat] for p in points],
            "radiuses": [SNAP_M] * (len(points) - 1) + [end_snap],
            "instructions": False,
        }
        if mode == "hike":
            body["extra_info"] = ["traildifficulty"]
        self.ors_calls.append(now)
        try:
            async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
                response = await client.post(
                    ORS_URL.format(profile=ORS_PROFILES[mode]),
                    json=body,
                    headers={"Authorization": self.ors_key},
                )
        except httpx2.HTTPError as error:
            raise RouteUnavailable(f"openrouteservice didn't answer ({error}). Try again later.") from None
        if response.status_code in (400, 404):
            raise NoRoute(f"openrouteservice found no {mode} route: {_ors_message(response)}")
        if response.status_code in (401, 403):
            raise RouteUnavailable("openrouteservice refused the key (OPENROUTESERVICE_API_KEY).")
        if response.status_code == 429:
            raise RouteUnavailable("openrouteservice's rate limit is reached. Try again in a minute.")
        if response.status_code >= 400:
            raise RouteUnavailable(f"openrouteservice failed with HTTP {response.status_code}. Try again later.")
        feature = response.json()["features"][0]
        self.routes.put(key, feature)
        return feature

    async def ride(
        self, mode: str, start: Point, end: Point, via: Point | None = None
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """Car or bike from `start` to the bottom, through `via` if given: the step and its map legs."""
        try:
            feature = await self.ors_route(mode, start, end, via)
        except NoRoute:
            # The bottom may lie on a road closed to cars (St. Jakob in Isenthal): go as near as the network allows.
            feature = await self.ors_route(mode, start, end, via, end_snap=FAR_SNAP_M)
        summary = feature["properties"].get("summary", {})
        km = round(summary.get("distance", 0) / 1000, 1)
        minutes = round(summary.get("duration", 0) / 60)
        step = {
            "step": "to_the_bottom",
            "by": mode,
            "from": start.name,
            **({"via": via.name} if via else {}),
            "to": end.name,
            "distance_km": km,
            "duration": duration_text(minutes),
            "duration_minutes": minutes,
        }
        kind = "car" if mode == "car" else "bike"
        line = feature["geometry"]["coordinates"]
        legs = [_leg(kind, f"{km} km by {kind}, {duration_text(minutes)}", line)]
        lon, lat = line[-1][:2]
        gap_m = round(distance_km(lat, lon, end.lat, end.lon) * 1000)
        if gap_m > SNAP_M:
            step["ends_before_bottom_m"] = gap_m
            legs.append(_leg("gap", f"{gap_m} m on to {end.name}", [[lon, lat], [end.lon, end.lat]], True))
        return step, legs

    async def hike(self, start: Point, end: Point) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """On foot from the bottom to the launch, on swisstopo's official hiking trails; where they
        don't connect, openrouteservice's foot-hiking route if there is a key. The step and its legs."""
        # Imported here: trails.py imports this module.
        from .trails import NoTrailRoute, route_on_trails

        off_start = 0
        try:
            trail = await route_on_trails((start.lat, start.lon), (end.lat, end.lon))
            line, distance_m = trail["line"], trail["distance_m"]
            off_start = trail["off_trail_start_m"]
            alpine_km = round(trail["alpine_m"] / 1000, 1)
            grades = [
                {"grade": "alpine trail (blue-white)", "km": alpine_km},
                {
                    "grade": "hiking or mountain trail (yellow or red-white; swisstopo's data doesn't say which)",
                    "km": round(distance_m / 1000 - alpine_km, 1),
                },
            ]
            grades = [g for g in grades if g["km"] > 0]
            via = "swisstopo's official hiking trails (swissTLM3D), shortest way"
        except NoTrailRoute as error:
            if not self.ors_key:
                raise NoRoute(f"no hiking route: {error}, and without an openrouteservice key there is no other router") from None
            feature = await self.ors_route("hike", start, end)
            line = feature["geometry"]["coordinates"]
            distance_m = feature["properties"].get("summary", {}).get("distance", 0)
            grades = _grades(feature["properties"])
            via = f"openrouteservice foot-hiking on OpenStreetMap paths ({error})"
        heights = await self.profile(line, distance_m)
        up, down = climb(heights)
        minutes = walking_minutes(distance_m, up, down)
        step = {
            "step": "up",
            "by": "hike",
            "from": start.name,
            "to": end.name,
            "distance_km": round(distance_m / 1000, 1),
            "ascent_m": up,
            "descent_m": down,
            "lowest_m": round(min(heights)),
            "highest_m": round(max(heights)),
            "walking_time": duration_text(minutes),
            "walking_time_minutes": minutes,
            "walking_time_rule": "DIN 33466: 4 km/h on the flat, 300 m/h up, 500 m/h down; no breaks, a planning estimate",
            "trail_grades": grades,
            "routed_on": via,
        }
        label = f"Hike {step['distance_km']} km, +{up} m / -{down} m, about {step['walking_time']}"
        legs = []
        if off_start > 50:
            step["off_trail_at_start_m"] = off_start
            legs.append(_leg("gap", f"{off_start} m to the trail", [[start.lon, start.lat], line[0][:2]], True))
        legs.append(_leg("foot", label, line))
        lon, lat = line[-1][:2]
        gap_m = round(distance_km(lat, lon, end.lat, end.lon) * 1000)
        if gap_m > 100:
            step["off_path_to_launch_m"] = gap_m
            legs.append(_leg("gap", f"{gap_m} m off-path to the launch", [[lon, lat], [end.lon, end.lat]], True))
        return step, legs

    async def profile(self, line: list[list[float]], distance_m: float) -> list[float]:
        """Heights along the line from swisstopo, about every 20 m."""
        points = [list(to_lv95(lat, lon)) for lon, lat, *_ in thin(line, 400)]
        form = {
            "geom": json.dumps({"type": "LineString", "coordinates": points}),
            "sr": "2056",
            "nb_points": str(int(min(max(distance_m / 20, 50), 1000))),
        }
        try:
            async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
                response = await client.post(PROFILE_URL, data=form)
                response.raise_for_status()
                rows = response.json()
            heights = [row["alts"]["COMB"] for row in rows if row.get("alts", {}).get("COMB") is not None]
        except (httpx2.HTTPError, ValueError, KeyError, TypeError) as error:
            raise RouteUnavailable(f"swisstopo's height profile didn't answer ({error}). Try again later.") from None
        if not heights:
            raise RouteUnavailable("swisstopo's height profile has no heights for this route (outside Switzerland?).")
        return heights

    # transport.opendata.ch: public transport, lifts included

    async def connections(
        self, origin: str, to: str, when: datetime, arrive_by: bool, via: str | None = None
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {
            "from": origin,
            "to": to,
            "date": when.date().isoformat(),
            "time": when.strftime("%H:%M"),
            "limit": 3,
        }
        if arrive_by:
            params["isArrivalTime"] = 1
        if via:
            params["via[]"] = via
        key = json.dumps(params, sort_keys=True)
        data = self.timetables.get(key)
        if data is None:
            try:
                async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
                    response = await client.get(TRANSPORT_URL, params=params)
                    response.raise_for_status()
                    data = response.json()
            except (httpx2.HTTPError, ValueError) as error:
                raise RouteUnavailable(f"transport.opendata.ch didn't answer ({error}). Try again later.") from None
            self.timetables.put(key, data)
        connections = data.get("connections") or []
        if not connections:
            through = f" via {via!r}" if via else ""
            raise NoRoute(f"the Swiss timetable has no connection from {origin!r}{through} to {to!r} around {params['time']}")
        if arrive_by:
            # The latest that arrives in time first, so the pilot doesn't wait at the launch for hours.
            connections = sorted(connections, key=lambda c: -((c.get("to") or {}).get("arrivalTimestamp") or 0))
        return connections

    async def _get(self, url: str, params: dict[str, Any]) -> Any:
        key = json.dumps([url, params], sort_keys=True)
        data = self.timetables.get(key)
        if data is None:
            try:
                async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
                    response = await client.get(url, params=params)
                    response.raise_for_status()
                    data = response.json()
            except (httpx2.HTTPError, ValueError) as error:
                raise RouteUnavailable(f"transport.opendata.ch didn't answer ({error}). Try again later.") from None
            self.timetables.put(key, data)
        return data

    async def runs_on(self, station_id: str, day: Date) -> bool:
        """Whether the timetable has any departure from the station on the day."""
        data = await self._get(STATIONBOARD_URL, {"id": station_id, "datetime": f"{day.isoformat()} 04:00", "limit": 5})
        return any(
            ((row.get("stop") or {}).get("departure") or "").startswith(day.isoformat())
            for row in data.get("stationboard") or []
        )

    async def nearest_reachable(
        self, origin: str, launch: Point, when: datetime, via: str | None = None
    ) -> tuple[Point, dict[str, Any], list[str]]:
        """The nearest stop to the launch with a connection from `origin` that day, that
        connection, and notes on the stations by the launch (lift top stations) that have no
        service that day."""
        data = await self._get(LOCATIONS_URL, {"x": f"{launch.lat:.5f}", "y": f"{launch.lon:.5f}", "type": "station"})
        stations = sorted(
            (s for s in data.get("stations") or [] if s.get("id") and (s.get("coordinate") or {}).get("x") is not None),
            key=lambda s: s.get("distance") or 0,
        )
        idle = []
        candidates = []
        for station in stations:
            if (station.get("distance") or 0) <= TOP_STATION_M and not await self.runs_on(station["id"], when.date()):
                idle.append(station["name"])
                continue
            candidates.append(station)
        notes = []
        if idle:
            notes.append(
                f"The timetable has no departures from {', '.join(idle)} on {when.date().isoformat()}: "
                "the lifts there probably don't run that day (revision closure or out of season). "
                "Check with the operator."
            )
        for station in candidates[:FALLBACK_TRIES]:
            coordinate = station["coordinate"]
            point = Point(station["name"], coordinate["x"], coordinate["y"], station["id"])
            try:
                connection = (await self.connections(origin, station["id"], when, False, via))[0]
            except NoRoute:
                continue
            return point, connection, notes
        closed = " ".join(notes)
        raise NoRoute(
            f"the Swiss timetable has no connection from {origin!r} to the launch or the stops near it "
            f"on {when.date().isoformat()} around {when:%H:%M}. {closed}".strip()
        )

    # The trip

    async def trip(
        self,
        travel: str | None,
        up: str,
        start: Point | None,
        origin: str,
        launch: Point,
        bottom: Point | None,
        when: datetime,
        arrive_by: bool,
        via: Point | None = None,
        via_text: str | None = None,
    ) -> dict[str, Any]:
        """`travel`: how to the bottom (an ORS mode or "public_transport"; None: the pilot starts at
        the bottom, `origin`). `up`: "lift", "hike" or "auto" (the lift if there is one, else on
        foot). `start` is `origin` as a point, needed for car and bike. `bottom`: named by the pilot,
        or None to take it from the timetable. `via`: a waypoint on the way to the bottom, as a
        point for car and bike and as the pilot's words (`via_text`) for the timetable."""
        if (via is not None or via_text) and travel is None:
            raise ValueError("a via place needs a way to the bottom (car, bike or public transport)")
        # By car or bike the timetable only finds the bottom; the via is for the road route.
        transit_via = via_text if travel == "public_transport" else None
        steps: list[dict[str, Any]] = []
        legs: list[dict[str, Any]] = []
        notes: list[str] = []
        sources = set()
        launch_to = f"{launch.lat:.5f},{launch.lon:.5f}"

        # Where the bottom is, and the best public transport connection all the way up.
        through = None
        top = None  # where the lift ends when no connection reaches the launch; the rest is on foot
        if travel is None:
            bottom = start
            bottom_kind = "where the pilot starts"
        elif bottom is not None:
            bottom_kind = "named by the pilot"
        else:
            sources.add(TRANSPORT_SOURCE)
            try:
                through = (await self.connections(origin, launch_to, when, arrive_by, transit_via))[0]
            except NoRoute:
                # Often a lift that doesn't run that day (revision, season): go as near as the
                # timetable reaches, and the rest on foot.
                reached, partial, closed = await self.nearest_reachable(origin, launch, when, transit_via)
                notes += closed
                if split_at_lift(partial["sections"])[2]:
                    # The stop is another lift's top station (Gitschenen for Schwalmis). The bottom
                    # is that lift's valley station, which a car can reach; the top station is not.
                    through, top = partial, reached
                    if up != "hike":
                        notes.append(
                            f"No connection reaches the launch that day; the lift goes as far as "
                            f"{reached.name}, and the rest is on foot."
                        )
                else:
                    bottom = reached
                    bottom_kind = "nearest stop the timetable reaches that day"
                    if up != "hike":
                        notes.append(
                            "No connection reaches the launch that day, so the way up is planned on foot. "
                            "If the pilot wants the lift, check when it runs again."
                        )
                        up = "hike"
            if through is not None:
                approach, rest, has_lift = split_at_lift(through["sections"])
                bottom = _bottom(approach, rest, has_lift) or start
                if bottom is None:
                    raise NoRoute("the timetable's connection to the launch starts on foot; name the start of the hike")
                bottom_kind = "lift valley station" if has_lift else "last public transport stop before the launch"
                if top is not None:
                    bottom_kind += f" (the lift goes to {top.name}, not to the launch)"
        if up == "auto":
            up = "lift" if through is None or split_at_lift(through["sections"])[2] else "hike"

        # Up and the walk to the launch first: with `arrive_by`, the time runs backwards from the launch.
        up_step: dict[str, Any] | None = None
        up_legs: list[dict[str, Any]] = []
        rest: list[dict[str, Any]] = []
        has_lift = False
        # Where the lift goes, and when it must arrive there with `arrive_by`.
        lift_to, lift_by = launch_to, when
        top_step: dict[str, Any] | None = None
        top_legs: list[dict[str, Any]] = []
        if top is not None and up == "lift":
            lift_to = _place(top)
            try:
                top_step, top_legs = await self.hike(top, launch)
                sources.add(SWISSTOPO_SOURCE)
                sources.add("Hiking trails: swissTLM3D © swisstopo" if top_step["routed_on"].startswith("swisstopo") else ORS_SOURCE)
                lift_by = when - timedelta(minutes=top_step["walking_time_minutes"])
            except (NoKey, NoRoute) as error:
                top_step = {"step": "up", "by": "hike", "from": top.name, "to": launch.name, "error": str(error)}
                notes.append(f"No hiking route from {top.name}: {error}")
        if up == "hike":
            try:
                up_step, up_legs = await self.hike(bottom, launch)
                sources.add(SWISSTOPO_SOURCE)
                if up_step["routed_on"].startswith("swisstopo"):
                    sources.add("Hiking trails: swissTLM3D © swisstopo")
                else:
                    sources.add(ORS_SOURCE)
            except (NoKey, NoRoute) as error:
                up_step = {"step": "up", "by": "hike", "from": bottom.name, "to": launch.name, "error": str(error)}
                notes.append(f"No hiking route: {error}")
        elif through is not None and travel == "public_transport":
            _, rest, has_lift = split_at_lift(through["sections"])
        elif arrive_by:
            rest = (await self.connections(_place(bottom), lift_to, lift_by, True))[0]["sections"]
            sources.add(TRANSPORT_SOURCE)
            has_lift = any(_is_lift(s) for s in rest)

        # The time to be at the bottom by (arrive_by), or the time to leave the start.
        deadline = None
        if arrive_by and up == "hike":
            deadline = when - timedelta(minutes=(up_step or {}).get("walking_time_minutes", 0))
        elif arrive_by and rest:
            deadline = _departure(rest)

        # 1. To the bottom.
        at_bottom = when
        if travel == "public_transport":
            if through is not None and up == "lift":
                approach = split_at_lift(through["sections"])[0]
            else:
                target = deadline or when
                approach = (await self.connections(origin, _place(bottom), target, deadline is not None, transit_via))[0]["sections"]
                sources.add(TRANSPORT_SOURCE)
            if approach:
                steps.append({"step": "to_the_bottom", "by": "public_transport", **_sections_summary(approach)})
                legs += _transit_legs(approach)
                at_bottom = _arrival(approach) or when
        elif travel is not None:
            if start is None:
                raise ValueError("car and bike need the start as a place or coordinates")
            try:
                step, ride_legs = await self.ride(travel, start, bottom, via)
                sources.add(ORS_SOURCE)
                ride = timedelta(minutes=step["duration_minutes"])
                if deadline is not None:
                    step["leave_by"] = (deadline - ride).strftime("%H:%M")
                    step["at_the_bottom_by"] = deadline.strftime("%H:%M")
                else:
                    at_bottom = when + ride
                    step["leave_at"] = when.strftime("%H:%M")
                    step["at_the_bottom"] = at_bottom.strftime("%H:%M")
                steps.append(step)
                legs += ride_legs
                if gap := step.get("ends_before_bottom_m"):
                    notes.append(
                        f"The {travel.replace('_', ' ')} route ends {gap / 1000:.1f} km before {bottom.name}: "
                        "on OpenStreetMap the road on is closed to it or missing, and the times don't include "
                        "that last bit. Check the access and parking."
                    )
            except (NoKey, NoRoute) as error:
                # Without the ride the way up is still worth showing.
                steps.append({"step": "to_the_bottom", "by": travel, "from": start.name, "to": bottom.name, "error": str(error)})
                notes.append(f"No {travel} route: {error} The lift times below assume you are at the bottom at the asked time.")

        # 2. Up, and 3. the walk to the launch.
        if up == "lift":
            if not rest:
                rest = (await self.connections(_place(bottom), lift_to, at_bottom, False))[0]["sections"]
                sources.add(TRANSPORT_SOURCE)
                has_lift = any(_is_lift(s) for s in rest)
            if not has_lift:
                notes.append("The timetable has no lift from this bottom to the launch; the step up is the connection it found.")
            steps.append({"step": "up", "by": "lift" if has_lift else "public_transport", **_sections_summary(rest)})
            legs += _transit_legs(rest)
            if has_lift:
                notes.append(
                    "The timetable doesn't say whether the lift runs that day (revision closures in spring "
                    "and autumn, wind stops, last ride down). Check with the operator."
                )
            if top_step is not None:
                steps.append(top_step)
                legs += top_legs
        elif up_step is not None:
            steps.append(up_step)
            legs += up_legs

        for step in steps:
            for row in step.get("sections", []):
                for end in ("from", "to"):
                    if row.get(end) and COORDINATES.match(row[end]):
                        row[end] = launch.name if row is step["sections"][-1] and end == "to" else "the point given"
        if any(leg["schematic"] for leg in legs):
            notes.append("Public transport lines on the map are straight between stops, not the track.")
        return {
            "result": {
                "launch": launch.as_dict(),
                "bottom": {**bottom.as_dict(), "kind": bottom_kind},
                "steps": steps,
                "notes": notes,
            },
            "legs": legs,
            "start": start or bottom,
            "summary": _summary(steps, bottom),
            "source": "; ".join(sorted(sources)),
        }


class NoKey(RouteUnavailable):
    pass


COORDINATES = re.compile(r"^-?\d+(\.\d+)?, ?-?\d+(\.\d+)?$")


def _is_lift(section: dict[str, Any]) -> bool:
    return (section.get("journey") or {}).get("category") in TRANSIT_CABLEWAYS


def split_at_lift(sections: list[dict[str, Any]]) -> tuple[list[dict], list[dict], bool]:
    """(to the bottom, the rest, whether there is a lift). The bottom is the first lift's valley
    station; without a lift, the last stop a vehicle reaches, and the rest is the walk from it."""
    first = next((i for i, s in enumerate(sections) if _is_lift(s)), None)
    if first is not None:
        return sections[:first], sections[first:], True
    rides = [i for i, s in enumerate(sections) if s.get("journey")]
    if not rides:
        return [], sections, False
    return sections[: rides[-1] + 1], sections[rides[-1] + 1 :], False


def _bottom(approach: list[dict], rest: list[dict], has_lift: bool) -> Point | None:
    stop = (rest[0].get("departure") if has_lift and rest else approach[-1].get("arrival") if approach else None) or {}
    station = stop.get("station") or {}
    coordinate = station.get("coordinate") or {}
    if coordinate.get("x") is None or coordinate.get("y") is None:
        return None
    return Point(station.get("name") or "Bottom", coordinate["x"], coordinate["y"], station.get("id"))


def _place(point: Point) -> str:
    return point.station or f"{point.lat:.5f},{point.lon:.5f}"


def _arrival(sections: list[dict]) -> datetime | None:
    text = (sections[-1].get("arrival") or {}).get("arrival") if sections else None
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S%z").astimezone(SWISS) if text else None


def _departure(sections: list[dict]) -> datetime | None:
    for section in sections:
        text = (section.get("departure") or {}).get("departure")
        if text:
            return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S%z").astimezone(SWISS)
    return None


def _sections_summary(sections: list[dict]) -> dict[str, Any]:
    rows = _sections(sections)
    departure = next((r["departure"] for r in rows if r.get("departure")), None)
    arrival = next((r["arrival"] for r in reversed(rows) if r.get("arrival")), None)
    return {"departure": departure, "arrival": arrival, "sections": rows}


def _summary(steps: list[dict[str, Any]], bottom: Point) -> str:
    parts = []
    for step in steps:
        if step.get("error"):
            continue
        if step["by"] in ORS_PROFILES:
            what = "hike" if step["by"] == "hike" else step["by"].replace("_", " ")
            parts.append(f"{what} {step.get('duration') or step.get('walking_time')}")
        else:
            parts.append(f"{step['by'].replace('_', ' ')} {step.get('departure')}–{step.get('arrival')}")
    return f"Via {bottom.name}: " + ", then ".join(parts) if parts else f"Via {bottom.name}"


def _ors_message(response: Any) -> str:
    try:
        error = response.json().get("error")
        return error.get("message") if isinstance(error, dict) else str(error)
    except ValueError:
        return f"HTTP {response.status_code}"


def _grades(props: dict[str, Any]) -> list[dict[str, Any]]:
    """The length of the route per SAC grade, hardest first."""
    rows = (props.get("extras") or {}).get("traildifficulty", {}).get("summary") or []
    return [
        {"grade": SAC_SCALE.get(int(row["value"]), str(row["value"])), "km": round(row["distance"] / 1000, 1)}
        for row in sorted(rows, key=lambda r: -r["value"])
        if row.get("distance")
    ]


def _leg(mode: str, label: str, line: list[list[float]], schematic: bool = False) -> dict[str, Any]:
    return {
        "mode": mode,
        "label": label,
        "coordinates": [[round(p[0], 5), round(p[1], 5)] for p in thin(line, 2000)],
        "schematic": schematic,
    }


def _station(stop: dict[str, Any]) -> list[float] | None:
    coordinate = (stop.get("station") or {}).get("coordinate") or {}
    lat, lon = coordinate.get("x"), coordinate.get("y")
    return None if lat is None or lon is None else [lon, lat]


def _sections(sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for s in sections:
        dep, arr = s.get("departure") or {}, s.get("arrival") or {}
        journey = s.get("journey")
        row: dict[str, Any] = {
            "from": (dep.get("station") or {}).get("name"),
            "departure": swiss_time(dep.get("departure")),
            "to": (arr.get("station") or {}).get("name"),
            "arrival": swiss_time(arr.get("arrival")),
        }
        if journey:
            row["line"] = " ".join(filter(None, [journey.get("category"), journey.get("number")]))
            row["operator"] = journey.get("operator")
            row["towards"] = journey.get("to")
            if dep.get("platform"):
                row["platform"] = dep["platform"]
            if _is_lift(s):
                row["lift"] = True
        else:
            row["walk_minutes"] = round(((s.get("walk") or {}).get("duration") or 0) / 60)
        rows.append(row)
    return rows


def _transit_legs(sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
    legs = []
    for s in sections:
        journey = s.get("journey")
        ends = [p for p in (_station(s.get("departure") or {}), _station(s.get("arrival") or {})) if p]
        if journey:
            stops = [p for p in (_station(stop) for stop in journey.get("passList") or []) if p]
            stops = stops if len(stops) >= 2 else ends
            mode = "cableway" if _is_lift(s) else "transit"
            label = " ".join(filter(None, [journey.get("category"), journey.get("number")]))
            label += f" {(s['departure'].get('station') or {}).get('name')} → {(s['arrival'].get('station') or {}).get('name')}"
        else:
            stops = ends
            mode = "walk"
            label = f"Walk {round(((s.get('walk') or {}).get('duration') or 0) / 60)} min"
        if len(stops) >= 2:
            legs.append(_leg(mode, label, stops, schematic=True))
    return legs
