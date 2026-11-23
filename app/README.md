# Para-Oracle app

The chat-and-map prototype. An Angular 22 frontend shows CopilotKit's chat next to a MapLibre map; a FastAPI backend runs a Pydantic AI agent on Claude or on a local model served by [Ollama](https://ollama.com). The browser talks to the backend over AG-UI (`POST /agent`).

**Status:** chat beside the swisstopo base map (both always shown), a plan window over the map, cards in the chat, the map with wind arrows (finer ones when zoomed in, a day and hour picker under the map), a cloud layer, an airspace layer, launch sites with their landings, and routes to a launch. The agent (prompt `v10`) has 16 backend tools and one in the browser:
- launch sites: `find_launch_sites` (wind, rain, thunderstorms, cloud base, föhn and airspace at every SHV/FSVL launch and hike & fly route), `show_launch_sites_on_map`, `show_launch_site`;
- the plan: `propose_plan_change` (a card the pilot confirms) and `add_to_plan` (only when the pilot asks; applied at once, with Undo);
- clouds: `show_clouds_on_map`;
- wind: `compare_wind_models`, `get_wind_profile`, `get_wind_near_ground`, `get_wind_aloft_region`;
- airspace: `get_airspace_briefing`, `get_airspace_ceilings`, `get_dabs`, `show_airspace_on_map`;
- getting there: `plan_route_to_launch`, `show_hiking_trails`, and the browser-side `ask_device_location`.

## Run it

You need Node 24 LTS, 24.15 or newer (`node -v`; `app/frontend/.nvmrc` pins 24, and Angular 22.2 also runs on 22.22.3+ and 26), [uv](https://docs.astral.sh/uv/) (`brew install uv`; it installs Python if needed) and a model: an Anthropic API key, or Ollama for a local model (see [Choosing a model](#choosing-a-model)).

Once, from the repo root:

```bash
(cd app/backend && uv sync && cp .env.example .env)   # then set the model (and key) in app/backend/.env
(cd app/frontend && npm ci)
```

Each session, from the repo root, start both with one command:

```bash
app/dev.sh   # then open http://localhost:4200
```

`app/dev.sh` checks that `app/backend/.env` and the frontend packages exist, then starts the backend on port 8000 and the frontend on port 4200 with both logs in one terminal. Ctrl-C stops both, and if one server exits (for example on a backend startup error, or because a port is already in use), the script stops the other.

Or, to see the two logs apart, in two terminals from the repo root:

```bash
cd app/backend && uv run --env-file .env uvicorn para_oracle.main:app --reload --reload-dir para_oracle --port 8000
cd app/frontend && npx ng serve   # then open http://localhost:4200
```

The browser calls the backend on the page's own origin: `ng serve` forwards `/agent` and `/api` to uvicorn on 127.0.0.1:8000 (`app/frontend/proxy.conf.json`), so the dev setup needs no CORS.

`--reload` restarts the backend when code in `para_oracle/` changes. It only watches `.py` files, not `.env` or the prompts in `para_oracle/prompts/`, and the prompt is read at startup, so restart uvicorn after editing either.

## Choosing a model

Set `PARA_MODEL` in `app/backend/.env` and restart the backend. `GET /api/health` (http://127.0.0.1:8000/api/health) shows the model and prompt from `.env`. While developing, the top bar's Model and Prompt menus switch between three Claude models and three prompts without a restart, with `.env` as their default (see [Model, prompt and token count](#model-prompt-and-token-count-development-only)).

| `PARA_MODEL` | Needs | Use it for |
|---|---|---|
| `claude-haiku-5-5` | `ANTHROPIC_API_KEY` | Building: fast and cheap |
| `claude-sonnet-5-5` | `ANTHROPIC_API_KEY` | Comparing models: between the two in speed and cost |
| `claude-opus-5-5` | `ANTHROPIC_API_KEY` | The demo: best answers |
| `ollama:<name>`, e.g. `ollama:gemma4:31b` | Ollama running locally, no key | Experiments without API costs, and comparing models |
| `test` | Nothing | UI work: Pydantic AI's TestModel answers with a fixed text, at no cost |

**A local model with Ollama:**

1. Install Ollama (`brew install ollama`, or the app from [ollama.com](https://ollama.com)) and make sure it is running (`ollama list` answers).
2. Pull a model that supports tool calls: `ollama pull gemma4:31b` (19 GB).
3. Set `PARA_MODEL=ollama:gemma4:31b` in `app/backend/.env`. The name after `ollama:` must match `ollama list` exactly, including the size tag (`31b`).
4. If Ollama runs on another machine or port, set `OLLAMA_BASE_URL` (default `http://localhost:11434/v1`).

Things to know about local models:
- `PARA_EFFORT` and prompt caching are Claude-only; Ollama models ignore them.
- The backend sends temperature 0.5. Without it Ollama uses the model's default (often 1.0), at which small models drift, for example into the German of the launch-site data.
- Raise Ollama's context length: Ollama app → Settings → Context length, 64k or the model's maximum (`ollama show <name>`); or start the server with `OLLAMA_CONTEXT_LENGTH=65536 ollama serve`. The default (automatic: 32k on one team laptop, 2026-11-09) overflows in long chats with several tool calls, and Ollama then silently drops the start of the conversation, system prompt included (log: `truncated = 1` in `~/.ollama/logs/server.log`). The OpenAI-compatible endpoint ignores a per-request `num_ctx`. Check with `ollama ps` (column `CONTEXT`). Even at 64k, a long chat can exceed the model's maximum (`input length … exceeds the model's maximum context length`). So for `ollama:` models the backend cuts tool results from earlier turns down to their ids, names, dates and coordinates (`compact_old_tool_results` in `para_oracle/agent.py`), so `show_launch_site`, `propose_plan_change` and the route tools still work on an earlier search; for anything else (the wind, the airspace) the model calls the tool again. Starting a new chat also helps.
- They are much slower: one wind question on `gemma4:31b` took about 4 minutes on a laptop (2026-11-05).
- They call the wind tools less reliably than Claude (for example with a wrong date). Check that every answer is grounded in tool output before trusting a model for the demo.

## Settings in `app/backend/.env`

Neither uv, uvicorn nor Pydantic AI reads `.env` by itself, hence `--env-file`. Variables already set in your shell win over `.env`. If the backend uses the wrong key or model, run `unset ANTHROPIC_API_KEY PARA_MODEL PARA_EFFORT PARA_PROMPT OLLAMA_BASE_URL OPENROUTESERVICE_API_KEY` and start it again.

| Variable | Default | Meaning |
|---|---|---|
| `ANTHROPIC_API_KEY` | (none) | Your key. `.env` is gitignored; never commit it. |
| `PARA_MODEL` | `claude-haiku-5-5` | A Claude model id, `ollama:<name>` for a local [Ollama](https://ollama.com) model (e.g. `ollama:gemma4:31b`, after `ollama pull gemma4:31b`; no Anthropic key needed), or `test`. Haiku 5.5 while building, Opus 5.5 for the demo. |
| `PARA_EFFORT` | `low` | `low`, `medium` or `high`. Ollama models ignore it. |
| `OLLAMA_BASE_URL` | `http://localhost:11434/v1` | Ollama's OpenAI-compatible endpoint, used only for `ollama:` models. |
| `OPENROUTESERVICE_API_KEY` | (none) | [openrouteservice](https://openrouteservice.org/dev/#/signup) key for car, bike and hike routes (free: 2,000 routes a day, 40 a minute). Without it those modes answer with an error; public transport works without a key. |
| `PARA_PROMPT` | `v10` | System prompt version: `app/backend/para_oracle/prompts/agent/<version>.md`. With `PARA_MODEL`, the default of the top bar's menus. |

## Layout

| Path | What |
|---|---|
| `app/dev.sh` | Starts the backend and the frontend together |
| `app/backend/para_oracle/main.py` | FastAPI: `POST /agent` (AG-UI), `GET /api/layers/wind`, `GET /api/layers/wind/detail`, `GET /api/layers/clouds`, `GET /api/layers/wind-aloft`, `GET /api/layers/airspace`, `GET /api/route-to-launch`, `GET /api/llm-options`, `GET /api/health` |
| `app/backend/para_oracle/wind.py` | Wind grid from Open-Meteo: fetch, cache, Swiss-time day slices (`GET /api/layers/wind`) |
| `app/backend/para_oracle/wind_detail.py` | Finer arrows for zoomed-in views: per-run cache and the 2,500-calls/24 h detail budget (`GET /api/layers/wind/detail`) |
| `app/backend/para_oracle/clouds.py` | Cloud cover and cloud base from the wind grid's own snapshot (`GET /api/layers/clouds`) |
| `app/backend/para_oracle/launch_sites.py` | SHV/FSVL launches and landings from `output/sites.json`, hike & fly routes, wind sectors parsed from the poster text |
| `app/backend/para_oracle/tools/launch_sites.py` | Agent tools `find_launch_sites`, `show_launch_sites_on_map` and `show_launch_site` (AG-UI CUSTOM events `launch_sites`, `launch_site_focus`) |
| `app/backend/para_oracle/plan.py` | The pilot's plan as the browser sends it with every run (AG-UI state `trip_plan`), validated leniently, and its description for the prompt |
| `app/backend/para_oracle/tools/plan.py` | Agent tools `propose_plan_change` and `add_to_plan`: check a launch, landing, route, day or checklist against the data; the browser shows a card the pilot confirms, or applies the change the pilot asked for, with Undo |
| `app/backend/para_oracle/tools/clouds.py` | Agent tool `show_clouds_on_map`: switches the map's cloud layer on, for a day the forecast has, in the cover or cloud-base view |
| `app/backend/para_oracle/rain.py` | Rain and thunderstorms at the launches from MeteoSwiss's local forecasts |
| `app/backend/para_oracle/foehn.py` | Föhn risk for a day from three Open-Meteo signals |
| `app/backend/para_oracle/sun.py` | Sunrise and sunset, so only hours in daylight fit |
| `app/backend/para_oracle/regions.py` | Region names a pilot types (cantons, large regions, flying regions; DE/FR/IT/EN) resolved to cantons and districts |
| `app/backend/para_oracle/geocode.py` | Swiss place names to coordinates with swisstopo's search |
| `app/backend/para_oracle/tools/model_compare.py` | Agent tool `compare_wind_models`: 10 m wind of five models at one point, spread and agreement per hour, 30-min cache; spends from the agent's 3,000-calls/24 h budget |
| `app/backend/para_oracle/tools/wind_aloft.py` | Agent tools `get_wind_profile` and `get_wind_aloft_region`: wind at heights above sea level and ground, nearest DWD ICON level; 3 h column cache |
| `app/backend/para_oracle/tools/wind_near_ground.py` | Agent tool `get_wind_near_ground`: 10/100/200 m above ground on a 0.025-0.1° grid; 10 m from the map's ICON-CH1 grid where it has the point |
| `app/backend/para_oracle/airspace.py` | Airspace and DABS per day through the root script `airspace_briefing.py`: point briefings, ceilings, the map layer (`GET /api/layers/airspace`) |
| `app/backend/para_oracle/tools/airspace.py` | Agent tools `get_airspace_briefing`, `get_airspace_ceilings`, `get_dabs`, `show_airspace_on_map` |
| `app/backend/para_oracle/routes.py` | The trip to a launch in steps (to the bottom, up, the walk): openrouteservice (car, bike, hike), transport.opendata.ch (public transport, lifts, the valley station), swisstopo height profile (hike climb), DIN 33466 walking time; in-memory caches |
| `app/backend/para_oracle/tools/routes.py` | Agent tools `plan_route_to_launch` (AG-UI CUSTOM event `route`) and `show_hiking_trails` (event `hiking_trails`) |
| `app/backend/para_oracle/trails.py` | Official hiking trails near a hike or around a point, selected and clipped in LV95 |
| `app/backend/para_oracle/testdata/` | Test data (development only): made-up answers in the formats of every outside service (`services.py`), from a made-up week of weather, terrain and places (`world.py`); the `X-Para-Data: test` switch (`__init__.py`) |
| `app/backend/para_oracle/open_meteo_calls.py` | Persistent ledger of Open-Meteo forecast calls, minute pacing, budget checks |
| `app/backend/para_oracle/data/wind_mask_ch10km.json` | The 0.1° lattice points within 10 km of Switzerland (border © swisstopo) |
| `app/backend/para_oracle/data/site_regions.json`, `hikeandfly_sites.json` | Canton, district and municipality of every launch, and the hike & fly locations (from swisstopo) |
| `app/backend/scripts/` | One-off builders of those three files from swisstopo (`build_wind_mask.py`, `build_site_regions.py`, `build_hikeandfly_sites.py`); the app never runs them |
| `app/backend/para_oracle/agent.py` | The Pydantic AI agent: Claude with its settings, a local Ollama model, or the TestModel |
| `app/backend/para_oracle/llm_options.py` | The top bar's models and prompts (development only): the lists (`GET /api/llm-options`), the `X-Para-Model` and `X-Para-Prompt` headers, and the `token_usage` event after each run |
| `app/backend/para_oracle/prompts/agent/` | Versioned system prompts (`PARA_PROMPT`); `v10-short.md` and `v10-long.md` are the token tests' variants of `v10` |
| `app/backend/para_oracle/settings.py` | Environment settings and `REPO_ROOT` |
| `app/backend/tests/` | pytest; runs on the TestModel, never calls Claude |
| `app/frontend/src/app/layout/` | The chat's width beside the map: dragged at the splitter (arrow keys too; double-click resets), remembered in `localStorage`; on phones the map sits above the chat |
| `app/frontend/src/app/chat/` | CopilotKit chat, the error banner, the location prompt (`location/`, frontend tool `ask_device_location`), `chat-bridge.ts` (sends the plan as AG-UI state with every run; counts the pilot's turns so cards fold), and `chat-agent.ts` (the AG-UI agent; adds the top bar's development headers: test data, model, prompt) |
| `app/frontend/src/app/plan/` | The plan: `plan-store.ts` (the pilot's decisions only, in `localStorage`; changed only by clicks), the plan window over the map (`plan-overlay`, top-bar "Plan" button), the plan's pin on the map |
| `app/frontend/src/app/widgets/` | Cards: the launch card (docked on the map, in the chat, in the plan) and the chat cards for `find_launch_sites`, `show_launch_site`, `plan_route_to_launch`, `propose_plan_change` and `add_to_plan` (`registerRenderToolCall`); `launch-photos.ts`, a launch's photos |
| `app/frontend/src/app/trip/` | "Getting there" inside a launch card or the plan (`getting-there/`), the föhn line of a search (`foehn-banner.ts`) and the "New trip" button (`new-trip.ts`, which also empties the plan) |
| `app/frontend/src/app/map/` | MapLibre map with the swisstopo light base map |
| `app/frontend/src/app/map/wind/` | Wind arrows, the finer arrows when zoomed in, legend, popup and the time bar under the map |
| `app/frontend/src/app/map/clouds/` | Cloud layer (off by default): cover and cloud-base views, its legend |
| `app/frontend/src/app/map/launch-sites/` | Launches from the agent's `launch_sites` event (every result kept by `result_id` for the chat cards), the selected launch and its landings, legend |
| `app/frontend/src/app/map/airspace/` | Airspace layer (on demand), its legend with the on/off button, and the click popup |
| `app/frontend/src/app/map/route/` | Route layer for `plan_route_to_launch`: lines per leg, start and launch markers, legend with "Hide route"/"Show route"; the selected hiking trails |
| `app/frontend/src/app/test-data.ts`, `test-data-toggle.ts` | The top bar's "Test data" switch (development only): adds `X-Para-Data: test` to the map's requests, the route card and the chat agent (`chat/chat-agent.ts`) |
| `app/frontend/src/app/llm/` | The top bar's Model and Prompt menus and token count (development only): `llm-options.ts` (the backend's lists; the picks, sent as headers and remembered), `token-usage.ts` (adds up the `token_usage` events of the chat on screen), `llm-controls` |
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

## Test data (development only)

The "Test data" switch in the top bar makes the backend answer from made-up data instead of the live services (Open-Meteo, MeteoSwiss, swisstopo, the SHV airspace API, transport.opendata.ch, openrouteservice), for testing while those are down or slow. The top bar turns red while it is on. It is remembered per browser. Remove it before real users see the app (added 2026-11-18).

- **How:** with the switch on, every request carries the header `X-Para-Data: test`. The backend then answers that request from a second set of stores, which keep their caches in `cache/test-data/`, so test and live data never mix. Their outside calls get made-up answers from `para_oracle/testdata/services.py` in the real formats; no data request leaves the machine. Only the LLM call goes out.
- **The agent can't tell:** the prompt, the tools and the shape of every result are the same as live, and no result says "test". A test run shows how the agent behaves on live data.
- **The week:** the weather follows the weekday, so you know what to expect:

  | Mon | Tue | Wed | Thu | Fri | Sat | Sun |
  |---|---|---|---|---|---|---|
  | rain | fair, light NW | south föhn | good thermal day | afternoon thunderstorms | good day, light W | bise |

  The wind picks up in the afternoon, and cumulus builds on the thermal days.
- **Made up besides the weather:**
  - **Terrain:** worked out from the known launch, landing and town altitudes.
  - **Places:** about 75 towns plus every launch and landing.
  - **Timetables:** trains and buses at :07 and :37, and a lift up to three in four high launches.
  - **Trails:** a mesh of hiking trails.
  - **DABS:** for today and tomorrow, a few areas active plus one NOTAM.
- **Not made up:** the airspace polygons come from the cached SHV file (`cache/shv-airspaces.json`; static data, not a forecast), and the base map and photos still load from swisstopo and hikeandfly.com.
- **Wrong place names:** a town that isn't among the made-up places isn't found, just as a typo isn't.

## Model, prompt and token count (development only)

For the token-efficiency tests (added 2026-11-23, Lukas): two menus beside the "Test data" switch pick the chat's Claude model and system prompt, and a box shows how many tokens the chat on screen has used. Remove them before real users see the app, together with test data and the 1360px tagline rule in `app.css`.

- **Models:** Haiku 5.5, Sonnet 5.5 and Opus 5.5. Effort (`PARA_EFFORT`), prompt caching and the tools are the same for all three, and there is no fallback model, so every reply comes from the model picked.
- **Prompts** (`para_oracle/prompts/agent/`), giving the model less or more context for deciding what to do:

  | Menu | File | Words | What |
  |---|---|---|---|
  | Short | `v10-short.md` | 652 | Only v10's rules: role, replies and cards, the plan, language, launch sites, the warnings that must be in the text, the other tools; the tool descriptions say the rest |
  | Standard | `v10.md` | 4,369 | The current prompt |
  | Long | `v10-long.md` | 5,538 | v10 word for word, plus who the pilots are (the interview findings in aggregate, no names or quotes), how to decide what to do, a playbook of requests and the tools that answer them, reviewing the pilot's plan, and four examples |

  Short and Long are drafts for the team to discuss. Long's examples are made up, with placeholders, not taken from the interview inputs, so they can't leak into the evaluation.
- **How:** the browser sends the picks with every chat run as the headers `X-Para-Model` and `X-Para-Prompt` (`llm/llm-options.ts`, through `chat/chat-agent.ts`). The backend accepts only the ids on its lists (`para_oracle/llm_options.py`, served by `GET /api/llm-options`; anything else gets 400) and builds one agent per model and prompt on first use. `PARA_MODEL` and `PARA_PROMPT` in `.env` are the defaults; a value that isn't on the lists is offered too, marked "(.env)". The picks are remembered per browser (`localStorage`, `para-oracle.llm-options`) and apply from the next message.
- **The count:** after each reply the backend sends the AG-UI CUSTOM event `token_usage` with Pydantic AI's figures for the run: model requests, tool calls, input tokens (cache reads and writes included), cache reads, cache writes, output tokens (thinking included) and the cost at list prices (from genai-prices; none for the TestModel or Ollama). The box adds them up for the chat on screen (`llm/token-usage.ts`) and shows the input and output tokens; its tooltip has the rest. "New trip" or a reload starts again at zero. A reply that fails or is stopped reports nothing. A chat that mixed models or prompts is marked "mixed", so start a new trip for each setup you measure.
- **First numbers** (2026-11-23, test data, one run each, so not a measurement): a short message without a tool call took ~11.9k input tokens with Short on Sonnet 5.5 and ~22k with Long on Opus 5.5. "Where can I fly tomorrow?" with Standard on Haiku 5.5 took 88.6k input tokens over two model requests, 774 output tokens and ~$0.009. Of the input, 19.3k was the part every request repeats (prompt and tool definitions) and about 50k the `find_launch_sites` result, more than any prompt.

## The plan and the cards

Decided 2026-11-17 (Lukas): less text, chat and map always shown, the plan as a window over the map that holds only decisions, details in cards that close when the pilot moves on.

- **Three places, three jobs.** The map is for exploring (every search redraws it). Cards are for one thing the pilot is looking at. The plan holds only what the pilot decided: day, launch, landing, way there, checklist.
- **The plan changes only on a click or when the pilot asks:** "Add to plan" (or "Replace in plan", after an inline confirmation) in a launch or route card, a confirmed proposal card, the plan window itself, or a request in the chat ("add Niesen to my plan"). Searching or asking about other places never touches it. Replacing the launch also removes its landing and way there. Each item is a snapshot taken when it was added ("Forecast as checked …"); "Check my plan in the chat" asks the agent to re-check it.
- **The agent reads the plan; it changes it only when asked.** The browser sends the plan with every run as AG-UI state `trip_plan` (`chat-bridge.ts` → `para_oracle/plan.py`, appended to the system prompt). When the pilot decides in the chat ("let's go to Niesen"), the agent calls `propose_plan_change`: a card with "Add to plan"/"Replace" and "Not now". When the pilot asks it to put something in the plan ("add Niesen to my plan", or "yes" to its question), it calls `add_to_plan`: the browser applies the change as the card appears (once, by the result's `change_id`) and the card says what it added or replaced, with Undo while the plan is still as the change left it (added 2026-11-18, Lukas). Prompt `v10`: replace the plan's launch this way only when the pilot named the new one; when unsure, propose.
- **Checklist:** "Check the DABS and NOTAMs" always, plus items made in code from the launch's warnings (föhn, thunderstorms, low cloud base or low cloud, hike not checked) and the route (does the lift run). The agent may propose up to 5 items; the pilot can add their own.
- **Cards:** each shows a short verdict and the warnings that must not be missed (föhn, thunderstorms, danger airspace, cloud base under 500 m above the launch); everything else is behind "More", "Getting there" or "Steps". A chat card folds to its header once the pilot sends the next message. A click on a launch docks its card over the map (closes on a click elsewhere, ×, or a new search); the plan's launch keeps a pin labelled "Your plan" on the map whatever search is shown.
- **Photos:** a launch card shows the launch's photos above the verdict: one wide strip, or up to three tiles with "+N" for the rest, credited to the photographer and the source; a click opens one large with a link to its page. Today only the hike & fly routes have photos (one each, from hikeandfly.com, scraped as `image_url` and `photo_credit`); the SHV/FSVL data has none. They travel only in the map event (`photos`), never to the agent. A photo that fails to load drops out. hikeandfly.com's photos belong to their photographers: credit them, and ask before a public demo.
- **Stored in the browser:** the plan in `localStorage` (`para-oracle.plan`), so it survives a reload; the chat doesn't. "New trip" clears both. Cards in the chat find their data by `result_id` and `route_id` from the map events of this page only.

## Wind layer

- **Data:** 10 m wind, gusts and direction from MeteoSwiss's ICON-CH1/ICON-CH2 models via Open-Meteo (`meteoswiss_icon_seamless`). No key; the free tier is non-commercial only. The map credits "Weather data by Open-Meteo.com" and "Source: MeteoSwiss" and keeps the credits expanded, as the licences require.
- **Grid levels:** points sit on a lattice in 0.025° units (`app/backend/para_oracle/wind.py`). A point's level is the coarsest lattice it lies on: 0 = 0.4°, 1 = 0.2°, 2 = 0.1°, 3 = 0.05°, 4 = 0.025° (~1.9 km east-west, 2.8 km north-south, the finest we offer: the models' effective resolution is several grid lengths, and we never interpolate). The map shows level 0 always, level 1 from zoom 7, 2 from 8, 3 from 9 and 4 from 10.
- **Base grid** (`GET /api/layers/wind`): the 0.2° lattice over the whole map box (lat 45.8–47.8, lon 5.8–10.6; 275 points) plus the 0.1° lattice within 10 km of Switzerland (646 points, 164 of them on both): **757 points**. The 10 km mask is `app/backend/para_oracle/data/wind_mask_ch10km.json`, written once by `cd app/backend && uv run python scripts/build_wind_mask.py` from swisstopo's national border (© swisstopo) and read at import, without network.
- **Finer arrows** (`GET /api/layers/wind/detail?date=&south=&west=&north=&east=&level=3|4`, `wind_detail.py`): from zoom 9 the map asks for the lattice points of level ≤ 3 (zoom 9) or ≤ 4 (zoom 10 on) inside the visible box that the base grid lacks; more than 2,000 answer 422 "Zoom in further". The values are aligned to the base day's hours. Points come from an in-memory cache, which is dropped when the base snapshot changes or MeteoSwiss publishes a newer run, so all cached points share one set of runs (`runs` in the answer; `base_fetched_at` tells the map its base day is outdated). Missing points are fetched only when their runs are certain: never while a newer run hasn't settled (503 with `Retry-After` until it has), while a `meta.json` the cache relies on fails, or while the base grid hasn't caught up with a newer ICON-CH1 run (the popup's model and "earlier run" labels come from the base day). Cached areas keep answering meanwhile. Two requested points that get the same model cell back are shown once. The map stays north-up and flat, so the box it asks for is the visible area.
- **Days and hours:** today plus about four days, 06:00–20:00 Swiss time. The backend asks Open-Meteo for GMT and converts in code, because Open-Meteo's `Europe/Zurich` option ignores daylight saving.
- **Cost and cache:** one location costs one of Open-Meteo's weighted calls (free tier per IP: 600/minute, 5,000/hour, 10,000/day), so a base fetch costs 757. The backend fetches again only when a newer **ICON-CH1** run has settled (checked through the free `meta.json` at most every 10 minutes): ~8 fetches, ~6,060 calls a day. A newer ICON-CH2 run alone waits for the next ICON-CH1 refetch (at most 3 h later), unless ICON-CH1 has stalled (its `meta.json` is missing or the snapshot is older than 3.5 h). The last answer is kept in `cache/wind/meteoswiss-icon-ch-v3.json` at the repo root (gitignored), so restarts don't fetch again. If Open-Meteo fails, it serves the cached data marked as old and backs off. A ceiling in the call ledger (`BASE_FETCHES_PER_HOUR = 2`, `BASE_FETCHES_PER_DAY = 9` whole fetches, a team setting in `wind.py`) stops a failure loop from spending the IP's hourly and daily limits.
- **Detail budget:** finer arrows may spend `DETAIL_DAILY_CALLS = 2,500` calls per rolling 24 h (a team setting in `wind_detail.py`); cached points cost nothing. A view whose missing points don't fit is refused whole (429 with `retry_at`; the time bar says "Finer arrows paused until …" and the map asks again at that time), never half-fetched. Detail requests are tried once, so a retry can't charge a chunk twice past the budget. When a detail request fails with 503, the map keeps the finer arrows it already shows and asks again after `Retry-After`, or else after 30 s, 60 s and 120 s, then waits for the next move (each failed try costs one call). Base plus detail stay under ~8,560 calls a day at worst. The chat agent's tools may spend up to 3,000, but never so much that less than two base fetches (1,514 calls) of the IP's 10,000 remain (see the model comparison's cost below), so when the map has spent a lot, the agent is refused first. An Open-Meteo 429 on a detail fetch answers 503 with `Retry-After` and leaves the base grid's backoff alone.
- **Call ledger and pacing:** every forecast request (base or detail, failed ones too) is entered in `cache/wind/open-meteo-calls.json` with its time, calls and kind, pruned to 24 h and kept across restarts (`open_meteo_calls.py`). Requests go out one at a time in chunks of at most 599 locations (Open-Meteo allows 1,000), and a chunk waits (up to ~62 s) while the ledger shows 600 calls within the last minute. All chunks of a fetch ask for the same `start_date`/`end_date`, so they share one time axis even when midnight UTC falls between them. Read timeouts are not retried (the server may have charged the whole chunk); only 5xx answers and failed connections are. Ledger entries dated in the future (a clock set back) count as made now.
- **Arrows** point downwind: a west wind (from 270°) points east. Colour and length both show the speed class. The classes (`app/frontend/src/app/map/wind/wind-classes.ts`) are team heuristics, not flying limits; have an experienced pilot review them.
- Click an arrow for exact values: speed, gusts, direction it blows from, and the elevation of the model cell.

### Model comparison (agent tool)

- **What:** `compare_wind_models(latitude, longitude, date)` (`app/backend/para_oracle/tools/model_compare.py`) asks Open-Meteo once for 10 m wind speed, gusts and direction from ICON-CH1, ICON-CH2 (MeteoSwiss), ICON-D2 (DWD), AROME HD (Météo-France) and ECMWF IFS 0.25°, for one Swiss day, 06:00–20:00. It returns every model's values per hour, the spread among the four high-resolution models (speed range, gust range, width of the direction arc across 360°/0°, leaving out models below 5 km/h) and an agreement rating per hour: good, fair, poor, or "too few models" when fewer than three have data (beyond ICON-CH1's ~33 h horizon, say). ECMWF is shown as a reference only: its 25 km terrain differs from the fine models in the mountains for that reason alone. The thresholds (`THRESHOLDS`, `CALM_KMH`) are **team heuristics**; have an experienced pilot review them.
- **Why:** disagreement between models is a reliability signal. Six of eight interviewed pilots named uncertain forecasts as a pain point. Agreement says how sure the models are, not whether it is flyable.
- **Runs:** each model's run comes from its free `meta.json` and is named only if it had settled (10 min after availability) before the fetch; otherwise `run` is null.
- **Cost:** Open-Meteo weighs a request as max(1, variables × models / 10) per location (`calculateQueryWeight` in open-meteo's `ForecastApiResult.swift`): 3 × 5 / 10 = 1.5, entered in the ledger as 2 calls of kind `agent`. The agent's tools together may spend `AGENT_DAILY_CALLS = 3,000` per rolling 24 h (a team setting in `open_meteo_calls.py`), and never more than leaves `MAP_RESERVE` (two base grid fetches, 1,514 calls) of the IP's 10,000 after everything spent in the last 24 h (`agent_free_at`). The base grid refreshes only when the map asks for it (no background loop, no polling), so its ~6,060 a day is a worst case that nights without users don't reach. Requests share the map's ledger lock and minute pacing, are tried once, and the same point (to 0.001°) and day is answered from memory for 30 minutes.
- **Coordinates:** the tool takes coordinates only. The agent must never estimate them: prompt `v9` allows only coordinates from the pilot or from the results of `find_launch_sites`, `plan_route_to_launch` or `ask_device_location`.
- **Size:** one answer is ~2,400 tokens.

### Wind at heights (agent tools)

- **Heights** (team choice, 2026-11-04): 1,000-4,000 m above sea level in 500 m steps, and 10, 100, 200, 500 and 1,000 m above ground. 06:00-20:00 Swiss time.
- **No interpolation** (team decision, 2026-11-04): each height takes the nearest model height, the higher one on a tie (wind mostly grows with height, so that errs towards caution), and every value names the model height it comes from. Open-Meteo has no level between 800 hPa (~2,040 m) and 700 hPa (~3,120 m), so 2,500 m above sea level takes the value from ~2,050 m, and at a launch at ~1,900 m, 500 m above ground takes the 180 m wind. An inversion or shear in that layer goes unseen; only raw ICON-CH1 model levels (MeteoSwiss OGD GRIB) would close the gap.
- **Near the ground (`wind_near_ground.py`, `get_wind_near_ground(box, date, limit_kmh?)`):** 10, 100 and 200 m above ground on the finest lattice whose points within 10 km of Switzerland number at most 700: 0.025° for a valley, 0.05° for a larger area, 0.1° for all of Switzerland (646 points). Finer than 0.025° would add nothing: ICON-D2's grid is 2.2 km. 10 m is MeteoSwiss ICON-CH1/CH2, the map's model, read from the map's base grid where it has the point (all 0.1° points) at no cost and fetched otherwise; 100 m is DWD ICON's 120 m and 200 m its 180 m. Today up to 4 days ahead (ICON-CH2's horizon). Each request has at most 4 variables of one model, so 1 call per point: a point costs 1 (on the base grid) or 2, a 0.15° valley box at 0.025° ~98, all of Switzerland 646. The model gets a summary (~400 tokens): per height the strongest wind with place and hour, the median and the points over the pilot's limit, plus the strongest 10 m gust.
- **Aloft (`wind_aloft.py`):** DWD ICON (`icon_seamless`: ICON-D2 for ~48 h, then ICON-EU and ICON global). Per point and hour, a column of the 10/80/120/180 m winds (at the point's terrain plus that height) and the 900/850/800/700/600 hPa levels at their geopotential heights (metres above sea level, per hour). Pressure levels at or below terrain + 180 m are dropped: there the model extrapolates under the real terrain. Terrain is Open-Meteo's `elevation` of the point (90 m elevation model). Heights below the terrain come back as null. 23 variables weigh 2.3 calls per location (7 days cost the same as 1). Today up to 5 days ahead.
  - **`get_wind_profile(latitude, longitude, date)`:** all heights at one point, ~1,100 tokens, 3 calls.
  - **`get_wind_aloft_region(box, date, limit_kmh?)`:** 1,000-4,000 m above sea level and 500 and 1,000 m above ground on the 0.2° lattice within 10 km of Switzerland (164 points, 378 calls), as a summary (~900 tokens). A height above sea level less than 200 m above a point's terrain (`NEAR_GROUND_M`, team decision 2026-11-04) is left out at that point, in the summary and on the map, and counted as `points_near_ground`: that close to the ground the 0.2° grid is too coarse, and `get_wind_near_ground` covers it. The point profile keeps every height.
- **Cache:** columns are kept per point for 3 h (ICON-D2 runs every 3 h); the profile and the aloft region share theirs. A request that doesn't fit the budget is refused whole.
- **Map:** `GET /api/layers/wind-aloft?date=&height_m=&above=sea|ground` returns the cached points at one height (10-200 m above ground from the fine grid, the rest from the 0.2° grid) and never calls Open-Meteo, so it is empty until the agent has asked for that area. It is meant for the A2UI map component; the frontend doesn't draw it yet.

## Cloud layer

- **Data:** `cloud_cover_low`, `cloud_cover_mid`, `cloud_cover_high` and `cloud_base` from `meteoswiss_icon_seamless`, asked for in the wind grid's own request (`wind.CLOUD_VARIABLES`). Up to 10 variables weigh 1 call per location, so the clouds cost no extra Open-Meteo calls and share the wind's hours, runs, cache and stale handling. The cache file's version went to v3 with the clouds, so an older cache is fetched again once (757 calls) at the next start; a snapshot without clouds would still serve the wind, with `GET /api/layers/clouds` answering 503.
- **Endpoint** (`GET /api/layers/clouds?date=`, `app/backend/para_oracle/clouds.py`): one 0.1° × 0.1° cell per mask point (within 10 km of Switzerland, 646 cells) with hourly low/mid/high cover (%) and the cloud base (m above sea level, null where no layer covers more than half the sky; Open-Meteo sends 20,900 m there). Each cell keeps the wind point's index (`i`), so a base wind arrow's popup shows the clouds at its point.
- **Map** (`app/frontend/src/app/map/clouds/`): off by default; "Show clouds" in the legend column, or the agent's `show_clouds_on_map(date, view, latitude?, longitude?)` (AG-UI CUSTOM event `clouds`; the tool first checks that the forecast has the day), loads it for the time bar's day, and the hour follows the time bar. Two views: **Cover** stacks the three layers as grey shades (darkest for low cloud, fog included), and **Cloud base** colours each cell by its base in height bands, with dark grey where the base is less than 150 m above the model terrain (the slopes are in cloud; `GROUND_CLOUD_M`, a team heuristic). From zoom 9 the base is labelled in metres. The cells sit under the airspace and the wind arrows.
- **Limits:** model values on ~8 × 11 km cells, not observations: local fog and convective clouds can differ. The cloud base is ICON-CH's CEILING; that it is above sea level was checked against the terrain (data-sources.md §4.1). Low cloud is everything from 800 hPa (~2,000 m) down, so it doesn't say whether a launch at 1,800 m is above or below it; the cloud base does.

## Airspace

- **Data:** the SHV/FSVL airspace API v2 (GeoJSON: CTR, TMA, CTA, R and D areas, glider sectors, airfields, wildlife agreements) and the day's **DABS** PDF (skybriefing.com for today and, from about 16:00, tomorrow). Both come through the repo root's `airspace_briefing.py`, which also holds the ceiling logic; `app/backend/para_oracle/airspace.py` imports it by path and runs its blocking calls in threads. Files are cached in `cache/` at the repo root: SHV data 7 days (if the SHV doesn't answer, the old file is used), the DABS 1 h; the backend also keeps each day's index 1 h and its DABS 10 min in memory. Terrain for limits above ground comes from swisstopo's height service, one call per point.
- **Licence:** SHV/FSVL data is "all rights reserved": written consent is needed before any public demo ([data-sources.md](../docs/project/data-sources.md) §1). The map credits "© SHV-FSVL airspace data · DABS: skybriefing.com" while the layer is on.
- **Ceiling:** the lowest floor of an always-active controlled or restricted airspace overhead, in metres above sea level (flight levels by the standard atmosphere; "X m AMSL or Y m AGL, whichever is higher" with the terrain at the point). HX, MIL ON and DABS areas lower it only at times (`conditional_ceilings`). For days after tomorrow there is no DABS yet, so DABS areas have "status unknown".
- **Agent tools** (`tools/airspace.py`), today up to 5 days ahead, Switzerland only:
  - `get_airspace_briefing(latitude, longitude, date, radius_km=5)`: ceiling, conditional ceilings, every airspace overhead and nearby, DABS/NOTAM items nearby, SHV wildlife agreements and BAFU ground zones (~1,500 tokens).
  - `get_airspace_ceilings(points, date)`: ceilings for up to 25 named points, to compare areas or launches, plus airspaces from the ground within 2 km.
  - `get_dabs(date)`: every DABS activation of today or tomorrow, in Swiss and UTC time.
  - `show_airspace_on_map(date, latitude?, longitude?)`: switches the map's airspace layer on (AG-UI CUSTOM event `airspace`) and zooms to the point. The briefing tools never switch the layer on.
- **Warnings at proposed launches:** `find_launch_sites` checks the airspace of every launch it proposes (`airspace.site_airspace`, all in code, from the cached SHV data and the day's DABS, no HTTP per launch) and adds `airspace` to it: the ceiling, the higher ceilings that apply only at times, and `warnings` at three levels. **danger:** the launch lies inside an airspace from below its height, or a DABS activation, HX or MIL ON zone over it reaches down to it. **caution:** a ceiling less than 500 m above the launch, DABS activations and other DABS items within 5 km, and controlled or restricted airspace within 5 km whose floor is GND or less than 1,000 m above the launch. **info:** SHV wildlife agreements within 5 km. The 5 km, 500 m and 1,000 m (`NEAR_KM`, `LOW_CEILING_M`, `NEAR_FLOOR_MARGIN_M` in `airspace.py`) are team heuristics (2026-11-07) for a pilot to review. The launch's altitude is the poster's, or else Open-Meteo's terrain at the launch. The result's top-level `airspace` names the DABS used (or `dabs_missing` for days without one) and the nationwide DABS items once. The agent gets every warning for the best 10 launches and the danger ones plus counts for the rest (`AIRSPACE_DETAIL`); the map's launch popup shows all. Prompt `v3` tells the agent to give every danger and caution warning with each launch it proposes. If the airspace data is unavailable, the wind result still comes back, with `airspace.error`.
- **Map layer** (`GET /api/layers/airspace?date=`, ~90 kB gzipped): off by default; the "Show airspace" button in the legend column (or the agent) switches it on, and only then is it loaded, for the time bar's day. Each airspace is tinted by its floor band (from the ground, then below 1,500 m up to 4,000 m and higher); the lowest floors are drawn on top. Solid lines are always active, dashed ones only at times (HX, MIL ON), red ones DABS activations (solid in the time bar's hour, dashed at other hours), grey dashed ones DABS areas not active that day. Floors are labelled from zoom 9. A click on the map lists every airspace at that spot, lowest floor first, with limits, status, DABS times and frequency; with the layer on, a click opens a wind arrow's popup only within 10 px of the arrow's centre. The floor bands are display classes, not flying advice.
- Not an official briefing: only AIP, DABS and NOTAM are binding. NOTAMs outside the DABS have no free API; the legend, the popup and the agent point the pilot to them.

## Rain and thunderstorms at launches

- **Data:** MeteoSwiss's local forecasts (open data, CC BY 4.0, "Source: MeteoSwiss"): an hourly point forecast for ~5,800 weather stations, postcode centres and mountain POIs, one ~30 MB CSV per parameter and run (`app/backend/para_oracle/rain.py`; details in [data-sources.md](../docs/project/data-sources.md) §4.2). We read `rre150h0` (hourly rain, mm), `rp0003i0` (probability of rain over 3 hours, %) and `jww003i0` (MeteoSwiss's weather symbol over 3 hours). No Open-Meteo calls.
- **Cache:** the backend asks the STAC API for the newest complete run at most once an hour (MeteoSwiss runs hourly), downloads its three files once into `cache/meteoswiss-rain/` at the repo root (gitignored; restarts reuse them) and deletes older runs. The point list is downloaded again after 7 days. If MeteoSwiss doesn't answer, a run up to 6 h old is still used; otherwise the finder's result carries `local_forecast.error` and checks wind and airspace only.
- **In `find_launch_sites`:** each launch takes the forecast of its nearest point (straight line, at most 10 km; `MAX_POINT_KM`). An hour fails with:
  - `rain` when the hour before or after the full hour has ≥ 0.1 mm or ≥ 50 % (`RAIN_MM`, `RAIN_PROBABILITY_PCT`);
  - `thunderstorm` when any of the three 3-hour symbols that include the hour is a thunderstorm symbol (`THUNDER_SYMBOLS`: 12, 13, 23–25, 36–42 and the night codes +100, those whose German text in MeteoSwiss's symbol table says "gewitterhaft" or "Gewitter"), so a storm up to 2 hours after the hour already counts;
  - `no_local_forecast` when the launch has no point within 10 km or the hour has no value.

  The thresholds and the margin are team heuristics (2026-11-11) for a pilot to review. Each proposed launch gets `local_forecast`: forecast point and its distance, the most rain and highest rain probability in its fitting hours, and the day's `thunderstorm_risk_hours` (06:00–20:00). The result's top-level `local_forecast` gives the run and the rules. Prompt `v6` tells the agent to warn about thunderstorm hours first, mention any chance of showers, and say the forecast is for the nearest point, not the launch.

## Cloud base at launches

- **Data:** `find_launch_sites` asks for `cloud_base` and `cloud_cover_low` in its own per-launch request (`CLOUD_VARIABLES` in `tools/launch_sites.py`), at the launch's model cell, so 5 variables and still 1 call per launch. They are optional in the answer: without them the wind is still checked and each launch says `hours_without_cloud_data`.
- **Check:** an hour fails (`cloud_base`) when the cloud base is less than `CLOUD_CLEARANCE_M` = 200 m above the launch (the poster's altitude, else Open-Meteo's terrain height). A team heuristic (2026-11-11) for a pilot to review. Each proposed launch gets `clouds`: the lowest cloud base in its fitting hours (above sea level and above the launch) and the most low cloud. Prompt `v9` tells the agent to give them, warn below ~500 m above the launch, and say that fog over the landing is not checked.
- **Limits:** as for the cloud layer above. Low cloud can lie below the launch, over the landing, which the check does not see.

## Föhn warning

- **Never a reason a launch fails** (team decision, 2026-11-11): `find_launch_sites` proposes launches as before. The result's `foehn` gives the day's risk (`likely`, `possible` or none) for south and north föhn in the searched hours, and each launch on the side a föhn falls on carries `foehn_warning`. The search card in the chat and each launch card show a red line for `likely` and an amber one for `possible`; prompt `v7` tells the agent to say it first and advise against flying there.
- **Signals** (`app/backend/para_oracle/foehn.py`), scored per hour and direction: the Lugano−Zurich-Kloten `pressure_msl` difference (MeteoSwiss ICON-CH1/CH2 on Open-Meteo; ≥ 4 hPa 2 points, ≥ 2 hPa 1); model gusts ≥ 30 km/h blowing *down* a föhn valley (south föhn: Andermatt, Altdorf, Glarus, Chur, Bad Ragaz, Meiringen; north föhn: Airolo, Biasca, Roveredo, Lugano; 1 point); 700 hPa wind ≥ 40 km/h from the föhn side over the Gotthard (DWD ICON; 1 point). 3+ points is `likely`, 2 `possible`: the gradient alone is never more than `possible`. All values, valleys and sectors are team heuristics (2026-11-11) for a pilot to review.
- **Sides of the Alps** (`side_of`, from the launch's canton, district and municipality): Ticino, Moesa, Bernina, Bregaglia, Val Müstair, Simplon and Zwischbergen are south; the rest of the Engadin is inner-Alpine and counts for both; launches without a canton count for both; everything else is north.
- **Cost and cache:** 12 Open-Meteo calls per refresh (11 places at the surface, the Gotthard aloft), from the agent's budget, cached for 3 h. If they fail, the result carries `foehn.error` and the rest is unchanged.
- **Limits:** the SHV warns that föhn has broken through below 4 hPa and that föhn-protected launches are flown above it, and the model smooths gusts in narrow valleys. No warning does not mean no föhn.

## Landings

- **Data:** the `landeplaetze` of each poster in `output/sites.json` (SHV/FSVL Infotafeln, 145 landings, 139 with coordinates). Each SHV/FSVL launch carries every landing on its poster (`LaunchSite.landings`, `app/backend/para_oracle/launch_sites.py`): the posters don't say which launch lands where. Lenk_low's two landings lie ~100 km off (data-pipeline.md §5) and are flagged `coordinates known to be wrong` (`BAD_LANDING_COORDINATES`), so they are never drawn. Hike & fly routes only have the `hike.landing` text.
- **In `find_launch_sites`:** each launch's `landings` come nearest first, with the straight-line `distance_km` and `height_below_launch_m` computed in code, plus difficulty, remarks and landing pattern in the poster's language. Like the airspace texts, only the best 10 proposed launches give them to the agent; the others give `landings_count`. `show_launch_site` returns the launch's landings. The map payload always has them all.
- **Map:** the selected launch's landings are drawn as violet "L" markers with their name and distance, and listed in its popup. Clicking a landing keeps the launch selected.
- **Not checked:** the wind and conditions at the landing. Prompt `v8` tells the agent to name the nearest one or two, translate their remarks, say this, and offer `get_wind_near_ground` around the landing.

## Routes to a launch

`plan_route_to_launch` (prompt `v4`) plans the way from a place the pilot names to a launch from `find_launch_sites`, and draws it on the map. Launches lie on meadows and summits, not on roads, so the trip has steps instead of one route to the launch:

1. **To the bottom** (`travel`): by car or bike (`car`, `bike`, `road_bike`, `mountain_bike`, `e_bike`; openrouteservice on OpenStreetMap), by public transport (`public_transport`; transport.opendata.ch, no key), or `none` when the pilot is already there. The bottom comes from the Swiss timetable's best connection to the launch's coordinates: the valley station of its first lift (cable car, cog railway, funicular, chair lift), or its last stop where no lift goes. The pilot can name another (`bottom_place`: a car park, a trailhead).
2. **Up** (`up`): `lift` takes the timetable's lift from the valley station (queried by station id) after the arrival there; `hike` routes on foot along swisstopo's official hiking trails (`trails.route_on_trails`: the trail sections in a box around bottom and launch, joined where their ends meet within 3 m, shortest way by Dijkstra, start and launch snapped to the nearest trail within 600 m; no key needed), with openrouteservice's `foot-hiking` only as a fallback when the trails don't connect and a key is set; the ascent and descent from swisstopo's height profile along it (swissALTI3D; the service wants LV95, converted with swisstopo's approximate formulas), the walking time from DIN 33466 (4 km/h, 300 m/h up, 500 m/h down, no breaks; a team assumption from 2026-11-07, not reviewed by a pilot) and the trail grades from swisstopo (only alpine trails are marked; OpenStreetMap's SAC scale on the fallback); `auto` takes the lift where there is one.
3. **The walk to the launch** from the top station, as the timetable gives it.

**Getting there in a launch card:** the "Getting there" button of a launch card (on the map, in the chat or in the plan; `app/frontend/src/app/trip/getting-there/`) shows the poster's access text (`access`, in the poster's language) and plans the trip with `GET /api/route-to-launch`: the same `plan_trip` as the agent's tool, no LLM. It plans by itself when opened and the start is known (the last start typed there, kept in localStorage, or the device's location with "Always use my location"; the "Use my location" box is the pilot's consent), aiming to arrive at the launch's first fitting hour when that is at least 3 hours ahead, else leaving now. The trip is drawn on the map like the agent's. It enters the plan only through the card's "Add way there to plan".

**Place names** (`geocode.py`): municipalities, postcodes, stations (timetable), Swiss Names places, addresses, in that order; a result counts only if it holds the name as whole words (accents and ü/ue folded), since swisstopo's search is fuzzy (it ranked "Péry-La Heutte" first for "Hüttenberg"). For a route's start, of several places of that name the one nearest the launch wins.

**Hiking trails on the map:** never the whole country's. With a hike, the map shows the official trails (swissTLM3D Wanderwege, © swisstopo) within 300 m of it (`trails.py`: swisstopo's identify service for the box around the hike, 200 sections a page, then clipped in LV95 with shapely). When the pilot asks for more, the agent tool `show_hiking_trails` draws every trail within a radius of a point (default 2 km, at most 10, at most 3,000 sections). The legend can hide and show them again. swisstopo sets the trail type only for alpine trails (blue-white, drawn in blue); hiking and mountain trails share one colour.

When no connection reaches the launch that day (Muottas Muragl's funicular in November, say: its departure board is empty), the tool checks the stations within 1.5 km of the launch for departures that day, notes those without any (the lift probably doesn't run), takes the nearest stop with a connection as the bottom, and plans the way up on foot.

With `arrive_by`, the times run backwards from the launch: the lift that arrives in time (the latest such connection), then when to leave by car. Without an openrouteservice key the car and bike steps carry an `error` and the timetable steps are still planned. The timetable doesn't say whether a lift runs that day (revision closures, wind stops). Public transport lines on the map are straight between stops.

- **The device's location as the start:** when the pilot gives no start (or says "from here"), the agent calls the browser-side tool `ask_device_location` (CopilotKit human-in-the-loop, `app/frontend/src/app/chat/location/`). The chat asks "Use this device's location as the starting point?"; only on "Use my location" does the browser ask its own permission and locate the device (coarse, not GPS). The answer is rounded to 3 decimals (about 100 m) before it reaches the agent; "No" or a browser refusal returns `shared: false` and the agent asks for a place. The rounded position goes to the LLM and the route planners for that route; the app doesn't store it beyond the in-memory route cache. The prompt has a checkbox "Always use my location for routes": once ticked, later location requests locate the device at once without asking (the browser's own permission still applies) and say so in the chat with a "Turn off" link. The choice is kept in this browser's localStorage only (`para-oracle.location.auto`), off by default, and switches itself off if the browser blocks the location.
- **Why not Google Maps:** its terms forbid using Google Maps services in an app that shows a non-Google map, and ours is swisstopo's (checked 2026-11-07). swisstopo has hiking-trail data but no routing service.
- Credits: "© openrouteservice.org by HeiGIT, map data © OpenStreetMap contributors", "Timetable data: opentransportdata.swiss", "© swisstopo".
