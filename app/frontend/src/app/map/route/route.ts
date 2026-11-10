import { DestroyRef, Injectable, computed, inject, linkedSignal, signal } from '@angular/core';
import type { AbstractAgent } from '@ag-ui/client';
import { CopilotKit } from '@copilotkit/angular';
import type { FeatureCollection, LineString, Point, Position } from 'geojson';
import type { LngLatBoundsLike } from 'maplibre-gl';
import type { TripResult } from '../../trip/getting-there/trip-plan';
import { LaunchSites, type LaunchSitesResult } from '../launch-sites/launch-sites';

/**
 * The AG-UI CUSTOM event the agent's `plan_route_to_launch` tool sends
 * (app/backend/para_oracle/tools/routes.py).
 */
export const ROUTE_EVENT = 'route';

/** The agent's `show_hiking_trails`: the official trails around a point, when the pilot asks. */
export const TRAILS_EVENT = 'hiking_trails';

/** Official hiking trails (swissTLM3D © swisstopo), already selected and clipped by the backend. */
export type Trails = FeatureCollection<LineString, TrailProperties>;

export interface TrailProperties {
  /** Blue-white alpine trail; swisstopo doesn't tell the other trails apart. */
  alpine: boolean;
}

/** The trails within a radius of a point, from `show_hiking_trails`. */
export interface TrailsArea {
  center: RoutePlace;
  radius_km: number;
  trails: Trails;
  source: string;
}

export const TRAIL_COLOUR = '#b8860b';
/** The glow that highlights the proposed hike. */
export const HIKE_GLOW_COLOUR = '#ffab40';
export const ALPINE_TRAIL_COLOUR = '#1e5bb8';

export type RouteMode = 'car' | 'bike' | 'public_transport' | 'hike';

/** `foot` is a hike, `walk` a short walk (to a stop, between stations), `gap` an unknown stretch. */
export type LegMode = 'car' | 'bike' | 'foot' | 'transit' | 'cableway' | 'walk' | 'gap';

export interface RoutePlace {
  name: string;
  latitude: number;
  longitude: number;
}

export interface RouteLeg {
  mode: LegMode;
  /** "S5 Luzern → Alpnachstad", "Hike 3.2 km, +850 m". */
  label: string;
  /** [lon, lat] pairs. */
  coordinates: [number, number][];
  /** Straight lines between stops or to the launch, not the real path. */
  schematic: boolean;
}

export interface Route {
  route_id: string;
  mode: RouteMode;
  from: RoutePlace;
  /** The launch. */
  to: RoutePlace;
  legs: RouteLeg[];
  /** "2 h 14 min by public transport". */
  summary: string;
  /** For a hike: the official trails within 300 m of it; null otherwise. */
  trails: Trails | null;
  /** Attribution text for the map. */
  source: string;
  /** The trip in steps, for the trip panel; null when the backend didn't send it. */
  trip: TripResult | null;
}

/** Each leg mode's colour, for the map and the legend. */
export const LEG_COLOURS: Record<LegMode, string> = {
  car: '#37474f',
  bike: '#00897b',
  foot: '#d84315',
  transit: '#c2185b',
  cableway: '#5e35b1',
  walk: '#d84315',
  gap: '#757575',
};

export interface RouteLegProperties {
  mode: LegMode;
  label: string;
  /** Schematic legs and gaps are dashed. */
  dashed: boolean;
}

export interface RouteEndProperties {
  end: 'start' | 'launch';
  name: string;
}

function isPlace(value: unknown): value is RoutePlace {
  const place = value as Partial<RoutePlace> | null;
  return (
    typeof place?.name === 'string' &&
    Number.isFinite(place.latitude) &&
    Number.isFinite(place.longitude)
  );
}

function isPosition(value: unknown): value is [number, number] {
  return (
    Array.isArray(value) &&
    value.length >= 2 &&
    Number.isFinite(value[0]) &&
    Number.isFinite(value[1])
  );
}

/**
 * The event's value, or null if it isn't a route. Points that are no [lon, lat] are dropped, and
 * legs left with fewer than two points.
 */
export function parseRoute(value: unknown): Route | null {
  const route = value as Partial<Route> | null;
  if (
    !route ||
    typeof route.route_id !== 'string' ||
    !isPlace(route.from) ||
    !isPlace(route.to) ||
    !Array.isArray(route.legs)
  ) {
    return null;
  }
  const legs = route.legs.flatMap((leg) => {
    const coordinates = Array.isArray(leg?.coordinates)
      ? leg.coordinates.filter(isPosition).map(([lng, lat]) => [lng, lat] as [number, number])
      : [];
    return coordinates.length >= 2 && leg.mode in LEG_COLOURS
      ? [
          {
            mode: leg.mode,
            label: typeof leg.label === 'string' ? leg.label : '',
            coordinates,
            schematic: leg.schematic === true,
          },
        ]
      : [];
  });
  return {
    ...(route as Route),
    legs,
    summary: typeof route.summary === 'string' ? route.summary : '',
    trails: parseTrails(route.trails),
    source: typeof route.source === 'string' ? route.source : '',
    trip: parseTrip(route.trip),
  };
}

/** The trip in steps, or null if it isn't one. */
export function parseTrip(value: unknown): TripResult | null {
  const trip = value as Partial<TripResult> | null;
  return trip &&
    Array.isArray(trip.steps) &&
    typeof trip.launch?.name === 'string' &&
    typeof trip.bottom?.name === 'string'
    ? { ...(trip as TripResult), notes: Array.isArray(trip.notes) ? trip.notes : [] }
    : null;
}

/**
 * The index in `result.sites` of the launch the route goes to (at its coordinates, which the
 * backend rounds to 5 decimals), or -1 when it goes elsewhere.
 */
export function routeSiteIndex(result: LaunchSitesResult | null, route: Route | null): number {
  if (!result || !route) {
    return -1;
  }
  return result.sites.findIndex(
    (site) =>
      Math.abs(site.latitude - route.to.latitude) < 1e-4 &&
      Math.abs(site.longitude - route.to.longitude) < 1e-4,
  );
}

/** Only well-formed lines; null when there are none. */
export function parseTrails(value: unknown): Trails | null {
  const collection = value as Partial<Trails> | null;
  if (!collection || !Array.isArray(collection.features)) {
    return null;
  }
  const features = collection.features.flatMap((feature) => {
    const coordinates = Array.isArray(feature?.geometry?.coordinates)
      ? feature.geometry.coordinates.filter(isPosition).map(([lng, lat]) => [lng, lat])
      : [];
    return coordinates.length >= 2
      ? [
          {
            type: 'Feature' as const,
            geometry: { type: 'LineString' as const, coordinates },
            properties: { alpine: feature.properties?.alpine === true },
          },
        ]
      : [];
  });
  return features.length ? { type: 'FeatureCollection', features } : null;
}

/** The event's value, or null if it holds no trails. */
export function parseTrailsArea(value: unknown): TrailsArea | null {
  const area = value as Partial<TrailsArea> | null;
  const trails = parseTrails(area?.trails);
  if (!area || !isPlace(area.center) || !trails) {
    return null;
  }
  return {
    center: area.center,
    radius_km: Number(area.radius_km) || 0,
    trails,
    source: typeof area.source === 'string' ? area.source : '',
  };
}

/** The trails to draw: the shown route's and the asked-for area's, together. */
export function trailFeatures(route: Route | null, area: TrailsArea | null): Trails {
  return {
    type: 'FeatureCollection',
    features: [...(route?.trails?.features ?? []), ...(area?.trails.features ?? [])],
  };
}

/** Whether a leg is drawn dashed: a straight line, not the real path, or an unknown stretch. */
export function isDashed(leg: RouteLeg): boolean {
  return leg.schematic || leg.mode === 'gap';
}

/** One line per leg; the feature id is the leg's index in `route.legs`. */
export function routeLegFeatures(
  route: Route | null,
): FeatureCollection<LineString, RouteLegProperties> {
  return {
    type: 'FeatureCollection',
    features: (route?.legs ?? []).map((leg, index) => ({
      type: 'Feature',
      id: index,
      geometry: { type: 'LineString', coordinates: leg.coordinates },
      properties: { mode: leg.mode, label: leg.label, dashed: isDashed(leg) },
    })),
  };
}

/** The start and the launch. */
export function routeEndFeatures(
  route: Route | null,
): FeatureCollection<Point, RouteEndProperties> {
  const ends: [RouteEndProperties['end'], RoutePlace][] = route
    ? [
        ['start', route.from],
        ['launch', route.to],
      ]
    : [];
  return {
    type: 'FeatureCollection',
    features: ends.map(([end, place]) => ({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [place.longitude, place.latitude] },
      properties: { end, name: place.name },
    })),
  };
}

/** The box around the legs, the start and the launch; null without a route. */
export function routeBounds(route: Route | null): LngLatBoundsLike | null {
  if (!route) {
    return null;
  }
  const points: Position[] = [
    [route.from.longitude, route.from.latitude],
    [route.to.longitude, route.to.latitude],
    ...route.legs.flatMap((leg) => leg.coordinates),
  ];
  const lngs = points.map(([lng]) => lng);
  const lats = points.map(([, lat]) => lat);
  return [
    [Math.min(...lngs), Math.min(...lats)],
    [Math.max(...lngs), Math.max(...lats)],
  ];
}

/**
 * The route the agent last put on the map. Every agent run is watched (CopilotKit may run a
 * per-thread clone of the agent), and a `route` CUSTOM event replaces what is shown. A route to
 * one of the shown launches selects it, so the trip panel shows that launch and how to get there.
 */
@Injectable({ providedIn: 'root' })
export class RouteLayer {
  private readonly launchSites = inject(LaunchSites);
  /** The latest route, kept while hidden so "Show route" can bring it back. */
  readonly route = signal<Route | null>(null);
  /**
   * The latest route when it goes to none of the shown launches, for the trip panel; a new
   * launch-site result clears it.
   */
  readonly elsewhere = linkedSignal<LaunchSitesResult | null, Route | null>({
    source: this.launchSites.result,
    computation: () => null,
  });
  /** Off after the route legend's "Hide"; a new route from the agent is shown again. */
  readonly visible = signal(true);
  /** The route on the map: the latest one, unless hidden. */
  readonly shown = computed(() => (this.visible() ? this.route() : null));
  /** The trails around a point the pilot asked for; kept while hidden, like the route. */
  readonly trailsArea = signal<TrailsArea | null>(null);
  readonly trailsVisible = signal(true);
  /** Every trail on the map: the shown route's and, unless hidden, the asked-for area's. */
  readonly shownTrails = computed(() =>
    trailFeatures(this.shown(), this.trailsVisible() ? this.trailsArea() : null),
  );

  constructor() {
    const watched = new WeakSet<AbstractAgent>();
    // Like LaunchSites: onAgentRunStarted is awaited before the run's request goes out.
    const subscription = inject(CopilotKit).core.subscribe({
      onAgentRunStarted: ({ agent }) => {
        if (watched.has(agent)) {
          return;
        }
        watched.add(agent);
        agent.subscribe({
          onCustomEvent: ({ event }) => {
            if (event.name === ROUTE_EVENT) {
              this.showRoute(event.value);
            } else if (event.name === TRAILS_EVENT) {
              const area = parseTrailsArea(event.value);
              if (area) {
                this.trailsArea.set(area);
                this.trailsVisible.set(true);
              }
            }
          },
        });
      },
    });
    inject(DestroyRef).onDestroy(() => subscription.unsubscribe());
  }

  /** Draws a route, from the agent or the trip panel's "Getting there", and selects its launch. */
  showRoute(value: unknown): void {
    const route = parseRoute(value);
    if (!route) {
      return;
    }
    this.route.set(route);
    this.visible.set(true);
    // The latest wins in the trip panel: the launch it goes to, else the route on its own.
    const index = routeSiteIndex(this.launchSites.result(), route);
    if (index >= 0) {
      this.launchSites.visible.set(true);
    }
    this.launchSites.selected.set(index >= 0 ? index : null);
    this.elsewhere.set(index >= 0 ? null : route);
  }

  hide(): void {
    this.visible.set(false);
  }

  show(): void {
    this.visible.set(true);
  }
}
