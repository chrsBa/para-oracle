import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  computed,
  inject,
  signal,
} from '@angular/core';
import { CopilotKit } from '@copilotkit/angular';
import { AGENT_ID } from '../chat/chat-panel';
import { dayLabel, swissDate } from '../forecast/swiss-time';
import { landingLines } from '../map/launch-sites/launch-sites';
import { RouteLayer } from '../map/route/route';
import { GettingThere, goesTo } from '../trip/getting-there/getting-there';
import { TripSteps } from '../trip/getting-there/trip-steps';
import { LaunchCard } from '../widgets/launch-card';
import { MAX_CHECK_CHARS, PlanStore } from './plan-store';

/** What "Check my plan" asks the agent, in the chat, as if the pilot typed it. */
export const RECHECK_MESSAGE =
  'Check my plan again with the latest forecast: does it still fit, and what should I watch out for?';

/**
 * The plan window over the map: the pilot's decisions only (day, launch, landing, way there,
 * checklist). The map behind it is shaded; the chat beside it stays usable. Everything here is
 * changed by the pilot's clicks; the agent only reads it.
 */
@Component({
  selector: 'app-plan-overlay',
  imports: [LaunchCard, GettingThere, TripSteps],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './plan-overlay.html',
  styleUrl: './plan-overlay.css',
  host: {
    '(keydown.escape)': 'close()',
  },
})
export class PlanOverlay {
  protected readonly store = inject(PlanStore);
  private readonly routes = inject(RouteLayer);
  private readonly copilotKit = inject(CopilotKit);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  protected readonly maxCheck = MAX_CHECK_CHARS;
  protected readonly plan = this.store.plan;
  protected readonly today = swissDate(new Date());
  protected readonly day = computed(() => {
    const day = this.plan().day;
    return day ? dayLabel(day, this.today) : null;
  });
  protected readonly addedAt = computed(() => {
    const at = this.plan().launch?.addedAt;
    return at
      ? new Date(at).toLocaleString('en-GB', {
          timeZone: 'Europe/Zurich',
          weekday: 'short',
          hour: '2-digit',
          minute: '2-digit',
        })
      : null;
  });
  /** The launch's landings the pilot can pick (those with coordinates). */
  protected readonly landingChoices = computed(() => {
    const site = this.plan().launch?.site;
    return (site?.landings ?? []).filter((l) => l.latitude != null && l.longitude != null);
  });
  protected readonly landingFacts = computed(() => {
    const plan = this.plan();
    const name = plan.landing?.name;
    return landingLines(plan.launch?.site).find((line) => line.name === name)?.facts ?? null;
  });
  /** The route on the map, when it goes to the plan's launch and isn't the plan's yet. */
  protected readonly newRoute = computed(() => {
    const plan = this.plan();
    const route = this.routes.route();
    return plan.launch && route && goesTo(route, plan.launch.site) &&
      plan.route?.route.route_id !== route.route_id
      ? route
      : null;
  });
  protected readonly planningRoute = signal(false);
  protected readonly steps = signal(false);
  protected readonly changingDay = signal(false);
  protected readonly draft = signal('');
  protected readonly checksDone = computed(
    () => this.plan().checklist.filter((item) => item.done).length,
  );

  constructor() {
    // Focus the window so Esc works at once and screen readers land in it.
    queueMicrotask(() => this.host.nativeElement.querySelector<HTMLElement>('.window')?.focus());
  }

  close(): void {
    this.store.open.set(false);
  }

  protected setDay(value: string): void {
    const plan = this.plan();
    if (!value || value === plan.day) {
      this.changingDay.set(false);
      return;
    }
    if (
      plan.launch &&
      plan.launch.result.date !== value &&
      !window.confirm(
        `${plan.launch.site.name} was checked for ${plan.launch.result.date}. Changing the day removes it from the plan, with its landing and way there.`,
      )
    ) {
      return;
    }
    this.store.setDay(value);
    this.changingDay.set(false);
  }

  protected removeLaunch(): void {
    const name = this.plan().launch?.site.name;
    if (window.confirm(`Remove ${name} from the plan, with its landing and way there?`)) {
      this.store.removeLaunch();
    }
  }

  protected addCheck(): void {
    const text = this.draft().trim();
    if (text) {
      this.store.addChecks([text], 'pilot');
      this.draft.set('');
    }
  }

  protected showRoute(): void {
    const route = this.plan().route?.route;
    if (route) {
      this.routes.showRoute(route);
      this.close();
    }
  }

  /** Asks the agent in the chat to re-check the plan, as if the pilot typed it. */
  protected recheck(): void {
    const agent = this.copilotKit.getAgent(AGENT_ID);
    if (!agent || agent.isRunning) {
      return;
    }
    agent.addMessage({ id: crypto.randomUUID(), role: 'user', content: RECHECK_MESSAGE });
    this.copilotKit.core.runAgent({ agent }).catch(() => undefined);
    this.close();
  }
}
