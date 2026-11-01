import { ApplicationConfig, provideBrowserGlobalErrorListeners } from '@angular/core';
import { HttpAgent } from '@ag-ui/client';
import { provideCopilotChatLabels, provideCopilotKit } from '@copilotkit/angular';
import { provideMaplibreWorker } from '@maplibre/ngx-maplibre-gl/config';

/** The FastAPI backend in app/backend. Uvicorn listens on 127.0.0.1 only. */
const AGENT_URL = 'http://127.0.0.1:8000/agent';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    // Keep these in the root providers: on a lazy route provideCopilotKit never takes effect.
    provideCopilotKit({
      selfManagedAgents: { default: new HttpAgent({ url: AGENT_URL }) },
      enableInspector: false,
    }),
    provideCopilotChatLabels({
      welcomeMessageText: 'Where would you like to fly?',
      chatInputPlaceholder: 'Ask about your flying day…',
      chatDisclaimerText: 'Not an official briefing. Check DABS and NOTAM; the pilot decides.',
    }),
    // MapLibre 6 loads its worker from this file; angular.json copies it next to the app.
    provideMaplibreWorker('maplibre-gl-worker.mjs'),
  ],
};
