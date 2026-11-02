/**
 * The FastAPI backend in app/backend, reached on the page's own origin. `ng serve` forwards
 * /agent and /api to uvicorn on 127.0.0.1:8000 (proxy.conf.json), so the browser never needs
 * CORS, and the app also works when opened through a tunnel from another machine.
 */
export const BACKEND_URL = '';
