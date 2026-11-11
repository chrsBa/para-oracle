import { Injectable, signal } from '@angular/core';

/**
 * The app's one selected forecast date and hour. Every time-dependent layer reads it, and the
 * chat's trip date will write here later, so no other component keeps its own date.
 */
@Injectable({ providedIn: 'root' })
export class ForecastTime {
  /** Swiss local date `YYYY-MM-DD`; null lets the backend pick its first available day. */
  readonly date = signal<string | null>(null);
  /** Index into the selected day's list of forecast hours. */
  readonly hourIndex = signal(0);
  /**
   * An ISO time to jump to once its day is loaded (e.g. the start of a result's flyable window);
   * `WindApi` selects its hour and clears it.
   */
  readonly requestedTime = signal<string | null>(null);
}
