import type { WindDay } from './wind-api';
import { arrowRotation, directionText, hourFrame, WIND_FILTER, windClass } from './wind-layer';

function day(): WindDay {
  return {
    date: '2026-11-02',
    days: ['2026-11-02'],
    level: '10 m above ground',
    units: { speed: 'km/h', direction: 'degrees the wind blows from (0 = north)' },
    source: 'MeteoSwiss ICON-CH1/ICON-CH2 via Open-Meteo',
    runs: { 'ICON-CH1': '2026-11-02T03:00:00Z', 'ICON-CH2': '2026-11-02T00:00:00Z' },
    fetched_at: '2026-11-02T05:41:12Z',
    stale: false,
    hours: [
      { time: '2026-11-02T06:00:00+01:00', model: 'ICON-CH1', earlier_run: false },
      { time: '2026-11-02T07:00:00+01:00', model: 'ICON-CH1', earlier_run: false },
    ],
    points: {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          geometry: { type: 'Point', coordinates: [7.8, 46.6] },
          properties: { lvl: 0, elev: 1630, s: [12.3, 31], d: [225, 270], g: [25.1, null] },
        },
        {
          type: 'Feature',
          geometry: { type: 'Point', coordinates: [8.0, 46.6] },
          properties: { lvl: 1, elev: 900, s: [null, 5], d: [90, 0], g: [null, 8] },
        },
        {
          type: 'Feature',
          geometry: { type: 'Point', coordinates: [8.2, 46.6] },
          properties: { lvl: 1, elev: 700, s: [4, 6], d: [10, null], g: [6, 9] },
        },
      ],
    },
  };
}

describe('arrowRotation', () => {
  it.each([
    [270, 90],
    [0, 180],
    [90, 270],
    [180, 0],
    [350, 170],
    [360, 180],
    [-90, 90],
    [-450, 90],
  ])('points a wind from %i° to %i°', (from, rotation) => {
    expect(arrowRotation(from)).toBe(rotation);
  });
});

describe('windClass', () => {
  it.each([
    [0, 'wind-0'],
    [9.9, 'wind-0'],
    [10, 'wind-1'],
    [14.9, 'wind-1'],
    [15, 'wind-2'],
    [20, 'wind-3'],
    [29.9, 'wind-3'],
    [30, 'wind-4'],
  ])('puts %f km/h into %s', (speed, id) => {
    expect(windClass(speed)).toBe(id);
  });
});

describe('hourFrame', () => {
  it('picks the hour and skips points without speed or direction', () => {
    const frame = hourFrame(day(), 0);
    expect(frame.features.map((f) => f.id)).toEqual([0, 2]);
    expect(frame.features[0].properties).toEqual({
      lvl: 0,
      s: 12.3,
      d: 225,
      g: 25.1,
      rot: 45,
      cls: 'wind-1',
      elev: 1630,
    });
    expect(frame.features[0].geometry.coordinates).toEqual([7.8, 46.6]);
  });

  it('keeps points whose gusts are missing', () => {
    const frame = hourFrame(day(), 1);
    expect(frame.features.map((f) => f.id)).toEqual([0, 1]);
    expect(frame.features[0].properties.g).toBeNull();
    expect(frame.features[0].properties.cls).toBe('wind-4');
    expect(frame.features[0].properties.rot).toBe(90);
  });

  it('returns an empty collection without a day or for an index out of range', () => {
    const empty = { type: 'FeatureCollection', features: [] };
    expect(hourFrame(undefined, 0)).toEqual(empty);
    expect(hourFrame(day(), 2)).toEqual(empty);
    expect(hourFrame(day(), -1)).toEqual(empty);
  });
});

describe('directionText', () => {
  it.each([
    [225, 'from SW (225°)'],
    [0, 'from N (0°)'],
    [359, 'from N (359°)'],
    [360, 'from N (0°)'],
    [248, 'from WSW (248°)'],
    [90, 'from E (90°)'],
  ])('describes %i°', (deg, text) => {
    expect(directionText(deg)).toBe(text);
  });
});

describe('WIND_FILTER', () => {
  /** The finest level shown at an (integer) zoom, read from the filter's step expression. */
  function finestLevel(zoom: number): number {
    const [op, [, prop], [step, [input], first, ...stops]] = WIND_FILTER as [
      string,
      [string, string],
      [string, [string], number, ...number[]],
    ];
    expect([op, prop, step, input]).toEqual(['<=', 'lvl', 'step', 'zoom']);
    let level = first;
    for (let i = 0; i < stops.length; i += 2) {
      if (zoom >= stops[i]) {
        level = stops[i + 1];
      }
    }
    return level;
  }

  it.each([
    [5, 0],
    [6, 0],
    [7, 1],
    [8, 2],
    [9, 3],
    [10, 4],
    [14, 4],
  ])('at zoom %i shows level %i and coarser', (zoom, level) => {
    expect(finestLevel(zoom)).toBe(level);
  });
});
