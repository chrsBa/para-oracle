/** One wind speed class: arrows in it share a colour and a length. */
export interface WindClass {
  /** Also the MapLibre image id of the class's arrow. */
  id: string;
  /** Lower bound in km/h, inclusive. */
  min: number;
  label: string;
  fill: string;
  /** Arrow length in CSS pixels; the length repeats the class for readers who can't tell the colours apart. */
  length: number;
}

/**
 * Wind speed classes at 10 m above ground, slowest first.
 *
 * The bins are team heuristics, not flying limits. An experienced pilot still has to review them
 * (CLAUDE.md rule) before the app suggests anything based on them.
 *
 * The fills run blue, green, yellow, orange, red: calm to strong, like common wind maps. Green
 * here means a speed class, not a verdict; the launch-site wedges keep their own darker green.
 */
export const WIND_CLASSES: readonly WindClass[] = [
  { id: 'wind-0', min: 0, label: 'under 10 km/h', fill: '#3b82f6', length: 14 },
  { id: 'wind-1', min: 10, label: '10–15 km/h', fill: '#22a65a', length: 19 },
  { id: 'wind-2', min: 15, label: '15–20 km/h', fill: '#facc15', length: 24 },
  { id: 'wind-3', min: 20, label: '20–30 km/h', fill: '#f97316', length: 29 },
  { id: 'wind-4', min: 30, label: '30 km/h and more', fill: '#dc2626', length: 34 },
];
