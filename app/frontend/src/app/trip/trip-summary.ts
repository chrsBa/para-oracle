import { clockTime, dayLabel, shortTime } from '../forecast/swiss-time';
import {
  directionRange,
  failingText,
  launchHour,
  launchHourIndex,
  type LaunchSite,
  type LaunchSitesResult,
} from '../map/launch-sites/launch-sites';
import { directionText } from '../map/wind/wind-layer';

/** One launch row of the trip panel. */
export interface TripSite {
  /** Index in `result.sites`, so a click selects the same launch as on the map. */
  index: number;
  name: string;
  place: string;
  kind: 'Launch site' | 'Hike & fly';
  fits: boolean;
  /** "10:00-14:00, 15:00-16:00" for a fitting launch, why not for the others. */
  detail: string | null;
  /** "Up to 22 km/h, gusts 30 km/h, from 200° to 250°" for a fitting launch. */
  wind: string | null;
  /** The time bar's hour, when the result has it. */
  now: { fits: boolean; text: string } | null;
  /** The worst airspace warning; null when there is none or the airspace wasn't checked. */
  airspace: { level: 'danger' | 'caution'; count: number } | null;
}

export interface TripSummary {
  day: string;
  /** The time bar's hour as "14:00", or null when the result doesn't have it. */
  at: string | null;
  searchedHours: string;
  limits: { wind: number; gusts: number };
  total: number;
  fitsAny: number;
  /** Fitting at the time bar's hour; null when the result doesn't have that hour. */
  fitsNow: number | null;
  /** The best window: the longest fitting window of the first launch (the backend sorts by it). */
  best: { site: string; hours: string } | null;
  /** Set when the time bar shows another day than the result's. */
  otherDay: boolean;
  fitting: TripSite[];
  notFitting: TripSite[];
  source: string;
  fetched: string | null;
}

/**
 * The trip panel's content from the agent's last launch-site result and the time bar's hour.
 * `mapDate` is the time bar's day, `now` the current instant (for "today" and the fetch time).
 */
export function tripSummary(
  result: LaunchSitesResult | null,
  time: string | undefined,
  mapDate: string | null,
  now: Date,
  today: string,
): TripSummary | null {
  if (!result) {
    return null;
  }
  const hourIndex = launchHourIndex(result, time);
  const sites = result.sites.map((site, index) => tripSite(site, index, hourIndex));
  const fitting = sites.filter((site) => site.fits);
  const first = result.sites.find((site) => site.status === 'fits');
  return {
    day: dayLabel(result.date, today),
    at: hourIndex >= 0 && time ? clockTime(time) : null,
    searchedHours: result.hours_local.split(',')[0].replace(' Europe/Zurich', ''),
    limits: { wind: result.limits.wind_kmh_below, gusts: result.limits.gusts_kmh_below },
    total: sites.length,
    fitsAny: fitting.length,
    fitsNow: hourIndex >= 0 ? sites.filter((site) => site.now?.fits).length : null,
    best: first?.hours_that_fit?.length
      ? { site: first.name, hours: longestWindow(first.hours_that_fit) }
      : null,
    otherDay: !!result.hours?.length && mapDate !== null && mapDate !== result.date,
    fitting,
    notFitting: sites.filter((site) => !site.fits),
    source: result.source,
    fetched: result.fetched_at ? shortTime(result.fetched_at, now) : null,
  };
}

function tripSite(site: LaunchSite, index: number, hourIndex: number): TripSite {
  const fits = site.status === 'fits';
  const hour = launchHour(site, hourIndex);
  const warnings = site.airspace?.warnings ?? [];
  const level = warnings.some((w) => w.level === 'danger')
    ? 'danger'
    : warnings.some((w) => w.level === 'caution')
      ? 'caution'
      : null;
  const wind =
    fits && site.wind_kmh_max !== undefined
      ? [
          `Up to ${site.wind_kmh_max} km/h`,
          site.gust_kmh_max === undefined ? null : `gusts ${site.gust_kmh_max} km/h`,
          directionRange(site.wind_from_deg),
        ]
          .filter(Boolean)
          .join(', ')
      : null;
  return {
    index,
    name: site.name,
    place: [
      site.area,
      site.canton,
      site.distance_km === undefined ? null : `${site.distance_km} km`,
    ]
      .filter(Boolean)
      .join(' · '),
    kind: site.kind === 'hike_and_fly' ? 'Hike & fly' : 'Launch site',
    fits,
    detail: fits ? (site.hours_that_fit?.join(', ') ?? null) : failingText(site.hours_failing),
    wind,
    now: hour
      ? {
          fits: hour.fits,
          text: hour.fits
            ? `${Math.round(hour.speed)} km/h ${directionText(hour.direction)}`
            : hour.why.join(', '),
        }
      : null,
    airspace: level ? { level, count: warnings.filter((w) => w.level === level).length } : null,
  };
}

/** The longest "HH:MM-HH:MM" window; the first one on a tie. */
function longestWindow(windows: string[]): string {
  const minutes = (window: string) => {
    const [from, to] = window.split('-').map((t) => {
      const [h, m] = t.split(':').map(Number);
      return h * 60 + m;
    });
    return to - from;
  };
  return windows.reduce((best, window) => (minutes(window) > minutes(best) ? window : best));
}
