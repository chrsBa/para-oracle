/** Turns a failed CopilotKit run into one line for the chat's error banner. */
export function describeError(error: Error): string {
  // fetch() rejects with a TypeError when nothing listens on the backend port, and also when the
  // backend answers without CORS headers (a crash before the reply starts, or a wrong page origin).
  if (error instanceof TypeError || /failed to fetch|load failed|networkerror/i.test(error.message)) {
    return "Can't reach the Para-Oracle backend on 127.0.0.1:8000, or it refused the request. Check that uvicorn is running and look at its terminal.";
  }
  return `The assistant couldn't answer: ${error.message}`;
}
