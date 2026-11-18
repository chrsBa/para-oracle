import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
  linkedSignal,
  output,
  signal,
} from '@angular/core';
import { WindData } from '../map/wind/wind-api';
import type { Landing, LaunchSite, LaunchSitesResult } from '../map/launch-sites/launch-sites';
import { LaunchSites } from '../map/launch-sites/launch-sites';
import { RouteLayer, type Route } from '../map/route/route';
import { isPlannedLaunch, PlanStore, type ResultMeta } from '../plan/plan-store';
import { GettingThere, goesTo } from '../trip/getting-there/getting-there';
import { LaunchPhotos } from './launch-photos';
import { launchView } from './launch-view';

/** Where the card sits: docked on the map, in the chat, or in the plan window. */
export type LaunchCardMode = 'map' | 'chat' | 'plan';

/**
 * One launch: the verdict and the warnings that matter up front, "More" for the rest, "Getting
 * there" for the trip, and "Add to plan" (or "Replace", after a confirmation). The only way a
 * launch, its landing or its route enter the plan from here is the pilot's click.
 */
@Component({
  selector: 'app-launch-card',
  imports: [GettingThere, LaunchPhotos],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './launch-card.html',
  styleUrl: './launch-card.css',
})
export class LaunchCard {
  readonly result = input.required<ResultMeta | LaunchSitesResult>();
  readonly site = input.required<LaunchSite>();
  readonly mode = input<LaunchCardMode>('chat');
  /** Folded to its header (a chat card once the pilot moves on); the pilot can unfold it. */
  readonly folded = input(false);
  readonly closed = output<void>();

  protected readonly planStore = inject(PlanStore);
  private readonly launchSites = inject(LaunchSites);
  private readonly wind = inject(WindData);
  private readonly routes = inject(RouteLayer);

  protected readonly view = computed(() =>
    launchView(this.result(), this.site(), this.wind.hour()?.time),
  );
  protected readonly isFolded = linkedSignal(() => this.folded());
  protected readonly more = signal(false);
  protected readonly travel = signal(false);
  protected readonly confirming = signal(false);
  /** The latest route on the map when it goes to this launch, for its "Add to plan". */
  protected readonly route = computed(() => {
    const route = this.routes.route();
    return route && goesTo(route, this.site()) ? route : null;
  });

  protected readonly inPlan = computed(() =>
    isPlannedLaunch(this.planStore.plan(), this.site(), this.result().date),
  );
  /** The plan's other launch, which "Replace" would remove, with what goes with it. */
  protected readonly replaces = computed(() => {
    const plan = this.planStore.plan();
    if (!plan.launch || this.inPlan()) {
      return null;
    }
    const also = [plan.landing ? 'its landing' : null, plan.route ? 'the way there' : null].filter(
      Boolean,
    );
    return { name: plan.launch.site.name, also: also.join(' and ') };
  });
  protected readonly routeInPlan = computed(() => {
    const route = this.route();
    return !!route && this.planStore.plan().route?.route.route_id === route.route_id;
  });
  protected readonly landingInPlan = computed(() =>
    this.inPlan() ? (this.planStore.plan().landing?.name ?? null) : null,
  );

  protected add(): void {
    if (this.replaces() && !this.confirming()) {
      this.confirming.set(true);
      return;
    }
    this.confirming.set(false);
    this.planStore.setLaunch(this.result(), this.site());
  }

  protected addRoute(route: Route): void {
    if (!this.inPlan()) {
      this.planStore.setLaunch(this.result(), this.site());
    }
    this.planStore.setRoute(route);
  }

  protected useLanding(name: string): void {
    const landing = (this.site().landings ?? []).find((l: Landing) => l.name === name);
    if (landing) {
      this.planStore.setLanding(landing);
    }
  }

  protected canLand(name: string): boolean {
    const landing = this.site().landings?.find((l) => l.name === name);
    return landing?.latitude != null && landing.longitude != null;
  }

  protected showOnMap(): void {
    this.launchSites.remember({ ...this.result(), sites: [this.site()] } as LaunchSitesResult);
    this.launchSites.focus(this.result().result_id, this.site().site_id);
  }

  protected openPlan(): void {
    this.planStore.open.set(true);
  }
}
