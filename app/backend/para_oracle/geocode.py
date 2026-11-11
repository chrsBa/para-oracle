"""Swiss place names to coordinates, with swisstopo's search (api3.geo.admin.ch SearchServer).

For "launches near Interlaken": the place comes from swisstopo, not from the LLM's memory, and the
answer names the place it found, so the pilot can tell when it picked another Interlaken.
Municipalities first, then postcodes, stations from the Swiss timetable, Swiss Names places
(mountains, valleys, hamlets) and addresses. A result counts only if it carries the name the pilot gave.
Free, no key; © swisstopo, timetable data: opentransportdata.swiss.
"""

import math
import re
import unicodedata
from dataclasses import dataclass

import httpx2

from .wind import TIMEOUT, USER_AGENT

SEARCH_URL = "https://api3.geo.admin.ch/rest/services/api/SearchServer"
STATIONS_URL = "https://transport.opendata.ch/v1/locations"
ORIGINS = ("gg25", "zipcode", "stations", "gazetteer", "address")
"""Municipalities, postcodes, stations (from the timetable), Swiss Names (hamlets, mountains,
valleys), addresses; tried in this order, so "Interlaken Ost" is the station, not the motorway exit."""


class PlaceNotFound(ValueError):
    pass


class AmbiguousPlace(PlaceNotFound):
    """Several municipalities carry the name ("Rapperswil": Rapperswil BE and Rapperswil-Jona SG)."""


class GeocodeUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Place:
    label: str
    lat: float
    lon: float


_cache: dict[tuple[str, tuple[float, float] | None], Place] = {}


def fold(text: str) -> str:
    """Lower case without accents, with ü/ö/ä as u/o/a: "Hüttenberg" and "Huettenberg" -> "huttenberg"."""
    text = text.lower().replace("ue", "u").replace("oe", "o").replace("ae", "a")
    text = unicodedata.normalize("NFKD", text)
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in text if not unicodedata.combining(c))).strip()


def matches(name: str, attrs: dict) -> bool:
    """Whether a search result really carries the name: swisstopo's search is fuzzy and ranks
    "Péry-La Heutte" first for "Hüttenberg"."""
    return carries(name, _label(attrs, "")) or carries(name, attrs.get("detail", ""))


def carries(name: str, text: str) -> bool:
    """Whether `text` holds `name` as whole words: "Pilatus" is in "Pilatus Kulm", not in "Pilatusplatz"."""
    wanted = fold(name)
    return bool(wanted) and re.search(rf"(^| ){re.escape(wanted)}( |$)", fold(text)) is not None


async def find_place(name: str, near: tuple[float, float] | None = None) -> Place:
    """The Swiss place called `name`. With `near` (lat, lon), the nearest of the places of that
    name (there are three Hüttenbergs); without, the first by ORIGINS, an exact name first.
    Raises AmbiguousPlace without `near` when several municipalities carry the name."""
    key = (name.strip().lower(), None if near is None else (round(near[0], 2), round(near[1], 2)))
    if key in _cache:
        return _cache[key]
    found: list[tuple[str, dict]] = []
    async with httpx2.AsyncClient(timeout=TIMEOUT, headers={"User-Agent": USER_AGENT}) as client:
        for origin in ORIGINS:
            if origin == "stations":
                labelled = await _stations(client, name)
            else:
                labelled = await _search(client, name, origin)
            if labelled and near is None:
                # Never pick one of several municipalities: an exact name is no guide, as
                # "Rapperswil" is the village near Bern, not Rapperswil-Jona.
                # "Muri bei Bern" is no rival to Bern: only names that start with the name count.
                towns = sorted({label for label, _ in labelled if fold(label).startswith(fold(name))})
                if origin == "gg25" and len(towns) > 1:
                    raise AmbiguousPlace(
                        f"several municipalities carry the name {name!r}: {'; '.join(towns)}. Ask the pilot "
                        "which one they mean, then pass that name as written here"
                    )
                # Prefer an exact name.
                found = [next((la for la in labelled if fold(_bare(la[0])) == fold(name)), labelled[0])]
                break
            found += labelled
    if not found:
        raise PlaceNotFound(f"neither swisstopo nor the Swiss timetable knows a place or station {name!r}")
    if near is not None:
        found.sort(key=lambda la: distance_km(near[0], near[1], float(la[1]["lat"]), float(la[1]["lon"])))
    label, attrs = found[0]
    place = Place(label, float(attrs["lat"]), float(attrs["lon"]))
    _cache[key] = place
    return place


async def _search(client: httpx2.AsyncClient, name: str, origin: str) -> list[tuple[str, dict]]:
    """swisstopo's results of one origin that really carry the name."""
    params = {"searchText": name, "type": "locations", "origins": origin, "sr": 4326, "limit": 10}
    try:
        response = await client.get(SEARCH_URL, params=params)
        response.raise_for_status()
        results = response.json().get("results", [])
    except (httpx2.HTTPError, ValueError) as error:
        raise GeocodeUnavailable(f"swisstopo's place search didn't answer ({error}). Try again later.") from None
    return [(_label(r["attrs"], name), r["attrs"]) for r in results if matches(name, r["attrs"])]


async def _stations(client: httpx2.AsyncClient, name: str) -> list[tuple[str, dict]]:
    """Stations of that name from the Swiss timetable (transport.opendata.ch), as search results."""
    try:
        response = await client.get(STATIONS_URL, params={"query": name, "type": "station"})
        response.raise_for_status()
        stations = response.json().get("stations") or []
    except (httpx2.HTTPError, ValueError) as error:
        raise GeocodeUnavailable(f"the Swiss timetable's station search didn't answer ({error}). Try again later.") from None
    return [
        (s["name"], {"label": s["name"], "lat": s["coordinate"]["x"], "lon": s["coordinate"]["y"]})
        for s in stations
        if s.get("name") and (s.get("coordinate") or {}).get("x") is not None and carries(name, s["name"])
    ]


def _label(attrs: dict, fallback: str) -> str:
    return re.sub(r"<[^>]+>", "", attrs.get("label", fallback) or fallback).strip()


def _bare(label: str) -> str:
    """"Glarus (GL)" -> "glarus"; "8750 - Glarus" -> "8750"; "Gipfel Niesen (BE) - …" -> "gipfel niesen"."""
    return re.split(r" \(| - ", label)[0].strip().lower()


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(a))
