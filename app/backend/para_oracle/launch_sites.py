"""Launch sites from the SHV/FSVL posters (`output/sites.json`) with their wind sectors in degrees.

Each launch's `wind` text ("SW-W", "SO–SW", "W NW N | O NO N", "Sud a sud-est; Süd bis Südost")
becomes sectors of the directions the wind may blow from (data-sources.md §13). The parse is
deterministic and refuses rather than guesses: a launch whose text it can't read for certain gets
`sectors = None` and a reason, and is never proposed.

The language trap: O, NO and SO are Ost, Nordost and Südost (E, NE, SE) in German but Ouest,
Nord-Ouest and Sud-Ouest (W, NW, SW) in French and Italian. Within a segment, other letters
decide: W next to O means German, E next to O means French or Italian. Without them the poster's
language decides, detected from its other text. When the two disagree, or neither is known, the
launch is left out. Bilingual texts ("W NW N | O NO N") must read the same in every part.

Rules (team assumptions, 2026-11-05; to be reviewed by an experienced pilot):
- A direction X covers X ± 22.5°; a range "A-B" covers A - 22.5° to B + 22.5°.
- A range takes the shorter way round: the posters write "SW-SO" and "SO-SW" for the same
  south-facing launch, and "O-N" for E to N. The shorter way is also the cautious reading. A range
  of exactly 180° ("SE - NW") is ambiguous and the launch is left out.
- "alle" is every direction. Free text the parser can't read goes through OVERRIDES, reviewed by
  hand; anything else unknown leaves the launch out.
"""

import json
import logging
import re
import unicodedata
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

HALF_WIDTH = 22.5
"""Degrees each side of a named direction (team assumption)."""

ENGLISH = {
    "N": 0.0, "NNE": 22.5, "NE": 45.0, "ENE": 67.5, "E": 90.0, "ESE": 112.5, "SE": 135.0, "SSE": 157.5,
    "S": 180.0, "SSW": 202.5, "SW": 225.0, "WSW": 247.5, "W": 270.0, "WNW": 292.5, "NW": 315.0, "NNW": 337.5,
}  # fmt: skip

OVERRIDES: dict[str, str | tuple[tuple[float, float], ...] | None] = {
    # Raw poster text -> the same in English abbreviations, clockwise sectors in degrees, or None (no
    # usable direction). Reviewed by hand against the poster text on 2026-11-05.
    "Alle Windrichtungen. Normalerweise ist Aufwind": "alle",
    "Alle ausser NW": ((337.5, 292.5),),  # all but NW (292.5-337.5)
    "schwachwindig": None,  # "light wind": no direction given
    "Nur bei Bise (Nordost) fliegbar. Vorsicht: Lee bei Ostwind!": "NE",
    "Bisenstartplatz, NNO-O www.meteoschweiz.ch (Uetliberg Turm)": "NNE-E",  # German poster
    "Bise NO-O": "NE-E",  # Bise is the north-easterly; German poster
    "Nordost, Bisenstartplatz": "NE",
    "NW-N und bei Talwind": "NW-N",  # "and with valley wind": no direction given for that
    "Talwind SW-NW": "SW-NW",
    "Nord-West Nicht bei Bise: Seitenwind": "NW",
    "Nord-West bis Nord-Ost Wind wird beim Startplatz kanalisiert, um liegende Wetterstationen prüfen": "NW-NE",
    "Nordost bis Ost. Achtung: Lee bei Wind aus nördlicher Richtung!": "NE-E",
    "Ost bis Südwest. Keinesfalls bei Nordwest bis Westwind (Leethermik mit Rotoren)": "E-SW",
    "E (+S Delta)": "E",  # S only for hang gliders
    "Parapente: E - S - SW / Delta S - SW": "E-S-SW",  # the paraglider part
    "Ost bis Süd Est à sud": "E-S",  # German and French for the same
    "Sud a sud sud-est; Süd bis Südsüdost": "S-SSE",
    "Sud-ovest a sud sud-ovest; Südwest bis Südsüdwest": "SW-SSW",
    "Süd-Ost bis Süd-West Sud-est à sud-ouest": "SE-SW",
    "NO – O (80 – 120 Grad)": ((80.0, 120.0),),  # the poster gives degrees
    "Ost oder West": "E, W",
}

# Full direction words in German, French and Italian: unambiguous, unlike the abbreviations.
_PART = {"nord": "N", "süd": "S", "sud": "S", "ost": "E", "est": "E", "west": "W", "ouest": "W", "ovest": "W"}
_WORD = re.compile(
    r"(nord|süd|sud)(?:-?(nord|süd|sud))?-?(ost|est|west|ouest|ovest)|(nord|süd|sud|ost|est|west|ouest|ovest)",
    re.IGNORECASE,
)
_TOKEN = re.compile(
    rf"(?P<word>{_WORD.pattern})(?![a-zà-ÿ])"
    r"|(?P<abbr>\b[NSEWO]{1,3}\b)"
    r"|(?P<range>\s*(?:[-–]|\bbis\b|\bà\b|\ba\b)\s*)"
    r"|(?P<list>\s*(?:[,/]|\bund\b|\boder\b|\bet\b)\s*|\s+)",
    re.IGNORECASE,
)
_SEGMENTS = re.compile(r"\s*[|;]\s*")
"""Bilingual parts: "W NW N | O NO N", "Sud a sud-est; Süd bis Südost"."""
_ALL = {"alle", "all", "tous", "toutes", "tutte"}


class Unclear(ValueError):
    """The wind text can't be read for certain; the message says why."""


@dataclass(frozen=True)
class Token:
    text: str
    """English abbreviation for a full word; the poster's abbreviation otherwise (may hold O)."""
    full_word: bool


def _tokens(segment: str) -> list[Token | str]:
    """Directions and separators ("range" or "list") of one segment; Unclear on anything else."""
    out: list[Token | str] = []
    pos = 0
    while pos < len(segment):
        match = _TOKEN.match(segment, pos)
        if not match or match.end() == pos:
            raise Unclear(f"can't read {segment[pos:]!r}")
        if match["word"]:
            word = _WORD.fullmatch(match["word"])
            parts = [p for p in word.groups() if p]
            out.append(Token("".join(_PART[p.lower()] for p in parts), True))
        elif match["abbr"]:
            if match["abbr"] != match["abbr"].upper():
                raise Unclear(f"can't read {match['abbr']!r}")
            out.append(Token(match["abbr"], False))
        elif match["range"]:
            out.append("range")
        elif out and out[-1] != "range":  # a list separator; "A - B" is a range, not a list
            out.append("list")
        pos = match.end()
    while out and isinstance(out[-1], str):
        out.pop()
    return out


def _o_readings(tokens: list[Token | str], poster_lang: str | None, bilingual: bool) -> list[str]:
    """What O means in this segment: ["E"], ["W"], or both when a bilingual text must decide."""
    abbrs = [t.text for t in tokens if isinstance(t, Token) and not t.full_word]
    if not any("O" in a for a in abbrs):
        return ["E"]  # no O: the reading doesn't matter
    has_w = any("W" in a for a in abbrs)
    has_e = any("E" in a for a in abbrs)
    if has_w and has_e:
        raise Unclear("O next to both E and W")
    by_letters = "E" if has_w else "W" if has_e else None
    by_poster = {"de": "E", "fr": "W", "it": "W"}.get(poster_lang or "")
    if bilingual and by_letters is None:
        return ["E", "W"]  # the other part of the text decides
    if by_letters and by_poster and by_letters != by_poster:
        raise Unclear(f"O reads as {by_letters} by the other letters but as {by_poster} by the poster's language")
    reading = by_letters or by_poster
    if reading is None:
        raise Unclear("O could be Ost (E) or Ouest (W), and the poster's language is unknown")
    return [reading]


def _degrees(abbr: str, o_means: str) -> float:
    english = abbr.replace("O", o_means)
    if english not in ENGLISH:
        raise Unclear(f"{abbr!r} is no compass direction")
    return ENGLISH[english]


def _chain_sector(directions: list[float]) -> tuple[float, float]:
    """The clockwise sector (from, to) of a direction or a range chain "A-B-C"."""
    if len(directions) == 1:
        d = directions[0]
        return (d - HALF_WIDTH) % 360, (d + HALF_WIDTH) % 360
    steps = [(b - a) % 360 for a, b in zip(directions, directions[1:])]
    if any(step in (0, 180) for step in steps):
        raise Unclear("a range of 0° or 180° has no shorter way round")
    clockwise = [step < 180 for step in steps]
    if len(set(clockwise)) > 1:
        raise Unclear("a range chain turns both ways")
    first, last = (directions[0], directions[-1]) if clockwise[0] else (directions[-1], directions[0])
    if sum(s if clockwise[0] else 360 - s for s in steps) >= 360 - 2 * HALF_WIDTH:
        raise Unclear("a range chain goes all the way round")
    return (first - HALF_WIDTH) % 360, (last + HALF_WIDTH) % 360


def _segment_sectors(tokens: list[Token | str], o_means: str) -> frozenset[tuple[float, float]]:
    sectors = set()
    chain: list[float] = []
    expect_direction = True
    for token in [*tokens, "list"]:
        if isinstance(token, Token):
            if not expect_direction:
                raise Unclear("two directions without a separator")
            chain.append(ENGLISH[token.text] if token.full_word else _degrees(token.text, o_means))
            expect_direction = False
        elif expect_direction:
            raise Unclear("a separator without a direction")
        else:
            if token == "list":
                sectors.add(_chain_sector(chain))
                chain = []
            expect_direction = True
    return frozenset(sectors)


def parse_wind(text: str | None, poster_lang: str | None, o_means: str | None = None) -> list[tuple[float, float]]:
    """The clockwise sectors (from_deg, to_deg) the wind may blow from; (0, 360) for every
    direction. Raises Unclear when the text can't be read for certain.

    `o_means` ("E" or "W") fixes what O stands for, for a source known to use one reading
    throughout, whatever other letters it mixes in (hikeandfly.com: "N, NE, O, SE, S")."""
    if text is None or not text.strip():
        raise Unclear("no wind directions on the poster")
    text = text.strip()
    if text in OVERRIDES:
        override = OVERRIDES[text]
        if override is None:
            raise Unclear("no wind direction given")
        if isinstance(override, tuple):
            return list(override)
        text, poster_lang = override, "en"
    if text.lower() in _ALL or text in ("360°", "360"):
        return [(0.0, 360.0)]
    segments = [s for s in _SEGMENTS.split(text) if s]
    bilingual = len(segments) > 1
    readings: list[set[frozenset[tuple[float, float]]]] = []
    for segment in segments:
        tokens = _tokens(segment)
        if not tokens:
            raise Unclear(f"no direction in {segment!r}")
        o_options = [o_means] if o_means else _o_readings(tokens, poster_lang, bilingual)
        readings.append({_segment_sectors(tokens, o) for o in o_options})
    common = set.intersection(*readings)
    if len(common) != 1:
        raise Unclear("the parts of the text don't agree" if not common else "O could be Ost (E) or Ouest (W)")
    return sorted(common.pop())


def in_sector(direction: float, sector: tuple[float, float]) -> bool:
    """Whether a wind from `direction` (degrees) lies in the clockwise sector; wraps at 360°."""
    frm, to = sector
    span = (to - frm) % 360 or 360  # only "alle" gives a full circle: _chain_sector refuses the rest
    return (direction - frm) % 360 <= span


# Poster language from its other text (access, hazards, remarks, difficulty).
_LANG_WORDS = {
    "de": {"und", "der", "die", "das", "mit", "ab", "bei", "nicht", "leicht", "mittel", "schwierig", "zu", "vom", "beim", "auf"},
    "fr": {"de", "la", "le", "les", "du", "et", "pas", "facile", "moyen", "difficile", "au", "des", "en", "sur"},
    "it": {"di", "il", "della", "per", "non", "con", "medio", "dal", "alla", "del", "da"},
}  # fmt: skip


def poster_language(texts: list[str]) -> str | None:
    """"de", "fr" or "it" when one clearly dominates the poster's words; None otherwise."""
    words = re.findall(r"[a-zà-ÿ]+", unicodedata.normalize("NFC", " ".join(texts).lower()))
    counts = sorted(((sum(w in vocab for w in words), lang) for lang, vocab in _LANG_WORDS.items()), reverse=True)
    (best, lang), (second, _) = counts[0], counts[1]
    return lang if best >= 3 and best >= 2 * second else None


BAD_COORDINATES = {
    # data-pipeline.md §5: coordinates far from the site; never propose these. Poster -> the
    # launch names' starts ("" for every launch).
    "Lenk_low.pdf": ("2 Metschstand", "3 Seewlen"),
    "Parusciana.pdf": ("",),
}
BAD_LANDING_COORDINATES = {
    # data-pipeline.md §5: Lenk's landings lie near Lake Lucerne, ~100 km from Lenk. Never draw these.
    "Lenk_low.pdf": ("A Lenk-Dorf", "B Lenk-Metschbahn"),
}
_DUPLICATE = re.compile(r" \(\d+\)(?=\.pdf$)")
"""Re-downloads such as "Rigi (1).pdf" (data-pipeline.md §5)."""
_ALTITUDE = re.compile(r"(\d[\d']{2,4})\s?m\b")


@dataclass(frozen=True)
class Landing:
    """A landing field from the same SHV/FSVL poster as a launch; texts in the poster's language."""

    name: str
    lat: float | None
    lon: float | None
    altitude_m: int | None
    """From the name ("A Schattdorf 480m"); None if it gives none."""
    difficulty: str | None
    remarks: str | None
    landing_pattern: str | None
    problem: str | None
    """Why it can't be drawn (bad or missing coordinates); None if it can."""


@dataclass(frozen=True)
class LaunchSite:
    id: str
    name: str
    area: str
    source: str
    lat: float | None
    lon: float | None
    altitude_m: int | None
    """From the name ("1 Ruogig 1870m"); None if it gives none."""
    difficulty: str | None
    wind_text: str | None
    sectors: tuple[tuple[float, float], ...] | None
    """None when the wind text is unclear: never propose the launch then."""
    problem: str | None
    """Why the launch can't be checked (unclear wind, bad or missing coordinates); None if it can."""
    canton: str | None = None
    """Canton code, district and municipality (data/site_regions.json, data/hikeandfly_sites.json)."""
    district: str | None = None
    municipality: str | None = None
    kind: str = "launch_site"
    """KINDS: an SHV/FSVL launch site, or a hike & fly route's launch reached on foot."""
    hike: dict | None = None
    """For "hike_and_fly": start (trailhead), landing, hike_gain_m, flight_gain_m, url, located_as."""
    access: str | None = None
    """How to reach the launch, from the poster, in the poster's language ("20-30 min ab Bergstation …")."""
    landings: tuple[Landing, ...] = ()
    """The landings on the launch's poster. The posters don't say which launch lands where."""
    photos: tuple[dict, ...] = ()
    """Photos of the launch for the cards: url, credit, page (where it is from) and source. Only
    the map payload carries them; the agent never sees them."""


def _slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


KINDS = {
    "launch_site": "launch site from an SHV/FSVL poster (Infotafel): an established launch, usually near a lift or road",
    "hike_and_fly": "hike & fly route from hikeandfly.com: the launch is reached on foot, with the ascent given",
}
REGIONS_FILE = Path(__file__).parent / "data" / "site_regions.json"
HIKEANDFLY_FILE = Path(__file__).parent / "data" / "hikeandfly_sites.json"
HIKEANDFLY_PHOTOS_FILE = Path(__file__).parent / "data" / "hikeandfly_photos.json"
PHOTO_THUMB_WIDTH = 2000
PHOTO_LARGE_WIDTH = 5000
HIKEANDFLY_OVERRIDES = {
    # Prose read by hand (2026-11-05): two launch spots, E at the Triftgletscher or SW-W at the Diechterlimi.
    "E oben am Triftgletscher oder Diechterlimi SW, W": "E, SW, W",
}


def load_sites(path: Path, regions_path: Path | None = REGIONS_FILE) -> list[LaunchSite]:
    areas = json.loads(path.read_text(encoding="utf-8"))
    regions: dict[str, dict] = {}
    if regions_path is not None:
        try:
            regions = json.loads(regions_path.read_text(encoding="utf-8"))["sites"]
        except (OSError, ValueError, KeyError) as error:
            log.warning("No launch regions from %s: %s", regions_path, error)
    sites: dict[str, LaunchSite] = {}
    for area in areas:
        source = area.get("source") or ""
        texts = [
            str(v)
            for place in [*area.get("startplaetze", []), *area.get("landeplaetze", [])]
            for k, v in place.items()
            if k in ("access", "hazards", "remarks", "difficulty") and v
        ]
        lang = poster_language(texts)
        landings = _landings(area.get("landeplaetze", []), source)
        for launch in area.get("startplaetze", []):
            name = launch.get("name") or "?"
            site_id = f"{_slug(_DUPLICATE.sub('', source).removesuffix('.pdf'))}/{_slug(name)}"
            if site_id in sites:  # the (1)/(2) re-downloads list the same launches
                continue
            lat, lon = launch.get("lat"), launch.get("lon")
            altitude = _ALTITUDE.search(name)
            problem = None
            sectors = None
            try:
                sectors = tuple(parse_wind(launch.get("wind"), lang))
            except Unclear as error:
                problem = f"wind directions unclear: {error}"
            if name.startswith(BAD_COORDINATES.get(source, ())):
                problem = "coordinates known to be wrong"
            elif lat is None or lon is None:
                problem = "no coordinates on the poster"
            sites[site_id] = LaunchSite(
                id=site_id,
                name=name,
                area=area.get("fluggebiet") or "",
                source=source,
                lat=lat,
                lon=lon,
                altitude_m=int(altitude[1].replace("'", "")) if altitude else None,
                difficulty=launch.get("difficulty"),
                wind_text=launch.get("wind"),
                sectors=sectors,
                problem=problem,
                access=launch.get("access") or None,
                landings=landings,
                **{k: regions.get(site_id, {}).get(k) for k in ("canton", "district", "municipality")},
            )
    return list(sites.values())


def _landings(places: list[dict], source: str) -> tuple[Landing, ...]:
    out = []
    for place in places:
        name = place.get("name") or "?"
        lat, lon = place.get("lat"), place.get("lon")
        altitude = _ALTITUDE.search(name)
        problem = None
        if name.startswith(BAD_LANDING_COORDINATES.get(source, ())):
            problem = "coordinates known to be wrong"
        elif lat is None or lon is None:
            problem = "no coordinates on the poster"
        out.append(
            Landing(
                name=name,
                lat=lat,
                lon=lon,
                altitude_m=int(altitude[1].replace("'", "")) if altitude else None,
                difficulty=place.get("difficulty") or None,
                remarks=place.get("remarks") or None,
                landing_pattern=place.get("landing_pattern") or None,
                problem=problem,
            )
        )
    return tuple(out)


def scaled_image_url(url: str, width: int) -> str:
    """The URL of a copy `width` px wide where the CDN offers one (Shopify's `width=`), else `url`."""
    parts = urllib.parse.urlsplit(url)
    if parts.netloc != "cdn.shopify.com":
        return url
    query = urllib.parse.parse_qsl(parts.query) + [("width", str(width))]
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))


def _route_photos(route: dict, split: dict[str, dict]) -> tuple[dict, ...]:
    """The route page's image, credited to its photographer. hikeandfly.com's image is a collage of
    several photos; `split` (data/hikeandfly_photos.json) gives the panels to show one by one."""
    url = route.get("image_url")
    if not url or not url.startswith("https://"):
        return ()
    photo = {"url": url, "credit": route.get("photo_credit"), "page": route.get("url"), "source": "hikeandfly.com"}
    if url in split:
        photo |= {
            "aspect": split[url]["aspect"],
            "panels": split[url]["panels"],
            # A 10,000 px collage is several MB: the cards load a copy, the viewer a larger one.
            "thumb": scaled_image_url(url, PHOTO_THUMB_WIDTH),
            "large": scaled_image_url(url, PHOTO_LARGE_WIDTH),
        }
    return (photo,)


def load_hikeandfly(
    routes_path: Path, located_path: Path = HIKEANDFLY_FILE, photos_path: Path | None = HIKEANDFLY_PHOTOS_FILE
) -> list[LaunchSite]:
    """The hike & fly routes as launches: located by scripts/build_hikeandfly_sites.py, O read as
    Ost (the site is German and writes "N, NE, O, SE, S"). Routes without a location can't be checked.
    Their photos are split into panels by scripts/build_hikeandfly_photos.py."""
    routes = json.loads(routes_path.read_text(encoding="utf-8"))
    split: dict[str, dict] = {}
    if photos_path is not None:
        try:
            split = json.loads(photos_path.read_text(encoding="utf-8"))["photos"]
        except (OSError, ValueError, KeyError) as error:
            log.warning("No hike & fly photo panels from %s: %s", photos_path, error)
    try:
        located = json.loads(located_path.read_text(encoding="utf-8"))["routes"]
    except (OSError, ValueError, KeyError) as error:
        log.warning("No hike & fly locations from %s: %s", located_path, error)
        located = {}
    sites = []
    for route in routes:
        key = urllib.parse.unquote(route["url"].rstrip("/").rsplit("/", 1)[-1])
        place = located.get(key, {"unmatched": "not located yet"})
        text = route.get("launch_direction")
        sectors, problem = None, None
        try:
            sectors = tuple(parse_wind(HIKEANDFLY_OVERRIDES.get(text, text), "de", o_means="E"))
        except Unclear as error:
            problem = f"wind directions unclear: {error}"
        if "unmatched" in place:
            problem = "launch not located: the route has no coordinates and none could be matched"
        sites.append(
            LaunchSite(
                id=f"hikeandfly/{_slug(route['name'])}",
                name=f"{route['name']}, {route['height_m']} m",
                area=route["name"],
                source="hikeandfly.com",
                lat=place.get("lat"),
                lon=place.get("lon"),
                altitude_m=route.get("height_m"),
                difficulty=None,
                wind_text=text,
                sectors=sectors,
                problem=problem,
                canton=place.get("canton"),
                district=place.get("district"),
                municipality=place.get("municipality"),
                kind="hike_and_fly",
                hike={
                    "start": route.get("start"),
                    "landing": route.get("landing"),
                    "hike_gain_m": route.get("hike_gain_m"),
                    "flight_gain_m": route.get("flight_gain_m"),
                    "url": route.get("url"),
                    # How the launch was placed; it's a best-effort match, not the route's own data.
                    "located_as": place.get("matched"),
                },
                photos=_route_photos(route, split),
            )
        )
    return sites

