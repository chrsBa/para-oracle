"""Sunrise and sunset, computed here: NOAA's general solar position formulas
(https://gml.noaa.gov/grad/solcalc/solareqns.PDF), good to about a minute at Swiss latitudes.

They assume a flat horizon at sea level: a launch in a valley or below a ridge gets the sun
later and loses it earlier, so the real flyable light is shorter, never longer.
"""

import math
from datetime import UTC, date, datetime, time, timedelta

ZENITH_DEG = 90.833
"""The sun's centre this far from overhead at sunrise and sunset: refraction and the sun's radius."""


def sun_times(lat: float, lon: float, day: date) -> tuple[datetime, datetime]:
    """Sunrise and sunset in UTC on `day` (a Swiss date: both fall on the same UTC date there)."""
    gamma = 2 * math.pi / 365 * (day.timetuple().tm_yday - 1)  # fractional year at noon UTC
    eqtime = 229.18 * (
        0.000075
        + 0.001868 * math.cos(gamma)
        - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2 * gamma)
        - 0.040849 * math.sin(2 * gamma)
    )
    decl = (
        0.006918
        - 0.399912 * math.cos(gamma)
        + 0.070257 * math.sin(gamma)
        - 0.006758 * math.cos(2 * gamma)
        + 0.000907 * math.sin(2 * gamma)
        - 0.002697 * math.cos(3 * gamma)
        + 0.00148 * math.sin(3 * gamma)
    )
    phi = math.radians(lat)
    cos_ha = math.cos(math.radians(ZENITH_DEG)) / (math.cos(phi) * math.cos(decl)) - math.tan(phi) * math.tan(decl)
    ha = math.degrees(math.acos(max(-1.0, min(1.0, cos_ha))))  # no polar day or night in Switzerland
    midnight = datetime.combine(day, time(), UTC)
    sunrise = midnight + timedelta(minutes=720 - 4 * (lon + ha) - eqtime)
    sunset = midnight + timedelta(minutes=720 - 4 * (lon - ha) - eqtime)
    return sunrise, sunset
