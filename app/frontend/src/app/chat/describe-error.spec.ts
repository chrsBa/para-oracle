import { describeError } from './describe-error';

describe('describeError', () => {
  it('points to the backend when the request never got an answer', () => {
    expect(describeError(new TypeError('Failed to fetch'))).toBe(
      "Can't reach the Para-Oracle backend on 127.0.0.1:8000, or it refused the request. Check that uvicorn is running and look at its terminal.",
    );
  });

  it('passes other errors through', () => {
    expect(describeError(new Error('HTTP 500'))).toBe("The assistant couldn't answer: HTTP 500");
  });
});
