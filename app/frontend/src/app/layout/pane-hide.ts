import { ChangeDetectionStrategy, Component, input, output } from '@angular/core';

/**
 * The small icon button that collapses a pane. The app puts it in each pane's top-right corner:
 * over the chat, in the trip panel's header, and under the map's zoom buttons.
 */
@Component({
  selector: 'app-pane-hide',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <button
      type="button"
      [class.map-control]="onMap()"
      [disabled]="disabled()"
      [attr.aria-label]="'Hide ' + label()"
      [title]="disabled() ? 'At least one panel stays open' : 'Hide ' + label()"
      (click)="hide.emit()"
    >
      <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
        <path [attr.d]="onMap() ? 'M6 3.5 10.5 8 6 12.5' : 'M10 3.5 5.5 8l4.5 4.5'" />
      </svg>
    </button>
  `,
  styles: `
    :host {
      display: block;
    }

    button {
      display: grid;
      place-items: center;
      width: 1.75rem;
      height: 1.75rem;
      padding: 0;
      border: 0;
      border-radius: 0.375rem;
      color: var(--po-text-muted);
      background: transparent;
      cursor: pointer;
      opacity: 0.7;
    }

    button:hover:not(:disabled) {
      color: var(--po-text);
      background: color-mix(in srgb, var(--po-text) 7%, transparent);
      opacity: 1;
    }

    button:disabled {
      opacity: 0.3;
      cursor: default;
    }

    button:focus-visible {
      outline: 2px solid var(--po-accent);
      outline-offset: 1px;
      opacity: 1;
    }

    /* Matches MapLibre's control buttons (29 px, white, the same ring). */
    button.map-control {
      width: 29px;
      height: 29px;
      border-radius: 4px;
      color: #333;
      background: #fff;
      box-shadow: 0 0 0 2px rgb(0 0 0 / 0.1);
      opacity: 1;
    }

    button.map-control:hover:not(:disabled) {
      color: #333;
      background: #f2f2f2;
    }

    svg {
      fill: none;
      stroke: currentColor;
      stroke-width: 1.75;
      stroke-linecap: round;
      stroke-linejoin: round;
    }

    /* Phones stack the panes, so the arrow points up. */
    @media (max-width: 760px) {
      svg {
        transform: rotate(90deg);
      }
    }
  `,
})
export class PaneHide {
  readonly label = input.required<string>();
  readonly disabled = input(false);
  /** Styled as a MapLibre control, with the arrow pointing right (the map is the rightmost pane). */
  readonly onMap = input(false);
  readonly hide = output<void>();
}
