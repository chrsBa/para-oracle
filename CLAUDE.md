# CLAUDE.md: Para-Oracle

Para-Oracle is the group project of Andy, Christoph, Lukas, Maria and Suruchi in the UZH seminar **"Prompt Engineering: Innovation through Generative AI"** (Prof. Dr. Thiemo Wambsganss, TA Yeyang Liu, autumn 2026).

**Course task: Task Area 3 "Generative User Interfaces"** (slides p. 90; per Lukas, 2026-11-13). Earlier docs assumed Task Area 4 "Open".
- The slide is saved as [course-material/slides/task-area-3_generative-user-interfaces.png](course-material/slides/task-area-3_generative-user-interfaces.png).
- Projects should study the potential, benefits and challenges of generative UIs, with a focus on education. The slide names students as the target group and students or lecturers as the experts.
- The paper must include Kyungho Lee (2025), "Towards a Working Definition of Designing Generative User Interfaces" (DIS '25 Companion), and the two blog posts on the slide.
- How a planner for pilots fits the educational focus still needs an argument; see [docs/course/course-overview.md](docs/course/course-overview.md) §6.

It will be a **chat assistant for planning paragliding trips in the Swiss Alps**:
- It grounds its answers in current data: wind and its direction, rain and thunderstorm risk, launch and landing sites, airspace.
- It renders **interactive visualisations in the chat**. For example, it shows a map and the user clicks a launch site instead of typing.
- The planned UI protocol is **A2UI**.
- **Agreed product** (meeting #2, 21.10.2026): an interactive map with these parts:
  - wind speed and direction, and weather;
  - an airspace layer;
  - a personal-limits toggle (wind speed);
  - public transport;
  - lee wind information.
- **The pitch** adds ranking launch sites by fit with the pilot's profile, with an explanation of each ranking ("compare, personalise, explain").

**Status (2026-10-30):**
- This repo holds data-collection scripts and their outputs.
- The chat app does not exist yet. The pitch deck has a UI mockup (slide 5).
- **Step 1 interviews are done:** 8 pilots were interviewed. The findings are in "Interview findings" below.
  - The raw files are kept outside the repo.
  - Signed consent forms exist for only 4 of the 8.
  - There is no formal input corpus yet.
  - Details are in [docs/project/interview-guide.md](docs/project/interview-guide.md) §2.1.
- **The 30.10 campus pitch** deck and talking points are in [presentations/](presentations/).
- **Next in the course method:** the input corpus, then step 2 (gold standard).
- The current state and all decisions are in [docs/project/meetings.md](docs/project/meetings.md).

## Key dates

Sessions are Fridays, 14:00–18:00. Caveats are in [docs/course/course-overview.md](docs/course/course-overview.md).

| Date | What |
|---|---|
| **30.10.2026** | **2-minute campus pitch** (LS3); probably the "mid-term pitch" in the 20% presentation grade. Deck: `presentations/2026-10-30_campus-pitch.pdf` |
| 13.11.2026 | Coaching (LC4) |
| 20.11.2026 | LC5: prompt engineering, security, legal, bias. Some final presentations may happen here (unclear, ask the TA) |
| 11.12.2026 | Final presentation |
| **13.01.2027 EOD** | **Paper** (8–12 pages ACM, 30%) and **each member's handbook chapter** (~2,500–3,500 words, 30%, individual) |

The prototype counts for 20%.

## Interview findings (8 pilots, pseudonymised)

**Source:** the 8 MS Teams transcripts. They were summarised on 2026-10-30 from copies in which a script had replaced the names with P1–P8. One LLM pass did the coding. The Burnair count and the quotes below were spot-checked against the transcripts; the other counts are unverified. Re-check before citing them in the paper.

**Who:**
- 6 of 8 have a new licence (a few weeks to about a year; for example "about 30 flights").
- P4 is intermediate. P8 is experienced and knows the flight-school side.
- Flying: mostly hike & fly and pleasure flights; a few want to do thermals or XC.
- Language: 7 interviews in English, P8 in French.
- **The sample skews towards newly licensed pilots. That is the natural target user.**

**Tools:** Burnair (7 of 8), MeteoSwiss, the SHV app, Windy, Meteoblue, DABS or the airspace map. Pilots also check whether a school or other pilots are flying, phone friends and look again at the launch. P2 and P8 call watching other pilots a trap.

**Decision factors:**
- wind strength (8);
- clouds (8);
- wind direction (7);
- general weather and rain (7);
- launch and landing suitability (7);
- travel distance (5);
- lee and turbulence (5);
- Föhn, wind by altitude, airspace, and knowing the site (4 each);
- time available and thermals (3 each).

**Pain points:**
- sources are scattered and combined by hand (6): "four or five applications" (P5), "put your puzzle pieces together on your own" (P2);
- weather changes and forecasts are uncertain (6);
- pilots are unsure how to read the data or whether they checked everything (5);
- planning is time-consuming or tedious (4);
- local effects such as valley wind and lee are hard to foresee (4);
- existing apps are incomplete or overloaded (4).

**Wished features:**
- everything in one view (7);
- "where can I fly in this weather?" suggestions (5);
- a map-based view (5);
- explanations of why a site is or isn't suggested (4);
- site hazards and alternatives nearby (4);
- airspace, DABS and NOTAM (3);
- an interactive checklist (3);
- a review of the pilot's own plan, as a "trainer" (3);
- the best time window (3);
- a score or difficulty rating (3);
- public transport (2);
- hike & fly routes (2).

**Attitude to an AI assistant:**
- 5 Yes (P2, P3, P4, P5, P7) and 3 Conditional (P1, P6, P8); nobody said No.
- P1 and P6 were not asked directly.
- 5 would double-check its output, and trust has to be earned.
- 3 want to keep the decision themselves rather than get a bare go/no-go.
- P8 warns that numbers miss what you feel on site, and that pilots may blame the tool.
- **So the pitch line "8/8 find AI helpful" is only partly supported.** The accurate version: "all 8 see value; 5 without conditions, 3 conditionally".

**Design implications** (inference):
- Explain every ranking and show all the factors, not a green light.
- Frame the output as decision support: the pilot decides.
- Offer a plan-check or checklist mode for new pilots.
- Search by weather first ("where is it okay?"), on a map.
- Include public transport.

**Candidate inputs for the corpus** (verbatim unless marked; `<region>` replaces identifying places):
- P1: "In <region>, where is the best spot to fly today, and why?"
- P1: "What do I have to check? What's important about this spot? What are the dangerous things?"
- P2: "Is my thought process safe? Did I make a good decision?"
- P2 (paraphrase): "Where I am right now, within two hours by public transport, which takeoff suits me best for freestyle, XC or hike & fly?"
- P3: "I want to go flying. Where is it okay in this weather?"
- P4 (paraphrase): "How are the wind conditions that day, and when is the best time period to take off?"
- P5: "Where are the starting points where I can go flying with the weather which is coming up, and is it flyable or not?"
- P5: "What could be the reasons why we could not go flying?"
- P6 (paraphrase): "The model shows a strong thermal day but no valley wind. What does that mean?"
- P7: "Hey, where can I go flying from what to what time? What is not an option?"
- P7: "Is it possible to combine two different flights with the time window I have?"
- P8 (translated from French): "Got any advice for me?"

## Repository map

```
extract_launch_site_data.py   SHV/FSVL poster PDFs -> output/sites.json, startplaetze.csv, landeplaetze.csv
scrape_hikeandfly_routes.py   hikeandfly.com Swiss routes -> output/hikeandfly_routes_ch.{json,csv}
airspace_briefing.py          SHV airspace API + DABS + swisstopo/BAFU -> airspace briefing (point or all sites)
output/                       generated data, committed; airspace corpus = 2026-10-15 snapshot without DABS
docs/                         team knowledge base (index: docs/README.md)
course-material/              page-marked .txt extractions of the course PDFs (the PDFs themselves are not in git)
presentations/                team slide decks (Canva PDF exports) with page-marked .txt extractions, pitch talking points
```

Not in git:
- **Raw interviews** (Teams transcripts, one recording, signed consent forms) are kept outside the repo, on the team OneDrive; ask Andy or Christoph. The pseudonymised findings are in "Interview findings" below.
- `launch-site-files/`: ~285 MB of source PDFs; ask Christoph.
- `cache/`
- `course-material/**/*.pdf`: the course PDFs are kept local only; get them from the course platform or a teammate.
- `.env`

## Where to look

Read the doc that fits the task. Don't load all the docs.

| Task | Read |
|---|---|
| Task area, deadlines, grading, required artefacts, TA questions, handbook chapter | [docs/course/course-overview.md](docs/course/course-overview.md) |
| Preparing a pitch or presentation | course-overview §4.1 (criteria) and §9 (checklist); candidate RQs and hypotheses in [docs/course/paper-writing-guide.md](docs/course/paper-writing-guide.md) §6.3; the 30.10 deck in `presentations/` (summary in meetings.md) |
| Interviews, consent, input corpus, gold standard | [docs/project/interview-guide.md](docs/project/interview-guide.md) (status of the 8 interviews: §2.1) |
| LLM back end and tool loop | [docs/project/generative-ui-a2ui.md](docs/project/generative-ui-a2ui.md) §7 and §11; [docs/project/data-pipeline.md](docs/project/data-pipeline.md) §7 (canonical tool list, normalisation first) |
| Front end, A2UI, map widget | [docs/project/generative-ui-a2ui.md](docs/project/generative-ui-a2ui.md) |
| Weather, wind, site, airspace APIs; licences; wind-sector matching | [docs/project/data-sources.md](docs/project/data-sources.md) |
| Existing scripts, output schemas, data-quality issues | [docs/project/data-pipeline.md](docs/project/data-pipeline.md) |
| Feeding tables to the LLM (SpreadsheetLLM) | [docs/course/learning-material.md](docs/course/learning-material.md) |
| Prompting techniques and LLM basics from the lectures | [docs/course/lecture-notes.md](docs/course/lecture-notes.md) |
| Writing the paper (15 example CHI PDFs) | [docs/course/paper-writing-guide.md](docs/course/paper-writing-guide.md) |

**Reading large files:**
- The docs are long (~10k tokens each). Read the section you need.
- **Never Read `output/airspace/sites_airspace.json` (~340k tokens) or `uv.lock` whole.** Query the outputs with `python3 -I -c` or `jq`.
- Sample `output/airspace/briefings/` rather than reading all 352 files.
- Search the course material with `grep -rn -i "<term>" course-material --include="*.txt"`. A `===== PAGE N =====` marker gives the PDF page; cite it as "slides p. N" (the printed slide numbers differ). For figures and tables, open the PDF for a page range if it exists locally.

## Running the existing data scripts

Install `uv` first if needed: `brew install uv`.

```bash
uv sync
uv run python airspace_briefing.py point 46.9793 8.2552 --name "Pilatus Kulm" --json   # live, prints only
uv run python airspace_briefing.py sites -o /tmp/para-airspace      # ~700 HTTP calls
uv run python scrape_hikeandfly_routes.py -o /tmp/para-hikeandfly
uv run python extract_launch_site_data.py some.pdf -o /tmp/para-extract
```

Without uv, install the dependencies directly: `pip install pdfplumber pillow pypdfium2 shapely`, then run the scripts as files.

**Leaving out `-o` overwrites the committed `output/`.** Only do that when asked, and review the diff afterwards.

Known data problems (details in data-pipeline.md §5):
- 5 duplicate PDFs: Leukerbad (1)/(2), Marbach (1), Rigi (1), ValDeBagnes (1).
- 3 empty areas.
- 13 sites without coordinates.
- Suspect coordinates: Lenk_low and Parusciana.
- Hike&fly routes have no coordinates.

The conventions for new *data scripts* are in data-pipeline.md §6: argparse, stdlib `urllib` with a `para-oracle/0.1` User-Agent, `cache/`, `warning:` lines on stderr, and `ensure_ascii=False`. The conventions for the app code are not decided yet.

## Course requirements that shape the work

Sources: slides p. 29–33 and p. 87.

- **Keep the artefacts of the Human-Centered Prompting method in the repo:**
  - ≥6–8 interviews and a corpus of ≥10 real user inputs;
  - a gold standard of 10 expert solutions;
  - prompt experiments across techniques × models × parameters;
  - an evaluation against the gold standard plus a test with ≥6–8 users;
  - refinement, then the prototype.
- **The proposed layout** (confirm with the team) is in course-overview §9: `research/`, `prompts/`, `experiments/`, `evaluation/`.
- **Prompt engineering must be visible.**
  - Keep prompts as versioned files.
  - Log every run: prompt version, model, parameters, input id, output.
  - State hypotheses as "If [variable], then [result], because [rationale]" (slides p. 78).
- **The prototype needs a `requirements.txt` with all versions pinned** (slides p. 32). It is exported from the app backend, which also lists the root scripts' packages: `cd app/backend && uv export --format requirements.txt --no-hashes --no-emit-project -o ../../requirements.txt`. Running `uv export` at the repo root would overwrite it with the scripts' packages only.
- **The UI is graded** on being intuitive and professional, and on having user-feedback mechanisms.

## App architecture

The only decision so far is A2UI. The proposal, not yet agreed, is in [docs/project/generative-ui-a2ui.md](docs/project/generative-ui-a2ui.md) §11:
- React with the A2UI React renderer, on pinned `v0_9` packages, plus custom `LaunchSiteMap` and `ForecastTimeline` components.
- A Python FastAPI back end running the LLM tool loop over SSE.
- The LLM calls small strict UI tools, and the server builds the A2UI JSON from templates.
- A map click answers the pending tool call with a `site_id`.

The LLM provider is not decided. The course says "GPT-powered app"; ask the TA whether other providers are fine.

## Domain and safety rules

These apply to any prompt or code that gives flying advice.

- **Never invent** weather, wind, site, coordinate or airspace facts. Ground every answer in tool or data output, and show the source and its timestamp.
- **Compute deterministic things in code, not in the LLM:** wind-sector fit, föhn gradient, airspace ceilings, distances.
- **Wind direction:**
  - It is the direction the wind blows **from**, in degrees (0 = N).
  - Sector tests must handle the wrap from 360° to 0°.
  - The SHV wind text mixes German, French and Italian. **O/NO/SO means E/NE/SE in German but W/NW/SW in French and Italian.** A wrong mapping recommends a tailwind launch.
  - Normalise wind text in code, language-aware. Flag ambiguous cases; never guess.
- **Always show a disclaimer:** "This briefing may be incomplete or even incorrect. The user is responsible to verify all presented information. All liability is disclaimed."
- Go/no-go thresholds are **team heuristics**. Keep them in config, label them as heuristics, and get them reviewed by an experienced pilot.
- **No Blitzortung for thunderstorm warnings** (its terms forbid it). Use forecast fields: `lightning_potential`, CAPE, precipitation probability.
- **Prefer truthful and harmless over helpful.** If data is missing or conditions are marginal, say so and lean towards "don't fly / check again".

## Privacy and licences

- **Never commit:**
  - interview recordings or transcripts, or signed consent forms;
  - the pseudonym key, or screenshots that show names or faces;
  - API keys (put them in `.env`);
  - personal contact data.
- Only pseudonymised (P1…Pn) and consented text may go into the repo or into any LLM prompt, including Claude Code sessions.
  - Never read raw interview files or the raw transcript in the Google Doc tab "questionnaire - french" as they are. First make copies outside the repo in which a script has replaced every name with P1–P8.
  - Script replacement misses things: misspelled surnames, other first names, partners, friends and instructors. Never write a name, home site, club, employer or distinctive incident into the repo.
- Keep raw material outside the repo folder. `research/raw/` is gitignored as a safety net. Check `git status` before committing anything near `research/`.
- **The consent form promises** that recordings and transcripts are accessible only to the research team, and that identifying details are removed in transcripts and outputs. Details are in interview-guide.md §5.
- **The course PDFs are copyrighted course material. The repo must stay private.**
- **SHV/FSVL data is "all rights reserved".** Get written consent before showing it publicly.
- **Keep it non-commercial.** The free data tiers require it.
- Credit the data sources in the UI. The checklist is in data-sources.md.

## Working agreements for Claude sessions

- **Git:**
  - This is a shared repo. Don't push, force-push or rewrite history unless your human explicitly asks.
  - The default branch is `main`. Work on a feature branch unless your human says to commit to `main` directly.
- **When sources disagree:** code and data beat docs, the slides beat summaries, and meetings.md decisions beat proposals. Flag the conflict instead of picking silently.
- **Decisions:** when one is made, update meetings.md and the affected doc, and remind your human to update the team Google Doc.
- **Editing docs:** follow the conventions in [docs/README.md](docs/README.md):
  - the `_Last updated … Sources: …_` header;
  - a cited source for every fact;
  - keep the `(unverified)`, `(inference)` and `(team assumption)` markers.

  Most docs reflect 2026-10-20. meetings.md and interview-guide.md §2 and §5 were updated on 2026-10-30. Re-check external API and package versions before relying on them.
- **New course material** (e.g. lecture deck part 2): add it to `course-material/` with a `.txt` extraction made with the command in docs/README.md, then update the docs.
- **New slide decks:**
  - Put them in `presentations/` as `YYYY-MM-DD_<occasion>.pdf`, with a `.txt` made the same way.
  - Canva slides that are only images extract as empty pages. Describe them by hand in the `.txt`, in a line marked "[Image-only content, described by hand: …]".
- **Language:** English for code and docs. User-facing prompts must handle German (including Swiss German), French, Italian and English input.
