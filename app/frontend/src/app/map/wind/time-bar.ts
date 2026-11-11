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
  templateUrl: './time-bar.html',
  styleUrl: './time-bar.css',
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
