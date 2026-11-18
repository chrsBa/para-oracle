import { TestBed } from '@angular/core/testing';
import { CopilotKit } from '@copilotkit/angular';
import type { Polygon } from 'geojson';
import {
  CloudLayer,
  cloudFrame,
  cloudHourIndex,
  cloudLabels,
  cloudsAtPoint,
  type CloudCellProperties,
  type CloudDay,
} from './clouds';

const HOURS = ['2026-11-12T10:00:00+01:00', '2026-11-12T11:00:00+01:00'];
const SQUARE: Polygon = {
  type: 'Polygon',
  coordinates: [
    [
      [7.85, 46.65],
      [7.95, 46.65],
      [7.95, 46.75],
      [7.85, 46.75],
      [7.85, 46.65],
    ],
  ],
};

function cell(properties: Partial<CloudCellProperties>) {
  return {
    type: 'Feature' as const,
    geometry: SQUARE,
    properties: { i: 0, elev: 1500, low: [], mid: [], high: [], base: [], ...properties },
  };
}

const DAY: CloudDay = {
  date: '2026-11-12',
  days: ['2026-11-12'],
  source: 'MeteoSwiss ICON-CH1/ICON-CH2 via Open-Meteo',
  runs: {},
  fetched_at: '2026-11-12T08:00:00Z',
  stale: false,
  hours: HOURS.map((time) => ({ time, model: 'ICON-CH1', earlier_run: false })),
  cells: {
    type: 'FeatureCollection',
    features: [
      // Stratus on the slopes at 10:00, clear by 11:00.
      cell({ i: 7, low: [90, 10], mid: [null, 0], high: [40, 0], base: [1580, null] }),
      cell({ i: 8, elev: 600, low: [60, 60], mid: [0, 0], high: [0, 0], base: [2340, 2420] }),
    ],
  },
};

describe('clouds', () => {
  it('follows the time bar by time, not by index', () => {
    expect(cloudHourIndex(DAY, HOURS[1])).toBe(1);
    expect(cloudHourIndex(DAY, '2026-11-13T10:00:00+01:00')).toBe(-1);
    expect(cloudHourIndex(undefined, HOURS[0])).toBe(-1);
  });

  it('draws one hour, marking terrain in cloud', () => {
    const frame = cloudFrame(DAY, 0);
    expect(frame.features.map((f) => f.properties)).toEqual([
      { low: 90, mid: 0, high: 40, base: 1580, ground: true, label: '1600' },
      { low: 60, mid: 0, high: 0, base: 2340, ground: false, label: '2300' },
    ]);
    expect(frame.features[0].id).toBe(0);
    expect(cloudFrame(DAY, 1).features[0].properties).toEqual({
      low: 10,
      mid: 0,
      high: 0,
      base: -1,
      ground: false,
    });
    expect(cloudFrame(DAY, -1).features).toEqual([]);
    expect(cloudFrame(undefined, 0).features).toEqual([]);
  });

  it('labels the cells that have a base, at their centre', () => {
    const labels = cloudLabels(cloudFrame(DAY, 1));
    expect(labels.features).toHaveLength(1);
    const [lng, lat] = labels.features[0].geometry.coordinates;
    expect(lng).toBeCloseTo(7.9);
    expect(lat).toBeCloseTo(46.7);
    expect(labels.features[0].properties).toEqual({ label: '2400', ground: false });
  });

  it('describes the clouds at a wind arrow', () => {
    expect(cloudsAtPoint(DAY, 7, 0)).toEqual({
      cover: 'low 90 %, mid –, high 40 %',
      base: '1,580 m: the terrain is in cloud',
    });
    expect(cloudsAtPoint(DAY, 7, 1)?.base).toBe('No layer covers half the sky');
    expect(cloudsAtPoint(DAY, 8, 1)?.base).toBe('2,420 m above sea level');
    expect(cloudsAtPoint(DAY, 99, 0)).toBeNull();
    expect(cloudsAtPoint(undefined, 7, 0)).toBeNull();
  });
});

describe('CloudLayer', () => {
  it('switches on for the agent event, in its view, with its day and point', () => {
    let runStarted: ((event: { agent: unknown }) => void) | undefined;
    TestBed.configureTestingModule({
      providers: [
        {
          provide: CopilotKit,
          useValue: {
            core: {
              subscribe: (subscriber: { onAgentRunStarted: typeof runStarted }) => {
                runStarted = subscriber.onAgentRunStarted;
                return { unsubscribe: () => undefined };
              },
            },
          },
        },
      ],
    });
    const layer = TestBed.inject(CloudLayer);
    let onCustomEvent: ((params: { event: { name: string; value: unknown } }) => void) | undefined;
    runStarted?.({
      agent: {
        subscribe: (subscriber: { onCustomEvent: typeof onCustomEvent }) => {
          onCustomEvent = subscriber.onCustomEvent;
          return { unsubscribe: () => undefined };
        },
      },
    });
    onCustomEvent?.({ event: { name: 'airspace', value: { date: '2026-11-06' } } });
    expect(layer.visible()).toBe(false);
    onCustomEvent?.({
      event: { name: 'clouds', value: { date: '2026-11-06', view: 'base', focus: { latitude: 46.7, longitude: 7.8 } } },
    });
    expect(layer.visible()).toBe(true);
    expect(layer.mode()).toBe('base');
    expect(layer.requestedDate()).toBe('2026-11-06');
    expect(layer.focus()).toEqual({ latitude: 46.7, longitude: 7.8 });
  });
});
