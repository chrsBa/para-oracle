import { NgTemplateOutlet } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ForecastTime } from '../../forecast/forecast-time';
import { dayLabel, swissDate } from '../../forecast/swiss-time';
import { LAUNCH_COLOURS, ROSE_RADIUS, SUMMIT_TRIANGLE, wedgePoints } from './launch-site-icon';
import { LANDING_COLOUR } from './launch-site-layer';
import { WindData } from '../wind/wind-api';
import { clockTime } from '../../forecast/swiss-time';
import { launchHourIndex, LaunchSites, statusAt } from './launch-sites';

/** The launch sites' legend under the wind legend, while the agent has put some on the map. */
@Component({
  selector: 'app-launch-sites-legend',
  imports: [NgTemplateOutlet],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './launch-sites-legend.html',
  styleUrl: './launch-sites-legend.css',
})
export class LaunchSitesLegend {
  protected readonly launchSites = inject(LaunchSites);
  /** Kept here, not in the template, so collapsing survives the card's re-renders. */
  protected readonly open = signal(false);
  private readonly time = inject(ForecastTime);
  private readonly wind = inject(WindData);

  /** An example rose for the legend: a launch for south-west to west wind. */
  protected readonly rose = {
    wedge: wedgePoints([202.5, 292.5]),
    viewBox: `${-(ROSE_RADIUS + 3)} ${-(ROSE_RADIUS + 3)} ${2 * (ROSE_RADIUS + 3)} ${2 * (ROSE_RADIUS + 3)}`,
  };
  protected readonly colours = LAUNCH_COLOURS;
  protected readonly landingColour = LANDING_COLOUR;
  protected readonly summit = SUMMIT_TRIANGLE.map(([x, y]) => `${x},${y}`).join(' ');

  protected readonly summary = computed(() => {
    const result = this.launchSites.result();
    if (!result) {
      return null;
    }
    const fits = result.sites.filter((site) => site.status === 'fits').length;
    // The colours follow the time bar's hour when the result has it, like the map.
    const time = this.wind.hour()?.time;
    const index = launchHourIndex(result, time);
    const fitsNow = result.sites.filter((site) => statusAt(site, index) === 'fits').length;
    return {
      day: dayLabel(result.date, swissDate(new Date())),
      at: index >= 0 && time ? clockTime(time) : null,
      fits,
      fitsNow,
      noFitNow: result.sites.length - fitsNow,
      total: result.sites.length,
      limits: `Wind below ${result.limits.wind_kmh_below} km/h, gusts below ${result.limits.gusts_kmh_below} km/h`,
      hours: result.hours_local.split(',')[0].replace(' Europe/Zurich', ''),
      // The arrows show the time bar's hour, so only on the result's own day.
      otherDay: !!result.hours?.length && this.time.date() !== result.date,
    };
  });
}
