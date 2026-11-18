import {
  computed,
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
import { swissDate, swissHour } from '../../forecast/swiss-time';
import { TestData } from '../../test-data';

/** One forecast hour of a day. `time` is Swiss local time with its offset. */
export interface WindHour {
  time: string;
  /** "ICON-CH1", "ICON-CH1 + ICON-CH2" (the blend), "ICON-CH2", or "ICON-CH" when the run is unknown. */
  model: string;
  /** The hour lies before the newest ICON-CH1 run, so its values come from earlier runs. */
  earlier_run: boolean;
}

/** Per grid point: `s`, `d`, `g` hold one value per entry in `WindDay.hours`; null is missing data. */
export interface WindPointProperties {
  /**
   * Grid level, the coarsest lattice the point lies on: 0 = 0.4°, 1 = 0.2°, 2 = 0.1°,
   * 3 = 0.05°, 4 = 0.025°. The base day has levels 0–2 (0.1° only in Switzerland + 10 km);
   * 3 and 4 come from the zoom-in detail (`WindDetail`).
   */
  lvl: number;
  /** Elevation of the model cell in metres. */
  elev: number | null;
  /** Speed in km/h. */
  s: (number | null)[];
  /** Direction the wind blows from, in degrees (0 = north). */
  d: (number | null)[];
  /** Gusts in km/h. */
  g: (number | null)[];
}

/** The answer of `GET /api/layers/wind?date=YYYY-MM-DD`: the country-wide base grid. */
export interface WindDay {
  date: string;
  /** Swiss local dates with data, from today onward. */
  days: string[];
  level: string;
  units: { speed: string; direction: string };
  source: string;
  runs: { 'ICON-CH1': string | null; 'ICON-CH2': string | null };
  /** When the backend fetched this snapshot; detail answers name the snapshot they match. */
  fetched_at: string;
  /** Open-Meteo didn't answer the last refresh; these are older cached data. */
  stale: boolean;
  hours: WindHour[];
  points: FeatureCollection<Point, WindPointProperties>;
}

/**
 * Loads the wind day for `ForecastTime.date` and keeps the selected hour in range.
 * Root-provided, so the map, the legend, the time bar and `WindDetail` share one request.
 */
@Injectable({ providedIn: 'root' })
export class WindData {
  private readonly time = inject(ForecastTime);
  private readonly testData = inject(TestData);

  /**
   * The day the backend chose for the first, date-less request. Selecting it afterwards must not
   * fetch the same day again, so the request leaves the date out while it is selected.
   */
  private readonly defaultDay = signal<string | null>(null);
  private readonly requestDate = computed(() => {
    const date = this.time.date();
    return date === this.defaultDay() ? null : date;
  });

  readonly resource = httpResource<WindDay>((): HttpResourceRequest => {
    const date = this.requestDate();
    return {
      url: `${BACKEND_URL}/api/layers/wind`,
      params: date ? { date } : {},
      headers: this.testData.headers(),
    };
  });

  private readonly loaded = computed(() => ({
    // hasValue() first: value() throws after an error.
    value: this.resource.hasValue() ? this.resource.value() : undefined,
    loading: this.resource.isLoading(),
  }));

  /**
   * The loaded day. While the next day loads it keeps the last one, so the arrows, the slider and
   * the popup aren't torn down on every day switch; an error clears it.
   */
  readonly day = linkedSignal<
    { value: WindDay | undefined; loading: boolean },
    WindDay | undefined
  >({
    source: this.loaded,
    computation: (loaded, previous) =>
      loaded.value ?? (loaded.loading ? previous?.value : undefined),
  }).asReadonly();

  /** The selected hour of the loaded day. */
  readonly hour = computed(() => this.day()?.hours[this.time.hourIndex()]);

  /** The available days. Kept while the next day loads, so the day picker doesn't vanish. */
  readonly days = linkedSignal<WindDay | undefined, readonly string[]>({
    source: this.day,
    computation: (day, previous) => day?.days ?? previous?.value ?? [],
  });

  /**
   * Loads the selected day again. By its date: a date-less request gets the backend's default day,
   * which moves on to tomorrow in the evening and would switch the map to it.
   */
  reload(): void {
    if (this.requestDate() === null && this.time.date() !== null) {
      // The request now names the date, and a changed request loads by itself.
      this.defaultDay.set(null);
    } else {
      this.resource.reload();
    }
  }

  constructor() {
    // Once another day is picked, ask for every day by its date: the backend's default day moves
    // on (at midnight, or in the evening), and a date-less request could then answer another day.
    effect(() => {
      if (this.time.date() !== this.defaultDay()) {
        this.defaultDay.set(null);
      }
    });

    let firstLoad = true;
    effect(() => {
      const day = this.day();
      if (!day) {
        return;
      }
      untracked(() => {
        if (this.requestDate() === null) {
          // The backend's default day is selected without asking for it again by date.
          this.defaultDay.set(day.date);
          this.time.date.set(day.date);
        }
        const requested = hourIndexOf(day, this.time.requestedTime());
        if (requested >= 0) {
          this.time.hourIndex.set(requested);
          this.time.requestedTime.set(null);
        } else {
          const now = firstLoad ? new Date() : null;
          this.time.hourIndex.set(startHourIndex(day, this.time.hourIndex(), now));
        }
        firstLoad = false;
      });
    });
    // A time requested for the day already shown; another day's time waits for its day to load.
    effect(() => {
      const time = this.time.requestedTime();
      const index = hourIndexOf(untracked(this.day), time);
      if (index >= 0) {
        this.time.hourIndex.set(index);
        this.time.requestedTime.set(null);
      }
    });
  }
}

/**
 * The hour index to show once a day has loaded: the current Swiss hour on the first load of
 * today (pass `now` only then), otherwise the previous index clamped into range.
 */
export function startHourIndex(
  day: Pick<WindDay, 'date' | 'hours'>,
  previous: number,
  now: Date | null,
): number {
  if (now && day.date === swissDate(now) && day.hours.length) {
    const current = swissHour(now);
    const index = day.hours.findIndex((hour) => swissHour(new Date(hour.time)) === current);
    if (index >= 0) {
      return index;
    }
    // Opened before the first or after the last listed hour (e.g. in the evening): start at the
    // nearer end, not at this morning's 06:00.
    return now.getTime() < Date.parse(day.hours[0].time) ? 0 : day.hours.length - 1;
  }
  return Math.max(0, Math.min(previous, day.hours.length - 1));
}

/** The index of the hour at `time` (ISO) in `day`, or -1. */
export function hourIndexOf(day: Pick<WindDay, 'hours'> | undefined, time: string | null): number {
  if (!day || !time) {
    return -1;
  }
  const instant = Date.parse(time);
  return day.hours.findIndex((hour) => Date.parse(hour.time) === instant);
}

/** One line for the time bar when the wind request fails. */
export function describeWindError(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    // status 0: nothing listens on the port, or the answer had no CORS headers.
    if (error.status === 0) {
      return "Wind data unavailable: can't reach the backend on 127.0.0.1:8000.";
    }
    const detail: unknown = error.error?.detail;
    if (typeof detail !== 'string') {
      return `Wind data unavailable (HTTP ${error.status}).`;
    }
    // Don't say it twice if the backend's detail already names the problem.
    return /^wind data\b/i.test(detail) ? detail : `Wind data unavailable: ${detail}`;
  }
  return `Wind data unavailable: ${error instanceof Error ? error.message : 'unknown error'}`;
}
