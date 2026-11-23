import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  effect,
  inject,
  signal,
  untracked,
  viewChild,
} from '@angular/core';
import { ChatPanel } from './chat/chat-panel';
import { MIN_CHAT, defaultChatWidth, dragChatWidth, parseChatWidth } from './layout/pane-layout';
import { LlmControls } from './llm/llm-controls';
import { MapPanel } from './map/map-panel';
import { PlanOverlay } from './plan/plan-overlay';
import { PlanStore } from './plan/plan-store';
import { NewTrip } from './trip/new-trip';
import { TestData } from './test-data';
import { TestDataToggle } from './test-data-toggle';

/** Per-browser convenience only; the layout falls back to its default without it. */
const STORAGE_KEY = 'para-oracle.layout';

/** Arrow keys on the splitter move it this far (px); with Shift, four times as far. */
const KEY_STEP = 16;

/**
 * The page: the chat and the map side by side, always both. The plan opens from the top bar as
 * a window over the map.
 */
@Component({
  selector: 'app-root',
  imports: [ChatPanel, LlmControls, MapPanel, PlanOverlay, TestDataToggle],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App {
  protected readonly minChat = MIN_CHAT;
  protected readonly chatWidth = signal(parseChatWidth(readStored(), window.innerWidth));
  protected readonly resizing = signal(false);
  protected readonly plan = inject(PlanStore);
  protected readonly testData = inject(TestData);
  /** Briefly on after the plan changes, so the Plan button shows where the decision went. */
  protected readonly flash = signal(false);

  private readonly trip = inject(NewTrip);
  private readonly workspace = viewChild.required<ElementRef<HTMLElement>>('workspace');

  constructor() {
    effect(() => {
      const layout = JSON.stringify({ chat: this.chatWidth() });
      try {
        localStorage.setItem(STORAGE_KEY, layout);
      } catch {
        // Storage blocked (private window, site data off): the layout just isn't remembered.
      }
    });
    let timer: ReturnType<typeof setTimeout> | undefined;
    effect(() => {
      if (!this.plan.changes() || untracked(this.plan.open)) {
        return;
      }
      clearTimeout(timer);
      this.flash.set(false);
      // Restart the animation on the next frame.
      requestAnimationFrame(() => this.flash.set(true));
      timer = setTimeout(() => this.flash.set(false), 1600);
    });
  }

  protected togglePlan(): void {
    this.plan.open.update((open) => !open);
  }

  /** Starts over, after asking when there is a chat, a map or a plan to lose. */
  protected newTrip(): void {
    if (
      this.trip.hasTrip() &&
      !window.confirm('Start a new trip? This clears the chat, the map’s launches and route, and your plan.')
    ) {
      return;
    }
    this.trip.start();
  }

  protected startResize(event: PointerEvent): void {
    if (event.button !== 0) return;
    event.preventDefault();
    const handle = event.currentTarget as HTMLElement;
    handle.setPointerCapture(event.pointerId);
    const startX = event.clientX;
    const startWidth = this.chatWidth();
    const total = this.workspace().nativeElement.clientWidth;
    this.resizing.set(true);

    const move = (e: PointerEvent) =>
      this.chatWidth.set(dragChatWidth(startWidth, e.clientX - startX, total));
    const end = () => {
      handle.removeEventListener('pointermove', move);
      handle.removeEventListener('pointerup', end);
      handle.removeEventListener('pointercancel', end);
      this.resizing.set(false);
    };
    handle.addEventListener('pointermove', move);
    handle.addEventListener('pointerup', end);
    handle.addEventListener('pointercancel', end);
  }

  protected resizeByKey(event: KeyboardEvent): void {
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
    const total = this.workspace().nativeElement.clientWidth;
    this.chatWidth.set(dragChatWidth(this.chatWidth(), delta, total));
  }

  protected resetWidth(): void {
    this.chatWidth.set(defaultChatWidth(window.innerWidth));
  }
}

function readStored(): string | null {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}
