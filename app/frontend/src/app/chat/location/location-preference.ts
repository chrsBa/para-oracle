import { Injectable, signal } from '@angular/core';

const STORAGE_KEY = 'para-oracle.location.auto';

/**
 * Whether the pilot chose "Always use my location": then `ask_device_location` locates the device
 * without asking each time. Kept in this browser only (localStorage), off by default, and
 * switched off again from any location message in the chat.
 */
@Injectable({ providedIn: 'root' })
export class LocationPreference {
  readonly auto = signal(read());

  set(auto: boolean): void {
    this.auto.set(auto);
    try {
      if (auto) {
        localStorage.setItem(STORAGE_KEY, '1');
      } else {
        localStorage.removeItem(STORAGE_KEY);
      }
    } catch {
      // Private mode or blocked storage: the choice lasts until the page reloads.
    }
  }
}

function read(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) === '1';
  } catch {
    return false;
  }
}
