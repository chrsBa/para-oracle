"""Assign each flight to a launch site id.

In order: the team's alias table (evaluation/track-validation/site_aliases.json, XContest launch name -> site
id), the takeoff coordinates (nearest launch within MATCH_RADIUS_M), then the launch name when exactly one
launch fits it. Flights that match nothing keep site_id null and show up in the report, so the team can extend
the alias table.
"""

import json
import re
from pathlib import Path

from . import DATA_DIR
from .schema import Flight
from .sites import Launch, haversine_m, slug

ALIASES_JSON = DATA_DIR / "site_aliases.json"
MATCH_RADIUS_M = 400  # a team heuristic: launches are often slopes a few hundred metres wide
NOISE_TOKENS = {"startplatz", "start", "decollo", "deco", "decollage", "launch", "takeoff", "gs", "delta", "hg", "pg"}


def load_aliases(path: Path = ALIASES_JSON) -> dict[str, str]:
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {slug(name): site_id for name, site_id in raw.get("xcontest", {}).items()}


def _tokens(text: str) -> set[str]:
    return {t for t in slug(text).split("-") if len(t) > 1 and not t.isdigit() and t not in NOISE_TOKENS}


def match_by_name(name: str, launches: dict[str, Launch]) -> str | None:
    """The launch whose name and area contain every word of `name`, if exactly one launch does."""
    words = _tokens(name)
    if not words:
        return None
    fits = [lid for lid, launch in launches.items() if words <= _tokens(f"{launch.name} {launch.area}")]
    if len(fits) == 1:
        return fits[0]
    # Several launches of one area ("Pilatus" -> Kulm, Klimsen West, Klimsen Ost): prefer an exact launch name.
    exact = [lid for lid in fits if _tokens(launches[lid].name) == words]
    return exact[0] if len(exact) == 1 else None


def match_by_coordinates(lat: float, lon: float, launches: dict[str, Launch]) -> str | None:
    best = min(
        ((haversine_m(lat, lon, launch.lat, launch.lon), lid) for lid, launch in launches.items() if launch.lat is not None),
        default=None,
    )
    return best[1] if best and best[0] <= MATCH_RADIUS_M else None


def match_flight(flight: Flight, launches: dict[str, Launch], aliases: dict[str, str]) -> Flight:
    if flight.launch_name and (site_id := aliases.get(slug(flight.launch_name))) and site_id in launches:
        return flight.model_copy(update={"site_id": site_id, "match": "alias"})
    if flight.takeoff_lat is not None and (site_id := match_by_coordinates(flight.takeoff_lat, flight.takeoff_lon, launches)):
        return flight.model_copy(update={"site_id": site_id, "match": "coordinates"})
    if flight.launch_name and (site_id := match_by_name(re.sub(r"\(.*?\)", "", flight.launch_name), launches)):
        return flight.model_copy(update={"site_id": site_id, "match": "name"})
    return flight.model_copy(update={"site_id": None, "match": None})
