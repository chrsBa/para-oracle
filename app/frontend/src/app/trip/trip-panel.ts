import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { ForecastTime } from '../forecast/forecast-time';
import { clockTime, dayLabel, swissDate } from '../forecast/swiss-time';
import { LaunchSites } from '../map/launch-sites/launch-sites';
import { WindData } from '../map/wind/wind-api';
import { GettingThere } from './getting-there/getting-there';
import { tripSummary } from './trip-summary';

/**
 * The column between chat and map: the trip's key facts as a dashboard. It reads the agent's last
 * launch-site result and the time bar's hour; a click on a launch opens its popup on the map.
 */
@Component({
  selector: 'app-trip-panel',
  imports: [GettingThere],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './trip-panel.html',
  styleUrl: './trip-panel.css',
})
export class TripPanel {
  protected readonly launchSites = inject(LaunchSites);
  private readonly time = inject(ForecastTime);
  private readonly wind = inject(WindData);

  protected readonly summary = computed(() => {
    const now = new Date();
    return tripSummary(
      this.launchSites.result(),
      this.wind.hour()?.time,
      this.time.date(),
      now,
      swissDate(now),
    );
  });

  /** Before the agent proposes launches: the day and hour the map shows. */
  protected readonly mapTime = computed(() => {
    const hour = this.wind.hour();
    const date = this.time.date() ?? this.wind.day()?.date;
    return {
      day: date ? dayLabel(date, swissDate(new Date())) : null,
      at: hour ? clockTime(hour.time) : null,
    };
  });

  /** Selects the launch on the map, showing the launches again if they were hidden. */
  protected select(index: number): void {
    this.launchSites.visible.set(true);
    this.launchSites.selected.set(this.launchSites.selected() === index ? null : index);
  }
}
