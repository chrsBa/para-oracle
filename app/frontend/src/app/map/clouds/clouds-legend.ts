import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ForecastTime } from '../../forecast/forecast-time';
import { clockTime, dayLabel, shortTime, swissDate } from '../../forecast/swiss-time';
import { WindData } from '../wind/wind-api';
import {
  BASE_BANDS,
  CloudLayer,
  type CloudMode,
  COVER_LAYERS,
  GROUND_CLOUD_M,
  GROUND_COLOUR,
} from './clouds';

/**
 * The cloud layer's button, and its legend while it is on: a switch between cover and cloud
 * base, the colours of the chosen view, and what the values mean.
 */
@Component({
  selector: 'app-clouds-legend',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './clouds-legend.html',
  styleUrls: ['../airspace/airspace-legend.css', './clouds-legend.css'],
})
export class CloudsLegend {
  protected readonly clouds = inject(CloudLayer);
  /** Survives switching the layer off and on, so a collapsed legend stays collapsed. */
  protected readonly open = signal(false);
  private readonly time = inject(ForecastTime);
  private readonly wind = inject(WindData);

  protected readonly cover = [...COVER_LAYERS].reverse(); // low first
  protected readonly bands = BASE_BANDS;
  protected readonly ground = { colour: GROUND_COLOUR, metres: GROUND_CLOUD_M };
  protected readonly modes: { id: CloudMode; label: string }[] = [
    { id: 'cover', label: 'Cover' },
    { id: 'base', label: 'Cloud base' },
  ];

  protected readonly summary = computed(() => {
    const date = this.time.date();
    const hour = this.wind.hour()?.time;
    const day = this.clouds.day();
    return {
      day: date ? dayLabel(date, swissDate(new Date())) : null,
      at: hour ? clockTime(hour) : null,
      loading: this.clouds.resource.isLoading(),
      stale: day?.stale ? shortTime(day.fetched_at, new Date()) : null,
    };
  });
}
