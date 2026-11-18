import { linkedSignal, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import type { MapGeoJSONFeature } from 'maplibre-gl';
import { ForecastTime } from '../forecast/forecast-time';
import {
  followDetail,
  keepNorthUp,
  MapPanel,
  selectedPoint,
  type WindSelection,
} from './map-panel';
import { WindData, type WindDay, type WindPointProperties } from './wind/wind-api';
import { WindDetail, type WindDetailDay } from './wind/wind-detail';
import { LaunchSites, type LaunchSitesResult } from './launch-sites/launch-sites';
import { AirspaceLayer } from './airspace/airspace';
import { CloudLayer } from './clouds/clouds';
import { RouteLayer } from './route/route';
import { PlanStore } from '../plan/plan-store';

/** The airspace layer, switched off. */
const AIRSPACE_OFF = {
  provide: AirspaceLayer,
  useValue: {
    visible: signal(false),
    day: signal(undefined),
    focus: signal(null),
    requestedDate: signal(null),
  },
};

/** The cloud layer, switched off. */
const CLOUDS_OFF = {
  provide: CloudLayer,
  useValue: {
    visible: signal(false),
    day: signal(undefined),
    error: signal(null),
    mode: signal('cover'),
    resource: { isLoading: signal(false) },
    toggle: vi.fn(),
    focus: signal(null),
    requestedDate: signal(null),
  },
};

/** No route on the map. */
const NO_ROUTE = {
  provide: RouteLayer,
  useValue: {
    route: signal(null),
    visible: signal(true),
    shown: signal(null),
    shownTrails: signal({ type: 'FeatureCollection', features: [] }),
  },
};

const HOURS = ['2026-11-02T06:00:00+01:00', '2026-11-02T07:00:00+01:00'];

function point(lng: number, lat: number, lvl: number, speed: number) {
  const properties: WindPointProperties = {
    lvl,
    elev: 1000,
    s: [speed, speed + 1],
    d: [270, 280],
    g: [null, null],
  };
  const geometry = { type: 'Point' as const, coordinates: [lng, lat] };
  return { type: 'Feature' as const, geometry, properties };
}

function baseDay(stale = false): WindDay {
  return {
    date: '2026-11-02',
    days: ['2026-11-02'],
    level: '10 m above ground',
    units: { speed: 'km/h', direction: 'degrees the wind blows from (0 = north)' },
    source: 'MeteoSwiss ICON-CH1/ICON-CH2 via Open-Meteo',
    runs: { 'ICON-CH1': '2026-11-02T03:00:00Z', 'ICON-CH2': '2026-11-02T00:00:00Z' },
    fetched_at: '2026-11-02T05:41:12Z',
    stale,
    hours: HOURS.map((time) => ({ time, model: 'ICON-CH1', earlier_run: false })),
    points: {
      type: 'FeatureCollection',
      features: [point(7.8, 46.6, 0, 20), point(8.0, 46.6, 1, 22)],
    },
  };
}

function detailDay(...features: ReturnType<typeof point>[]): WindDetailDay {
  return {
    date: '2026-11-02',
    level: 3,
    base_fetched_at: '2026-11-02T05:41:12Z',
    runs: { 'ICON-CH1': '2026-11-02T03:00:00Z', 'ICON-CH2': '2026-11-02T00:00:00Z' },
    fetched_at: '2026-11-02T08:02:00Z',
    hours: HOURS,
    points: { type: 'FeatureCollection', features },
  };
}

const A = point(7.851, 46.649, 3, 5);
const B = point(7.902, 46.651, 3, 7);
const C = point(7.876, 46.674, 4, 9);

describe('selectedPoint', () => {
  it('looks the selection up in its own source', () => {
    const detail = detailDay(A, B);
    const base = selectedPoint({ source: 'base', index: 1 }, baseDay(), detail);
    expect(base?.geometry.coordinates).toEqual([8.0, 46.6]);
    expect(selectedPoint({ source: 'detail', index: 1 }, baseDay(), detail)).toBe(B);
    expect(selectedPoint({ source: 'detail', index: 0 }, baseDay(), undefined)).toBeUndefined();
    expect(selectedPoint(null, baseDay(), detail)).toBeUndefined();
  });
});

describe('followDetail', () => {
  const selection: WindSelection = { source: 'detail', index: 1 };

  it('keeps a detail arrow that is still there, under its new index', () => {
    expect(followDetail(selection, detailDay(A, B), detailDay(C, B, A))).toEqual({
      source: 'detail',
      index: 1,
    });
    expect(followDetail(selection, detailDay(A, B), detailDay(B))).toEqual({
      source: 'detail',
      index: 0,
    });
  });

  it('closes when the point is gone or no detail is shown', () => {
    expect(followDetail(selection, detailDay(A, B), detailDay(A, C))).toBeNull();
    expect(followDetail(selection, detailDay(A, B), undefined)).toBeNull();
  });

  it('leaves base selections and empty selections alone', () => {
    const base: WindSelection = { source: 'base', index: 1 };
    expect(followDetail(base, detailDay(A, B), undefined)).toBe(base);
    expect(followDetail(null, detailDay(A, B), detailDay(B))).toBeNull();
  });
});

describe('keepNorthUp', () => {
  it('turns off rotating and tilting, so getBounds() is the visible area', () => {
    const map = {
      dragRotate: { disable: vi.fn() },
      touchPitch: { disable: vi.fn() },
      touchZoomRotate: { disableRotation: vi.fn() },
      keyboard: { disableRotation: vi.fn() },
      setMaxPitch: vi.fn(),
    };
    keepNorthUp(map as unknown as Parameters<typeof keepNorthUp>[0]);
    expect(map.dragRotate.disable).toHaveBeenCalled();
    expect(map.touchPitch.disable).toHaveBeenCalled();
    // Pinch zoom stays; only its rotation goes.
    expect(map.touchZoomRotate.disableRotation).toHaveBeenCalled();
    expect(map.keyboard.disableRotation).toHaveBeenCalled();
    expect(map.setMaxPitch).toHaveBeenCalledWith(0);
  });
});

describe('MapPanel popup', () => {
  const day = signal<WindDay | undefined>(baseDay());
  const detail = signal<WindDetailDay | undefined>(undefined);
  let panel: MapPanel;

  /** The protected members the template binds to. */
  const popup = () => panel['popup']();
  const launchResult = signal<LaunchSitesResult | null>(null);
  const select = (source: WindSelection['source'], id: number) =>
    panel['select'](source, [{ id } as MapGeoJSONFeature]);

  beforeEach(() => {
    // jsdom has no canvas; the arrow images are left out, as drawArrow does without a context.
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
    day.set(baseDay());
    detail.set(detailDay(A, B));
    launchResult.set(null);
    // No map in jsdom: only the component's state is tested, not the template.
    TestBed.overrideComponent(MapPanel, { set: { template: '', imports: [] } });
    TestBed.configureTestingModule({
      providers: [
        { provide: WindData, useValue: { day } },
        { provide: WindDetail, useValue: { day: detail, setView: vi.fn() } },
        {
          provide: LaunchSites,
          useValue: {
            result: launchResult,
            shown: launchResult,
            selected: linkedSignal({ source: launchResult, computation: () => null }),
          },
        },
        AIRSPACE_OFF,
        CLOUDS_OFF,
        NO_ROUTE,
      ],
    });
    TestBed.inject(ForecastTime).hourIndex.set(1);
    panel = TestBed.createComponent(MapPanel).componentInstance;
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('opens on a detail arrow with the base hour and follows the hour', () => {
    select('detail', 1);
    expect(popup()).toMatchObject({
      lngLat: [7.902, 46.651],
      time: '07:00',
      model: 'ICON-CH1',
      speed: 8,
    });

    TestBed.inject(ForecastTime).hourIndex.set(0);
    expect(popup()?.speed).toBe(7);
  });

  it('stays open when the new detail still has the point, and closes when it is gone', () => {
    select('detail', 1);
    detail.set(detailDay(C, A, B));
    expect(popup()?.lngLat).toEqual([7.902, 46.651]);

    detail.set(detailDay(A, C));
    expect(popup()).toBeNull();
  });

  it('keeps a base arrow open when the detail changes, and notes stale data only for it', () => {
    day.set(baseDay(true));
    select('base', 0);
    detail.set(undefined);
    expect(popup()).toMatchObject({ lngLat: [7.8, 46.6], speed: 21 });
    expect(popup()?.fetched).not.toBeNull();

    detail.set(detailDay(A));
    select('detail', 0);
    expect(popup()?.fetched).toBeNull();
  });
});

describe('MapPanel launch card', () => {
  const launchResult = signal<LaunchSitesResult | null>(null);
  const windHour = signal<{ time: string } | undefined>(undefined);
  let panel: MapPanel;

  const result: LaunchSitesResult = {
    result_id: 'abc',
    date: '2026-11-06',
    hours_local: '09:00-18:00 Europe/Zurich',
    limits: { wind_kmh_below: 30, gusts_kmh_below: 35 },
    fetched_at: '2026-11-05T16:00:00Z',
    source: 'test',
    hours: ['2026-11-06T14:00:00+01:00'],
    sites: [
      {
        site_id: 'a/1',
        name: '1 Chalet, 1310 m',
        area: 'Interlaken',
        latitude: 46.7,
        longitude: 7.82,
        altitude_m: 1310,
        difficulty: 'Leicht',
        wind_on_poster: 'alle',
        daylight: '07:14-17:08',
        status: 'fits',
        hours_that_fit: ['09:00-12:00', '15:00'],
        wind_kmh_max: 12.5,
        gust_kmh_max: 20,
        wind_from_deg: [200, 250],
        hourly: [[18.4, 225, 27.6, true]],
      },
      {
        site_id: 'a/2',
        name: '2 Bergbo',
        area: 'Interlaken',
        latitude: 46.71,
        longitude: 7.83,
        altitude_m: null,
        difficulty: null,
        wind_on_poster: 'S',
        daylight: '07:14-17:08',
        status: 'no_fit',
        hours_failing: { wind_direction: 6, gusts: 2 },
      },
    ],
  };

  beforeEach(() => {
    localStorage.clear();
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(null);
    TestBed.overrideComponent(MapPanel, { set: { template: '', imports: [] } });
    TestBed.configureTestingModule({
      providers: [
        {
          provide: WindData,
          useValue: { day: signal(undefined), days: signal([]), hour: windHour },
        },
        { provide: WindDetail, useValue: { day: signal(undefined), setView: vi.fn() } },
        {
          provide: LaunchSites,
          useValue: {
            result: launchResult,
            shown: launchResult,
            selected: linkedSignal({ source: launchResult, computation: () => null }),
          },
        },
        AIRSPACE_OFF,
        CLOUDS_OFF,
        NO_ROUTE,
      ],
    });
    launchResult.set(result);
    windHour.set(undefined);
    panel = TestBed.createComponent(MapPanel).componentInstance;
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('docks the clicked launch’s card over the map', () => {
    expect(panel['mapCard']()).toBeNull();
    panel['selectSite']([{ id: 1 } as MapGeoJSONFeature]);
    expect(panel['mapCard']()?.site.name).toBe('2 Bergbo');
    expect(panel['mapCard']()?.result.result_id).toBe('abc');
    panel['closeCard']();
    expect(panel['mapCard']()).toBeNull();
  });

  it('closes the card when a new result arrives', () => {
    panel['selectSite']([{ id: 0 } as MapGeoJSONFeature]);
    launchResult.set({ ...result, result_id: 'def' });
    expect(panel['mapCard']()).toBeNull();
  });

  it('shows the plan’s launch on its pin, as it was added', () => {
    const plan = TestBed.inject(PlanStore);
    expect(panel['planLaunchData']().features).toEqual([]);
    plan.setLaunch(result, result.sites[0]);
    expect(panel['planLaunchData']().features[0].properties.label).toBe('Your plan: 1 Chalet, 1310 m');

    launchResult.set({ ...result, result_id: 'def', sites: [] });
    panel['openPlanCard']();
    expect(panel['mapCard']()?.site.site_id).toBe('a/1');
    expect(panel['mapCard']()?.result.result_id).toBe('abc');
  });
});
