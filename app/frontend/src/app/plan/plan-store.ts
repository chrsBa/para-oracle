import { Injectable, computed, effect, signal } from '@angular/core';
import type { Landing, LaunchSite, LaunchSitesResult } from '../map/launch-sites/launch-sites';
import type { Route } from '../map/route/route';

/**
 * The pilot's plan: only their decisions (day, launch, landing, the way there, a checklist).
 * Searches, clicks on the map and the agent never change it by themselves: it changes only through
 * the pilot's click on "Add to plan" in a card, a confirmed proposal card, or the plan itself.
 * Each item is a snapshot taken when the pilot decided, so a later search doesn't touch it.
 */

/** A launch-site result without its launches: what a launch card needs around one launch. */
export type ResultMeta = Omit<LaunchSitesResult, 'sites'>;

export interface PlannedLaunch {
  result: ResultMeta;
  site: LaunchSite;
  /** ISO time the pilot added it: the forecast is as of then. */
  addedAt: string;
}

export interface PlannedRoute {
  route: Route;
  addedAt: string;
}

export interface CheckItem {
  id: string;
  text: string;
  done: boolean;
  /** Made from the launch's or route's warnings, by the agent, or typed by the pilot. */
  origin: 'launch' | 'route' | 'agent' | 'pilot';
}

export interface Plan {
  /** Swiss local date `YYYY-MM-DD`. */
  day: string | null;
  launch: PlannedLaunch | null;
  landing: Landing | null;
  route: PlannedRoute | null;
  checklist: CheckItem[];
  updatedAt: string | null;
}

export const EMPTY_PLAN: Plan = {
  day: null,
  launch: null,
  landing: null,
  route: null,
  checklist: [],
  updatedAt: null,
};

/** Longest checklist item the pilot can type; the backend drops longer state. */
export const MAX_CHECK_CHARS = 200;
const MAX_CHECKS = 30;
const STORAGE_KEY = 'para-oracle.plan';

/** The plan as the agent reads it (AG-UI state `trip_plan`; backend para_oracle/plan.py). */
export interface PlanForAgent {
  day: { date: string } | null;
  launch: {
    result_id: string;
    site_id: string;
    name: string;
    kind: string;
    latitude: number;
    longitude: number;
    altitude_m: number | null;
    date: string;
    fit: string;
    added_at: string;
  } | null;
  landing: { name: string; latitude: number | null; longitude: number | null; altitude_m: number | null } | null;
  route: { route_id: string; summary: string; from_place: string; to: string } | null;
  checklist: { text: string; done: boolean }[];
}

/** What a launch's search said, in a few words: "fits 10:00-14:00, up to 22 km/h, gusts 30 km/h". */
export function fitText(site: LaunchSite): string {
  if (site.status !== 'fits') {
    return 'no fitting hour in the search';
  }
  return [
    `fits ${site.hours_that_fit?.join(', ') ?? ''}`.trim(),
    site.wind_kmh_max === undefined ? null : `up to ${site.wind_kmh_max} km/h`,
    site.gust_kmh_max === undefined ? null : `gusts ${site.gust_kmh_max} km/h`,
  ]
    .filter(Boolean)
    .join(', ');
}

export function planForAgent(plan: Plan): PlanForAgent {
  const launch = plan.launch;
  const route = plan.route?.route;
  return {
    day: plan.day ? { date: plan.day } : null,
    launch: launch
      ? {
          result_id: launch.result.result_id,
          site_id: launch.site.site_id,
          name: launch.site.name.slice(0, 120),
          kind: launch.site.kind ?? 'launch_site',
          latitude: launch.site.latitude,
          longitude: launch.site.longitude,
          altitude_m: launch.site.altitude_m,
          date: launch.result.date,
          fit: fitText(launch.site).slice(0, 300),
          added_at: launch.addedAt,
        }
      : null,
    landing: plan.landing
      ? {
          name: plan.landing.name.slice(0, 120),
          latitude: plan.landing.latitude,
          longitude: plan.landing.longitude,
          altitude_m: plan.landing.altitude_m,
        }
      : null,
    route: route
      ? {
          route_id: route.route_id,
          summary: route.summary.slice(0, 300),
          from_place: route.from.name.slice(0, 120),
          to: route.to.name.slice(0, 120),
        }
      : null,
    checklist: plan.checklist.map((item) => ({ text: item.text, done: item.done })),
  };
}

/**
 * The checks a launch's warnings call for, made in code from the search result: never more than a
 * few, and always the DABS and NOTAM (no tool sees NOTAMs outside the DABS).
 */
export function launchChecks(site: LaunchSite, day: string): string[] {
  const checks = [`Check the DABS and NOTAMs for ${day} before you go`];
  if (site.foehn_warning) {
    checks.push(
      `${capital(site.foehn_warning.foehn)} ${site.foehn_warning.level} ${site.foehn_warning.hours.join(', ')}: check MeteoSwiss's föhn bulletin and the valley wind stations`,
    );
  }
  if (site.lee_warning) {
    checks.push(
      `Lee possible ${site.lee_warning.hours.join(', ')}: the wind above the launch blows from behind; check the upper wind and the live stations on the ridge`,
    );
  }
  const storms = site.local_forecast?.thunderstorm_risk_hours ?? [];
  if (storms.length) {
    checks.push(`Thunderstorms forecast ${storms.join(', ')}: be landed well before`);
  }
  const clearance = site.clouds?.cloud_base_above_launch_m_min;
  const lowCloud = site.clouds?.low_cloud_pct_max;
  if ((clearance != null && clearance < 500) || (lowCloud != null && lowCloud >= 50)) {
    checks.push('Check the webcams: low cloud at the launch or over the landing');
  }
  if (site.kind === 'hike_and_fly') {
    checks.push('Check the hike yourself: time, snow and your fitness are not checked');
  }
  return checks;
}

/** The checks a route calls for: whether its lifts run, which the timetable doesn't say. */
export function routeChecks(route: Route): string[] {
  return route.legs.some((leg) => leg.mode === 'cableway')
    ? ['Check that the lift runs that day (the timetable doesn’t say)']
    : [];
}

function capital(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

let nextId = 0;
function checkItem(text: string, origin: CheckItem['origin']): CheckItem {
  return {
    id: `${Date.now().toString(36)}-${(nextId++).toString(36)}`,
    text: text.trim().slice(0, MAX_CHECK_CHARS),
    done: false,
    origin,
  };
}

/** Adds items whose text isn't on the list yet. */
export function withChecks(
  list: CheckItem[],
  texts: string[],
  origin: CheckItem['origin'],
): CheckItem[] {
  const known = new Set(list.map((item) => item.text.toLowerCase()));
  const added: CheckItem[] = [];
  for (const text of texts.map((t) => t.trim())) {
    if (text && !known.has(text.toLowerCase())) {
      known.add(text.toLowerCase());
      added.push(checkItem(text, origin));
    }
  }
  return [...list, ...added].slice(0, MAX_CHECKS);
}

/** A stored plan; anything missing or malformed falls back to an empty plan. */
export function parsePlan(raw: string | null): Plan {
  if (!raw) {
    return EMPTY_PLAN;
  }
  try {
    const stored = JSON.parse(raw) as Partial<Plan> & { version?: number };
    if (stored.version !== 1) {
      return EMPTY_PLAN;
    }
    const launch = stored.launch;
    return {
      day: typeof stored.day === 'string' ? stored.day : null,
      launch:
        launch?.site && typeof launch.site.site_id === 'string' && launch.result?.date
          ? launch
          : null,
      landing: stored.landing && typeof stored.landing.name === 'string' ? stored.landing : null,
      route:
        stored.route?.route && typeof stored.route.route.route_id === 'string'
          ? stored.route
          : null,
      checklist: Array.isArray(stored.checklist)
        ? stored.checklist.filter((item) => typeof item?.text === 'string')
        : [],
      updatedAt: typeof stored.updatedAt === 'string' ? stored.updatedAt : null,
    };
  } catch {
    return EMPTY_PLAN;
  }
}

/** Splits a launch-site result into the launch and what the card needs around it. */
export function resultMeta(result: LaunchSitesResult): ResultMeta {
  const { sites: _sites, ...meta } = result;
  return meta;
}

/** Whether `site`, searched for `date`, is the plan's launch. */
export function isPlannedLaunch(plan: Plan, site: LaunchSite, date: string): boolean {
  return plan.launch?.site.site_id === site.site_id && plan.launch.result.date === date;
}

/**
 * The plan in this browser, kept in localStorage so it survives a reload. Every change is an
 * explicit method call from a click; nothing here listens to the agent.
 */
@Injectable({ providedIn: 'root' })
export class PlanStore {
  readonly plan = signal<Plan>(parsePlan(readStored()));
  /** Bumped on every change, so the top bar's Plan button can flash. */
  readonly changes = signal(0);
  readonly isEmpty = computed(() => {
    const plan = this.plan();
    return !plan.day && !plan.launch && !plan.landing && !plan.route && !plan.checklist.length;
  });
  /** Decisions in the plan, for the Plan button's badge: the filled slots (the day counts with the launch). */
  readonly count = computed(() => {
    const plan = this.plan();
    return [plan.launch ?? plan.day, plan.landing, plan.route].filter(Boolean).length;
  });
  readonly forAgent = computed(() => planForAgent(this.plan()));
  /** Whether the plan window over the map is open (top bar's Plan button, "Open plan" links). */
  readonly open = signal(false);

  constructor() {
    effect(() => {
      const plan = this.plan();
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify({ version: 1, ...plan }));
      } catch {
        // Storage blocked: the plan lasts until the page reloads.
      }
    });
  }

  /**
   * Sets the plan's launch and day. Another launch replaces the old one together with its landing
   * and route, which belonged to it; the launch's checks are added to the checklist.
   */
  setLaunch(result: LaunchSitesResult | ResultMeta, site: LaunchSite): void {
    const meta = 'sites' in result ? resultMeta(result) : result;
    this.update((plan) => {
      const same = plan.launch?.site.site_id === site.site_id;
      return {
        ...plan,
        day: meta.date,
        launch: { result: meta, site, addedAt: new Date().toISOString() },
        landing: same ? plan.landing : null,
        route: same ? plan.route : null,
        checklist: withChecks(
          same ? plan.checklist : plan.checklist.filter((item) => item.origin !== 'launch' && item.origin !== 'route'),
          launchChecks(site, meta.date),
          'launch',
        ),
      };
    });
  }

  setLanding(landing: Landing | null): void {
    this.update((plan) => ({ ...plan, landing }));
  }

  setRoute(route: Route | null): void {
    this.update((plan) => ({
      ...plan,
      route: route ? { route, addedAt: new Date().toISOString() } : null,
      checklist: route
        ? withChecks(plan.checklist, routeChecks(route), 'route')
        : plan.checklist.filter((item) => item.origin !== 'route'),
    }));
  }

  /** Sets the day; a launch searched for another day no longer fits the plan and goes. */
  setDay(day: string): void {
    this.update((plan) => {
      const keep = !plan.launch || plan.launch.result.date === day;
      return keep
        ? { ...plan, day }
        : { ...plan, day, launch: null, landing: null, route: null };
    });
  }

  removeLaunch(): void {
    this.update((plan) => ({
      ...plan,
      launch: null,
      landing: null,
      route: null,
      checklist: plan.checklist.filter((item) => item.origin !== 'launch' && item.origin !== 'route'),
    }));
  }

  addChecks(texts: string[], origin: CheckItem['origin']): void {
    this.update((plan) => ({ ...plan, checklist: withChecks(plan.checklist, texts, origin) }));
  }

  toggleCheck(id: string): void {
    this.update((plan) => ({
      ...plan,
      checklist: plan.checklist.map((item) => (item.id === id ? { ...item, done: !item.done } : item)),
    }));
  }

  removeCheck(id: string): void {
    this.update((plan) => ({ ...plan, checklist: plan.checklist.filter((item) => item.id !== id) }));
  }

  clear(): void {
    this.plan.set(EMPTY_PLAN);
    this.changes.update((n) => n + 1);
  }

  /** Puts back an earlier plan, as it was (the Undo of a change the agent applied). */
  restore(plan: Plan): void {
    this.plan.set(plan);
    this.changes.update((n) => n + 1);
  }

  private update(change: (plan: Plan) => Plan): void {
    this.plan.update((plan) => ({ ...change(plan), updatedAt: new Date().toISOString() }));
    this.changes.update((n) => n + 1);
  }
}

function readStored(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}
