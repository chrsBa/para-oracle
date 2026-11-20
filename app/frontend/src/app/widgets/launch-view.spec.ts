import type { LaunchSite, LaunchSitesResult } from '../map/launch-sites/launch-sites';
import { launchView } from './launch-view';

const FITS: LaunchSite = {
  site_id: 'a/1',
  name: '1 Chalet',
  area: 'Interlaken',
  canton: 'BE',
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
  airspace: {
    ceiling_m: 3950,
    ceiling_by: 'TMA Bern',
    warnings: [
      { level: 'danger', text: 'R-area active 10:00-12:00' },
      { level: 'caution', text: 'CTR 3 km away' },
    ],
  },
  local_forecast: { forecast_point: 'Interlaken', distance_km: 2, rain_mm_max: 0, thunderstorm_risk_hours: [] },
  clouds: { cloud_base_m_min: 1700, cloud_base_above_launch_m_min: 390, low_cloud_pct_max: 10 },
  landings: [{ name: 'Lehn', latitude: 46.69, longitude: 7.84, altitude_m: 570, distance_km: 2 }],
};

const RESULT: LaunchSitesResult = {
  result_id: 'abc',
  date: '2026-11-06',
  hours_local: '09:00-18:00 Europe/Zurich',
  limits: { wind_kmh_below: 30, gusts_kmh_below: 35 },
  fetched_at: '2026-11-05T16:00:00Z',
  source: 'test',
  hours: ['2026-11-06T14:00:00+01:00'],
  sites: [FITS],
};

describe('launchView', () => {
  it('puts the verdict and the warnings that matter up front, the rest behind More', () => {
    const view = launchView(RESULT, FITS, undefined);
    expect(view.subtitle).toBe('Launch site · 1310 m · Interlaken (BE)');
    expect(view.verdict).toBe('Fits 09:00-12:00, 15:00');
    expect(view.wind).toBe('Up to 12.5 km/h, gusts 20 km/h, from 200° to 250°');
    expect(view.now).toBeNull();
    expect(view.alerts).toEqual([
      { level: 'danger', text: 'R-area active 10:00-12:00' },
      { level: 'caution', text: 'Cloud base only 390 m above the launch' },
    ]);
    expect(view.notes).toEqual([{ level: 'caution', text: 'CTR 3 km away' }]);
    expect(view.facts.map((fact) => fact.label)).toEqual([
      'Difficulty',
      'Poster wind',
      'Airspace',
      'Rain (fitting hours)',
      'Cloud base',
      'Low cloud',
      'Forecast point',
      'Daylight',
    ]);
    expect(view.landings[0].name).toBe('Lehn');
  });

  it("adds the time bar's hour when the result has it", () => {
    expect(launchView(RESULT, FITS, '2026-11-06T14:00:00+01:00').now).toEqual({
      text: '14:00 · 18 km/h from SW (225°)',
      fits: true,
    });
  });

  it('says why a launch fails, and warns of föhn and thunderstorms', () => {
    const view = launchView(
      RESULT,
      {
        ...FITS,
        status: 'no_fit',
        hours_failing: { wind_direction: 6, gusts: 2 },
        airspace: undefined,
        clouds: undefined,
        foehn_warning: { foehn: 'south föhn', level: 'likely', hours: ['10:00-14:00'] },
        local_forecast: { forecast_point: null, thunderstorm_risk_hours: ['15:00-18:00'] },
      },
      undefined,
    );
    expect(view.verdict).toBe('No fitting hour');
    expect(view.wind).toBe('wind direction 6 h, gusts 2 h');
    expect(view.alerts).toEqual([
      { level: 'danger', text: 'South föhn likely 10:00-14:00' },
      { level: 'danger', text: 'Thunderstorm risk 15:00-18:00' },
    ]);
  });

  it('warns of lee and shows the wind above the launch and at the landing', () => {
    const view = launchView(
      RESULT,
      {
        ...FITS,
        wind_above_launch: [
          { above_launch_m: 100, wind_kmh_max: 12, from_deg: 200, model_height_above_launch_m: 120 },
          { above_launch_m: 500, wind_kmh_max: 22, from_deg: 340, model_height_above_launch_m: 536 },
        ],
        lee_warning: {
          hours: ['10:00-12:00'],
          wind_kmh_max: 22,
          from_deg: 340,
          above_launch_m: 500,
          model_height_above_launch_m: 536,
        },
        landing_wind: { checked: true, landing: 'Lehn', distance_km: 2, wind_kmh_max: 8, gust_kmh_max: 15 },
      },
      undefined,
    );
    expect(view.alerts).toContainEqual({
      level: 'caution',
      text: 'Lee possible 10:00-12:00: 22 km/h from 340° 500 m above the launch',
    });
    expect(view.facts).toContainEqual({
      label: 'Wind above the launch',
      value: '+100 m: up to 12 km/h, +500 m: up to 22 km/h',
    });
    expect(view.facts).toContainEqual({
      label: 'Wind at the landing',
      value: 'Lehn (2 km): up to 8 km/h, gusts 15 km/h',
    });
  });
});
