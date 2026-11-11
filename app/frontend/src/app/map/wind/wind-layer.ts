import type { FilterSpecification, SymbolLayerSpecification } from 'maplibre-gl';
import type { FeatureCollection, Point } from 'geojson';
import type { WindDay } from './wind-api';
import { WIND_CLASSES } from './wind-classes';

/** Properties of one arrow on the map for the selected hour. */
export interface WindArrowProperties {
  lvl: number;
  /** Speed in km/h. */
  s: number;
  /** Direction the wind blows from, in degrees. */
  d: number;
  /** Gusts in km/h, or null when missing. */
  g: number | null;
  /** Icon rotation: the arrow points downwind. */
  rot: number;
  /** Wind class id, which is also the icon image id. */
  cls: string;
  elev: number | null;
}

export type WindFrame = FeatureCollection<Point, WindArrowProperties>;

/**
 * Icon rotation for a wind blowing FROM `fromDeg`: arrows point downwind, so a west wind (270°)
 * gives an arrow pointing east (90°). Normalised into [0, 360).
 */
export function arrowRotation(fromDeg: number): number {
  return (((fromDeg + 180) % 360) + 360) % 360;
}

/** The id of the class a speed in km/h falls into (lower bounds inclusive). */
export function windClass(speedKmh: number): string {
  let id = WIND_CLASSES[0].id;
  for (const windClass of WIND_CLASSES) {
    if (speedKmh >= windClass.min) {
      id = windClass.id;
    }
  }
  return id;
}

/**
 * The arrows for one hour of a base or detail day. Points without speed or direction are left
 * out. Always returns a collection: the source keeps stale arrows if it is handed undefined.
 */
export function hourFrame(
  day: { hours: readonly unknown[]; points: WindDay['points'] } | undefined,
  hourIndex: number,
): WindFrame {
  const frame: WindFrame = { type: 'FeatureCollection', features: [] };
  if (!day || hourIndex < 0 || hourIndex >= day.hours.length) {
    return frame;
  }
  day.points.features.forEach((point, index) => {
    const { lvl, elev, s, d, g } = point.properties;
    const speed = s[hourIndex];
    const direction = d[hourIndex];
    if (speed == null || direction == null) {
      return;
    }
    frame.features.push({
      type: 'Feature',
      // The point's index in the day, so a click finds it again in the next hour.
      id: index,
      geometry: point.geometry,
      properties: {
        lvl,
        s: speed,
        d: direction,
        g: g[hourIndex] ?? null,
        rot: arrowRotation(direction),
        cls: windClass(speed),
        elev,
      },
    });
  });
  return frame;
}

const COMPASS = [
  'N',
  'NNE',
  'NE',
  'ENE',
  'E',
  'ESE',
  'SE',
  'SSE',
  'S',
  'SSW',
  'SW',
  'WSW',
  'W',
  'WNW',
  'NW',
  'NNW',
] as const;

/** "from SW (225°)": the direction the wind blows from, on a 16-point compass. */
export function directionText(fromDeg: number): string {
  const normalised = ((fromDeg % 360) + 360) % 360;
  const point = COMPASS[Math.round(normalised / 22.5) % 16];
  return `from ${point} (${Math.round(normalised)}°)`;
}

export const WIND_LAYOUT: SymbolLayerSpecification['layout'] = {
  'icon-image': ['get', 'cls'],
  'icon-rotate': ['get', 'rot'],
  // Rotate with the map, so arrows keep pointing downwind when the map is turned.
  'icon-rotation-alignment': 'map',
  // Every grid point is shown; the filter thins them out by zoom instead of label collision.
  'icon-allow-overlap': true,
  'icon-ignore-placement': true,
  'icon-size': ['interpolate', ['linear'], ['zoom'], 5.5, 0.75, 6.5, 1],
};

/**
 * Each zoom step from 7 adds the next finer level, halving the spacing so arrows stay ~45–90 px
 * apart: 0.4° below zoom 7, 0.2° from 7, 0.1° from 8, 0.05° from 9 and 0.025° from 10 (the
 * last two come from the detail source). Filters evaluate zoom at integer levels only, so the
 * steps sit on integers. Used by both arrow layers.
 */
export const WIND_FILTER: FilterSpecification = [
  '<=',
  ['get', 'lvl'],
  ['step', ['zoom'], 0, 7, 1, 8, 2, 9, 3, 10, 4],
];

/** Open-Meteo's CC BY 4.0 terms ask for this credit next to the data. Constant: changing it re-adds the source. */
export const WIND_ATTRIBUTION =
  '<a href="https://open-meteo.com/" target="_blank" rel="noopener">Weather data by Open-Meteo.com</a> | Source: MeteoSwiss';
