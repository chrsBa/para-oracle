import { computed, DestroyRef, Injectable, inject, linkedSignal, signal } from '@angular/core';
import type { AbstractAgent } from '@ag-ui/client';
import { CopilotKit } from '@copilotkit/angular';
import type { FeatureCollection, LineString, Point } from 'geojson';
import type { LngLatBoundsLike } from 'maplibre-gl';
import { arrowRotation, windClass } from '../wind/wind-layer';
import { drawLaunchIcon, launchIconId, type LaunchKind, type Sector } from './launch-site-icon';

/**
 * The AG-UI CUSTOM event the agent's `show_launch_sites_on_map` tool sends
 * (app/backend/para_oracle/tools/launch_sites.py, MAP_EVENT).
 */
export const LAUNCH_SITES_EVENT = 'launch_sites';

/**
 * The agent's `show_launch_site`: one launch the pilot asked about, to show on the map beside its
 * card in the chat (FOCUS_EVENT). It never changes the pilot's plan.
 */
export const FOCUS_EVENT = 'launch_site_focus';

/** A photo of a launch, for its card (today: the hike & fly route page's photo). */
export interface SitePhoto {
  url: string;
  /** The photographer, as the source credits them ("@pilot"); null if not given. */
  credit?: string | null;
  /** The page the photo comes from. */
  page?: string | null;
  source: string;
  /** The image's width / height; with `panels`, the image is a collage of several photos. */
  aspect?: number;
  /** Each photo of a collage as [left, right] fractions of the image's width. */
  panels?: [number, number][];
  /** A smaller copy for the cards, and a larger one for the viewer (else `url`). */
  thumb?: string;
  large?: string;
}

/** One launch of a `find_launch_sites` result, as the backend sends it. */
export interface LaunchSite {
  site_id: string;
  /** Missing in results from before hike & fly: then an SHV/FSVL launch site. */
  kind?: LaunchKind;
  /** Only for hike & fly: the route from hikeandfly.com. */
  hike?: {
    start: string | null;
    landing: string | null;
    hike_gain_m: number | null;
    flight_gain_m: number | null;
    url: string | null;
    /** The swisstopo place the launch was matched to. */
    located_as: string | null;
  };
  name: string;
  area: string;
  /** How to reach the launch, from the SHV/FSVL poster, in the poster's language. */
  access?: string;
  /** Canton code and municipality (swisstopo boundaries); null if not known. */
  canton?: string | null;
  municipality?: string | null;
  /** Straight-line km to the place of a `near` search. */
  distance_km?: number;
  latitude: number;
  longitude: number;
  altitude_m: number | null;
  difficulty: string | null;
  wind_on_poster: string | null;
  /** Clockwise [from, to] the wind may blow from, read from the poster; [0, 360] is every direction. */
  sectors_from_deg?: Sector[];
  /** The landings on the launch's SHV/FSVL poster, nearest first; missing for hike & fly. */
  landings?: Landing[];
  /** Photos for the card; only the map's copy has them, never the agent. */
  photos?: SitePhoto[];
  /** Swiss local "07:14-17:08": only hours in it were checked. */
  daylight: string;
  status: 'fits' | 'no_fit';
  /** Only for "fits": "10:00-14:00" windows, and the strongest wind and gusts in them. */
  hours_that_fit?: string[];
  wind_kmh_max?: number;
  gust_kmh_max?: number;
  /** Clockwise [from, to] of the wind directions in the fitting hours. */
  wind_from_deg?: [number, number];
  /**
   * [wind km/h, from degrees, gusts km/h, fits, why not] per hour of `LaunchSitesResult.hours`;
   * "why not" lists the reasons (HOUR_REASONS keys) an hour doesn't fit.
   */
  hourly?: [number | null, number | null, number | null, boolean, string[]?][];
  /**
   * Only for "fits": the ceiling over the launch and the airspace warnings for it and within 5 km
   * (backend airspace.site_airspace). Missing when the airspace couldn't be checked.
   */
  airspace?: LaunchAirspace;
  /**
   * Set when a likely or possible föhn falls on the launch's side of the Alps (backend
   * foehn_warning). Never a reason the launch fails.
   */
  foehn_warning?: FoehnWarning;
  /**
   * Only for "fits": the strongest wind 100, 200 and 500 m above the launch in the fitting hours
   * (backend above_launch_at, DWD ICON). Missing when it couldn't be checked.
   */
  wind_above_launch?: {
    above_launch_m: number;
    wind_kmh_max: number;
    from_deg: number;
    model_height_above_launch_m: number;
  }[];
  /**
   * Only for "fits": the wind higher above the launch blows over the ridge from behind (backend
   * lee_warning). Never a reason the launch fails.
   */
  lee_warning?: {
    hours: string[];
    wind_kmh_max: number;
    from_deg: number;
    above_launch_m: number;
    model_height_above_launch_m: number;
  };
  /** Only for "fits": the wind at the launch's nearest landing (backend landing_wind_at). */
  landing_wind?:
    | {
        checked: true;
        landing: string;
        distance_km: number;
        wind_kmh_max: number;
        gust_kmh_max: number;
      }
    | { checked: false; why: string };
  /** Only for "fits": MeteoSwiss's local forecast at the nearest forecast point (backend local_forecast_at). */
  local_forecast?: {
    forecast_point: string | null;
    distance_km?: number;
    rain_mm_max?: number;
    rain_probability_max_pct?: number;
    thunderstorm_risk_hours?: string[];
  };
  /** Only for "fits": the cloud base and low cloud in the fitting hours (backend clouds_at). */
  clouds?: {
    cloud_base_m_min?: number | null;
    low_cloud_pct_max?: number | null;
    cloud_base_above_launch_m_min?: number | null;
    cloud_base?: string;
    hours_without_cloud_data?: number;
  };
  /** Only for "no_fit": hours that failed, by reason. */
  hours_failing?: Partial<
    Record<
      | 'wind_direction'
      | 'wind_speed'
      | 'gusts'
      | 'wind_aloft'
      | 'landing_wind'
      | 'rain'
      | 'thunderstorm'
      | 'cloud_base'
      | 'no_local_forecast'
      | 'no_aloft_data'
      | 'no_landing_data'
      | 'no_data'
      | 'dark',
      number
    >
  >;
}

/**
 * A landing field on a launch's SHV/FSVL poster (backend describe_landing). The poster doesn't say
 * which launch lands where; texts are in the poster's language.
 */
export interface Landing {
  name: string;
  /** Null when the poster has none or they are known to be wrong (`problem` says which). */
  latitude: number | null;
  longitude: number | null;
  altitude_m: number | null;
  /** Straight-line km from the launch. */
  distance_km?: number;
  height_below_launch_m?: number;
  difficulty?: string;
  remarks?: string;
  landing_pattern?: string;
  problem?: string;
}

export interface LandingProperties {
  name: string;
  /** "Altdorf 437m · 2.4 km": the name and the distance, for the map label. */
  label: string;
}

/** The selected launch's landings that have coordinates, as map features. */
export function landingFeatures(
  site: LaunchSite | undefined,
): FeatureCollection<Point, LandingProperties> {
  return {
    type: 'FeatureCollection',
    features: (site?.landings ?? []).flatMap((landing) =>
      Number.isFinite(landing.latitude) && Number.isFinite(landing.longitude)
        ? [
            {
              type: 'Feature' as const,
              geometry: {
                type: 'Point' as const,
                coordinates: [landing.longitude!, landing.latitude!],
              },
              properties: {
                name: landing.name,
                label:
                  landing.distance_km === undefined
                    ? landing.name
                    : `${landing.name} · ${landing.distance_km} km`,
              },
            },
          ]
        : [],
    ),
  };
}

/** A straight line from the launch to each of its landings that has coordinates. */
export function landingLinks(site: LaunchSite | undefined): FeatureCollection<LineString> {
  const from = site ? [site.longitude, site.latitude] : [];
  return {
    type: 'FeatureCollection',
    features: landingFeatures(site).features.map((landing) => ({
      type: 'Feature' as const,
      geometry: { type: 'LineString' as const, coordinates: [from, landing.geometry.coordinates] },
      properties: {},
    })),
  };
}

/** The launch and its drawable landings: what to frame when it is selected. */
export function launchWithLandings(site: LaunchSite): [number, number][] {
  return [
    [site.longitude, site.latitude],
    ...landingFeatures(site).features.map(
      (landing) => landing.geometry.coordinates as [number, number],
    ),
  ];
}

/** One line per landing for the launch's popup. */
export function landingLines(
  site: LaunchSite | undefined,
): { name: string; facts: string; remarks: string | null; problem: string | null }[] {
  return (site?.landings ?? []).map((landing) => ({
    name: landing.name,
    facts: [
      landing.distance_km === undefined ? null : `${landing.distance_km} km`,
      landing.height_below_launch_m === undefined
        ? null
        : `${landing.height_below_launch_m} m below the launch`,
      landing.difficulty ?? null,
    ]
      .filter(Boolean)
      .join(' · '),
    remarks: [landing.remarks, landing.landing_pattern].filter(Boolean).join(' ') || null,
    problem: landing.problem ? `Not on the map: ${landing.problem}` : null,
  }));
}

export type FoehnLevel = 'likely' | 'possible';

export interface FoehnWarning {
  /** "south föhn" or "north föhn". */
  foehn: string;
  level: FoehnLevel;
  /** Swiss local "10:00-14:00" windows. */
  hours: string[];
}

/** One föhn direction of the day (backend foehn.summarise). */
export interface FoehnSide {
  foehn: string;
  level: FoehnLevel | null;
  /** Which launches it falls on, in words. */
  affects: string;
  gradient_hpa_max: number | null;
  /** "Lugano minus Zurich" or the other way round. */
  gradient: string;
  hours_likely?: string[];
  hours_possible?: string[];
  valleys_with_foehn_wind?: string[];
  /** "60 km/h from 200° over the Gotthard". */
  stream_700hpa_max?: string;
}

/** The day's föhn risk (backend foehn.FoehnStore.day), or why it wasn't checked. */
export type FoehnDay =
  | { level: FoehnLevel | null; hours_local: string; sides: FoehnSide[]; caveat: string }
  | { error: string };

export interface LaunchAirspace {
  ceiling_m?: number;
  ceiling_by?: string;
  /** Set when no always-active airspace lies over the launch. */
  ceiling?: string;
  conditional_ceilings?: { m: number; by: string; when: string }[];
  warnings: { level: 'danger' | 'caution' | 'info'; text: string }[];
}

/** The ceiling line of a launch's popup. */
export function ceilingText(airspace: LaunchAirspace): string {
  if (airspace.ceiling_m === undefined) {
    return 'No always-active airspace over the launch in the data';
  }
  const others = (airspace.conditional_ceilings ?? []).map((c) => `${c.m} m ${c.when}`).join(', ');
  return `Ceiling ${airspace.ceiling_m} m (${airspace.ceiling_by})${others ? `; lower at times: ${others}` : ''}`;
}

export interface LaunchSitesResult {
  result_id: string;
  /** Swiss local date `YYYY-MM-DD`. */
  date: string;
  hours_local: string;
  limits: { wind_kmh_below: number; gusts_kmh_below: number };
  /** Swiss local ISO times of the hourly wind, 06:00-20:00 like the time bar. */
  hours?: string[];
  fetched_at: string | null;
  source: string;
  /** Missing in results from before the föhn check; null when it didn't run. */
  foehn?: FoehnDay | null;
  sites: LaunchSite[];
}

export interface LaunchSiteProperties {
  name: string;
  status: LaunchSite['status'];
  /** The wind rose image: see launchIcons. */
  icon: string;
}

/** The event's value, or null if it isn't a result; launches without usable coordinates are dropped. */
export function parseLaunchSites(value: unknown): LaunchSitesResult | null {
  const result = value as Partial<LaunchSitesResult> | null;
  if (!result || typeof result.date !== 'string' || !Array.isArray(result.sites)) {
    return null;
  }
  const sites = result.sites.filter(
    (site) =>
      Number.isFinite(site?.latitude) &&
      Number.isFinite(site?.longitude) &&
      (site.status === 'fits' || site.status === 'no_fit'),
  );
  return { ...(result as LaunchSitesResult), sites };
}

/** Map features; the feature id is the launch's index in `result.sites`. */
export function launchSiteFeatures(
  result: LaunchSitesResult | null,
  hourIndex = -1,
): FeatureCollection<Point, LaunchSiteProperties> {
  return {
    type: 'FeatureCollection',
    features: (result?.sites ?? []).map((site, index) => {
      const status = statusAt(site, hourIndex);
      return {
        type: 'Feature',
        id: index,
        geometry: { type: 'Point', coordinates: [site.longitude, site.latitude] },
        properties: {
          name: site.name,
          status,
          icon: launchIconId(site.sectors_from_deg, status, site.kind),
        },
      };
    }),
  };
}

/**
 * Whether the wind fits at the launch in the hour the map shows (from the launch's side, below
 * both limits, in the searched hours and daylight), so the colour always agrees with the arrow.
 * Without that hour in the result: whether it fits at any searched hour.
 */
export function statusAt(site: LaunchSite, hourIndex: number): LaunchSite['status'] {
  const hour = hourIndex >= 0 ? site.hourly?.[hourIndex] : undefined;
  if (!hour) {
    return site.status;
  }
  return hour[3] === true ? 'fits' : 'no_fit';
}

/** The forecast at one launch for one hour. */
export interface LaunchHour {
  speed: number;
  /** Degrees the wind blows from. */
  direction: number;
  gusts: number | null;
  fits: boolean;
  /** Why it doesn't fit, in words; empty when it fits. */
  why: string[];
}

/** The backend's reasons an hour doesn't fit (tools/launch_sites.py, hour_failures). */
export const HOUR_REASONS: Record<string, string> = {
  wind_direction: "wind not from the launch's side",
  wind_speed: 'wind too strong',
  gusts: 'gusts too strong',
  wind_aloft: 'wind too strong above the launch',
  landing_wind: 'wind too strong at the landing',
  rain: 'rain forecast',
  thunderstorm: 'thunderstorm risk',
  cloud_base: 'cloud base too low',
  no_local_forecast: 'no MeteoSwiss local forecast',
  no_aloft_data: 'no wind data above the launch',
  no_landing_data: 'no wind data at the landing',
  dark: 'dark',
  no_data: 'no data',
  outside_hours: 'outside the searched hours',
};

/** The index of `time` (an ISO time from the time bar) in the result's hours, or -1. */
export function launchHourIndex(
  result: LaunchSitesResult | null,
  time: string | undefined,
): number {
  if (!result?.hours || !time) {
    return -1;
  }
  const instant = Date.parse(time);
  return result.hours.findIndex((hour) => Date.parse(hour) === instant);
}

/** The first of the result's hours in which any launch fits: where its flyable window starts. */
export function firstFitTime(result: LaunchSitesResult | null): string | null {
  const index = (result?.hours ?? []).findIndex((_, i) =>
    result!.sites.some((site) => site.hourly?.[i]?.[3] === true),
  );
  return index >= 0 ? result!.hours![index] : null;
}

export function launchHour(site: LaunchSite | undefined, index: number): LaunchHour | null {
  const [speed, direction, gusts, fits, why] = site?.hourly?.[index] ?? [];
  if (speed == null || direction == null) {
    return null;
  }
  return {
    speed,
    direction,
    gusts: gusts ?? null,
    fits: fits === true,
    why: (why ?? []).map((reason) => HOUR_REASONS[reason] ?? reason),
  };
}

/** Properties of one launch's forecast arrow: the wind layer's arrow images and rotation. */
export interface LaunchWindProperties {
  rot: number;
  cls: string;
}

/**
 * The forecast arrow at each launch for one hour; the feature id is the launch's index in
 * `result.sites`, so a click opens its popup. Empty when the hour isn't in the result.
 */
export function launchWindFrame(
  result: LaunchSitesResult | null,
  time: string | undefined,
): FeatureCollection<Point, LaunchWindProperties> {
  const index = launchHourIndex(result, time);
  const features = (result?.sites ?? []).flatMap((site, id) => {
    const hour = launchHour(site, index);
    return hour
      ? [
          {
            type: 'Feature' as const,
            id,
            geometry: { type: 'Point' as const, coordinates: [site.longitude, site.latitude] },
            properties: { rot: arrowRotation(hour.direction), cls: windClass(hour.speed) },
          },
        ]
      : [];
  });
  return { type: 'FeatureCollection', features };
}

/** The wedge images: one per distinct set of sectors, kind and colour in the result. */
export function launchIcons(result: LaunchSitesResult | null): { id: string; data: ImageData }[] {
  // Both colours for every set of sectors: the hour on the time bar decides which one shows.
  const icons = new Map<
    string,
    [Sector[] | undefined, LaunchSite['status'], LaunchKind | undefined]
  >();
  for (const site of result?.sites ?? []) {
    for (const status of ['fits', 'no_fit'] as const) {
      icons.set(launchIconId(site.sectors_from_deg, status, site.kind), [
        site.sectors_from_deg,
        status,
        site.kind,
      ]);
    }
  }
  return [...icons].flatMap(([id, [sectors, status, kind]]) => {
    const data = drawLaunchIcon(sectors, status, kind);
    return data ? [{ id, data }] : [];
  });
}

/** The box around the launches that fit (all launches if none fit); null if there are none. */
export function launchSiteBounds(result: LaunchSitesResult | null): LngLatBoundsLike | null {
  const sites = result?.sites ?? [];
  const fitting = sites.filter((site) => site.status === 'fits');
  const framed = fitting.length ? fitting : sites;
  if (!framed.length) {
    return null;
  }
  const lngs = framed.map((site) => site.longitude);
  const lats = framed.map((site) => site.latitude);
  return [
    [Math.min(...lngs), Math.min(...lats)],
    [Math.max(...lngs), Math.max(...lats)],
  ];
}

/** "SW to W" style text is the poster's; this names the forecast directions: "from 200° to 250°". */
export function directionRange(range: [number, number] | undefined): string | null {
  if (!range) {
    return null;
  }
  const [from, to] = range;
  return from === to ? `from ${from}°` : `from ${from}° to ${to}°`;
}

/** Why a launch doesn't fit: "wind direction 6 h, gusts 2 h". */
export function failingText(failing: LaunchSite['hours_failing']): string | null {
  const labels: Record<string, string> = {
    wind_direction: 'wind direction',
    wind_speed: 'wind',
    gusts: 'gusts',
    wind_aloft: 'wind above the launch',
    landing_wind: 'wind at the landing',
    rain: 'rain',
    thunderstorm: 'thunderstorm risk',
    cloud_base: 'low cloud base',
    no_local_forecast: 'no local forecast',
    no_aloft_data: 'no wind data above',
    no_landing_data: 'no landing wind data',
    no_data: 'no data',
    dark: 'dark',
  };
  const parts = Object.entries(failing ?? {})
    .filter(([, hours]) => hours)
    .map(([reason, hours]) => `${labels[reason] ?? reason} ${hours} h`);
  return parts.length ? parts.join(', ') : null;
}

/** A result with the launches of `extra` it lacks: a partial redraw mustn't lose launches. */
function merged(known: LaunchSitesResult | undefined, extra: LaunchSitesResult): LaunchSitesResult {
  if (!known) {
    return extra;
  }
  const ids = new Set(known.sites.map((site) => site.site_id));
  return { ...known, sites: [...known.sites, ...extra.sites.filter((site) => !ids.has(site.site_id))] };
}

/**
 * The launch sites the agent last put on the map, and every result of this page so a card in the
 * chat can find its launch. Every agent run is watched (CopilotKit may run a per-thread clone of
 * the agent): a `launch_sites` CUSTOM event replaces what is shown, a `launch_site_focus` event
 * shows one launch. None of this touches the pilot's plan (plan/plan-store.ts).
 */
@Injectable({ providedIn: 'root' })
export class LaunchSites {
  readonly result = signal<LaunchSitesResult | null>(null);
  /** The selected launch's index in the result, whose card the map shows; a new result clears it. */
  readonly selected = linkedSignal<LaunchSitesResult | null, number | null>({
    source: this.result,
    computation: () => null,
  });
  /** Whether the launches are drawn on the map. Hiding keeps the result; a new result shows it. */
  readonly visible = linkedSignal<LaunchSitesResult | null, boolean>({
    source: this.result,
    computation: () => true,
  });
  /** The result while it is shown on the map, else null: what the map layers draw. */
  readonly shown = computed(() => (this.visible() ? this.result() : null));
  /** Every result by its id, with all launches any event of it carried. */
  private readonly results = signal<ReadonlyMap<string, LaunchSitesResult>>(new Map());

  constructor() {
    const watched = new WeakSet<AbstractAgent>();
    // onAgentRunStarted is awaited before the run's request goes out, so no event is missed.
    const subscription = inject(CopilotKit).core.subscribe({
      onAgentRunStarted: ({ agent }) => {
        if (watched.has(agent)) {
          return;
        }
        watched.add(agent);
        agent.subscribe({
          onCustomEvent: ({ event }) => {
            if (event.name === LAUNCH_SITES_EVENT) {
              const result = parseLaunchSites(event.value);
              if (result) {
                this.remember(result);
                this.result.set(result);
              }
            } else if (event.name === FOCUS_EVENT) {
              const value = event.value as { result_id?: unknown; site_id?: unknown } | null;
              this.focus(value?.result_id, value?.site_id);
            }
          },
        });
      },
    });
    inject(DestroyRef).onDestroy(() => subscription.unsubscribe());
  }

  /** The result with this id, as far as this page has seen it; undefined if never seen. */
  byId(resultId: string | null | undefined): LaunchSitesResult | undefined {
    return resultId ? this.results().get(resultId) : undefined;
  }

  /** One launch of a known result; undefined if this page hasn't seen it. */
  site(resultId: string | null | undefined, siteId: string | null | undefined): LaunchSite | undefined {
    return this.byId(resultId)?.sites.find((site) => site.site_id === siteId);
  }

  remember(result: LaunchSitesResult): void {
    if (!result.result_id) {
      return;
    }
    this.results.update((known) => new Map(known).set(result.result_id, merged(known.get(result.result_id), result)));
  }

  /**
   * Shows one launch on the map: its result (a known one, when the map shows another) and the
   * launch selected. Nothing when the launch isn't known.
   */
  focus(resultId: unknown, siteId: unknown): void {
    const current = this.result();
    if (typeof resultId === 'string' && resultId && current?.result_id !== resultId) {
      const known = this.byId(resultId);
      if (!known?.sites.some((site) => site.site_id === siteId)) {
        return;
      }
      this.result.set(known);
    }
    this.selectSite(siteId);
  }

  /** Selects a launch of the current result by its id and shows the launches; else nothing. */
  selectSite(siteId: unknown): void {
    const index = this.result()?.sites.findIndex((site) => site.site_id === siteId) ?? -1;
    if (index >= 0) {
      this.visible.set(true);
      this.selected.set(index);
    }
  }

  toggleVisible(): void {
    this.visible.update((visible) => !visible);
  }

  /** Clears the map and every remembered result, for a new trip. */
  clear(): void {
    this.result.set(null);
    this.results.set(new Map());
  }
}
