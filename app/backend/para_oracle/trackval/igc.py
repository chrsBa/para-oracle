"""Flights from IGC track files (pilots' own logs, shared with consent).

Takeoff and landing are found from ground speed: the flight starts at the first fix after which the pilot
covers at least TAKEOFF_SPEED on average over WINDOW_S, and ends at the last such fix. Walking up a hike & fly
route stays well below that.
"""

import hashlib
import re
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .schema import Flight
from .sites import haversine_m

UTC_ZONE = ZoneInfo("UTC")
SWISS = ZoneInfo("Europe/Zurich")
TAKEOFF_SPEED = 5.0  # m/s, ~18 km/h; a team heuristic
WINDOW_S = 30

DATE_RECORD = re.compile(r"^HFDTE(?:DATE:)?(\d{2})(\d{2})(\d{2})")
B_RECORD = re.compile(r"^B(\d{2})(\d{2})(\d{2})(\d{2})(\d{5})([NS])(\d{3})(\d{5})([EW])")


def parse_fixes(text: str) -> list[tuple[datetime, float, float]]:
    """(UTC time, lat, lon) of every B record. Times roll over midnight UTC."""
    day = None
    fixes = []
    for line in text.splitlines():
        if day is None and (m := DATE_RECORD.match(line)):
            dd, mm, yy = m.groups()
            day = date(2000 + int(yy), int(mm), int(dd))
        elif (m := B_RECORD.match(line)) and day is not None:
            hh, mi, ss, lat_d, lat_m, ns, lon_d, lon_m, ew = m.groups()
            lat = (int(lat_d) + int(lat_m) / 60000) * (1 if ns == "N" else -1)
            lon = (int(lon_d) + int(lon_m) / 60000) * (1 if ew == "E" else -1)
            t = datetime(day.year, day.month, day.day, int(hh), int(mi), int(ss), tzinfo=UTC_ZONE)
            if fixes and t < fixes[-1][0] - timedelta(hours=12):
                t += timedelta(days=1)
            fixes.append((t, lat, lon))
    return fixes


def _flying(fixes: list[tuple[datetime, float, float]]) -> list[bool]:
    """For each fix: is the average speed over the next WINDOW_S at least TAKEOFF_SPEED?"""
    result = []
    j = 0
    for i, (t, lat, lon) in enumerate(fixes):
        j = max(j, i)
        while j < len(fixes) - 1 and (fixes[j][0] - t).total_seconds() < WINDOW_S:
            j += 1
        dt = (fixes[j][0] - t).total_seconds()
        result.append(dt > 0 and haversine_m(lat, lon, fixes[j][1], fixes[j][2]) / dt >= TAKEOFF_SPEED)
    return result


def parse_igc(text: str, name: str = "") -> Flight | None:
    fixes = parse_fixes(text)
    flying = _flying(fixes)
    if not any(flying):
        return None
    start = flying.index(True)
    end = len(flying) - 1 - flying[::-1].index(True)
    t0, lat, lon = fixes[start]
    t1 = fixes[min(end + 1, len(fixes) - 1)][0]
    local = t0.astimezone(SWISS)
    return Flight(
        flight_id=hashlib.sha256(f"igc|{name}|{t0.isoformat()}|{lat:.5f}|{lon:.5f}".encode()).hexdigest()[:16],
        source="igc",
        date=local.date(),
        takeoff_time=time(local.hour, local.minute),
        takeoff_lat=round(lat, 5),
        takeoff_lon=round(lon, 5),
        duration_min=round((t1 - t0).total_seconds() / 60, 1),
    )


def read_file(path: Path) -> Flight | None:
    # The file name often holds the pilot's name: it goes into the hash only.
    return parse_igc(path.read_text(encoding="ascii", errors="replace"), path.name)
