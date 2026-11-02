import {
  ChangeDetectionStrategy,
  Component,
  computed,
  DestroyRef,
  effect,
  ElementRef,
  inject,
  linkedSignal,
  signal,
  viewChild,
} from '@angular/core';
import { ForecastTime } from '../../forecast/forecast-time';
import { clockTime, dayLabel, hourValueText, swissDate } from '../../forecast/swiss-time';
import { describeWindError, WindData } from './wind-api';
import { WindDetail } from './wind-detail';

const STEP_MS = 800;
const REDUCED_MOTION_STEP_MS = 1500;

/**
 * The forecast time picker under the map: day, play and hour. It writes `ForecastTime`, which
 * every time-dependent layer reads. It never plays by itself.
 */
@Component({
  selector: 'app-time-bar',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <div class="bar" role="group" aria-label="Forecast time">
      @if (days().length) {
        <fieldset class="days">
          <legend class="sr-only">Day</legend>
          @for (day of days(); track day.date) {
            <label class="day">
              <input
                type="radio"
                name="forecast-day"
                [value]="day.date"
                [checked]="day.date === time.date()"
                (change)="pickDay(day.date)"
              />
              <span>{{ day.label }}</span>
            </label>
          }
        </fieldset>
      }
      @if (hours().length) {
        <button
          type="button"
          class="play"
          aria-label="Play hours"
          [attr.aria-pressed]="playing()"
          (click)="togglePlay()"
        >
          <span aria-hidden="true">{{ playing() ? '❚❚' : '▶' }}</span>
        </button>
        <input
          #slider
          type="range"
          min="0"
          [max]="hours().length - 1"
          step="1"
          aria-label="Hour"
          [value]="time.hourIndex()"
          [attr.aria-valuetext]="valueText()"
          (input)="slide($event)"
        />
        <time [attr.datetime]="hour()?.time">{{ clock() }}</time>
      }
      <!-- Always rendered and only its text changes, so screen readers announce each state. -->
      <p class="status" [class.error]="failed()" role="status" aria-live="polite">{{ statusText() }}</p>
      @if (showRetry()) {
        <!-- Stays in place while the retry runs, so keyboard focus isn't dropped to the page. -->
        <button
          type="button"
          class="retry"
          [attr.aria-disabled]="wind.resource.isLoading()"
          (click)="retry()"
        >
          Retry
        </button>
      }
    </div>
  `,
  styles: `
    :host {
      display: block;
      background: var(--po-surface);
      border-top: 1px solid var(--po-border);
    }

    .bar {
      display: flex;
      align-items: center;
      gap: 0.75rem;
      min-height: 3.25rem;
      padding: 0.5rem 0.75rem;
      font-size: 0.875rem;
    }

    .days {
      display: flex;
      gap: 0.25rem;
      min-width: 0;
      margin: 0;
      padding: 0;
      border: 0;
      overflow-x: auto;
    }

    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      overflow: hidden;
      clip-path: inset(50%);
      white-space: nowrap;
    }

    .day {
      position: relative;
      flex: none;
    }

    .day input {
      position: absolute;
      inset: 0;
      margin: 0;
      opacity: 0;
      cursor: pointer;
    }

    .day span,
    .play {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 2rem;
      border: 1px solid var(--po-border);
      color: var(--po-text);
      background: var(--po-surface);
    }

    .day span {
      padding: 0 0.625rem;
      border-radius: 999px;
      white-space: nowrap;
    }

    .day input:checked + span,
    .play[aria-pressed='true'] {
      border-color: var(--po-accent);
      color: #fff;
      background: var(--po-accent);
    }

    .day input:focus-visible + span {
      outline: 2px solid var(--po-accent);
      outline-offset: 2px;
    }

    .play {
      flex: none;
      width: 2.25rem;
      padding: 0;
      border-radius: 50%;
      font-size: 0.75rem;
      cursor: pointer;
    }

    input[type='range'] {
      flex: 1 1 8rem;
      min-width: 6rem;
      margin: 0;
      accent-color: var(--po-accent);
    }

    time {
      min-width: 3rem;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
    }

    .status {
      margin: 0;
      color: var(--po-text-muted);
    }

    .error {
      color: var(--po-danger-text);
    }

    .retry {
      padding: 0;
      border: 0;
      font: inherit;
      font-weight: 600;
      text-decoration: underline;
      color: inherit;
      background: none;
      cursor: pointer;
    }

    .retry[aria-disabled='true'] {
      opacity: 0.6;
      cursor: progress;
    }

    @media (max-width: 760px) {
      .bar {
        flex-wrap: wrap;
        gap: 0.5rem;
      }

      .days {
        flex: 1 0 100%;
        /* The cut-off last day already shows that the row scrolls. */
        scrollbar-width: none;
      }

      .day span {
        padding: 0 0.5rem;
      }

      /*
       * Its own row, one line high even when empty. Otherwise the line would appear and go with
       * every "Loading finer arrows…", resizing the map; MapLibre's resize moveend would then ask
       * for another box, in a loop on slow connections.
       */
      .status {
        flex: 1 0 100%;
        line-height: 1.25rem;
        min-height: 1.25rem;
      }

      .day span,
      .play,
      .retry,
      input[type='range'] {
        min-height: 44px;
      }

      .play {
        width: 44px;
      }
    }
  `,
})
export class TimeBar {
  protected readonly wind = inject(WindData);
  protected readonly time = inject(ForecastTime);
  private readonly detail = inject(WindDetail);

  protected readonly playing = signal(false);
  private timer: ReturnType<typeof setInterval> | undefined;

  protected readonly days = computed(() => {
    const today = swissDate(new Date());
    return this.wind.days().map((date) => ({ date, label: dayLabel(date, today) }));
  });
  protected readonly hours = computed(() => this.wind.day()?.hours ?? []);
  protected readonly hour = this.wind.hour;
  protected readonly clock = computed(() => {
    const hour = this.hour();
    return hour ? clockTime(hour.time) : '';
  });
  protected readonly valueText = computed(() => {
    const hour = this.hour();
    return hour ? hourValueText(hour.time) : null;
  });
  protected readonly failed = computed(() => this.wind.resource.status() === 'error');
  protected readonly statusText = computed(() => {
    if (this.wind.resource.isLoading()) {
      return 'Loading wind…';
    }
    if (this.failed()) {
      return describeWindError(this.wind.resource.error());
    }
    if (!this.hours().length) {
      return 'No wind forecast available.';
    }
    // The base wind's messages come first. Finer arrows get no Retry: moving the map asks again.
    return this.detail.status()?.message ?? '';
  });

  /** Set by Retry and reset whenever loading starts or ends, so it lasts exactly one retry. */
  private readonly retrying = linkedSignal({
    source: this.wind.resource.isLoading,
    computation: () => false,
  });
  protected readonly showRetry = computed(() => this.failed() || this.retrying());

  private readonly slider = viewChild<ElementRef<HTMLInputElement>>('slider');
  /** Retry disappears once its reload succeeds; focus then moves to the slider, not the page. */
  private focusAfterRetry = false;

  constructor() {
    inject(DestroyRef).onDestroy(() => this.pause());
    effect(() => {
      const status = this.wind.resource.status();
      const slider = this.slider();
      if (status === 'error') {
        this.focusAfterRetry = false;
      } else if (this.focusAfterRetry && slider && status === 'resolved') {
        this.focusAfterRetry = false;
        slider.nativeElement.focus();
      }
    });
  }

  protected retry(): void {
    if (this.wind.resource.isLoading()) {
      return;
    }
    this.wind.reload();
    this.retrying.set(true);
    this.focusAfterRetry = true;
  }

  protected pickDay(date: string): void {
    this.pause();
    this.time.date.set(date);
  }

  protected slide(event: Event): void {
    this.pause();
    this.time.hourIndex.set((event.target as HTMLInputElement).valueAsNumber);
  }

  protected togglePlay(): void {
    if (this.playing()) {
      this.pause();
      return;
    }
    const last = this.hours().length - 1;
    if (last < 1) {
      return;
    }
    // Pressed at the end: play the day again from the start.
    if (this.time.hourIndex() >= last) {
      this.time.hourIndex.set(0);
    }
    const reduced =
      typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
    this.playing.set(true);
    this.timer = setInterval(() => this.step(), reduced ? REDUCED_MOTION_STEP_MS : STEP_MS);
  }

  private step(): void {
    const last = this.hours().length - 1;
    const next = this.time.hourIndex() + 1;
    if (next > last) {
      this.pause();
      return;
    }
    this.time.hourIndex.set(next);
    if (next === last) {
      this.pause();
    }
  }

  private pause(): void {
    clearInterval(this.timer);
    this.timer = undefined;
    this.playing.set(false);
  }
}
