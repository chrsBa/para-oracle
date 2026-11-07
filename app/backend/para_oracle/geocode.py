"""Swiss place names to coordinates, with swisstopo's search (api3.geo.admin.ch SearchServer).

For "launches near Interlaken": the place comes from swisstopo, not from the LLM's memory, and the
answer names the place it found, so the pilot can tell when it picked another Interlaken.
Municipalities first, then postcodes and Swiss Names places (mountains, valleys, hamlets).
Free, no key; © swisstopo.
"""

import math
import re
from dataclasses import dataclass

import httpx2

from .wind import TIMEOUT, USER_AGENT

SEARCH_URL = "https://api3.geo.admin.ch/rest/services/api/SearchServer"
ORIGINS = ("gg25", "zipcode", "gazetteer")
"""Municipalities, postcodes, Swiss Names; tried in this order."""


class PlaceNotFound(ValueError):
    pass


class GeocodeUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Place:
    label: str
    lat: float
    lon: float


_cache: dict[str, Place] = {}


async def find_place(name: str) -> Place:
    key = name.strip().lower()
    if key in _cache:
        return _cache[key]
    async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        for origin in ORIGINS:
            params = {"searchText": name, "type": "locations", "origins": origin, "sr": 4326, "limit": 10}
            try:
                response = await client.get(SEARCH_URL, params=params)
                response.raise_for_status()
                results = response.json().get("results", [])
            except (httpx2.HTTPError, ValueError) as error:
                raise GeocodeUnavailable(f"swisstopo's place search didn't answer ({error}). Try again later.") from None
            if results:
                # The search is fuzzy ("Glarus" ranks "Glarus Nord" first): prefer an exact name.
                labelled = [(_label(r["attrs"], name), r["attrs"]) for r in results]
                label, attrs = next((la for la in labelled if _bare(la[0]) == key), labelled[0])
                place = Place(label, float(attrs["lat"]), float(attrs["lon"]))
                _cache[key] = place
                return place
    raise PlaceNotFound(f"swisstopo knows no Swiss place {name!r}")


def _label(attrs: dict, fallback: str) -> str:
    return re.sub(r"<[^>]+>", "", attrs.get("label", fallback)).strip()


def _bare(label: str) -> str:
    """"Glarus (GL)" -> "glarus"; "8750 - Glarus" -> "8750"; "Gipfel Niesen (BE) - …" -> "gipfel niesen"."""
    return re.split(r" \(| - ", label)[0].strip().lower()


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))
