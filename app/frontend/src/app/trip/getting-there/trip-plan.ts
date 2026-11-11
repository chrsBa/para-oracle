import { swissDate, swissHour } from '../../forecast/swiss-time';
import type { LaunchSite } from '../../map/launch-sites/launch-sites';
import { LEG_COLOURS, type LegMode } from '../../map/route/route';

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
  via?: string;
  error?: string;
  departure?: string | null;
  arrival?: string | null;
  sections?: TripSection[];
  distance_km?: number;
  duration?: string;
  duration_minutes?: number;
  ends_before_bottom_m?: number;
  leave_at?: string;
  leave_by?: string;
  at_the_bottom?: string;
  at_the_bottom_by?: string;
  ascent_m?: number;
  descent_m?: number;
  walking_time?: string;
  walking_time_minutes?: number;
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

/** A place on the trip: the start, the bottom of the mountain or the launch. */
export interface JourneyStop {
  name: string;
  /** "Start", "Bottom · lift valley station", "Launch". */
  role: string;
  /** "08:05"; null when the plan doesn't say. */
  time: string | null;
  /** The time is an estimate (after a hike). */
  approx: boolean;
}

/** One ride or walk between two stops, drawn as a coloured stretch of the timeline. */
export interface JourneyRide {
  icon: string;
  /** The map's colour for this mode. */
  colour: string;
  /** Walks and failed steps are dotted. */
  dotted: boolean;
  /** "IR 35", "PB"; null for walks, roads and hikes. */
  line: string | null;
  /** "Linthal", "Walk 5 min", "34 km by car", "Hike 4.8 km". */
  text: string;
  /** "08:05–09:20", "42 min", "+756 m / −3 m · about 3 h 07 min". */
  meta: string | null;
  /** Platform, trail grades, the walking-time rule. */
  details: string[];
  error: string | null;
}

/** A step of the trip (to the bottom, up): what it is, and its rides. */
export interface JourneyStage {
  title: string;
  /** "1 h 35 min · 1 change". */
  summary: string | null;
  rides: JourneyRide[];
}

export interface Journey {
  /** One more than `stages`: the stop before each stage, then the launch. */
  stops: JourneyStop[];
  stages: JourneyStage[];
  /** When to leave, when at the launch, and the time in between; null where unknown. */
  leave: string | null;
  arrive: string | null;
  arriveApprox: boolean;
  total: string | null;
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
  walk: '🚶',
};

const BY_LABELS: Record<string, string> = {
  public_transport: 'Public transport',
  car: 'Car',
  bike: 'Bike',
  road_bike: 'Road bike',
  mountain_bike: 'Mountain bike',
  e_bike: 'E-bike',
  lift: 'Lift',
  hike: 'Hike',
};

function minutesOf(time: string | null | undefined): number | null {
  const match = time ? /^(\d{1,2}):(\d{2})/.exec(time) : null;
  return match ? Number(match[1]) * 60 + Number(match[2]) : null;
}

function clock(minutes: number): string {
  const day = ((minutes % 1440) + 1440) % 1440;
  return `${String(Math.floor(day / 60)).padStart(2, '0')}:${String(day % 60).padStart(2, '0')}`;
}

/** "2 h 05 min", "42 min". */
export function durationText(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return hours ? `${hours} h ${String(rest).padStart(2, '0')} min` : `${rest} min`;
}

/** Minutes from `from` to `to` ("HH:MM"), past midnight if `to` is earlier. */
function span(from: string | null, to: string | null): number | null {
  const a = minutesOf(from);
  const b = minutesOf(to);
  return a === null || b === null ? null : (b - a + 1440) % 1440;
}

function legMode(by: string): LegMode {
  if (by === 'car') return 'car';
  if (by === 'hike') return 'foot';
  if (by === 'lift') return 'cableway';
  if (by === 'public_transport') return 'transit';
  return 'bike';
}

function sectionRide(section: TripSection): JourneyRide {
  if (section.walk_minutes !== undefined) {
    return {
      icon: ICONS['walk'],
      colour: LEG_COLOURS.walk,
      dotted: true,
      line: null,
      text: `Walk ${section.walk_minutes} min`,
      meta: section.to ? `to ${section.to}` : null,
      details: [],
      error: null,
    };
  }
  const mode: LegMode = section.lift ? 'cableway' : 'transit';
  return {
    icon: section.lift ? ICONS['lift'] : ICONS['public_transport'],
    colour: LEG_COLOURS[mode],
    dotted: false,
    line: section.line?.trim() || null,
    text: section.to ?? '?',
    meta:
      section.departure || section.arrival
        ? `${section.departure ?? '?'}–${section.arrival ?? '?'}`
        : null,
    details: section.platform ? [`Platform ${section.platform}`] : [],
    error: null,
  };
}

function stage(step: TripStep): JourneyStage {
  const label = BY_LABELS[step.by] ?? step.by.replace(/_/g, ' ');
  const where = step.step === 'to_the_bottom' ? 'to the bottom' : 'up';
  const title = `${label} ${where}`;
  if (step.error) {
    return {
      title,
      summary: null,
      rides: [
        {
          icon: '⚠️',
          colour: LEG_COLOURS.gap,
          dotted: true,
          line: null,
          text: "Couldn't be planned",
          meta: null,
          details: [],
          error: step.error,
        },
      ],
    };
  }
  if (step.sections) {
    const rides = step.sections.filter((s) => s.line && !s.lift).length;
    const minutes = span(step.departure ?? null, step.arrival ?? null);
    const summary = [
      minutes === null ? null : durationText(minutes),
      rides > 1 ? `${rides - 1} ${rides === 2 ? 'change' : 'changes'}` : null,
    ]
      .filter(Boolean)
      .join(' · ');
    return { title, summary: summary || null, rides: step.sections.map(sectionRide) };
  }
  const mode = legMode(step.by);
  if (step.by === 'hike') {
    return {
      title,
      summary: step.walking_time ? `about ${step.walking_time}` : null,
      rides: [
        {
          icon: ICONS['hike'],
          colour: LEG_COLOURS[mode],
          dotted: false,
          line: null,
          text: `Hike ${step.distance_km} km`,
          meta: `+${step.ascent_m} m / −${step.descent_m} m`,
          details: [
            ...(step.trail_grades ?? []).map((g) => `${g.km} km ${g.grade}`),
            'Walking time: DIN 33466 estimate without breaks.',
          ],
          error: null,
        },
      ],
    };
  }
  return {
    title,
    summary: step.duration ?? null,
    rides: [
      {
        icon: ICONS[step.by] ?? '➜',
        colour: LEG_COLOURS[mode],
        dotted: false,
        line: null,
        text: `${step.distance_km} km${step.via ? ` via ${step.via}` : ''}`,
        meta: step.duration ?? null,
        details: step.ends_before_bottom_m
          ? [`The road ends ${(step.ends_before_bottom_m / 1000).toFixed(1)} km before ${step.to}.`]
          : [],
        error: null,
      },
    ],
  };
}

/** When a step starts and ends, as far as the plan says. */
function stepTimes(step: TripStep): { start: string | null; end: string | null } {
  return {
    start: step.departure ?? step.leave_by ?? step.leave_at ?? null,
    end: step.arrival ?? step.at_the_bottom_by ?? step.at_the_bottom ?? null,
  };
}

/**
 * The trip as a timeline for the panel: the start, the bottom and the launch with their times,
 * and the rides between them. A hike's end time is the start time plus the DIN walking time.
 */
export function journey(result: TripResult): Journey {
  const steps = result.steps;
  const first = steps[0];
  const stops: JourneyStop[] = [];
  const startName =
    first?.step === 'up'
      ? result.bottom.name
      : (result.from_found ?? first?.from ?? first?.sections?.[0]?.from ?? 'Start');
  const firstTimes = first ? stepTimes(first) : { start: null, end: null };
  stops.push({
    name: startName,
    role: first?.step === 'up' ? 'Start · at the bottom' : 'Start',
    time: firstTimes.start,
    approx: false,
  });
  let previous: string | null = firstTimes.start;
  let approx = false;
  for (const [i, step] of steps.entries()) {
    const times = stepTimes(step);
    let end = step.error ? null : times.end;
    if (!end && !step.error && step.by === 'hike' && step.walking_time_minutes !== undefined) {
      const from = minutesOf(times.start ?? previous);
      if (from !== null) {
        end = clock(from + step.walking_time_minutes);
        approx = true;
      }
    }
    const atBottom = step.step === 'to_the_bottom';
    // A lift that doesn't reach the launch ends at its top station; a hike follows.
    const atTop = !atBottom && i < steps.length - 1;
    stops.push({
      name: atBottom
        ? result.bottom.name
        : atTop
          ? (step.to ?? step.sections?.at(-1)?.to ?? 'Top station')
          : result.launch.name,
      role: atBottom ? `Bottom · ${result.bottom.kind}` : atTop ? 'Top station' : 'Launch',
      time: end,
      approx: approx && end !== null,
    });
    previous = end;
  }
  const leave = stops[0].time;
  const launch = stops.at(-1)!;
  const total = span(leave, launch.time);
  return {
    stops,
    stages: steps.map(stage),
    leave,
    arrive: launch.time,
    arriveApprox: launch.approx,
    total: total === null ? null : durationText(total),
  };
}
