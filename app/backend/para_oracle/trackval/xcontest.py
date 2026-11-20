"""Flights from XContest daily-score pages that a team member saved in the browser.

XContest has no public API. Its robots.txt disallows query URLs and track downloads, and the flight list is
loaded by JavaScript, so this module never fetches anything: someone opens the day's list in a browser,
saves it ("Save page as…, HTML only", or "Web page, complete") into evaluation/track-validation/raw/xcontest/
(gitignored), and `ingest-xcontest` reads the file. A CSV with the columns date, time, launch[, km, glider]
works too, for lists copied by hand.

Pilot names are read only to build a flight id hash and are never stored.

The HTML parser looks for XContest's table classes (a.plt pilot, a.lau launch, td.km) and falls back to
column headers. CHECK IT AGAINST A REAL SAVED PAGE before trusting counts: the classes are from memory of
the site, not from a page saved for this project.
"""

import csv
import hashlib
import re
from datetime import date, datetime, time, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

from .schema import Flight

SWISS = ZoneInfo("Europe/Zurich")
START = re.compile(r"(\d{2})\.(\d{2})\.(\d{2,4})\s+(\d{1,2}):(\d{2})(?:.*?UTC\s*([+-])(\d{1,2}):?(\d{2}))?", re.S)
KM = re.compile(r"(\d+(?:[.,]\d+)?)\s*km", re.I)
HEADER_KEYS = {
    "launch": ("launch", "takeoff", "take-off", "startplatz", "décollage", "decollo"),
    "pilot": ("pilot", "pilote"),
    "start": ("start", "time", "zeit", "heure"),
    "km": ("km", "distance", "length", "länge"),
}


class _Cell:
    def __init__(self) -> None:
        self.text: list[str] = []
        self.tagged: dict[str, list[str]] = {}  # class name -> texts of elements carrying it
        self.classes: list[str] = []


class _TableParser(HTMLParser):
    """Collects every table row as cells, keeping the text of class-tagged elements inside each cell."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[tuple[str, list[_Cell]]] = []  # ("th"|"td" row kind, cells)
        self._row: list[_Cell] | None = None
        self._kind = "td"
        self._cell: _Cell | None = None
        self._open: list[tuple[str, list[str]]] = []  # tag stack inside the current cell

    def handle_starttag(self, tag, attrs):
        classes = (dict(attrs).get("class") or "").split()
        if tag == "tr":
            self._row, self._kind = [], "td"
        elif tag in ("td", "th") and self._row is not None:
            self._cell, self._open = _Cell(), []
            self._cell.classes = classes
            self._kind = tag
        elif self._cell is not None:
            self._open.append((tag, classes))
            for c in classes:
                self._cell.tagged.setdefault(c, []).append("")
            if tag in ("div", "span", "em", "br") and self._cell.text:
                self._cell.text.append(" ")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(self._cell)
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append((self._kind, self._row))
            self._row = None
        elif self._cell is not None and self._open:
            self._open.pop()

    def handle_data(self, data):
        if self._cell is None:
            return
        self._cell.text.append(data)
        for _, classes in self._open:
            for c in classes:
                self._cell.tagged[c][-1] += data


def _text(cell: _Cell) -> str:
    return " ".join("".join(cell.text).split())


def _tagged(cells: list[_Cell], cls: str) -> str | None:
    for cell in cells:
        if cls in cell.tagged:
            text = " ".join(cell.tagged[cls][0].split())
            if text:
                return text
    return None


def _parse_start(text: str) -> tuple[date, time] | None:
    m = START.search(text)
    if not m:
        return None
    day, month, year, hour, minute, sign, off_h, off_m = m.groups()
    year = int(year) + (2000 if len(year) == 2 else 0)
    naive = datetime(year, int(month), int(day), int(hour), int(minute))
    if sign:
        offset = timedelta(hours=int(off_h), minutes=int(off_m)) * (1 if sign == "+" else -1)
        local = naive.replace(tzinfo=timezone(offset)).astimezone(SWISS)
    else:
        local = naive  # no offset printed: assume the page already shows Swiss time
    return local.date(), local.time().replace(second=0, microsecond=0)


def _flight_id(*parts: object) -> str:
    return hashlib.sha256("|".join(str(p) for p in ("xcontest", *parts)).encode()).hexdigest()[:16]


def _km(text: str | None) -> float | None:
    if not text:
        return None
    m = KM.search(text) or re.search(r"(\d+(?:[.,]\d+)?)", text)
    return float(m.group(1).replace(",", ".")) if m else None


def parse_saved_page(html: str) -> list[Flight]:
    parser = _TableParser()
    parser.feed(html)
    columns: dict[str, int] = {}
    flights: list[Flight] = []
    for kind, cells in parser.rows:
        if kind == "th":
            heads = [_text(c).lower() for c in cells]
            columns = {
                key: i for key, words in HEADER_KEYS.items() for i, h in enumerate(heads) if any(w in h for w in words)
            }
            continue

        def column(key: str) -> str | None:
            i = columns.get(key)
            return _text(cells[i]) if i is not None and i < len(cells) else None

        launch = _tagged(cells, "lau") or column("launch")
        start = None
        for text in [column("start")] + [_text(c) for c in cells]:
            if text and (start := _parse_start(text)):
                break
        if not launch or not start:
            continue  # not a flight row (paging, ads, totals)
        pilot = _tagged(cells, "plt") or column("pilot") or ""
        km_cell = next((_text(c) for c in cells if "km" in c.classes), None) or column("km")
        glider = next((c for cell in cells for c in cell.tagged if c.startswith("cat-")), None)
        day, takeoff = start
        flights.append(
            Flight(
                flight_id=_flight_id(pilot, day, takeoff, launch),
                source="xcontest-saved",
                date=day,
                takeoff_time=takeoff,
                launch_name=launch,
                distance_km=_km(km_cell),
                glider_class=glider,
            )
        )
    return flights


def parse_csv(path: Path) -> list[Flight]:
    """Hand-copied lists: columns date (YYYY-MM-DD), time (HH:MM, Swiss), launch, and optionally km and glider."""
    flights = []
    with path.open(newline="", encoding="utf-8") as f:
        for i, row in enumerate(csv.DictReader(f)):
            day = date.fromisoformat(row["date"].strip())
            takeoff = time.fromisoformat(row["time"].strip()) if row.get("time") else None
            flights.append(
                Flight(
                    flight_id=_flight_id(path.name, i, day, takeoff, row["launch"]),
                    source="xcontest-saved",
                    date=day,
                    takeoff_time=takeoff,
                    launch_name=row["launch"].strip(),
                    distance_km=_km(row.get("km")),
                    glider_class=(row.get("glider") or "").strip() or None,
                )
            )
    return flights


def read_file(path: Path) -> list[Flight]:
    if path.suffix.lower() == ".csv":
        return parse_csv(path)
    return parse_saved_page(path.read_text(encoding="utf-8", errors="replace"))
