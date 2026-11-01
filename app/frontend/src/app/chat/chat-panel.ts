import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  inject,
  signal,
} from '@angular/core';
import { CopilotChat, CopilotKit } from '@copilotkit/angular';
import { describeError } from './describe-error';

const AGENT_ID = 'default';

/**
 * The chat column: CopilotKit's prebuilt chat, talking to the agent over AG-UI.
 * The prebuilt chat shows nothing when a run fails, so a banner reports errors.
 */
@Component({
  selector: 'app-chat-panel',
  imports: [CopilotChat],
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    @if (error(); as message) {
      <div class="error" role="alert">
        <span>{{ message }}</span>
        @if (canRetry()) {
          <button type="button" class="retry" (click)="retry()">Retry</button>
        }
        <button type="button" (click)="dismiss()" aria-label="Dismiss error">✕</button>
      </div>
    }
    <copilot-chat [agentId]="agentId" />
  `,
  styles: `
    :host {
      display: flex;
      flex-direction: column;
      height: 100%;
      min-height: 0;
    }

    copilot-chat {
      display: block;
      flex: 1;
      min-height: 0;
    }

    .error {
      display: flex;
      align-items: flex-start;
      gap: 0.75rem;
      margin: 0.75rem 0.75rem 0;
      padding: 0.625rem 0.75rem;
      border-radius: 0.5rem;
      font-size: 0.875rem;
      line-height: 1.4;
      color: var(--po-danger-text);
      background: var(--po-danger-bg);
    }

    .error span {
      flex: 1;
    }

    .error button {
      padding: 0 0.25rem;
      border: 0;
      font: inherit;
      color: inherit;
      background: none;
      cursor: pointer;
    }

    .error .retry {
      font-weight: 600;
      text-decoration: underline;
    }
  `,
})
export class ChatPanel {
  protected readonly agentId = AGENT_ID;
  protected readonly error = signal<string | null>(null);
  /** Retry only when the pilot's last message is still unanswered. */
  protected readonly canRetry = signal(false);

  private readonly copilotKit = inject(CopilotKit);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  constructor() {
    const subscription = this.copilotKit.core.subscribe({
      // A new run clears the banner; its own errors still arrive after this.
      onAgentRunStarted: () => this.error.set(null),
      onError: ({ error }) => {
        this.error.set(describeError(error));
        this.canRetry.set(this.copilotKit.getAgent(AGENT_ID)?.messages.at(-1)?.role === 'user');
      },
    });
    inject(DestroyRef).onDestroy(() => subscription.unsubscribe());
  }

  /** Runs the agent again on the unanswered message, without adding a new one. */
  protected retry(): void {
    const agent = this.copilotKit.getAgent(AGENT_ID);
    if (agent && !agent.isRunning) {
      // A failed retry reaches the banner through onError.
      this.copilotKit.core.runAgent({ agent }).catch(() => undefined);
    }
  }

  protected dismiss(): void {
    this.error.set(null);
    // Keep keyboard focus in the chat instead of dropping it to <body>.
    this.host.nativeElement.querySelector('textarea')?.focus();
  }
}
