import { signal, type WritableSignal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
  type TestRequest,
} from '@angular/common/http/testing';
import { BACKEND_URL } from '../../backend-url';
import { ForecastTime } from '../../forecast/forecast-time';
import { WindData, type WindDay } from './wind-api';
import {
  describeDetailError,
  detailBox,
  matchesBase,
  retryDelay,
  WindDetail,
  type MapView,
  type WindDetailDay,
} from './wind-detail';

const URL = `${BACKEND_URL}/api/layers/wind/detail`;

function hourTimes(date: string, count: number): string[] {
  return Array.from(
    { length: count },
    (_, i) => `${date}T${String(6 + i).padStart(2, '0')}:00:00+01:00`,
  );
}

function baseDay(date: string, fetched_at = '2026-11-02T05:41:12Z', hourCount = 3): WindDay {
  return {
    date,
    days: ['2026-11-02', '2026-11-03'],
    level: '10 m above ground',
    units: { speed: 'km/h', direction: 'degrees the wind blows from (0 = north)' },
    source: 'MeteoSwiss ICON-CH1/ICON-CH2 via Open-Meteo',
    runs: { 'ICON-CH1': '2026-11-02T03:00:00Z', 'ICON-CH2': '2026-11-02T00:00:00Z' },
    fetched_at,
    stale: false,
    hours: hourTimes(date, hourCount).map((time) => ({
      time,
      model: 'ICON-CH1',
      earlier_run: false,
    })),
    points: { type: 'FeatureCollection', features: [] },
  };
}

function detailDay(
  date: string,
  { base_fetched_at = '2026-11-02T05:41:12Z', hours = hourTimes(date, 3) } = {},
): WindDetailDay {
  return {
    date,
    level: 3,
    base_fetched_at,
    runs: { 'ICON-CH1': '2026-11-02T03:00:00Z', 'ICON-CH2': '2026-11-02T00:00:00Z' },
    fetched_at: '2026-11-02T08:02:00Z',
    hours,
    points: {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          geometry: { type: 'Point', coordinates: [7.952, 46.651] },
          properties: { lvl: 3, elev: 1210, s: [8, 9, 10], d: [200, 210, 220], g: [12, 14, null] },
        },
      ],
    },
  };
}

/** Interlaken at zoom 9.4: snaps to 46.5–47.0° N, 7.6–8.25° E. */
const VIEW: MapView = { south: 46.512, west: 7.613, north: 46.987, east: 8.201, zoom: 9.4 };

describe('detailBox', () => {
  it('asks for nothing below zoom 9', () => {
    expect(detailBox({ ...VIEW, zoom: 8.99 })).toBeNull();
  });

  it('snaps the visible bounds outward to the 0.05° lattice', () => {
    expect(detailBox(VIEW)).toEqual({ south: 46.5, west: 7.6, north: 47, east: 8.25, level: 3 });
  });

  it('keeps bounds that already lie on the lattice and asks for level 4 from zoom 10', () => {
    const view = { south: 46.05, west: 7.15, north: 46.35, east: 7.45, zoom: 10.2 };
    expect(detailBox(view)).toEqual({
      south: 46.05,
      west: 7.15,
      north: 46.35,
      east: 7.45,
      level: 4,
    });
  });

  it('clamps the box to the grid', () => {
    const view = { south: 45.5, west: 5.5, north: 46.01, east: 6.2, zoom: 9 };
    expect(detailBox(view)).toEqual({ south: 45.8, west: 5.8, north: 46.05, east: 6.2, level: 3 });
  });

  it('asks for nothing outside the grid', () => {
    expect(detailBox({ ...VIEW, south: 44.9, north: 45.6 })).toBeNull();
    expect(detailBox({ ...VIEW, west: 10.7, east: 11.2 })).toBeNull();
  });
});

describe('matchesBase', () => {
  const base = baseDay('2026-11-02');

  it('compares the hours as instants', () => {
    const utc = ['2026-11-02T05:00:00Z', '2026-11-02T06:00:00Z', '2026-11-02T07:00:00Z'];
    expect(matchesBase({ date: '2026-11-02', hours: utc }, base)).toBe(true);
  });

  it('rejects another date or other hours', () => {
    expect(matchesBase({ date: '2026-11-03', hours: hourTimes('2026-11-02', 3) }, base)).toBe(
      false,
    );
    expect(matchesBase({ date: '2026-11-02', hours: hourTimes('2026-11-02', 2) }, base)).toBe(
      false,
    );
    const shifted = hourTimes('2026-11-02', 4).slice(1);
    expect(matchesBase({ date: '2026-11-02', hours: shifted }, base)).toBe(false);
  });
});

describe('describeDetailError', () => {
  const now = new Date('2026-11-02T09:20:00Z');

  it('names the Swiss time when the daily budget frees up again', () => {
    const error = new HttpErrorResponse({
      status: 429,
      error: {
        detail: 'Finer wind arrows are paused until 14:05 …',
        retry_at: '2026-11-02T13:05:00Z',
      },
    });
    expect(describeDetailError(error, now)).toEqual({
      state: 'paused',
      message: 'Finer arrows paused until 14:05 (free data limit).',
    });
    const tomorrow = new HttpErrorResponse({
      status: 429,
      error: { retry_at: '2026-11-03T07:00:00Z' },
    });
    expect(describeDetailError(tomorrow, now).message).toBe(
      'Finer arrows paused until Tue 08:00 (free data limit).',
    );
  });

  it('says the finer arrows are unavailable for anything else', () => {
    const busy = new HttpErrorResponse({ status: 503, error: { detail: 'Open-Meteo is busy' } });
    const unreadable = new HttpErrorResponse({ status: 429, error: { retry_at: 'soon' } });
    for (const error of [busy, unreadable, new HttpErrorResponse({ status: 0 }), new Error('x')]) {
      expect(describeDetailError(error, now)).toEqual({
        state: 'error',
        message: 'Finer arrows unavailable right now.',
      });
    }
  });

  it('asks to zoom in when the box holds too many points', () => {
    const error = new HttpErrorResponse({ status: 422, error: { detail: 'Zoom in further' } });
    expect(describeDetailError(error, now).message).toBe('Zoom in further for finer arrows.');
  });
});

describe('WindDetail', () => {
  let http: HttpTestingController;
  let time: ForecastTime;
  let detail: WindDetail;
  let wind: {
    day: WritableSignal<WindDay | undefined>;
    reload: ReturnType<typeof vi.fn>;
  };

  /** Lets the resource send its request (or the effects react to a response). */
  async function settle(): Promise<void> {
    TestBed.tick();
    await Promise.resolve();
    TestBed.tick();
  }

  /** Reports a view and waits out the debounce. */
  async function move(view: MapView): Promise<void> {
    detail.setView(view);
    vi.advanceTimersByTime(300);
    await settle();
  }

  async function respond(request: TestRequest, day: WindDetailDay): Promise<void> {
    request.flush(day);
    await settle();
  }

  beforeEach(() => {
    // Microtasks stay real: the resource needs them to send and resolve.
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] });
    vi.setSystemTime(new Date('2026-11-02T09:20:00Z')); // 10:20 Swiss
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: WindData,
          useFactory: () =>
            (wind = { day: signal<WindDay | undefined>(undefined), reload: vi.fn() }),
        },
      ],
    });
    http = TestBed.inject(HttpTestingController);
    time = TestBed.inject(ForecastTime);
    detail = TestBed.inject(WindDetail);
    time.date.set('2026-11-02');
  });

  afterEach(() => {
    http.verify();
    vi.useRealTimers();
  });

  it('asks for the snapped box once the base day of the selected date has loaded', async () => {
    await move(VIEW);
    http.expectNone((req) => req.url === URL);

    wind.day.set(baseDay('2026-11-03'));
    await settle();
    http.expectNone((req) => req.url === URL);

    wind.day.set(baseDay('2026-11-02'));
    await settle();
    const request = http.expectOne((req) => req.url === URL);
    const params = request.request.params;
    const keys = ['date', 'south', 'west', 'north', 'east', 'level'];
    expect(keys.map((key) => params.get(key))).toEqual([
      '2026-11-02',
      '46.5',
      '7.6',
      '47',
      '8.25',
      '3',
    ]);
    expect(detail.status()).toEqual({ state: 'loading', message: 'Loading finer arrows…' });

    await respond(request, detailDay('2026-11-02'));
    expect(detail.day()?.points.features).toHaveLength(1);
    expect(detail.status()).toBeNull();
  });

  it('waits until the map is still and ignores moves within the same box', async () => {
    wind.day.set(baseDay('2026-11-02'));
    detail.setView({ ...VIEW, zoom: 10.5 });
    vi.advanceTimersByTime(200);
    detail.setView(VIEW);
    vi.advanceTimersByTime(299);
    await settle();
    http.expectNone((req) => req.url === URL);
    vi.advanceTimersByTime(1);
    await settle();
    await respond(
      http.expectOne((req) => req.url === URL),
      detailDay('2026-11-02'),
    );

    await move({ ...VIEW, south: 46.53, east: 8.22 });
    http.expectNone((req) => req.url === URL);
  });

  it('asks for nothing and drops the finer arrows below zoom 9', async () => {
    wind.day.set(baseDay('2026-11-02'));
    await move(VIEW);
    await respond(
      http.expectOne((req) => req.url === URL),
      detailDay('2026-11-02'),
    );
    expect(detail.day()).toBeDefined();

    await move({ ...VIEW, zoom: 8.6 });
    http.expectNone((req) => req.url === URL);
    expect(detail.day()).toBeUndefined();
    expect(detail.status()).toBeNull();
  });

  it('keeps the last detail while the next box loads', async () => {
    wind.day.set(baseDay('2026-11-02'));
    await move(VIEW);
    const first = detailDay('2026-11-02');
    await respond(
      http.expectOne((req) => req.url === URL),
      first,
    );

    await move({ ...VIEW, west: 7.9, east: 8.5 });
    const request = http.expectOne((req) => req.url === URL);
    expect(detail.day()).toBe(first);
    await respond(request, detailDay('2026-11-02'));
    expect(detail.day()).not.toBe(first);
  });

  it('hides a detail whose date or hours differ from the base day', async () => {
    wind.day.set(baseDay('2026-11-02'));
    await move(VIEW);
    const shifted = hourTimes('2026-11-02', 4).slice(1);
    await respond(
      http.expectOne((req) => req.url === URL),
      detailDay('2026-11-02', { hours: shifted }),
    );
    expect(detail.day()).toBeUndefined();

    await move({ ...VIEW, west: 7.9, east: 8.5 });
    await respond(
      http.expectOne((req) => req.url === URL),
      detailDay('2026-11-03'),
    );
    expect(detail.day()).toBeUndefined();
  });

  it('reloads the base day once when the detail is aligned to a newer snapshot', async () => {
    wind.day.set(baseDay('2026-11-02'));
    await move(VIEW);
    const newer = { base_fetched_at: '2026-11-02T08:01:30Z' };
    await respond(
      http.expectOne((req) => req.url === URL),
      detailDay('2026-11-02', newer),
    );
    expect(wind.reload).toHaveBeenCalledTimes(1);

    // Another box aligned to the same snapshot doesn't reload again.
    await move({ ...VIEW, west: 7.9, east: 8.5 });
    await respond(
      http.expectOne((req) => req.url === URL),
      detailDay('2026-11-02', newer),
    );
    expect(wind.reload).toHaveBeenCalledTimes(1);

    // The newer base asks for the box again, so both are aligned to one snapshot.
    wind.day.set(baseDay('2026-11-02', '2026-11-02T08:01:30.000Z'));
    await settle();
    await respond(
      http.expectOne((req) => req.url === URL),
      detailDay('2026-11-02', newer),
    );
    expect(detail.day()?.base_fetched_at).toBe('2026-11-02T08:01:30Z');
    expect(wind.reload).toHaveBeenCalledTimes(1);
  });

  it('pauses on 429 without asking again until the map moves', async () => {
    wind.day.set(baseDay('2026-11-02'));
    await move(VIEW);
    const first = detailDay('2026-11-02');
    await respond(
      http.expectOne((req) => req.url === URL),
      first,
    );

    await move({ ...VIEW, west: 7.9, east: 8.5 });
    http
      .expectOne((req) => req.url === URL)
      .flush(
        { detail: 'Finer wind arrows are paused until 14:05.', retry_at: '2026-11-02T13:05:00Z' },
        { status: 429, statusText: 'Too Many Requests', headers: { 'Retry-After': '13500' } },
      );
    await settle();
    expect(detail.status()).toEqual({
      state: 'paused',
      message: 'Finer arrows paused until 14:05 (free data limit).',
    });
    // The arrows already loaded are still real data of this base day.
    expect(detail.day()).toBe(first);

    vi.advanceTimersByTime(60_000);
    await settle();
    http.expectNone((req) => req.url === URL);

    await move(VIEW);
    await respond(
      http.expectOne((req) => req.url === URL),
      detailDay('2026-11-02'),
    );
    expect(detail.status()).toBeNull();
    expect(detail.day()).toBeDefined();
  });

  it('asks again at retry_at, so the pause line never outlasts the pause', async () => {
    wind.day.set(baseDay('2026-11-02'));
    await move(VIEW);
    http
      .expectOne((req) => req.url === URL)
      .flush(
        { detail: 'Finer wind arrows are paused until 10:25.', retry_at: '2026-11-02T09:25:00Z' },
        { status: 429, statusText: 'Too Many Requests', headers: { 'Retry-After': '300' } },
      );
    await settle();
    expect(detail.status()?.message).toBe('Finer arrows paused until 10:25 (free data limit).');

    // 09:20 now: not before 09:25 (plus a second's margin).
    vi.advanceTimersByTime(300_000);
    await settle();
    http.expectNone((req) => req.url === URL);
    vi.advanceTimersByTime(1_000);
    await settle();
    expect(detail.status()?.state).toBe('loading');
    await respond(
      http.expectOne((req) => req.url === URL),
      detailDay('2026-11-02'),
    );
    expect(detail.status()).toBeNull();
    expect(detail.day()).toBeDefined();
  });

  it('drops the retry_at timer when the map moves first', async () => {
    wind.day.set(baseDay('2026-11-02'));
    await move(VIEW);
    http
      .expectOne((req) => req.url === URL)
      .flush(
        { detail: 'Paused.', retry_at: '2026-11-02T09:25:00Z' },
        { status: 429, statusText: 'Too Many Requests' },
      );
    await settle();
    await move({ ...VIEW, west: 7.9, east: 8.5 });
    await respond(
      http.expectOne((req) => req.url === URL),
      detailDay('2026-11-02'),
    );
    vi.advanceTimersByTime(600_000);
    await settle();
    http.expectNone((req) => req.url === URL);
  });

  it('keeps the last detail after an upstream error and asks again three times', async () => {
    wind.day.set(baseDay('2026-11-02'));
    await move(VIEW);
    const first = detailDay('2026-11-02');
    await respond(
      http.expectOne((req) => req.url === URL),
      first,
    );

    await move({ ...VIEW, west: 7.9, east: 8.5 });
    const unavailable = async () => {
      http
        .expectOne((req) => req.url === URL)
        .flush(
          { detail: 'Wind data unavailable.' },
          { status: 503, statusText: 'Service Unavailable' },
        );
      await settle();
    };
    await unavailable();
    expect(detail.day()).toBe(first);
    expect(detail.status()).toEqual({
      state: 'error',
      message: 'Finer arrows unavailable right now.',
    });

    for (const wait of [30_000, 60_000, 120_000]) {
      vi.advanceTimersByTime(wait - 1);
      await settle();
      http.expectNone((req) => req.url === URL);
      vi.advanceTimersByTime(1);
      await settle();
      await unavailable();
    }
    // Three tries are enough: the next move asks again, and counts its tries afresh.
    vi.advanceTimersByTime(600_000);
    await settle();
    http.expectNone((req) => req.url === URL);
    expect(detail.day()).toBe(first);

    await move(VIEW);
    await unavailable();
    vi.advanceTimersByTime(30_000);
    await settle();
    await respond(
      http.expectOne((req) => req.url === URL),
      detailDay('2026-11-02'),
    );
    expect(detail.status()).toBeNull();
  });

  it('asks again after a 503 once its Retry-After has passed', async () => {
    wind.day.set(baseDay('2026-11-02'));
    await move(VIEW);
    http
      .expectOne((req) => req.url === URL)
      .flush(
        { detail: 'A newer model run is on its way; finer arrows in a few minutes.' },
        { status: 503, statusText: 'Service Unavailable', headers: { 'Retry-After': '120' } },
      );
    await settle();
    vi.advanceTimersByTime(120_000);
    await settle();
    http.expectNone((req) => req.url === URL);
    vi.advanceTimersByTime(1_000);
    await settle();
    await respond(
      http.expectOne((req) => req.url === URL),
      detailDay('2026-11-02'),
    );
    expect(detail.status()).toBeNull();
  });
});

describe('retryDelay', () => {
  const now = new Date('2026-11-02T09:20:00Z');
  const unavailable = new HttpErrorResponse({ status: 503 });

  it('backs off after a 503 without Retry-After and gives up after three', () => {
    expect([0, 1, 2, 3].map((failures) => retryDelay(unavailable, failures, now))).toEqual([
      30_000,
      60_000,
      120_000,
      null,
    ]);
  });

  it('waits for nothing else but a 429 or a 503', () => {
    expect(retryDelay(new HttpErrorResponse({ status: 422 }), 0, now)).toBeNull();
    expect(retryDelay(new HttpErrorResponse({ status: 0 }), 0, now)).toBeNull();
  });
});
