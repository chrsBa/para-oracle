import { computed, inject, signal, type WritableSignal } from '@angular/core';
import { TestBed, type ComponentFixture } from '@angular/core/testing';
import { HttpErrorResponse } from '@angular/common/http';
import { ForecastTime } from '../../forecast/forecast-time';
import { TimeBar } from './time-bar';
import { WindData, type WindDay, type WindHour } from './wind-api';
import { WindDetail, type DetailStatus } from './wind-detail';

function hours(count: number): WindHour[] {
  return Array.from({ length: count }, (_, i) => ({
    time: `2026-11-02T${String(6 + i).padStart(2, '0')}:00:00+01:00`,
    model: 'ICON-CH1',
    earlier_run: false,
  }));
}

/** Just what the time bar reads from WindData, with the resource's state as plain signals. */
function windStub(hourCount: number) {
  const time = inject(ForecastTime);
  const status = signal<'loading' | 'reloading' | 'resolved' | 'error'>('resolved');
  const error = signal<unknown>(undefined);
  const day = signal<Pick<WindDay, 'date' | 'days' | 'hours'> | undefined>({
    date: '2026-11-02',
    days: ['2026-11-02', '2026-11-03'],
    hours: hours(hourCount),
  });
  return {
    status,
    error,
    day,
    reload: vi.fn(() => status.set('reloading')),
    days: computed(() => day()?.days ?? []),
    hour: computed(() => day()?.hours[time.hourIndex()]),
    resource: {
      status,
      error,
      isLoading: computed(() => status() === 'loading' || status() === 'reloading'),
    },
  };
}

describe('TimeBar', () => {
  let fixture: ComponentFixture<TimeBar>;
  let time: ForecastTime;
  let wind: ReturnType<typeof windStub>;
  let reducedMotion: boolean;
  let hourCount: number;
  let detailStatus: WritableSignal<DetailStatus | null>;

  function render(count = 15): void {
    hourCount = count;
    fixture = TestBed.createComponent(TimeBar);
    fixture.detectChanges();
  }

  function el<T extends Element>(selector: string): T {
    return fixture.nativeElement.querySelector(selector) as T;
  }

  function clickPlay(): void {
    el<HTMLButtonElement>('.play').click();
    fixture.detectChanges();
  }

  beforeEach(() => {
    vi.useFakeTimers();
    reducedMotion = false;
    vi.stubGlobal(
      'matchMedia',
      vi.fn((query: string) => ({
        matches: reducedMotion && query.includes('reduce'),
        media: query,
      })),
    );
    TestBed.configureTestingModule({
      providers: [
        { provide: WindData, useFactory: () => (wind = windStub(hourCount)) },
        { provide: WindDetail, useFactory: () => ({ status: (detailStatus = signal(null)) }) },
      ],
    });
    time = TestBed.inject(ForecastTime);
    time.date.set('2026-11-02');
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it('steps one hour every 800 ms and stops at the last hour', () => {
    render(4);
    clickPlay();
    expect(el('.play').getAttribute('aria-pressed')).toBe('true');

    vi.advanceTimersByTime(799);
    expect(time.hourIndex()).toBe(0);
    vi.advanceTimersByTime(1);
    expect(time.hourIndex()).toBe(1);
    vi.advanceTimersByTime(1600);
    expect(time.hourIndex()).toBe(3);

    fixture.detectChanges();
    expect(el('.play').getAttribute('aria-pressed')).toBe('false');
    expect(vi.getTimerCount()).toBe(0);
  });

  it('steps every 1500 ms under prefers-reduced-motion', () => {
    reducedMotion = true;
    render();
    clickPlay();
    vi.advanceTimersByTime(800);
    expect(time.hourIndex()).toBe(0);
    vi.advanceTimersByTime(700);
    expect(time.hourIndex()).toBe(1);
  });

  it('starts from the first hour when pressed at the end', () => {
    render(4);
    time.hourIndex.set(3);
    clickPlay();
    expect(time.hourIndex()).toBe(0);
    vi.advanceTimersByTime(800);
    expect(time.hourIndex()).toBe(1);
  });

  it('pauses on slider input', () => {
    render();
    clickPlay();
    vi.advanceTimersByTime(800);

    const slider = el<HTMLInputElement>('input[type=range]');
    slider.value = '9';
    slider.dispatchEvent(new Event('input'));
    fixture.detectChanges();

    expect(time.hourIndex()).toBe(9);
    expect(vi.getTimerCount()).toBe(0);
    vi.advanceTimersByTime(5000);
    expect(time.hourIndex()).toBe(9);
    expect(el('.play').getAttribute('aria-pressed')).toBe('false');
  });

  it('pauses when another day is picked', () => {
    render();
    clickPlay();
    const tomorrow = fixture.nativeElement.querySelectorAll(
      'input[type=radio]',
    )[1] as HTMLInputElement;
    tomorrow.click();
    fixture.detectChanges();

    expect(time.date()).toBe('2026-11-03');
    expect(vi.getTimerCount()).toBe(0);
  });

  it('clears the timer when destroyed', () => {
    render();
    clickPlay();
    const before = time.hourIndex();
    fixture.destroy();
    // Angular's own scheduler may leave timers; the play interval must not step any more.
    vi.advanceTimersByTime(5 * 800);
    expect(time.hourIndex()).toBe(before);
  });

  it('keeps the slider while the next day loads and says so in the status line', () => {
    render();
    wind.status.set('loading');
    fixture.detectChanges();

    expect(el('input[type=range]')).not.toBeNull();
    const status = el('[role=status]');
    expect(status.getAttribute('aria-live')).toBe('polite');
    expect(status.textContent?.trim()).toBe('Loading wind…');
  });

  it('keeps the focused Retry button while retrying', () => {
    render();
    wind.day.set(undefined);
    wind.error.set(
      new HttpErrorResponse({ status: 503, error: { detail: 'Open-Meteo is down.' } }),
    );
    wind.status.set('error');
    fixture.detectChanges();
    const status = el('[role=status]');
    expect(status.textContent?.trim()).toBe('Wind data unavailable: Open-Meteo is down.');

    const retry = el<HTMLButtonElement>('.retry');
    retry.focus();
    retry.click();
    fixture.detectChanges();

    expect(wind.reload).toHaveBeenCalledTimes(1);
    expect(el('.retry')).toBe(retry);
    expect(document.activeElement).toBe(retry);
    expect(retry.getAttribute('aria-disabled')).toBe('true');
    // The same live region now says it is loading.
    expect(el('[role=status]')).toBe(status);
    expect(status.textContent?.trim()).toBe('Loading wind…');

    retry.click(); // ignored while loading
    expect(wind.reload).toHaveBeenCalledTimes(1);

    wind.status.set('error');
    fixture.detectChanges();
    expect(el('.retry')).toBe(retry);
    expect(retry.getAttribute('aria-disabled')).toBe('false');
  });

  it('shows the finer arrows status in the same live region, without Retry', () => {
    render();
    const status = el('[role=status]');
    expect(status.textContent?.trim()).toBe('');

    detailStatus.set({ state: 'loading', message: 'Loading finer arrows…' });
    fixture.detectChanges();
    expect(status.textContent?.trim()).toBe('Loading finer arrows…');

    detailStatus.set({
      state: 'paused',
      message: 'Finer arrows paused until 14:05 (free data limit).',
    });
    fixture.detectChanges();
    expect(el('[role=status]')).toBe(status);
    expect(status.textContent?.trim()).toBe('Finer arrows paused until 14:05 (free data limit).');

    detailStatus.set({ state: 'error', message: 'Finer arrows unavailable right now.' });
    fixture.detectChanges();
    expect(status.textContent?.trim()).toBe('Finer arrows unavailable right now.');
    expect(status.classList).not.toContain('error');
    expect(el('.retry')).toBeNull();
  });

  it('keeps a one-line row for the status on phones, empty or not, so the map never resizes', () => {
    render();
    // jsdom does no layout: read the phone rule from the component's own stylesheet.
    const phoneRules = [...document.styleSheets]
      .flatMap((sheet) => [...sheet.cssRules])
      .filter((rule): rule is CSSMediaRule => rule instanceof CSSMediaRule)
      .filter((rule) => rule.media.mediaText.includes('760px'))
      .flatMap((rule) => [...rule.cssRules] as CSSStyleRule[]);
    const status = phoneRules.find((rule) => /\.status\b/.test(rule.selectorText));
    expect(status?.style.getPropertyValue('flex')).toMatch(/^1 0 100%/);
    expect(status?.style.getPropertyValue('min-height')).toBe(
      status?.style.getPropertyValue('line-height'),
    );
    expect(status?.style.getPropertyValue('min-height')).not.toBe('');
  });

  it('puts the base wind messages first', () => {
    render();
    detailStatus.set({ state: 'error', message: 'Finer arrows unavailable right now.' });
    wind.status.set('loading');
    fixture.detectChanges();
    expect(el('[role=status]').textContent?.trim()).toBe('Loading wind…');

    wind.day.set(undefined);
    wind.error.set(
      new HttpErrorResponse({ status: 503, error: { detail: 'Open-Meteo is down.' } }),
    );
    wind.status.set('error');
    fixture.detectChanges();
    expect(el('[role=status]').textContent?.trim()).toBe(
      'Wind data unavailable: Open-Meteo is down.',
    );
  });

  it('shows no Retry button when a day switch is merely loading', () => {
    render();
    wind.status.set('loading');
    fixture.detectChanges();
    expect(el('.retry')).toBeNull();
  });
});
