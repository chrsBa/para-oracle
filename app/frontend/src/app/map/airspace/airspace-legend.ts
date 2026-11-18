import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ForecastTime } from '../../forecast/forecast-time';
import { clockTime, dayLabel, shortTime, swissDate } from '../../forecast/swiss-time';
import { WindData } from '../wind/wind-api';
import {
  AirspaceLayer,
  DABS_COLOUR,
  FLOOR_BANDS,
  MUTED_COLOUR,
  RADIO_COLOUR,
  WILDLIFE_COLOUR,
} from './airspace';

/**
 * The airspace layer's button, and its legend while it is on: the floor bands, the line styles,
 * and the day's DABS.
 */
@Component({
  selector: 'app-airspace-legend',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './airspace-legend.html',
  styleUrl: './airspace-legend.css',
})
export class AirspaceLegend {
  protected readonly airspace = inject(AirspaceLayer);
  /** Survives switching the layer off and on, so a collapsed legend stays collapsed. */
  protected readonly open = signal(false);
  private readonly time = inject(ForecastTime);
  private readonly wind = inject(WindData);

  protected readonly bands = FLOOR_BANDS;
  protected readonly colours = {
    dabs: DABS_COLOUR,
    muted: MUTED_COLOUR,
    radio: RADIO_COLOUR,
    wildlife: WILDLIFE_COLOUR,
    conditional: FLOOR_BANDS[3].colour,
  };

  protected readonly summary = computed(() => {
    const date = this.time.date();
    const day = this.airspace.day();
    const hour = this.wind.hour()?.time;
    return {
      day: date ? dayLabel(date, swissDate(new Date())) : null,
      at: hour ? clockTime(hour) : null,
      loading: this.airspace.resource.isLoading(),
      dabs: day ? dabsLine(day.dabs) : null,
      dabsError: !!day?.dabs.error,
      fetched: day?.sources['shv_airspaces']
        ? shortTime(day.sources['shv_airspaces'].fetched_utc, new Date())
        : null,
    };
  });
}

/** "DABS version 4, issued 05.11.2026 14:45 UTC: 7 activations", or why there is none. */
export function dabsLine(dabs: {
  version: number | null;
  generated_utc: string | null;
  error: string | null;
  activations: number;
}): string {
  if (dabs.error) {
    return `${dabs.error}. DABS areas are shown as "only at times".`;
  }
  const count = dabs.activations === 1 ? '1 activation' : `${dabs.activations} activations`;
  return `DABS version ${dabs.version}, issued ${dabs.generated_utc} UTC: ${count}.`;
}
