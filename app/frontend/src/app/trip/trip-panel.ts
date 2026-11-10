import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { ForecastTime } from '../forecast/forecast-time';
import { clockTime, dayLabel, swissDate } from '../forecast/swiss-time';
import { LaunchSites } from '../map/launch-sites/launch-sites';
import { RouteLayer } from '../map/route/route';
import { WindData } from '../map/wind/wind-api';
import { GettingThere } from './getting-there/getting-there';
import { TripSteps } from './getting-there/trip-steps';
import { siteDetail, tripSummary } from './trip-summary';

/**
 * The column between chat and map: the trip's key facts as a dashboard, latest step first. It
 * reads the agent's last launch-site result, the selected launch, the latest route and the time
 * bar's hour. Before a launch is picked it lists the launches (a click opens its popup on the
 * map); once one is picked, on the map, here or by the agent planning a route to it, the panel
 * shows only that launch and the trip there ("← All launches" goes back). A route to a place that
 * isn't in the list shows on its own.
 */
@Component({
  selector: 'app-trip-panel',
  imports: [GettingThere, NgTemplateOutlet, TripSteps],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './trip-panel.html',
  styleUrl: './trip-panel.css',
})
export class TripPanel {
  protected readonly launchSites = inject(LaunchSites);
  private readonly time = inject(ForecastTime);
  private readonly wind = inject(WindData);
  protected readonly routes = inject(RouteLayer);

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

  /** The picked launch in full; null while none is picked. */
  protected readonly site = computed(() =>
    siteDetail(this.launchSites.result(), this.launchSites.selected(), this.wind.hour()?.time),
  );

  /** Before the agent proposes launches: the day and hour the map shows. */
  protected readonly mapTime = computed(() => {
    const hour = this.wind.hour();
    const date = this.time.date() ?? this.wind.day()?.date;
    return {
      day: date ? dayLabel(date, swissDate(new Date())) : null,
      at: hour ? clockTime(hour.time) : null,
    };
  });

  /** Back to the list of launches. */
  protected unselect(): void {
    this.launchSites.selected.set(null);
  }

  /** Selects the launch on the map, showing the launches again if they were hidden. */
  protected select(index: number): void {
    this.launchSites.visible.set(true);
    this.launchSites.selected.set(this.launchSites.selected() === index ? null : index);
  }
}
