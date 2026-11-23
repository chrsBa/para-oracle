import { Injectable, computed, effect, signal } from '@angular/core';
import { httpResource } from '@angular/common/http';
import { BACKEND_URL } from '../backend-url';
import { setRunHeaders } from '../chat/chat-agent';

/**
 * The model and system prompt of the chat's runs, picked in the top bar. Development only, for
 * the token-efficiency tests (prompt length x model); remove it with the test data switch before
 * real users see the app. The backend lists what it offers (GET /api/llm-options, backend
 * llm_options.py), and every run sends the picks as `X-Para-Model` and `X-Para-Prompt`.
 */
export const MODEL_HEADER = 'X-Para-Model';
export const PROMPT_HEADER = 'X-Para-Prompt';
const STORAGE_KEY = 'para-oracle.llm-options';

export interface LlmChoice {
  id: string;
  label: string;
  /** One line for the tooltip. */
  note: string;
  /** Prompts only: the prompt's length in words. */
  words?: number;
}

export interface LlmOptionsList {
  models: LlmChoice[];
  prompts: LlmChoice[];
  /** What a run without the headers uses: PARA_MODEL and PARA_PROMPT in the backend's .env. */
  default_model: string;
  default_prompt: string;
}

type Kind = 'model' | 'prompt';
type Picks = Record<Kind, string | null>;

@Injectable({ providedIn: 'root' })
export class LlmOptions {
  readonly list = httpResource<LlmOptionsList>(() => `${BACKEND_URL}/api/llm-options`);
  readonly models = computed(() => (this.list.hasValue() ? this.list.value().models : []));
  readonly prompts = computed(() => (this.list.hasValue() ? this.list.value().prompts : []));

  /** The model the next run uses: the pick while the backend offers it, else its default. */
  readonly model = computed(() => this.current('model'));
  /** The prompt the next run uses, likewise. */
  readonly prompt = computed(() => this.current('prompt'));
  /** Empty until the list has loaded: the runs then use the backend's defaults. */
  readonly headers = computed((): Record<string, string> => {
    const model = this.model();
    const prompt = this.prompt();
    return model && prompt ? { [MODEL_HEADER]: model, [PROMPT_HEADER]: prompt } : {};
  });

  /** The picks, remembered per browser; null where none was made. */
  private readonly picks = signal<Picks>(readStored());

  constructor() {
    effect(() => setRunHeaders('llm-options', this.headers()));
    effect(() => {
      const picks = this.picks();
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(picks));
      } catch {
        // Storage blocked: the picks just aren't remembered.
      }
    });
  }

  pick(kind: Kind, id: string): void {
    this.picks.update((picks) => ({ ...picks, [kind]: id }));
  }

  /** The choice behind an id; undefined for one the backend doesn't list (any more). */
  choice(kind: Kind, id: string | null): LlmChoice | undefined {
    return (kind === 'model' ? this.models() : this.prompts()).find((choice) => choice.id === id);
  }

  private current(kind: Kind): string | null {
    if (!this.list.hasValue()) {
      return null;
    }
    const pick = this.picks()[kind];
    if (pick && this.choice(kind, pick)) {
      return pick;
    }
    const list = this.list.value();
    return kind === 'model' ? list.default_model : list.default_prompt;
  }
}

function readStored(): Picks {
  try {
    const stored = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null') as Partial<Picks> | null;
    return {
      model: typeof stored?.model === 'string' ? stored.model : null,
      prompt: typeof stored?.prompt === 'string' ? stored.prompt : null,
    };
  } catch {
    return { model: null, prompt: null };
  }
}
