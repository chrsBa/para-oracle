import type { LaunchSite, LaunchSitesResult } from '../map/launch-sites/launch-sites';
import { foehnBanner } from './foehn-banner';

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
});
