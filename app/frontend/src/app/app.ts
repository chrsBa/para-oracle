import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  computed,
  effect,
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
  toggleCollapsed,
} from './layout/pane-layout';
import { PaneHide } from './layout/pane-hide';
import { MapPanel } from './map/map-panel';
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
  protected readonly filler = computed(() => fillerPane(this.layout().collapsed));
  /** The splitter being dragged, if any. */
  protected readonly resizing = signal<PaneId | null>(null);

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
    return this.layout().collapsed.includes(id);
  }

  protected canCollapse(id: PaneId): boolean {
    return canCollapse(this.layout().collapsed, id);
  }

  protected toggle(id: PaneId): void {
    this.layout.update((layout) => ({
      ...layout,
      collapsed: toggleCollapsed(layout.collapsed, id),
    }));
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
