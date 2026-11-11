import { Injectable, inject } from '@angular/core';
import { CopilotChatConfiguration, CopilotKit } from '@copilotkit/angular';
import { AGENT_ID } from '../chat/chat-panel';
import { LaunchSites } from '../map/launch-sites/launch-sites';
import { RouteLayer } from '../map/route/route';

/**
 * "New trip": starts over with an empty chat on a fresh thread and drops the launches, the
 * route and the trails from the trip panel and the map. The map's day, hour and layers stay.
 */
@Injectable({ providedIn: 'root' })
export class NewTrip {
  private readonly copilotKit = inject(CopilotKit);
  private readonly chat = inject(CopilotChatConfiguration);
  private readonly launchSites = inject(LaunchSites);
  private readonly routes = inject(RouteLayer);

  /** Whether there is anything to lose: a message in the chat, launches or a route. */
  hasTrip(): boolean {
    return (
      !!this.copilotKit.getAgent(AGENT_ID)?.messages.length ||
      !!this.launchSites.result() ||
      !!this.routes.route() ||
      !!this.routes.trailsArea()
    );
  }

  start(): void {
    const agent = this.copilotKit.getAgent(AGENT_ID);
    // A run still answering would otherwise draw its launches or route into the new trip.
    if (agent?.isRunning) {
      agent.abortRun();
    }
    // A fresh thread id makes the chat clear its messages and state.
    this.chat.startNewThread();
    this.launchSites.result.set(null);
    // Linked to the result, but only reset when it changes; set them in case it was already null.
    this.launchSites.selected.set(null);
    this.launchSites.visible.set(true);
    this.routes.route.set(null);
    this.routes.elsewhere.set(null);
    this.routes.visible.set(true);
    this.routes.trailsArea.set(null);
    this.routes.trailsVisible.set(true);
  }
}
