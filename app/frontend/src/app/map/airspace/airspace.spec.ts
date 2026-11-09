import { ApplicationRef } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { CopilotKit } from '@copilotkit/angular';
import type { Polygon } from 'geojson';
import { ForecastTime } from '../../forecast/forecast-time';
import {
  AirspaceLayer,
  airspaceFrame,
  airspaceRows,
  floorColour,
  floorLabel,
  FLOOR_BANDS,
  inWindows,
  type AirspaceDay,
  type AirspaceProperties,
} from './airspace';
import { dabsLine } from './airspace-legend';

const SQUARE: Polygon = {
  type: 'Polygon',
  coordinates: [
    [
      [8, 46],
      [8.2, 46],
      [8.2, 46.2],
      [8, 46.2],
      [8, 46],
    ],
  ],
};

function feature(properties: Partial<AirspaceProperties>) {
  return {
    type: 'Feature' as const,
    geometry: SQUARE,
    properties: {
      kind: 'airspace' as const,
      name: 'X',
      type: 'TMA',
      type_name: 'Terminal area',
      lower: '1700 m AMSL',
      upper: 'FL130',
      category: 'always' as const,
      ...properties,
    },
  };
}

const DAY: AirspaceDay = {
  date: '2026-11-05',
  dabs: {
    date: '2026-11-05',
    version: 4,
    generated_utc: '05.11.2026 14:45',
    url: null,
    error: null,
    activations: 7,
  },
  sources: {},
  source: 'test',
  features: {
    type: 'FeatureCollection',
    features: [
      feature({ name: 'CTA', lower: 'FL150', floor_m: 4572 }),
      feature({
        name: 'LSR39B',
        type: 'R',
        lower: '2750 m AMSL',
        floor_m: 2750,
        category: 'dabs_active',
        dabs_times: ['14:00–16:00 LT'],
        dabs_windows: [['2026-11-05T13:00:00+00:00', '2026-11-05T15:00:00+00:00']],
      }),
      feature({ name: 'TMA', floor_m: 1700, floor_agl_m: 300, frequency: '120.425' }),
      feature({ name: 'TMA', floor_m: 1700, floor_agl_m: 300, frequency: '120.425' }),
      feature({ name: 'Airfield', type: 'Airfield', lower: 'GND', floor_m: 0, category: 'info' }),
    ],
  },
};

describe('airspace helpers', () => {
  it('colours floors by band, a floor only above ground as the ground', () => {
    expect(floorColour(0)).toBe(FLOOR_BANDS[0].colour);
    expect(floorColour(undefined)).toBe(FLOOR_BANDS[0].colour);
    expect(floorColour(1000)).toBe(FLOOR_BANDS[1].colour);
    expect(floorColour(1500)).toBe(FLOOR_BANDS[2].colour);
    expect(floorColour(3962)).toBe(FLOOR_BANDS[5].colour);
    expect(floorColour(4572)).toBe(FLOOR_BANDS[6].colour);
  });

  it('labels the floor', () => {
    expect(floorLabel(DAY.features.features[2].properties)).toBe('1700 m / 300 m AGL');
    expect(floorLabel(feature({ floor_m: 0 }).properties)).toBe('GND');
    expect(floorLabel(feature({ floor_agl_m: 600 }).properties)).toBe('600 m AGL');
    expect(floorLabel(DAY.features.features[4].properties)).toBeUndefined();
  });

  it('checks DABS windows, end exclusive', () => {
    const windows = DAY.features.features[1].properties.dabs_windows;
    expect(inWindows(windows, '2026-11-05T14:00:00+01:00')).toBe(true);
    expect(inWindows(windows, '2026-11-05T16:00:00+01:00')).toBe(false);
    expect(inWindows(windows, undefined)).toBe(false);
  });

  it('splits DABS areas by the hour on the time bar', () => {
    const at = (time: string) => airspaceFrame(DAY, time).features[1].properties.cat;
    expect(at('2026-11-05T14:00:00+01:00')).toBe('dabs_now');
    expect(at('2026-11-05T10:00:00+01:00')).toBe('dabs_later');
    const frame = airspaceFrame(DAY, undefined);
    expect(frame.features.map((f) => f.id)).toEqual([0, 1, 2, 3, 4]);
    expect(frame.features[2].properties).toEqual({
      name: 'TMA',
      cat: 'always',
      floor: 1700,
      label: '1700 m / 300 m AGL',
    });
    expect(airspaceFrame(undefined, undefined).features).toEqual([]);
  });

  it('lists the airspaces at a spot lowest first, each once', () => {
    const rows = airspaceRows(DAY, [0, 1, 2, 3, 4], '2026-11-05T14:30:00+01:00');
    expect(rows.map((row) => row.name)).toEqual(['Airfield', 'TMA', 'LSR39B', 'CTA']);
    expect(rows[1].contact).toBe('120.425');
    expect(rows[2].dabs).toEqual({ times: '14:00–16:00 LT', now: true });
    expect(airspaceRows(DAY, [99], undefined)).toEqual([]);
  });

  it('says what the DABS holds, or why it is missing', () => {
    expect(dabsLine(DAY.dabs)).toBe('DABS version 4, issued 05.11.2026 14:45 UTC: 7 activations.');
    expect(
      dabsLine({
        ...DAY.dabs,
        error: 'DABS unavailable: DABS is only published for today and tomorrow',
      }),
    ).toContain('only at times');
  });
});

describe('AirspaceLayer', () => {
  function setUp() {
    let runStarted: ((event: { agent: unknown }) => void) | undefined;
    const fakeCopilotKit = {
      core: {
        subscribe: (subscriber: { onAgentRunStarted: typeof runStarted }) => {
          runStarted = subscriber.onAgentRunStarted;
          return { unsubscribe: () => undefined };
        },
      },
    };
    TestBed.configureTestingModule({
      providers: [
        { provide: CopilotKit, useValue: fakeCopilotKit },
        provideHttpClient(),
        provideHttpClientTesting(),
      ],
    });
    return { layer: TestBed.inject(AirspaceLayer), runStarted: () => runStarted };
  }

  it('loads nothing until switched on, then the selected day', async () => {
    const { layer } = setUp();
    const http = TestBed.inject(HttpTestingController);
    TestBed.inject(ForecastTime).date.set('2026-11-05');
    TestBed.tick();
    http.expectNone(() => true);

    layer.toggle();
    TestBed.tick();
    http.expectOne('/api/layers/airspace?date=2026-11-05').flush(DAY);
    await TestBed.inject(ApplicationRef).whenStable();
    expect(layer.day()?.features.features.length).toBe(5);

    layer.toggle();
    expect(layer.day()).toBeUndefined();
    http.verify();
  });

  it('switches on for the agent event, with its day and point', () => {
    const { layer, runStarted } = setUp();
    let onCustomEvent: ((params: { event: { name: string; value: unknown } }) => void) | undefined;
    const agent = {
      subscribe: vi.fn((subscriber: { onCustomEvent: typeof onCustomEvent }) => {
        onCustomEvent = subscriber.onCustomEvent;
        return { unsubscribe: () => undefined };
      }),
    };
    runStarted()?.({ agent });
    onCustomEvent?.({ event: { name: 'launch_sites', value: {} } });
    expect(layer.visible()).toBe(false);
    onCustomEvent?.({
      event: {
        name: 'airspace',
        value: { date: '2026-11-06', focus: { latitude: 46.9, longitude: 8.2 } },
      },
    });
    expect(layer.visible()).toBe(true);
    expect(layer.requestedDate()).toBe('2026-11-06');
    expect(layer.focus()).toEqual({ latitude: 46.9, longitude: 8.2 });
  });

  it('ignores a point that is no number', () => {
    const { layer } = setUp();
    layer.show({ date: '2026-11-06', focus: { latitude: '46.9', longitude: 8.2 } });
    expect(layer.visible()).toBe(true);
    expect(layer.focus()).toBeNull();
  });
});
