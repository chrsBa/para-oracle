import { TestBed } from '@angular/core/testing';
import { signal } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { vi } from 'vitest';
import { LocationPreference } from '../../chat/location/location-preference';
import { LaunchSites, type LaunchSitesResult } from '../../map/launch-sites/launch-sites';
import { RouteLayer } from '../../map/route/route';
import { GettingThere } from './getting-there';
import { stepRows, tripTime, type TripResult } from './trip-plan';

// 2026-11-10 07:00 in Switzerland (CET, UTC+1).
const MORNING = new Date('2026-11-10T06:00:00Z');

describe('tripTime', () => {
  it('aims at the first fitting hour when there is time to get there', () => {
    expect(tripTime({ hours_that_fit: ['11:00-14:00'] }, '2026-11-10', MORNING)).toEqual({
      date: '2026-11-10',
      time: '11:00',
      arriveBy: true,
    });
  });

  it('leaves now when the fitting hour is too close or gone', () => {
    expect(tripTime({ hours_that_fit: ['09:00-14:00'] }, '2026-11-10', MORNING)).toEqual({
      date: '2026-11-10',
      time: null,
      arriveBy: false,
    });
  });

  it('on a later day: the fitting hour, else 08:00', () => {
    expect(tripTime({ hours_that_fit: ['09:00-10:00'] }, '2026-11-12', MORNING).arriveBy).toBe(
      true,
    );
    expect(tripTime({}, '2026-11-12', MORNING)).toEqual({
      date: '2026-11-12',
      time: '08:00',
      arriveBy: false,
    });
  });
});

const RESULT: TripResult = {
  from_found: 'Zürich HB',
  launch: { name: '1 Gumengrat' },
  bottom: { name: 'Braunwald', kind: 'lift valley station' },
  steps: [
    {
      step: 'to_the_bottom',
      by: 'public_transport',
      departure: '08:05',
      arrival: '09:40',
      sections: [
        {
          from: 'Zürich HB',
          departure: '08:05',
          to: 'Linthal',
          arrival: '09:20',
          line: 'IR 35',
          platform: '7',
        },
        {
          from: 'Linthal',
          departure: '09:20',
          to: 'Linthal Braunwaldbahn',
          arrival: '09:25',
          walk_minutes: 5,
        },
        {
          from: 'Linthal Braunwaldbahn',
          departure: '09:30',
          to: 'Braunwald',
          arrival: '09:40',
          line: 'FUN',
          lift: true,
        },
      ],
    },
    {
      step: 'up',
      by: 'hike',
      distance_km: 4.8,
      ascent_m: 756,
      descent_m: 3,
      walking_time: '3 h 07 min',
      trail_grades: [{ grade: 'hiking or mountain trail', km: 4.8 }],
    },
  ],
  notes: ['Check the lift with the operator.'],
  source: 'Timetable data: opentransportdata.swiss',
};

describe('stepRows', () => {
  it('shows each step in one line with its details', () => {
    const [ride, hike] = stepRows(RESULT);
    expect(ride.title).toBe('08:05 → 09:40 to Braunwald, 1 change, 1 lift');
    expect(ride.details[0]).toBe('IR 35 08:05 Zürich HB → 09:20 Linthal (platform 7)');
    expect(ride.details[1]).toBe('Walk 5 min to Linthal Braunwaldbahn');
    expect(hike.icon).toBe('🥾');
    expect(hike.title).toBe('Hike 4.8 km, +756 m / -3 m, about 3 h 07 min');
  });

  it('shows a step that failed', () => {
    const rows = stepRows({
      ...RESULT,
      steps: [{ step: 'to_the_bottom', by: 'car', error: 'No key.' }],
    });
    expect(rows[0]).toMatchObject({ icon: '⚠️', error: 'No key.' });
  });
});

describe('GettingThere', () => {
  const SITES = {
    date: '2026-11-12',
    sites: [
      {
        site_id: 'braunwald/1-gumengrat',
        name: '1 Gumengrat',
        area: 'Braunwald',
        access: 'Mit der Standseilbahn und der Kombibahn Gumen, dann Aufstieg zum Gumengrat.',
        latitude: 46.96,
        longitude: 8.9867,
        hours_that_fit: ['11:00-14:00'],
      },
    ],
  } as unknown as LaunchSitesResult;

  function setup(start: string | null) {
    localStorage.clear();
    if (start) {
      localStorage.setItem('para-oracle.trip.start', start);
    }
    const selected = signal<number | null>(null);
    const showRoute = vi.fn();
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: LaunchSites, useValue: { result: signal(SITES), selected } },
        { provide: RouteLayer, useValue: { showRoute } },
        { provide: LocationPreference, useValue: { auto: signal(false) } },
      ],
    });
    const fixture = TestBed.createComponent(GettingThere);
    fixture.detectChanges();
    return { fixture, selected, showRoute, http: TestBed.inject(HttpTestingController) };
  }

  afterEach(() => localStorage.clear());

  it('shows nothing until a launch is selected, then the poster access text', () => {
    const { fixture, selected } = setup(null);
    expect(fixture.nativeElement.textContent.trim()).toBe('');
    selected.set(0);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Getting there · 1 Gumengrat');
    expect(fixture.nativeElement.textContent).toContain('Mit der Standseilbahn');
  });

  it('plans at once with a remembered start, aiming at the first fitting hour, and draws it', async () => {
    const { fixture, selected, showRoute, http } = setup('Zürich HB');
    selected.set(0);
    fixture.detectChanges();
    const request = http.expectOne((r) => r.url === '/api/route-to-launch');
    expect(request.request.params.get('from_place')).toBe('Zürich HB');
    expect(request.request.params.get('date')).toBe('2026-11-12');
    expect(request.request.params.get('time')).toBe('11:00');
    expect(request.request.params.get('arrive_by')).toBe('true');
    request.flush({ result: RESULT, route: { route_id: 'r1' } });
    await fixture.whenStable();
    fixture.detectChanges();
    expect(showRoute).toHaveBeenCalledWith({ route_id: 'r1' });
    expect(fixture.nativeElement.textContent).toContain('08:05 → 09:40 to Braunwald');
    expect(fixture.nativeElement.textContent).toContain('Check the lift with the operator.');
  });

  it('waits for a start when none is known, and shows the backend error', async () => {
    const { fixture, selected, http } = setup(null);
    selected.set(0);
    fixture.detectChanges();
    http.expectNone('/api/route-to-launch');
    const input = fixture.nativeElement.querySelector('input[type=text]') as HTMLInputElement;
    input.value = 'Nowhere';
    input.dispatchEvent(new Event('input'));
    (fixture.nativeElement.querySelector('button.plan') as HTMLButtonElement).click();
    const request = http.expectOne((r) => r.url === '/api/route-to-launch');
    request.flush(
      { detail: 'Neither swisstopo nor the Swiss timetable knows Nowhere.' },
      { status: 404, statusText: 'Not Found' },
    );
    await fixture.whenStable();
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('knows Nowhere');
    expect(localStorage.getItem('para-oracle.trip.start')).toBe('Nowhere');
  });
});
