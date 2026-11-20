import { clockTime } from '../forecast/swiss-time';
import {
  ceilingText,
  directionRange,
  failingText,
  landingLines,
  launchHour,
  launchHourIndex,
  type LaunchSite,
  type LaunchSitesResult,
} from '../map/launch-sites/launch-sites';
import { directionText } from '../map/wind/wind-layer';
import type { ResultMeta } from '../plan/plan-store';

/** A warning the card always shows, never folded away: föhn, thunderstorms, danger airspace, low cloud. */
export interface LaunchAlert {
  level: 'danger' | 'caution';
  text: string;
}

/** What a launch card shows: a few lines up front, the rest behind "More". */
export interface LaunchView {
  name: string;
  /** "Launch site · 1950 m · Niederhorn (BE) · 12 km". */
  subtitle: string;
  fits: boolean;
  /** "Fits 10:00-14:00" or "No fitting hour". */
  verdict: string;
  /** "Up to 22 km/h, gusts 30 km/h, from 200° to 250°", or why it fails. */
  wind: string | null;
  /** The time bar's hour, when the result has it: "14:00 · 12 km/h SW". */
  now: { text: string; fits: boolean } | null;
  alerts: LaunchAlert[];
  /** Behind "More". */
  facts: { label: string; value: string }[];
  notes: { level: 'caution' | 'info'; text: string }[];
  landings: ReturnType<typeof landingLines>;
  url: string | null;
}

/** Below this the cloud base over the launch is worth a warning (m), though the hour still fits. */
const LOW_CLOUD_CLEARANCE_M = 500;

/** "Lee possible 10:00-14:00: 20 km/h from 0° 500 m above the launch". */
export function leeText(lee: NonNullable<LaunchSite['lee_warning']>): string {
  return `Lee possible ${lee.hours.join(', ')}: ${lee.wind_kmh_max} km/h from ${lee.from_deg}° ${lee.above_launch_m} m above the launch`;
}

function capital(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** The card of one launch of a result, at the time bar's hour (`time`, an ISO time). */
export function launchView(
  result: ResultMeta | LaunchSitesResult,
  site: LaunchSite,
  time: string | undefined,
): LaunchView {
  const fits = site.status === 'fits';
  const hour = launchHour(site, launchHourIndex({ ...result, sites: [] }, time));
  const alerts: LaunchAlert[] = [];
  if (site.foehn_warning) {
    const warning = site.foehn_warning;
    alerts.push({
      level: warning.level === 'likely' ? 'danger' : 'caution',
      text: `${capital(warning.foehn)} ${warning.level} ${warning.hours.join(', ')}`,
    });
  }
  if (site.lee_warning) {
    alerts.push({ level: 'caution', text: leeText(site.lee_warning) });
  }
  const storms = site.local_forecast?.thunderstorm_risk_hours ?? [];
  if (storms.length) {
    alerts.push({ level: 'danger', text: `Thunderstorm risk ${storms.join(', ')}` });
  }
  for (const warning of site.airspace?.warnings ?? []) {
    if (warning.level === 'danger') {
      alerts.push({ level: 'danger', text: warning.text });
    }
  }
  const clearance = site.clouds?.cloud_base_above_launch_m_min;
  if (clearance != null && clearance < LOW_CLOUD_CLEARANCE_M) {
    alerts.push({
      level: 'caution',
      text: `Cloud base only ${Math.round(clearance)} m above the launch`,
    });
  }
  const forecast = site.local_forecast;
  const clouds = site.clouds;
  const rain =
    forecast && (forecast.rain_mm_max != null || forecast.rain_probability_max_pct != null)
      ? [
          forecast.rain_mm_max == null ? null : `${forecast.rain_mm_max} mm`,
          forecast.rain_probability_max_pct == null
            ? null
            : `${forecast.rain_probability_max_pct} % probability`,
        ]
          .filter(Boolean)
          .join(', ')
      : null;
  const facts: [string, string | null | undefined][] = [
    ['Difficulty', site.difficulty],
    ['Poster wind', site.wind_on_poster],
    [
      'Wind above the launch',
      site.wind_above_launch
        ?.map((h) => `+${h.above_launch_m} m: up to ${h.wind_kmh_max} km/h`)
        .join(', '),
    ],
    [
      'Wind at the landing',
      site.landing_wind?.checked
        ? `${site.landing_wind.landing} (${site.landing_wind.distance_km} km): up to ${site.landing_wind.wind_kmh_max} km/h, gusts ${site.landing_wind.gust_kmh_max} km/h`
        : site.landing_wind
          ? `not checked: ${site.landing_wind.why}`
          : null,
    ],
    ['Airspace', site.airspace ? `${ceilingText(site.airspace)}. Check DABS and NOTAM.` : null],
    ['Rain (fitting hours)', rain],
    [
      'Cloud base',
      clouds?.cloud_base_m_min == null
        ? (clouds?.cloud_base ?? null)
        : `${Math.round(clouds.cloud_base_m_min)} m` +
          (clouds.cloud_base_above_launch_m_min == null
            ? ''
            : ` (${Math.round(clouds.cloud_base_above_launch_m_min)} m above the launch)`),
    ],
    [
      'Low cloud',
      clouds?.low_cloud_pct_max == null ? null : `up to ${clouds.low_cloud_pct_max} %`,
    ],
    [
      'Forecast point',
      forecast?.forecast_point
        ? `${forecast.forecast_point}${forecast.distance_km === undefined ? '' : ` (${forecast.distance_km} km)`}`
        : null,
    ],
    [
      'Hike',
      site.hike
        ? [
            site.hike.start ? `from ${site.hike.start}` : null,
            site.hike.hike_gain_m == null ? null : `+${site.hike.hike_gain_m} m on foot`,
            site.hike.landing ? `landing ${site.hike.landing}` : null,
          ]
            .filter(Boolean)
            .join(', ')
        : null,
    ],
    ['Placed at', site.hike?.located_as],
    ['Daylight', site.daylight],
  ];
  return {
    name: site.name,
    subtitle: [
      site.kind === 'hike_and_fly' ? 'Hike & fly' : 'Launch site',
      site.altitude_m === null ? null : `${site.altitude_m} m`,
      site.canton ? `${site.area} (${site.canton})` : site.area,
      site.distance_km === undefined ? null : `${site.distance_km} km`,
    ]
      .filter(Boolean)
      .join(' · '),
    fits,
    verdict: fits ? `Fits ${site.hours_that_fit?.join(', ') ?? ''}`.trim() : 'No fitting hour',
    wind: fits
      ? [
          site.wind_kmh_max === undefined ? null : `Up to ${site.wind_kmh_max} km/h`,
          site.gust_kmh_max === undefined ? null : `gusts ${site.gust_kmh_max} km/h`,
          directionRange(site.wind_from_deg),
        ]
          .filter(Boolean)
          .join(', ') || null
      : failingText(site.hours_failing),
    now:
      hour && time
        ? {
            text: `${clockTime(time)} · ${Math.round(hour.speed)} km/h ${directionText(hour.direction)}${hour.fits ? '' : `: ${hour.why.join(', ')}`}`,
            fits: hour.fits,
          }
        : null,
    alerts,
    facts: facts.flatMap(([label, value]) => (value ? [{ label, value }] : [])),
    notes: (site.airspace?.warnings ?? []).flatMap((warning) =>
      warning.level === 'danger' ? [] : [{ level: warning.level, text: warning.text }],
    ),
    landings: landingLines(site),
    url: site.hike?.url ?? null,
  };
}
