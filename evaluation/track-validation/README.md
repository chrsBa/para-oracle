# Track validation

Do the launches Para-Oracle proposes for a day match where pilots actually flew that day?

Every evening the agent answers fixed pilot questions about the next day, and its proposals are logged. After the day, the flights pilots logged (XContest, IGC files) are matched to launch sites, and the proposals are scored against them. This is an *external* check that complements the gold-standard evaluation; it does not replace it (see "Threats to validity").

Code: `app/backend/para_oracle/trackval/`. Tests: `app/backend/tests/test_trackval.py`.

## How to use it

### 1. One-time setup

1. Set up the backend as described in [app/README.md](../../app/README.md) (`uv sync`, `.env` with your model and key).
2. Check that it works, at no cost:
   ```bash
   cd app/backend
   PARA_MODEL=test uv run python -m para_oracle.trackval snapshot --query zentralschweiz
   ```
   It should print one line per query and write `proposals/<tomorrow>.jsonl`. **Delete that file afterwards**: test runs are not real data.
3. Run one real snapshot with your model (`uv run --env-file .env python -m para_oracle.trackval snapshot --query zentralschweiz`). Open the new line in `proposals/` and check:
   - `tool_called` is `true`: the agent searched with `find_launch_sites`. If it's `false`, the run won't be scored; the model ignored the tool and the prompt needs work.
   - `proposals` lists launches with ratings and windows, and `dropped_site_ids` is empty or short.

### 2. Every evening (day before): log the proposals

```bash
cd app/backend
uv run --env-file .env python -m para_oracle.trackval snapshot
```

- This asks every question in `queries.json` about tomorrow and appends the runs to `proposals/<tomorrow>.jsonl`.
- Run it at about the same time each day (e.g. 18:00), so all runs see a forecast of the same age.
- Use the same model, effort and prompt version for the whole series. Each run records them, so you can compare configurations later.
- Missed an evening? Run it the same morning with `--date <today>`. Never run it after the day: the forecast would then be the outcome.

### 3. The day after: collect the flights

**From XContest** (by hand; the code never contacts XContest):

1. In the browser, open the Swiss daily list for paragliders, e.g. <https://www.xcontest.org/switzerland/en/flights/daily-score-pg/>, and pick the date in the filter.
2. Wait until the flight table has loaded, then save the page: *File → Save Page As…*, format "Web Page, Complete" or "HTML only".
3. Save it as `evaluation/track-validation/raw/xcontest/<date>.html` (the folder is gitignored). If the list has several pages, save each one (`<date>-1.html`, `<date>-2.html`, …).
4. Read the files in:
   ```bash
   uv run python -m para_oracle.trackval ingest-xcontest ../../evaluation/track-validation/raw/xcontest/2026-11-22*.html
   ```
   It reports how many flights it read and how many it matched to a launch. If it finds **no flights** in a page that has some, the parser doesn't fit XContest's real HTML: tell the team and use the CSV route meanwhile.

**Or by CSV** (copied by hand from any list), saved as e.g. `raw/xcontest/2026-11-22.csv`:

```csv
date,time,launch,km,glider
2026-11-22,11:05,Pilatus Kulm,12.3,B
2026-11-22,12:40,Niederbauen,3.1,
```

`time` is Swiss local time; `km` and `glider` may be empty. Read it in with the same `ingest-xcontest` command.

**From IGC files** (pilots' own tracks, only with their consent): put them in `raw/igc/` and run `ingest-igc ../../evaluation/track-validation/raw/igc/*.igc`.

Re-importing the same page or file replaces those flights; nothing is counted twice.

### 4. Fix unmatched launch names

XContest names launches its own way ("Pilatus" where the poster says "Pilatus Kulm"), so some flights stay unmatched.

1. List them: `uv run python -m para_oracle.trackval unmatched`
2. Look up the right `site_id` (the id `find_launch_sites` uses, e.g. `pilatus/1-pilatus-kulm-2059-m`; the snapshot's `candidates` list shows them) and add the name to `site_aliases.json`:
   ```json
   { "xcontest": { "Pilatus": "pilatus/1-pilatus-kulm-2059-m" } }
   ```
   Only alias a name when you're sure which launch it is. Where several launches share a name, leave it unmatched.
3. Apply it: `uv run python -m para_oracle.trackval rematch`

### 5. Score

```bash
uv run python -m para_oracle.trackval compare --date 2026-11-22   # one day
uv run python -m para_oracle.trackval compare --all               # every logged day, plus the summary
```

- One line per run: how many candidates were flown, and precision, recall and hit@3 for the agent, the tool layer and the popularity baseline.
- Details per run go to `results/<date>.json`; means per configuration go to `results/summary.json`.
- "not scored, no observations that day" means no flights were imported for that day at all.
- Read `flown_but_not_tool_proposed` in the results file by hand: each entry is a launch pilots used although the rules turned it down.

### 6. Commit

Commit `proposals/`, `flights/`, `results/` and `site_aliases.json` to the branch regularly. Never commit `raw/`, and check `git status` before committing.

### Changing the questions

Edit `queries.json`: each entry has an `id` and a `text` with `{date}` where the target date goes. Keep the questions fixed once logging has started. A changed question is a new query: give it a new `id`, so its scores stay separate.

## Method

### Unit of evaluation

One **run** = one query × one target date × one agent configuration (model, effort, prompt version). A run has two layers, scored separately:

| Layer | What | Where it comes from |
|---|---|---|
| **Tool** | The launches `find_launch_sites` proposed, with `hours_that_fit` | Deterministic code: wind sector, wind and gust limits, rain, thunderstorm, cloud base, daylight |
| **Agent** | The launches the LLM then suggests to the pilot: rating, rank, flying window, reason | The structured answer (`ProposalSet`) the snapshot asks for |

The **candidates** of a run are all launches `find_launch_sites` checked in that run, proposed or not. Flights at other launches don't count for that run.

### Protocol

1. **Snapshot (day D−1, evening, e.g. 18:00).** For every query in `queries.json`, run the chat's own agent (same prompt, model, tools) on the question for day D. Log the run to `proposals/D.jsonl` (append-only). If the agent did not call `find_launch_sites` for D, the run is logged but not scored.
2. **Observe (day D+1 or later).** Collect the flights of day D (see "Flight sources") and store them in `flights/D.jsonl`, without pilot identities.
3. **Match.** Assign each flight a `site_id`, in this order: the team's alias table (`site_aliases.json`), takeoff coordinates (nearest launch within 400 m), then the launch name if exactly one launch fits it. Review unmatched names with `unmatched` and extend the alias table.
4. **Score.** `compare` writes `results/D.json` (per run) and `results/summary.json` (mean per configuration).

### Labels

- **Flown:** a candidate with at least `--min-flights` matched flights on D (default 1).
- **No observations:** a day with no flights at all, at any launch. The runs of that day are not scored, because an empty day can be missing data as easily as bad weather.

### Metrics (per run, then averaged per configuration)

| Metric | Definition |
|---|---|
| `precision` / `tool_precision` | Share of the launches the agent recommended / the tool proposed that were flown |
| `recall` / `tool_recall` | Share of the flown candidates the agent recommended / the tool proposed |
| `hit_at_1`, `hit_at_3` | Share of the agent's top 1 / top 3 that were flown |
| `spearman` | Rank correlation over all candidates between the agent's rating (recommended 3, marginal 2, not suggested or not recommended 1; insufficient_data left out) and flights per launch |
| `window_coverage` / `tool_window_coverage` | Share of the flights at proposed launches that took off inside the agent's window / an hour the tool said fits |
| `flown_but_not_tool_proposed` | Flown launches the rules turned down. Review each by hand: too strict a rule, a data error, or pilots flying in conditions outside the heuristics |
| `not_recommended_but_flown` | The same for the agent's explicit "not recommended" |

### Baselines

- **Popularity:** recommend the candidates with the most flights on all logged days *before* D (as many as the agent recommended, at least 3). If the agent can't beat this, it has only learned which sites are busy.
- **Tool layer:** the deterministic filter on its own. The agent layer should be at least as precise as the tool layer, otherwise the LLM adds nothing to the ranking.

### Hypotheses (course format, slides p. 78)

- H1: If the agent ranks launches from forecast wind, rain and cloud base, then its precision exceeds the popularity baseline, because popularity ignores the day's weather.
- H2: If the LLM ranks the tool's proposals, then its precision is at least the tool layer's, because it can weigh föhn warnings, cloud base and the pilot's limits, which the filter treats as pass or fail.
- H3: If the tool's wind sectors are read correctly, then fewer than 10 % of flown candidates appear in `flown_but_not_tool_proposed`, because pilots rarely launch in tailwind.

Set the success thresholds before looking at the results.

## Flight sources

| Source | How | Status |
|---|---|---|
| **XContest** | A team member opens the day's list (e.g. Switzerland daily score, filtered to the date) in a browser, saves the page into `raw/xcontest/` and runs `ingest-xcontest`. A hand-copied CSV (`date,time,launch[,km,glider]`) works too | XContest has no public API; its robots.txt disallows query URLs and track downloads, and the list is loaded by JavaScript. **The code never fetches XContest.** For anything automated, ask XContest for permission first |
| **IGC files** | Pilots' own track logs, shared with consent, into `raw/igc/`; `ingest-igc` finds takeoff from ground speed and matches by coordinates | Ready. Good for backtesting past days once the agent can be run "as of" a date |

**Check the XContest parser against a real saved page before trusting counts.** It looks for XContest's table classes (`a.plt`, `a.lau`, `td.km`) and falls back to column headers, but it has only been tested on a hand-written page.

## Privacy

- `raw/` is gitignored: saved pages and IGC files hold pilot names.
- Stored flights keep date, takeoff time, launch, distance, duration and glider class. Pilot names are read only to build a hash (`flight_id`) and are never written.
- Commit only `flights/`, `proposals/` and `results/`, never `raw/`. XContest says uploaded tracks become public, but we still store only what the scores need.

## Threats to validity

- **One-sided signal.** Flights show a launch was flyable. No flights does not show it wasn't: weekday, closed lifts (Nov–Dec!), pilots who don't upload, small sites. Precision is therefore a lower bound; read recall with care.
- **Flown is not safe.** Pilots fly in marginal conditions, and two interviewees called "watching other pilots" a trap. This method scores agreement with the crowd, not safety. Keep the expert gold standard as the primary evaluation.
- **Sample bias.** XContest uploads lean towards XC pilots; our target users (newly licensed, hike & fly) upload less.
- **Season.** Few flyable days between now and the final presentation (11.12). Start logging immediately; backtest past summer days with IGC files once the agent's tools can be pinned to a past date.
- **Name matching.** XContest launch names differ from the SHV poster names. Unmatched flights are lost to the scores until someone adds aliases.
- **Bad coordinates in sites.json** (e.g. Lenk, Parusciana) are never matched by position.

## Command reference

All commands run from `app/backend` as `uv run [--env-file .env] python -m para_oracle.trackval <command>`. Add `--help` to any command for its options.

| Command | What it does | Needs `--env-file .env` |
|---|---|---|
| `snapshot [--date D] [--query ID]` | Asks the agent each question in `queries.json` for day D (default: tomorrow) and logs the runs | Yes (model, key) |
| `ingest-xcontest FILE...` | Reads saved XContest pages (`.html`) or hand-copied `.csv` files and stores the matched flights | No |
| `ingest-igc FILE...` | Reads IGC track files and stores the matched flights | No |
| `unmatched` | Lists launch names that match no launch, most frequent first | No |
| `rematch` | Matches all stored flights again, e.g. after editing `site_aliases.json` | No |
| `compare --date D` / `compare --all` | Scores the runs against the flights; `--min-flights N` sets how many flights make a launch "flown" | No |

## Layout

| Path | What |
|---|---|
| `queries.json` | The fixed pilot questions; `{date}` becomes the target date |
| `site_aliases.json` | XContest launch name → `site_id` |
| `proposals/<date>.jsonl` | One logged run per line (append-only) |
| `flights/<date>.jsonl` | Matched flights of that day, no pilot identities |
| `results/<date>.json`, `results/summary.json` | Scores |
| `raw/` | Saved XContest pages and IGC files (gitignored) |
