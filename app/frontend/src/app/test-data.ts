import { Injectable, computed, effect, signal } from '@angular/core';
import { HttpAgent, type RunAgentInput } from '@ag-ui/client';

/**
 * Test data, for development only (remove before real users see the app): with the top bar's
 * toggle on, every request to the backend carries `X-Para-Data: test`, and the backend answers
 * it from made-up data instead of the live services (app/backend/para_oracle/testdata/). The
 * agent gets the same prompt and tools either way; only the data behind them changes.
 */
export const TEST_DATA_HEADER = 'X-Para-Data';
const STORAGE_KEY = 'para-oracle.test-data';

/** The headers a backend request carries now; read by the chat agent at each run. */
let currentHeaders = headersFor(readStored());

@Injectable({ providedIn: 'root' })
export class TestData {
  /** On: the backend answers from test data. Remembered per browser. */
  readonly on = signal(readStored());
  /** For the map's requests: reading this makes a layer load again when the toggle flips. */
  readonly headers = computed(() => headersFor(this.on()));

  constructor() {
    effect(() => {
      currentHeaders = this.headers();
      try {
        localStorage.setItem(STORAGE_KEY, this.on() ? '1' : '0');
      } catch {
        // Storage blocked: the toggle just isn't remembered.
      }
    });
  }
}

/** The chat's AG-UI agent, sending the test data header while the toggle is on. */
export class ChatAgent extends HttpAgent {
  protected override requestInit(input: RunAgentInput): RequestInit {
    const init = super.requestInit(input);
    return { ...init, headers: { ...(init.headers as Record<string, string>), ...currentHeaders } };
  }
}

function headersFor(on: boolean): Record<string, string> {
  return on ? { [TEST_DATA_HEADER]: 'test' } : {};
}

function readStored(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) === '1';
  } catch {
    return false;
  }
}
