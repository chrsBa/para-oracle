import {
  ChangeDetectionStrategy,
  Component,
  Injectable,
  computed,
  effect,
  inject,
  input,
  linkedSignal,
  signal,
  untracked,
} from '@angular/core';
import type { AngularToolCall, ToolRenderer } from '@copilotkit/angular';
import { ChatBridge } from '../chat/chat-bridge';
import { dayLabel, swissDate } from '../forecast/swiss-time';
import { LaunchSites } from '../map/launch-sites/launch-sites';
import { RouteLayer } from '../map/route/route';
import { fitText, PlanStore, type Plan } from '../plan/plan-store';
import { goesTo } from '../trip/getting-there/getting-there';
import { TripSteps } from '../trip/getting-there/trip-steps';
import { foehnBanner } from '../trip/foehn-banner';
import { LaunchCard } from './launch-card';

type Args = Record<string, unknown>;

/** A finished tool call's result as an object; null while it runs, or when it isn't JSON. */
export function toolResult(call: AngularToolCall<Args>): Record<string, unknown> | null {
  if (call.status !== 'complete') {
    return null;
  }
  try {
    const value = JSON.parse(call.result) as unknown;
    return value && typeof value === 'object' ? (value as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

function text(value: unknown): string | null {
  return typeof value === 'string' && value ? value : null;
}

/**
 * Whether the pilot has moved on since the card appeared: they sent another message. A card made
 * in this turn stays open; older cards fold to a line the pilot can open again.
 */
function movedOn(): () => boolean {
  const bridge = inject(ChatBridge);
  const createdAt = untracked(bridge.turns);
  return () => bridge.turns() > createdAt;
}

const CHEVRON = `
  <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
    <path [attr.d]="open() ? 'M4 10l4-4 4 4' : 'M4 6l4 4 4-4'" fill="none" stroke="currentColor" stroke-width="1.75" />
  </svg>`;

/**
 * `find_launch_sites` in the chat: one line of what fits, the föhn if any, and the best three
 * launches; a click on one shows its card on the map. The rest folds away.
 */
@Component({
  selector: 'app-search-card',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (toolCall().status !== 'complete') {
      <p class="po-small po-muted working">Checking the launches…</p>
    } @else if (error()) {
      <!-- The agent explains a failed search in its reply. -->
    } @else if (summary(); as s) {
      <article class="po-card" aria-label="Launch search">
        <header class="po-card-head">
          <p>
            <strong>{{ s.fitting.length }} of {{ s.total }} launches fit</strong>
            <span class="po-muted"> · {{ s.day }} · {{ s.hours }}</span>
          </p>
          <button type="button" class="po-icon-btn" [attr.aria-expanded]="open()" [attr.aria-label]="open() ? 'Fold' : 'Unfold'" (click)="open.set(!open())">
            ${CHEVRON}
          </button>
        </header>
        @if (s.foehn; as foehn) {
          <p class="po-alert" [class]="foehn.level === 'likely' ? 'danger' : 'caution'">⚠ {{ foehn.title }}</p>
        }
        @if (open()) {
          <ul class="rows">
            @for (site of shownSites(); track site.site_id) {
              <li>
                <button type="button" class="row" (click)="focus(site.site_id)" title="Show on the map">
                  <span class="name">{{ site.name }}</span>
                  <span class="po-muted po-small">{{ site.fit }}</span>
                  @if (site.warn) {
                    <span class="warn" title="Has a warning: see its card">⚠</span>
                  }
                </button>
              </li>
            } @empty {
              <li class="po-small po-muted">Nothing fits within these limits.</li>
            }
          </ul>
          @if (s.fitting.length > 3) {
            <button type="button" class="po-link" (click)="all.set(!all())">
              {{ all() ? 'Show fewer' : 'Show all ' + s.fitting.length }}
            </button>
          }
          <p class="po-small po-muted">On the map: green fits, grey doesn't. Click a launch for its card.</p>
        }
      </article>
    } @else {
      <p class="po-small po-muted">Launch search done; it's on the map.</p>
    }
  `,
  styles: `
    .rows {
      display: flex;
      flex-direction: column;
      gap: 0.125rem;
    }
    .row {
      display: flex;
      align-items: baseline;
      gap: 0.5rem;
      width: 100%;
      padding: 0.25rem 0.375rem;
      border: 0;
      border-radius: 0.375rem;
      font: inherit;
      text-align: left;
      color: inherit;
      background: var(--po-canvas);
      cursor: pointer;
    }
    .row:hover {
      background: color-mix(in srgb, var(--po-accent) 8%, var(--po-surface));
    }
    .name {
      font-weight: 600;
    }
    .warn {
      margin-left: auto;
      color: #b45309;
    }
    .working {
      margin: 0.25rem 0;
    }
  `,
})
export class SearchCard implements ToolRenderer<Args> {
  readonly toolCall = input.required<AngularToolCall<Args>>();
  private readonly launchSites = inject(LaunchSites);
  private readonly stale = movedOn();
  protected readonly open = linkedSignal(() => !this.stale());
  protected readonly all = signal(false);

  private readonly answer = computed(() => toolResult(this.toolCall()));
  protected readonly error = computed(() => text(this.answer()?.['error']));
  protected readonly summary = computed(() => {
    const result = this.launchSites.byId(text(this.answer()?.['result_id']));
    if (!result) {
      return null;
    }
    const fitting = result.sites
      .filter((site) => site.status === 'fits')
      .map((site) => ({
        site_id: site.site_id,
        name: site.name,
        fit: fitText(site).replace(/^fits /, ''),
        warn:
          !!site.foehn_warning ||
          !!site.lee_warning ||
          !!site.local_forecast?.thunderstorm_risk_hours?.length ||
          !!site.airspace?.warnings.some((w) => w.level === 'danger'),
      }));
    return {
      total: result.sites.length,
      fitting,
      day: dayLabel(result.date, swissDate(new Date())),
      hours: result.hours_local.split(',')[0].replace(' Europe/Zurich', ''),
      foehn: foehnBanner(result),
    };
  });
  protected readonly shownSites = computed(() => {
    const fitting = this.summary()?.fitting ?? [];
    return this.all() ? fitting : fitting.slice(0, 3);
  });

  protected focus(siteId: string): void {
    this.launchSites.focus(text(this.answer()?.['result_id']), siteId);
  }
}

/** `show_launch_site` in the chat: the launch's card, folded once the pilot moves on. */
@Component({
  selector: 'app-launch-tool-card',
  imports: [LaunchCard],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (found(); as launch) {
      <app-launch-card [result]="launch.result" [site]="launch.site" mode="chat" [folded]="stale()" />
    } @else if (toolCall().status !== 'complete') {
      <p class="po-small po-muted">Opening the launch…</p>
    }
  `,
})
export class LaunchToolCard implements ToolRenderer<Args> {
  readonly toolCall = input.required<AngularToolCall<Args>>();
  private readonly launchSites = inject(LaunchSites);
  protected readonly stale = movedOn();
  protected readonly found = computed(() => {
    const call = this.toolCall();
    if (call.status !== 'complete' || toolResult(call)?.['error']) {
      return null;
    }
    const resultId = text(call.args['result_id'])?.trim();
    const result = this.launchSites.byId(resultId);
    const site = this.launchSites.site(resultId, text(call.args['site_id']));
    return result && site ? { result, site } : null;
  });
}

/**
 * `plan_route_to_launch` in the chat: the summary, the steps behind a click, and "Add to plan"
 * when it goes to the plan's launch.
 */
@Component({
  selector: 'app-route-card',
  imports: [TripSteps],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (route(); as r) {
      <article class="po-card" aria-label="Getting there">
        <header class="po-card-head">
          <p>
            <strong>{{ r.summary || 'Route planned' }}</strong>
            <span class="po-muted"> · {{ r.from.name }} → {{ r.to.name }}</span>
          </p>
          <button type="button" class="po-icon-btn" [attr.aria-expanded]="open()" [attr.aria-label]="open() ? 'Fold' : 'Unfold'" (click)="open.set(!open())">
            ${CHEVRON}
          </button>
        </header>
        @if (open()) {
          @if (r.trip; as trip) {
            @if (steps()) {
              <app-trip-steps [trip]="trip" />
            }
          }
          <div class="po-actions">
            @if (inPlan()) {
              <span class="po-done">✓ In your plan</span>
            } @else if (toPlanLaunch()) {
              <button type="button" class="po-btn primary" (click)="add()">
                {{ hasRoute() ? 'Replace way there in plan' : 'Add to plan' }}
              </button>
            }
            @if (r.trip) {
              <button type="button" class="po-btn" [attr.aria-expanded]="steps()" (click)="steps.set(!steps())">Steps</button>
            }
            <button type="button" class="po-btn" (click)="showOnMap()">Show on map</button>
          </div>
          @if (!inPlan() && !toPlanLaunch()) {
            <p class="po-small po-muted">Add {{ r.to.name }} to your plan to keep this way there.</p>
          }
        }
      </article>
    } @else if (toolCall().status !== 'complete') {
      <p class="po-small po-muted">Planning the way there…</p>
    }
  `,
})
export class RouteCard implements ToolRenderer<Args> {
  readonly toolCall = input.required<AngularToolCall<Args>>();
  private readonly routes = inject(RouteLayer);
  private readonly planStore = inject(PlanStore);
  private readonly stale = movedOn();
  protected readonly open = linkedSignal(() => !this.stale());
  protected readonly steps = signal(false);
  protected readonly route = computed(() =>
    this.routes.byId(text(toolResult(this.toolCall())?.['route_id'])),
  );
  protected readonly inPlan = computed(
    () => this.planStore.plan().route?.route.route_id === this.route()?.route_id,
  );
  protected readonly hasRoute = computed(() => !!this.planStore.plan().route);
  protected readonly toPlanLaunch = computed(() => {
    const launch = this.planStore.plan().launch;
    const route = this.route();
    return !!launch && !!route && goesTo(route, launch.site);
  });

  protected add(): void {
    const route = this.route();
    if (route) {
      this.planStore.setRoute(route);
    }
  }

  protected showOnMap(): void {
    const route = this.route();
    if (route) {
      this.routes.showRoute(route);
    }
  }
}

/** A change the agent applied for the pilot (`add_to_plan`): the plan before and after, for Undo. */
export interface AppliedChange {
  state: 'applied' | 'undone' | 'failed';
  before?: Plan;
  after?: Plan;
}

/**
 * Which proposal cards the pilot answered, and which `add_to_plan` changes were applied (by their
 * `change_id`), so a re-rendered card keeps its answer and a change is applied only once.
 */
@Injectable({ providedIn: 'root' })
export class ProposalAnswers {
  readonly answers = signal<ReadonlyMap<string, 'added' | 'declined'>>(new Map());
  readonly applied = signal<ReadonlyMap<string, AppliedChange>>(new Map());

  set(key: string, answer: 'added' | 'declined'): void {
    this.answers.update((map) => new Map(map).set(key, answer));
  }

  setApplied(id: string, change: AppliedChange): void {
    this.applied.update((map) => new Map(map).set(id, change));
  }
}

interface Proposal {
  change: 'launch' | 'landing' | 'route' | 'day' | 'checklist';
  result_id?: string;
  site_id?: string;
  name?: string;
  date?: string;
  route_id?: string;
  items?: string[];
  replaces?: string;
  also_removes?: string[];
}

/**
 * The plan cards in the chat:
 * - `propose_plan_change`: what the agent suggests, with "Add to plan" (or "Replace") and
 *   "Not now". Only the pilot's click changes the plan.
 * - `add_to_plan`: a change the pilot asked for in words. It is applied once, as the card
 *   appears, and the card offers Undo while the plan is still as the change left it.
 */
@Component({
  selector: 'app-proposal-card',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (card(); as c) {
      @if (changeId()) {
        @let done = applied();
        <article class="po-card proposal answered" [attr.aria-label]="c.replaces ? 'Replaced in your plan' : 'Added to your plan'">
          @if (done?.state === 'failed') {
            <p class="po-small po-muted">Couldn't add {{ c.title }}: the data behind it is out of date. Ask again.</p>
          } @else {
            <p class="po-small label" [class.po-good]="done?.state === 'applied'" [class.po-muted]="done?.state === 'undone'">
              {{ done?.state === 'undone' ? 'Undone' : c.replaces ? '✓ Replaced in your plan' : '✓ Added to your plan' }}
            </p>
            <p [class.undone]="done?.state === 'undone'"><strong>{{ c.title }}</strong>
              @if (c.detail) {
                <span class="po-muted"> · {{ c.detail }}</span>
              }
            </p>
            @if (c.items.length) {
              <ul class="items">
                @for (item of c.items; track $index) {
                  <li>☐ {{ item }}</li>
                }
              </ul>
            }
            @if (done?.state === 'undone') {
              <p class="po-small po-muted">Your plan is as it was before.</p>
            } @else {
              @if (c.replaces) {
                <p class="po-small">Instead of <strong>{{ c.replaces }}</strong>{{ c.alsoRemoves }}.</p>
              }
              <div class="po-actions">
                <button type="button" class="po-btn" (click)="openPlan()">Open plan</button>
                @if (canUndo()) {
                  <button type="button" class="po-btn" (click)="undo()">Undo</button>
                }
              </div>
            }
          }
        </article>
      } @else {
        <article class="po-card proposal" [class.answered]="answer()" aria-label="Suggested for your plan">
          <p class="po-small po-muted label">Suggested for your plan</p>
          <p><strong>{{ c.title }}</strong>
            @if (c.detail) {
              <span class="po-muted"> · {{ c.detail }}</span>
            }
          </p>
          @if (c.items.length) {
            <ul class="items">
              @for (item of c.items; track $index) {
                <li>☐ {{ item }}</li>
              }
            </ul>
          }
          @if (answer() === 'added' || c.alreadyIn) {
            <p class="po-done">✓ In your plan <button type="button" class="po-link" (click)="openPlan()">Open plan</button></p>
          } @else if (answer() === 'declined') {
            <p class="po-small po-muted">Not added.</p>
          } @else if (!c.available) {
            <p class="po-small po-muted">This suggestion is out of date: ask again.</p>
          } @else {
            @if (c.replaces) {
              <p class="po-small">Replaces <strong>{{ c.replaces }}</strong>{{ c.alsoRemoves }}.</p>
            }
            <div class="po-actions">
              <button type="button" class="po-btn primary" (click)="accept()">{{ c.replaces ? 'Replace' : 'Add to plan' }}</button>
              <button type="button" class="po-btn" (click)="decline()">Not now</button>
            </div>
          }
        </article>
      }
    }
  `,
  styles: `
    .proposal {
      border-color: color-mix(in srgb, var(--po-accent) 40%, var(--po-border));
      background: color-mix(in srgb, var(--po-accent) 4%, var(--po-surface));
    }
    .proposal.answered {
      border-color: var(--po-border);
      background: var(--po-surface);
    }
    .label {
      font-weight: 600;
      letter-spacing: 0.02em;
    }
    .items {
      font-size: 0.75rem;
    }
    .undone {
      text-decoration: line-through;
      opacity: 0.6;
    }
  `,
})
export class ProposalCard implements ToolRenderer<Args> {
  readonly toolCall = input.required<AngularToolCall<Args>>();
  private readonly launchSites = inject(LaunchSites);
  private readonly routes = inject(RouteLayer);
  private readonly planStore = inject(PlanStore);
  private readonly answers = inject(ProposalAnswers);

  private readonly result = computed(() => toolResult(this.toolCall()));
  /** Set for `add_to_plan`: the change is applied, not proposed. */
  protected readonly changeId = computed(() => text(this.result()?.['change_id']));
  private readonly proposal = computed(() => {
    const result = this.result();
    const value = (this.changeId() ? result?.['applied'] : result?.['proposal']) as Proposal | undefined;
    return value && typeof value.change === 'string' ? value : null;
  });
  private readonly key = computed(() => JSON.stringify(this.proposal()));
  protected readonly answer = computed(() => this.answers.answers().get(this.key()) ?? null);
  protected readonly applied = computed(() => {
    const id = this.changeId();
    return id ? (this.answers.applied().get(id) ?? null) : null;
  });
  /** Undo only while the plan is as the change left it; a later change would be lost. */
  protected readonly canUndo = computed(() => {
    const done = this.applied();
    return done?.state === 'applied' && !!done.before && this.planStore.plan() === done.after;
  });

  constructor() {
    // `add_to_plan`: apply the change once, when its result arrives.
    effect(() => {
      const id = this.changeId();
      const p = this.proposal();
      if (!id || !p || this.applied()) {
        return;
      }
      untracked(() => {
        const before = this.planStore.plan();
        const ok = this.apply(p);
        this.answers.setApplied(
          id,
          ok ? { state: 'applied', before, after: this.planStore.plan() } : { state: 'failed' },
        );
      });
    });
  }

  protected readonly card = computed(() => {
    const p = this.proposal();
    if (!p) {
      return null;
    }
    // While an applied change is shown, describe it against the plan before it, not after.
    const done = this.applied();
    const plan = done?.before ?? this.planStore.plan();
    const also = p.also_removes?.length
      ? ` and its ${p.also_removes.map((part) => (part === 'route' ? 'way there' : part)).join(' and ')}`
      : '';
    const base = { replaces: p.replaces ?? null, alsoRemoves: also, items: [] as string[] };
    switch (p.change) {
      case 'launch': {
        const site = this.launchSites.site(p.result_id, p.site_id);
        return {
          ...base,
          title: `Launch: ${p.name}`,
          detail: site ? `${p.date} · ${fitText(site)}` : (p.date ?? null),
          available: !!site,
          alreadyIn: plan.launch?.site.site_id === p.site_id && plan.launch?.result.date === p.date,
        };
      }
      case 'landing': {
        const site = this.launchSites.site(p.result_id, p.site_id) ?? plan.launch?.site;
        const landing = site?.landings?.find((l) => l.name === p.name);
        return {
          ...base,
          title: `Landing: ${p.name}`,
          detail: landing?.distance_km === undefined ? null : `${landing.distance_km} km from the launch`,
          available: !!landing && plan.launch?.site.site_id === p.site_id,
          alreadyIn: plan.landing?.name === p.name,
        };
      }
      case 'route': {
        const route = this.routes.byId(p.route_id);
        return {
          ...base,
          title: `Way there: ${route?.summary ?? 'the planned route'}`,
          detail: route ? `${route.from.name} → ${route.to.name}` : null,
          available: !!route,
          alreadyIn: plan.route?.route.route_id === p.route_id,
        };
      }
      case 'day':
        return {
          ...base,
          title: `Day: ${p.date ? dayLabel(p.date, swissDate(new Date())) : ''}`,
          detail:
            plan.launch && plan.launch.result.date !== p.date
              ? `${plan.launch.site.name} was checked for another day and goes`
              : null,
          available: !!p.date,
          alreadyIn: plan.day === p.date,
        };
      case 'checklist': {
        const known = new Set(plan.checklist.map((item) => item.text.toLowerCase()));
        const items = (p.items ?? []).filter((item) => typeof item === 'string');
        return {
          ...base,
          title: items.length === 1 ? 'A check before you fly' : `${items.length} checks before you fly`,
          detail: null,
          items,
          available: items.length > 0,
          alreadyIn: items.every((item) => known.has(item.toLowerCase())),
        };
      }
      default:
        return null;
    }
  });

  /** Puts the change in the plan; false when the data behind it is gone (a reloaded page, say). */
  private apply(p: Proposal): boolean {
    if (p.change === 'launch') {
      const result = this.launchSites.byId(p.result_id);
      const site = this.launchSites.site(p.result_id, p.site_id);
      if (!result || !site) {
        return false;
      }
      this.planStore.setLaunch(result, site);
    } else if (p.change === 'landing') {
      const site = this.launchSites.site(p.result_id, p.site_id) ?? this.planStore.plan().launch?.site;
      const landing = site?.landings?.find((l) => l.name === p.name);
      if (!landing || this.planStore.plan().launch?.site.site_id !== site?.site_id) {
        return false;
      }
      this.planStore.setLanding(landing);
    } else if (p.change === 'route') {
      const route = this.routes.byId(p.route_id);
      if (!route) {
        return false;
      }
      this.planStore.setRoute(route);
    } else if (p.change === 'day' && p.date) {
      this.planStore.setDay(p.date);
    } else if (p.change === 'checklist' && p.items?.length) {
      this.planStore.addChecks(p.items, 'agent');
    } else {
      return false;
    }
    return true;
  }

  protected accept(): void {
    const p = this.proposal();
    if (p && this.apply(p)) {
      this.answers.set(this.key(), 'added');
    }
  }

  protected decline(): void {
    this.answers.set(this.key(), 'declined');
  }

  protected undo(): void {
    const id = this.changeId();
    const done = this.applied();
    if (id && done?.before && this.canUndo()) {
      this.planStore.restore(done.before);
      this.answers.setApplied(id, { ...done, state: 'undone' });
    }
  }

  protected openPlan(): void {
    this.planStore.open.set(true);
  }
}
