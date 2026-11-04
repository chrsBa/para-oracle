# Para-Oracle app

The chat-and-map prototype. An Angular 22 frontend shows CopilotKit's chat next to a MapLibre map; a FastAPI backend runs a Pydantic AI agent on Claude. The browser talks to the backend over AG-UI (`POST /agent`).

**Status:** chat, swisstopo base map and a wind layer (arrows plus a day and hour picker under the map). The agent has no tools yet and no trip plan.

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

The browser calls the backend on the page's own origin: `ng serve` forwards `/agent` and `/api` to uvicorn on 127.0.0.1:8000 (`app/frontend/proxy.conf.json`), so the dev setup needs no CORS.

Without a key, set `PARA_MODEL=test` in `.env`: Pydantic AI's TestModel answers with a fixed text, at no cost.

`--reload` restarts the backend when code in `para_oracle/` changes. It only watches `.py` files, not `.env` or the prompts in `para_oracle/prompts/`, and the prompt is read at startup, so restart uvicorn after editing either.

## Settings in `app/backend/.env`

Neither uv, uvicorn nor Pydantic AI reads `.env` by itself, hence `--env-file`. Variables already set in your shell win over `.env`. If the backend uses the wrong key or model, run `unset ANTHROPIC_API_KEY PARA_MODEL PARA_EFFORT PARA_PROMPT` and start it again.

| Variable | Default | Meaning |
|---|---|---|
| `ANTHROPIC_API_KEY` | (none) | Your key. `.env` is gitignored; never commit it. |
| `PARA_MODEL` | `claude-haiku-5-5` | A Claude model id, or `test`. Haiku 5.5 while building, Opus 5.5 for the demo. |
| `PARA_EFFORT` | `low` | `low`, `medium` or `high`. |
| `PARA_PROMPT` | `v0` | System prompt version: `app/backend/para_oracle/prompts/agent/<version>.md`. |

## Layout

| Path | What |
|---|---|
| `app/backend/para_oracle/main.py` | FastAPI: `POST /agent` (AG-UI), `GET /api/layers/wind`, `GET /api/layers/wind/detail`, `GET /api/health` |
| `app/backend/para_oracle/wind.py` | Wind grid from Open-Meteo: fetch, cache, Swiss-time day slices (`GET /api/layers/wind`) |
| `app/backend/para_oracle/wind_detail.py` | Finer arrows for zoomed-in views: per-run cache and the 2,500-calls/24 h detail budget (`GET /api/layers/wind/detail`) |
| `app/backend/para_oracle/open_meteo_calls.py` | Persistent ledger of Open-Meteo forecast calls, minute pacing, budget checks |
| `app/backend/para_oracle/data/wind_mask_ch10km.json` | The 0.1° lattice points within 10 km of Switzerland (border © swisstopo) |
| `app/backend/scripts/build_wind_mask.py` | One-off builder of that mask from swisstopo's national border |
| `app/backend/para_oracle/agent.py` | The Pydantic AI agent and its Claude settings |
| `app/backend/para_oracle/prompts/agent/` | Versioned system prompts (`PARA_PROMPT`) |
| `app/backend/para_oracle/settings.py` | Environment settings and `REPO_ROOT` |
| `app/backend/tests/` | pytest; runs on the TestModel, never calls Claude |
| `app/frontend/src/app/chat/` | CopilotKit chat and the error banner |
| `app/frontend/src/app/map/` | MapLibre map with the swisstopo light base map |
| `app/frontend/src/app/map/wind/` | Wind arrows, legend, popup and the time bar under the map |
| `app/frontend/src/app/forecast/` | The app's one selected date and hour (`ForecastTime`), Swiss-time helpers |
| `requirements.txt` (repo root) | Pinned Python packages for the course, exported from `app/backend` |

## Checks

```bash
(cd app/backend && uv run pytest)
(cd app/frontend && npx ng test --watch=false && npx ng build)
```

## Notes

- Versions are pinned exactly in `package.json`, `package-lock.json` and `uv.lock`. CopilotKit Angular ships breaking changes in minor releases, so don't upgrade during the course.
- After changing backend dependencies, re-export the course's pinned list: `cd app/backend && uv export --format requirements.txt --no-hashes --no-emit-project -o ../../requirements.txt`.
- uvicorn listens on 127.0.0.1 by default. Keep it that way, so nobody else on the network can spend the API key. The backend also answers only requests addressed to `127.0.0.1` or `localhost` (a guard against DNS rebinding), and its CORS list allows only the dev server on port 4200 (unused while `ng serve` proxies the calls).
- If the chat shows a red banner, check the uvicorn terminal first. A crash in `/agent` before the reply starts reaches the browser as HTTP 500, and a backend that isn't running as 502 from the dev server's proxy. When your last message got no answer, the banner's Retry sends it again.
- The base map is swisstopo's keyless vector light base map; MapLibre's attribution control shows its "© swisstopo" credit.

## Wind layer

- **Data:** 10 m wind, gusts and direction from MeteoSwiss's ICON-CH1/ICON-CH2 models via Open-Meteo (`meteoswiss_icon_seamless`). No key; the free tier is non-commercial only. The map credits "Weather data by Open-Meteo.com" and "Source: MeteoSwiss" and keeps the credits expanded, as the licences require.
- **Grid levels:** points sit on a lattice in 0.025° units (`app/backend/para_oracle/wind.py`). A point's level is the coarsest lattice it lies on: 0 = 0.4°, 1 = 0.2°, 2 = 0.1°, 3 = 0.05°, 4 = 0.025° (~1.9 km east-west, 2.8 km north-south, the finest we offer: the models' effective resolution is several grid lengths, and we never interpolate). The map shows level 0 always, level 1 from zoom 7, 2 from 8, 3 from 9 and 4 from 10.
- **Base grid** (`GET /api/layers/wind`): the 0.2° lattice over the whole map box (lat 45.8–47.8, lon 5.8–10.6; 275 points) plus the 0.1° lattice within 10 km of Switzerland (646 points, 164 of them on both): **757 points**. The 10 km mask is `app/backend/para_oracle/data/wind_mask_ch10km.json`, written once by `cd app/backend && uv run python scripts/build_wind_mask.py` from swisstopo's national border (© swisstopo) and read at import, without network.
- **Finer arrows** (`GET /api/layers/wind/detail?date=&south=&west=&north=&east=&level=3|4`, `wind_detail.py`): from zoom 9 the map asks for the lattice points of level ≤ 3 (zoom 9) or ≤ 4 (zoom 10 on) inside the visible box that the base grid lacks; more than 2,000 answer 422 "Zoom in further". The values are aligned to the base day's hours. Points come from an in-memory cache, which is dropped when the base snapshot changes or MeteoSwiss publishes a newer run, so all cached points share one set of runs (`runs` in the answer; `base_fetched_at` tells the map its base day is outdated). Missing points are fetched only when their runs are certain: never while a newer run hasn't settled (503 with `Retry-After` until it has), while a `meta.json` the cache relies on fails, or while the base grid hasn't caught up with a newer ICON-CH1 run (the popup's model and "earlier run" labels come from the base day). Cached areas keep answering meanwhile. Two requested points that get the same model cell back are shown once. The map stays north-up and flat, so the box it asks for is the visible area.
- **Days and hours:** today plus about four days, 06:00–20:00 Swiss time. The backend asks Open-Meteo for GMT and converts in code, because Open-Meteo's `Europe/Zurich` option ignores daylight saving.
- **Cost and cache:** one location costs one of Open-Meteo's weighted calls (free tier per IP: 600/minute, 5,000/hour, 10,000/day), so a base fetch costs 757. The backend fetches again only when a newer **ICON-CH1** run has settled (checked through the free `meta.json` at most every 10 minutes): ~8 fetches, ~6,060 calls a day. A newer ICON-CH2 run alone waits for the next ICON-CH1 refetch (at most 3 h later), unless ICON-CH1 has stalled (its `meta.json` is missing or the snapshot is older than 3.5 h). The last answer is kept in `cache/wind/meteoswiss-icon-ch-v2.json` at the repo root (gitignored), so restarts don't fetch again. If Open-Meteo fails, it serves the cached data marked as old and backs off. A ceiling in the call ledger (`BASE_FETCHES_PER_HOUR = 2`, `BASE_FETCHES_PER_DAY = 9` whole fetches, a team setting in `wind.py`) stops a failure loop from spending the IP's hourly and daily limits.
- **Detail budget:** finer arrows may spend `DETAIL_DAILY_CALLS = 2,500` calls per rolling 24 h (a team setting in `wind_detail.py`); cached points cost nothing. A view whose missing points don't fit is refused whole (429 with `retry_at`; the time bar says "Finer arrows paused until …" and the map asks again at that time), never half-fetched. Detail requests are tried once, so a retry can't charge a chunk twice past the budget. When a detail request fails with 503, the map keeps the finer arrows it already shows and asks again after `Retry-After`, or else after 30 s, 60 s and 120 s, then waits for the next move (each failed try costs one call). Base plus detail stay under ~8,560 calls a day, which leaves ~1,450 for the chat agent. An Open-Meteo 429 on a detail fetch answers 503 with `Retry-After` and leaves the base grid's backoff alone.
- **Call ledger and pacing:** every forecast request (base or detail, failed ones too) is entered in `cache/wind/open-meteo-calls.json` with its time, calls and kind, pruned to 24 h and kept across restarts (`open_meteo_calls.py`). Requests go out one at a time in chunks of at most 599 locations (Open-Meteo allows 1,000), and a chunk waits (up to ~62 s) while the ledger shows 600 calls within the last minute. All chunks of a fetch ask for the same `start_date`/`end_date`, so they share one time axis even when midnight UTC falls between them. Read timeouts are not retried (the server may have charged the whole chunk); only 5xx answers and failed connections are. Ledger entries dated in the future (a clock set back) count as made now.
- **Arrows** point downwind: a west wind (from 270°) points east. Colour and length both show the speed class. The classes (`app/frontend/src/app/map/wind/wind-classes.ts`) are team heuristics, not flying limits; have an experienced pilot review them.
- Click an arrow for exact values: speed, gusts, direction it blows from, and the elevation of the model cell.
