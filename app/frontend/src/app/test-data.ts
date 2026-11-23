import { Injectable, computed, effect, signal } from '@angular/core';
import { setRunHeaders } from './chat/chat-agent';

/**
 * Test data, for development only (remove before real users see the app): with the top bar's
 * toggle on, every request to the backend carries `X-Para-Data: test`, and the backend answers
 * it from made-up data instead of the live services (app/backend/para_oracle/testdata/). The
 * agent gets the same prompt and tools either way; only the data behind them changes.
 */
export const TEST_DATA_HEADER = 'X-Para-Data';
const STORAGE_KEY = 'para-oracle.test-data';

// The chat's runs (chat/chat-agent.ts) carry the stored setting from the start.
setRunHeaders('test-data', headersFor(readStored()));

@Injectable({ providedIn: 'root' })
export class TestData {
  /** On: the backend answers from test data. Remembered per browser. */
  readonly on = signal(readStored());
  /** For the map's requests: reading this makes a layer load again when the toggle flips. */
  readonly headers = computed(() => headersFor(this.on()));

  constructor() {
    effect(() => {
      setRunHeaders('test-data', this.headers());
      try {
        localStorage.setItem(STORAGE_KEY, this.on() ? '1' : '0');
      } catch {
        // Storage blocked: the toggle just isn't remembered.
      }
    });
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
