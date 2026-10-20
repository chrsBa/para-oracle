# Team meetings and decisions

_Last updated 2026-10-20. Sources: the team Google Doc "Seminar Project" ([link](https://docs.google.com/document/d/1hyTtFOLWdJ95Rq2lDU__fnl36da5Ul0WIUhgQYTdufQ/edit)). The Google Doc is the canonical, editable record; this file is a snapshot so Claude Code sessions have the context. When decisions change, update both._

## Team

Andy, Christoph, Lukas, Maria, Suruchi. Team name: not decided yet.

## Meeting #1: 15.10.2026

**Ideas discussed**
1. Activity planner with UI
2. Paragliding planner
3. Ski planner
4. Planning visualisation (like Miro)

**Cross-cutting feature:** an interactive UI with a defined set of elements.
**Protocol:** A2UI. See [generative-ui-a2ui.md](generative-ui-a2ui.md).

**Decision: Paragliding Planner** (this repo, "Para-Oracle").

**Tasks**

| Done | Task | Owner |
|---|---|---|
| ✅ | Check if data is actually available for paragliding (this led to this repo's scrapers) | Christoph, all |
| ✅ | Structure the interview questions (see [interview-guide.md](interview-guide.md)) | Andy |
| ⬜ | Make the consent declaration for signature | Suruchi |
| ⬜ | Think about the features | Lukas |
| ⬜ | Find people for paragliding interviews | Andy, Christoph |
| ⬜ | Structure the slides for the pitch (2-minute campus pitch on Fri 30.10.2026) | Maria |

## Meeting #2: Wed 21.10.2026, 15:30

No notes yet.

## Decision log

| Date | Decision | Status |
|---|---|---|
| 15.10.2026 | Project topic: paragliding trip planner with interactive chat UI | Decided |
| 15.10.2026 | UI protocol: A2UI | Stated in meeting #1. Architecture details still open; proposal in [generative-ui-a2ui.md](generative-ui-a2ui.md) |
| — | LLM provider and model | Open. The course says "GPT-powered app" (slides p. 87); ask the TA whether other providers are fine |
| — | Back-end and front-end stack | Open. The existing data code is Python |
| — | Weather data source | Open. Recommendation in [data-sources.md](data-sources.md) |
| — | Coverage (Swiss Alps only, or the wider Alps) | Open |
