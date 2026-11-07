"""Writes each launch site's canton, district and municipality, for the agent's region search.

Usage (from app/backend):
    uv run python scripts/build_site_regions.py [-o para_oracle/data/site_regions.json]

One point query per launch with coordinates (~190) against swisstopo's boundaries; run it again
when output/sites.json changes. The output is committed and the backend reads it at startup,
without network.

Source: swissBOUNDARIES3D (layers ch.swisstopo.swissboundaries3d-{kanton,bezirk,gemeinde}-flaeche.fill)
from api3.geo.admin.ch, current boundaries, © swisstopo.
"""

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from para_oracle.launch_sites import load_sites  # noqa: E402
from para_oracle.settings import REPO_ROOT  # noqa: E402

IDENTIFY_URL = "https://api3.geo.admin.ch/rest/services/api/MapServer/identify"
LAYERS = {
    "canton": "ch.swisstopo.swissboundaries3d-kanton-flaeche.fill",
    "district": "ch.swisstopo.swissboundaries3d-bezirk-flaeche.fill",
    "municipality": "ch.swisstopo.swissboundaries3d-gemeinde-flaeche.fill",
}
USER_AGENT = "para-oracle/0.1"
PAUSE_SECONDS = 0.2
"""Between queries, to stay gentle with the free service."""
DEFAULT_OUTPUT = BACKEND / "para_oracle" / "data" / "site_regions.json"


def identify(lat: float, lon: float, year: int) -> dict[str, str | None]:
    query = urllib.parse.urlencode(
        {
            "geometry": f"{lon},{lat}",
            "geometryType": "esriGeometryPoint",
            "sr": 4326,
            "layers": "all:" + ",".join(LAYERS.values()),
            "tolerance": 0,
            "returnGeometry": "false",
            "timeInstant": year,  # current municipalities only, not their history
        }
    )
    request = urllib.request.Request(f"{IDENTIFY_URL}?{query}", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        results = json.load(response)["results"]
    found: dict[str, str | None] = dict.fromkeys(LAYERS)
    for kind, layer in LAYERS.items():
        attributes = next((r["attributes"] for r in results if r["layerBodId"] == layer), None)
        if attributes:
            found[kind] = attributes.get("ak") or attributes.get("gemname") or attributes.get("name")
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--year", type=int, default=datetime.now(UTC).year - 1, help="boundary year (default: last year)")
    args = parser.parse_args()

    sites = [s for s in load_sites(REPO_ROOT / "output" / "sites.json") if s.lat is not None and s.lon is not None]
    regions = {}
    for i, site in enumerate(sites, 1):
        found = identify(site.lat, site.lon, args.year)
        if found["canton"] is None:
            print(f"warning: {site.id} lies in no canton ({site.lat}, {site.lon})", file=sys.stderr)
        regions[site.id] = found
        print(f"{i}/{len(sites)} {site.id}: {found}", file=sys.stderr)
        time.sleep(PAUSE_SECONDS)
    out = {
        "source": f"swissBOUNDARIES3D {args.year} via api3.geo.admin.ch, © swisstopo",
        "created": datetime.now(UTC).strftime("%Y-%m-%d"),
        "sites": regions,
    }
    args.output.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {len(regions)} launches to {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
