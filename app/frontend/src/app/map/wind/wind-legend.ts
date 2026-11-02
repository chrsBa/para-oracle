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
  template: `
    <!-- Stale data opens it even on phones: that notice must not hide behind a closed summary. -->
    <details [open]="wide || !!staleLine()">
      <summary>
        Wind 10 m above ground
        @if (staleLine()) {
          <span class="stale old">· old data</span>
        }
      </summary>
      <ul class="classes">
        @for (item of classes; track item.id) {
          <li>
            <svg width="38" height="14" viewBox="-19 -7 38 14" aria-hidden="true">
              <polygon [attr.points]="item.points" [attr.fill]="item.fill" />
            </svg>
            {{ item.label }}
          </li>
        }
      </ul>
      <p>Arrows point downwind. Zoom in for denser arrows, down to ~2.5 km.</p>
      @if (modelLine(); as line) {
        <p>{{ line }}</p>
      }
      @if (detailLine(); as line) {
        <p>{{ line }}</p>
      }
      @if (staleLine(); as line) {
        <p class="stale">{{ line }}</p>
      }
      <p class="fine">
        <a href="https://open-meteo.com/" target="_blank" rel="noopener">Weather data by Open-Meteo.com</a>
        · Source: MeteoSwiss
      </p>
      <p class="fine">Classes are team heuristics, not flying limits.</p>
    </details>
  `,
  styles: `
    details {
      max-width: 15rem;
      padding: 0.375rem 0.625rem;
      border-radius: 0.5rem;
      font: 0.75rem/1.35 var(--po-font);
      color: var(--po-text);
      background: color-mix(in srgb, var(--po-surface) 94%, transparent);
      box-shadow: 0 0 0 1px var(--po-border), 0 1px 4px rgb(0 0 0 / 0.08);
    }

    summary {
      font-weight: 600;
      cursor: pointer;
    }

    ul {
      margin: 0.375rem 0;
      padding: 0;
      list-style: none;
    }

    li {
      display: flex;
      align-items: center;
      gap: 0.375rem;
    }

    polygon {
      stroke: #0b2a52;
      stroke-width: 1;
      stroke-linejoin: round;
    }

    p {
      margin: 0.25rem 0 0;
    }

    .fine {
      color: var(--po-text-muted);
    }

    .stale {
      color: var(--po-danger-text);
    }

    /* Only needed while closed; open, the full stale line says it. */
    details[open] .old {
      display: none;
    }

    a {
      color: var(--po-accent);
    }
  `,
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
