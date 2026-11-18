import { DestroyRef, Injectable, computed, inject, signal } from '@angular/core';
import { HttpErrorResponse, httpResource, type HttpResourceRequest } from '@angular/common/http';
import type { AbstractAgent } from '@ag-ui/client';
import { CopilotKit } from '@copilotkit/angular';
import type { FeatureCollection, MultiPolygon, Polygon } from 'geojson';
import { BACKEND_URL } from '../../backend-url';
import { ForecastTime } from '../../forecast/forecast-time';
import { TestData } from '../../test-data';

/**
 * The AG-UI CUSTOM event the agent's `show_airspace_on_map` tool sends
 * (app/backend/para_oracle/tools/airspace.py, MAP_EVENT).
 */
export const AIRSPACE_EVENT = 'airspace';

/**
 * How the map draws an airspace (backend `map_category`): `always` limits the height all day,
 * `dabs_active` is active per the day's DABS, `conditional` only at times (HX, MIL ON, a DABS area
 * of unknown status), `radio` needs radio contact (FIZ/RMZ), `inactive` is a DABS area the DABS
 * doesn't activate, `info` is informational (airfields, glider sectors), `wildlife` an SHV
 * wildlife agreement.
 */
export type AirspaceCategory =
  'always' | 'dabs_active' | 'conditional' | 'radio' | 'inactive' | 'info' | 'wildlife';

/** One airspace or wildlife zone, as `GET /api/layers/airspace` sends it; empty fields are left out. */
export interface AirspaceProperties {
  kind: 'airspace' | 'wildlife';
  name: string;
  type: string;
  type_name: string;
  /** "1700 m AMSL", "GND", "FL130"… as published. */
  lower: string;
  upper: string;
  /** The floor in metres above sea level; 0 from the ground; missing when only above ground. */
  floor_m?: number;
  /** A height above ground that can lift the floor ("… or 300 m AGL, whichever is higher"). */
  floor_agl_m?: number;
  category: AirspaceCategory;
  status?: string;
  /** Swiss local "14:00–16:00 LT" windows of a DABS activation. */
  dabs_times?: string[];
  /** The same windows as [start, end] ISO instants. */
  dabs_windows?: [string, string][];
  frequency?: string;
  callsign?: string;
  info?: string;
}

export interface AirspaceDay {
  /** Swiss local date `YYYY-MM-DD`. */
  date: string;
  dabs: {
    date: string | null;
    version: number | null;
    generated_utc: string | null;
    url: string | null;
    error: string | null;
    /** DABS items of the day, NOTAM activities without a polygon included. */
    activations: number;
  };
  sources: Record<string, { url: string; fetched_utc: string; features: number }>;
  source: string;
  features: FeatureCollection<Polygon | MultiPolygon, AirspaceProperties>;
}

/** `dabs_active` split by the time bar's hour: active at that hour, or only at other hours. */
export type DrawnCategory = Exclude<AirspaceCategory, 'dabs_active'> | 'dabs_now' | 'dabs_later';

export interface DrawnAirspaceProperties {
  name: string;
  cat: DrawnCategory;
  /** For the colour: the floor, with a floor only above ground counted as the ground. */
  floor: number;
  /** "1700 m" for the label; missing for informational areas. */
  label?: string;
}

/** Floor bands in metres above sea level, low (warm) to high (cool). Lower bounds inclusive. */
export const FLOOR_BANDS: readonly { min: number; colour: string; label: string }[] = [
  { min: -Infinity, colour: '#c62828', label: 'From the ground' },
  { min: 1, colour: '#ef6c00', label: 'Below 1,500 m' },
  { min: 1500, colour: '#f9a825', label: '1,500–2,000 m' },
  { min: 2000, colour: '#9e9d24', label: '2,000–2,500 m' },
  { min: 2500, colour: '#2e7d32', label: '2,500–3,000 m' },
  { min: 3000, colour: '#00838f', label: '3,000–4,000 m' },
  { min: 4000, colour: '#1565c0', label: '4,000 m and higher' },
];

export const DABS_COLOUR = '#b71c1c';
export const WILDLIFE_COLOUR = '#8d6e63';
export const MUTED_COLOUR = '#78909c';
export const RADIO_COLOUR = '#7b1fa2';

/** The band colour of a floor in metres (a floor only above ground counts as the ground). */
export function floorColour(floor: number | undefined): string {
  let colour = FLOOR_BANDS[0].colour;
  for (const band of FLOOR_BANDS) {
    if ((floor ?? 0) >= band.min) {
      colour = band.colour;
    }
  }
  return colour;
}

/** Whether `time` (an ISO instant) falls in one of the windows (start inclusive, end exclusive). */
export function inWindows(
  windows: [string, string][] | undefined,
  time: string | undefined,
): boolean {
  if (!time || !windows) {
    return false;
  }
  const t = Date.parse(time);
  return windows.some(([start, end]) => Date.parse(start) <= t && t < Date.parse(end));
}

/** The floor text for a label: "1700 m", "GND", or "1150 m / 300 m AGL". */
export function floorLabel(properties: AirspaceProperties): string | undefined {
  if (properties.category === 'info' || properties.category === 'inactive') {
    return undefined;
  }
  const { floor_m: floor, floor_agl_m: agl } = properties;
  if (floor === 0) {
    return 'GND';
  }
  const parts = [floor === undefined ? null : `${floor} m`, agl ? `${agl} m AGL` : null];
  return parts.filter(Boolean).join(' / ') || undefined;
}

/**
 * The features to draw at the time bar's hour (an ISO instant): DABS areas split into active at
 * that hour or only at other hours. The feature id stays the index in the day, for the popup.
 * Always returns a collection: the source keeps stale shapes if it is handed undefined.
 */
export function airspaceFrame(
  day: AirspaceDay | undefined,
  time: string | undefined,
): FeatureCollection<Polygon | MultiPolygon, DrawnAirspaceProperties> {
  return {
    type: 'FeatureCollection',
    features: (day?.features.features ?? []).map((feature, index) => {
      const p = feature.properties;
      let cat: DrawnCategory;
      if (p.category === 'dabs_active') {
        cat = inWindows(p.dabs_windows, time) ? 'dabs_now' : 'dabs_later';
      } else {
        cat = p.category;
      }
      const label = floorLabel(p);
      return {
        type: 'Feature',
        id: index,
        geometry: feature.geometry,
        properties: { name: p.name, cat, floor: p.floor_m ?? 0, ...(label ? { label } : {}) },
      };
    }),
  };
}

/** One row of the click popup. */
export interface AirspaceRow {
  name: string;
  type: string;
  limits: string;
  colour: string;
  status: string | null;
  /** The DABS windows, and whether the time bar's hour falls in one. */
  dabs: { times: string; now: boolean } | null;
  contact: string | null;
  info: string | null;
}

/**
 * The airspaces at a clicked spot (feature ids into the day), lowest floor first, each name once
 * (MapLibre returns a polygon once per tile it spans).
 */
export function airspaceRows(
  day: AirspaceDay | undefined,
  ids: readonly number[],
  time: string | undefined,
): AirspaceRow[] {
  const features = day?.features.features ?? [];
  const seen = new Set<string>();
  return ids
    .map((id) => features[id]?.properties)
    .filter((p): p is AirspaceProperties => !!p)
    .sort((a, b) => (a.floor_m ?? 0) - (b.floor_m ?? 0))
    .filter((p) => {
      const key = `${p.name}|${p.lower}|${p.upper}`;
      if (seen.has(key)) {
        return false;
      }
      seen.add(key);
      return true;
    })
    .map((p) => ({
      name: p.name,
      type: p.type_name,
      limits: `${p.lower} – ${p.upper}`,
      colour:
        p.category === 'wildlife'
          ? WILDLIFE_COLOUR
          : p.category === 'info' || p.category === 'inactive'
            ? MUTED_COLOUR
            : floorColour(p.floor_m),
      status: p.status ?? null,
      dabs: p.dabs_times?.length
        ? { times: p.dabs_times.join(', '), now: inWindows(p.dabs_windows, time) }
        : null,
      contact: [p.callsign, p.frequency].filter(Boolean).join(' ') || null,
      info: p.info ? shorten(p.info.replace(/\s+/g, ' '), 220) : null,
    }));
}

function shorten(text: string, length: number): string {
  return text.length <= length ? text : `${text.slice(0, length).trimEnd()} …`;
}

/** One line for the legend when the airspace request fails. */
export function describeAirspaceError(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) {
      return "Airspace unavailable: can't reach the backend on 127.0.0.1:8000.";
    }
    const detail: unknown = error.error?.detail;
    return typeof detail === 'string'
      ? `Airspace unavailable: ${detail}`
      : `Airspace unavailable (HTTP ${error.status}).`;
  }
  return `Airspace unavailable: ${error instanceof Error ? error.message : 'unknown error'}`;
}

/**
 * The airspace layer: off until the pilot switches it on (the legend's button) or the agent's
 * `show_airspace_on_map` does. Loads the day of `ForecastTime.date` only while it is on.
 */
@Injectable({ providedIn: 'root' })
export class AirspaceLayer {
  private readonly time = inject(ForecastTime);
  private readonly testData = inject(TestData);

  readonly visible = signal(false);
  /** A point the agent asked to zoom to; the map consumes it. */
  readonly focus = signal<{ latitude: number; longitude: number } | null>(null);
  /** A date the agent asked for; the map selects it on the time bar if the wind has that day. */
  readonly requestedDate = signal<string | null>(null);

  readonly resource = httpResource<AirspaceDay>((): HttpResourceRequest | undefined => {
    const date = this.time.date();
    // undefined: no request while the layer is off or before the first day is known.
    return this.visible() && date
      ? { url: `${BACKEND_URL}/api/layers/airspace`, params: { date }, headers: this.testData.headers() }
      : undefined;
  });

  readonly day = computed(() =>
    this.visible() && this.resource.hasValue() ? this.resource.value() : undefined,
  );
  readonly error = computed(() =>
    this.visible() && this.resource.error() ? describeAirspaceError(this.resource.error()) : null,
  );

  constructor() {
    const watched = new WeakSet<AbstractAgent>();
    // Like LaunchSites: every agent run is watched, as CopilotKit may run a per-thread clone.
    const subscription = inject(CopilotKit).core.subscribe({
      onAgentRunStarted: ({ agent }) => {
        if (watched.has(agent)) {
          return;
        }
        watched.add(agent);
        agent.subscribe({
          onCustomEvent: ({ event }) => {
            if (event.name === AIRSPACE_EVENT) {
              this.show(event.value);
            }
          },
        });
      },
    });
    inject(DestroyRef).onDestroy(() => subscription.unsubscribe());
  }

  /** Applies a `show_airspace_on_map` event: switches the layer on, with its date and point. */
  show(value: unknown): void {
    const event = value as {
      date?: unknown;
      focus?: { latitude?: unknown; longitude?: unknown } | null;
    } | null;
    this.visible.set(true);
    if (typeof event?.date === 'string') {
      this.requestedDate.set(event.date);
    }
    const lat = event?.focus?.latitude;
    const lng = event?.focus?.longitude;
    if (typeof lat === 'number' && typeof lng === 'number' && isFinite(lat) && isFinite(lng)) {
      this.focus.set({ latitude: lat, longitude: lng });
    }
  }

  toggle(): void {
    this.visible.update((visible) => !visible);
  }
}
