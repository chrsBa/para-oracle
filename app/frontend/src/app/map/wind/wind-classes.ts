/** One wind speed class: arrows in it share a colour and a length. */
export interface WindClass {
  /** Also the MapLibre image id of the class's arrow. */
  id: string;
  /** Lower bound in km/h, inclusive. */
  min: number;
  label: string;
  fill: string;
  /** Arrow length in CSS pixels; the length repeats the class for readers who can't tell the blues apart. */
  length: number;
}

/**
 * Wind speed classes at 10 m above ground, slowest first.
 *
 * The bins are team heuristics, not flying limits. An experienced pilot still has to review them
 * (CLAUDE.md rule) before the app suggests anything based on them.
 *
 * The fills are steps 300–700 of the dataviz blue ramp, checked as an ordinal ramp on the base
 * map's land colour. Blue keeps clear of the green/amber/red that verdicts will use.
 */
export const WIND_CLASSES: readonly WindClass[] = [
  { id: 'wind-0', min: 0, label: 'under 10 km/h', fill: '#6da7ec', length: 14 },
  { id: 'wind-1', min: 10, label: '10–15 km/h', fill: '#3987e5', length: 19 },
  { id: 'wind-2', min: 15, label: '15–20 km/h', fill: '#256abf', length: 24 },
  { id: 'wind-3', min: 20, label: '20–30 km/h', fill: '#184f95', length: 29 },
  { id: 'wind-4', min: 30, label: '30 km/h and more', fill: '#0d366b', length: 34 },
];
