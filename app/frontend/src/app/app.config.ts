import { ApplicationConfig, provideBrowserGlobalErrorListeners } from '@angular/core';
import { provideHttpClient, withFetch } from '@angular/common/http';
import { HttpAgent } from '@ag-ui/client';
import {
  provideCopilotChatConfiguration,
  provideCopilotChatLabels,
  provideCopilotKit,
} from '@copilotkit/angular';
import { provideMaplibreWorker } from '@maplibre/ngx-maplibre-gl/config';
import { BACKEND_URL } from './backend-url';

const AGENT_URL = `${BACKEND_URL}/agent`;

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    // Map layers load their data with httpResource; fetch matches how the chat talks to the backend.
    provideHttpClient(withFetch()),
    // Keep these in the root providers: on a lazy route provideCopilotKit never takes effect.
    provideCopilotKit({
      selfManagedAgents: { default: new HttpAgent({ url: AGENT_URL }) },
      enableInspector: false,
    }),
    // The chat's thread, at the root so "New trip" in the top bar can start a fresh one.
    provideCopilotChatConfiguration({ agentId: 'default' }),
    provideCopilotChatLabels({
      welcomeMessageText: 'Where would you like to fly?',
      chatInputPlaceholder: 'Ask about your flying day…',
      chatDisclaimerText:
        'This briefing may be incomplete or even incorrect. The user is responsible to verify all presented information. All liability is disclaimed.',
    }),
    // MapLibre 6 loads its worker from this file; angular.json copies it next to the app.
    provideMaplibreWorker('maplibre-gl-worker.mjs'),
  ],
};
