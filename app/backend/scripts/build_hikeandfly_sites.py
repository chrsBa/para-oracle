"""Locates the launch of each hike & fly route (output/hikeandfly_routes_ch.json has no coordinates).

Usage (from app/backend):
    uv run python scripts/build_hikeandfly_sites.py [-o para_oracle/data/hikeandfly_sites.json]

Per route: swisstopo's search finds the trailhead (`start`) and places named like the route
(`name`: a summit, pass or hut). A candidate counts only if it lies within MAX_KM of the trailhead
and swisstopo's terrain height there is within MAX_HEIGHT_DIFF_M of the route's height; of those,
the closest in height wins. Routes without such a candidate get no coordinates and are never
proposed. Then the canton, district and municipality, as in build_site_regions.py.

The matches are a best effort: review the printed table, and the routes left out.

Sources: hikeandfly.com routes (scrape_hikeandfly_routes.py); swisstopo SearchServer, height
service and swissBOUNDARIES3D via api3.geo.admin.ch, © swisstopo.
"""

import argparse
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_site_regions import identify  # noqa: E402

from para_oracle.settings import REPO_ROOT  # noqa: E402

SEARCH_URL = "https://api3.geo.admin.ch/rest/services/api/SearchServer"
HEIGHT_URL = "https://api3.geo.admin.ch/rest/services/height"
USER_AGENT = "para-oracle/0.1"
MAX_KM = 20.0
MAX_HEIGHT_DIFF_M = 150
ANYWHERE_HEIGHT_DIFF_M = 50
"""Without a usable trailhead: one candidate anywhere, this close in height, or none."""
CANDIDATES = 15
PAUSE_SECONDS = 0.2
DEFAULT_OUTPUT = BACKEND / "para_oracle" / "data" / "hikeandfly_sites.json"


def get_json(url: str, params: dict, attempts: int = 3) -> dict:
    request = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params)}", headers={"User-Agent": USER_AGENT})
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except OSError:
            if attempt == attempts - 1:
                raise
            time.sleep(2 * (attempt + 1))
    raise AssertionError("unreachable")


def search(text: str, origins: str, limit: int) -> list[dict]:
    time.sleep(PAUSE_SECONDS)
    params = {"searchText": text, "type": "locations", "origins": origins, "sr": 2056, "limit": limit}
    return [r["attrs"] for r in get_json(SEARCH_URL, params).get("results", [])]


def label(attrs: dict) -> str:
    return re.sub(r"<[^>]+>", "", attrs["label"]).strip()


def named(attrs: dict) -> set[str]:
    """The result's own names, lower case: "<b>Piz Sardona|Surenstock</b>" -> {"piz sardona", "surenstock"}."""
    bold = re.search(r"<b>(.*?)</b>", attrs["label"])
    return {n.strip().lower() for n in (bold[1] if bold else "").split("|")}


def terrain_m(attrs: dict) -> float | None:
    """Terrain height at a search result; with sr=2056 its y is the easting and x the northing."""
    time.sleep(PAUSE_SECONDS)
    try:
        answer = get_json(HEIGHT_URL, {"easting": attrs["y"], "northing": attrs["x"], "sr": 2056})
        return float(answer["height"])
    except (OSError, ValueError, KeyError):
        return None


def km(a: dict, b: dict) -> float:
    """Distance between two results by their LV95 metres."""
    return math.hypot(a["y"] - b["y"], a["x"] - b["x"]) / 1000


def slug(url: str) -> str:
    return urllib.parse.unquote(url.rstrip("/").rsplit("/", 1)[-1])


def scored(candidates: list[dict], height_m: int, tolerance: int) -> list[tuple[float, dict, float]]:
    out = []
    for candidate in candidates:
        height = terrain_m(candidate)
        if height is not None and abs(height - height_m) <= tolerance:
            out.append((abs(height - height_m), candidate, height))
    return out


def locate(route: dict, year: int) -> dict:
    name = route["name"].replace("ß", "ss")  # swisstopo writes Swiss German: "Gross Spannort"
    trailhead_text = re.split(r" oder | or |,", route["start"])[0].strip()
    trailheads = search(trailhead_text, "gg25,gazetteer,zipcode", 1)
    candidates = search(name, "gazetteer", CANDIDATES)
    trailhead = trailheads[0] if trailheads else None
    near = [c for c in candidates if trailhead and km(c, trailhead) <= MAX_KM]
    matches = scored(near, route["height_m"], MAX_HEIGHT_DIFF_M)
    if not matches:
        # The trailhead text may be prose or another valley: accept a single place of exactly that
        # name, at a near-exact height, anywhere (the search is fuzzy: "Breitlauenen" finds Pardiel).
        exact = [c for c in candidates if name.lower() in named(c)]
        anywhere = scored(exact, route["height_m"], ANYWHERE_HEIGHT_DIFF_M)
        if len(anywhere) != 1:
            return {
                "unmatched": f"no single place named like {name!r} at {route['height_m']} m "
                f"(± {MAX_HEIGHT_DIFF_M} m within {MAX_KM:g} km of the trailhead, or ± {ANYWHERE_HEIGHT_DIFF_M} m anywhere)",
            }
        matches = anywhere
    _, best, height = min(matches, key=lambda s: s[0])
    found = {
        "lat": round(best["lat"], 5),
        "lon": round(best["lon"], 5),
        "matched": label(best),
        "terrain_m": round(height),
        "trailhead": label(trailhead) if trailhead else None,
        "km_from_trailhead": round(km(best, trailhead), 1) if trailhead else None,
    }
    return found | identify(found["lat"], found["lon"], year)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--year", type=int, default=datetime.now(UTC).year - 1, help="boundary year (default: last year)")
    args = parser.parse_args()

    routes = json.loads((REPO_ROOT / "output" / "hikeandfly_routes_ch.json").read_text(encoding="utf-8"))
    located = {}
    for route in routes:
        found = locate(route, args.year)
        located[slug(route["url"])] = found
        if "unmatched" in found:
            print(f"warning: {route['name']}: {found['unmatched']}", file=sys.stderr)
        else:
            print(
                f"{route['name']:24} {route['height_m']:>5} m -> {found['matched'][:50]:50} "
                f"{found['terrain_m']:>5} m, {found['km_from_trailhead']} km from {str(found['trailhead'])[:30]}",
                file=sys.stderr,
            )
    out = {
        "source": f"hikeandfly.com routes located with swisstopo search, height service and swissBOUNDARIES3D {args.year}, © swisstopo",
        "created": datetime.now(UTC).strftime("%Y-%m-%d"),
        "rule": f"a place named like the route within {MAX_KM:g} km of the trailhead with terrain within "
        f"{MAX_HEIGHT_DIFF_M} m of the route's height, or the only one anywhere within {ANYWHERE_HEIGHT_DIFF_M} m",
        "routes": located,
    }
    args.output.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    matched = sum("unmatched" not in v for v in located.values())
    print(f"wrote {args.output}: {matched} of {len(located)} routes located", file=sys.stderr)


if __name__ == "__main__":
    main()
