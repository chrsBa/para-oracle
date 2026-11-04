import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { shortTime } from '../../forecast/swiss-time';
import { arrowOutline } from './draw-arrow';
import { WindData, type WindDay, type WindHour } from './wind-api';
import { sameInstant, WindDetail } from './wind-detail';
import { WIND_CLASSES } from './wind-classes';

/** Narrow screens start with the legend closed, so it doesn't cover half the map. */
const WIDE_QUERY = '(min-width: 761px)';

/** The legend's SVG arrows point right (east): the map outline turned 90° clockwise. */
function legendArrow(length: number): string {
  return arrowOutline(length)
    .map(([x, y]) => `${-y},${x}`)
    .join(' ');
}

/**
 * "ICON-CH1 · run 09:00 (Swiss time)" for the selected hour. Names both runs during the blend,
 * and says "earlier run" for hours before the newest ICON-CH1 run.
 */
export function runLine(hour: WindHour, runs: WindDay['runs'], now: Date): string {
  const ch1 = runs['ICON-CH1'];
  const ch2 = runs['ICON-CH2'];
  if (hour.model === 'ICON-CH1' && ch1) {
    return hour.earlier_run
      ? `ICON-CH1 · earlier run, before ${shortTime(ch1, now)} (Swiss time)`
      : `ICON-CH1 · run ${shortTime(ch1, now)} (Swiss time)`;
  }
  if (hour.model === 'ICON-CH2' && ch2) {
    return `ICON-CH2 · run ${shortTime(ch2, now)} (Swiss time)`;
  }
  if (hour.model === 'ICON-CH1 + ICON-CH2' && ch1 && ch2) {
    return `ICON-CH1 + ICON-CH2 blend · runs ${shortTime(ch1, now)} and ${shortTime(ch2, now)} (Swiss time)`;
  }
  // The backend labels hours "ICON-CH" when it couldn't read the run times; don't guess them.
  return hour.model;
}

/**
 * "Finer arrows: ICON-CH2 run 06:00 (Swiss time)" when the zoom-in detail comes from other runs
 * than the base day, naming only the models whose runs differ, or "… run unknown" where the base
 * names a run and the detail can't; null when they agree.
 */
export function detailRunLine(
  detail: WindDay['runs'],
  base: WindDay['runs'],
  now: Date,
): string | null {
  let named = false;
  const differing = (['ICON-CH1', 'ICON-CH2'] as const).flatMap((model) => {
    const run = detail[model];
    if (sameInstant(run, base[model])) {
      return [];
    }
    if (!run) {
      return [`${model} run unknown`];
    }
    named = true;
    return [`${model} run ${shortTime(run, now)}`];
  });
  if (!differing.length) {
    return null;
  }
  return `Finer arrows: ${differing.join(', ')}${named ? ' (Swiss time)' : ''}`;
}

/** Wind legend in the map's top-left corner: classes, model run and credits. */
@Component({
  selector: 'app-wind-legend',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './wind-legend.html',
  styleUrl: './wind-legend.css',
})
export class WindLegend {
  private readonly wind = inject(WindData);
  private readonly detail = inject(WindDetail);

  protected readonly wide = typeof matchMedia === 'function' && matchMedia(WIDE_QUERY).matches;
  protected readonly classes = WIND_CLASSES.map((windClass) => ({
    ...windClass,
    points: legendArrow(windClass.length),
  }));

  protected readonly modelLine = computed(() => {
    const day = this.wind.day();
    const hour = this.wind.hour();
    return day && hour ? runLine(hour, day.runs, new Date()) : null;
  });

  /** Only while finer arrows are on the map: the detail day exists from zoom 9 on. */
  protected readonly detailLine = computed(() => {
    const detail = this.detail.day();
    const day = this.wind.day();
    return detail?.points.features.length && day
      ? detailRunLine(detail.runs, day.runs, new Date())
      : null;
  });

  protected readonly staleLine = computed(() => {
    const day = this.wind.day();
    return day?.stale
      ? `Open-Meteo didn't answer; showing data fetched ${shortTime(day.fetched_at, new Date())}.`
      : null;
  });
}
