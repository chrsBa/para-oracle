import { DestroyRef, Injectable, inject, signal } from '@angular/core';
import { CopilotKit } from '@copilotkit/angular';
import { PlanStore } from '../plan/plan-store';

/**
 * What the chat and the rest of the page share on every run:
 * - the pilot's plan goes to the agent as AG-UI state (`trip_plan`), read-only for it;
 * - `turns` counts the pilot's messages, so a card in the chat folds once the pilot moves on.
 *
 * `onAgentRunStarted` is awaited before the run's request goes out, and CopilotKit may run a
 * per-thread clone of the agent, so the state is set on the agent of each run.
 */
@Injectable({ providedIn: 'root' })
export class ChatBridge {
  /** The pilot's messages in the chat so far. */
  readonly turns = signal(0);

  private readonly plan = inject(PlanStore);

  constructor() {
    const subscription = inject(CopilotKit).core.subscribe({
      onAgentRunStarted: ({ agent }) => {
        this.turns.set(agent.messages.filter((message) => message.role === 'user').length);
        agent.setState({ ...(agent.state ?? {}), trip_plan: this.plan.forAgent() });
      },
    });
    inject(DestroyRef).onDestroy(() => subscription.unsubscribe());
  }
}
