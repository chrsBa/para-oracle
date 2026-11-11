"""Cloud layer: low, mid and high cloud cover and the cloud base from MeteoSwiss ICON-CH1/CH2, on
the wind layer's grid within 10 km of Switzerland.

The values come with the wind grid's request (wind.CLOUD_VARIABLES), so the layer costs no Open-
Meteo call of its own and has the wind's hours, runs and fetch time. Each 0.1° lattice point of the
mask (wind.MASK) becomes a 0.1° x 0.1° cell centred on it, so the cells tile without gaps; values
are the model's at that point, never interpolated.

- Low cloud: 800 hPa to the ground (up to ~2,000 m), which includes fog and stratus ("Hochnebel");
  mid: 400-800 hPa; high: above 400 hPa (~7,000 m). Each in % of the sky.
- Cloud base: ICON-CH's CEILING, the base of the lowest cloud layer covering more than half the sky,
  in m above sea level. MeteoSwiss's parameter list says only "Ceiling, m" (params_icon-ch1-eps.csv,
  read 2026-11-11); above sea level is from the data: over 1,731 cloudy hours at 32 alpine points
  the lowest value follows the terrain (a 2,923 m cell's lowest is 2,860 m), which a height above
  ground would not (checked 2026-11-11). Where no layer covers half the sky, Open-Meteo sends
  20,900 m; the layer sends null instead (NO_CEILING_M).
"""

from datetime import date, datetime
from typing import Any

from .wind import (
    MASK,
    SWISS,
    UNITS_PER_DEGREE,
    CLOUD_VARIABLES,
    DayUnavailable,
    WindSnapshot,
    day_hours,
    grid_points,
    hour_model,
    local_iso,
    run_labels,
    settled_metas,
    utc_iso,
)

HALF_CELL = 2 / UNITS_PER_DEGREE  # 0.05°: half the mask lattice's 0.1° step
NO_CEILING_M = 15_000
"""A cloud base from here up means no layer covers half the sky (Open-Meteo sends 20,900)."""
SOURCE = "MeteoSwiss ICON-CH1/ICON-CH2 via Open-Meteo"


class CloudsUnavailable(Exception):
    """The cached grid has no clouds yet; the message says why."""


def _cover(values: list[Any], indices: list[int]) -> list[int | None]:
    return [None if values[i] is None else round(values[i]) for i in indices]


def _base(values: list[Any], indices: list[int]) -> list[int | None]:
    return [None if values[i] is None or values[i] >= NO_CEILING_M else round(values[i]) for i in indices]


def cloud_day(snapshot: WindSnapshot, stale: bool, day: date, now: datetime) -> dict[str, Any]:
    """The response body for one Swiss local day, on the wind layer's hours. Raises DayUnavailable
    when the day has no data or is past, CloudsUnavailable when the snapshot has no clouds."""
    raw = snapshot.raw
    if any(raw[0]["hourly"].get(name) is None for name in CLOUD_VARIABLES):
        raise CloudsUnavailable(
            "The cached forecast was fetched before the cloud layer existed; the clouds come with the "
            "next model run (within ~3 hours)."
        )
    by_day = day_hours(raw)
    days = sorted(d for d in by_day if d >= now.astimezone(SWISS).date())
    if day not in days:
        raise DayUnavailable(days)
    indices = by_day[day]
    metas = settled_metas(snapshot.metas, snapshot.fetched_at)
    times = raw[0]["hourly"]["time"]
    hours = []
    for index in indices:
        model, earlier_run = hour_model(times[index], metas)
        hours.append({"time": local_iso(times[index]), "model": model, "earlier_run": earlier_run})

    features = []
    for grid_index, (point, location) in enumerate(zip(grid_points(), raw, strict=True)):
        if point.units not in MASK:
            continue
        hourly = location["hourly"]
        west, east = round(point.lon - HALF_CELL, 3), round(point.lon + HALF_CELL, 3)
        south, north = round(point.lat - HALF_CELL, 3), round(point.lat + HALF_CELL, 3)
        elevation = location.get("elevation")
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[west, south], [east, south], [east, north], [west, north], [west, south]]],
                },
                "properties": {
                    # The wind layer's point index, so a wind arrow's popup can show its clouds.
                    "i": grid_index,
                    "elev": round(elevation) if isinstance(elevation, (int, float)) else None,
                    "low": _cover(hourly["cloud_cover_low"], indices),
                    "mid": _cover(hourly["cloud_cover_mid"], indices),
                    "high": _cover(hourly["cloud_cover_high"], indices),
                    "base": _base(hourly["cloud_base"], indices),
                },
            }
        )
    return {
        "date": day.isoformat(),
        "days": [d.isoformat() for d in days],
        "units": {
            "cover": "% of the sky",
            "base": "m above sea level; null where no cloud layer covers more than half the sky",
        },
        "layers": {
            "low": "800 hPa to the ground (up to ~2,000 m), fog and stratus included",
            "mid": "400-800 hPa (~2,000-7,000 m)",
            "high": "above 400 hPa (above ~7,000 m)",
            "base": "base of the lowest cloud layer covering more than half the sky (ICON-CH CEILING)",
        },
        "source": SOURCE,
        "runs": run_labels(metas),
        "fetched_at": utc_iso(snapshot.fetched_at),
        "stale": stale,
        "hours": hours,
        "cells": {"type": "FeatureCollection", "features": features},
    }
