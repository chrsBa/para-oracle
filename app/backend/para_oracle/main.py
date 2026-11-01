"""FastAPI app. CopilotKit in the browser talks AG-UI to POST /agent."""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic_ai.ui.ag_ui import AGUIAdapter
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import Response

from .agent import build_agent
from .settings import load_settings

settings = load_settings()
agent = build_agent(settings)

app = FastAPI(title="Para-Oracle")
# The defaults allow only GET, so the browser's preflight for POST /agent would fail.
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)
# Binding to 127.0.0.1 keeps out other machines; checking the Host header also stops a web page
# that rebinds its own hostname to 127.0.0.1 from driving /agent and spending the API key.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.post("/agent")
async def run_agent(request: Request) -> Response:
    return await AGUIAdapter.dispatch_request(request, agent=agent)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "model": settings.model, "prompt": settings.prompt}
