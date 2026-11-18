import { TestBed } from '@angular/core/testing';
import { CopilotKit } from '@copilotkit/angular';
import {
  ceilingText,
  failingText,
  firstFitTime,
  landingFeatures,
  landingLinks,
  landingLines,
  statusAt,
  launchHour,
  launchWindFrame,
  launchSiteBounds,
  launchSiteFeatures,
  LaunchSites,
  parseLaunchSites,
  type LaunchSite,
  type LaunchSitesResult,
} from './launch-sites';

function site(name: string, lng: number, lat: number, status: LaunchSite['status']): LaunchSite {
  return {
    site_id: name,
    name,
    area: 'Test',
    latitude: lat,
    longitude: lng,
    altitude_m: null,
    difficulty: null,
    wind_on_poster: 'S',
    daylight: '07:14-17:08',
    status,
  };
}

const RESULT: LaunchSitesResult = {
  result_id: 'abc',
  date: '2026-11-06',
  hours_local: '09:00-18:00 Europe/Zurich',
  limits: { wind_kmh_below: 30, gusts_kmh_below: 35 },
  fetched_at: null,
  source: 'test',
  sites: [
    site('A', 7.8, 46.7, 'fits'),
    site('B', 8.4, 46.9, 'fits'),
    site('C', 9.5, 46.2, 'no_fit'),
  ],
};

describe('launch site helpers', () => {
  it('drops launches without coordinates and rejects what is no result', () => {
    const broken = {
      ...RESULT,
      sites: [...RESULT.sites, { ...site('D', 0, 0, 'fits'), latitude: null }],
    };
    expect(parseLaunchSites(broken)?.sites.map((s) => s.name)).toEqual(['A', 'B', 'C']);
    expect(parseLaunchSites({ date: '2026-11-06' })).toBeNull();
    expect(parseLaunchSites(null)).toBeNull();
  });

  it('makes features indexed like the result', () => {
    const features = launchSiteFeatures(RESULT).features;
    expect(features.map((f) => [f.id, f.properties.status])).toEqual([
      [0, 'fits'],
      [1, 'fits'],
      [2, 'no_fit'],
    ]);
    expect(features[0].geometry.coordinates).toEqual([7.8, 46.7]);
    expect(features[0].properties.icon).toBe('launch-fits-none');
  });

  it('frames the launches that fit, or all when none do', () => {
    expect(launchSiteBounds(RESULT)).toEqual([
      [7.8, 46.7],
      [8.4, 46.9],
    ]);
    const none = { ...RESULT, sites: [site('C', 9.5, 46.2, 'no_fit')] };
    expect(launchSiteBounds(none)).toEqual([
      [9.5, 46.2],
      [9.5, 46.2],
    ]);
    expect(launchSiteBounds({ ...RESULT, sites: [] })).toBeNull();
  });

  it('finds the first hour in which any launch fits', () => {
    const hours = [
      '2026-11-06T09:00:00+01:00',
      '2026-11-06T10:00:00+01:00',
      '2026-11-06T11:00:00+01:00',
    ];
    const a = {
      ...site('A', 7.8, 46.7, 'fits'),
      hourly: [
        [5, 180, 10, false],
        [5, 180, 10, false],
        [5, 180, 10, true],
      ],
    };
    const b = {
      ...site('B', 8.4, 46.9, 'fits'),
      hourly: [
        [40, 180, 50, false],
        [5, 180, 10, true],
        [5, 180, 10, true],
      ],
    };
    expect(firstFitTime({ ...RESULT, hours, sites: [a, b] as LaunchSite[] })).toBe(hours[1]);
    expect(firstFitTime({ ...RESULT, hours, sites: [site('C', 9.5, 46.2, 'no_fit')] })).toBeNull();
    expect(firstFitTime(RESULT)).toBeNull();
    expect(firstFitTime(null)).toBeNull();
  });

  it('names the failing hours', () => {
    expect(failingText({ wind_speed: 3, dark: 1 })).toBe('wind 3 h, dark 1 h');
    expect(failingText(undefined)).toBeNull();
  });
});

describe('landings', () => {
  const withLandings: LaunchSite = {
    ...site('A', 7.8, 46.7, 'fits'),
    landings: [
      {
        name: 'B Altdorf 437m',
        latitude: 46.8878,
        longitude: 8.631,
        altitude_m: 437,
        distance_km: 2.4,
        height_below_launch_m: 1197,
        difficulty: 'einfach',
        remarks: 'Im Sommer starker Talwind!',
      },
      {
        name: 'A Lenk-Dorf, 1065 m',
        latitude: null,
        longitude: null,
        altitude_m: 1065,
        problem: 'coordinates known to be wrong',
      },
    ],
  };

  it('draws only the landings with coordinates, labelled with their distance', () => {
    const features = landingFeatures(withLandings).features;
    expect(features.length).toBe(1);
    expect(features[0].geometry.coordinates).toEqual([8.631, 46.8878]);
    expect(features[0].properties.label).toBe('B Altdorf 437m · 2.4 km');
    expect(landingFeatures(undefined).features).toEqual([]);
    expect(landingFeatures(site('B', 8.4, 46.9, 'fits')).features).toEqual([]);
  });

  it('links the launch to each landing it can draw', () => {
    const links = landingLinks(withLandings).features;
    expect(links.map((link) => link.geometry.coordinates)).toEqual([
      [
        [7.8, 46.7],
        [8.631, 46.8878],
      ],
    ]);
    expect(landingLinks(undefined).features).toEqual([]);
  });

  it('lists every landing for the popup, saying why one is not on the map', () => {
    expect(landingLines(withLandings)).toEqual([
      {
        name: 'B Altdorf 437m',
        facts: '2.4 km · 1197 m below the launch · einfach',
        remarks: 'Im Sommer starker Talwind!',
        problem: null,
      },
      {
        name: 'A Lenk-Dorf, 1065 m',
        facts: '',
        remarks: null,
        problem: 'Not on the map: coordinates known to be wrong',
      },
    ]);
  });
});

describe('launch site forecast arrows', () => {
  const hours = ['2026-11-06T09:00:00+01:00', '2026-11-06T10:00:00+01:00'];
  const withWind: LaunchSitesResult = {
    ...RESULT,
    hours,
    sites: [
      {
        ...site('A', 7.8, 46.7, 'fits'),
        hourly: [
          [12, 270, 20, true],
          [35, 0, 50, false],
        ],
      },
      {
        ...site('B', 8.4, 46.9, 'no_fit'),
        hourly: [
          [null, null, null, false],
          [8, 180, null, false],
        ],
      },
    ],
  };

  it("draws each launch's arrow for the time bar's hour, by instant", () => {
    // 08:00 UTC is 09:00 in Zurich: the same hour, written differently.
    const frame = launchWindFrame(withWind, '2026-11-06T08:00:00Z');
    expect(frame.features.map((f) => [f.id, f.properties])).toEqual([
      [0, { rot: 90, cls: 'wind-1' }], // from the west: points east
    ]);
    expect(launchWindFrame(withWind, hours[1]).features.map((f) => f.id)).toEqual([0, 1]);
    expect(launchWindFrame(withWind, '2026-11-07T09:00:00+01:00').features).toEqual([]);
    expect(launchWindFrame(withWind, undefined).features).toEqual([]);
  });

  it('colours a launch by the hour on the map, never green for an hour that does not fit', () => {
    const tailwind: LaunchSite = {
      ...site('T', 7, 46, 'fits'), // fits at some hour of the search
      hourly: [
        [10, 0, 15, false, ['wind_direction']],
        [10, 180, 15, true, []],
      ],
    };
    expect(statusAt(tailwind, 0)).toBe('no_fit');
    expect(statusAt(tailwind, 1)).toBe('fits');
    expect(statusAt(tailwind, -1)).toBe('fits'); // no hour: the search's verdict
    const features = launchSiteFeatures({ ...RESULT, hours, sites: [tailwind] }, 0).features;
    expect(features[0].properties).toMatchObject({ status: 'no_fit', icon: 'launch-no_fit-none' });
    expect(launchHour(tailwind, 0)?.why).toEqual(["wind not from the launch's side"]);
  });

  it('reads one hour of a launch', () => {
    expect(launchHour(withWind.sites[0], 1)).toEqual({
      speed: 35,
      direction: 0,
      gusts: 50,
      fits: false,
      why: [],
    });
    expect(launchHour(withWind.sites[1], 0)).toBeNull();
    expect(launchHour(withWind.sites[1], 1)?.gusts).toBeNull();
    expect(launchHour(withWind.sites[0], -1)).toBeNull();
  });
});

describe('LaunchSites', () => {
  it('takes the launch_sites event of every agent run', async () => {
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
      providers: [{ provide: CopilotKit, useValue: fakeCopilotKit }],
    });
    const launchSites = TestBed.inject(LaunchSites);

    let onCustomEvent: ((params: { event: { name: string; value: unknown } }) => void) | undefined;
    const agent = {
      subscribe: vi.fn((subscriber: { onCustomEvent: typeof onCustomEvent }) => {
        onCustomEvent = subscriber.onCustomEvent;
        return { unsubscribe: () => undefined };
      }),
    };
    runStarted?.({ agent });
    runStarted?.({ agent }); // a second run of the same agent subscribes once
    expect(agent.subscribe).toHaveBeenCalledTimes(1);

    onCustomEvent?.({ event: { name: 'other', value: RESULT } });
    expect(launchSites.result()).toBeNull();
    onCustomEvent?.({ event: { name: 'launch_sites', value: RESULT } });
    expect(launchSites.result()?.sites.length).toBe(3);

    // Hiding keeps the result; a new result is shown again.
    launchSites.toggleVisible();
    expect(launchSites.shown()).toBeNull();
    expect(launchSites.result()?.sites.length).toBe(3);
    onCustomEvent?.({ event: { name: 'launch_sites', value: { ...RESULT, result_id: 'def' } } });
    expect(launchSites.visible()).toBe(true);
    expect(launchSites.shown()?.result_id).toBe('def');

    // The agent focuses a launch, also of an earlier result; an unknown id changes nothing.
    const id = RESULT.sites[1].site_id;
    onCustomEvent?.({ event: { name: 'launch_site_focus', value: { result_id: 'abc', site_id: id } } });
    expect(launchSites.result()?.result_id).toBe('abc');
    expect(launchSites.selected()).toBe(1);
    onCustomEvent?.({ event: { name: 'launch_site_focus', value: { result_id: 'abc', site_id: 'nope' } } });
    expect(launchSites.selected()).toBe(1);
    onCustomEvent?.({ event: { name: 'launch_site_focus', value: { result_id: 'zzz', site_id: id } } });
    expect(launchSites.result()?.result_id).toBe('abc');

    // Every result is remembered for the cards in the chat; a partial redraw keeps all launches.
    onCustomEvent?.({ event: { name: 'launch_sites', value: { ...RESULT, sites: [RESULT.sites[0]] } } });
    expect(launchSites.byId('abc')?.sites.length).toBe(3);
    expect(launchSites.site('abc', id)?.name).toBe(RESULT.sites[1].name);
    expect(launchSites.site('def', 'nope')).toBeUndefined();
  });
});

describe('ceilingText', () => {
  it('names the ceiling and the lower ones at times', () => {
    expect(
      ceilingText({
        ceiling_m: 4550,
        ceiling_by: 'CTA Zurich Alps',
        conditional_ceilings: [{ m: 3950, by: 'CTA Zurich Alps MIL ON', when: 'when MIL ON' }],
        warnings: [],
      }),
    ).toBe('Ceiling 4550 m (CTA Zurich Alps); lower at times: 3950 m when MIL ON');
    expect(ceilingText({ ceiling: 'none in the data', warnings: [] })).toBe(
      'No always-active airspace over the launch in the data',
    );
  });
});
