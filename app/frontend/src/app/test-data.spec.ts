import { TestBed } from '@angular/core/testing';
import type { RunAgentInput } from '@ag-ui/client';
import { ChatAgent } from './chat/chat-agent';
import { TEST_DATA_HEADER, TestData } from './test-data';

const INPUT = {
  threadId: 't',
  runId: 'r',
  messages: [],
  tools: [],
  context: [],
  state: {},
  forwardedProps: {},
} as unknown as RunAgentInput;

function headersOf(agent: ChatAgent): Record<string, string> {
  return (agent as unknown as { requestInit(i: RunAgentInput): RequestInit }).requestInit(INPUT).headers as Record<string, string>;
}

describe('TestData', () => {
  beforeEach(() => localStorage.removeItem('para-oracle.test-data'));

  it('adds the header to the map requests and the chat agent only while on', () => {
    const testData = TestBed.inject(TestData);
    const agent = new ChatAgent({ url: '/agent' });
    TestBed.tick();
    expect(testData.headers()).toEqual({});
    expect(headersOf(agent)[TEST_DATA_HEADER]).toBeUndefined();

    testData.on.set(true);
    TestBed.tick();
    expect(testData.headers()).toEqual({ [TEST_DATA_HEADER]: 'test' });
    expect(headersOf(agent)[TEST_DATA_HEADER]).toBe('test');
    expect(headersOf(agent)['Content-Type']).toBe('application/json');
    expect(localStorage.getItem('para-oracle.test-data')).toBe('1');

    testData.on.set(false);
    TestBed.tick();
    expect(headersOf(agent)[TEST_DATA_HEADER]).toBeUndefined();
  });
});
