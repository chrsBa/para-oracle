"""Airspace for a day: the SHV/FSVL airspace data and the day's DABS, through the root script
airspace_briefing.py, which holds the parsing and the ceiling logic (the corpus uses it too).

- **Static airspace:** SHV/FSVL airspace API v2 (GeoJSON): CTR, TMA, CTA, R and D areas, glider
  sectors, airfields, and the SHV wildlife agreements. The script caches the files in `cache/`
  for 7 days; if the SHV doesn't answer, the old file is used (`stale_ok`).
- **DABS** (Daily Airspace Bulletin Switzerland): which DABS-activated areas are active when, and
  other NOTAM activities. Published for today and, from about 16:00, for tomorrow; for later days
  the DABS areas have "status unknown". The script caches the PDF for 1 h.
- **Terrain** (swisstopo height service) for limits above ground, and BAFU wildlife zones at a point.

The ceiling at a point (`summary.ceiling`) is the lowest floor of an always-active controlled or
restricted airspace overhead; HX, MIL ON and DABS areas lower it only at times
(`conditional_ceilings`). Not an official briefing: only AIP, DABS and NOTAM are binding.

SHV/FSVL data is "all rights reserved": written consent is needed before any public demo
(docs/project/data-sources.md §1).
"""

import asyncio
import importlib.util
import math
import re
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from datetime import time as dt_time
from typing import Any

from .settings import REPO_ROOT
from .wind import SWISS

SCRIPT = REPO_ROOT / "airspace_briefing.py"

# Switzerland plus a margin: the SHV data covers Swiss airspace only.
SOUTH, NORTH, WEST, EAST = 45.7, 47.9, 5.8, 10.6
MAX_DAYS_AHEAD = 5
"""Like the wind tools: the static airspace doesn't run out, but a trip further ahead is unlikely."""
DABS_SECONDS = 600
"""How long a parsed DABS is kept in memory; the script's file cache (1 h) sits behind it."""
AIRSPACE_SECONDS = 3600
"""How long a day's airspace index is kept; the SHV file behind it is refreshed every 7 days."""
INFO_CHARS = 400
"""Longer remarks are cut for the agent: some airfields carry whole paragraphs."""
SOURCE = "Airspace: SHV/FSVL airspace data (© SHV-FSVL); DABS: skybriefing.com / SHV DABS archive; terrain: © swisstopo"
DISCLAIMER = "This briefing may be incomplete or even incorrect. The user is responsible to verify all presented information. All liability is disclaimed."


def _load_script() -> Any:
    """The repo root's airspace_briefing.py, imported by path (it is a script, not a package)."""
    spec = importlib.util.spec_from_file_location("airspace_briefing", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules["airspace_briefing"] = module
    spec.loader.exec_module(module)
    return module


ab = _load_script()


class AirspaceUnavailable(Exception):
    """The data can't be had now; the message says why, for the agent and the map to pass on."""


def check_point(latitude: float, longitude: float) -> None:
    if not (SOUTH <= latitude <= NORTH and WEST <= longitude <= EAST):
        raise ValueError(f"{latitude}, {longitude} lies outside Switzerland; the airspace data covers Switzerland only")


def check_day(day: date, now: datetime | None = None) -> None:
    today = (now or datetime.now(SWISS)).astimezone(SWISS).date()
    if not today <= day <= today + timedelta(days=MAX_DAYS_AHEAD):
        raise ValueError(f"date must be from {today} to {today + timedelta(days=MAX_DAYS_AHEAD)}")


def floor_of(lower: dict[str, Any]) -> dict[str, Any]:
    """An SHV lower limit as numbers for the map: `m` the floor in metres above sea level where it
    is known everywhere (0 from the ground, flight levels by standard atmosphere), and `agl_m` a
    height above ground that can lift it ("1150 m AMSL or 300 m AGL, whichever is higher")."""
    system = lower.get("Metric") or lower.get("Imperial") or {}
    amsl: list[float] = []
    agl: list[float] = []
    for key in ("Alt", "Alt2"):
        alt = system.get(key)
        if not alt or alt["Type"] == "NOTAM":
            continue
        if alt["Type"].endswith("AGL"):
            agl.append(alt["Altitude"] * (ab.FT if alt["Type"].startswith("ft") else 1))
        else:
            amsl.append(ab.alt_to_m(alt, None))
    if amsl:
        return {"m": round(max(amsl)), "agl_m": round(max(agl)) if agl else None}
    if agl and max(agl) == 0:
        return {"m": 0, "agl_m": None}
    return {"m": None, "agl_m": round(max(agl)) if agl else None}


def map_category(props: dict[str, Any], limiting: str | None, hits: list) -> str:
    """How the map draws an airspace: `always` (limits the height all day), `dabs_active` (active
    per the day's DABS), `conditional` (HX, MIL ON, or a DABS area whose status is unknown),
    `radio` (FIZ/RMZ), `inactive` (a DABS area the DABS doesn't activate) or `info`."""
    if hits:
        return "dabs_active"
    if limiting == "always":
        return "always"
    if limiting is not None:
        return "conditional"
    if props.get("DABS") and not props.get("Informational") and not props.get("InactiveByAgreement"):
        return "inactive"
    if props["ASType"] in ab.RADIO_ONLY:
        return "radio"
    return "info"


def _compact(value: Any) -> Any:
    """Drops empty fields and cuts long remarks, so the agent's answer stays small."""
    if isinstance(value, dict):
        return {k: _compact(v) for k, v in value.items() if v not in (None, [], {}, "")}
    if isinstance(value, list):
        return [_compact(v) for v in value]
    if isinstance(value, str) and len(value) > INFO_CHARS:
        return value[:INFO_CHARS].rstrip() + " …"
    return value


def utc_windows(times_utc: list[str], day: date) -> list[list[str]]:
    """DABS times ("1300 - 1500", UTC on the DABS day) as [start, end] ISO instants; an end at or
    before the start (2400, or past midnight) falls on the next day."""
    out = []
    for window in times_utc:
        start, end = (
            datetime.combine(day, dt_time(0), timezone.utc) + timedelta(hours=int(t[:2]), minutes=int(t[2:]))
            for t in window.split(" - ")
        )
        if end <= start:
            end += timedelta(days=1)
        out.append([start.isoformat(), end.isoformat()])
    return out


NEAR_KM = 5.0
"""Airspace and DABS items within this distance of a proposed launch are named: team assumption
(2026-11-07), the radius of the airspace corpus. A thermal or a glide easily covers it."""
LOW_CEILING_M = 500
"""A ceiling less than this above the launch gets a warning: team heuristic (2026-11-07), not
reviewed by an experienced pilot."""
NEAR_FLOOR_MARGIN_M = 1000
"""Nearby airspaces are named when their floor lies less than this above the launch (or is
GND, or depends on the ground there): team heuristic (2026-11-07)."""
NATIONWIDE_KM = 100
"""DABS items with a larger radius cover (nearly) all of Switzerland: named once per result."""


def _warning(level: str, text: str) -> dict[str, str]:
    """level: "danger" (no flying there without a clearance, now or at times the pilot must
    check), "caution" (a limit the pilot must check or keep below) or "info"."""
    return {"level": level, "text": text}


def _floor(r: dict[str, Any]) -> str:
    """The published floor without its imperial twin: "1850 m AMSL", "GND", "FL130"."""
    return re.sub(r" \([^)]*\)", "", r["lower"]["text"])


def _when(r: dict[str, Any]) -> str:
    if r.get("dabs"):
        return f"active per DABS {r['limiting']}"
    if r["limiting"] == "when active (HX)":
        return "HX: may be activated at any time, ask by radio"
    if r["limiting"] == "when MIL ON":
        return "during military flights (MIL ON)"
    if r["limiting"] == "when activated by DABS":
        return "DABS area of unknown status: no DABS for this day yet, check it on the day"
    return "always active"


def site_airspace(
    aspace: Any, dabs: dict[str, Any] | None, day: date, latitude: float, longitude: float, launch_m: int | None
) -> dict[str, Any]:
    """The ceiling over a launch and the airspace warnings for it and its surroundings (NEAR_KM),
    from the cached SHV data and the day's DABS only (no HTTP): `launch_m` (the poster's
    altitude) stands in for the terrain, for limits above ground. All rules are in code:
    a warning for every DABS activation over or near the launch, for being inside an airspace,
    a ceiling less than LOW_CEILING_M above the launch, and limits less than NEAR_FLOOR_MARGIN_M
    above it; higher limits that apply only at times stay as numbers (`conditional_ceilings`)."""
    e, n = ab.wgs84_to_lv95(longitude, latitude)
    pt = ab.Point(e, n)
    overhead, nearby = [], []
    for props, geom, inside, dist in aspace.query("airspaces", pt, NEAR_KM * 1000):
        rec = ab.describe(props, geom, pt, inside, dist, launch_m, dabs, day)
        (overhead if inside else nearby).append(rec)

    def vs_launch(m: int | None) -> str:
        if launch_m is None or m is None:
            return ""
        d = m - launch_m
        return f", {d} m above the launch" if d > 0 else f", {-d} m below the launch" if d < 0 else ", at launch height"

    def close(m: int | None) -> bool:
        """A floor that matters near the launch: unknown, or less than the margin above it."""
        return m is None or launch_m is None or m < launch_m + NEAR_FLOOR_MARGIN_M

    warnings: list[dict[str, str]] = []
    always = [r for r in overhead if r["limiting"] == "always" and r["lower"]["m"] is not None]
    ceiling = min(always, key=lambda r: r["lower"]["m"], default=None)
    if ceiling and launch_m is not None and ceiling["lower"]["m"] <= launch_m:
        warnings.append(_warning("danger", f"Launch inside {ceiling['name']} (from {_floor(ceiling)}, always "
                                 "active): no flying without a clearance."))
    elif ceiling and launch_m is not None and ceiling["lower"]["m"] - launch_m < LOW_CEILING_M:
        warnings.append(_warning("caution", f"Low ceiling: {ceiling['name']} from {_floor(ceiling)}"
                                 f"{vs_launch(ceiling['lower']['m'])}."))

    conditional = []
    for r in overhead:
        low = r["lower"]["m"]
        above_ceiling = ceiling is not None and low is not None and low >= ceiling["lower"]["m"]
        if r.get("dabs"):
            # Every DABS activation over the launch is named; it is a danger where it lowers the ceiling.
            note = f" (above the ceiling of {ceiling['name']})" if above_ceiling else ""
            warnings.append(_warning("caution" if above_ceiling else "danger",
                                     f"{r['name']} over the launch from {_floor(r)}{vs_launch(low)}{note}: {_when(r)}."))
            continue
        if r["limiting"] in (None, "always") or above_ceiling:
            if r["type"] in ab.RADIO_ONLY:
                warnings.append(_warning("caution", f"{r['name']} over the launch: radio contact required."))
            continue
        if close(low):
            inside = r["lower"]["text"] == "GND" or (launch_m is not None and low is not None and low <= launch_m)
            level = "danger" if inside else "caution"
            warnings.append(_warning(level, f"{r['name']} over the launch from {_floor(r)}{vs_launch(low)}: {_when(r)}."))
        elif low is not None:
            conditional.append({"m": low, "by": r["name"], "when": r["limiting"]})

    seen = {r["name"] for r in overhead}
    for r in sorted(nearby, key=lambda r: r["distance_km"]):
        if r["name"] in seen or (r["limiting"] is None and r["type"] not in ab.RADIO_ONLY):
            continue
        if not (r.get("dabs") or r["lower"]["text"] == "GND" or close(r["lower"]["m"])):
            continue
        seen.add(r["name"])
        warnings.append(_warning("caution", f"{r['name']} ({r['type_name']}) {r['distance_km']} km {r['direction']} "
                                 f"of the launch, from {_floor(r)}: {_when(r)}."))

    if dabs and not dabs.get("error"):
        # DABS items of an area in the SHV data are covered by its polygon above; the DABS circle
        # around it is much larger than the area.
        areas = {d for f in aspace.layers["airspaces"][0] for d in ab.designators(f["properties"]["Name"])}
        for it in dabs["items"]:
            if it["id"].replace("-", "") in areas or it["radius_km"] > NATIONWIDE_KM:
                continue
            ce, cn = ab.wgs84_to_lv95(it["lon"], it["lat"])
            d_km = max(0.0, math.hypot(ce - e, cn - n) / 1000 - it["radius_km"])
            if d_km <= NEAR_KM:
                where = "over the launch" if d_km == 0 else f"{d_km:.1f} km from the launch"
                level = "danger" if d_km == 0 else "caution"
                warnings.append(_warning(level, f"DABS {it['notam'] or it['id']} {where}, "
                                         f"{', '.join(ab.local_times(it['times_utc'], day))}, {it['lower']}-{it['upper']}: "
                                         f"{_compact(it['text'])}"))

    for props, geom, inside, dist in aspace.query("wildlife", pt, NEAR_KM * 1000):
        where = "launch inside" if inside else f"{dist / 1000:.1f} km away"
        info = " ".join((props.get("AdditionalInfos") or "").split())[:160]
        warnings.append(_warning("info", f"Wildlife agreement {props['Name']} ({where})" + (f": {info}" if info else "")))

    out: dict[str, Any] = {}
    if ceiling:
        out["ceiling_m"] = ceiling["lower"]["m"]
        out["ceiling_by"] = ceiling["name"]
    else:
        out["ceiling"] = "none in the data (no always-active controlled or restricted airspace overhead)"
    if conditional:
        out["conditional_ceilings"] = sorted(conditional, key=lambda c: c["m"])
    out["warnings"] = warnings
    if launch_m is None:
        out["note"] = "launch altitude unknown: limits above ground could not be converted"
    return out


def dabs_source(dabs: dict[str, Any]) -> dict[str, Any]:
    return {k: dabs.get(k) for k in ("date", "version", "generated_utc", "url", "error")}


@dataclass
class _Kept:
    value: Any
    at: float


class AirspaceStore:
    """One airspace index and one DABS per day, kept in memory; the script's blocking HTTP and
    PDF parsing run in threads."""

    def __init__(self, clock=time.monotonic) -> None:
        self.clock = clock
        self._airspace: dict[date, _Kept] = {}
        self._dabs: dict[date, _Kept] = {}
        self._lock = asyncio.Lock()

    async def airspace(self, day: date) -> Any:
        async with self._lock:
            kept = self._airspace.get(day)
            if kept is None or self.clock() - kept.at > AIRSPACE_SECONDS:
                try:
                    value = await asyncio.to_thread(ab.Airspace, date=day, stale_ok=True)
                except Exception as error:
                    raise AirspaceUnavailable(f"The SHV/FSVL airspace data is unavailable: {error}") from None
                kept = self._airspace[day] = _Kept(value, self.clock())
            return kept.value

    async def dabs(self, day: date) -> dict[str, Any]:
        """The parsed DABS, or a dict whose `error` says why there is none (never raises)."""
        async with self._lock:
            kept = self._dabs.get(day)
            if kept is None or self.clock() - kept.at > DABS_SECONDS:
                kept = self._dabs[day] = _Kept(await asyncio.to_thread(ab.dabs_for, day), self.clock())
            return kept.value

    async def briefing(self, latitude: float, longitude: float, day: date, radius_km: float) -> dict[str, Any]:
        check_point(latitude, longitude)
        aspace = await self.airspace(day)
        dabs = await self.dabs(day)
        b = await asyncio.to_thread(
            ab.brief, latitude, longitude, aspace=aspace, radius_km=radius_km, dabs=dabs, ground=True
        )
        b["query"].pop("lv95", None)
        if b["query"]["terrain_m"] is None:
            b["query"]["terrain_note"] = "terrain height unknown, so limits above ground could not be converted"
        return _compact({**b, "source": SOURCE, "disclaimer": DISCLAIMER})

    async def ceilings(self, points: list[tuple[str, float, float]], day: date) -> dict[str, Any]:
        """Per point only the ceilings and the airspaces from the ground nearby, without ground zones."""
        for _, latitude, longitude in points:
            check_point(latitude, longitude)
        aspace = await self.airspace(day)
        dabs = await self.dabs(day)

        def one(name: str, latitude: float, longitude: float) -> dict[str, Any]:
            b = ab.brief(latitude, longitude, aspace=aspace, radius_km=2.0, dabs=dabs, ground=False, name=name)
            return {
                "name": name,
                "latitude": latitude,
                "longitude": longitude,
                "terrain_m": b["query"]["terrain_m"],
                **b["summary"],
                # Within 2 km and from the ground: a launch next to a CTR is worth naming. Nearby is
                # sorted by distance, so the first of an airspace's parts is the closest.
                "from_ground_within_2_km": list(
                    {
                        r["name"]: {"name": r["name"], "status": r["status"], "distance_km": r["distance_km"]}
                        for r in reversed(b["nearby"])
                        if r["lower"]["text"] == "GND" and r["type"] not in ab.NON_LIMITING
                    }.values()
                )[::-1],
            }

        semaphore = asyncio.Semaphore(8)  # the swisstopo height service, one call per point

        async def guarded(point: tuple[str, float, float]) -> dict[str, Any]:
            async with semaphore:
                return await asyncio.to_thread(one, *point)

        results = await asyncio.gather(*(guarded(p) for p in points))
        return _compact(
            {
                "date": day.isoformat(),
                "points": results,
                "sources": {**aspace.sources, "dabs": dabs_source(dabs)},
                "source": SOURCE,
                "disclaimer": DISCLAIMER,
            }
        )

    async def dabs_day(self, day: date) -> dict[str, Any]:
        """The day's DABS activations with Swiss local times, for the agent."""
        dabs = await self.dabs(day)
        items = [
            {
                "id": it["id"],
                "notam": it["notam"],
                "times": ab.local_times(it["times_utc"], day),
                "times_utc": it["times_utc"],
                "lower": it["lower"],
                "upper": it["upper"],
                "centre": [it["lat"], it["lon"]],
                "radius_km": it["radius_km"],
                "nationwide": it["radius_km"] > 100,
                "new_or_changed": it["new"],
                "text": it["text"],
            }
            for it in dabs.get("items", [])
        ]
        return _compact(
            {
                "date": day.isoformat(),
                "dabs": dabs_source(dabs),
                "activations": items,
                "count": len(items),
                "source": SOURCE,
                "disclaimer": DISCLAIMER,
            }
        )

    async def launch_warnings(
        self, launches: list[tuple[str, float, float, float | None]], day: date
    ) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
        """`site_airspace` per launch (id, latitude, longitude, altitude), and what applies to all:
        the DABS used (or why there is none) and its nationwide items."""
        aspace = await self.airspace(day)
        dabs = await self.dabs(day)

        def run() -> dict[str, dict[str, Any]]:
            return {
                i: site_airspace(aspace, dabs, day, lat, lon, None if alt is None else round(alt))
                for i, lat, lon, alt in launches
            }

        per_launch = await asyncio.to_thread(run)
        common: dict[str, Any] = {
            "checked": f"airspace over each proposed launch and within {NEAR_KM:g} km, from the SHV/FSVL "
            "airspace data and the day's DABS",
            "dabs": dabs_source(dabs),
            "sources": aspace.sources,
        }
        if dabs.get("error"):
            common["dabs_missing"] = (
                "No DABS for this day yet (published for today and, from about 16:00, tomorrow): "
                "DABS areas are listed as 'when activated by DABS'; check the DABS on the day."
            )
        nationwide = [
            f"{it['notam'] or it['id']} {', '.join(ab.local_times(it['times_utc'], day))}, "
            f"{it['lower']}-{it['upper']}: {_compact(it['text'])}"
            for it in dabs.get("items", [])
            if it["radius_km"] > NATIONWIDE_KM
        ]
        if nationwide:
            common["dabs_nationwide"] = nationwide
        return per_launch, _compact(common)

    async def layer(self, day: date) -> dict[str, Any]:
        """All airspaces and wildlife zones valid on the day as GeoJSON for the map, with each
        floor in numbers and its status from the day's DABS. Lowest floors last, so drawn on top."""
        aspace = await self.airspace(day)
        dabs = await self.dabs(day)
        features = []
        for feature in aspace.layers["airspaces"][0]:
            p = feature["properties"]
            status, limiting, hits = ab.status_of(p, dabs, day)
            floor = floor_of(p["Lower"])
            features.append(
                {
                    "type": "Feature",
                    "geometry": _rounded(feature["geometry"]),
                    "properties": _compact(
                        {
                            "kind": "airspace",
                            "name": p["Name"],
                            "type": p["ASType"],
                            "type_name": ab.TYPE_NAMES.get(p["ASType"], p["ASType"]),
                            "lower": ab.limit(p["Lower"], None)["text"],
                            "upper": ab.limit(p["Upper"], None)["text"],
                            "floor_m": floor["m"],
                            "floor_agl_m": floor["agl_m"],
                            "category": map_category(p, limiting, hits),
                            "status": status,
                            "dabs_times": [w for it in hits for w in ab.local_times(it["times_utc"], day)],
                            "dabs_windows": [w for it in hits for w in utc_windows(it["times_utc"], day)],
                            "frequency": p.get("Frequency"),
                            "callsign": p.get("Callsign"),
                            "info": (p.get("AdditionalInfos") or "").strip(),
                        }
                    ),
                }
            )
        for feature in aspace.layers["wildlife"][0]:
            p = feature["properties"]
            features.append(
                {
                    "type": "Feature",
                    "geometry": _rounded(feature["geometry"]),
                    "properties": _compact(
                        {
                            "kind": "wildlife",
                            "name": p["Name"],
                            "type": p["ASType"],
                            "type_name": "Wildlife protection (SHV agreement)",
                            "lower": ab.limit(p["Lower"], None)["text"],
                            "upper": ab.limit(p["Upper"], None)["text"],
                            "category": "wildlife",
                            "info": (p.get("AdditionalInfos") or "").strip(),
                        }
                    ),
                }
            )
        # Highest floors first: MapLibre draws later features on top, so the lowest floor shows.
        features.sort(key=lambda f: -(f["properties"].get("floor_m") if f["properties"].get("floor_m") is not None else -1))
        for index, feature in enumerate(features):
            feature["id"] = index
        return {
            "date": day.isoformat(),
            # Activations counts NOTAM activities too, which have no polygon on the map.
            "dabs": {**dabs_source(dabs), "activations": len(dabs.get("items", []))},
            "sources": aspace.sources,
            "source": SOURCE,
            "features": {"type": "FeatureCollection", "features": features},
        }


def _rounded(geometry: dict[str, Any]) -> dict[str, Any]:
    """Coordinates to 5 decimals (~1 m), which keeps the layer small."""

    def walk(coords: Any) -> Any:
        if coords and isinstance(coords[0], (int, float)):
            return [round(c, 5) for c in coords]
        return [walk(c) for c in coords]

    return {"type": geometry["type"], "coordinates": walk(geometry["coordinates"])}
