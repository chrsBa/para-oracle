# Team meetings and decisions

_Last updated 2026-11-20 (decision log). Sources: the team Google Doc "Seminar Project" ([link](https://docs.google.com/document/d/1hyTtFOLWdJ95Rq2lDU__fnl36da5Ul0WIUhgQYTdufQ/edit)), tabs "Meetings" and "Data Insights", read 2026-10-30; the pitch deck [`presentations/2026-10-30_campus-pitch.pdf`](../../presentations/2026-10-30_campus-pitch.pdf). The Google Doc is the canonical, editable record; this file is a snapshot so Claude Code sessions have the context. When decisions change, update both._

## Team

Andy, Christoph, Lukas, Maria, Suruchi. Team name: **ParaOracle** (Google Doc, meeting #1).

**Google Doc tabs:** Meetings, Questionnaire, Declaration (consent form), Slides (empty), questionnaire - french, Data Insights. The interview guide and consent form are summarised in [interview-guide.md](interview-guide.md).

**Other team channels** (Google Doc, "Resources"): this Git repo; the MS Teams channel "General | Para Oracle Project Group". The "Presentation Link" field is empty.

## Meeting #1: 15.10.2026

**Ideas discussed**
1. Activity planner with UI
2. Paragliding planner
3. Ski planner
4. Planning visualisation (like Miro)

**Cross-cutting feature:** an interactive UI with a defined set of elements.
**Protocol:** A2UI. See [generative-ui-a2ui.md](generative-ui-a2ui.md).

**Decision: Paragliding Planner** (this repo, "Para-Oracle").

**Tasks** (status as of 2026-10-30)

| Done | Task | Owner |
|---|---|---|
| ✅ | Check if data is actually available for paragliding (this led to this repo's scrapers) | Christoph, all |
| ✅ | Structure the interview questions (see [interview-guide.md](interview-guide.md)) | Andy |
| ✅ | Make the consent declaration for signature (Google Doc tab "Declaration") | Suruchi |
| ✅ | Think about the features (feature set agreed in meeting #2; inference) | Lukas |
| ✅ | Find people for paragliding interviews (8 interviews done, see [interview-guide.md](interview-guide.md) §2.1) | Andy, Christoph |
| ✅ | Structure the slides for the pitch (2-minute campus pitch on Fri 30.10.2026) | Maria |

## Meeting #2: Wed 21.10.2026, 15:30

**Final product:** an interactive map with:
- wind speed and direction;
- weather;
- temperature (marked with "?" in the notes);
- a separate layer with airspace restrictions;
- a personal-limits toggle (wind speed);
- public transport information;
- wind information (lee, "Rohn").

**Optional:** temperature, hiking info.

## Meeting #3

The Google Doc dates it "15:30, 21/10/2026", the same as meeting #2; the real date is unclear.

| Task | Owner |
|---|---|
| Final slides | Maria |
| Design of the UI slide | Lukas |
| Interviews | Andy, Christoph |
| Data-insights-from-interviews slide | Suruchi |

All four were delivered in the pitch deck (inference from the deck's content).

## Meeting #4: Thu 29.10.2026, 18:00

No notes yet.

## Interview insights (Google Doc tab "Data Insights")

- "8 out of 8 pilots find an AI that helpful to plan their flight" (verbatim).
- Planning is the most time-consuming step. Pilots, especially novices, are often not confident that they combined the factors correctly.
- The heading "Viability of the project" has no content yet.

## Pitch deck (30.10.2026)

[`presentations/2026-10-30_campus-pitch.pdf`](../../presentations/2026-10-30_campus-pitch.pdf), made in Canva, 5 slides. The searchable text is in [`presentations/2026-10-30_campus-pitch.txt`](../../presentations/2026-10-30_campus-pitch.txt).

1. Title: "Para-Oracle. A chat-based flight-planning assistant for paragliding in the Swiss Alps."
2. The problem: pilots must combine wind and gusts, the weather forecast, launch sites and their orientation, and local site conditions.
3. Interview results: planning is very time-consuming and uncertain, especially for novices; 8/8 interviewed pilots find AI helpful for planning flights.
4. Our solution: collect (weather APIs, launch-site data, pilot profile and preferences) → a prompt-engineered LLM that compares, personalises and explains → an interactive map that colours sites by suitability and explains the ranking.
5. UI mockup: chat with GO / MARGINAL / NO-GO sites within the pilot's limits, a trip-details column (flyable window, conditions, airspace, public transport, to-dos) and a map with wind, thermals, airspace and a time slider.

## Decision log

| Date | Decision | Status |
|---|---|---|
| 15.10.2026 | Project topic: paragliding trip planner with interactive chat UI | Decided |
| 15.10.2026 | Team name: ParaOracle | Decided |
| 15.10.2026 | UI protocol: A2UI | Stated in meeting #1. Architecture details still open; proposal in [generative-ui-a2ui.md](generative-ui-a2ui.md) |
| 21.10.2026 | Final product: an interactive map with wind, weather, airspace layer, personal-limits toggle, public transport and lee/"Rohn" wind info (meeting #2) | Decided |
| 30.10.2026 | Pitch framing: compare, personalise, explain; sites ranked by suitability for the pilot's profile (pitch slide 4) | Presented; not recorded as a decision in the Google Doc |
| 05.11.2026 | Launch-site proposals (agent tool `find_launch_sites`): a launch fits when the wind blows from one of its poster sectors, the mean wind is below 30 km/h and the gusts are below 35 km/h, in at least one hour from 09:00 to 18:00; the pilot can change all of these. Without other wishes the agent proposes every launch that fits, without asking for coordinates (Christoph, in a Claude Code session) | Implemented on `feat/data-loading`; the limits are team heuristics, to be reviewed by an experienced pilot. Not yet in the Google Doc |
| 07.11.2026 | Disclaimer text in the app and the agent prompt: "This briefing may be incomplete or even incorrect. The user is responsible to verify all presented information. All liability is disclaimed." It replaces "Not an official briefing. Check DABS and NOTAM; the pilot decides." (Christoph, in a Claude Code session) | Implemented on `feat/data-loading` (prompts v3 and v4; v1 and v2 keep the old text). Not yet in the Google Doc |
| 11.11.2026 | Rain and thunderstorms in launch-site proposals: `find_launch_sites` leaves out hours with rain in MeteoSwiss's local forecasts (open data, nearest forecast point within 10 km), not Open-Meteo, because Open-Meteo's free call limit is already tight. An hour fails at ≥ 0.1 mm rain in the hour before or after it, or a ≥ 50 % probability of rain over 3 hours Thunderstorms the same way: an hour fails when MeteoSwiss's 3-hour weather symbol shows thunderstorms in a period that includes it (symbols 12, 13, 23–25, 36–42 and night twins), instead of Open-Meteo's CAPE and lightning potential that CLAUDE.md suggests (Christoph, in a Claude Code session) | Implemented on `feat/data-loading` (prompt v6); the thresholds are team heuristics, to be reviewed by an experienced pilot. Not yet in the Google Doc |
| 11.11.2026 | Föhn in launch-site proposals: a warning, never a reason a launch fails. `find_launch_sites` scores each hour for south and north föhn from the Lugano−Zurich pressure difference (≥ 4 hPa 2 points, ≥ 2 hPa 1), gusts ≥ 30 km/h blowing down a föhn valley (1) and a ≥ 40 km/h stream from the föhn side at 700 hPa over the Gotthard (1): 3+ likely, 2 possible. Launches on the side of the Alps the föhn falls on carry a warning, and the trip panel shows a red banner (likely) or an amber one (possible). This replaces the hard "don't fly at ≥ 4 hPa" rule first discussed: the SHV says the 4 hPa rule fails both ways, so valley wind and the stream aloft add certainty (Christoph, in a Claude Code session) | Implemented on `feat/data-loading` (`foehn.py`, prompt v7); thresholds, valleys and sides are team heuristics, to be reviewed by an experienced pilot. Not yet in the Google Doc |
| 13.11.2026 | Course task: Task Area 3 "Generative User Interfaces" (slides p. 90; slide saved as [`course-material/slides/task-area-3_generative-user-interfaces.png`](../../course-material/slides/task-area-3_generative-user-interfaces.png)). The docs had assumed Task Area 4 "Open" (Lukas) | Fact, per Lukas. Open: how the slide's educational focus applies to pilots ([course-overview.md](../course/course-overview.md) §6). Not yet in the Google Doc |
| 17.11.2026 | UI rework: less text by default (cards show a verdict and the must-see warnings; the rest unfolds); chat and map always shown, the three pane toggles replaced by one "Plan" button that opens the plan as a window over the shaded map; the plan holds only the pilot's decisions (day, launch, landing, way there, checklist) and changes only on the pilot's click, never because of a search or the agent, which can only propose changes as a card; launch, route and search details in cards in the chat or docked on the map, folding when the pilot moves on (Lukas, in a Claude Code session) | Implemented on `feat/plan-overlay-widgets` (prompt v10; details in [app/README.md](../../app/README.md) "The plan and the cards"). Not yet in the Google Doc |
| 18.11.2026 | Changes to the 17.11 rework: when the pilot asks the agent in words to add something to the plan ("add Niesen to my plan", or "yes" to its question), the agent applies it and the card offers Undo; it still only proposes when the pilot merely decides. The agent can switch on the map's cloud layer (new tool) as well as the airspace layer. Launch cards show the launch's photos (today one per hike & fly route, from hikeandfly.com, credited) (Lukas, in a Claude Code session) | Implemented on `feat/plan-overlay-widgets` (prompt v10 edited in place, still uncommitted). Photo rights: ask hikeandfly.com before a public demo. Not yet in the Google Doc |
| 20.11.2026 | Wind above the launch, lee and the nearest landing in launch-site proposals: the 10 m wind at one model point missed what the pilot meets right after launch. `find_launch_sites` now fails an hour when the wind 100, 200 or 500 m above the launch (DWD ICON column, nearest model height) reaches the pilot's wind limit, or when the 10 m wind or gusts at the launch's nearest landing with coordinates reach the limits in that hour or the next. Lee is a warning, never a reason a launch fails: the wind 500 or 1,000 m above the launch at ≥ 15 km/h from more than 90° outside the launch's sectors (over the ridge from behind). Checking the wind in the cells around the launch was discussed and left out for now (Christoph, in a Claude Code session) | Implemented on `feat/wind-aloft-proposals` (`tools/launch_sites.py`, prompt v11); heights, 15 km/h and 90° are team heuristics, to be reviewed by an experienced pilot. Not yet in the Google Doc |
| — | LLM provider and model | Open. The course says "GPT-powered app" (slides p. 87); ask the TA whether other providers are fine |
| — | Back-end and front-end stack | Open. The existing data code is Python |
| — | Weather data source | Open. Recommendation in [data-sources.md](data-sources.md) |
| — | Coverage (Swiss Alps only, or the wider Alps) | Open. The pitch says "Swiss Alps" |
