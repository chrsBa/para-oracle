import {
  ChangeDetectionStrategy,
  Component,
  computed,
  effect,
  inject,
  input,
  signal,
  untracked,
} from '@angular/core';
import type { HumanInTheLoopToolCall } from '@copilotkit/angular';
import { declined, locateDevice, type LocationResult } from './device-location';
import { LocationPreference } from './location-preference';

export interface LocationArgs extends Record<string, unknown> {
  /** Why the agent asks, in the pilot's language. */
  reason?: string;
}

/**
 * The chat's prompt for `ask_device_location`: asks the pilot first, and only on "Use my location"
 * lets the browser locate the device. With "Always use my location" on, it locates at once and
 * says so, with a way to turn that off. Once answered, it shows what was shared.
 */
@Component({
  selector: 'app-location-prompt',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './location-prompt.html',
  styleUrl: './location-prompt.css',
})
export class LocationPrompt {
  readonly toolCall = input.required<HumanInTheLoopToolCall<LocationArgs>>();
  protected readonly preference = inject(LocationPreference);
  protected readonly locating = signal(false);
  /** The "always" box in the prompt, before the pilot answers. */
  protected readonly always = signal(false);
  /** This answer came without asking, because "always" was on. */
  protected readonly automatic = signal(false);
  /** Set when the browser blocked an automatic location, which turns "always" off. */
  protected readonly turnedOff = signal(false);

  protected readonly reason = computed(() => this.toolCall().args.reason ?? null);
  /** What this prompt answered, shown at once, before the chat marks the call complete. */
  private readonly sent = signal<LocationResult | null>(null);
  /** The answer once given; null while the pilot hasn't chosen. */
  protected readonly answer = computed<LocationResult | null>(() => {
    const call = this.toolCall();
    if (call.status !== 'complete') {
      return this.sent();
    }
    try {
      return JSON.parse(call.result) as LocationResult;
    } catch {
      return null;
    }
  });
  protected readonly waiting = computed(() => this.toolCall().status === 'executing');

  constructor() {
    // Only a call that is waiting now; answered calls in the chat history are left alone.
    effect(() => {
      if (
        this.waiting() &&
        untracked(() => this.preference.auto() && !this.locating() && !this.sent())
      ) {
        untracked(() => {
          this.automatic.set(true);
          void this.share();
        });
      }
    });
  }

  protected async share(): Promise<void> {
    if (this.always()) {
      this.preference.set(true);
    }
    this.locating.set(true);
    const result = await locateDevice();
    this.locating.set(false);
    if (this.automatic() && !result.shared && result.reason === 'denied') {
      // Don't keep failing on every route: the pilot can turn it on again once allowed.
      this.preference.set(false);
      this.turnedOff.set(true);
    }
    this.respond(
      result.shared && this.automatic()
        ? {
            ...result,
            note: `${result.note} Shared automatically: the pilot chose "Always use my location".`,
          }
        : result,
    );
  }

  protected decline(): void {
    this.respond(declined());
  }

  private respond(result: LocationResult): void {
    this.sent.set(result);
    this.toolCall().respond(result);
  }
}
