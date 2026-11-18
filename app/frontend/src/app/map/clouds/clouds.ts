import { DestroyRef, Injectable, computed, inject, signal } from '@angular/core';
import { HttpErrorResponse, httpResource, type HttpResourceRequest } from '@angular/common/http';
import type { AbstractAgent } from '@ag-ui/client';
import { CopilotKit } from '@copilotkit/angular';
import type { FeatureCollection, Point, Polygon } from 'geojson';
import { BACKEND_URL } from '../../backend-url';
import { ForecastTime } from '../../forecast/forecast-time';
import { TestData } from '../../test-data';

/** The AG-UI CUSTOM event of the agent's `show_clouds_on_map` (backend tools/clouds.py). */
export const CLOUDS_EVENT = 'clouds';

/** One 0.1° cell, as `GET /api/layers/clouds` sends it: hourly values on the day's `hours`. */
export interface CloudCellProperties {
  /** The wind layer's point index, so a wind arrow's popup can show its clouds. */
  i: number;
  /** The model cell's height, m above sea level. */
  elev: number | null;
  /** Cover in % of the sky: low (800 hPa to the ground, fog included), mid, high. */
  low: (number | null)[];
  mid: (number | null)[];
  high: (number | null)[];
  /** Base of the lowest layer covering more than half the sky, m above sea level; null: none. */
  base: (number | null)[];
}

export interface CloudDay {
  date: string;
  days: string[];
  source: string;
  runs: Record<string, string | null>;
  fetched_at: string;
  stale: boolean;
  hours: { time: string; model: string; earlier_run: boolean }[];
  cells: FeatureCollection<Polygon, CloudCellProperties>;
}

/** "cover": the three layers stacked as grey shades; "base": the cloud base in height bands. */
export type CloudMode = 'cover' | 'base';

/** One cell at one hour, as the map draws it. */
export interface CloudFrameProperties {
  low: number;
  mid: number;
  high: number;
  /** -1 where no layer covers half the sky or the hour has no value. */
  base: number;
  /** Cloud base less than GROUND_CLOUD_M above the model terrain: the slopes are in cloud. */
  ground: boolean;
  /** "1800" for the label; missing without a base. */
  label?: string;
}

/** A base this close above the model cell's height means the terrain is in cloud. */
export const GROUND_CLOUD_M = 150;

/** Cloud base bands in m above sea level, low (bad) to high. Lower bounds inclusive. */
export const BASE_BANDS: readonly { min: number; colour: string; label: string }[] = [
  { min: -Infinity, colour: '#b71c1c', label: 'Below 1,000 m' },
  { min: 1000, colour: '#e65100', label: '1,000–1,500 m' },
  { min: 1500, colour: '#f9a825', label: '1,500–2,000 m' },
  { min: 2000, colour: '#9e9d24', label: '2,000–2,500 m' },
  { min: 2500, colour: '#2e7d32', label: '2,500–3,000 m' },
  { min: 3000, colour: '#00838f', label: '3,000–4,000 m' },
  { min: 4000, colour: '#1565c0', label: '4,000 m and higher' },
];
export const GROUND_COLOUR = '#37474f';

/** Grey shades of the cover mode, darkest for the low clouds that matter most when flying. */
export const COVER_LAYERS: readonly {
  key: 'low' | 'mid' | 'high';
  colour: string;
  /** Opacity at 100 % cover. */
  opacity: number;
  label: string;
}[] = [
  { key: 'high', colour: '#90a4ae', opacity: 0.3, label: 'High (above ~7,000 m)' },
  { key: 'mid', colour: '#607d8b', opacity: 0.4, label: 'Mid (~2,000–7,000 m)' },
  { key: 'low', colour: '#263238', opacity: 0.55, label: 'Low, fog included (up to ~2,000 m)' },
];

/** The cloud day's hour that matches the wind's selected hour (an ISO time), or -1. */
export function cloudHourIndex(day: CloudDay | undefined, time: string | undefined): number {
  return day && time ? day.hours.findIndex((hour) => hour.time === time) : -1;
}

/**
 * The cells at one hour (an index into the day's hours). The feature id is the cell's index in
 * the day. Always returns a collection: the source keeps stale shapes if handed undefined.
 */
export function cloudFrame(
  day: CloudDay | undefined,
  hourIndex: number,
): FeatureCollection<Polygon, CloudFrameProperties> {
  return {
    type: 'FeatureCollection',
    features:
      hourIndex < 0
        ? []
        : (day?.cells.features ?? []).map((cell, index) => {
            const p = cell.properties;
            const base = p.base[hourIndex] ?? -1;
            return {
              type: 'Feature',
              id: index,
              geometry: cell.geometry,
              properties: {
                low: p.low[hourIndex] ?? 0,
                mid: p.mid[hourIndex] ?? 0,
                high: p.high[hourIndex] ?? 0,
                base,
                ground: base >= 0 && p.elev !== null && base - p.elev < GROUND_CLOUD_M,
                ...(base >= 0 ? { label: String(Math.round(base / 100) * 100) } : {}),
              },
            };
          }),
  };
}

/** Each cell's centre with its base label, for the label layer (labels on polygons repeat per tile). */
export function cloudLabels(
  frame: FeatureCollection<Polygon, CloudFrameProperties>,
): FeatureCollection<Point, { label: string; ground: boolean }> {
  return {
    type: 'FeatureCollection',
    features: frame.features.flatMap((cell) => {
      const label = cell.properties.label;
      if (!label) {
        return [];
      }
      const [[west, south], , [east, north]] = cell.geometry.coordinates[0];
      return [
        {
          type: 'Feature',
          geometry: { type: 'Point', coordinates: [(west + east) / 2, (south + north) / 2] },
          properties: { label, ground: cell.properties.ground },
        },
      ];
    }),
  };
}

/** The clouds at a wind arrow (its index in the base wind day) for its popup; null without a cell. */
export function cloudsAtPoint(
  day: CloudDay | undefined,
  pointIndex: number,
  hourIndex: number,
): { cover: string; base: string } | null {
  const cell =
    hourIndex < 0 ? undefined : day?.cells.features.find((c) => c.properties.i === pointIndex);
  if (!cell) {
    return null;
  }
  const p = cell.properties;
  const pct = (value: number | null) => (value === null ? '–' : `${value} %`);
  const base = p.base[hourIndex];
  return {
    cover: `low ${pct(p.low[hourIndex])}, mid ${pct(p.mid[hourIndex])}, high ${pct(p.high[hourIndex])}`,
    base:
      base === null
        ? 'No layer covers half the sky'
        : p.elev !== null && base - p.elev < GROUND_CLOUD_M
          ? `${base.toLocaleString('en-US')} m: the terrain is in cloud`
          : `${base.toLocaleString('en-US')} m above sea level`,
  };
}

/** One line for the legend when the cloud request fails. */
export function describeCloudError(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) {
      return "Clouds unavailable: can't reach the backend on 127.0.0.1:8000.";
    }
    const detail: unknown = error.error?.detail;
    return typeof detail === 'string'
      ? `Clouds unavailable: ${detail}`
      : `Clouds unavailable (HTTP ${error.status}).`;
  }
  return `Clouds unavailable: ${error instanceof Error ? error.message : 'unknown error'}`;
}

/**
 * The cloud layer: off until the pilot switches it on in its legend. Loads the day of
 * `ForecastTime.date` only while it is on; the hour follows the wind's time bar.
 */
@Injectable({ providedIn: 'root' })
export class CloudLayer {
  private readonly time = inject(ForecastTime);
  private readonly testData = inject(TestData);

  readonly visible = signal(false);
  readonly mode = signal<CloudMode>('cover');
  /** A point the agent asked to zoom to; the map consumes it. */
  readonly focus = signal<{ latitude: number; longitude: number } | null>(null);
  /** A date the agent asked for; the map selects it on the time bar if the wind has that day. */
  readonly requestedDate = signal<string | null>(null);

  readonly resource = httpResource<CloudDay>((): HttpResourceRequest | undefined => {
    const date = this.time.date();
    return this.visible() && date
      ? { url: `${BACKEND_URL}/api/layers/clouds`, params: { date }, headers: this.testData.headers() }
      : undefined;
  });

  readonly day = computed(() =>
    this.visible() && this.resource.hasValue() ? this.resource.value() : undefined,
  );
  readonly error = computed(() =>
    this.visible() && this.resource.error() ? describeCloudError(this.resource.error()) : null,
  );

  constructor() {
    const watched = new WeakSet<AbstractAgent>();
    // Like AirspaceLayer: every agent run is watched, as CopilotKit may run a per-thread clone.
    const subscription = inject(CopilotKit).core.subscribe({
      onAgentRunStarted: ({ agent }) => {
        if (watched.has(agent)) {
          return;
        }
        watched.add(agent);
        agent.subscribe({
          onCustomEvent: ({ event }) => {
            if (event.name === CLOUDS_EVENT) {
              this.show(event.value);
            }
          },
        });
      },
    });
    inject(DestroyRef).onDestroy(() => subscription.unsubscribe());
  }

  /** Applies a `show_clouds_on_map` event: switches the layer on, in its view, day and point. */
  show(value: unknown): void {
    const event = value as {
      date?: unknown;
      view?: unknown;
      focus?: { latitude?: unknown; longitude?: unknown } | null;
    } | null;
    this.visible.set(true);
    if (event?.view === 'cover' || event?.view === 'base') {
      this.mode.set(event.view);
    }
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
