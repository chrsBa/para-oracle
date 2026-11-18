"""Splits each hike & fly route's photo into the photos it is made of, for the launch cards.

Usage (from app/backend):
    uv run python scripts/build_hikeandfly_photos.py [-o para_oracle/data/hikeandfly_photos.json]

hikeandfly.com shows one wide image per route (output/hikeandfly_routes_ch.json, `image_url`;
10,000 × 2,000 px on 2026-11-18): a collage of three to five photos side by side, separated by
white gutters. Per route this downloads a smaller copy (Shopify's CDN scales by `width=`), finds
the gutters (columns almost entirely white, at most MAX_GUTTER of the width) and writes the
panels as fractions of the image's width, with the image's aspect ratio. Images without gutters
come out as one panel. Review the printed table; a photo with a white sky or fog could split
wrongly.

Source: hikeandfly.com route pages (scrape_hikeandfly_routes.py); the photos belong to their
photographers, credited in `photo_credit`.
"""

import argparse
import io
import json
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from PIL import Image

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from para_oracle.launch_sites import scaled_image_url  # noqa: E402
from para_oracle.settings import REPO_ROOT  # noqa: E402

USER_AGENT = "para-oracle/0.1"
SAMPLE_WIDTH = 1500
"""The width of the copy that is analysed, px."""
WHITE = 235
"""A pixel is white when each channel is at least this."""
WHITE_SHARE = 0.97
"""A column is gutter when at least this share of its pixels are white."""
MAX_GUTTER = 0.025
"""A white run wider than this share of the width is part of a photo (snow, fog), not a gutter."""
MIN_PANEL = 0.04
"""Narrower runs between gutters are dropped as slivers."""


def fetch_image(url: str) -> Image.Image:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return Image.open(io.BytesIO(response.read())).convert("RGB")


def panels(image: Image.Image) -> list[list[float]]:
    """The photos in a collage as [left, right] fractions of the width, left to right."""
    width, height = image.size
    pixels = image.load()
    white = []
    for x in range(width):
        count = sum(1 for y in range(height) if min(pixels[x, y]) >= WHITE)
        white.append(count >= WHITE_SHARE * height)
    # Runs of white columns narrow enough to be gutters; the image's own edges count as gutters.
    gutter = [False] * width
    x = 0
    while x < width:
        if not white[x]:
            x += 1
            continue
        end = x
        while end < width and white[end]:
            end += 1
        if end - x <= MAX_GUTTER * width or x == 0 or end == width:
            for i in range(x, end):
                gutter[i] = True
        x = end
    out = []
    x = 0
    while x < width:
        if gutter[x]:
            x += 1
            continue
        end = x
        while end < width and not gutter[end]:
            end += 1
        if end - x >= MIN_PANEL * width:
            out.append([round(x / width, 4), round(end / width, 4)])
        x = end
    return out or [[0.0, 1.0]]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--routes", type=Path, default=REPO_ROOT / "output" / "hikeandfly_routes_ch.json")
    parser.add_argument("-o", "--out", type=Path, default=BACKEND / "para_oracle" / "data" / "hikeandfly_photos.json")
    parser.add_argument("--delay", type=float, default=0.5, help="seconds between downloads (default 0.5)")
    args = parser.parse_args()

    routes = json.loads(args.routes.read_text(encoding="utf-8"))
    photos = {}
    for route in routes:
        url = route.get("image_url")
        if not url:
            continue
        try:
            image = fetch_image(scaled_image_url(url, SAMPLE_WIDTH))
        except (OSError, ValueError) as error:
            print(f"warning: {route['name']}: {error}", file=sys.stderr)
            continue
        found = panels(image)
        photos[url] = {"aspect": round(image.size[0] / image.size[1], 4), "panels": found}
        print(f"{route['name']:<28} {len(found)} panels  " + " ".join(f"{a:.3f}-{b:.3f}" for a, b in found))
        time.sleep(args.delay)

    args.out.write_text(
        json.dumps(
            {
                "source": "hikeandfly.com route photos, split at their white gutters",
                "created": datetime.now(UTC).date().isoformat(),
                "photos": photos,
            },
            ensure_ascii=False,
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"{len(photos)} photos -> {args.out}")


if __name__ == "__main__":
    main()
