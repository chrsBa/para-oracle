import { ApplicationRef } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import type { RunAgentInput } from '@ag-ui/client';
import { ChatAgent } from '../chat/chat-agent';
import { LlmOptions, MODEL_HEADER, PROMPT_HEADER, type LlmOptionsList } from './llm-options';

const LIST: LlmOptionsList = {
  models: [
    { id: 'claude-haiku-5-5', label: 'Haiku 5.5', note: 'n' },
    { id: 'claude-sonnet-5-5', label: 'Sonnet 5.5', note: 'n' },
    { id: 'claude-opus-5-5', label: 'Opus 5.5', note: 'n' },
  ],
  prompts: [
    { id: 'v10-short', label: 'Short', note: 'n', words: 650 },
    { id: 'v10', label: 'Standard', note: 'n', words: 4369 },
    { id: 'v10-long', label: 'Long', note: 'n', words: 5538 },
  ],
  default_model: 'claude-haiku-5-5',
  default_prompt: 'v10',
};

const INPUT = {
  threadId: 't',
  runId: 'r',
  messages: [],
  tools: [],
  context: [],
  state: {},
  forwardedProps: {},
} as unknown as RunAgentInput;

function chatHeaders(): Record<string, string> {
  const agent = new ChatAgent({ url: '/agent' }) as unknown as { requestInit(i: RunAgentInput): RequestInit };
  return agent.requestInit(INPUT).headers as Record<string, string>;
}

describe('LlmOptions', () => {
  beforeEach(() => {
    localStorage.removeItem('para-oracle.llm-options');
    TestBed.configureTestingModule({ providers: [provideHttpClient(), provideHttpClientTesting()] });
  });

  async function loaded(list: LlmOptionsList = LIST): Promise<LlmOptions> {
    const options = TestBed.inject(LlmOptions);
    TestBed.tick();
    TestBed.inject(HttpTestingController).expectOne('/api/llm-options').flush(list);
    await TestBed.inject(ApplicationRef).whenStable();
    TestBed.tick();
    return options;
  }

  it("sends no headers until the backend's list has loaded, then its defaults", async () => {
    const options = TestBed.inject(LlmOptions);
    TestBed.tick();
    expect(options.headers()).toEqual({});
    expect(chatHeaders()[MODEL_HEADER]).toBeUndefined();

    TestBed.inject(HttpTestingController).expectOne('/api/llm-options').flush(LIST);
    await TestBed.inject(ApplicationRef).whenStable();
    TestBed.tick();
    expect(options.model()).toBe('claude-haiku-5-5');
    expect(chatHeaders()).toEqual(
      expect.objectContaining({ [MODEL_HEADER]: 'claude-haiku-5-5', [PROMPT_HEADER]: 'v10' }),
    );
  });

  it('sends the picks with every chat run and remembers them', async () => {
    const options = await loaded();
    options.pick('model', 'claude-opus-5-5');
    options.pick('prompt', 'v10-short');
    TestBed.tick();
    expect(chatHeaders()[MODEL_HEADER]).toBe('claude-opus-5-5');
    expect(chatHeaders()[PROMPT_HEADER]).toBe('v10-short');
    expect(chatHeaders()['Content-Type']).toBe('application/json');
    expect(JSON.parse(localStorage.getItem('para-oracle.llm-options')!)).toEqual({
      model: 'claude-opus-5-5',
      prompt: 'v10-short',
    });
  });

  it("falls back to the default for a remembered pick the backend doesn't offer any more", async () => {
    localStorage.setItem('para-oracle.llm-options', JSON.stringify({ model: 'claude-old', prompt: 'v10-long' }));
    const options = await loaded();
    expect(options.model()).toBe('claude-haiku-5-5');
    expect(options.prompt()).toBe('v10-long');
    expect(options.choice('prompt', 'v10-long')?.words).toBe(5538);
    expect(options.choice('model', 'claude-old')).toBeUndefined();
  });
});
