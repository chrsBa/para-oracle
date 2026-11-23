import { DestroyRef, Injectable, computed, inject, signal } from '@angular/core';
import type { AbstractAgent } from '@ag-ui/client';
import { CopilotChatConfiguration, CopilotKit } from '@copilotkit/angular';

/** The AG-UI CUSTOM event the backend sends at the end of each run (backend llm_options.py). */
export const USAGE_EVENT = 'token_usage';

/** What one run used, in Claude's own counts as the API reports them. */
export interface RunUsage {
  model: string;
  prompt: string;
  /** Model requests: one per step of the tool loop. */
  requests: number;
  tool_calls: number;
  /** Everything sent, cache reads and writes included. */
  input_tokens: number;
  cache_read_tokens: number;
  cache_write_tokens: number;
  /** Thinking included. */
  output_tokens: number;
  /** At list prices; null for a model without a price (the TestModel, Ollama). */
  cost_usd: number | null;
}

/** One chat's runs, added up. */
export interface ChatUsage {
  runs: number;
  requests: number;
  toolCalls: number;
  inputTokens: number;
  cacheReadTokens: number;
  cacheWriteTokens: number;
  outputTokens: number;
  /** Null once a run had no price. */
  costUsd: number | null;
  /** Runs per model and prompt, to show when a chat mixed them. */
  setups: { model: string; prompt: string; runs: number }[];
}

export const NO_USAGE: ChatUsage = {
  runs: 0,
  requests: 0,
  toolCalls: 0,
  inputTokens: 0,
  cacheReadTokens: 0,
  cacheWriteTokens: 0,
  outputTokens: 0,
  costUsd: 0,
  setups: [],
};

/**
 * The top bar's token counter (development only, for the token-efficiency tests): the usage the
 * backend reports after each run, added up for the chat on screen. "New trip" starts a new
 * thread, so the count starts again at zero; so does a reload, which starts a new chat too. A run
 * that fails or is stopped reports nothing.
 */
@Injectable({ providedIn: 'root' })
export class TokenUsage {
  private readonly chat = inject(CopilotChatConfiguration);
  private readonly tally = signal<{ threadId: string; usage: ChatUsage } | null>(null);

  readonly usage = computed(() => {
    const tally = this.tally();
    return tally && tally.threadId === this.chat.threadId() ? tally.usage : NO_USAGE;
  });

  constructor() {
    const watched = new WeakSet<AbstractAgent>();
    // Like the map layers: every run's agent is watched, as CopilotKit may run a per-thread clone.
    const subscription = inject(CopilotKit).core.subscribe({
      onAgentRunStarted: ({ agent }) => {
        if (watched.has(agent)) {
          return;
        }
        watched.add(agent);
        agent.subscribe({
          onCustomEvent: ({ event, input }) => {
            if (event.name === USAGE_EVENT) {
              this.add(input.threadId, event.value);
            }
          },
        });
      },
    });
    inject(DestroyRef).onDestroy(() => subscription.unsubscribe());
  }

  /** Adds a run to its chat's count; a run in another chat starts the count again. */
  add(threadId: string, value: unknown): void {
    const run = parseRunUsage(value);
    if (!run) {
      return;
    }
    this.tally.update((tally) => ({
      threadId,
      usage: addRun(tally?.threadId === threadId ? tally.usage : NO_USAGE, run),
    }));
  }
}

export function addRun(usage: ChatUsage, run: RunUsage): ChatUsage {
  const known = usage.setups.some((s) => s.model === run.model && s.prompt === run.prompt);
  return {
    runs: usage.runs + 1,
    requests: usage.requests + run.requests,
    toolCalls: usage.toolCalls + run.tool_calls,
    inputTokens: usage.inputTokens + run.input_tokens,
    cacheReadTokens: usage.cacheReadTokens + run.cache_read_tokens,
    cacheWriteTokens: usage.cacheWriteTokens + run.cache_write_tokens,
    outputTokens: usage.outputTokens + run.output_tokens,
    costUsd: usage.costUsd === null || run.cost_usd === null ? null : usage.costUsd + run.cost_usd,
    setups: known
      ? usage.setups.map((s) =>
          s.model === run.model && s.prompt === run.prompt ? { ...s, runs: s.runs + 1 } : s,
        )
      : [...usage.setups, { model: run.model, prompt: run.prompt, runs: 1 }],
  };
}

/** A token count in a few characters: 842, 4.2k, 48.2k, 312k, 1.25M. */
export function compactTokens(n: number): string {
  if (n < 1000) {
    return String(n);
  }
  if (n < 100_000) {
    return `${(n / 1000).toFixed(1)}k`;
  }
  if (n < 1_000_000) {
    return `${Math.round(n / 1000)}k`;
  }
  return `${(n / 1_000_000).toFixed(2)}M`;
}

/** The counter's tooltip: the whole count, line by line. `label` names a model or prompt id. */
export function describeUsage(usage: ChatUsage, label: (kind: 'model' | 'prompt', id: string) => string): string {
  const n = (value: number) => value.toLocaleString('en-US');
  const count = (value: number, noun: string) => `${n(value)} ${noun}${value === 1 ? '' : 's'}`;
  if (!usage.runs) {
    return 'Tokens this chat used, as Claude reports them after each reply. None yet; "New trip" starts again at zero.';
  }
  const cost =
    usage.costUsd === null
      ? 'unknown for this model'
      : `$${usage.costUsd.toFixed(usage.costUsd < 0.1 ? 4 : 2)} at list prices`;
  const setups = usage.setups.map((s) => `${label('model', s.model)} · ${label('prompt', s.prompt)} (${s.runs})`);
  return [
    `This chat: ${usage.runs === 1 ? '1 reply' : `${usage.runs} replies`}, ${count(usage.requests, 'model request')}, ${count(usage.toolCalls, 'tool call')}`,
    `Input: ${n(usage.inputTokens)} tokens (${n(usage.cacheReadTokens)} read from the cache, ${n(usage.cacheWriteTokens)} written to it)`,
    `Output: ${n(usage.outputTokens)} tokens, thinking included`,
    `Estimated cost: ${cost}`,
    `${setups.length > 1 ? 'Mixed models or prompts' : 'Model and prompt'}: ${setups.join(', ')}`,
    '"New trip" starts again at zero.',
  ].join('\n');
}

function parseRunUsage(value: unknown): RunUsage | null {
  const v = value as Partial<RunUsage> | null;
  const counts = [v?.requests, v?.tool_calls, v?.input_tokens, v?.cache_read_tokens, v?.cache_write_tokens, v?.output_tokens];
  if (
    !v ||
    typeof v.model !== 'string' ||
    typeof v.prompt !== 'string' ||
    !counts.every((c) => typeof c === 'number' && Number.isFinite(c) && c >= 0) ||
    !(v.cost_usd === null || (typeof v.cost_usd === 'number' && Number.isFinite(v.cost_usd)))
  ) {
    return null;
  }
  return v as RunUsage;
}
