import { TestBed } from '@angular/core/testing';
import type { LaunchSite, LaunchSitesResult } from '../map/launch-sites/launch-sites';
import type { Route } from '../map/route/route';
import {
  EMPTY_PLAN,
  PlanStore,
  fitText,
  launchChecks,
  parsePlan,
  planForAgent,
  routeChecks,
  withChecks,
} from './plan-store';

function site(name: string, extra: Partial<LaunchSite> = {}): LaunchSite {
  return {
    site_id: `x/${name.toLowerCase()}`,
    name,
    area: 'Berner Oberland',
    latitude: 46.71,
    longitude: 7.77,
    altitude_m: 1950,
    difficulty: null,
    wind_on_poster: 'S',
    daylight: '07:30-17:00',
    status: 'fits',
    hours_that_fit: ['10:00-14:00'],
    wind_kmh_max: 22,
    gust_kmh_max: 30,
    landings: [
      { name: 'Habkern', latitude: 46.72, longitude: 7.86, altitude_m: 1070, distance_km: 3 },
    ],
    ...extra,
  };
}

const NIEDERHORN = site('Niederhorn');
const NIESEN = site('Niesen');
const RESULT: LaunchSitesResult = {
  result_id: 'abc',
  date: '2026-11-22',
  hours_local: '09:00-18:00 Europe/Zurich',
  limits: { wind_kmh_below: 30, gusts_kmh_below: 35 },
  fetched_at: '2026-11-20T08:00:00Z',
  source: 'test',
  sites: [NIEDERHORN, NIESEN],
};

const ROUTE = {
  route_id: 'r1',
  mode: 'public_transport',
  from: { name: 'Bern', latitude: 46.95, longitude: 7.44 },
  to: { name: 'Niederhorn', latitude: 46.71, longitude: 7.77 },
  legs: [{ mode: 'cableway', label: 'Niederhornbahn', coordinates: [], schematic: false }],
  summary: '1 h 30 min by public transport',
  trails: null,
  source: '',
  trip: null,
} as Route;

describe('fitText and the checks', () => {
  it('says what the search found in a few words', () => {
    expect(fitText(NIEDERHORN)).toBe('fits 10:00-14:00, up to 22 km/h, gusts 30 km/h');
    expect(fitText(site('X', { status: 'no_fit' }))).toBe('no fitting hour in the search');
  });

  it('always checks DABS and NOTAMs, and adds what the warnings call for', () => {
    expect(launchChecks(NIEDERHORN, '2026-11-22')).toEqual([
      'Check the DABS and NOTAMs for 2026-11-22 before you go',
    ]);
    const risky = site('Risky', {
      kind: 'hike_and_fly',
      foehn_warning: { foehn: 'south föhn', level: 'possible', hours: ['12:00-15:00'] },
      local_forecast: { forecast_point: 'X', thunderstorm_risk_hours: ['15:00-18:00'] },
      clouds: { cloud_base_above_launch_m_min: 300 },
    });
    const checks = launchChecks(risky, '2026-11-22');
    expect(checks).toHaveLength(5);
    expect(checks[1]).toContain('South föhn possible 12:00-15:00');
    expect(checks[2]).toContain('Thunderstorms forecast 15:00-18:00');
    expect(checks[3]).toContain('webcams');
    expect(checks[4]).toContain('hike');
    expect(routeChecks(ROUTE)).toHaveLength(1);
    expect(routeChecks({ ...ROUTE, legs: [] })).toEqual([]);
  });

  it('adds only checks not on the list yet', () => {
    const list = withChecks([], ['A', ' a ', '', 'B'], 'pilot');
    expect(list.map((item) => item.text)).toEqual(['A', 'B']);
    expect(list[0]).toMatchObject({ done: false, origin: 'pilot' });
  });
});

describe('parsePlan', () => {
  it('falls back to an empty plan for anything unexpected', () => {
    expect(parsePlan(null)).toBe(EMPTY_PLAN);
    expect(parsePlan('nope')).toBe(EMPTY_PLAN);
    expect(parsePlan('{"day":"2026-11-22"}')).toBe(EMPTY_PLAN); // no version
    expect(parsePlan('{"version":1,"day":"2026-11-22","launch":{"site":{}}}')).toMatchObject({
      day: '2026-11-22',
      launch: null,
    });
  });
});

describe('PlanStore', () => {
  beforeEach(() => localStorage.clear());

  function store(): PlanStore {
    return TestBed.inject(PlanStore);
  }

  it('starts empty and changes only through its methods', () => {
    const plan = store();
    expect(plan.isEmpty()).toBe(true);
    expect(plan.count()).toBe(0);
    plan.setLaunch(RESULT, NIEDERHORN);
    expect(plan.plan().day).toBe('2026-11-22');
    expect(plan.plan().launch?.result).not.toHaveProperty('sites');
    expect(plan.plan().checklist.map((item) => item.origin)).toEqual(['launch']);
    expect(plan.count()).toBe(1);
    expect(plan.changes()).toBe(1);
  });

  it('replacing the launch drops its landing, route and their checks, but keeps the pilot’s', () => {
    const plan = store();
    plan.setLaunch(RESULT, NIEDERHORN);
    plan.setLanding(NIEDERHORN.landings![0]);
    plan.setRoute(ROUTE);
    plan.addChecks(['Pack the reserve'], 'pilot');
    expect(plan.count()).toBe(3);
    expect(plan.plan().checklist).toHaveLength(3);

    // The same launch again keeps the rest.
    plan.setLaunch(RESULT, NIEDERHORN);
    expect(plan.plan().landing?.name).toBe('Habkern');

    plan.setLaunch(RESULT, NIESEN);
    expect(plan.plan().launch?.site.name).toBe('Niesen');
    expect(plan.plan().landing).toBeNull();
    expect(plan.plan().route).toBeNull();
    expect(plan.plan().checklist.map((item) => item.text)).toEqual([
      'Pack the reserve',
      'Check the DABS and NOTAMs for 2026-11-22 before you go',
    ]);
  });

  it('another day drops a launch checked for a different day', () => {
    const plan = store();
    plan.setLaunch(RESULT, NIEDERHORN);
    plan.setDay('2026-11-22');
    expect(plan.plan().launch).not.toBeNull();
    plan.setDay('2026-11-23');
    expect(plan.plan().launch).toBeNull();
    expect(plan.plan().day).toBe('2026-11-23');
  });

  it('toggles, removes and clears', () => {
    const plan = store();
    plan.addChecks(['A'], 'agent');
    const id = plan.plan().checklist[0].id;
    plan.toggleCheck(id);
    expect(plan.plan().checklist[0].done).toBe(true);
    plan.removeCheck(id);
    expect(plan.plan().checklist).toEqual([]);
    plan.setLaunch(RESULT, NIEDERHORN);
    plan.removeLaunch();
    expect(plan.plan().launch).toBeNull();
    expect(plan.plan().checklist).toEqual([]);
    plan.setDay('2026-11-24');
    plan.clear();
    expect(plan.isEmpty()).toBe(true);
    const before = plan.plan();
    plan.setLaunch(RESULT, NIESEN);
    plan.restore(before);
    expect(plan.plan()).toBe(before);
  });

  it('survives a reload', () => {
    store().setLaunch(RESULT, NIEDERHORN);
    TestBed.flushEffects();
    TestBed.resetTestingModule();
    expect(store().plan().launch?.site.name).toBe('Niederhorn');
  });

  it('gives the agent the plan in the backend’s shape', () => {
    const plan = store();
    plan.setLaunch(RESULT, NIEDERHORN);
    plan.setLanding(NIEDERHORN.landings![0]);
    plan.setRoute(ROUTE);
    const state = planForAgent(plan.plan());
    expect(state.day).toEqual({ date: '2026-11-22' });
    expect(state.launch).toMatchObject({
      result_id: 'abc',
      site_id: 'x/niederhorn',
      name: 'Niederhorn',
      kind: 'launch_site',
      date: '2026-11-22',
      fit: 'fits 10:00-14:00, up to 22 km/h, gusts 30 km/h',
    });
    expect(state.landing).toEqual({ name: 'Habkern', latitude: 46.72, longitude: 7.86, altitude_m: 1070 });
    expect(state.route).toEqual({
      route_id: 'r1',
      summary: '1 h 30 min by public transport',
      from_place: 'Bern',
      to: 'Niederhorn',
    });
    expect(state.checklist[0]).toEqual({ text: expect.stringContaining('DABS'), done: false });
    expect(plan.forAgent()).toEqual(state);
  });
});
