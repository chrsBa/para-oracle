"""Scrape the Swiss hike & fly routes listed on hikeandfly.com/de-ch/pages/shared-routes.

Usage:
    python scrape_hikeandfly_routes.py [-o OUTDIR] [--delay SECONDS]

The list page groups route links by country ("Schweiz:", "Frankreich:", ...). Only the
"Schweiz" group is followed. Every route page has a short block of labelled fields
("Höhe: 4027m", "Beginn: Saas-Grund", ...), which is written to
OUTDIR/hikeandfly_routes_ch.json and .csv.
"""

import argparse
import csv
import html
import json
import re
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import urljoin

HERE = Path(__file__).resolve().parent
LIST_URL = "https://hikeandfly.com/de-ch/pages/shared-routes"
USER_AGENT = "para-launchsite-scraper/0.1 (personal research; polite, 1 request/s)"

# Page label -> output field; values ending in "_m" are parsed to metres.
FIELDS = {
    "Höhe": "height_m",
    "Beginn": "start",
    "Landung": "landing",
    "Startrichtung": "launch_direction",
    "Höhenunterschied Wanderung": "hike_gain_m",
    "Höhenunterschied Flug": "flight_gain_m",
    "Höhendifferenzflug": "flight_gain_m",  # spelling used on one page
}


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def strip_tags(fragment):
    text = re.sub(r"<br[^>]*>", "\n", fragment)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"[ \t\xa0]+", " ", html.unescape(text)).strip()


def main_content(page):
    """The page body between the <h1> title and the end of <main>."""
    start = page.find("main-page-title")
    end = page.find("</main>", start)
    return page[start:end if end > 0 else None]


def swiss_route_links(page):
    """(name, absolute url) of every link in the "Schweiz" group of the list page."""
    body = main_content(page)
    heads = [(m.start(), strip_tags(m.group(1))) for m in re.finditer(r"<strong>(.*?)</strong>", body, re.S)]
    for i, (pos, title) in enumerate(heads):
        if title.rstrip(":").strip() == "Schweiz":
            end = heads[i + 1][0] if i + 1 < len(heads) else len(body)
            links = re.findall(r'<a href="([^"]+)"[^>]*>(.*?)</a>', body[pos:end], re.S)
            # Some hrefs are relative ("buelen"); resolve them against the list page.
            return [(strip_tags(name), urljoin(LIST_URL, href)) for href, name in links]
    raise SystemExit("No 'Schweiz' section found on the list page; the layout may have changed.")


def metres(value):
    m = re.search(r"(\d[\d'’ ]*)\s*m\b", value)
    return int(re.sub(r"\D", "", m[1])) if m else None


def parse_route(page, name, url):
    body = main_content(page)
    route = {"name": name, "url": url}
    title = re.search(r"main-page-title[^>]*>(.*?)</h1>", body, re.S)
    if title:
        route["name"] = strip_tags(title[1]) or name
    # Work on the visible text: the markup varies (attributes, extra <span>s) between pages.
    text = strip_tags(re.sub(r"</?p[^>]*>", "\n", body.split("</h1>", 1)[-1]))
    for line in text.splitlines():
        line = line.strip()
        credit = re.match(r"📷\s*von\s*(.*)", line)
        if credit:
            route["photo_credit"] = re.sub(r"\s+", " ", credit[1]).strip()
            continue
        m = re.match(r"([^:]{2,40}?)\s*:\s*(.+)", line)
        if not m:
            continue
        key, value = FIELDS.get(m[1], m[1]), m[2].strip()
        if key.endswith("_m"):
            route[key] = metres(value)
            # Keep the original text when it isn't a single number, e.g. "1472m, 1811m".
            if route[key] is None or len(re.findall(r"\d+\s*m\b", value)) > 1:
                route[key + "_raw"] = value
        else:
            route[key] = value
    image = re.search(r'<img[^>]+src="([^"]+)"', body)
    if image:
        route["image_url"] = urljoin(url, html.unescape(image[1]))
    return route


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-o", "--outdir", type=Path, default=HERE / "output")
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between requests (default 1)")
    args = ap.parse_args()

    links = swiss_route_links(fetch(LIST_URL))
    print(f"{len(links)} Swiss routes listed")
    routes = []
    for i, (name, url) in enumerate(links, 1):
        # Use the Swiss-German version of every page (the list mixes /pages/ and /de-ch/pages/).
        url = re.sub(r"hikeandfly\.com/(?:[a-z]{2}(?:-[a-z]{2})?/)?pages/", "hikeandfly.com/de-ch/pages/", url)
        try:
            routes.append(parse_route(fetch(url), name, url))
        except Exception as e:  # keep going; report at the end
            print(f"error: {name} ({url}): {e}", file=sys.stderr)
            routes.append({"name": name, "url": url, "error": str(e)})
        print(f"  [{i}/{len(links)}] {name}")
        time.sleep(args.delay)

    args.outdir.mkdir(parents=True, exist_ok=True)
    (args.outdir / "hikeandfly_routes_ch.json").write_text(json.dumps(routes, ensure_ascii=False, indent=2))
    fields = list(dict.fromkeys(k for r in routes for k in r))
    with open(args.outdir / "hikeandfly_routes_ch.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(routes)
    failed = sum(1 for r in routes if "error" in r)
    print(f"{len(routes) - failed} routes scraped, {failed} failed -> {args.outdir}/hikeandfly_routes_ch.*")


if __name__ == "__main__":
    main()
