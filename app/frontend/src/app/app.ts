import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  computed,
  effect,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { ChatPanel } from './chat/chat-panel';
import {
  MIN_WIDTH,
  PANES,
  PANE_LABELS,
  type PaneId,
  canCollapse,
  defaultLayout,
  dragWidth,
  fillerPane,
  parseLayout,
  shownCollapsed,
  toggleCollapsed,
} from './layout/pane-layout';
import { PaneHide } from './layout/pane-hide';
import { LaunchSites } from './map/launch-sites/launch-sites';
import { MapPanel } from './map/map-panel';
import { RouteLayer } from './map/route/route';
import { NewTrip } from './trip/new-trip';
import { TripPanel } from './trip/trip-panel';

/** Per-browser convenience only; the layout falls back to its default without it. */
const STORAGE_KEY = 'para-oracle.layout';

/** Arrow keys on a splitter move it this far (px); with Shift, four times as far. */
const KEY_STEP = 16;

@Component({
  selector: 'app-root',
  imports: [ChatPanel, TripPanel, MapPanel, PaneHide],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {
  protected readonly panes = PANES;
  protected readonly labels = PANE_LABELS;
  protected readonly minWidth = MIN_WIDTH;

  protected readonly layout = signal(parseLayout(readStored(), window.innerWidth));
  /**
   * Off once the pilot opens the trip pane themselves. Until then it stays closed while it would
   * be empty: before the agent has proposed launches or planned a route.
   */
  private readonly hideEmptyTrip = signal(true);
  private readonly tripEmpty = computed(
    () => this.hideEmptyTrip() && !this.launchSites.result() && !this.routes.route(),
  );
  /** The panes shown collapsed: the stored ones, and the trip pane while it is empty. */
  private readonly collapsed = computed(() =>
    shownCollapsed(this.layout().collapsed, this.tripEmpty()),
  );
  protected readonly filler = computed(() => fillerPane(this.collapsed()));
  /** The splitter being dragged, if any. */
  protected readonly resizing = signal<PaneId | null>(null);

  private readonly launchSites = inject(LaunchSites);
  private readonly routes = inject(RouteLayer);
  private readonly trip = inject(NewTrip);
  private readonly workspace = viewChild.required<ElementRef<HTMLElement>>('workspace');

  constructor() {
    effect(() => {
      const layout = JSON.stringify(this.layout());
      try {
        localStorage.setItem(STORAGE_KEY, layout);
      } catch {
        // Storage blocked (private window, site data off): the layout just isn't remembered.
      }
    });
  }

  protected isCollapsed(id: PaneId): boolean {
    return this.collapsed().includes(id);
  }

  protected canCollapse(id: PaneId): boolean {
    return canCollapse(this.collapsed(), id);
  }

  protected toggle(id: PaneId): void {
    if (!this.isCollapsed(id) && !this.canCollapse(id)) {
      return;
    }
    if (id === 'trip' && this.tripEmpty()) {
      // Opened by hand while still empty: the pilot wants it, so it stays.
      this.hideEmptyTrip.set(false);
      return;
    }
    this.layout.update((layout) => ({
      ...layout,
      collapsed: toggleCollapsed(layout.collapsed, id),
    }));
  }

  /** Starts over, after asking when there is a chat or a trip to lose. */
  protected newTrip(): void {
    if (
      this.trip.hasTrip() &&
      !window.confirm('Start a new trip? This clears the chat, the launches and the route.')
    ) {
      return;
    }
    this.trip.start();
    // Back to the closed trip pane of a first visit, until the agent proposes launches again.
    this.hideEmptyTrip.set(true);
  }

  /** A splitter follows each open pane that has a set width (every open one but the filler). */
  protected hasSplitter(id: PaneId): boolean {
    return !this.isCollapsed(id) && this.filler() !== id;
  }

  protected startResize(id: PaneId, event: PointerEvent): void {
    if (event.button !== 0) return;
    const filler = this.filler();
    if (!filler) return;
    event.preventDefault();
    const handle = event.currentTarget as HTMLElement;
    handle.setPointerCapture(event.pointerId);
    const startX = event.clientX;
    const startWidth = this.renderedWidth(id);
    const fillerWidth = this.renderedWidth(filler);
    this.resizing.set(id);

    const move = (e: PointerEvent) =>
      this.setWidth(id, dragWidth(id, startWidth, e.clientX - startX, filler, fillerWidth));
    const end = () => {
      handle.removeEventListener('pointermove', move);
      handle.removeEventListener('pointerup', end);
      handle.removeEventListener('pointercancel', end);
      this.resizing.set(null);
    };
    handle.addEventListener('pointermove', move);
    handle.addEventListener('pointerup', end);
    handle.addEventListener('pointercancel', end);
  }

  protected resizeByKey(id: PaneId, event: KeyboardEvent): void {
    const filler = this.filler();
    if (!filler) return;
    const width = this.renderedWidth(id);
    const step = event.shiftKey ? KEY_STEP * 4 : KEY_STEP;
    const delta =
      event.key === 'ArrowLeft'
        ? -step
        : event.key === 'ArrowRight'
          ? step
          : event.key === 'Home'
            ? -Infinity
            : event.key === 'End'
              ? Infinity
              : null;
    if (delta === null) return;
    event.preventDefault();
    this.setWidth(id, dragWidth(id, width, delta, filler, this.renderedWidth(filler)));
  }

  protected resetWidth(id: PaneId): void {
    this.setWidth(id, defaultLayout(window.innerWidth).widths[id]);
  }

  private setWidth(id: PaneId, width: number): void {
    this.layout.update((layout) => ({ ...layout, widths: { ...layout.widths, [id]: width } }));
  }

  /** The width on screen, which can be less than the set one when the window is narrow. */
  private renderedWidth(id: PaneId): number {
    const pane = this.workspace().nativeElement.querySelector(`[data-pane="${id}"]`);
    return pane?.getBoundingClientRect().width ?? this.layout().widths[id];
  }
}

function readStored(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}
