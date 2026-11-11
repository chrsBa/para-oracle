import { TestBed } from '@angular/core/testing';
import { signal } from '@angular/core';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { vi } from 'vitest';
import { LocationPreference } from '../../chat/location/location-preference';
import { LaunchSites, type LaunchSitesResult } from '../../map/launch-sites/launch-sites';
import { parseRoute, RouteLayer, type Route } from '../../map/route/route';
import { GettingThere } from './getting-there';
import { journey, tripTime, type TripResult } from './trip-plan';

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

describe('journey', () => {
  it('lays the trip out as stops with the rides between them', () => {
    const plan = journey({
      ...RESULT,
      steps: [RESULT.steps[0], { ...RESULT.steps[1], walking_time_minutes: 187 }],
    });
    expect(plan.stops.map((stop) => [stop.name, stop.time])).toEqual([
      ['Zürich HB', '08:05'],
      ['Braunwald', '09:40'],
      ['1 Gumengrat', '12:47'],
    ]);
    expect(plan.stops[1].role).toBe('Bottom · lift valley station');
    expect(plan.stops[2].approx).toBe(true);
    expect(plan).toMatchObject({ leave: '08:05', arrive: '12:47', total: '4 h 42 min' });
    const [ride, hike] = plan.stages;
    expect(ride).toMatchObject({ title: 'Public transport to the bottom', summary: '1 h 35 min' });
    expect(ride.rides.map((r) => [r.line, r.text, r.meta])).toEqual([
      ['IR 35', 'Linthal', '08:05–09:20'],
      [null, 'Walk 5 min', 'to Linthal Braunwaldbahn'],
      ['FUN', 'Braunwald', '09:30–09:40'],
    ]);
    expect(ride.rides[0].details).toEqual(['Platform 7']);
    expect(ride.rides[1].dotted).toBe(true);
    expect(hike).toMatchObject({ title: 'Hike up', summary: 'about 3 h 07 min' });
    expect(hike.rides[0]).toMatchObject({ text: 'Hike 4.8 km', meta: '+756 m / −3 m' });
  });

  it('counts changes and starts at the bottom when the pilot is already there', () => {
    const plan = journey({
      ...RESULT,
      steps: [
        {
          step: 'up',
          by: 'lift',
          departure: '10:00',
          arrival: '10:20',
          sections: [
            {
              from: 'Braunwald',
              departure: '10:00',
              to: 'Gumen',
              arrival: '10:20',
              line: 'GB',
              lift: true,
            },
          ],
        },
      ],
    });
    expect(plan.stops.map((stop) => stop.name)).toEqual(['Braunwald', '1 Gumengrat']);
    expect(plan.stops[0].role).toBe('Start · at the bottom');
    expect(plan.total).toBe('20 min');
  });

  it('stops at the top station when a lift ends short of the launch and a hike follows', () => {
    const plan = journey({
      ...RESULT,
      steps: [
        {
          step: 'up',
          by: 'lift',
          departure: '10:00',
          arrival: '10:08',
          sections: [
            { from: 'St. Jakob', departure: '10:00', to: 'Gitschenen', arrival: '10:08', lift: true },
          ],
        },
        { ...RESULT.steps[1], from: 'Gitschenen', walking_time_minutes: 180 },
      ],
    });
    expect(plan.stops.map((stop) => [stop.name, stop.role, stop.time])).toEqual([
      ['Braunwald', 'Start · at the bottom', '10:00'],
      ['Gitschenen', 'Top station', '10:08'],
      ['1 Gumengrat', 'Launch', '13:08'],
    ]);
  });

  it('shows a step that failed, without times after it', () => {
    const plan = journey({
      ...RESULT,
      steps: [{ step: 'to_the_bottom', by: 'car', error: 'No key.' }],
    });
    expect(plan.stages[0].rides[0]).toMatchObject({ icon: '⚠️', error: 'No key.' });
    expect(plan.arrive).toBeNull();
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
    const route = signal<Route | null>(null);
    const showRoute = vi.fn((value: unknown) => route.set(parseRoute(value)));
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: LaunchSites, useValue: { result: signal(SITES), selected } },
        { provide: RouteLayer, useValue: { route, showRoute } },
        { provide: LocationPreference, useValue: { auto: signal(false) } },
      ],
    });
    const fixture = TestBed.createComponent(GettingThere);
    fixture.detectChanges();
    return { fixture, selected, route, showRoute, http: TestBed.inject(HttpTestingController) };
  }

  /** A route to the launch, as the backend sends it, with the steps for the panel. */
  const ROUTE = {
    route_id: 'r1',
    mode: 'public_transport',
    from: { name: 'Zürich HB', latitude: 47.378, longitude: 8.54 },
    to: { name: '1 Gumengrat', latitude: 46.96, longitude: 8.9867 },
    legs: [],
    summary: '',
    source: '',
    trip: RESULT,
  };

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
    request.flush({ result: RESULT, route: ROUTE });
    await fixture.whenStable();
    fixture.detectChanges();
    expect(showRoute).toHaveBeenCalledWith(ROUTE);
    expect(fixture.nativeElement.textContent).toContain('Bottom · lift valley station');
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

  it("shows the agent's route to the selected launch instead of planning again", () => {
    const { fixture, selected, route, http } = setup('Zürich HB');
    route.set(parseRoute(ROUTE));
    selected.set(0);
    fixture.detectChanges();
    http.expectNone('/api/route-to-launch');
    expect(fixture.nativeElement.textContent).toContain('Bottom · lift valley station');
    expect(fixture.nativeElement.textContent).toContain('Plan again');
  });

  it("doesn't show a route to another launch", () => {
    const { fixture, selected, route } = setup(null);
    route.set(parseRoute({ ...ROUTE, to: { name: 'Elsewhere', latitude: 46.5, longitude: 7.5 } }));
    selected.set(0);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).not.toContain('Bottom · lift valley station');
  });
});
