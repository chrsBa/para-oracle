"""The launches flights are matched to: the app's own sites (launch_sites.py), so ids are the agent's `site_id`s."""

import math
import re
import unicodedata
from dataclasses import dataclass

from ..launch_sites import load_hikeandfly, load_sites
from ..settings import REPO_ROOT

LEADING_NUMBER = re.compile(r"^(\s*[&,]?\s*(SP)?\d+(\.\d+)?\s*[.:]?\s*)+", re.IGNORECASE)
ALTITUDE_ON = re.compile(r"\s*[,(/]?\s*\*?\d{3,4}\s*m\b.*$", re.IGNORECASE)


@dataclass(frozen=True)
class Launch:
    site_id: str
    name: str
    """The launch name without the poster's number and altitude, e.g. "Pilatus Kulm"."""
    area: str
    lat: float | None
    """None when the poster has no coordinates or they are known to be wrong: never matched by position."""
    lon: float | None


def slug(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")


def clean_launch_name(name: str) -> str:
    cleaned = ALTITUDE_ON.sub("", LEADING_NUMBER.sub("", name)).strip(" ,:-")
    return cleaned or name.strip()


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(a))


def load_launches() -> dict[str, Launch]:
    sites = [
        *load_sites(REPO_ROOT / "output" / "sites.json"),
        *load_hikeandfly(REPO_ROOT / "output" / "hikeandfly_routes_ch.json"),
    ]
    launches = {}
    for s in sites:
        placed = s.lat is not None and s.lon is not None and s.problem != "coordinates known to be wrong"
        launches[s.id] = Launch(
            s.id, clean_launch_name(s.name), s.area, s.lat if placed else None, s.lon if placed else None
        )
    return launches
