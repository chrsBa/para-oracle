import {
  computed,
  DestroyRef,
  effect,
  inject,
  Injectable,
  linkedSignal,
  signal,
  untracked,
} from '@angular/core';
import { HttpErrorResponse, httpResource, type HttpResourceRequest } from '@angular/common/http';
import type { FeatureCollection, Point } from 'geojson';
import { BACKEND_URL } from '../../backend-url';
import { ForecastTime } from '../../forecast/forecast-time';
import { shortTime } from '../../forecast/swiss-time';
import { WindData, type WindDay, type WindPointProperties } from './wind-api';
import { TestData } from '../../test-data';

/**
 * The answer of `GET /api/layers/wind/detail`: the finer points of one box, aligned to the base
 * day of the same date. `s`, `d`, `g` hold one value per entry in `hours`; null is missing data.
 */
export interface WindDetailDay {
  date: string;
  /** The finest level asked for: 3 (0.05°) or 4 (0.025°). */
  level: number;
  /** The `fetched_at` of the base snapshot these points are aligned to. */
  base_fetched_at: string;
  /** The runs of every cached detail point; they can differ from the base day's runs. */
  runs: WindDay['runs'];
  fetched_at: string;
  /** The base day's hour times (Swiss local time with offset). */
  hours: string[];
  /** Only points that aren't in the base grid, so the two layers never stack arrows. */
  points: FeatureCollection<Point, WindPointProperties>;
}

/** The visible part of the map, as `MapPanel` reports it after every move. */
export interface MapView {
  south: number;
  west: number;
  north: number;
  east: number;
  zoom: number;
}

/** What to ask the backend for: a box on the 0.05° lattice and the finest level to fill in. */
export interface DetailBox {
  south: number;
  west: number;
  north: number;
  east: number;
  level: 3 | 4;
}

/** One line for the time bar about the finer arrows. */
export interface DetailStatus {
  state: 'loading' | 'paused' | 'error';
  message: string;
}

/** Boxes are snapped to the 0.05° lattice, counted in these units so bounds never drift. */
const UNITS_PER_DEGREE = 20;
/** The backend's grid box in 0.05° units: 45.8° to 47.8° N, 5.8° to 10.6° E. */
const LAT_RANGE = [916, 956] as const;
const LON_RANGE = [116, 212] as const;
/** From this zoom the 0.05° points show (level 3), 0.025° (level 4) one zoom further: `WIND_FILTER`. */
const DETAIL_MIN_ZOOM = 9;
/** A drag or a zoom gesture fires several moveends; ask once the map has been still this long. */
const VIEW_DEBOUNCE_MS = 300;
/** Ask again this long after a 429's `retry_at`, so the budget has surely freed up by then. */
const RETRY_MARGIN_MS = 1000;
/**
 * Waits before asking again after a 503 without Retry-After (Open-Meteo sometimes refuses
 * connections for a minute or two). Each failed try costs one call, so it gives up after these.
 */
const UNAVAILABLE_RETRY_MS = [30_000, 60_000, 120_000] as const;

function clamp(units: number, [min, max]: readonly [number, number]): number {
  return Math.max(min, Math.min(units, max));
}

/**
 * The box and level to request for a view, or null below zoom 9 or outside the grid. The visible
 * bounds are snapped outward to the 0.05° lattice (no margin: the backend charges per point) and
 * clamped to the grid box.
 */
export function detailBox(view: MapView): DetailBox | null {
  const zoom = Math.floor(view.zoom);
  if (zoom < DETAIL_MIN_ZOOM) {
    return null;
  }
  // The epsilon keeps a bound that already lies on the lattice from moving out one more step
  // (46.05 * 20 is 921.0000000000001).
  const south = clamp(Math.floor(view.south * UNITS_PER_DEGREE + 1e-6), LAT_RANGE);
  const north = clamp(Math.ceil(view.north * UNITS_PER_DEGREE - 1e-6), LAT_RANGE);
  const west = clamp(Math.floor(view.west * UNITS_PER_DEGREE + 1e-6), LON_RANGE);
  const east = clamp(Math.ceil(view.east * UNITS_PER_DEGREE - 1e-6), LON_RANGE);
  if (south >= north || west >= east) {
    return null;
  }
  return {
    south: south / UNITS_PER_DEGREE,
    west: west / UNITS_PER_DEGREE,
    north: north / UNITS_PER_DEGREE,
    east: east / UNITS_PER_DEGREE,
    level: zoom >= DETAIL_MIN_ZOOM + 1 ? 4 : 3,
  };
}

function sameBox(a: DetailBox | null, b: DetailBox | null): boolean {
  return (
    a === b ||
    (a !== null &&
      b !== null &&
      a.south === b.south &&
      a.west === b.west &&
      a.north === b.north &&
      a.east === b.east &&
      a.level === b.level)
  );
}

/** Two ISO timestamps for the same instant, however each is written. */
export function sameInstant(a: string | null, b: string | null): boolean {
  return a === b || (a !== null && b !== null && Date.parse(a) === Date.parse(b));
}

/** The detail fits the base day: same date and the same hours, hour for hour. */
export function matchesBase(
  detail: Pick<WindDetailDay, 'date' | 'hours'>,
  base: Pick<WindDay, 'date' | 'hours'>,
): boolean {
  return (
    detail.date === base.date &&
    detail.hours.length === base.hours.length &&
    detail.hours.every((time, index) => sameInstant(time, base.hours[index].time))
  );
}

/** The `retry_at` of a 429 (the daily detail budget is spent), or null for any other error. */
export function pausedUntil(error: unknown): string | null {
  if (error instanceof HttpErrorResponse && error.status === 429) {
    const retryAt: unknown = error.error?.retry_at;
    if (typeof retryAt === 'string' && !Number.isNaN(Date.parse(retryAt))) {
      return retryAt;
    }
  }
  return null;
}

/**
 * How long to wait before asking again after `error`, or null to wait for the next move: until
 * a 429's `retry_at`, and after a 503 by its Retry-After or else `UNAVAILABLE_RETRY_MS`.
 * `failures` counts the 503s in a row for the same box; after three it stops asking.
 */
export function retryDelay(error: unknown, failures: number, now: Date): number | null {
  const retryAt = pausedUntil(error);
  if (retryAt) {
    return Math.max(0, Date.parse(retryAt) - now.getTime()) + RETRY_MARGIN_MS;
  }
  if (!(error instanceof HttpErrorResponse) || error.status !== 503) {
    return null;
  }
  if (failures >= UNAVAILABLE_RETRY_MS.length) {
    return null;
  }
  const seconds = Number(error.headers.get('Retry-After'));
  return seconds > 0 ? seconds * 1000 + RETRY_MARGIN_MS : UNAVAILABLE_RETRY_MS[failures];
}

/** The time bar's line when the detail request fails. */
export function describeDetailError(error: unknown, now: Date): DetailStatus {
  const retryAt = pausedUntil(error);
  if (retryAt) {
    return {
      state: 'paused',
      message: `Finer arrows paused until ${shortTime(retryAt, now)} (free data limit).`,
    };
  }
  if (error instanceof HttpErrorResponse) {
    // Only a very large window at zoom 9 asks for more points than the backend allows.
    if (error.status === 422) {
      return { state: 'error', message: 'Zoom in further for finer arrows.' };
    }
  }
  return { state: 'error', message: 'Finer arrows unavailable right now.' };
}

/**
 * Loads the finer arrows (0.05° from zoom 9, 0.025° from zoom 10) for the visible part of the map
 * and the selected date. Root-provided: the map draws them, the legend names their runs and the
 * time bar shows their status.
 */
@Injectable({ providedIn: 'root' })
export class WindDetail {
  private readonly wind = inject(WindData);
  private readonly time = inject(ForecastTime);
  private readonly testData = inject(TestData);

  /** The map's last settled view; null until the map reports one. */
  private readonly view = signal<MapView | null>(null);
  private timer: ReturnType<typeof setTimeout> | undefined;
  private retryTimer: ReturnType<typeof setTimeout> | undefined;

  /** Compared by value, so a move that snaps to the same box doesn't ask again. */
  private readonly box = computed(
    () => {
      const view = this.view();
      return view ? detailBox(view) : null;
    },
    { equal: sameBox },
  );

  /**
   * The loaded base day while it is the selected date's: details are aligned to its hours. A newer
   * base snapshot asks again (the backend answers cached points for free), so the two stay in step.
   */
  private readonly base = computed(
    () => {
      const day = this.wind.day();
      return day && day.date === this.time.date()
        ? { date: day.date, fetchedAt: day.fetched_at }
        : null;
    },
    { equal: (a, b) => a?.date === b?.date && a?.fetchedAt === b?.fetchedAt },
  );

  /**
   * Asks when the box or the base changes, and after a 429 once more at its `retry_at`. A move
   * before then asks at once: a cached area loads for free, a missing one is refused again
   * without costing calls.
   */
  readonly resource = httpResource<WindDetailDay>((): HttpResourceRequest | undefined => {
    const box = this.box();
    const base = this.base();
    if (!box || !base) {
      return undefined;
    }
    const { south, west, north, east, level } = box;
    return {
      url: `${BACKEND_URL}/api/layers/wind/detail`,
      params: { date: base.date, south, west, north, east, level },
      headers: this.testData.headers(),
    };
  });

  private readonly loaded = computed(() => ({
    // hasValue() first: value() throws after an error.
    value: this.resource.hasValue() ? this.resource.value() : undefined,
    keep: this.resource.isLoading() || this.resource.status() === 'error',
  }));

  /**
   * The last answer. While the next box loads, or after it failed, it keeps the last one (still
   * real data of the same base day), so panning doesn't blink and an outage doesn't take away what
   * was shown; zooming out below 9 (no request) clears it.
   */
  private readonly latest = linkedSignal<
    { value: WindDetailDay | undefined; keep: boolean },
    WindDetailDay | undefined
  >({
    source: this.loaded,
    computation: (loaded, previous) => loaded.value ?? (loaded.keep ? previous?.value : undefined),
  });

  /** The detail to draw: only while it fits the loaded base day, so both layers show one hour. */
  readonly day = computed(() => {
    const detail = this.latest();
    const base = this.wind.day();
    return detail && base && matchesBase(detail, base) ? detail : undefined;
  });

  readonly status = computed((): DetailStatus | null => {
    if (this.resource.isLoading()) {
      return { state: 'loading', message: 'Loading finer arrows…' };
    }
    return this.resource.status() === 'error'
      ? describeDetailError(this.resource.error(), new Date())
      : null;
  });

  constructor() {
    inject(DestroyRef).onDestroy(() => {
      clearTimeout(this.timer);
      clearTimeout(this.retryTimer);
    });

    // 503s in a row for the current box and base; a new request starts counting afresh.
    let failures = 0;
    effect(() => {
      this.box();
      this.base();
      failures = 0;
    });

    // A pause ends at its retry_at, and a passing outage after a few tries: ask again then, so
    // neither the arrows nor the status line outlast it. Any other state (the map moved, an answer
    // came) drops the timer.
    effect(() => {
      clearTimeout(this.retryTimer);
      if (this.resource.status() !== 'error') {
        return;
      }
      const error = this.resource.error();
      const wait = retryDelay(error, failures, new Date());
      if (wait === null) {
        return;
      }
      if (!pausedUntil(error)) {
        failures += 1;
      }
      this.retryTimer = setTimeout(() => this.resource.reload(), wait);
    });

    // A detail aligned to another base snapshot means the backend has newer runs: load the base
    // again, for the selected date. Once per snapshot, so a base that keeps answering the old one
    // can't loop.
    let reloadedFor: string | null = null;
    effect(() => {
      const detail = this.latest();
      const base = this.wind.day();
      if (
        !detail ||
        !base ||
        detail.date !== base.date ||
        sameInstant(detail.base_fetched_at, base.fetched_at) ||
        detail.base_fetched_at === reloadedFor
      ) {
        return;
      }
      reloadedFor = detail.base_fetched_at;
      untracked(() => this.wind.reload());
    });
  }

  /** Called by the map after every move (and once after loading); asks once it is still. */
  setView(view: MapView): void {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.view.set(view), VIEW_DEBOUNCE_MS);
  }
}
