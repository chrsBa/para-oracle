# Para-Oracle

A chat assistant for planning paragliding trips in the Swiss Alps. It combines current weather, wind, launch and landing sites, and airspace data, and it shows interactive maps and charts right in the chat.

This is the group project of Andy, Christoph, Lukas, Maria and Suruchi for the UZH seminar *Prompt Engineering: Innovation through Generative AI* (autumn 2026).

**Status (2026-10-30):**
- We have data scripts for Swiss launch and landing sites, hike&fly routes and airspace briefings.
- We have interviewed 8 pilots.
- The 2-minute pitch deck for Fri 30.10.2026 is in [`presentations/`](presentations/).
- The chat app is not built yet.

## Where things are

| Path | What |
|---|---|
| [`docs/`](docs/README.md) | Knowledge base: course overview and deadlines, interview guide, A2UI and architecture research, data sources, the paper guide |
| [`course-material/`](course-material/) | Searchable `.txt` versions of the course slides, learning material and example CHI papers. The PDFs are not in git; put your own copies next to the `.txt` files with the same name |
| [`presentations/`](presentations/) | Our slide decks (PDF plus searchable `.txt`) and pitch talking points |
| [`app/`](app/README.md) | The chat-and-map prototype: Angular frontend, FastAPI backend with the Pydantic AI agent |
| `*.py`, [`output/`](output/) | Data scripts and their outputs (see [docs/project/data-pipeline.md](docs/project/data-pipeline.md)) |
| [`Links.txt`](Links.txt) | Links to the team's Google Drive documents |
| [`CLAUDE.md`](CLAUDE.md) | Instructions that Claude Code reads automatically in every session |

The team Google Doc (meeting notes, interview guide) is linked in [docs/project/meetings.md](docs/project/meetings.md).

## Running the app

Setup and details are in [`app/README.md`](app/README.md). In short, once:

```bash
(cd app/backend && uv sync && cp .env.example .env)
(cd app/frontend && npm ci)
```

Choose the model in `app/backend/.env` with `PARA_MODEL`:
- **Claude:** `claude-haiku-5-5` (building) or `claude-opus-5-5` (demo), with your key in `ANTHROPIC_API_KEY`.
- **A local model via [Ollama](https://ollama.com), no key and no cost:** run `ollama pull gemma4:31b`, then set `PARA_MODEL=ollama:gemma4:31b`. It is much slower than Claude.
- **No model:** `test` answers with a fixed text, for UI work.

Then start the backend and the frontend together (Ctrl-C stops both) and open http://localhost:4200:

```bash
app/dev.sh
```

## Working on this with Claude Code

1. Clone the repo and open the folder in Claude Code (the desktop app, or run `claude` in a terminal inside the folder). Claude reads `CLAUDE.md` automatically.
2. Ask in plain language, for example:
   - "Summarise what the 30.10 pitch must contain and draft a 2-minute outline."
   - "What does the course require for the gold standard, and what do we still need?"
   - "Show me the launch sites around Interlaken that work with a south-west wind."
3. Claude won't push to GitHub unless you ask. Work on your own branch, and ask Claude to "create a branch, commit, and open a pull request" when you're ready.

## Rules that matter

- **The repo must stay private.** It contains copyrighted course material.
- **Never commit** interview recordings, transcripts, signed consent forms or API keys. Keep raw interviews outside the repo (team OneDrive) and keys in `.env` (gitignored). Pseudonymised interview findings are in `CLAUDE.md`.
- **Para-Oracle is not an official flight briefing.** Pilots must check DABS and NOTAM and decide themselves.
