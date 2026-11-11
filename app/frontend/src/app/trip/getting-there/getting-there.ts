import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';
import { BACKEND_URL } from '../../backend-url';
import { locateDevice } from '../../chat/location/device-location';
import { LocationPreference } from '../../chat/location/location-preference';
import { dayLabel, swissDate } from '../../forecast/swiss-time';
import { LaunchSites } from '../../map/launch-sites/launch-sites';
import { RouteLayer, routeSiteIndex } from '../../map/route/route';
import { TripSteps } from './trip-steps';
import { TRAVEL_LABELS, tripTime, UP_LABELS, type Travel, type Up } from './trip-plan';

const START_KEY = 'para-oracle.trip.start';
const TRAVEL_KEY = 'para-oracle.trip.travel';

function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Private mode or blocked storage: remembered until the page reloads only.
  }
}

/**
 * The selected launch's "Getting there": the poster's access text, and the trip from the pilot's
 * start (to the bottom, up, the walk) from `GET /api/route-to-launch`, drawn on the map. Plans by
 * itself once a launch is selected and the start is known (the last start typed here, or the
 * device's location when the pilot chose "Always use my location"), unless the latest route,
 * planned here or by the agent, already goes there: then it shows that one.
 */
@Component({
  selector: 'app-getting-there',
  imports: [TripSteps],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './getting-there.html',
  styleUrl: './getting-there.css',
})
export class GettingThere {
  private readonly http = inject(HttpClient);
  private readonly launchSites = inject(LaunchSites);
  private readonly routes = inject(RouteLayer);

  protected readonly travelOptions = Object.entries(TRAVEL_LABELS) as [Travel, string][];
  protected readonly upOptions = Object.entries(UP_LABELS) as [Up, string][];

  protected readonly site = computed(() => {
    const result = this.launchSites.result();
    const index = this.launchSites.selected();
    return result && index !== null ? (result.sites[index] ?? null) : null;
  });
  protected readonly start = signal(read(START_KEY) ?? '');
  /** The device's location as the start; on by default for "Always use my location". */
  protected readonly useLocation = signal(inject(LocationPreference).auto());
  protected readonly travel = signal<Travel>(
    (read(TRAVEL_KEY) as Travel | null) ?? 'public_transport',
  );
  protected readonly up = signal<Up>('auto');
  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);
  private request = 0;

  /** The latest route's steps if it goes to the selected launch; another launch's plan isn't shown. */
  protected readonly plan = computed(() => {
    const route = this.routes.route();
    const index = this.launchSites.selected();
    return route?.trip &&
      index !== null &&
      routeSiteIndex(this.launchSites.result(), route) === index
      ? route.trip
      : null;
  });

  /** "Arrive by 10:00, Tue 10 Nov" or "Leaving now", for the form. */
  protected readonly when = computed(() => {
    const site = this.site();
    const result = this.launchSites.result();
    if (!site || !result) {
      return null;
    }
    const now = new Date();
    const time = tripTime(site, result.date, now);
    const day = dayLabel(time.date, swissDate(now));
    if (time.arriveBy) {
      return `Arrive by ${time.time} (first fitting hour), ${day}`;
    }
    return time.time ? `Leave at ${time.time}, ${day}` : 'Leaving now';
  });

  constructor() {
    // A newly selected launch: plan at once if the start is known and no route goes there yet.
    effect(() => {
      const site = this.site();
      untracked(() => {
        this.error.set(null);
        if (site && !this.plan() && (this.useLocation() || this.start().trim())) {
          void this.planTrip();
        }
      });
    });
  }

  protected setStart(value: string): void {
    this.start.set(value);
  }

  protected setTravel(value: string): void {
    this.travel.set(value as Travel);
  }

  protected setUp(value: string): void {
    this.up.set(value as Up);
  }

  async planTrip(): Promise<void> {
    const site = this.site();
    const result = this.launchSites.result();
    if (!site || !result) {
      return;
    }
    const request = ++this.request;
    this.error.set(null);
    const time = tripTime(site, result.date, new Date());
    const params: Record<string, string> = {
      latitude: String(site.latitude),
      longitude: String(site.longitude),
      name: site.name,
      travel: this.travel(),
      up: this.up(),
      date: time.date,
    };
    if (time.time) {
      params['time'] = time.time;
    }
    if (time.arriveBy) {
      params['arrive_by'] = 'true';
    }
    if (this.useLocation()) {
      this.loading.set(true);
      const location = await locateDevice();
      if (request !== this.request) {
        return;
      }
      if (!location.shared) {
        this.loading.set(false);
        this.error.set(
          `${location.note.replace(' Ask where the pilot starts instead.', '')} Enter where you start.`,
        );
        this.useLocation.set(false);
        return;
      }
      params['from_latitude'] = String(location.latitude);
      params['from_longitude'] = String(location.longitude);
      params['from_place'] = 'Your location';
    } else {
      const start = this.start().trim();
      if (!start) {
        this.error.set('Enter where you start, or use your location.');
        return;
      }
      params['from_place'] = start;
      write(START_KEY, start);
    }
    write(TRAVEL_KEY, this.travel());
    this.loading.set(true);
    try {
      const answer = await firstValueFrom(
        this.http.get<{ route: unknown }>(`${BACKEND_URL}/api/route-to-launch`, {
          params,
        }),
      );
      if (request === this.request) {
        // The route carries the steps (`trip`), so the plan follows it.
        this.routes.showRoute(answer.route);
      }
    } catch (error) {
      if (request === this.request) {
        const detail = error instanceof HttpErrorResponse ? error.error?.detail : null;
        this.error.set(
          typeof detail === 'string' ? detail : "Couldn't plan the trip. Is the backend running?",
        );
      }
    } finally {
      if (request === this.request) {
        this.loading.set(false);
      }
    }
  }
}
