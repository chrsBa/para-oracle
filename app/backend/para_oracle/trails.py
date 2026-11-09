"""Official Swiss hiking trails (swissTLM3D Wanderwege, © swisstopo) near a route or around a point.

The map shows only the trails that matter: those within BUFFER_M of the planned hike, or, when the
pilot asks for more, every trail within a radius of a point. The selection runs here, in LV95
metres with shapely (each section clipped to the area), on the trail sections swisstopo's identify service returns for the box around
it (200 per page).

swisstopo's `hikingtype` is set only for alpine trails ("Alpinwanderweg", blue-white); the others
come back empty, so the map can't tell a hiking trail (yellow) from a mountain trail (red-white).
"""

from typing import Any

import httpx2
from shapely.geometry import LineString, Point as ShapelyPoint

from .routes import RouteUnavailable, _Cache, to_lv95, to_wgs84
from .wind import TIMEOUT, USER_AGENT

IDENTIFY_URL = "https://api3.geo.admin.ch/rest/services/api/MapServer/identify"
LAYER = "ch.swisstopo.swisstlm3d-wanderwege"
PAGE = 200
MAX_SECTIONS = 3000
"""Enough for a 10 km radius in dense areas; beyond it the answer says it was cut."""
BUFFER_M = 300.0
"""Trails this close to the planned hike are shown with it: team assumption (2026-11-07)."""
MAX_RADIUS_KM = 10.0
SOURCE = "Hiking trails: swissTLM3D © swisstopo"

_cache = _Cache(24 * 3600)


def _box(points: list[tuple[float, float]], margin_m: float) -> tuple[float, float, float, float]:
    """(west, south, east, north) in WGS84 around (lon, lat) points, with a margin in metres."""
    lons = [p[0] for p in points]
    lats = [p[1] for p in points]
    dlat = margin_m / 111_000
    dlon = margin_m / 76_000  # A degree of longitude at Swiss latitudes.
    return min(lons) - dlon, min(lats) - dlat, max(lons) + dlon, max(lats) + dlat


async def _sections(box: tuple[float, float, float, float]) -> tuple[list[dict[str, Any]], bool]:
    """The trail sections in the box, and whether MAX_SECTIONS cut them."""
    key = ",".join(f"{v:.4f}" for v in box)
    if (cached := _cache.get(key)) is not None:
        return cached
    west, south, east, north = box
    params = {
        "geometryType": "esriGeometryEnvelope",
        "geometry": f"{west},{south},{east},{north}",
        "sr": "4326",
        "layers": f"all:{LAYER}",
        "tolerance": "0",
        "returnGeometry": "true",
        "geometryFormat": "geojson",
        "limit": str(PAGE),
    }
    sections: list[dict[str, Any]] = []
    try:
        async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
            while len(sections) < MAX_SECTIONS:
                response = await client.get(IDENTIFY_URL, params={**params, "offset": str(len(sections))})
                response.raise_for_status()
                page = response.json().get("results") or []
                sections += page
                if len(page) < PAGE:
                    break
    except (httpx2.HTTPError, ValueError) as error:
        raise RouteUnavailable(f"swisstopo's hiking trails didn't answer ({error}).") from None
    result = (sections, len(sections) >= MAX_SECTIONS)
    _cache.put(key, result)
    return result


def _lv95_line(coordinates: list[list[float]]) -> LineString | None:
    points = [to_lv95(lat, lon) for lon, lat, *_ in coordinates]
    return LineString(points) if len(points) >= 2 else None


def _collection(sections: list[dict[str, Any]], area) -> dict[str, Any]:
    """The sections clipped to `area` (a shapely geometry in LV95), as GeoJSON, with their length."""
    features = []
    total_m = alpine_m = 0.0
    for section in sections:
        geometry = section.get("geometry") or {}
        lines = (
            [geometry.get("coordinates") or []]
            if geometry.get("type") == "LineString"
            else geometry.get("coordinates") or []
        )
        alpine = (section.get("properties") or {}).get("hikingtype") == "Alpinwanderweg"
        for coordinates in lines:
            line = _lv95_line(coordinates)
            if line is None or not line.intersects(area):
                continue
            clipped = line.intersection(area)
            parts = getattr(clipped, "geoms", [clipped])
            for part in parts:
                if part.geom_type != "LineString" or part.length < 1:
                    continue
                total_m += part.length
                alpine_m += part.length if alpine else 0
                points = [to_wgs84(east, north) for east, north in part.coords]
                features.append(
                    {
                        "type": "Feature",
                        "geometry": {"type": "LineString", "coordinates": [[round(lon, 5), round(lat, 5)] for lat, lon in points]},
                        "properties": {"alpine": alpine},
                    }
                )
    return {
        "geojson": {"type": "FeatureCollection", "features": features},
        "sections": len(features),
        "km": round(total_m / 1000, 1),
        "alpine_km": round(alpine_m / 1000, 1),
    }


async def trails_near(line: list[list[float]], buffer_m: float = BUFFER_M) -> dict[str, Any]:
    """The official trails within `buffer_m` of a route ([lon, lat, …] points)."""
    route = _lv95_line(line)
    if route is None:
        return _collection([], ShapelyPoint(0, 0))
    sections, cut = await _sections(_box([(p[0], p[1]) for p in line], buffer_m))
    return {**_collection(sections, route.buffer(buffer_m)), "cut": cut, "buffer_m": buffer_m}


async def trails_around(lat: float, lon: float, radius_km: float) -> dict[str, Any]:
    """Every official trail within `radius_km` of a point."""
    radius_m = radius_km * 1000
    sections, cut = await _sections(_box([(lon, lat)], radius_m))
    circle = ShapelyPoint(*to_lv95(lat, lon)).buffer(radius_m)
    return {**_collection(sections, circle), "cut": cut, "radius_km": radius_km}


# Routing a hike on the official trails

SNAP_M = 600.0
"""How far the start or the launch may lie from an official trail, in metres."""
JOIN_M = 3.0
"""Section ends closer than this meet: swisstopo's sections share their end points, give or take."""
MARGIN_FACTOR, MIN_MARGIN_M = 0.3, 1500.0
"""The box searched for trails: around start and launch, with 30 % of their distance, at least 1.5 km."""


class NoTrailRoute(ValueError):
    """The official trails don't connect the start to the launch."""


def _node_index():
    """Section ends to node ids, joining ends within JOIN_M (a grid of JOIN_M cells)."""
    cells: dict[tuple[int, int], list[tuple[float, float, int]]] = {}

    def node(x: float, y: float) -> int:
        cx, cy = int(x // JOIN_M), int(y // JOIN_M)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for nx, ny, nid in cells.get((cx + dx, cy + dy), []):
                    if (nx - x) ** 2 + (ny - y) ** 2 <= JOIN_M**2:
                        return nid
        nid = sum(len(v) for v in cells.values())
        cells.setdefault((cx, cy), []).append((x, y, nid))
        return nid

    return node


def _shortest(adjacency: dict[int, list[tuple[int, float, int, bool]]], source: int, target: int):
    """Dijkstra: the edges (index, forward) from source to target, or None."""
    import heapq

    best = {source: 0.0}
    back: dict[int, tuple[int, int, bool]] = {}
    queue = [(0.0, source)]
    while queue:
        cost, node = heapq.heappop(queue)
        if node == target:
            path = []
            while node != source:
                previous, edge, forward = back[node]
                path.append((edge, forward))
                node = previous
            return path[::-1]
        if cost > best.get(node, float("inf")):
            continue
        for neighbour, length, edge, forward in adjacency.get(node, []):
            total = cost + length
            if total < best.get(neighbour, float("inf")):
                best[neighbour] = total
                back[neighbour] = (node, edge, forward)
                heapq.heappush(queue, (total, neighbour))
    return None


async def route_on_trails(start: tuple[float, float], end: tuple[float, float]) -> dict[str, Any]:
    """The shortest way on the official trails from `start` to `end` ((lat, lon) each).

    Returns the line ([lon, lat] points), its length, the alpine part, and how far the start and
    the end lie off the trails. Raises NoTrailRoute when the trails in the box don't connect them.
    """
    from shapely.ops import substring

    a, b = ShapelyPoint(*to_lv95(*start)), ShapelyPoint(*to_lv95(*end))
    margin = max(MIN_MARGIN_M, a.distance(b) * MARGIN_FACTOR)
    sections, _ = await _sections(_box([(start[1], start[0]), (end[1], end[0])], margin))

    node = _node_index()
    edges: list[tuple[LineString, bool]] = []
    adjacency: dict[int, list[tuple[int, float, int, bool]]] = {}
    ends: list[tuple[int, int]] = []

    def add(line: LineString, alpine: bool, u: int, v: int) -> None:
        index = len(edges)
        edges.append((line, alpine))
        adjacency.setdefault(u, []).append((v, line.length, index, True))
        adjacency.setdefault(v, []).append((u, line.length, index, False))

    for section in sections:
        geometry = section.get("geometry") or {}
        lines = [geometry.get("coordinates") or []] if geometry.get("type") == "LineString" else geometry.get("coordinates") or []
        alpine = (section.get("properties") or {}).get("hikingtype") == "Alpinwanderweg"
        for coordinates in lines:
            line = _lv95_line(coordinates)
            if line is None or line.length < 0.5:
                continue
            u, v = node(*line.coords[0]), node(*line.coords[-1])
            ends.append((u, v))
            add(line, alpine, u, v)
    if not edges:
        raise NoTrailRoute("swisstopo has no official hiking trails between the start and the launch")

    def snap(point: ShapelyPoint, nid: int) -> float:
        """Joins the point to the nearest trail at a new node `nid`; returns the distance."""
        index = min(range(len(ends)), key=lambda i: edges[i][0].distance(point))
        line, alpine = edges[index]
        distance = line.distance(point)
        if distance > SNAP_M:
            raise NoTrailRoute(f"no official hiking trail within {SNAP_M:.0f} m")
        at = line.project(point)
        u, v = ends[index]
        if at > 0.5:
            add(substring(line, 0, at), alpine, u, nid)
        if line.length - at > 0.5:
            add(substring(line, at, line.length), alpine, nid, v)
        return distance

    source, target = -1, -2
    off_start = snap(a, source)
    off_end = snap(b, target)
    path = _shortest(adjacency, source, target)
    if path is None:
        raise NoTrailRoute("the official hiking trails near the start and the launch don't connect")

    points: list[tuple[float, float]] = []
    length = alpine_m = 0.0
    for index, forward in path:
        line, alpine = edges[index]
        coords = list(line.coords) if forward else list(line.coords)[::-1]
        points += coords if not points else coords[1:]
        length += line.length
        alpine_m += line.length if alpine else 0
    return {
        "line": [[round(lon, 6), round(lat, 6)] for lat, lon in (to_wgs84(x, y) for x, y in points)],
        "distance_m": length,
        "alpine_m": alpine_m,
        "off_trail_start_m": round(off_start),
        "off_trail_end_m": round(off_end),
    }
