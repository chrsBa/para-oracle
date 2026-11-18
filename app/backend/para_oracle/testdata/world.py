"""The made-up world behind the test data: terrain, places, and a week of weather.

Everything here is invented, deterministic and smooth, so the same question gives the same answer
and the different services agree with each other (the wind a launch card shows is the wind the
map draws). Nothing here is a forecast.

The weather follows the weekday of the Swiss local date (WEEK), so a tester knows what to expect:
Monday rain, Tuesday fair, Wednesday south föhn, Thursday a good thermal day, Friday afternoon
thunderstorms, Saturday a good day, Sunday bise. Within a day the wind picks up in the afternoon
and cumulus builds on the thermal days.

Terrain heights come from the launch, landing and town altitudes we know (inverse distance
weighting), so a launch sits about as high as its name says and the valleys lie low.
"""

import math
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from functools import cache

from ..launch_sites import load_hikeandfly, load_sites
from ..settings import REPO_ROOT
from ..wind import SWISS


@dataclass(frozen=True)
class Weather:
    """One day's pattern; speeds at 10 m above ground on the Swiss Plateau around 14:00."""

    label: str
    wind_from: float
    wind_kmh: float
    gust_factor: float
    aloft_from: float
    aloft_kmh: float
    """At 700 hPa (about 3,000 m)."""
    gradient_hpa: float
    """Lugano minus Zurich, mean sea level pressure: positive for south föhn."""
    low: float
    mid: float
    high: float
    """Cloud cover, %."""
    cloud_base_m: float
    rain: str
    """"none", "south" (south of the Alps), "all" or "storms" (afternoon thunderstorms)."""
    thermals: bool
    """Cumulus builds over the day."""


WEEK = (
    Weather("rain", 235, 18, 1.8, 245, 45, 1.0, 95, 85, 70, 1100, "all", False),
    Weather("fair, light north-west wind", 310, 8, 1.6, 300, 25, 0.0, 15, 10, 30, 2400, "none", False),
    Weather("south föhn", 190, 16, 2.6, 185, 75, 9.0, 20, 45, 60, 2600, "south", False),
    Weather("good thermal day", 250, 7, 1.7, 260, 18, 0.5, 30, 10, 15, 2900, "none", True),
    Weather("afternoon thunderstorms", 210, 5, 2.4, 220, 15, 1.0, 35, 35, 30, 2700, "storms", True),
    Weather("good day, light west wind", 270, 9, 1.6, 270, 22, 0.0, 25, 10, 20, 2800, "none", True),
    Weather("bise", 55, 26, 1.5, 60, 25, -4.0, 10, 5, 5, 1900, "none", False),
)
"""Monday first, as date.weekday() counts."""


def swiss(unix: float) -> datetime:
    return datetime.fromtimestamp(unix, SWISS)


def weather(unix: float) -> Weather:
    return WEEK[swiss(unix).weekday()]


def weather_on(day: date) -> Weather:
    return WEEK[day.weekday()]


# --- Places ------------------------------------------------------------------------------------

TOWNS = (
    # name, canton, lat, lon, m
    ("Zürich", "ZH", 47.3779, 8.5403, 408), ("Bern", "BE", 46.9490, 7.4391, 540),
    ("Basel", "BS", 47.5476, 7.5897, 260), ("Luzern", "LU", 47.0502, 8.3102, 436),
    ("Genève", "GE", 46.2101, 6.1424, 375), ("Lausanne", "VD", 46.5167, 6.6291, 450),
    ("Winterthur", "ZH", 47.5000, 8.7238, 439), ("St. Gallen", "SG", 47.4233, 9.3696, 670),
    ("Lugano", "TI", 46.0055, 8.9468, 335), ("Bellinzona", "TI", 46.1955, 9.0296, 241),
    ("Locarno", "TI", 46.1724, 8.8013, 205), ("Chur", "GR", 46.8530, 9.5290, 585),
    ("Davos", "GR", 46.8027, 9.8360, 1560), ("St. Moritz", "GR", 46.4983, 9.8459, 1775),
    ("Interlaken", "BE", 46.6905, 7.8690, 568), ("Thun", "BE", 46.7547, 7.6296, 560),
    ("Spiez", "BE", 46.6863, 7.6801, 628), ("Frutigen", "BE", 46.5873, 7.6482, 803),
    ("Adelboden", "BE", 46.4917, 7.5603, 1350), ("Grindelwald", "BE", 46.6243, 8.0341, 1034),
    ("Lauterbrunnen", "BE", 46.5987, 7.9089, 796), ("Meiringen", "BE", 46.7277, 8.1874, 595),
    ("Brienz", "BE", 46.7546, 8.0379, 566), ("Gstaad", "BE", 46.4750, 7.2861, 1050),
    ("Zweisimmen", "BE", 46.5555, 7.3731, 942), ("Lenk", "BE", 46.4570, 7.4430, 1068),
    ("Kandersteg", "BE", 46.4950, 7.6740, 1176), ("Fribourg", "FR", 46.8030, 7.1510, 630),
    ("Bulle", "FR", 46.6191, 7.0567, 770), ("Neuchâtel", "NE", 46.9969, 6.9356, 480),
    ("Biel/Bienne", "BE", 47.1325, 7.2425, 434), ("Solothurn", "SO", 47.2040, 7.5420, 432),
    ("Olten", "SO", 47.3519, 7.9078, 396), ("Aarau", "AG", 47.3913, 8.0513, 383),
    ("Baden", "AG", 47.4763, 8.3075, 385), ("Zug", "ZG", 47.1736, 8.5154, 425),
    ("Schwyz", "SZ", 47.0207, 8.6530, 516), ("Brunnen", "SZ", 46.9986, 8.6040, 440),
    ("Altdorf", "UR", 46.8805, 8.6444, 458), ("Andermatt", "UR", 46.6353, 8.5939, 1436),
    ("Engelberg", "OW", 46.8197, 8.4035, 1000), ("Sarnen", "OW", 46.8960, 8.2456, 473),
    ("Stans", "NW", 46.9578, 8.3660, 451), ("Glarus", "GL", 47.0405, 9.0680, 472),
    ("Rapperswil", "SG", 47.2265, 8.8167, 409), ("Buchs", "SG", 47.1680, 9.4780, 447),
    ("Sargans", "SG", 47.0480, 9.4430, 482), ("Appenzell", "AI", 47.3307, 9.4086, 780),
    ("Wildhaus", "SG", 47.2050, 9.3540, 1090), ("Sion", "VS", 46.2273, 7.3591, 491),
    ("Martigny", "VS", 46.1027, 7.0727, 471), ("Visp", "VS", 46.2937, 7.8814, 651),
    ("Brig", "VS", 46.3195, 7.9881, 678), ("Zermatt", "VS", 46.0242, 7.7480, 1608),
    ("Leukerbad", "VS", 46.3792, 7.6266, 1402), ("Fiesch", "VS", 46.4000, 8.1350, 1050),
    ("Verbier", "VS", 46.0960, 7.2285, 1500), ("Montreux", "VD", 46.4355, 6.9105, 396),
    ("Villeneuve", "VD", 46.3990, 6.9270, 375), ("Aigle", "VD", 46.3170, 6.9640, 404),
    ("Château-d'Oex", "VD", 46.4740, 7.1350, 958), ("Yverdon-les-Bains", "VD", 46.7810, 6.6410, 435),
    ("Disentis", "GR", 46.7035, 8.8530, 1130), ("Ilanz", "GR", 46.7740, 9.2040, 698),
    ("Flims", "GR", 46.8350, 9.2840, 1081), ("Scuol", "GR", 46.7960, 10.2830, 1290),
    ("Samedan", "GR", 46.5340, 9.8720, 1721), ("Airolo", "TI", 46.5280, 8.6110, 1142),
    ("Biasca", "TI", 46.3590, 8.9690, 293), ("Schaffhausen", "SH", 47.6980, 8.6330, 404),
    ("Frauenfeld", "TG", 47.5580, 8.8960, 403), ("Kreuzlingen", "TG", 47.6500, 9.1750, 403),
    ("Wil", "SG", 47.4620, 9.0440, 571), ("Herisau", "AR", 47.3860, 9.2790, 771),
)


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lon: float
    altitude_m: float | None
    kind: str
    """"town", "launch" or "landing"."""
    canton: str | None = None


def clean_name(name: str) -> str:
    """"A Schattdorf 480m" -> "Schattdorf"; "1 Ruogig 1870m" -> "Ruogig"."""
    name = re.sub(r"^[A-Z0-9]{1,2}\s+", "", name.strip())
    name = re.sub(r"\s*\d{3,4}\s*m\b.*$", "", name)
    return name.strip() or "Talstation"


@cache
def places() -> tuple[Place, ...]:
    """The towns, and every launch and landing with coordinates."""
    out = [Place(name, lat, lon, m, "town", canton) for name, canton, lat, lon, m in TOWNS]
    sites = [
        *load_sites(REPO_ROOT / "output" / "sites.json"),
        *load_hikeandfly(REPO_ROOT / "output" / "hikeandfly_routes_ch.json"),
    ]
    for site in sites:
        if site.lat is not None and site.lon is not None:
            out.append(Place(site.name, site.lat, site.lon, site.altitude_m, "launch"))
        for landing in site.landings:
            if landing.lat is not None and landing.lon is not None and landing.problem is None:
                out.append(Place(clean_name(landing.name), landing.lat, landing.lon, landing.altitude_m, "landing"))
    return tuple(out)


def km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance on a flat Switzerland, close enough at these scales."""
    return math.hypot((lat2 - lat1) * 111.2, (lon2 - lon1) * 76.0)


def nearest(lat: float, lon: float, kind: str | None = None) -> tuple[Place, float]:
    pool = [p for p in places() if kind is None or p.kind == kind]
    place = min(pool, key=lambda p: km(lat, lon, p.lat, p.lon))
    return place, km(lat, lon, place.lat, place.lon)


# --- Terrain -----------------------------------------------------------------------------------

BACKGROUND_M = 550.0
"""The height far from every known place (the Plateau, the borders)."""


@cache
def _anchors() -> tuple[tuple[float, float, float], ...]:
    return tuple((p.lat, p.lon, float(p.altitude_m)) for p in places() if p.altitude_m)


def terrain_m(lat: float, lon: float) -> float:
    """Height above sea level: inverse distance weighting of the known altitudes within 25 km."""
    weight_sum = 1 / 15.0**2
    height_sum = BACKGROUND_M * weight_sum
    for a_lat, a_lon, a_m in _anchors():
        d = km(lat, lon, a_lat, a_lon)
        if d > 25:
            continue
        if d < 0.05:
            return a_m
        w = 1 / d**2
        weight_sum += w
        height_sum += w * a_m
    return round(height_sum / weight_sum, 1)


# --- Weather -----------------------------------------------------------------------------------


def _wave(lat: float, lon: float, a: float, b: float, c: float) -> float:
    """Smooth spatial variation in [-1, 1]."""
    return math.sin(lat * a + lon * b) * math.cos(lon * c - lat * (a / 2))


def diurnal(unix: float) -> float:
    """0.6 at night, up to 1.2 around 14:00."""
    t = swiss(unix)
    hour = t.hour + t.minute / 60
    return 0.6 + 0.6 * max(0.0, math.sin(math.pi * (hour - 8) / 12)) if 8 <= hour <= 20 else 0.6


def _foehn_valley(lat: float, lon: float) -> bool:
    """Reuss, Hasli, Linth and Rhine valleys north of the main ridge."""
    return 46.6 <= lat <= 47.1 and 8.1 <= lon <= 9.7


def wind(lat: float, lon: float, elevation: float, unix: float, above_ground_m: float = 10.0) -> tuple[float, float, float]:
    """(speed km/h, from degrees, gust km/h) at a height above ground."""
    w = weather(unix)
    day = diurnal(unix)
    speed = w.wind_kmh * day * (1 + 0.3 * _wave(lat, lon, 9.1, 4.3, 6.7))
    direction = w.wind_from + 20 * _wave(lat, lon, 5.3, -7.1, 3.3)
    gust_factor = w.gust_factor
    if w.label == "south föhn":
        if _foehn_valley(lat, lon):
            speed, direction, gust_factor = speed * 2.2, 175 + 15 * _wave(lat, lon, 3.1, 2.2, 4.4), 2.4
        elif lat < 46.45:
            speed, direction = speed * 0.5, 10 + 20 * _wave(lat, lon, 3.1, 2.2, 4.4)
    elif w.label == "bise":
        speed *= 1.25 if elevation < 800 else 0.6 if elevation > 1500 else 1.0
    elif w.label == "afternoon thunderstorms" and day > 1.0 and elevation > 700:
        gust_factor = 3.2
    # Higher up: stronger (a log profile) and turning towards the wind aloft.
    if above_ground_m > 10:
        speed *= 1 + 0.22 * math.log(above_ground_m / 10)
        share = min(1.0, above_ground_m / 1500)
        direction += share * (((w.aloft_from - direction + 180) % 360) - 180)
    # Ridges and high launches catch more of the free wind.
    speed *= 1 + 0.15 * min(max(elevation - 800, 0), 2000) / 1000
    speed = max(0.5, speed)
    return round(speed, 1), round(direction % 360), round(speed * gust_factor, 1)


HEIGHT_OF_LEVEL = {1000: 110, 975: 320, 950: 540, 925: 760, 900: 990, 850: 1460, 800: 1950, 700: 3010, 600: 4200, 500: 5570}


def level_height(lat: float, unix: float, hpa: int) -> float:
    base = HEIGHT_OF_LEVEL.get(hpa, 44330 * (1 - (hpa / 1013.25) ** 0.1903))
    return round(base + (pressure_msl(lat, unix) - 1013) * 8, 1)


def level_wind(lat: float, lon: float, unix: float, hpa: int) -> tuple[float, float]:
    """(speed km/h, from degrees) on a pressure level."""
    w = weather(unix)
    height = level_height(lat, unix, hpa)
    share = min(1.0, height / 3010)
    surface_from = w.wind_from
    direction = surface_from + share * (((w.aloft_from - surface_from + 180) % 360) - 180)
    speed = w.aloft_kmh * (height / 3010) ** 0.6 * (1 + 0.15 * _wave(lat, lon, 4.1, 3.3, 2.9))
    if w.label == "bise" and hpa >= 850:
        speed = max(speed, w.wind_kmh * 1.4)
    return round(speed, 1), round((direction + 10 * _wave(lat, lon, 2.3, 5.1, 3.7)) % 360)


def pressure_msl(lat: float, unix: float) -> float:
    """Mean sea level pressure, hPa: the day's Lugano-Zurich gradient across the Alps."""
    w = weather(unix)
    return round(1016 + w.gradient_hpa * (47.38 - lat) / 1.37 - 1.0 * diurnal(unix), 1)


def clouds(lat: float, lon: float, elevation: float, unix: float) -> tuple[float, float, float, float | None]:
    """(low, mid, high cover %, cloud base m above sea level or None without clouds)."""
    w = weather(unix)
    day = diurnal(unix)
    vary = 1 + 0.35 * _wave(lat, lon, 7.7, 5.9, 4.1)
    low = w.low * vary * ((day - 0.4) * 1.3 if w.thermals else 1.0)
    if w.label == "south föhn":
        low = 95.0 if lat < 46.45 else 5.0 * vary
    if w.label == "afternoon thunderstorms" and day > 1.05 and elevation > 700:
        low = 75.0
    mid, high = w.mid * vary, w.high * (2 - vary)
    low, mid, high = (round(min(100.0, max(0.0, v))) for v in (low, mid, high))
    if low + mid < 8:
        return low, mid, high, None
    base = w.cloud_base_m + 250 * _wave(lat, lon, 6.3, 3.7, 5.3) + (300 * (day - 0.6) if w.thermals else 0)
    if w.label == "south föhn" and lat < 46.45:
        base = 900.0
    return low, mid, high, round(base)


def temperature(elevation: float, unix: float) -> float:
    w = weather(unix)
    base = {"rain": 6, "south föhn": 12, "bise": 3}.get(w.label, 9)
    return round(base + 5 * (diurnal(unix) - 0.6) - 0.0065 * elevation, 1)


RAIN_SYMBOL, THUNDER_SYMBOL = 6, 12
"""MeteoSwiss weather symbols: rain showers, thunderstorms (rain.py THUNDER_SYMBOLS)."""


def rain(lat: float, lon: float, elevation: float, unix: float) -> tuple[float, float, int]:
    """(mm in the hour up to `unix`, % probability in the 3 hours up to it, weather symbol)."""
    w = weather(unix)
    hour = swiss(unix).hour
    vary = 1 + 0.4 * _wave(lat, lon, 8.3, 6.1, 5.7)
    low, _, _, _ = clouds(lat, lon, elevation, unix)
    dry_symbol = 1 if low < 20 else 3 if low < 60 else 5
    if w.rain == "all":
        return round(1.5 * vary, 1), 90.0, RAIN_SYMBOL
    if w.rain == "south" and lat < 46.45:
        return round(1.2 * vary, 1), 85.0, RAIN_SYMBOL
    if w.rain == "storms" and 13 <= hour <= 19 and elevation > 700:
        mm = round(0.8 * vary, 1) if 14 <= hour <= 18 else 0.0
        return mm, 65.0, THUNDER_SYMBOL
    return 0.0, round(5 + 10 * max(0.0, vary - 1)), dry_symbol


def utc_hours(first: date, last: date) -> list[int]:
    """Unix seconds of every UTC hour from `first` 00:00 to `last` 23:00."""
    start = int(datetime(first.year, first.month, first.day, tzinfo=UTC).timestamp())
    end = int(datetime(last.year, last.month, last.day, 23, tzinfo=UTC).timestamp())
    return list(range(start, end + 1, 3600))
