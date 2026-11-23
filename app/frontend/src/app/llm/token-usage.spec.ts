import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { CopilotChatConfiguration, CopilotKit } from '@copilotkit/angular';
import {
  NO_USAGE,
  TokenUsage,
  USAGE_EVENT,
  addRun,
  compactTokens,
  describeUsage,
  type RunUsage,
} from './token-usage';

function run(overrides: Partial<RunUsage> = {}): RunUsage {
  return {
    model: 'claude-haiku-5-5',
    prompt: 'v10',
    requests: 2,
    tool_calls: 1,
    input_tokens: 20_000,
    cache_read_tokens: 15_000,
    cache_write_tokens: 4_000,
    output_tokens: 300,
    cost_usd: 0.002,
    ...overrides,
  };
}

describe('TokenUsage', () => {
  function setup() {
    const threadId = signal('thread-1');
    let runStarted: ((p: { agent: unknown }) => void) | undefined;
    TestBed.configureTestingModule({
      providers: [
        {
          provide: CopilotKit,
          useValue: {
            core: {
              subscribe: (s: { onAgentRunStarted: (p: { agent: unknown }) => void }) => {
                runStarted = s.onAgentRunStarted;
                return { unsubscribe: () => undefined };
              },
            },
          },
        },
        { provide: CopilotChatConfiguration, useValue: { threadId } },
      ],
    });
    const usage = TestBed.inject(TokenUsage);
    /** A run's agent, as CopilotKit hands it over; returns its custom event handler. */
    const agentRun = () => {
      let handler: ((p: { event: { name: string; value: unknown }; input: { threadId: string } }) => void) | undefined;
      runStarted!({ agent: { subscribe: (s: { onCustomEvent: typeof handler }) => (handler = s.onCustomEvent) } });
      return handler!;
    };
    return { usage, threadId, agentRun };
  }

  it("adds up the runs' usage events for the chat on screen", () => {
    const { usage, agentRun } = setup();
    const onCustomEvent = agentRun();
    onCustomEvent({ event: { name: USAGE_EVENT, value: run() }, input: { threadId: 'thread-1' } });
    onCustomEvent({ event: { name: 'launch_sites', value: {} }, input: { threadId: 'thread-1' } });
    onCustomEvent({ event: { name: USAGE_EVENT, value: run({ output_tokens: 700 }) }, input: { threadId: 'thread-1' } });
    const total = usage.usage();
    expect(total.runs).toBe(2);
    expect(total.inputTokens).toBe(40_000);
    expect(total.outputTokens).toBe(1_000);
    expect(total.cacheReadTokens).toBe(30_000);
    expect(total.costUsd).toBeCloseTo(0.004);
    expect(total.setups).toEqual([{ model: 'claude-haiku-5-5', prompt: 'v10', runs: 2 }]);
  });

  it('starts again at zero in a new chat ("New trip")', () => {
    const { usage, threadId } = setup();
    usage.add('thread-1', run());
    threadId.set('thread-2');
    expect(usage.usage()).toBe(NO_USAGE);
    usage.add('thread-2', run({ input_tokens: 5 }));
    expect(usage.usage().inputTokens).toBe(5);
    expect(usage.usage().runs).toBe(1);
  });

  it('ignores a malformed event', () => {
    const { usage } = setup();
    usage.add('thread-1', { model: 'x', input_tokens: 'many' });
    usage.add('thread-1', null);
    expect(usage.usage()).toBe(NO_USAGE);
  });
});

describe('addRun', () => {
  it('keeps the setups apart and drops the cost once a run has no price', () => {
    let usage = addRun(NO_USAGE, run());
    usage = addRun(usage, run({ model: 'claude-opus-5-5', cost_usd: null }));
    expect(usage.setups.map((s) => s.model)).toEqual(['claude-haiku-5-5', 'claude-opus-5-5']);
    expect(usage.costUsd).toBeNull();
    expect(addRun(usage, run()).costUsd).toBeNull();
  });
});

describe('compactTokens', () => {
  it('fits a count in a few characters', () => {
    expect([842, 4_210, 48_213, 312_400, 1_254_000].map(compactTokens)).toEqual([
      '842',
      '4.2k',
      '48.2k',
      '312k',
      '1.25M',
    ]);
  });
});

describe('describeUsage', () => {
  const label = (_kind: 'model' | 'prompt', id: string) => ({ 'claude-haiku-5-5': 'Haiku 5.5', v10: 'Standard' })[id] ?? id;

  it('says how to start again before the first reply', () => {
    expect(describeUsage(NO_USAGE, label)).toContain('None yet');
  });

  it('lists the tokens, the cost and the model and prompt', () => {
    const text = describeUsage(addRun(NO_USAGE, run()), label);
    expect(text).toContain('1 reply, 2 model requests, 1 tool call');
    expect(text).toContain('Input: 20,000 tokens (15,000 read from the cache, 4,000 written to it)');
    expect(text).toContain('Estimated cost: $0.0020 at list prices');
    expect(text).toContain('Model and prompt: Haiku 5.5 · Standard (1)');
  });

  it('flags a chat that mixed models', () => {
    const text = describeUsage(addRun(addRun(NO_USAGE, run()), run({ model: 'claude-opus-5-5' })), label);
    expect(text).toContain('Mixed models or prompts: Haiku 5.5 · Standard (1), claude-opus-5-5 · Standard (1)');
  });
});
