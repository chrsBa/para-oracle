"""Airspace briefing for a coordinate or for all launch/landing sites in output/sites.json.

Usage:
    python airspace_briefing.py point LAT LON [--date YYYY-MM-DD] [--radius-km 5] [--json]
    python airspace_briefing.py sites [--sites output/sites.json] [--dabs] [--date ...]

Data sources (cached in ./cache):
  * SHV/FSVL airspace API (https://airspace.shv-fsvl.ch/doc): CTR/TMA/CTA/R/D areas, glider
    sectors, airfields, with metric + imperial limits, HX/DABS flags, frequencies.
  * SHV/FSVL wildlife agreements (Wildschutzvereinbarungen, eagle nest zones).
  * DABS (Daily Airspace Bulletin Switzerland) PDF from skybriefing.com (today/tomorrow) or the
    SHV DABS archive (past dates). Tells which DABS-activated R/D areas are active when (UTC).
  * swisstopo height service (terrain elevation, for AGL limits) and BAFU wildlife reserves /
    Wildruhezonen via api3.geo.admin.ch (ground/landing restrictions).

`point` is the live query (includes DABS by default). `sites` writes the static RAG corpus:
output/airspace/briefings/*.md, output/airspace/sites_airspace.json and rag_chunks.jsonl. Daily
DABS activations are left out of the corpus unless --dabs is given, since they go stale.

Not an official briefing: only the official publications (AIP, DABS, NOTAM) are binding.
"""

import argparse
import datetime as dt
import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

import pdfplumber
from shapely import STRtree
from shapely.geometry import Point, shape
from shapely.ops import nearest_points, transform

HERE = Path(__file__).resolve().parent
CACHE = HERE / "cache"
UA = {"User-Agent": "para-oracle/0.1 (airspace briefing)"}
TZ = ZoneInfo("Europe/Zurich") if ZoneInfo else None

SHV_API = "https://airspace.shv-fsvl.ch/api/v2/geojson/"
SHV_MAX_AGE = 7 * 86400
DABS_MAX_AGE = 3600  # DABS for today is reissued at 09:00, 13:00, 16:00 LT
GEO_ADMIN = "https://api3.geo.admin.ch/rest/services"
GROUND_LAYERS = {
    "ch.bafu.wrz-wildruhezonen_portal": ("Wildruhezone", "wrz_name"),
    "ch.bafu.wrz-jagdbanngebiete_select": ("Wildtierschutzgebiet", "jb_name"),
}

FT = 0.3048
TYPE_NAMES = {
    "CTR": "Control zone", "TMA": "Terminal area", "CTA": "Control area", "AWY": "Airway",
    "FIZ": "Flight information zone", "RMZ": "Radio mandatory zone", "R": "Restricted area",
    "Q": "Danger area", "W": "Glider sector", "Airfield": "Airfield", "Heliport": "Heliport",
}
RADIO_ONLY = {"FIZ", "RMZ"}  # entry needs radio contact, not a clearance
NON_LIMITING = {"W", "Airfield", "Heliport"}  # informational unless stated otherwise


# ---------------------------------------------------------------- http + cache


def http_get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def cached(name, url, max_age, refresh=False, stale_ok=False):
    """Return (path, fetched_at) of url cached under CACHE/name, refetching when stale.

    With stale_ok, a failed refetch falls back to the old file (with a warning on stderr)."""
    path = CACHE / name
    if refresh or not path.exists() or time.time() - path.stat().st_mtime > max_age:
        CACHE.mkdir(exist_ok=True)
        try:
            data = http_get(url)
        except (OSError, urllib.error.URLError) as e:
            if not (stale_ok and path.exists()):
                raise
            print(f"warning: {url} failed ({e}); using the cached copy", file=sys.stderr)
            return path, dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)
    return path, dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc)


# ---------------------------------------------------------------- coordinates


def wgs84_to_lv95(lon, lat):
    """WGS84 -> Swiss LV95 (swisstopo approximation, ~1 m). Works on scalars and arrays."""
    p = (lat * 3600 - 169028.66) / 10000
    l = (lon * 3600 - 26782.5) / 10000
    e = 2600072.37 + 211455.93 * l - 10938.51 * l * p - 0.36 * l * p ** 2 - 44.54 * l ** 3
    n = (1200147.07 + 308807.95 * p + 3745.25 * l ** 2 + 76.63 * p ** 2
         - 194.56 * l ** 2 * p + 119.79 * p ** 3)
    return e, n


def to_lv95(geom):
    return transform(wgs84_to_lv95, geom)


def bearing(dx, dy):
    deg = math.degrees(math.atan2(dx, dy)) % 360
    return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][int((deg + 22.5) // 45) % 8]


def terrain_m(e, n):
    try:
        d = json.loads(http_get(f"{GEO_ADMIN}/height?easting={e:.0f}&northing={n:.0f}&sr=2056", 15))
        return round(float(d["height"]))
    except Exception:  # outside Switzerland or service down
        return None


def ground_zones(lat, lon):
    """BAFU Wildruhezonen / federal wildlife reserves at the point (access/landing rules)."""
    q = urllib.parse.urlencode({
        "geometryType": "esriGeometryPoint", "geometry": f"{lon},{lat}", "sr": 4326,
        "layers": "all:" + ",".join(GROUND_LAYERS), "tolerance": 0,
        "returnGeometry": "false", "lang": "de"})
    try:
        res = json.loads(http_get(f"{GEO_ADMIN}/api/MapServer/identify?{q}", 20))["results"]
    except Exception as e:
        return [{"error": f"ground zone lookup failed: {e}"}]
    zones = {}
    for r in res:
        kind, name_key = GROUND_LAYERS[r["layerBodId"]]
        a = r["attributes"]
        z = zones.setdefault((kind, a.get(name_key)), {
            "kind": kind, "name": a.get(name_key), "status": a.get("schutzs_de"),
            "period": a.get("schutzzeit"), "rules": []})
        rule = (a.get("best_de") or "").strip()
        if rule and rule not in z["rules"]:
            z["rules"].append(rule)
    return list(zones.values())


# ---------------------------------------------------------------- altitudes


def alt_to_m(a, ground):
    """One SHV altitude {"Type": "m QNH", "Altitude": 1850} -> metres AMSL (None if unknown)."""
    t, v = a["Type"], a["Altitude"]
    if t == "NOTAM":
        return None
    if t == "FL":
        return v * 100 * FT
    unit, ref = t.split()
    m = v * FT if unit == "ft" else v
    if ref == "AGL":
        return None if ground is None else m + ground
    return m  # QNH, or STD (pressure altitude; ~AMSL in standard atmosphere)


def alt_text(a):
    t, v = a["Type"], a["Altitude"]
    if t == "NOTAM":
        return "by NOTAM"
    if t == "FL":
        return f"FL{v:03d}"
    if v == 0 and t.endswith("AGL"):
        return "GND"
    unit, ref = t.split()
    return f"{v} {unit} {'AMSL' if ref == 'QNH' else ref}"


def limit(obj, ground):
    """SHV Upper/Lower object -> {"m": metres AMSL at this point, "text": ...}.

    Alt2 ("1850 m AMSL or 300 m AGL") means whichever is higher. Metric values are the ones
    from the glider chart; imperial ones are only used when no metric value is published.
    """
    sys_ = obj.get("Metric") or obj.get("Imperial") or {}
    alts = [sys_[k] for k in ("Alt", "Alt2") if k in sys_]
    vals = [alt_to_m(a, ground) for a in alts]
    m = None if not vals or None in vals else round(max(vals))
    text = " or ".join(alt_text(a) for a in alts)
    imp = obj.get("Imperial") if obj.get("Metric") else None
    if imp and "Alt" in imp:
        imp_t = " or ".join(alt_text(imp[k]) for k in ("Alt", "Alt2") if k in imp)
        if imp_t != text and "GND" not in imp_t:
            text += f" ({imp_t})"
    if len(alts) > 1:
        text += ", whichever is higher"
    return {"m": m, "text": text}


# ---------------------------------------------------------------- DABS


DABS_ROW = re.compile(
    r"^(?P<new>!\s*)?(?P<id>\S+)\s+(?P<times>(?:\d{4} - \d{4}\s+)+)"
    r"(?P<lower>GND|SFC|FL\s?\d+|\d+m / \d+ft)\s+(?P<upper>UNL|FL\s?\d+|\d+m / \d+ft)\s+"
    r"(?P<lat>\d{6}[NS])\s+(?P<lon>\d{7}[EW])\s+(?P<rkm>[\d.]+)KM / [\d.]+NM\s*(?P<text>.*?)\s*!?$")
NOTAM_NR = re.compile(r"^(?:!\s*)?([A-Z]\d{4}/\d{2})\b\s*(.*?)\s*!?$")
DABS_HEAD = re.compile(r"DABS Date: (\d{4} \w{3} \d{2})")
DABS_VERSION = re.compile(r"Version (\d+) - generated: ([\d.]+ [\d:]+) UTC")


def dms(s):
    deg_len = 2 if s[-1] in "NS" else 3
    d, m, sec = int(s[:deg_len]), int(s[deg_len:deg_len + 2]), int(s[deg_len + 2:-1])
    v = d + m / 60 + sec / 3600
    return -v if s[-1] in "SW" else v


def parse_dabs(path):
    out = {"date": None, "version": None, "generated_utc": None, "items": []}
    cur = None
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            if m := DABS_HEAD.search(text):
                out["date"] = dt.datetime.strptime(m[1].title(), "%Y %b %d").date().isoformat()
            if m := DABS_VERSION.search(text):
                out["version"], out["generated_utc"] = int(m[1]), m[2]
            in_table = False
            for line in text.splitlines():
                line = line.strip()
                # "Activities not shown on the DABS Chart Side" heads a second table: without
                # it, the header lines would be appended to the last row's text.
                if line.startswith(("Page ", "For detailed", "! New or changed", "Activities not shown")):
                    in_table, cur = False, None
                    continue
                if m := DABS_ROW.match(line):
                    in_table = True
                    lat, lon = dms(m["lat"]), dms(m["lon"])
                    cur = {
                        "id": m["id"], "new": bool(m["new"]),
                        "times_utc": re.findall(r"\d{4} - \d{4}", m["times"]),
                        "lower": m["lower"], "upper": m["upper"],
                        "lat": round(lat, 5), "lon": round(lon, 5), "radius_km": float(m["rkm"]),
                        "notam": m["id"] if NOTAM_NR.match(m["id"]) else None, "text": m["text"],
                    }
                    out["items"].append(cur)
                elif in_table and cur:
                    if (m := NOTAM_NR.match(line)) and not cur["notam"]:
                        cur["notam"], rest = m[1], m[2]
                    else:
                        rest = line.strip("! ")
                    if rest:
                        cur["text"] = f"{cur['text']} {rest}".strip()
    return out


def dabs_for(date, refresh=False):
    """Fetch + parse the DABS for date; returns dict with "error" set on failure."""
    today = dt.datetime.now(TZ).date() if TZ else dt.date.today()
    try:
        if date == today:
            path, _ = cached(f"dabs-{date}.pdf", "https://www.skybriefing.com/o/dabs?today",
                             DABS_MAX_AGE, refresh)
            url = "https://www.skybriefing.com/o/dabs?today"
        elif date == today + dt.timedelta(days=1):
            url = "https://www.skybriefing.com/o/dabs?tomorrow"
            path, _ = cached(f"dabs-{date}.pdf", url, DABS_MAX_AGE, refresh)
        elif date < today:
            # Archive keeps every version of the day; the highest one is the final one.
            path = CACHE / f"dabs-{date}.pdf"
            url = None
            if refresh or not path.exists():
                base = f"https://airspace.shv-fsvl.ch/dabs-archive/{date:%y%m%d}/"
                data = None
                for n in range(1, 20):
                    try:
                        data, url = http_get(base + str(n)), base + str(n)
                    except urllib.error.HTTPError:
                        break
                if data is None:
                    raise RuntimeError("not in DABS archive")
                CACHE.mkdir(exist_ok=True)
                path.write_bytes(data)
        else:
            raise RuntimeError("DABS is only published for today and tomorrow")
        d = parse_dabs(path)
        d["url"] = url
        if d["date"] is None:
            d["error"] = f"no DABS for {date} yet (tomorrow's is published at about 16:00 LT)"
        if d["date"] != date.isoformat():
            d.setdefault("error", f"DABS file is for {d['date']}, not {date} (tomorrow's is published at 16:00 LT)")
            if date >= today:
                path.unlink(missing_ok=True)  # else the wrong file would be served for DABS_MAX_AGE
        return d
    except Exception as e:
        return {"date": date.isoformat(), "error": f"DABS unavailable: {e}", "items": []}


def local_times(times_utc, date):
    if not TZ:
        return [f"{t} UTC" for t in times_utc]
    out = []
    for t in times_utc:
        a, b = (dt.datetime.combine(date, dt.time(int(x[:2]) % 24, int(x[2:])), dt.timezone.utc)
                .astimezone(TZ).strftime("%H:%M") for x in t.split(" - "))
        out.append(f"{a}–{b} LT")
    return out


# ---------------------------------------------------------------- airspace model


DESIGNATOR = re.compile(r"\bLS-?([RD])(\d+[A-Z]*)\b")


def designators(name):
    """'LSR39B BRISEN' / 'LS-R31 Emmen' / 'TMA/LSR70AT ...' -> {'LSR39B'}"""
    return {f"LS{k}{n}" for k, n in DESIGNATOR.findall(name.upper())}


def valid_on(props, date):
    ranges = props.get("Validity")
    if not ranges:
        return True
    d = date.isoformat()
    return any((r["ValidFrom"] or "0000") <= d <= (r["ValidTo"] or "9999") for r in ranges)


class Airspace:
    def __init__(self, refresh=False, date=None, stale_ok=False):
        self.date = date or (dt.datetime.now(TZ).date() if TZ else dt.date.today())
        self.sources = {}
        self.layers = {}
        for kind in ("airspaces", "wildlife"):
            path, fetched = cached(f"shv-{kind}.json", SHV_API + kind, SHV_MAX_AGE, refresh, stale_ok)
            feats = [f for f in json.loads(path.read_text())["features"]
                     if valid_on(f["properties"], self.date)]
            geoms = [to_lv95(shape(f["geometry"])) for f in feats]
            self.layers[kind] = (feats, geoms, STRtree(geoms))
            self.sources[f"shv_{kind}"] = {"url": SHV_API + kind,
                                           "fetched_utc": fetched.isoformat(timespec="minutes"),
                                           "features": len(feats)}

    def query(self, kind, pt, radius_m):
        feats, geoms, tree = self.layers[kind]
        for i in tree.query(pt.buffer(radius_m)):
            g = geoms[i]
            inside = g.covers(pt)
            dist = 0 if inside else g.distance(pt)
            if dist <= radius_m:
                yield feats[i]["properties"], g, inside, dist


def status_of(p, dabs, date):
    """-> (status text, limiting, dabs hits). limiting: None, "always" or the condition under
    which the airspace limits the ceiling (HX, DABS time windows)."""
    if p.get("Informational"):
        return "informational only", None, []
    if p.get("InactiveByAgreement"):
        return "replaced by local agreement (check site rules)", None, []
    if p["ASType"] == "W":
        return "glider sector: when active, raises the TMA floor (weekends/holidays, see chart)", None, []
    if p.get("DABS"):
        if dabs is None:
            return "DABS-activated: check the DABS", "when activated by DABS", []
        if dabs.get("error"):
            return f"DABS-activated, status unknown ({dabs['error']})", "when activated by DABS", []
        ids = designators(p["Name"])
        hits = [it for it in dabs["items"] if it["id"].replace("-", "") in ids]
        if not hits:
            return f"not active on {date} according to DABS v{dabs.get('version')}", None, []
        wins = ", ".join(w for it in hits for w in local_times(it["times_utc"], date))
        return f"ACTIVE per DABS {wins}", wins, hits
    if p.get("HX"):
        return "HX: may be activated at any time, ask by radio", "when active (HX)", []
    if "MIL ON" in p["Name"].upper():
        return "active during military flight operations (MIL ON)", "when MIL ON", []
    if p["ASType"] in RADIO_ONLY:
        return "radio contact required", None, []
    if p["ASType"] in NON_LIMITING:
        return "active", None, []
    return "active", "always", []


def describe(p, g, pt, inside, dist, ground, dabs, date):
    status, limiting, hits = status_of(p, dabs, date)
    rec = {
        "name": p["Name"], "type": p["ASType"], "type_name": TYPE_NAMES.get(p["ASType"], p["ASType"]),
        "class": p.get("ASClass"),
        "lower": limit(p["Lower"], ground if inside else None),
        "upper": limit(p["Upper"], ground if inside else None),
        "status": status, "limiting": limiting,
        "frequency": p.get("Frequency"), "callsign": p.get("Callsign"),
        "info": (p.get("AdditionalInfos") or "").strip() or None,
    }
    if p.get("InactiveType"):
        rec["inactive_type"] = TYPE_NAMES.get(p["InactiveType"], p["InactiveType"])
    if hits:
        rec["dabs"] = [{k: h[k] for k in ("id", "notam", "times_utc", "lower", "upper", "text")}
                       for h in hits]
    if not inside:
        a, b = nearest_points(pt, g)
        rec["distance_km"] = round(dist / 1000, 1)
        rec["direction"] = bearing(b.x - a.x, b.y - a.y)
    return rec


def brief(lat, lon, *, aspace, radius_km=5.0, dabs="auto", ground=True, name=None):
    """Structured airspace briefing for one point. dabs: "auto" (fetch), None (skip) or a parsed DABS."""
    date = aspace.date
    if dabs == "auto":
        dabs = dabs_for(date)
    e, n = wgs84_to_lv95(lon, lat)
    pt = Point(e, n)
    elev = terrain_m(e, n)
    radius_m = radius_km * 1000

    overhead, nearby = [], []
    for p, g, inside, dist in aspace.query("airspaces", pt, radius_m):
        rec = describe(p, g, pt, inside, dist, elev, dabs, date)
        (overhead if inside else nearby).append(rec)
    overhead.sort(key=lambda r: (r["lower"]["m"] is None, r["lower"]["m"] or 0))
    nearby.sort(key=lambda r: r["distance_km"])

    wildlife = []
    for p, g, inside, dist in aspace.query("wildlife", pt, radius_m):
        w = {"name": p["Name"], "type": p["ASType"],
             "lower": limit(p["Lower"], elev if inside else None),
             "upper": limit(p["Upper"], elev if inside else None),
             "info": (p.get("AdditionalInfos") or "").strip() or None, "inside": inside}
        if not inside:
            w["distance_km"] = round(dist / 1000, 1)
        wildlife.append(w)
    wildlife.sort(key=lambda w: w.get("distance_km", 0))

    # DABS items that aren't one of the AIP areas above (NOTAM areas, firings, obstacles),
    # described only as centre + radius.
    notams = []
    if dabs and not dabs.get("error"):
        known = {r_["id"] for rec in overhead + nearby for r_ in rec.get("dabs", [])}
        all_ids = {d for f in aspace.layers["airspaces"][0] for d in designators(f["properties"]["Name"])}
        for it in dabs["items"]:
            if it["id"] in known or it["id"].replace("-", "") in all_ids:
                continue
            ce, cn = wgs84_to_lv95(it["lon"], it["lat"])
            d_km = max(0.0, math.hypot(ce - e, cn - n) / 1000 - it["radius_km"])
            if d_km <= radius_km:
                notams.append({**{k: it[k] for k in ("id", "notam", "lower", "upper", "radius_km", "text")},
                               "times": local_times(it["times_utc"], date),
                               "distance_km": round(d_km, 1), "nationwide": it["radius_km"] > 100})

    # Permanent ceiling = lowest floor of an always-active limiting airspace. HX and DABS
    # airspaces lower it only at times; they're listed when below the permanent ceiling.
    def floor(r):
        return {"m": r["lower"]["m"], "text": r["lower"]["text"], "by": r["name"]}

    ceiling = min((floor(r) for r in overhead if r["limiting"] == "always" and r["lower"]["m"] is not None),
                  key=lambda c: c["m"], default=None)
    conditional = sorted(
        ({**floor(r), "when": r["limiting"]} for r in overhead
         if r["limiting"] not in (None, "always") and r["lower"]["m"] is not None
         and (ceiling is None or r["lower"]["m"] < ceiling["m"])),
        key=lambda c: c["m"])
    return {
        "query": {"name": name, "lat": lat, "lon": lon, "lv95": [round(e), round(n)],
                  "terrain_m": elev, "date": date.isoformat(), "radius_km": radius_km},
        "summary": {
            "ceiling": ceiling, "conditional_ceilings": conditional,
            "radio_required": [r["name"] for r in overhead if r["type"] in RADIO_ONLY],
            "dabs_active_overhead": [r["name"] for r in overhead if r.get("dabs")],
        },
        "overhead": overhead, "nearby": nearby, "dabs_other": notams, "wildlife": wildlife,
        "ground_zones": ground_zones(lat, lon) if ground else None,
        "sources": {**aspace.sources, "dabs": None if dabs is None else
                    {k: dabs.get(k) for k in ("date", "version", "generated_utc", "url", "error")}},
    }


# ---------------------------------------------------------------- rendering


def fmt_m(m):
    return "?" if m is None else f"{m:,} m".replace(",", "'")


def contact(r):
    return " ".join(x for x in (r.get("callsign"), r.get("frequency")) if x) or "–"


def to_markdown(b, heading=None):
    q, s = b["query"], b["summary"]
    title = heading or q["name"] or "{:.4f}, {:.4f}".format(q["lat"], q["lon"])
    lines = [f"# Airspace briefing – {title}", ""]
    terrain = f"terrain {fmt_m(q['terrain_m'])}" if q["terrain_m"] is not None else "terrain unknown"
    lines.append(f"Position {q['lat']:.4f} N {q['lon']:.4f} E (LV95 {q['lv95'][0]} / {q['lv95'][1]}), "
                 f"{terrain}. Date {q['date']}.")
    d = b["sources"]["dabs"]
    if d is None:
        lines.append("Daily activations (DABS) not included: check the DABS for the day of flight.")
    elif d.get("error"):
        lines.append(f"**DABS: {d['error']}**")
    else:
        lines.append(f"DABS {d['date']} version {d['version']} (generated {d['generated_utc']} UTC).")
    lines.append("")

    c, terrain_m = s["ceiling"], q["terrain_m"]
    if c:
        lines.append(f"**Max. altitude without clearance: {fmt_m(c['m'])} AMSL** "
                     f"({c['by']}, lower limit {c['text']}).")
    else:
        lines.append("**No permanently active controlled or restricted airspace overhead in the dataset** "
                     "(class E/G per chart; VMC minima apply).")
    for k in s["conditional_ceilings"]:
        lines.append(f"- {k['when']}: **{fmt_m(k['m'])} AMSL** ({k['by']}, lower limit {k['text']})")
    for k in ([c] if c else []) + s["conditional_ceilings"]:
        if terrain_m is not None and k["m"] <= terrain_m:
            when = "" if k is c else f" {k['when']}"
            lines.append(f"The position is **inside {k['by']} from the ground up**{when}: "
                         "no entry without clearance.")
    if s["radio_required"]:
        lines.append(f"Radio contact required: {', '.join(s['radio_required'])}.")
    lines.append("")

    def table(rows, with_dist):
        hdr = "| Airspace | Type | From | To | Status | Contact |" if not with_dist else \
              "| Airspace | Dist. | Type | From | To | Status | Contact |"
        out = [hdr, "|" + "---|" * (hdr.count("|") - 1)]
        for r in rows:
            typ = r["type_name"] + (f" ({r['class']})" if r["class"] else "")
            cells = [r["name"]]
            if with_dist:
                cells.append(f"{r['distance_km']} km {r['direction']}")
            low = r["lower"]["text"] + (f" ≈ {fmt_m(r['lower']['m'])}" if r["lower"]["m"] is not None
                                        and not r["lower"]["text"].startswith(("GND", f"{r['lower']['m']} m"))
                                        else "")
            cells += [typ, low, r["upper"]["text"], r["status"], contact(r)]
            out.append("| " + " | ".join(c.replace("|", "/") for c in cells) + " |")
        return out

    lines += ["## Airspaces overhead", ""]
    lines += table(b["overhead"], False) if b["overhead"] else ["None in dataset."]
    lines.append("")
    infos = dict.fromkeys((r["name"], " ".join(r["info"].split())) for r in b["overhead"] if r["info"])
    for name, info in infos:
        lines.append(f"- *{name}*: {info}")
    if infos:
        lines.append("")

    lines += [f"## Within {b['query']['radius_km']:g} km", ""]
    lines += table(b["nearby"], True) if b["nearby"] else ["None."]
    lines.append("")

    if b["dabs_other"]:
        lines += ["## Other DABS / NOTAM activities", ""]
        for t in b["dabs_other"]:
            where = "nationwide" if t["nationwide"] else (
                "at this position" if t["distance_km"] == 0 else f"{t['distance_km']} km away")
            lines.append(f"- **{t['notam'] or t['id']}** {', '.join(t['times'])}, {t['lower']}–{t['upper']}, "
                         f"{where}: {t['text']}")
        lines.append("")

    if b["wildlife"]:
        lines += ["## Wildlife protection (SHV agreements)", ""]
        for w in b["wildlife"]:
            where = "position inside" if w["inside"] else f"{w['distance_km']} km away"
            lines.append(f"- **{w['name']}** ({w['type']}, {where}), {w['lower']['text']} to "
                         f"{w['upper']['text']}" + (f": {' '.join(w['info'].split())}" if w["info"] else ""))
        lines.append("")

    gz = b["ground_zones"]
    if gz:
        lines += ["## Ground restrictions at this position (BAFU)", ""]
        for z in gz:
            if "error" in z:
                lines.append(f"- {z['error']}")
                continue
            period = f", {z['period']}" if z.get("period") and z["period"].strip() else ""
            lines.append(f"- **{z['name']}** ({z['kind']}, {z['status']}{period}): {'; '.join(z['rules'])}")
        lines.append("")

    src = b["sources"]
    lines += ["---", f"Sources: SHV/FSVL airspace data (fetched {src['shv_airspaces']['fetched_utc']}), "
              "DABS/skybriefing, swisstopo, BAFU. Not an official briefing: only AIP, DABS and NOTAM "
              "are binding. FL converted with standard atmosphere."]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- sites corpus


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:80]


def run_sites(args):
    data = json.loads(args.sites.read_text())
    aspace = Airspace(refresh=args.refresh, date=args.date)
    dabs = dabs_for(aspace.date, args.refresh) if args.dabs else None
    jobs = [(area, kind, site) for area in data for kind in ("startplaetze", "landeplaetze")
            for site in area[kind] if site.get("lat") is not None]
    skipped = sum(1 for a in data for k in ("startplaetze", "landeplaetze") for s in a[k]
                  if s.get("lat") is None)

    def work(job):
        area, kind, site = job
        b = brief(site["lat"], site["lon"], aspace=aspace, radius_km=args.radius_km,
                  dabs=dabs, name=site.get("name"))
        b["query"].update(fluggebiet=area.get("fluggebiet"), source=area["source"], kind=kind)
        return job, b

    outdir = args.outdir / "airspace"
    (outdir / "briefings").mkdir(parents=True, exist_ok=True)
    results, chunks = [], []
    with ThreadPoolExecutor(8) as ex:
        for (area, kind, site), b in ex.map(work, jobs):
            label = "Startplatz" if kind == "startplaetze" else "Landeplatz"
            title = f"{area.get('fluggebiet') or area['source']} – {label} {site.get('name')}"
            md = to_markdown(b, title)
            sid = slug(f"{area['source'].rsplit('.', 1)[0]}-{kind}-{site.get('name')}")
            (outdir / "briefings" / f"{sid}.md").write_text(md)
            results.append(b)
            chunks.append({"id": sid, "text": md, "metadata": {
                "fluggebiet": area.get("fluggebiet"), "site": site.get("name"), "kind": kind,
                "lat": site["lat"], "lon": site["lon"], "terrain_m": b["query"]["terrain_m"],
                "ceiling_m": (b["summary"]["ceiling"] or {}).get("m"),
                "conditional_ceilings": b["summary"]["conditional_ceilings"],
                "airspaces": [r["name"] for r in b["overhead"] + b["nearby"]],
                "date": b["query"]["date"] if dabs else None, "source": area["source"]}})
    (outdir / "sites_airspace.json").write_text(json.dumps(results, ensure_ascii=False, indent=1))
    with open(outdir / "rag_chunks.jsonl", "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"{len(results)} sites briefed ({skipped} without coordinates skipped) -> {outdir}/")


def run_point(args):
    aspace = Airspace(refresh=args.refresh, date=args.date)
    dabs = None if args.no_dabs else dabs_for(aspace.date, args.refresh)
    b = brief(args.lat, args.lon, aspace=aspace, radius_km=args.radius_km, dabs=dabs, name=args.name)
    print(json.dumps(b, ensure_ascii=False, indent=1) if args.json else to_markdown(b))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--date", type=dt.date.fromisoformat, default=None,
                        help="day of flight (default: today, Europe/Zurich)")
    common.add_argument("--radius-km", type=float, default=5.0, help="'nearby' radius (default 5)")
    common.add_argument("--refresh", action="store_true", help="ignore cached SHV/DABS data")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("point", parents=[common], help="briefing for one WGS84 coordinate")
    p.add_argument("lat", type=float)
    p.add_argument("lon", type=float)
    p.add_argument("--name")
    p.add_argument("--no-dabs", action="store_true", help="skip the daily airspace bulletin")
    p.add_argument("--json", action="store_true", help="print structured JSON instead of Markdown")
    p.set_defaults(func=run_point)

    s = sub.add_parser("sites", parents=[common], help="brief all sites from sites.json (RAG corpus)")
    s.add_argument("--sites", type=Path, default=HERE / "output" / "sites.json")
    s.add_argument("-o", "--outdir", type=Path, default=HERE / "output")
    s.add_argument("--dabs", action="store_true", help="include the DABS of --date (corpus goes stale)")
    s.set_defaults(func=run_sites)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
