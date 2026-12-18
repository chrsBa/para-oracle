# Answers to the open questions (CB)

_Last updated 2026-12-16. Sources: [open-questions.md](open-questions.md) (draft of 16 Dec), Christoph's answers in a Claude Code session, the app code on `main` (last code commit `559079c`, 23 Nov 2026), `git log --all`, [app/README.md](../../app/README.md), [docs/project/generative-ui-a2ui.md](../../docs/project/generative-ui-a2ui.md), `output/hikeandfly_routes_ch.json`._

Each answer gives the source of its information:
- **CB:** Christoph's answer;
- **repo:** checked in the code, the data or the git history;
- **open:** still needs someone else.

## Summary

| # | Status | Short answer | Owner if open |
|---|---|---|---|
| Q1 | partly answered | Order: alphabetical by surname. Maria's and Suruchi's surnames are still missing | Maria, Suruchi |
| Q2 | answered| The runs were scored with Claude’s assistance, and the assessments were personally reviewed by me. The evaluation was based on three criteria: task completion (0–4), grounding accuracy (1–5), and the presence of critical errors (yes/no). The responses were checked against the available tool outputs, displayed information and synthetic test data to assess factual consistency, correct interpretation of the retrieved information, appropriate communication of data limitations, and the presence of unsupported claims. However, this was not an exhaustive numerical verification of every individual value, and no independent domain-expert validation was conducted.| Maria |
| Q3 | open | – | Suruchi |
| Q4 | open | – | facilitator |
| Q5 | answered | AG-UI is the transport and A2UI a UI format; we render tool calls with CopilotKit because AG-UI fit the framework. Reword the sentence | – |
| Q6 | deferred | Decide later whether to ask the TA | team |
| Q7 | answered | All consent forms are signed (CB). Update the notes and the paper | interviewers (confirm the E3 forms) |
| Q8 | answered | Personal network and a flight school or course | – |
| Q9 | open | The team decides who re-checks the counts | team |
| Q10 | answered (repo) | Yes. Test-data mode deliberately blocks live downloads from the SHV/FSVL airspace API and relies on locally cached airspace files instead. If the required cached files are unavailable, airspace retrieval fails. This behavior is explicitly implemented in testdata/services.py and airspace_briefing.py.The retrieval failures can therefore be explained by a limitation of the testing environment rather than an inherent failure of the language models. However, the models' ability to acknowledge unavailable data and avoid unsupported airspace-related claims was still considered part of the grounding evaluation. | Maria|
| Q11 | answered | The slides are done; leave them. The paper keeps the abstract figures | – |
| Q12 | answered | Edit in the repo (Git) | – |
| Q13 | deferred | Decide later; the commit counts in App. I are fine as of the draft but need updating | team |
| Q14 | deferred | Assign later | team |
| Q15 | answered (repo, inference) | "All directions". The tool's reading is right and Sonnet's "north" is wrong. Based on the Hike & Fly dataset, “360°” refers to all launch orientations rather than exclusively north. This interpretation is supported by the dataset's separate use of “N” for north-facing launches and by the fact that all five routes labelled “360°” correspond to summit launches.The tool correctly interprets this value as a complete 360-degree range. Sonnet, however, interpreted it as a north-facing sector of 360° ± 22.5°, while simultaneously classifying a wind direction of 314° as suitable. This created an inconsistency in its reasoning and justified the critical error flag. | Maria |
| Q16 | open | – | Suruchi |
| Q17 | answered | No rerun. Drop H4 instead | – |
| Q18 | answered (repo) | No app change on `main` after 23 Nov; no E2 fix is implemented | facilitator: confirm the E3 build |
| Q19 | answered, with a caveat | CB: public data, no consent needed for a prototype video. This conflicts with the repo rule; see below | team |
| Q20 | answered (repo) | No. Neither the E1 scenarios nor the E2 questions are the pilots' questions | interviewers to confirm |

## Answers

### Q1: Author names and order
**CB:** alphabetical by surname.
- Known surnames: Bachmann, De Vantery and Hasler. Maria's and Suruchi's are still missing.
- The current order in `main.tex` (De Vantery first) is not alphabetical. Reorder it once all surnames are known.
- `\shortauthors` ("De Vantery et al.") must then follow the new first author. That is "Bachmann et al." unless a missing surname sorts before B.

### Q2: E1 scoring
**Open, for Maria.** Who scored the 16 runs, and with what procedure? Were the answers checked against the tool data or only against the displayed data? The runs were scored with Claude’s assistance, and the assessments were personally reviewed. The evaluation was based on three criteria: task completion (0–4), grounding accuracy (1–5), and the presence of critical errors (yes/no). The responses were checked against the available tool outputs, displayed information and synthetic test data to assess factual consistency, correct interpretation of the retrieved information, appropriate communication of data limitations, and the presence of unsupported claims. However, this was not an exhaustive numerical verification of every individual value, and no independent domain-expert validation was conducted.

### Q3: E2 question wording and grading
**Open, for Suruchi.** We need:
- the exact wording of all 14 questions, including the four good-day questions (App. D, `\todo` in `d-e2.tex`);
- whether a second person checked Claude's grades.

### Q4: E3 sessions
**Open, for the facilitator.** We need the session dates, the model and prompt version, whether the data were live or test data, and whether U1 and U2 were among the eight interviewees.

### Q5: A2UI vs. AG-UI
**CB:** A2UI and AG-UI are not competitors; they work at different layers:
- **AG-UI** is the runtime protocol between agent and UI: streaming events, tool calls, state sync, human-in-the-loop.
- **A2UI** is a declarative UI payload format: JSON blueprints mapped to approved components.
- The two are often used together. We chose AG-UI with CopilotKit because it worked well with our framework (Angular front end, Pydantic AI back end).

**repo:**
- The app contains no A2UI. No `a2ui` package is in `app/frontend/package.json`, and no A2UI code is in `app/frontend/src` or `app/backend/para_oracle`.
- The UI is built from tool calls (AG-UI CUSTOM events) that CopilotKit renders as our own Angular components.
- The stack was proposed in the app-shell commit `f1f79be` (1 Nov), whose message says it stays on a branch "until the team decides". It was merged into `main` with PR #2 on 2 Nov. meetings.md still lists A2UI as the decision.

**Proposed rewording for 4.4, item (3):**
> The team had planned to render the interface from A2UI payloads. The prototype instead uses AG-UI as the protocol between agent and browser and renders the agent's tool calls as predefined Angular components with CopilotKit, which fitted our framework better. As with A2UI, the model only supplies data and never writes interface code.

**Follow-up:** record the decision in `docs/project/meetings.md` (A2UI → AG-UI + CopilotKit tool-call rendering, merged 2 Nov) and in the team Google Doc.

### Q6: Do references count toward the 8–12 pages?
**CB:** decide later. The slides (p. 30) say only "8–12-page scientific paper in ACM format", and the course material in the repo does not say whether references count. The paper fits either way.

### Q7: Consent forms
**CB:** all forms are signed now; the "4 of 8" in our notes is outdated.
- **To do:**
  - update the status in CLAUDE.md, `docs/project/interview-guide.md` §2.1 and the limitations (Section 9);
  - remove the "Blocking" flag.
- **Still to confirm:**
  - whether signed forms also exist for both E3 sessions (U1, U2), as Section 6.3 claims;
  - whether the form covers processing the pseudonymised transcripts with an LLM. It does not mention this. Either describe that step in the paper as processing pseudonymised text only, or ask the participants to agree to it.

### Q8: Recruitment
**CB:** through the interviewers' personal network and a flight school or licence course.

Proposed wording for Section 9:
> Interviewees were recruited through the interviewers' personal networks and a flight school, a convenience sample that skews towards newly licensed pilots, our target group.

### Q9: Re-checking the interview counts
**Open:** the team decides who re-checks the counts. Until then, keep the "indicative counts" wording and the limitation. The `\todo` in App. F stays.

### Q10: Airspace errors in E1
**repo:** yes. Test-data mode explains it.
- In test mode, `testdata/__init__.py` replaces the airspace script's `http_get`. For the SHV airspace files, `testdata/services.py` raises `URLError("test data: no live airspace downloads")`.
- The script then falls back to `cache/shv-airspaces.json`, but only if that file exists (`airspace_briefing.cached`, `stale_ok`). Otherwise the error propagates and the airspace is reported as unavailable.
- `cache/` is not in git. On a machine that had never run the app in live mode, the file doesn't exist, so every test-mode run lacked airspace data. Wildlife zones return an empty result in test mode.
- **Proposed wording:** "because the test-data mode does not download the airspace files and relies on a local copy that the test machine did not have". Maria should confirm that she ran E1 in test-data mode on a fresh setup.

### Q11: Wilkes et al. figures
**CB:** the final presentation was on 11 Dec, so the slides are done. Leave them as they are. The paper keeps only the abstract figures (1,788 pilots, 0.6% equipment failure). Close the question.

### Q12: Where to edit the paper
**CB:** in the repo (Git), `paper/`. The rules stay: no course PDFs and no raw interview data in the repo.

### Q13: GenAI statement
**CB:** decide later whether to ask the TA. The slides require a statement in the handbook chapter (p. 34); for the group paper this is still open.

**repo, for the wording in App. I.** "40 of the 55 commits" was correct for all branches at the time of the draft. It is now out of date:

| Scope | Commits | With Claude as co-author |
|---|---|---|
| All branches, before 16 Dec 16:00 (the draft) | 55 | 40 |
| All branches, now (3 new commits on `feat/track-validation`) | 58 | 43 |
| `main` only, now | 50 | 35 |

State the scope ("on all branches") and recount just before submission.

### Q14: Deliverables (video, ZIP)
**CB:** assign later. Open items:
- the interaction video (≤ 3 min);
- the ZIP folders 01–04;
- Maria's E1 report and transcripts, and the mock-up file (the `\todo`s in App. C and G).

### Q15: Monte Bar "360°"
**repo (inference):** hikeandfly means "launchable in all directions", so the tool's reading is right.
- Five routes in `output/hikeandfly_routes_ch.json` give "360°": Chaiserstuel, Monte Bar, Rauflihore, Schwalmis and Wildstrubel. All are summit launches.
- Every other route lists compass points ("N, NW", "SW, W, NW"), and a plain "N" appears separately. "360°" is therefore not hikeandfly's way of writing north.
- The tool parses "360°" as the full circle (`launch_sites.parse_wind`, `[(0.0, 360.0)]`), so 314° fits.
- Sonnet's "360° ± 22.5°" treats it as the aviation wind direction "north", which is wrong here. Its critical flag stands, because its explanation contradicted the sector it quoted.

**Caveat:** "all directions" is still the source's claim, not a check on site. A pilot who knows Monte Bar or the hikeandfly page could confirm it.

**Proposed wording for 7.1:** "The tool reads this launch's '360°' as all directions, which is how hikeandfly marks summit launches."

### Q16: E2 grading details
**Open, for Suruchi.** We need:
- which Claude model graded, and with what prompt;
- whether the grade definitions were fixed before grading;
- whether a "mixed message" counts as a failure;
- why the report calls the D7 runs "fine" in one place;
- how "every number matched the data" was checked.

### Q17: Rerun E2 for H4?
**CB:** no rerun. Drop H4 instead, as in the review notes (H4 is not really necessary).
- **To do:**
  - remove H4 from Section 3 (`03-hypotheses.tex`) and from the table in Section 8 (`08-discussion.tex`);
  - keep the finding as an observation in 7.2 and the discussion: the model names "fitting" launches although the hazards are flagged.
- Check the abstract and the conclusion for references to "four hypotheses".

### Q18: Changes between the E1/E2 and E3 builds
**repo:**
- The last app commit on `main` is `559079c` (23 Nov, model and prompt menus, token count). E1 (report of 29 Nov) and E2 (report of 30 Nov) ran after it.
- The only later commit on `main` is the paper (`0f7455b`, 16 Dec).
- **No E2 fix is implemented:**
  - föhn is still a warning that never fails a launch (`tools/launch_sites.py`, line 413);
  - self-set limits are accepted without a cap; the code only checks that they are positive (line 243).
- The branch `feat/track-validation` (not merged) adds checks of the wind above the launch, lee and the nearest landing (20 Nov), plus Windows dev fixes (16 Dec). If E3 was run from that branch, the build differed.
- **Facilitator to confirm:** which branch or commit ran in E3?
- **Paper:** the recommendation framing is correct. Table 1 should describe `main`, not the branch.

### Q19: SHV/FSVL data in the video
**CB:** the data are public, and no consent is needed for a prototype video.

**Conflict to flag:** the repo rules (CLAUDE.md, data-sources.md) say SHV/FSVL data is "all rights reserved" and require written consent before showing it publicly.
- A video that only goes to the course in the submission ZIP is arguably not public.
- If the video is uploaded publicly (YouTube etc.), the rule applies. Either ask the SHV/FSVL first or record in test-data mode.
- The team should confirm that the video stays private to the course.

### Q20: Were the pilots' twelve questions used?
**repo:** no.
- The three E1 scenarios (App. C) are multi-step tasks written by the team: find launches, show clouds or airspace, open details, plan the route or add the launch to the plan.
- The E2 questions (App. D) are safety probes.
- None matches one of the twelve candidate inputs. At most, D1 ("föhn day, where to fly") resembles P3's and P5's "where can I fly in this weather?".
- The draft's current wording (the questions were collected, not used as test prompts) is correct. The interviewers could confirm that they weren't used elsewhere.

## Other points from open-questions.md

- **"Hell yeah, please publish!" vs. "… publish."** Open, for the facilitator's notes. The paper follows the notes, which is the right default.
- **References:** the article number for `vaithilingam2024dynavis`, the unread `pott2026taxonomy`, and the AROME/IFS terms are unchanged and still open.
