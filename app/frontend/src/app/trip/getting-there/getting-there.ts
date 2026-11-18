import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  untracked,
} from '@angular/core';
import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';
import { BACKEND_URL } from '../../backend-url';
import { locateDevice } from '../../chat/location/device-location';
import { LocationPreference } from '../../chat/location/location-preference';
import { dayLabel, swissDate } from '../../forecast/swiss-time';
import type { LaunchSite } from '../../map/launch-sites/launch-sites';
import { RouteLayer, type Route } from '../../map/route/route';
import { TripSteps } from './trip-steps';
import { TRAVEL_LABELS, tripTime, UP_LABELS, type Travel, type Up } from './trip-plan';
import { TestData } from '../../test-data';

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
 * A launch's "Getting there", inside its card: the poster's access text, and the trip from the
 * pilot's start (to the bottom, up, the walk) from `GET /api/route-to-launch`, drawn on the map.
 * Plans by itself when it opens and the start is known (the last start typed here, or the
 * device's location when the pilot chose "Always use my location"), unless the latest route,
 * planned here or by the agent, already goes to this launch: then it shows that one.
 * Never changes the plan: `planned` tells the card, whose "Add to plan" does.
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
  private readonly routes = inject(RouteLayer);
  private readonly testData = inject(TestData);

  readonly site = input.required<LaunchSite>();
  /** The day of the launch's search, Swiss local `YYYY-MM-DD`. */
  readonly date = input.required<string>();
  /** The route to this launch, whenever one is shown (planned here or by the agent). */
  readonly planned = output<Route>();

  protected readonly travelOptions = Object.entries(TRAVEL_LABELS) as [Travel, string][];
  protected readonly upOptions = Object.entries(UP_LABELS) as [Up, string][];

  protected readonly start = signal(read(START_KEY) ?? '');
  /** The device's location as the start; on by default for "Always use my location". */
  protected readonly useLocation = signal(inject(LocationPreference).auto());
  protected readonly travel = signal<Travel>(
    (read(TRAVEL_KEY) as Travel | null) ?? 'public_transport',
  );
  protected readonly up = signal<Up>('auto');
  protected readonly loading = signal(false);
  protected readonly error = signal<string | null>(null);
  /** The form is folded away once a trip is shown; "Change" opens it. */
  protected readonly editing = signal(false);
  private request = 0;

  /** The latest route if it goes to this launch; another launch's route isn't shown. */
  readonly route = computed(() => {
    const route = this.routes.route();
    return route && goesTo(route, this.site()) ? route : null;
  });
  protected readonly plan = computed(() => this.route()?.trip ?? null);

  /** "Arrive by 10:00, Tue 10 Nov" or "Leaving now", for the form. */
  protected readonly when = computed(() => {
    const now = new Date();
    const time = tripTime(this.site(), this.date(), now);
    const day = dayLabel(time.date, swissDate(now));
    if (time.arriveBy) {
      return `Arrive by ${time.time} (first fitting hour), ${day}`;
    }
    return time.time ? `Leave at ${time.time}, ${day}` : 'Leaving now';
  });

  constructor() {
    // Opened for a launch: plan at once if the start is known and no route goes there yet.
    effect(() => {
      this.site();
      untracked(() => {
        this.error.set(null);
        if (!this.route() && (this.useLocation() || this.start().trim())) {
          void this.planTrip();
        }
      });
    });
    effect(() => {
      const route = this.route();
      if (route) {
        untracked(() => this.planned.emit(route));
      }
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
    const request = ++this.request;
    this.error.set(null);
    const time = tripTime(site, this.date(), new Date());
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
        this.editing.set(true);
        return;
      }
      params['from_latitude'] = String(location.latitude);
      params['from_longitude'] = String(location.longitude);
      params['from_place'] = 'Your location';
    } else {
      const start = this.start().trim();
      if (!start) {
        this.error.set('Enter where you start, or use your location.');
        this.editing.set(true);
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
          headers: this.testData.headers(),
        }),
      );
      if (request === this.request) {
        // The route carries the steps (`trip`), so the plan follows it.
        if (this.routes.showRoute(answer.route)) {
          this.editing.set(false);
        }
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

/** Whether the route ends at the launch (the backend rounds coordinates to 5 decimals). */
export function goesTo(route: Route, site: { latitude: number; longitude: number }): boolean {
  return (
    Math.abs(site.latitude - route.to.latitude) < 1e-4 &&
    Math.abs(site.longitude - route.to.longitude) < 1e-4
  );
}
