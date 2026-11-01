# Para-Oracle app

The chat-and-map prototype. An Angular 22 frontend shows CopilotKit's chat next to a MapLibre map; a FastAPI backend runs a Pydantic AI agent on Claude. The browser talks to the backend over AG-UI (`POST /agent`).

**Status:** chat and swisstopo base map only. No tools, map overlays or trip plan yet.

## Run it

You need Node 24 LTS, 24.15 or newer (`node -v`; `app/frontend/.nvmrc` pins 24, and Angular 22.2 also runs on 22.22.3+ and 26), [uv](https://docs.astral.sh/uv/) (`brew install uv`; it installs Python if needed) and an Anthropic API key.

Once, from the repo root:

```bash
(cd app/backend && uv sync && cp .env.example .env)   # then put your key into app/backend/.env
(cd app/frontend && npm ci)
```

Each session, in two terminals from the repo root:

```bash
cd app/backend && uv run --env-file .env uvicorn para_oracle.main:app --reload --reload-dir para_oracle --port 8000
cd app/frontend && npx ng serve   # then open http://localhost:4200
```

Without a key, set `PARA_MODEL=test` in `.env`: Pydantic AI's TestModel answers with a fixed text, at no cost.

`--reload` restarts the backend when code in `para_oracle/` changes. It doesn't watch `.env` or `prompts/`, and the prompt is read at startup, so restart uvicorn after editing either.

## Settings in `app/backend/.env`

Neither uv, uvicorn nor Pydantic AI reads `.env` by itself, hence `--env-file`. Variables already set in your shell win over `.env`. If the backend uses the wrong key or model, run `unset ANTHROPIC_API_KEY PARA_MODEL PARA_EFFORT PARA_PROMPT` and start it again.

| Variable | Default | Meaning |
|---|---|---|
| `ANTHROPIC_API_KEY` | (none) | Your key. `.env` is gitignored; never commit it. |
| `PARA_MODEL` | `claude-haiku-5-5` | A Claude model id, or `test`. Haiku 5.5 while building, Opus 5.5 for the demo. |
| `PARA_EFFORT` | `low` | `low`, `medium` or `high`. |
| `PARA_PROMPT` | `v0` | System prompt version: `prompts/agent/<version>.md` at the repo root. |

## Layout

| Path | What |
|---|---|
| `app/backend/para_oracle/main.py` | FastAPI: `POST /agent` (AG-UI), `GET /api/health` |
| `app/backend/para_oracle/agent.py` | The Pydantic AI agent and its Claude settings |
| `app/backend/para_oracle/settings.py` | Environment settings and `REPO_ROOT` |
| `app/backend/tests/` | pytest; runs on the TestModel, never calls Claude |
| `app/frontend/src/app/chat/` | CopilotKit chat and the error banner |
| `app/frontend/src/app/map/` | MapLibre map with the swisstopo light base map |
| `prompts/agent/` | Versioned system prompts |
| `requirements.txt` (repo root) | Pinned Python packages for the course, exported from `app/backend` |

## Checks

```bash
(cd app/backend && uv run pytest)
(cd app/frontend && npx ng test --watch=false && npx ng build)
```

## Notes

- Versions are pinned exactly in `package.json`, `package-lock.json` and `uv.lock`. CopilotKit Angular ships breaking changes in minor releases, so don't upgrade during the course.
- After changing backend dependencies, re-export the course's pinned list: `cd app/backend && uv export --format requirements.txt --no-hashes --no-emit-project -o ../../requirements.txt`.
- uvicorn listens on 127.0.0.1 by default. Keep it that way, so nobody else on the network can spend the API key. The backend also answers only requests addressed to `127.0.0.1` or `localhost` (a guard against DNS rebinding), and its CORS list allows only the dev server on port 4200.
- If the chat shows a red banner, check the uvicorn terminal first. A crash in `/agent` before the reply starts reaches the browser as a CORS error. When your last message got no answer, the banner's Retry sends it again.
- The base map is swisstopo's keyless vector light base map; MapLibre's attribution control shows its "© swisstopo" credit.
