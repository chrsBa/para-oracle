import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
  type TestRequest,
} from '@angular/common/http/testing';
import { BACKEND_URL } from '../../backend-url';
import { ForecastTime } from '../../forecast/forecast-time';
import { WindData, type WindDay } from './wind-api';

const URL = `${BACKEND_URL}/api/layers/wind`;

function windDay(
  date: string,
  hourCount: number,
  days = ['2026-11-02', '2026-11-03', '2026-11-04'],
): WindDay {
  return {
    date,
    days,
    level: '10 m above ground',
    units: { speed: 'km/h', direction: 'degrees the wind blows from (0 = north)' },
    source: 'MeteoSwiss ICON-CH1/ICON-CH2 via Open-Meteo',
    runs: { 'ICON-CH1': '2026-11-02T03:00:00Z', 'ICON-CH2': '2026-11-02T00:00:00Z' },
    fetched_at: '2026-11-02T05:41:12Z',
    stale: false,
    hours: Array.from({ length: hourCount }, (_, i) => ({
      time: `${date}T${String(6 + i).padStart(2, '0')}:00:00+01:00`,
      model: 'ICON-CH1',
      earlier_run: false,
    })),
    points: { type: 'FeatureCollection', features: [] },
  };
}

describe('WindData', () => {
  let http: HttpTestingController;
  let time: ForecastTime;
  let wind: WindData;

  /** Lets the resource send its request (or the effects react to a response). */
  async function settle(): Promise<void> {
    TestBed.tick();
    await Promise.resolve();
    TestBed.tick();
  }

  async function expectRequest(date: string | null): Promise<TestRequest> {
    await settle();
    const request = http.expectOne((req) => req.url === URL);
    expect(request.request.params.get('date')).toBe(date);
    return request;
  }

  async function respond(request: TestRequest, day: WindDay): Promise<void> {
    request.flush(day);
    await settle();
  }

  beforeEach(() => {
    // Only Date is faked: the first load of today starts at the current Swiss hour.
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-11-02T09:20:00Z')); // 10:20 Swiss
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    http = TestBed.inject(HttpTestingController);
    time = TestBed.inject(ForecastTime);
    wind = TestBed.inject(WindData);
  });

  afterEach(() => {
    http.verify();
    vi.useRealTimers();
  });

  it('takes the date from the first answer without fetching that day again', async () => {
    await respond(await expectRequest(null), windDay('2026-11-02', 15));

    expect(time.date()).toBe('2026-11-02');
    expect(wind.day()?.date).toBe('2026-11-02');
    expect(time.hourIndex()).toBe(4); // 10:00, the current Swiss hour
    await settle();
    http.expectNone((req) => req.url === URL);
  });

  it('asks for other days by date and clamps the hour into the new day', async () => {
    await respond(await expectRequest(null), windDay('2026-11-02', 15));
    time.hourIndex.set(12);

    time.date.set('2026-11-03');
    const request = await expectRequest('2026-11-03');
    // The last day stays while the next one loads, so the map and slider don't blink.
    expect(wind.day()?.date).toBe('2026-11-02');
    expect(wind.resource.isLoading()).toBe(true);

    await respond(request, windDay('2026-11-03', 5));
    expect(wind.day()?.date).toBe('2026-11-03');
    expect(time.hourIndex()).toBe(4);
  });

  it('asks for the first day by date once another day was picked', async () => {
    await respond(await expectRequest(null), windDay('2026-11-02', 15));
    time.date.set('2026-11-03');
    await respond(await expectRequest('2026-11-03'), windDay('2026-11-03', 15));

    time.date.set('2026-11-02');
    await respond(await expectRequest('2026-11-02'), windDay('2026-11-02', 15));
    expect(time.date()).toBe('2026-11-02');
  });

  it('keeps the hour index on later loads instead of jumping to the current hour', async () => {
    await respond(await expectRequest(null), windDay('2026-11-02', 15));
    time.date.set('2026-11-03');
    await respond(await expectRequest('2026-11-03'), windDay('2026-11-03', 15));
    time.hourIndex.set(9);

    time.date.set('2026-11-02');
    await respond(await expectRequest('2026-11-02'), windDay('2026-11-02', 15));
    expect(time.hourIndex()).toBe(9);
  });

  it('reloads the selected day by date, so an evening reload stays on today', async () => {
    vi.setSystemTime(new Date('2026-11-02T18:30:00Z')); // 19:30 Swiss: today is the default day
    await respond(await expectRequest(null), windDay('2026-11-02', 15));
    expect(time.date()).toBe('2026-11-02');

    // 21:05 Swiss: a date-less request would now get tomorrow (all of today's hours are past).
    vi.setSystemTime(new Date('2026-11-02T20:05:00Z'));
    wind.reload();
    const request = await expectRequest('2026-11-02');
    await respond(request, { ...windDay('2026-11-02', 15), fetched_at: '2026-11-02T20:04:00Z' });
    expect(time.date()).toBe('2026-11-02');
    expect(wind.day()?.fetched_at).toBe('2026-11-02T20:04:00Z');

    // Once a day is asked for by date, a reload asks for it again the same way.
    wind.reload();
    await respond(await expectRequest('2026-11-02'), windDay('2026-11-02', 15));
    expect(time.date()).toBe('2026-11-02');
  });

  it('clears the day after an error', async () => {
    await respond(await expectRequest(null), windDay('2026-11-02', 15));
    // Read once, as the time bar does: a linkedSignal only remembers values it has computed.
    expect(wind.days()).toHaveLength(3);
    time.date.set('2026-11-09');
    const request = await expectRequest('2026-11-09');
    request.flush(
      { detail: 'No wind forecast for 2026-11-09.' },
      { status: 404, statusText: 'Not Found' },
    );
    await settle();

    expect(wind.resource.status()).toBe('error');
    expect(wind.day()).toBeUndefined();
    // The day picker stays, so another day can still be chosen.
    expect(wind.days()).toEqual(['2026-11-02', '2026-11-03', '2026-11-04']);
  });
});
