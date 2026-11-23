import { HttpAgent, type RunAgentInput } from '@ag-ui/client';

/**
 * Headers added to every chat run, by source. The top bar's development controls put theirs here:
 * the test data switch (test-data.ts) and the model and prompt picks (llm-options.ts). The agent
 * is made before Angular's injector exists (app.config.ts), so they hand their headers over here.
 */
const runHeaders = new Map<string, Record<string, string>>();

export function setRunHeaders(source: string, headers: Record<string, string>): void {
  runHeaders.set(source, headers);
}

/** The chat's AG-UI agent: an HttpAgent that adds those headers to each run's request. */
export class ChatAgent extends HttpAgent {
  protected override requestInit(input: RunAgentInput): RequestInit {
    const init = super.requestInit(input);
    return {
      ...init,
      headers: Object.assign({}, init.headers as Record<string, string>, ...runHeaders.values()),
    };
  }
}
