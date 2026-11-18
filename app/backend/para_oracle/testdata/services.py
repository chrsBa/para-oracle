"""Made-up answers in the formats of the services the backend calls, built from world.py.

`answer(request)` takes an outgoing httpx2 request and returns the response the real service
would send, or None for a host we don't fake (the LLM provider, say). The formats follow what
the backend's own parsers read (wind.py, rain.py, geocode.py, routes.py, trails.py and the
tools); nothing else of the real services is imitated.

`http_get(url)` and `dabs_for(day)` stand in for the root airspace_briefing.py script's own
urllib calls: the terrain height and wildlife zones, and the day's DABS.
"""

import json
import logging
import math
import re
import urllib.error
import zlib
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs

import httpx2

from ..geocode import carries, fold
from ..routes import to_lv95, to_wgs84
from ..wind import MASK, SWISS, UNITS_PER_DEGREE
from . import world
from .world import Place, km, terrain_m

log = logging.getLogger(__name__)

FAKED_HOSTS = frozenset(
    {
        "api.open-meteo.com",
        "data.geo.admin.ch",
        "api3.geo.admin.ch",
        "transport.opendata.ch",
        "api.openrouteservice.org",
        "airspace.shv-fsvl.ch",
        "www.skybriefing.com",
    }
)


def _json(request: httpx2.Request, value: Any, status: int = 200) -> httpx2.Response:
    return httpx2.Response(status, json=value, request=request)


def _form(request: httpx2.Request) -> dict[str, str]:
    """Query and form fields together (Open-Meteo takes both), the last value of each."""
    fields = {k: v for k, v in request.url.params.multi_items()}
    content_type = request.headers.get("content-type", "")
    if request.content and "application/x-www-form-urlencoded" in content_type:
        for key, values in parse_qs(request.content.decode(), keep_blank_values=True).items():
            fields[key] = values[-1]
    return fields


def answer(request: httpx2.Request) -> httpx2.Response | None:
    host, path = request.url.host, request.url.path
    if host not in FAKED_HOSTS:
        return None
    try:
        if host == "api.open-meteo.com":
            if path == "/v1/forecast":
                return _json(request, forecast(_form(request)))
            if path.endswith("/static/meta.json"):
                return _json(request, run_meta())
        if host == "data.geo.admin.ch":
            if "/items/" in path:
                return _json(request, stac_item(path.rsplit("/", 1)[1]))
            if path.endswith("_meta_point.csv"):
                return httpx2.Response(200, content=rain_points_csv().encode("latin-1"), request=request)
            if match := re.search(r"vnut12\.lssw\.(\d{12})\.(\w+)\.csv$", path):
                text = rain_series_csv(match.group(1), match.group(2))
                return httpx2.Response(200, content=text.encode("latin-1"), request=request)
        if host == "api3.geo.admin.ch":
            if path.endswith("/SearchServer"):
                return _json(request, search(_form(request)))
            if path.endswith("/MapServer/identify"):
                return _json(request, identify(_form(request)))
            if path.endswith("/profile.json"):
                return _json(request, profile(_form(request)))
            if path.endswith("/height"):
                return _json(request, height(_form(request)))
        if host == "transport.opendata.ch":
            params = {k: v for k, v in request.url.params.multi_items()}
            if path == "/v1/locations":
                return _json(request, locations(params))
            if path == "/v1/connections":
                return _json(request, connections(params))
            if path == "/v1/stationboard":
                return _json(request, stationboard(params))
        if host == "api.openrouteservice.org" and path.startswith("/v2/directions/"):
            profile_name = path.split("/")[3]
            return _json(request, directions(profile_name, json.loads(request.content or b"{}")))
    except (ValueError, KeyError, IndexError) as error:
        log.warning("Test data: can't answer %s %s: %s", request.method, request.url, error)
        return _json(request, {"error": f"bad request: {error}"}, 400)
    log.warning("Test data: no answer for %s %s", request.method, request.url)
    return _json(request, {"error": "not found"}, 404)


# --- Open-Meteo --------------------------------------------------------------------------------

RUN_SECONDS = 3 * 3600
HORIZON_H = {"meteoswiss_icon_ch1": 33, "dwd_icon_d2": 48, "meteofrance_arome_france_hd": 48, "meteoswiss_icon_ch2": 120}
"""How far ahead a model reaches (as the real ones roughly do); later hours are null."""
MODEL_OFFSET = {
    "meteoswiss_icon_ch1": (1.0, 0),
    "meteoswiss_icon_ch2": (1.08, 6),
    "dwd_icon_d2": (0.92, -8),
    "meteofrance_arome_france_hd": (1.15, 12),
    "ecmwf_ifs025": (0.8, -15),
}
"""Speed factor and direction offset per model, so a model comparison sees some spread."""


def run_meta(now: float | None = None) -> dict[str, int]:
    now = datetime.now(UTC).timestamp() if now is None else now
    run = int(now // RUN_SECONDS * RUN_SECONDS - RUN_SECONDS)
    return {
        "last_run_initialisation_time": run,
        "last_run_availability_time": run + 5400,
        "last_run_modification_time": run + 5400,
        "temporal_resolution_seconds": 3600,
        "update_interval_seconds": RUN_SECONDS,
    }


def _floats(text: str) -> list[float]:
    return [float(v) for v in text.split(",") if v.strip()]


def forecast(form: dict[str, str]) -> Any:
    lats, lons = _floats(form["latitude"]), _floats(form["longitude"])
    if len(lats) != len(lons):
        raise ValueError("latitude and longitude differ in length")
    variables = [v for v in form.get("hourly", "").split(",") if v]
    models = [m for m in form.get("models", "").split(",") if m] or ["best_match"]
    if "start_date" in form:
        first, last = date.fromisoformat(form["start_date"]), date.fromisoformat(form.get("end_date", form["start_date"]))
    else:
        first = datetime.now(UTC).date()
        last = first + timedelta(days=int(form.get("forecast_days", 7)) - 1)
    times = world.utc_hours(first, last)
    now = datetime.now(UTC).timestamp()
    out = []
    for lat, lon in zip(lats, lons, strict=True):
        elevation = terrain_m(lat, lon)
        hourly: dict[str, list] = {"time": times}
        units: dict[str, str] = {"time": "unixtime"}
        for model in models:
            factor, turn = MODEL_OFFSET.get(model, (1.0, 0))
            horizon = HORIZON_H.get(model)
            suffix = f"_{model}" if len(models) > 1 else ""
            for name in variables:
                values = []
                for unix in times:
                    if horizon is not None and unix > now + horizon * 3600:
                        values.append(None)
                    else:
                        values.append(_value(name, lat, lon, elevation, unix, factor, turn))
                hourly[name + suffix] = values
                units[name + suffix] = _unit(name)
        out.append(
            {
                "latitude": round(lat, 4),
                "longitude": round(lon, 4),
                "generationtime_ms": 0.4,
                "utc_offset_seconds": 0,
                "timezone": "GMT",
                "timezone_abbreviation": "GMT",
                "elevation": elevation,
                "hourly_units": units,
                "hourly": hourly,
            }
        )
    return out[0] if len(out) == 1 else out


WIND_AT = re.compile(r"^wind_(speed|direction|gusts)_(\d+)m$")
ON_LEVEL = re.compile(r"^(wind_speed|wind_direction|geopotential_height|temperature|relative_humidity)_(\d+)hPa$")


def _unit(name: str) -> str:
    if name.startswith(("wind_speed", "wind_gusts")):
        return "km/h"
    if name.startswith("wind_direction"):
        return "°"
    if name.startswith("cloud_cover") or name.startswith(("relative_humidity", "precipitation_probability")):
        return "%"
    if name in ("pressure_msl", "surface_pressure"):
        return "hPa"
    if name.startswith("temperature"):
        return "°C"
    return "m" if "height" in name or name == "cloud_base" else ""


def _value(name: str, lat: float, lon: float, elevation: float, unix: int, factor: float, turn: float) -> float | None:
    if match := WIND_AT.match(name):
        quantity, height = match.group(1), float(match.group(2))
        speed, direction, gust = world.wind(lat, lon, elevation, unix, height)
        if quantity == "direction":
            return round((direction + turn) % 360)
        return round((speed if quantity == "speed" else gust) * factor, 1)
    if match := ON_LEVEL.match(name):
        quantity, hpa = match.group(1), int(match.group(2))
        if quantity == "geopotential_height":
            return world.level_height(lat, unix, hpa)
        if quantity == "temperature":
            return world.temperature(world.level_height(lat, unix, hpa), unix)
        if quantity == "relative_humidity":
            return 60.0
        speed, direction = world.level_wind(lat, lon, unix, hpa)
        return round(speed * factor, 1) if quantity == "wind_speed" else round((direction + turn) % 360)
    if name.startswith("cloud_") or name == "cloud_base":
        low, mid, high, base = world.clouds(lat, lon, elevation, unix)
        return {
            "cloud_cover_low": low,
            "cloud_cover_mid": mid,
            "cloud_cover_high": high,
            "cloud_cover": max(low, mid, high),
            "cloud_base": base,
        }.get(name, 0.0)
    if name == "pressure_msl":
        return world.pressure_msl(lat, unix)
    if name == "surface_pressure":
        return round(world.pressure_msl(lat, unix) * math.exp(-elevation / 8434), 1)
    if name == "temperature_2m":
        return world.temperature(elevation, unix)
    if name in ("precipitation", "rain", "showers"):
        return world.rain(lat, lon, elevation, unix)[0]
    if name == "precipitation_probability":
        return world.rain(lat, lon, elevation, unix)[1]
    if name == "freezing_level_height":
        return round(elevation + max(0.0, world.temperature(elevation, unix)) / 0.0065)
    log.warning("Test data: no model for the Open-Meteo variable %s; sending zeros", name)
    return 0.0


# --- MeteoSwiss local forecasts (rain.py) ------------------------------------------------------

RAIN_COLLECTION = "ch.meteoschweiz.ogd-local-forecasting"
RAIN_HOURS = 7 * 24
RAIN_PARAMETERS = ("rre150h0", "rp0003i0", "jww003i0")


@dataclass(frozen=True)
class RainPoint:
    id: int
    name: str
    lat: float
    lon: float
    height: float


_rain_points: list[RainPoint] | None = None


def rain_points() -> list[RainPoint]:
    """One forecast point per 0.1° cell within 10 km of Switzerland, named after the nearest place."""
    global _rain_points
    if _rain_points is None:
        points = []
        for i, (lat_u, lon_u) in enumerate(sorted(MASK), start=1):
            lat, lon = lat_u / UNITS_PER_DEGREE, lon_u / UNITS_PER_DEGREE
            place, _ = world.nearest(lat, lon, "town")
            landing, distance = world.nearest(lat, lon, "landing")
            name = landing.name if distance < km(lat, lon, place.lat, place.lon) else place.name
            name = name.replace(";", ",").strip()  # the file is ;-separated
            points.append(RainPoint(i, name, round(lat, 4), round(lon, 4), terrain_m(lat, lon)))
        _rain_points = points
    return _rain_points


def _run_of(now: datetime) -> datetime:
    """The newest hourly run, published about an hour after its time."""
    return now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)


def stac_item(item_id: str) -> dict[str, Any]:
    """A day's STAC item (`YYYYMMDD-ch`) with the newest run's three files when the day is today."""
    day = datetime.strptime(item_id.split("-")[0], "%Y%m%d").date()
    run = _run_of(datetime.now(UTC))
    if run.date() != day:
        return {"id": item_id, "assets": {}}
    stamp = run.strftime("%Y%m%d%H%M")
    base = f"https://data.geo.admin.ch/{RAIN_COLLECTION}/{item_id}"
    assets = {
        f"vnut12.lssw.{stamp}.{p}.csv": {"href": f"{base}/vnut12.lssw.{stamp}.{p}.csv", "type": "text/csv"}
        for p in RAIN_PARAMETERS
    }
    return {"id": item_id, "type": "Feature", "assets": assets}


def rain_points_csv() -> str:
    lines = ["point_id;point_type_id;station_abbr;postal_code;point_name;point_height_masl;point_coordinates_lv95_east;"
             "point_coordinates_lv95_north;point_coordinates_wgs84_lat;point_coordinates_wgs84_lon"]
    for p in rain_points():
        east, north = to_lv95(p.lat, p.lon)
        lines.append(f"{p.id};2;;;{p.name};{p.height:.0f};{east:.0f};{north:.0f};{p.lat};{p.lon}")
    return "\n".join(lines) + "\n"


def rain_series_csv(stamp: str, parameter: str) -> str:
    if parameter not in RAIN_PARAMETERS:
        raise ValueError(f"unknown parameter {parameter}")
    run = datetime.strptime(stamp, "%Y%m%d%H%M").replace(tzinfo=UTC)
    column = RAIN_PARAMETERS.index(parameter)
    hours = [int((run + timedelta(hours=h)).timestamp()) for h in range(1, RAIN_HOURS + 1)]
    stamps = [datetime.fromtimestamp(u, UTC).strftime("%Y%m%d%H%M") for u in hours]
    lines = [f"point_id;point_type_id;Date;{parameter}"]
    for p in rain_points():
        for unix, text in zip(hours, stamps, strict=True):
            value = world.rain(p.lat, p.lon, p.height, unix)[column]
            lines.append(f"{p.id};2;{text};{value:g}")
    return "\n".join(lines) + "\n"


# --- swisstopo: place search, trails, heights --------------------------------------------------

def search(form: dict[str, str]) -> dict[str, Any]:
    """Municipalities (towns) and Swiss Names (launches, landings) that carry the name."""
    name, origin = form.get("searchText", ""), form.get("origins", "")
    kinds = {"gg25": ("town",), "gazetteer": ("launch", "landing")}.get(origin, ())
    results = []
    seen = set()
    for place in world.places():
        if place.kind not in kinds or not carries(name, place.name) or place.name in seen:
            continue
        seen.add(place.name)
        label = f"<b>{place.name}</b> ({place.canton})" if place.canton else f"<b>{place.name}</b>"
        results.append({"attrs": {"label": label, "detail": place.name.lower(), "lat": place.lat, "lon": place.lon, "origin": origin}})
        if len(results) >= int(form.get("limit", 10)):
            break
    return {"results": results}


TRAIL_LAT, TRAIL_LON = 0.005, 0.007
"""The made-up trail network's mesh, ~550 m by ~530 m."""
ALPINE_M = 2300
TRAILS_LAYER = "ch.swisstopo.swisstlm3d-wanderwege"


def _trail(lat1: float, lon1: float, lat2: float, lon2: float) -> dict[str, Any]:
    """One section between two mesh nodes, with a bend so it doesn't look ruled."""
    mid_lat, mid_lon = (lat1 + lat2) / 2, (lon1 + lon2) / 2
    bend = 0.0008 * math.sin(mid_lat * 4000 + mid_lon * 3000)
    if lat1 == lat2:
        mid_lat += bend
    else:
        mid_lon += bend
    alpine = terrain_m(mid_lat, mid_lon) >= ALPINE_M
    return {
        "featureId": zlib.crc32(f"{lat1:.4f},{lon1:.4f},{lat2:.4f},{lon2:.4f}".encode()),
        "layerBodId": TRAILS_LAYER,
        "geometry": {
            "type": "LineString",
            "coordinates": [[round(lon1, 6), round(lat1, 6)], [round(mid_lon, 6), round(mid_lat, 6)], [round(lon2, 6), round(lat2, 6)]],
        },
        "properties": {"hikingtype": "Alpinwanderweg" if alpine else ""},
    }


def identify(form: dict[str, str]) -> dict[str, Any]:
    """Trail sections on a mesh in the box (other layers, the wildlife zones say, have none)."""
    if TRAILS_LAYER not in form.get("layers", ""):
        return {"results": []}
    west, south, east, north = _floats(form["geometry"])
    rows = range(math.ceil(south / TRAIL_LAT), math.floor(north / TRAIL_LAT) + 1)
    cols = range(math.ceil(west / TRAIL_LON), math.floor(east / TRAIL_LON) + 1)
    sections = []
    for r in rows:
        for c in cols:
            lat, lon = r * TRAIL_LAT, c * TRAIL_LON
            if c + 1 in cols:
                sections.append((lat, lon, lat, (c + 1) * TRAIL_LON))
            if r + 1 in rows:
                sections.append((lat, lon, (r + 1) * TRAIL_LAT, lon))
    offset, limit = int(form.get("offset", 0)), int(form.get("limit", 200))
    return {"results": [_trail(*s) for s in sections[offset : offset + limit]]}


def profile(form: dict[str, str]) -> list[dict[str, Any]]:
    """Heights along an LV95 line, `nb_points` evenly spaced."""
    coordinates = json.loads(form["geom"])["coordinates"]
    count = max(2, int(form.get("nb_points", 200)))
    lengths = [0.0]
    for (e1, n1), (e2, n2) in zip(coordinates, coordinates[1:]):
        lengths.append(lengths[-1] + math.hypot(e2 - e1, n2 - n1))
    total = lengths[-1]
    rows = []
    segment = 0
    for i in range(count):
        at = total * i / (count - 1)
        while segment < len(coordinates) - 2 and lengths[segment + 1] < at:
            segment += 1
        span = lengths[segment + 1] - lengths[segment] or 1
        share = (at - lengths[segment]) / span
        (e1, n1), (e2, n2) = coordinates[segment], coordinates[segment + 1]
        east, north = e1 + share * (e2 - e1), n1 + share * (n2 - n1)
        h = terrain_m(*to_wgs84(east, north))
        rows.append({"dist": round(at, 1), "alts": {"COMB": h, "DTM2": h, "DTM25": h}, "easting": round(east, 1), "northing": round(north, 1)})
    return rows


def height(form: dict[str, str]) -> dict[str, str]:
    return {"height": f"{terrain_m(*to_wgs84(float(form['easting']), float(form['northing']))):.1f}"}


# --- transport.opendata.ch ---------------------------------------------------------------------

@dataclass(frozen=True)
class Station:
    id: str
    name: str
    lat: float
    lon: float
    kind: str
    """"town", "valley" (a village stop at a landing) or "top" (a lift's top station)."""
    bottom: str | None = None
    """A top station's valley station."""


_stations: dict[str, Station] = {}


def _register(name: str, lat: float, lon: float, kind: str, bottom: str | None = None) -> Station:
    station_id = f"{85 if kind == 'town' else 89}{zlib.crc32(f'{name}|{kind}'.encode()) % 10**5:05d}"
    station = _stations.setdefault(station_id, Station(station_id, name, round(lat, 5), round(lon, 5), kind, bottom))
    return station


def _towns() -> list[Station]:
    return [_register(p.name, p.lat, p.lon, "town") for p in world.places() if p.kind == "town"]


def _valley(lat: float, lon: float) -> Station:
    """The village stop below a point: at the nearest landing, or the nearest town."""
    landing, distance = world.nearest(lat, lon, "landing")
    if distance <= 12:
        return _register(landing.name, landing.lat, landing.lon, "valley")
    town, _ = world.nearest(lat, lon, "town")
    return _register(town.name, town.lat, town.lon, "town")


def _has_lift(lat: float, lon: float) -> bool:
    """Most high points have a lift; one in four has none, so the way up is on foot."""
    return zlib.crc32(f"{lat:.2f},{lon:.2f}".encode()) % 4 != 0


def stations_near(lat: float, lon: float) -> list[tuple[Station, float]]:
    """The stops near a point with their distance in metres, nearest first."""
    found: dict[str, Station] = {}
    valley = _valley(lat, lon)
    if terrain_m(lat, lon) > 1000 and _has_lift(lat, lon):
        launch, distance = world.nearest(lat, lon, "launch")
        name = world.clean_name(launch.name) if distance < 3 else valley.name
        top = _register(f"{name} Bergstation", lat + 0.0025, lon + 0.0015, "top", valley.id)
        found[top.id] = top
    found[valley.id] = valley
    town = _register(*_place_args(world.nearest(lat, lon, "town")[0]), "town")
    found[town.id] = town
    near = [(s, km(lat, lon, s.lat, s.lon) * 1000) for s in found.values()]
    return sorted(near, key=lambda pair: pair[1])


def _place_args(place: Place) -> tuple[str, float, float]:
    return place.name, place.lat, place.lon


def _station_json(station: Station, distance: float | None = None) -> dict[str, Any]:
    return {
        "id": station.id,
        "name": station.name,
        "score": None,
        "coordinate": {"type": "WGS84", "x": station.lat, "y": station.lon},
        "distance": None if distance is None else round(distance),
        "icon": "cableway" if station.kind == "top" else "train" if station.kind == "town" else "bus",
    }


def locations(params: dict[str, str]) -> dict[str, Any]:
    if "x" in params and "y" in params:
        near = stations_near(float(params["x"]), float(params["y"]))
        return {"stations": [_station_json(s, d) for s, d in near]}
    query = params.get("query", "")
    matches = [s for s in [*_towns(), *_stations.values()] if carries(query, s.name) or carries(s.name, query)]
    unique = list({s.id: s for s in matches}.values())
    unique.sort(key=lambda s: (fold(s.name) != fold(query), len(s.name)))
    return {"stations": [_station_json(s) for s in unique[:10]]}


COORDINATES = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")


def resolve(text: str) -> Station | None:
    """A station id, a "lat,lon" (its nearest stop) or a name (a town or a known stop)."""
    text = text.strip()
    if text in _stations:
        return _stations[text]
    if match := COORDINATES.match(text):
        return stations_near(float(match.group(1)), float(match.group(2)))[0][0]
    pool = [*_towns(), *_stations.values()]
    wanted = fold(text)
    exact = [s for s in pool if fold(s.name) == wanted]
    if exact:
        return exact[0]
    starts = [s for s in pool if wanted.startswith(fold(s.name)) or fold(s.name).startswith(wanted)]
    if starts:
        return min(starts, key=lambda s: abs(len(fold(s.name)) - len(wanted)))
    place = next((p for p in world.places() if carries(text, p.name)), None)
    if place is not None:
        return _register(place.name, place.lat, place.lon, "town" if place.kind == "town" else "valley")
    return None


@dataclass(frozen=True)
class Leg:
    kind: str
    """"train", "bus" or "lift"."""
    start: Station
    end: Station

    def minutes(self) -> int:
        d = km(self.start.lat, self.start.lon, self.end.lat, self.end.lon)
        if self.kind == "lift":
            climb = abs(terrain_m(self.end.lat, self.end.lon) - terrain_m(self.start.lat, self.start.lon))
            return max(6, round(climb / 100))
        speed = 70 if self.kind == "train" else 32
        return max(5, round(d * 1.3 / speed * 60))


def _ground(a: Station, b: Station) -> list[Leg]:
    """Between two stops in the valleys: by train between towns, by bus to and from villages."""
    if a.id == b.id:
        return []
    if a.kind == "town" and b.kind == "town":
        return [Leg("train", a, b)]
    if b.kind != "town":
        hub = _register(*_place_args(world.nearest(b.lat, b.lon, "town")[0]), "town")
        if a.kind == "town" and hub.id != a.id and km(a.lat, a.lon, hub.lat, hub.lon) > 3:
            return [Leg("train", a, hub), Leg("bus", hub, b)]
        return [Leg("bus", a, b)]
    return [Leg(kind, s, e) for kind, s, e in ((leg.kind, leg.end, leg.start) for leg in reversed(_ground(b, a)))]


def _legs(a: Station, b: Station) -> list[Leg]:
    if a.kind == "top" and b.kind == "top" and a.id == b.id:
        return []
    out: list[Leg] = []
    start = a
    if a.kind == "top":
        bottom = _stations[a.bottom] if a.bottom else _valley(a.lat, a.lon)
        out.append(Leg("lift", a, bottom))
        start = bottom
    if b.kind == "top":
        bottom = _stations[b.bottom] if b.bottom else _valley(b.lat, b.lon)
        return out + _ground(start, bottom) + [Leg("lift", bottom, b)]
    return out + _ground(start, b)


TRANSFER_MIN = 4
SLOT_MINUTES = (7, 37)
"""Departures at :07 and :37."""


def _slot_at_or_after(t: datetime) -> datetime:
    for hour_offset in (0, 1):
        base = t.replace(minute=0, second=0, microsecond=0) + timedelta(hours=hour_offset)
        for minute in SLOT_MINUTES:
            slot = base + timedelta(minutes=minute)
            if slot >= t:
                return slot
    raise AssertionError("unreachable")


def _iso(t: datetime) -> str:
    return t.astimezone(SWISS).strftime("%Y-%m-%dT%H:%M:%S%z")


LINES = {"train": ("IR", "Schweizerische Bundesbahnen SBB"), "bus": ("B", "PostAuto AG"), "lift": ("PB", None)}


def _section(leg: Leg, departure: datetime, arrival: datetime) -> dict[str, Any]:
    category, operator = LINES[leg.kind]
    number = str(10 + zlib.crc32(f"{leg.start.id}{leg.end.id}".encode()) % 80) if leg.kind != "lift" else ""
    if leg.kind == "lift":
        operator = f"Bergbahnen {leg.end.name.removesuffix(' Bergstation')}"
    dep = {"station": _station_json(leg.start), "arrival": None, "arrivalTimestamp": None, "departure": _iso(departure),
           "departureTimestamp": int(departure.timestamp()), "platform": "1" if leg.kind != "lift" else None}
    arr = {"station": _station_json(leg.end), "arrival": _iso(arrival), "arrivalTimestamp": int(arrival.timestamp()),
           "departure": None, "departureTimestamp": None, "platform": "2" if leg.kind == "train" else None}
    return {
        "journey": {
            "name": f"{category} {number}".strip(),
            "category": category,
            "number": number,
            "operator": operator,
            "to": leg.end.name,
            "passList": [dep, arr],
        },
        "walk": None,
        "departure": dep,
        "arrival": arr,
    }


def _connection(legs: list[Leg], start: datetime) -> dict[str, Any]:
    sections = []
    t = start
    for i, leg in enumerate(legs):
        departure = t if i == 0 else t + timedelta(minutes=TRANSFER_MIN)
        arrival = departure + timedelta(minutes=leg.minutes())
        sections.append(_section(leg, departure, arrival))
        t = arrival
    total = t - start
    hours, rest = divmod(int(total.total_seconds()) // 60, 60)
    return {
        "from": {**sections[0]["departure"]},
        "to": {**sections[-1]["arrival"]},
        "duration": f"{hours // 24:02d}d{hours % 24:02d}:{rest:02d}:00",
        "transfers": len(sections) - 1,
        "products": [s["journey"]["name"] for s in sections],
        "sections": sections,
    }


def connections(params: dict[str, str]) -> dict[str, Any]:
    origin, destination = resolve(params.get("from", "")), resolve(params.get("to", ""))
    via = resolve(params["via[]"]) if params.get("via[]") else None
    if origin is None or destination is None or (params.get("via[]") and via is None):
        return {"connections": [], "from": None, "to": None, "stations": {"from": [], "to": []}}
    legs = _legs(origin, via) + _legs(via, destination) if via else _legs(origin, destination)
    if not legs:
        return {"connections": [], "from": None, "to": None, "stations": {"from": [], "to": []}}
    day = date.fromisoformat(params.get("date") or datetime.now(SWISS).date().isoformat())
    hour, minute = (int(v) for v in (params.get("time") or "08:00").split(":")[:2])
    asked = datetime(day.year, day.month, day.day, hour, minute, tzinfo=SWISS)
    duration = _connection(legs, asked)
    span = timedelta(seconds=duration["to"]["arrivalTimestamp"] - duration["from"]["departureTimestamp"])
    limit = int(params.get("limit", 3))
    if params.get("isArrivalTime") in ("1", "true"):
        # The latest departures whose arrival is in time, latest first.
        first = _slot_at_or_after(asked - span - timedelta(minutes=30))
        while first + span > asked:
            first -= timedelta(minutes=30)
        starts = [first - timedelta(minutes=30 * i) for i in range(limit)][::-1]
    else:
        first = _slot_at_or_after(asked)
        starts = [first + timedelta(minutes=30 * i) for i in range(limit)]
    found = [_connection(legs, start) for start in starts]
    return {
        "connections": found,
        "from": _station_json(origin),
        "to": _station_json(destination),
        "stations": {"from": [_station_json(origin)], "to": [_station_json(destination)]},
    }


def stationboard(params: dict[str, str]) -> dict[str, Any]:
    station = _stations.get(params.get("id", ""))
    if station is None:
        return {"station": None, "stationboard": []}
    text = params.get("datetime") or datetime.now(SWISS).strftime("%Y-%m-%d %H:%M")
    start = datetime.strptime(text, "%Y-%m-%d %H:%M").replace(tzinfo=SWISS)
    first = max(_slot_at_or_after(start), start.replace(hour=7, minute=7))
    rows = []
    for i in range(int(params.get("limit", 5))):
        t = first + timedelta(minutes=30 * i)
        rows.append({"stop": {"station": _station_json(station), "departure": _iso(t), "departureTimestamp": int(t.timestamp())},
                     "category": "PB" if station.kind == "top" else "B", "number": "", "to": station.name})
    return {"station": _station_json(station), "stationboard": rows}


# --- openrouteservice --------------------------------------------------------------------------

ORS_KMH = {
    "driving-car": 55.0,
    "cycling-regular": 17.0,
    "cycling-road": 22.0,
    "cycling-mountain": 13.0,
    "cycling-electric": 22.0,
    "foot-hiking": 4.0,
}


def directions(profile_name: str, body: dict[str, Any]) -> dict[str, Any]:
    """A bending line through the points, 30 points per stretch, its length and a duration."""
    points = body["coordinates"]
    line: list[list[float]] = []
    for (lon1, lat1), (lon2, lat2) in zip(points, points[1:]):
        for i in range(30 + 1):
            if line and i == 0:
                continue
            s = i / 30
            bend = 0.08 * math.sin(math.pi * s) * math.sin(lat1 * 50 + lon2 * 30)
            lat = lat1 + s * (lat2 - lat1) + bend * (lon2 - lon1) * 0.7
            lon = lon1 + s * (lon2 - lon1) - bend * (lat2 - lat1) * 1.4
            line.append([round(lon, 6), round(lat, 6)])
    metres = sum(km(a[1], a[0], b[1], b[0]) * 1000 for a, b in zip(line, line[1:]))
    if profile_name == "driving-car":
        metres *= 1.25
    seconds = metres / 1000 / ORS_KMH.get(profile_name, 15.0) * 3600
    properties: dict[str, Any] = {"summary": {"distance": round(metres, 1), "duration": round(seconds, 1)}}
    if "traildifficulty" in body.get("extra_info", []):
        properties["extras"] = {
            "traildifficulty": {
                "summary": [
                    {"value": 1, "distance": round(metres * 0.6, 1), "amount": 60.0},
                    {"value": 2, "distance": round(metres * 0.4, 1), "amount": 40.0},
                ]
            }
        }
    return {
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "geometry": {"type": "LineString", "coordinates": line}, "properties": properties}],
    }


# --- The airspace script (airspace_briefing.py, urllib) ----------------------------------------

def http_get(url: str, timeout: float = 30) -> bytes:
    """The script's `http_get`: terrain heights and wildlife zones made up; the SHV airspace files
    refused, so the script serves its cached copy (the airspaces are static data, not a forecast)."""
    if "/rest/services/height?" in url:
        form = {k: v[-1] for k, v in parse_qs(url.split("?", 1)[1]).items()}
        return json.dumps(height(form)).encode()
    if "/MapServer/identify?" in url:
        return json.dumps({"results": []}).encode()
    raise urllib.error.URLError("test data: no live airspace downloads")


def dabs_for(day: date, airspace_features: list[dict[str, Any]], today: date) -> dict[str, Any]:
    """A DABS for today or tomorrow, as `airspace_briefing.dabs_for` parses it: a few of the
    DABS-activated areas active in the day's hours, and one NOTAM activity."""
    if day not in (today, today + timedelta(days=1)):
        return {"date": day.isoformat(), "error": "DABS unavailable: DABS is only published for today and tomorrow", "items": []}
    from shapely.geometry import shape

    from ..airspace import ab

    areas = []
    for feature in airspace_features:
        p = feature["properties"]
        names = sorted(ab.designators(p.get("Name", ""))) if p.get("DABS") else []
        if names:
            areas.append((names[0], feature))
    areas.sort(key=lambda pair: pair[0])
    seed = day.toordinal()
    chosen = [areas[(seed * 7 + k * 13) % len(areas)] for k in range(3)] if areas else []
    items = []
    for k, (designator, feature) in enumerate(dict(chosen).items()):
        centre = shape(feature["geometry"]).centroid
        start = 7 + (seed + k) % 4
        items.append(
            {
                "id": f"{designator[:2]}-{designator[2:]}",
                "new": k == 0,
                "times_utc": [f"{start:02d}00 - {start + 6:02d}00"],
                "lower": "GND",
                "upper": "FL130",
                "lat": round(centre.y, 5),
                "lon": round(centre.x, 5),
                "radius_km": 8.0,
                "notam": None,
                "text": "Military flying activities",
            }
        )
    lat, lon = (46.95, 7.05) if seed % 2 else (46.72, 8.65)
    items.append(
        {
            "id": f"W{1000 + seed % 9000}/{day:%y}",
            "new": False,
            "times_utc": ["0900 - 1500"],
            "lower": "GND",
            "upper": "1500m / 4921ft",
            "lat": lat,
            "lon": lon,
            "radius_km": 3.0,
            "notam": f"W{1000 + seed % 9000}/{day:%y}",
            "text": "Drone flights",
        }
    )
    url = "https://www.skybriefing.com/o/dabs?today" if day == today else "https://www.skybriefing.com/o/dabs?tomorrow"
    generated = datetime.combine(min(day, today), datetime.min.time()).replace(hour=15, minute=2)
    return {"date": day.isoformat(), "version": 2, "generated_utc": generated.strftime("%Y-%m-%d %H:%M"), "url": url, "items": items}
