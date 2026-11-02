"""Writes the wind layer's Switzerland mask: the 0.1° lattice points within 10 km of Switzerland.

Usage (from app/backend):
    uv run python scripts/build_wind_mask.py [-o para_oracle/data/wind_mask_ch10km.json]

The base wind grid fetches these points on every refresh, on top of the 0.2° lattice over the
whole map, so the mask decides most of that grid's cost (see wind.py). Run it once; the output
is committed and the backend reads it at import, without network.

Source: swisstopo's national border (swissBOUNDARIES3D, layer
ch.swisstopo.swissboundaries3d-land-flaeche.fill) from api3.geo.admin.ch, © swisstopo.
"""

import argparse
import json
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import shape

BORDER_URL = (
    "https://api3.geo.admin.ch/rest/services/api/MapServer/"
    "ch.swisstopo.swissboundaries3d-land-flaeche.fill/CH?geometryFormat=geojson&sr=4326"
)
USER_AGENT = "para-oracle/0.1"
BUFFER_M = 10_000
# Must match para_oracle/wind.py: 0.025° units, the 0.1° lattice, and the grid's bbox.
UNITS_PER_DEGREE = 40
STEP = 4
LAT_RANGE = (1832, 1912)  # 45.8° to 47.8°
LON_RANGE = (232, 424)  # 5.8° to 10.6°
DEFAULT_OUTPUT = Path(__file__).resolve().parents[1] / "para_oracle" / "data" / "wind_mask_ch10km.json"


def wgs84_to_lv95(lon, lat):
    """WGS84 -> Swiss LV95 (swisstopo approximation, ~1 m), as in airspace_briefing.py.
    A metric CRS, so the 10 km buffer is 10 km everywhere; no pyproj needed."""
    p = (lat * 3600 - 169028.66) / 10000
    l = (lon * 3600 - 26782.5) / 10000
    e = 2600072.37 + 211455.93 * l - 10938.51 * l * p - 0.36 * l * p**2 - 44.54 * l**3
    n = 1200147.07 + 308807.95 * p + 3745.25 * l**2 + 76.63 * p**2 - 194.56 * l**2 * p + 119.79 * p**3
    return e, n


def fetch_border() -> dict:
    request = urllib.request.Request(BORDER_URL, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)["feature"]["geometry"]


def mask_points(border: dict) -> list[list[int]]:
    """[lat_u, lon_u] of the 0.1° lattice points inside the buffered border, south to north,
    then west to east; only points inside the grid's bbox."""
    lv95 = shapely.transform(shape(border), lambda xy: np.column_stack(wgs84_to_lv95(xy[:, 0], xy[:, 1])))
    area = lv95.buffer(BUFFER_M)
    shapely.prepare(area)
    points = []
    for lat_u in range(LAT_RANGE[0], LAT_RANGE[1] + 1, STEP):
        for lon_u in range(LON_RANGE[0], LON_RANGE[1] + 1, STEP):
            if shapely.contains_xy(area, *wgs84_to_lv95(lon_u / UNITS_PER_DEGREE, lat_u / UNITS_PER_DEGREE)):
                points.append([lat_u, lon_u])
    return points


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT, help="JSON file to write")
    args = parser.parse_args()
    points = mask_points(fetch_border())
    body = {
        "source": f"swisstopo swissBOUNDARIES3D national border ({BORDER_URL}), buffered by {BUFFER_M} m in LV95",
        "copyright": "© swisstopo",
        "created": datetime.now(UTC).date().isoformat(),
        "units_per_degree": UNITS_PER_DEGREE,
        "step": STEP,
        "points": points,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # One point per line: small diffs when the border or the buffer changes.
    lines = ",\n".join(f"  {json.dumps(point)}" for point in points)
    header = json.dumps({k: v for k, v in body.items() if k != "points"}, ensure_ascii=False, indent=2)
    args.output.write_text(f'{header[:-2]},\n  "points": [\n{lines}\n  ]\n}}\n', encoding="utf-8")
    print(f"{len(points)} points within {BUFFER_M / 1000:g} km of Switzerland -> {args.output}")


if __name__ == "__main__":
    main()
