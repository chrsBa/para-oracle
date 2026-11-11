import { TestBed } from '@angular/core/testing';
import { CopilotKit } from '@copilotkit/angular';
import {
  isDashed,
  parseRoute,
  parseTrails,
  parseTrailsArea,
  trailFeatures,
  routeBounds,
  routeEndFeatures,
  routeLegFeatures,
  RouteLayer,
  routeSiteIndex,
  type Route,
} from './route';
import { LaunchSites, type LaunchSitesResult } from '../launch-sites/launch-sites';

const ROUTE: Route = {
  trip: null,
  route_id: 'r1',
  mode: 'public_transport',
  from: { name: 'Luzern', latitude: 47.05, longitude: 8.31 },
  to: { name: 'Pilatus Kulm', latitude: 46.98, longitude: 8.26 },
  legs: [
    {
      mode: 'walk',
      label: 'Walk 300 m',
      coordinates: [
        [8.31, 47.05],
        [8.312, 47.051],
      ],
      schematic: false,
    },
    {
      mode: 'transit',
      label: 'S5 Luzern → Alpnachstad',
      coordinates: [
        [8.312, 47.051],
        [8.27, 46.95],
      ],
      schematic: true,
    },
    {
      mode: 'cableway',
      label: 'Cogwheel railway to Pilatus Kulm',
      coordinates: [
        [8.27, 46.95],
        [8.26, 46.98],
      ],
      schematic: false,
    },
  ],
  summary: '1 h 20 min by public transport',
  trails: null,
  source: 'opentransportdata.swiss',
};

describe('route helpers', () => {
  it('drops points and legs that are no line, and rejects what is no route', () => {
    const broken = {
      ...ROUTE,
      legs: [
        ...ROUTE.legs,
        { mode: 'car', label: 'one point', coordinates: [[8, 47], [null, 47], 'x'] },
        { mode: 'plane', label: 'unknown mode', coordinates: ROUTE.legs[0].coordinates },
        {
          mode: 'gap',
          coordinates: [
            [8, 47, 1200],
            [8.1, 47],
          ],
        },
      ],
      summary: undefined,
    };
    const route = parseRoute(broken);
    expect(route?.legs.map((leg) => leg.label)).toEqual([
      'Walk 300 m',
      'S5 Luzern → Alpnachstad',
      'Cogwheel railway to Pilatus Kulm',
      '',
    ]);
    // A height is left out: MapLibre wants [lon, lat].
    expect(route?.legs[3]).toEqual({
      mode: 'gap',
      label: '',
      coordinates: [
        [8, 47],
        [8.1, 47],
      ],
      schematic: false,
    });
    expect(route?.summary).toBe('');
    expect(parseRoute({ ...ROUTE, to: { name: 'X', latitude: null, longitude: 8 } })).toBeNull();
    expect(parseRoute({ route_id: 'r1' })).toBeNull();
    expect(parseRoute(null)).toBeNull();
  });

  it('dashes schematic legs and gaps', () => {
    expect(ROUTE.legs.map(isDashed)).toEqual([false, true, false]);
    expect(isDashed({ ...ROUTE.legs[0], mode: 'gap' })).toBe(true);
  });

  it('makes one line per leg, indexed like the route', () => {
    const features = routeLegFeatures(ROUTE).features;
    expect(features.map((f) => [f.id, f.properties])).toEqual([
      [0, { mode: 'walk', label: 'Walk 300 m', dashed: false }],
      [1, { mode: 'transit', label: 'S5 Luzern → Alpnachstad', dashed: true }],
      [2, { mode: 'cableway', label: 'Cogwheel railway to Pilatus Kulm', dashed: false }],
    ]);
    expect(features[1].geometry.coordinates).toEqual(ROUTE.legs[1].coordinates);
    expect(routeLegFeatures(null).features).toEqual([]);
  });

  it('marks the start and the launch', () => {
    const features = routeEndFeatures(ROUTE).features;
    expect(features.map((f) => [f.geometry.coordinates, f.properties])).toEqual([
      [[8.31, 47.05], { end: 'start', name: 'Luzern' }],
      [[8.26, 46.98], { end: 'launch', name: 'Pilatus Kulm' }],
    ]);
    expect(routeEndFeatures(null).features).toEqual([]);
  });

  it('frames the legs, the start and the launch', () => {
    expect(routeBounds(ROUTE)).toEqual([
      [8.26, 46.95],
      [8.312, 47.051],
    ]);
    // Without legs: the start and the launch.
    expect(routeBounds({ ...ROUTE, legs: [] })).toEqual([
      [8.26, 46.98],
      [8.31, 47.05],
    ]);
    expect(routeBounds(null)).toBeNull();
  });
});

describe('RouteLayer', () => {
  it('takes the route event of every agent run, a new route replacing the old', () => {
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
    const routes = TestBed.inject(RouteLayer);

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

    onCustomEvent?.({ event: { name: 'launch_sites', value: ROUTE } });
    expect(routes.route()).toBeNull();
    onCustomEvent?.({ event: { name: 'route', value: ROUTE } });
    expect(routes.route()?.legs.length).toBe(3);
    onCustomEvent?.({ event: { name: 'route', value: { foo: 1 } } });
    expect(routes.route()?.route_id).toBe('r1'); // what is no route is ignored

    const trails = {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          geometry: {
            type: 'LineString',
            coordinates: [
              [8.27, 46.95],
              [8.26, 46.97],
            ],
          },
          properties: { alpine: false },
        },
      ],
    };
    const hike = { ...ROUTE, route_id: 'r2', mode: 'hike', trails };
    onCustomEvent?.({ event: { name: 'route', value: hike } });
    expect(routes.route()?.trails?.features.length).toBe(1);
    expect(routes.shownTrails().features.length).toBe(1);

    routes.hide();
    expect(routes.shown()).toBeNull();
    expect(routes.route()?.route_id).toBe('r2'); // kept, to show again
    routes.show();
    expect(routes.shown()?.route_id).toBe('r2');

    routes.hide();
    onCustomEvent?.({ event: { name: 'route', value: { ...ROUTE, route_id: 'r3' } } });
    expect(routes.shown()?.route_id).toBe('r3'); // a new route is shown again
  });
});

describe('hiking trails', () => {
  const line = (alpine: unknown, coordinates: unknown) => ({
    type: 'Feature',
    geometry: { type: 'LineString', coordinates },
    properties: { alpine },
  });

  it('keeps only well-formed lines', () => {
    const trails = parseTrails({
      type: 'FeatureCollection',
      features: [
        line(true, [
          [8.2, 46.9],
          [8.21, 46.91, 1200],
        ]),
        line('yes', [[8.2, 46.9]]), // one point: dropped
        line(false, 'nope'),
      ],
    });
    expect(trails?.features).toHaveLength(1);
    expect(trails?.features[0].properties.alpine).toBe(true);
    expect(trails?.features[0].geometry.coordinates[1]).toEqual([8.21, 46.91]);
    expect(parseTrails({ type: 'FeatureCollection', features: [] })).toBeNull();
    expect(parseTrails(null)).toBeNull();
  });

  it('needs a centre and trails for an area', () => {
    const trails = {
      type: 'FeatureCollection',
      features: [
        line(false, [
          [8.2, 46.9],
          [8.21, 46.91],
        ]),
      ],
    };
    const center = { name: 'Pilatus', latitude: 46.98, longitude: 8.25 };
    expect(parseTrailsArea({ center, radius_km: 2, trails, source: 's' })).toMatchObject({
      radius_km: 2,
    });
    expect(parseTrailsArea({ radius_km: 2, trails })).toBeNull();
    expect(parseTrailsArea({ center, radius_km: 2, trails: { features: [] } })).toBeNull();
  });

  it("draws the route's trails and the area's together", () => {
    const trails = parseTrails({
      type: 'FeatureCollection',
      features: [
        line(false, [
          [8.2, 46.9],
          [8.21, 46.91],
        ]),
      ],
    });
    const route = { ...parseRoute(ROUTE)!, trails };
    const area = parseTrailsArea({
      center: { name: 'X', latitude: 46.9, longitude: 8.2 },
      radius_km: 1,
      trails: {
        type: 'FeatureCollection',
        features: [
          line(true, [
            [8.3, 46.9],
            [8.31, 46.91],
          ]),
        ],
      },
    });
    expect(trailFeatures(route, area).features).toHaveLength(2);
    expect(trailFeatures(null, area).features).toHaveLength(1);
    expect(trailFeatures(null, null).features).toHaveLength(0);
  });
});

describe('proposed hike styling', () => {
  it('only the hike gets the glow and the label', async () => {
    const { HIKE_FILTER } = await import('./route-layer');
    expect(HIKE_FILTER).toEqual(['==', ['get', 'mode'], 'foot']);
  });

  it('keeps the hike leg mode on its feature, so the map can highlight it', () => {
    const route = parseRoute({
      ...ROUTE,
      legs: [
        {
          mode: 'foot',
          label: 'Hike 3 km',
          coordinates: [
            [8.27, 46.95],
            [8.25, 46.97],
          ],
          schematic: false,
        },
      ],
    });
    expect(routeLegFeatures(route).features[0].properties).toMatchObject({
      mode: 'foot',
      label: 'Hike 3 km',
      dashed: false,
    });
  });
});

describe('routeSiteIndex', () => {
  const sites = {
    sites: [
      { name: 'Other', latitude: 46.7, longitude: 7.8 },
      { name: 'Pilatus', latitude: 46.979304, longitude: 8.255199 },
    ],
  } as LaunchSitesResult;

  it("finds the launch at the route's end, despite the backend's rounding", () => {
    const route = { ...ROUTE, to: { name: 'Pilatus', latitude: 46.9793, longitude: 8.2552 } };
    expect(routeSiteIndex(sites, route)).toBe(1);
    expect(routeSiteIndex(sites, ROUTE)).toBe(-1);
    expect(routeSiteIndex(null, route)).toBe(-1);
  });
});

describe('RouteLayer and the launches', () => {
  it('selects the launch a route goes to, else keeps it as a route elsewhere', () => {
    TestBed.configureTestingModule({
      providers: [
        {
          provide: CopilotKit,
          useValue: { core: { subscribe: () => ({ unsubscribe: () => undefined }) } },
        },
      ],
    });
    const routes = TestBed.inject(RouteLayer);
    const launchSites = TestBed.inject(LaunchSites);
    const trip = {
      launch: { name: 'Pilatus Kulm' },
      bottom: { name: 'Alpnachstad', kind: 'lift valley station' },
      steps: [],
    };

    routes.showRoute({ ...ROUTE, trip });
    expect(routes.elsewhere()?.trip?.notes).toEqual([]); // no launches shown yet

    launchSites.result.set({
      date: '2026-11-10',
      sites: [{ name: 'Pilatus Kulm', latitude: 46.98, longitude: 8.26 }],
    } as LaunchSitesResult);
    expect(routes.elsewhere()).toBeNull(); // a new result clears it
    launchSites.visible.set(false);
    routes.showRoute(ROUTE);
    expect(launchSites.selected()).toBe(0);
    expect(launchSites.visible()).toBe(true);
    expect(routes.elsewhere()).toBeNull();

    routes.showRoute({ ...ROUTE, to: { name: 'Rigi', latitude: 47.05, longitude: 8.48 } });
    expect(routes.elsewhere()?.to.name).toBe('Rigi');
    expect(launchSites.selected()).toBeNull();
  });
});
