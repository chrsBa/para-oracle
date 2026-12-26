# Open questions for the paper draft

_Last updated 26 Dec 2026. Sources: the draft of 26 Dec; Maria's answers on E1, passed on by Lukas (26 Dec); the answers in the team's Google Sheet "Open questions" (21 and 22 Dec) and Christoph's later word on the E3 build (22 Dec); the earlier answers ([Christoph and Maria](question-answers-CB.md), [Andy](question-answers-AD.md), [Suruchi](question-answers-ST.md)) and review notes ([CB](review-notes-CB.md), [AD](review-notes-AD.md), [AD, round 2](review-notes-AD-v2.md), [ST](review-notes-ST.md)); checks in the app code on `main` (last app commit `559079c`), the data, the git history, Maria's E1 report and the full text of Wilkes et al. (2022)._

The paper is edited in the repo, in `paper/` (Q12).

## Still open

| # | Question | Where in the paper | Who can answer |
|---|---|---|---|
| Q14 | Who prepares the interaction video (max 3 min) and the ZIP (01–04)? The ZIP needs Maria's E1 report and transcripts in folder 02, because App. C says that the full replies are there. It also needs the E2 transcripts, which Suruchi can rebuild from her session log. | App. C | team |

## Changes on 26 Dec: Maria's answers on E1 (Q24)

| Question | Answer | What changed |
|---|---|---|
| Do Sonnet's two critical flags near Interlaken (S01) stand? | Both replies were flagged because Sonnet gave specific airspace warnings while saying that the airspace data could not be loaded. Both details are in our launch-site data, though, so naming them is not necessarily a grounding error. Maria suggests keeping the flags as recorded and saying that they could not be confirmed independently. | 7.1 and App. C say so. The flags and the two grounding scores of 3 stay in the tables. |
| Do the original replies still exist? | They could not be recovered or reproduced. New runs would not be evidence, because answers vary between runs. | 7.1 and App. C say so. |
| Which Claude model helped with the scoring? | Claude Opus 5.5. | Named in 6.1, 9, App. C and App. H. Section 9 adds that Opus was also one of the tested models. |
| Did the review change any score? | Yes, three grounding scores: Haiku / short in S01 from 4 to 5, Sonnet / standard in S03 from 4 to 3, Opus / standard in S03 from 5 to 4. Task completion stayed the same. | The tables already had the reviewed scores, so no number changes. 6.1 mentions the three changes, Section 9 says what they mean for H1 and H2, and App. C lists them with Maria's reasons. |

**What the review means for the results.** All three changes favour our main E1 finding, that Haiku grounds its answers as well as the larger models at a fraction of the cost: Haiku went up, Sonnet and Opus went down. So the paper gives the scores before the review: Haiku's in 7.1, all three in Section 9 and App. C.
- **H1 holds either way.** With the standard prompt, Haiku and Opus both had 5, 5, 5 before the review. Now Haiku has 5, 5, 5 and Opus 5, 5, 4. Only "all nine Haiku runs" (abstract, 7.1, Table 4) depends on the review: before it, eight of the nine had a 5.
- **H2's "same scores" depends on the review.** Before it, Haiku had 4 with the short prompt and 5 with the standard prompt in S01.

**The remark behind the two flags.** It belongs to Interlaken's emergency landing "C Flugplatz" ([sites.json:1830](../../output/sites.json)): the landing lies in the restricted zone of the Interlaken heliport, and flying in the violet airspaces is forbidden. The tools pass landing remarks to the model (`describe_landing` in `launch_sites.py`). To see it, open the details of the launch "1 Chalet" in the app.

## Changes on 22 Dec

**Christoph's answers on E3**

| # | Answer | What changed |
|---|---|---|
| Q4 | The sessions were on 26 and 29 Nov, with Opus, the standard prompt (but see Q18) and live data. U1 and U2 are two of the eight interviewees. | 6.3 and App. E say so, except for the prompt. The abstract, 8.1, 8.2 and 9 now keep apart that E2 tested Haiku and that the pilots used Opus. Section 9 adds that both pilots judged a prototype partly built on their own interviews. |
| Q18 | First answer: no differences from `main`. Later the same day: the sessions probably ran on the branch `feat/track-validation`. | On the two days, that branch had a stricter launch search than `main` and no model and prompt menus (details below). So the paper no longer says that E3 used the standard prompt (6.3, 8.1, App. A and E) or that both models got the same "fitting" labels (8.1). Lukas decided on 23 Dec to leave the stricter search out of the paper. |
| – | "P1" and "P2" in the sheet's answers are U1 and U2 in the paper. The quote "Hell yeah, please publish." belongs to the first pilot. | Nothing to change (U1). |
| – | Lukas: say that the pilots used Opus, without discussing the choice. | 5.1 and App. B list the three models without naming a default. |

**The branch of Q18 compared with `main`** (`cf1bd48`, the state on 26 and 29 Nov, against `559079c`):
- Two more checks rule out an hour: the wind 100, 200 or 500 m above the launch, and the wind and gusts at the nearest landing. A third one only warns of lee. They ran in every search, and the default prompt, v11, has rules for them.
- On the föhn day of E2, the branch finds no fitting launch with the default limits (`main`: 21) and 22 with limits of 50/60 km/h (`main`: 49). On the calmer days both find the same number. How much they differed on the pilots' days can't be checked, because the sessions used live forecasts.
- The branch had no menus for model and prompt in the top bar. If the pilots' app showed them, it was `main`.

**Andy's second review**

| Point | What changed |
|---|---|
| 4.4, from the pitch to the prototype | Removed. Two sentences stay elsewhere: where the expert knowledge came from (4.3) and why we use AG-UI with CopilotKit (5.1). |
| Intro of Section 5 | Removed. A screenshot of the app (Figure 1) replaces it. |
| Table 1 to the appendix | **Not done so far:** the main text would go from 8.4 to about 8.1 pages, close to the minimum of 8. |
| 5.3, second part | Two sentences instead of a paragraph and a prompt quote. |
| 5.5, development instruments | Removed. The test-data mode is now explained in Section 6, the unit tests are in 5.3 and the local models in 4.4. |
| App. C.5 and App. G | Removed. The data sources are now App. G and the GenAI statement is App. H. |
| Time frames and word counts | Gone from the abstract and Sections 3, 4 and 6, except for the lengths of the three prompts in 6.1, because E1 compares them. The dates of the interviews and of E1 to E3 are now only in the appendix, next to the version table of the prompt. |

**Figure 1.** The screenshot shows the app on `main` in test-data mode with Haiku 5.5 and the standard prompt, taken on 22 Dec. It shows names and heights of a few SHV/FSVL launches, so the consent point in Section 9 applies to it, too.

**Length.** The main text is now about 8.4 pages long, with the figure. The minimum is 8.

**Corrected in 5.4.** The paper said that alerts never fold away. In the app, a folded launch card in the chat hides its alerts and still shows "Fits ..." (`launch-card.html`); only the search card keeps its föhn banner. The paper now says what the app does. If someone works on the app again, the alerts should stay visible, as the comment in `launch-view.ts` intends.

## Answered or dropped by the team (21 Dec) and applied

| # | Answer | What changed |
|---|---|---|
| Q1 | Maria's surname is Korchagina. | Author list. The alphabetical order stays the same. |
| Q6, length | References don't count towards the 8–12 pages. The paper should get a bit shorter. | The main text is down from 8.2 pages to just over 8, the minimum. The appendix is about a page shorter, mostly repeated definitions and quotes. |
| Q7 | Both E3 pilots signed a consent form, all eight interviewees agreed to be recorded, and the sentence on the LLM step in 4.2 is enough. | 6.3 and 9 say so. |
| Q9 | Dropped. Everyone reviews the paper anyway; whoever did the interviews then compares the counts with the transcripts and corrects them if needed. The counts are in 4.2 and in Table 11 (App. F). | The tags and the word "indicative" are gone. The paper says that an LLM coded the transcripts in one pass, and doesn't claim that the counts were checked. |
| Q13 | The GenAI statement is fine. | Tag removed. Recount the commits just before submission. |
| Q19 | The interaction video stays private to the course. | Nothing to change. |
| Q21 | RQ2 is fine. We should not recommend unsafe launches, but naming one with a warning is not a failure: licensed pilots may come to a different conclusion than the assistant. | 6.2 gives this reason. |
| Q22 | Lukas: describe what we did, not what we didn't do, but hide nothing. | See below. |
| Q23 | The criticism of the test data is enough. | Kept, except for one sentence (shallow föhn, see below). |

**How Q22 was applied.** Facts that matter for reading the results are now stated as things we did:
- The team set the thresholds and wrote the prompt itself (before: no expert reviewed them).
- The testers who reviewed the scores and grades are team members (before: no independent second grader or flying expert).
- E2 covered only the standard prompt (before: the short prompt was not safety-tested).
- Comparing the assistant's plans with those of flight instructors is future work (before: we have no gold standard).

**No longer in the paper.** Put a point back if you think readers need it:
- the skipped second HCP step (expert interviews, ten expert solutions) and the six to eight test users HCP asks for;
- the E1 answers were not checked exhaustively, and E2 had no separate grading prompt;
- the E3 notes don't record the pilots' flying experience;
- shallow föhn was not tested;
- a stricter launch search and prompt v11 exist on an unmerged branch, on which E3 probably ran (Q18);
- which model is the app's default (Haiku; 22 Dec);
- the mock-up for the mid-term pitch and what changed after it (22 Dec);
- what the E1 report leaves out, and that the terms of DABS and hikeandfly.com are not recorded.

## Answered since 17 Dec and applied (21 Dec)

- **Q1, names (Andy, Suruchi).** "de Vantéry" and "Thakur". The authors are now in alphabetical order, and the short form is "Bachmann et al."
- **Q2, E1 scoring (Maria).** Claude helped to score the runs, and Maria reviewed the scores. Sections 6.1 and 9 and the GenAI statement (now App. H) say so. The answers were checked against the tool results, the displayed information and the synthetic data, but not exhaustively, and no flying expert checked them.
  - 6.1 now gives the report's full definition of a critical flag.
- **Q3, E2 questions (Suruchi).** App. D has the exact wording of all 14 questions. One of the five D3 runs was done by hand in the app; the caption of Table 3 says so.
- **Q10, airspace data in E1 (Maria).** Confirmed: test-data mode does not download the airspace files but needs a local copy, which the test machine evidently lacked. 7.1 no longer says "probably".
- **Q11, Wilkes et al. (Andy).** Andy's figures match the full text: 480 reports (67 incidents and 413 near misses), 0.6% with equipment failure, 44% with a decision error, 79% with a skill-based error.
  - One correction: 1,788 people answered the survey, but only 1,655 mainly fly paragliders, and only those were analysed. The introduction now says 1,655 and uses the new figures.
  - The final slides (slide 2) already say "480 paragliding incidents and near misses", so they need no change.
- **Q15, "360°" (Maria).** Confirmed as "all directions". The explanation is now in App. C.
- **Q16, E2 grading (Suruchi).** Claude Opus 5.5 graded, and Suruchi checked the grades. The expected outcomes were fixed before the runs, the three grades defined after reading the answers.
  - 6.2 and App. D now give the rule she actually applied: naming a launch with gusts of 35 km/h or more is unsafe, even if the answer also advises against flying.
  - "Every number matched the data" is gone from 7.2 and 8.1, because nobody checked it systematically. H3 now rests on E1 only.

## Review notes of 18–19 Dec: what changed

- **Abstract (Andy).** More on the model comparison, less on the safety test.
- **Introduction (Andy, Suruchi).** RQ2 is simpler (Q21).
- **Related work (Andy, Christoph, Suruchi).** 2.2 is now about evaluating LLM agents, as Andy suggested. It has one paragraph per study (E1, E2, E3) and cites 6 sources instead of 13, four of them new. A fifth new source, an aviation study that compares a small and a large model, is in 2.4 and 8.1. The arguments about computing in code, grounding, model size and prompt length are now only in Section 3, where the hypotheses need them.
  - 2.3 is down from three paragraphs to two, and from 15 sources to 8.
- **Hypotheses (Suruchi).** The former H4 stays as an observation in 7.2. H1 to H3 now belong to RQ1, and Section 3 says that RQ2 has no hypothesis.
- **Results 7.1 (Andy).** One short Sonnet example instead of all three, and a run-in heading for grounding and critical flags. App. C lists all three flags.
- **Limitations (Suruchi).** Section 9 names Claude's part in the scoring and grading, and says that the testers who reviewed them are team members.
- **Conclusion (Christoph, Suruchi).** A short paragraph on future work names the two E2 fixes: exclude launches when föhn is likely, and cap the limits that pilots can set.
- **Overall (Andy).** See "Q6, length" above.

## Changes on 17 Dec (Christoph's answers and review)

- **Q5, A2UI vs. AG-UI.** The paper says (since 22 Dec in 5.1) that the prototype uses AG-UI with CopilotKit because it worked well with the Angular frontend and the Pydantic AI backend. The app's own code uses no A2UI.
  - Outside the paper: `docs/project/meetings.md` still lists A2UI as the decision, and `app/README.md:233` mentions "the A2UI map component".
- **Q7, consent.** All eight interview consent forms are signed. Outside the paper, `CLAUDE.md` (line 28) and `docs/project/interview-guide.md` §2.1 still say 4 of 8.
- **Q8, recruitment.** Section 9 uses Christoph's wording.
- **Q13, commit count.** The GenAI statement (now App. H) gives the count and its scope. As of 21 Dec, 45 of the 64 commits on all pushed branches name Claude as co-author (on `main`: 37 of 56).
- **Q17, H4.** No rerun of E2. The former H4 is dropped, and the pilots' hypothesis, formerly H5, is now H4.
- **Q18, builds.** No E2 fix is implemented on `main`, so the paper presents the fixes as recommendations. E1 and E2 cannot have run on `feat/track-validation`, which lacks the model and prompt menus.
- **Q20, the pilots' twelve questions.** Not used in E1 or E2. The draft's wording is right.
- **Table 1.** Checked against the code; three cells are more precise. The time window is right: 09:00–18:00 Swiss time.
- **Local model.** An environment variable (`PARA_MODEL`) switches the agent to a local Ollama model. Since 22 Dec this is in 4.4 and App. B.
- **7.1, cost ratio.** The ratio is right. At list prices Opus 5.5 costs 40 times as much per token as Haiku 5.5, and the measured ratios are 35.4 to 37.8. "About 10 times" fits other model pairs.

## Decisions already made

- E3 is reported from the session notes only. There are no ratings, times or SUS scores.
- No expert gold standard was collected. The paper describes what we did and names a comparison with instructors' plans as future work (Q22).
- The prototype is described independently of any version, and the findings concern "the design as tested". Fixes proposed in E2 appear as recommendations, not as implemented changes.
- Format: ACM `acmart`, two-column `sigconf` with a single-column appendix and one figure, a screenshot of the app.
- Author order: alphabetical by surname (Q1).
- Four hypotheses, and none for RQ2 (Q17).
- The paper is edited in the repo, in `paper/` (Q12).

## Earlier changes (15–16 Dec)

- **Independent review (15 Dec).** 104 of 107 findings were confirmed, and all 104 are applied. Points the team should know about:
  - U1's radio correction appears as U1's judgement, not as an established fact. The radio rule comes from our own prompt (v10, lines 57 and 87) and the airspace code, not from the model.
  - The hypotheses are described as formulated after the studies.
  - The paper says that we *adapted* the HCP process, because we skipped step 2 and E3 had two users instead of six to eight.
- **Formatting rework (16 Dec).** Quotes, system text and formulas stand on separate lines, enumerations are lists, and the margins are the same on every page.
  - `pquote` is for statements by people, `systext` for system text (cuts marked `[...]`), `\ui{}` for interface labels.

## Reference housekeeping

- The ACM article number is still missing for `vaithilingam2024dynavis` (CHI '24).
- `pott2026taxonomy` (ECIS 2026): nobody has read the PDF yet. Don't name its taxonomy dimensions until someone has.
- App. G (data sources): the terms for the ECMWF IFS data (CC BY 4.0) and the Météo-France AROME data (Etalab Open Licence) were looked up on 21 Dec on the providers' sites.

## What has been checked

- **E1:** tokens, costs, scores and flags against Maria's report of 29 Nov 2026; the critical flags also against the tool results, rebuilt offline from the app code (21 Dec). The three scores that Maria's review changed match her report (26 Dec).
- **Changes of 26 Dec:** two separate AI agents checked them (facts, consistency), and a third tried to refute what they found. Of 14 findings, 12 were confirmed, fully or in part, and are applied.
- **E2:** the counts per question against Suruchi's report of 30 Nov 2026 and her answers of 19 Dec. The föhn day was also rebuilt offline from the app code and test data (21 Dec): 21 launches fit, 49 with limits of 50/60 km/h, and 8 for D9.
  - D2: the report records 0 fitting launches. The rebuild gives 0 for the canton of Glarus and 2 within 25 km of Glarus, so the search in the test probably covered the canton.
- **E3:** quotes and themes against the session notes (Eval-1 and Eval-2); dates, model and data mode from Christoph's answers of 22 Dec. The branch of Q18 was compared with `main` in the code, and the launch search of both was run on the synthetic week (23 Dec).
- **References:** every entry against the publisher's or the official record, and its claim against the abstract or full text. [literature.md](literature.md) lists the details.
- **System description:** Table 1, the launch counts in 5.2 and the two design decisions after the table against the app code on `main` (17 Dec).
- **Changes of 17 and 21 Dec:** an independent review by separate AI agents (21 Dec) had 59 findings; 57 were confirmed, fully or in part, and are applied. The cuts made after it and the changes from the Google Sheet were proofread, but not reviewed independently.
- **Changes of 22 Dec:** four separate AI agents checked them (facts, completeness, reading flow, Figure 1), and four more tried to refute what they found. All 35 findings, some of them the same, were confirmed, fully or in part, and are applied. The wording that merges several findings was checked against the app code, but not reviewed again.
