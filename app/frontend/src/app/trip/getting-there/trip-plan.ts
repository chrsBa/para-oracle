import { swissDate, swissHour } from '../../forecast/swiss-time';
import type { LaunchSite } from '../../map/launch-sites/launch-sites';

/** How the pilot gets to the bottom of the mountain (backend `plan_trip`'s `travel`). */
export type Travel = 'public_transport' | 'car' | 'bike' | 'e_bike' | 'none';
/** How the pilot goes up from the bottom. */
export type Up = 'auto' | 'lift' | 'hike';

export const TRAVEL_LABELS: Record<Travel, string> = {
  public_transport: 'Public transport',
  car: 'Car',
  bike: 'Bike',
  e_bike: 'E-bike',
  none: 'Already at the bottom',
};

export const UP_LABELS: Record<Up, string> = {
  auto: 'Lift if there is one',
  lift: 'Lift',
  hike: 'Hike',
};

/** A timetable section of a step, as `GET /api/route-to-launch` sends it. */
export interface TripSection {
  from: string | null;
  departure: string | null;
  to: string | null;
  arrival: string | null;
  line?: string;
  platform?: string;
  lift?: boolean;
  walk_minutes?: number;
}

export interface TripStep {
  step: 'to_the_bottom' | 'up';
  by: string;
  from?: string;
  to?: string;
  error?: string;
  departure?: string | null;
  arrival?: string | null;
  sections?: TripSection[];
  distance_km?: number;
  duration?: string;
  leave_at?: string;
  leave_by?: string;
  at_the_bottom?: string;
  at_the_bottom_by?: string;
  ascent_m?: number;
  descent_m?: number;
  walking_time?: string;
  trail_grades?: { grade: string; km: number }[];
}

export interface TripResult {
  from_found?: string;
  launch: { name: string };
  bottom: { name: string; kind: string };
  steps: TripStep[];
  notes: string[];
  source: string;
}

/** One line of the panel per step: an icon, a title and the details under it. */
export interface StepRow {
  icon: string;
  title: string;
  details: string[];
  error: string | null;
}

/** Leave this much time to get there before aiming at the launch's first fitting hour. */
const LEAD_HOURS = 3;

/**
 * When to plan for: arrive at the start of the launch's first fitting hour on the result's day, if
 * that is still far enough ahead; otherwise leave now (or at 08:00 on a later day without a fit).
 */
export function tripTime(
  site: Pick<LaunchSite, 'hours_that_fit'>,
  date: string,
  now: Date,
): { date: string; time: string | null; arriveBy: boolean } {
  const first = site.hours_that_fit?.[0]?.slice(0, 5) ?? null;
  const today = swissDate(now);
  if (first && (date > today || Number(first.slice(0, 2)) >= swissHour(now) + LEAD_HOURS)) {
    return { date, time: first, arriveBy: true };
  }
  if (date > today) {
    return { date, time: '08:00', arriveBy: false };
  }
  return { date: today, time: null, arriveBy: false };
}

function sectionText(section: TripSection): string {
  if (section.walk_minutes !== undefined) {
    return `Walk ${section.walk_minutes} min to ${section.to ?? '?'}`;
  }
  const platform = section.platform ? ` (platform ${section.platform})` : '';
  return `${section.line ?? ''} ${section.departure ?? ''} ${section.from ?? ''} → ${section.arrival ?? ''} ${section.to ?? ''}${platform}`
    .replace(/\s+/g, ' ')
    .trim();
}

const ICONS: Record<string, string> = {
  public_transport: '🚆',
  car: '🚗',
  bike: '🚲',
  road_bike: '🚲',
  mountain_bike: '🚲',
  e_bike: '🚲',
  lift: '🚡',
  hike: '🥾',
};

/** The steps as the panel shows them. */
export function stepRows(result: TripResult): StepRow[] {
  return result.steps.map((step) => {
    const icon = ICONS[step.by] ?? '➜';
    const where =
      step.step === 'to_the_bottom' ? `to ${result.bottom.name}` : `up to ${result.launch.name}`;
    if (step.error) {
      return {
        icon: '⚠️',
        title: `${step.by.replace('_', ' ')} ${where}`,
        details: [],
        error: step.error,
      };
    }
    if (step.sections) {
      const lifts = step.sections.filter((s) => s.lift).length;
      const rides = step.sections.filter((s) => s.line).length;
      const title =
        step.by === 'lift'
          ? `Lift ${step.departure ?? ''}–${step.arrival ?? ''} ${where}`
          : `${step.departure ?? ''} → ${step.arrival ?? ''} ${where}` +
            (rides > 1 ? `, ${rides - 1} ${rides === 2 ? 'change' : 'changes'}` : '') +
            (lifts ? `, ${lifts} ${lifts === 1 ? 'lift' : 'lifts'}` : '');
      return {
        icon,
        title: title.replace(/\s+/g, ' ').trim(),
        details: step.sections.map(sectionText),
        error: null,
      };
    }
    if (step.by === 'hike') {
      return {
        icon,
        title: `Hike ${step.distance_km} km, +${step.ascent_m} m / -${step.descent_m} m, about ${step.walking_time}`,
        details: [
          ...(step.trail_grades ?? []).map((g) => `${g.km} km ${g.grade}`),
          'Walking time: DIN 33466 estimate without breaks.',
        ],
        error: null,
      };
    }
    const times = step.leave_by
      ? `leave by ${step.leave_by}, at the bottom by ${step.at_the_bottom_by}`
      : step.leave_at
        ? `leave ${step.leave_at}, at the bottom ${step.at_the_bottom}`
        : null;
    return {
      icon,
      title: `${step.distance_km} km, ${step.duration} ${where}`,
      details: times ? [times] : [],
      error: null,
    };
  });
}
