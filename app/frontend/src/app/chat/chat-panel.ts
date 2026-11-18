import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  inject,
  signal,
} from '@angular/core';
import {
  CopilotChat,
  CopilotKit,
  registerHumanInTheLoop,
  registerRenderToolCall,
} from '@copilotkit/angular';
import { z } from 'zod';
import { describeError } from './describe-error';
import { LOCATION_TOOL, LOCATION_TOOL_DESCRIPTION } from './location/device-location';
import { LocationPrompt } from './location/location-prompt';
import { ChatBridge } from './chat-bridge';
import { LaunchToolCard, ProposalCard, RouteCard, SearchCard } from '../widgets/chat-cards';

export const AGENT_ID = 'default';

/**
 * The chat column: CopilotKit's prebuilt chat, talking to the agent over AG-UI.
 * The prebuilt chat shows nothing when a run fails, so a banner reports errors.
 */
@Component({
  selector: 'app-chat-panel',
  imports: [CopilotChat],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './chat-panel.html',
  styleUrl: './chat-panel.css',
})
export class ChatPanel {
  protected readonly agentId = AGENT_ID;
  protected readonly error = signal<string | null>(null);
  /** Retry only when the pilot's last message is still unanswered. */
  protected readonly canRetry = signal(false);

  private readonly copilotKit = inject(CopilotKit);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  constructor() {
    // A browser-side tool: the agent asks, the pilot answers in the chat, the browser locates.
    registerHumanInTheLoop({
      name: LOCATION_TOOL,
      description: LOCATION_TOOL_DESCRIPTION,
      parameters: z.object({
        reason: z
          .string()
          .optional()
          .describe("One short sentence in the pilot's language: why the location helps."),
      }),
      component: LocationPrompt,
      agentId: AGENT_ID,
    });
    // The agent's own tools drawn as cards in the chat: the details live there, not in the text.
    const anyArgs = z.record(z.string(), z.unknown());
    for (const [name, component] of [
      ['find_launch_sites', SearchCard],
      ['show_launch_site', LaunchToolCard],
      ['plan_route_to_launch', RouteCard],
      ['propose_plan_change', ProposalCard],
      ['add_to_plan', ProposalCard],
    ] as const) {
      registerRenderToolCall({ name, args: anyArgs, component, agentId: AGENT_ID });
    }
    // Sends the plan with every run and counts the pilot's turns for the cards.
    inject(ChatBridge);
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
