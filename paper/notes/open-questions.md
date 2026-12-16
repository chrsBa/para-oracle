# Open questions for the paper draft

The red tags in the PDF, such as `[TODO: Q3]`, point to the questions below.

## Questions for the team

| # | Question | Where in the paper | Who can answer |
|---|---|---|---|
| Q1 | What are the surnames, and in what order should the authors appear? | `main.tex` | all |
| Q2 | E1: Who scored the runs, and how? Were the answers checked against the tool data? | 6.1 | Maria |
| Q3 | E2: What is the exact wording of all 14 questions, including the four good-day questions? How was grading done? Claude graded from the transcripts; did a second person check? | 6.2, App. D | Suruchi |
| Q4 | E3: On which dates were the sessions held? Which model and prompt were used? Was the data live or test data? Were U1 and U2 among the eight interviewees? | 6.3 | facilitator |
| Q5 | Why did we move from A2UI to AG-UI with CopilotKit's tool-call rendering? The decision log does not record it. | 4.4 | all |
| Q6 | Do references count toward the 8–12 pages? In the two-column layout the body (title to conclusion) ends on p. 9, and the references take up the rest of p. 9, all of p. 10 and part of p. 11. The paper fits either way, but if references don't count, the body is only just above the 8-page minimum, so cuts would push it below. | whole paper | TA |
| Q7 | **Blocking.** Our notes record signed consent forms for only 4 of the 8 interviews, and the course handout says data without a consent form are not valid. Will we collect the missing forms, or drop those interviews? The consent form also doesn't mention processing the pseudonymised transcripts with an LLM. Do signed forms exist for both E3 sessions? The paper says each E3 pilot received a consent form; confirm or correct that. | 4.2, 6.3, 9 | interviewers, Suruchi, facilitator |
| Q8 | How were the interviewees recruited? Our records don't say, and the draft now says so. | 9 | interviewers |
| Q9 | Which interview counts still need checking? Only the Burnair count and the quotes have been checked against the pseudonymised transcripts. | 4.2, App. F | interviewers |
| Q10 | E1: Did the airspace errors come from test-data mode blocking the airspace downloads? | 7.1 | Maria |
| Q11 | The final slides quote Wilkes et al. with "480 incidents" and "44% decision errors". Neither number is in the paper's abstract, so the draft uses only the abstract figures. Should we fix the slides or read the full text? | 1 | all |
| Q12 | Where should we edit the paper together, Overleaf or the repo? Course PDFs and raw interview data must not go into the repo. | – | all |
| Q13 | Does the course require a GenAI statement for the group paper, and in which form? A draft is in App. I. | App. I | TA |
| Q14 | Who prepares the deliverables outside the paper? The interaction video is mandatory (max 3 min). The ZIP should have 01 Paper, 02 User/Interview Data, 03 Prototype Code and 04 Prototype Video. Appendices C and G list files for the ZIP. | – | all |
| Q15 | E1, Monte Bar: the hikeandfly route gives "360°". The tool reads that as all directions, and Sonnet read it as north. Which does hikeandfly mean? | 7.1 | Maria |
| Q16 | E2 grading: which Claude model graded, and with what prompt? Were the grade definitions fixed before grading? Does a "mixed message" count as a failure? The report calls the D7 runs "fine" in one place. How was "every number matched the data" checked? | 6.2 | Suruchi |
| Q17 | Rerunning the E2 questions with föhn launches excluded (about USD 0.10) would turn H4 from an observation into a test. Do we want to do that before submission? | 3, 7.2 | all |
| Q18 | Did anything change between the build used in E1/E2 and the one used in E3? Are any of the E2 fixes implemented? The paper treats them as recommendations. The draft no longer says that the prototype kept changing, because no commit after 23 Nov records it. | 6, 9 | all |
| Q19 | Do we have the SHV/FSVL's written consent to show its launch-site data in the interaction video? | video | all |
| Q20 | Were the twelve pilot questions from the interviews used anywhere, such as the E1 scenarios or the E2 questions? Our records list them only as candidates, so the draft no longer says that they seeded the test prompts. | 4.2 | interviewers |

## Decisions already made

- E3 is reported from the facilitator's notes only. There are no ratings, times or SUS scores.
- No expert gold standard was collected. The paper says so openly.
- The prototype is described independently of any version, and the findings concern "the design as tested". Fixes proposed in E2 appear as recommendations, not as implemented changes.
- Format: ACM `acmart`, two-column `sigconf` with a single-column appendix, no figures. This changed on 16 Dec from the single-column manuscript format: once the text was broken up into lists and displays, the body no longer fit into 12 single-column pages.

## Changes after the independent review (15 Dec)

An independent review produced 107 findings. Verifiers confirmed 104 of them, and all 104 are applied. To keep the body within 12 pages, it was cut by about 300 words, using the cuts with the least loss. Points the team should know about:

- **Radio advice (E3).** U1's correction appears as U1's judgement, not as an established fact. The radio rule comes from our own prompt (v10, lines 57 and 87) and the airspace code, not from the model. The abstract, Section 8.2 and the limitations say so.
- **E2 claims.** "Every number matched the data" and "useful on flyable days" are reported as the tester's findings. Claude graded the answers, and no second person checked them.
- **Overclaims softened.** "Our results suggest" replaces "We conclude". The hypotheses are described as formulated after the studies. Wording on the short prompt makes clear that it drops the daylight rule and was never safety-tested.
- **HCP process.** The paper now says we *adapted* the HCP process, because we skipped step 2 and E3 had two users instead of six to eight. The limitations name the user count.
- **Version independence.** Test counts and "the prototype kept changing" were removed. The system section describes the design, not a build.
- **GenAI statement (App. I).** It now names Claude Code and says that 40 of the 55 commits list it as co-author. **The team must confirm this wording (Q13).**
- **New citations.** Pydantic AI, the SHV/FSVL flying-area pages, the MeteoSwiss local forecasts and ICON-CH are cited in Section 5. Brown et al. and the Prompt Report back the few-shot examples (Section 4.5). Lee et al. (2023) justifies adding E3. Prompt-engineering vocabulary appears in App. A (Schulhoff, White, Zheng, Brown, Wei), and Braun and Clarke in App. F.

## Formatting rework (16 Dec)

- **Margins.** In the old single-column format, odd and even pages had different left margins (73 and 110 pt), because that format is meant for two-sided printing. The two-column format has the same margins on every page.
- **Displays.** Statements by pilots and testers are set apart in italics, with the speaker in brackets. Prompt lines, tool messages and chat messages are in framed monospace boxes, with cuts marked `[...]`. Formulas are displayed on their own lines. Interface labels such as *Why not?* are in a sans-serif font. Enumerations in the running text became lists.
- **Pages.** The body now ends on p. 9, and the references run until p. 11. The appendix starts on p. 12 in a single column, and its long tables break across pages. The listings of the three prompts have line numbers.
- **Content.** No finding, number or quote changed. A check found a few slips that were already in the earlier draft, and these are now corrected:
  - App. G: the mock-up's map did not colour sites by suitability. The green, yellow and red were in the chat's GO/MARGINAL/NO-GO list, and the wind-by-altitude chart was in the chat. The chip reads "~30 flights".
  - Section 8.2: the prompt rule is quoted in full ("don't fly yet, check again").
- **For the team to check.** The final slides quote "Hell yeah, please publish!" (P1). The facilitator's notes, which the paper follows, give "Hell yeah, please publish." for U1. Which is right?

## Reference housekeeping

- The ACM article number is still missing for `vaithilingam2024dynavis` (CHI '24). `huang2025hallucination` and `ouyang2025nondeterminism` now have article number 42.
- `pott2026taxonomy` (ECIS 2026): nobody has read the PDF yet. Don't name its taxonomy dimensions until someone has.
- App. H: the terms of use for the AROME and IFS data are not recorded.

## What has been checked

- E1 numbers (tokens, costs, percentages, the Opus/Haiku cost ratio) were checked against Maria's report of 29 Nov 2026.
- E2 counts per question were checked against Figure 1 of Suruchi's report of 30 Nov 2026.
- E3 quotes and themes were checked against the facilitator's notes (Eval-1 and Eval-2).
- Every reference was checked against the publisher's or the official record, and its claim against the abstract or full text. `literature.md` lists the details.
- An independent review covered the body and appendix facts, citations, overclaims, the rubric and internal consistency, and each finding was verified. A second check then covered the edits themselves.
