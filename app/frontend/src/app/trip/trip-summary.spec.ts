import type { LaunchSite, LaunchSitesResult } from '../map/launch-sites/launch-sites';
import { foehnBanner, siteDetail, tripSummary } from './trip-summary';

const HOURS = ['2026-11-06T10:00:00+01:00', '2026-11-06T11:00:00+01:00'];

function site(name: string, extra: Partial<LaunchSite>): LaunchSite {
  return {
    site_id: name,
    name,
    area: 'Berner Oberland',
    canton: 'BE',
    latitude: 46.7,
    longitude: 7.8,
    altitude_m: 1500,
    difficulty: null,
    wind_on_poster: 'S',
    daylight: '07:14-17:08',
    status: 'no_fit',
    ...extra,
  };
}

const RESULT: LaunchSitesResult = {
  result_id: 'abc',
  date: '2026-11-06',
  hours_local: '09:00-18:00 Europe/Zurich, 2026-11-06',
  limits: { wind_kmh_below: 30, gusts_kmh_below: 35 },
  hours: HOURS,
  fetched_at: '2026-11-06T07:30:00+01:00',
  source: 'Open-Meteo ICON-CH1',
  sites: [
    site('A', {
      status: 'fits',
      hours_that_fit: ['10:00-11:00', '13:00-16:00'],
      wind_kmh_max: 18,
      gust_kmh_max: 26,
      wind_from_deg: [180, 220],
      hourly: [
        [12, 200, 20, true],
        [40, 200, 50, false, ['wind_speed']],
      ],
      airspace: {
        warnings: [
          { level: 'caution', text: 'TMA nearby' },
          { level: 'danger', text: 'CTR over launch' },
        ],
      },
    }),
    site('B', { status: 'no_fit', hours_failing: { wind_direction: 6 } }),
  ],
};

const NOW = new Date('2026-11-06T09:00:00+01:00');

describe('tripSummary', () => {
  it('is null without a result', () => {
    expect(tripSummary(null, HOURS[0], null, NOW, '2026-11-06')).toBeNull();
  });

  it('sums up the day, the limits and the best window', () => {
    const trip = tripSummary(RESULT, HOURS[0], '2026-11-06', NOW, '2026-11-06')!;
    expect(trip.day).toBe('Today');
    expect(trip.at).toBe('10:00');
    expect(trip.searchedHours).toBe('09:00-18:00');
    expect(trip.limits).toEqual({ wind: 30, gusts: 35 });
    expect([trip.total, trip.fitsAny, trip.fitsNow]).toEqual([2, 1, 1]);
    expect(trip.best).toEqual({ site: 'A', hours: '13:00-16:00' });
    expect(trip.otherDay).toBe(false);
    expect(trip.fetched).toBe('07:30');
  });

  it('splits launches and shows the worst airspace warning', () => {
    const trip = tripSummary(RESULT, HOURS[0], '2026-11-06', NOW, '2026-11-06')!;
    const [a] = trip.fitting;
    expect(a.index).toBe(0);
    expect(a.place).toBe('Berner Oberland · BE');
    expect(a.detail).toBe('10:00-11:00, 13:00-16:00');
    expect(a.wind).toBe('Up to 18 km/h, gusts 26 km/h, from 180° to 220°');
    expect(a.now).toEqual({ fits: true, text: '12 km/h from SSW (200°)' });
    expect(a.airspace).toEqual({ level: 'danger', count: 1 });
    expect(trip.notFitting.map((s) => [s.index, s.detail])).toEqual([[1, 'wind direction 6 h']]);
  });

  it('follows the time bar hour and flags another day', () => {
    const later = tripSummary(RESULT, HOURS[1], '2026-11-06', NOW, '2026-11-06')!;
    expect(later.fitsNow).toBe(0);
    expect(later.fitting[0].now).toEqual({ fits: false, text: 'wind too strong' });

    const other = tripSummary(RESULT, undefined, '2026-11-07', NOW, '2026-11-06')!;
    expect(other.at).toBeNull();
    expect(other.fitsNow).toBeNull();
    expect(other.otherDay).toBe(true);
  });
});

describe('siteDetail', () => {
  it('is null while no launch is selected', () => {
    expect(siteDetail(RESULT, null, HOURS[0])).toBeNull();
    expect(siteDetail(null, 0, HOURS[0])).toBeNull();
  });

  it('shows the launch in full, worst airspace warning first', () => {
    const detail = siteDetail(RESULT, 0, HOURS[0])!;
    expect(detail.name).toBe('A');
    expect(detail.at).toBe('10:00');
    expect(detail.now?.fits).toBe(true);
    expect(detail.facts).toContainEqual({ label: 'Altitude', value: '1500 m' });
    expect(detail.facts).toContainEqual({ label: 'Fits', value: '10:00-11:00, 13:00-16:00' });
    expect(detail.facts.map((f) => f.label)).not.toContain('Difficulty');
    expect(detail.warnings.map((w) => w.level)).toEqual(['danger', 'caution']);
  });

  it('says why a launch does not fit', () => {
    const detail = siteDetail(RESULT, 1, undefined)!;
    expect(detail.at).toBeNull();
    expect(detail.facts).toContainEqual({ label: 'Fails', value: 'wind direction 6 h' });
  });
});

describe('foehnBanner', () => {
  const south = {
    foehn: 'south föhn',
    level: 'likely' as const,
    affects: 'launches north of the main Alpine ridge and in the Engadin',
    gradient_hpa_max: 5.4,
    gradient: 'Lugano minus Zurich',
    hours_likely: ['10:00-13:00'],
    hours_possible: ['09:00'],
    valleys_with_foehn_wind: ['Altdorf (Reuss valley)'],
    stream_700hpa_max: '60 km/h from 200° over the Gotthard',
  };
  const north = {
    foehn: 'north föhn',
    level: null,
    affects: 'launches south of the main Alpine ridge',
    gradient_hpa_max: -5.4,
    gradient: 'Zurich minus Lugano',
  };

  it('is null without a check or without föhn', () => {
    expect(foehnBanner(RESULT)).toBeNull();
    expect(foehnBanner({ ...RESULT, foehn: null })).toBeNull();
    expect(
      foehnBanner({
        ...RESULT,
        foehn: {
          level: null,
          hours_local: '09:00-18:00',
          sides: [{ ...south, level: null }, north],
          caveat: 'x',
        },
      }),
    ).toBeNull();
  });

  it('says probably föhn, when, where and why', () => {
    const banner = foehnBanner({
      ...RESULT,
      foehn: {
        level: 'likely',
        hours_local: '09:00-18:00',
        sides: [south, north],
        caveat: 'Rule of thumb.',
      },
    })!;
    expect(banner.level).toBe('likely');
    expect(banner.title).toContain('Probably föhn');
    expect(banner.lines).toEqual([
      {
        text: 'South föhn likely 10:00-13:00, possible 09:00: launches north of the main Alpine ridge and in the Engadin.',
        evidence:
          'Lugano minus Zurich up to 5.4 hPa · föhn wind at Altdorf (Reuss valley) · 700 hPa 60 km/h from 200° over the Gotthard',
      },
    ]);
    expect(banner.caveat).toBe('Rule of thumb.');
  });

  it('warns when föhn was not checked', () => {
    const banner = foehnBanner({ ...RESULT, foehn: { error: 'Open-Meteo didn’t answer.' } })!;
    expect(banner.level).toBe('unchecked');
    expect(banner.lines[0].text).toBe('Open-Meteo didn’t answer.');
  });

  it('marks launches the föhn falls on, which still fit', () => {
    const result: LaunchSitesResult = {
      ...RESULT,
      sites: [
        {
          ...RESULT.sites[0],
          foehn_warning: { foehn: 'south föhn', level: 'likely', hours: ['10:00-13:00'] },
        },
        RESULT.sites[1],
      ],
    };
    const trip = tripSummary(result, HOURS[0], null, NOW, '2026-11-06')!;
    expect(trip.fitting[0].foehn).toEqual({
      level: 'likely',
      text: 'South föhn likely 10:00-13:00',
    });
    expect(trip.notFitting[0].foehn).toBeNull();
  });
});
