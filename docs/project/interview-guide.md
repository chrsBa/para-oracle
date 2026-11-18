# Interview guide and step 1–2 workflow

_Last updated 2026-11-13 (task area in §1 and §9.1); sections 2 and 5 reflect 2026-10-30, the rest 2026-10-20. Sources: team Google Doc "Seminar Project" ([link](https://docs.google.com/document/d/1hyTtFOLWdJ95Rq2lDU__fnl36da5Ul0WIUhgQYTdufQ/edit), tabs "Questionnaire", "Declaration", "questionnaire - french" and "Data Insights", snapshot 2026-10-30); the raw interview bundle from the team OneDrive (downloaded 2026-10-30, file list only); `course-material/learning-material/how-to-conduct-interviews_handout.pdf` (cited as "handout p. N"); `course-material/slides/prompt-engineering-uzh-2026_slides-part-1.pdf` (cited as "slides p. N", PDF page); `course-material/learning-material/chatterji-2025_how-people-use-chatgpt_nber-w34255.pdf` (cited as "Chatterji et al. 2025, PDF p. N")._

Working document for steps 1 (problem understanding) and 2 (solution understanding) of the Human-Centered Prompting (HCP) method: course requirements, the team's current interview guide, the course handout, a review of our guide against it, data protection, and how interviews turn into the input corpus and the gold standard. Course context: [course-overview.md](../course/course-overview.md). Team decisions and task owners: [meetings.md](meetings.md).

## 1. Purpose and course requirements

**Team research question** (Google Doc): "How do paragliders currently gather information about potential launch areas and how do they decide where they go flying? Which are the most cumbersome areas of this task?"

| HCP step | Method required by the course | Required outcome | Source |
|---|---|---|---|
| 1 Problem understanding | At least 6–8 initial user interviews about users' tasks, goals and challenges | (1) Insights into user needs, pain points and challenges; (2) a corpus of human input text with at least 10 real-world examples | slides p. 29, p. 87 |
| 2 Solution understanding | Sketching sessions with users to visualise ideal outcomes, plus expert interviews | (1) A defined gold standard and solution goals, including the ideal help for the user; (2) a gold-standard collection of 10 ideal solutions from human experts | slides p. 29, p. 75, p. 87 |
| 3 Prompt engineering (uses 1 + 2) | Apply techniques × models × parameters to the **user texts from step 1** to produce the step-2 ideal solutions; document techniques, models, parameters, results and the combinations tested | Prompt set, effectiveness report, hypothesis-based testing | slides p. 77, p. 87 |
| 4 Prompt evaluation (uses 2) | Compare outputs with the step-2 gold standard; user-centric test with at least 6–8 real users, plus a metric-centric comparison with a defined metric | Best-performing and final prompts | slides p. 80, p. 87 |

- **Key questions** for phase 1 (slides p. 73): who the users are, their main goal, their main challenge, and what they type in; who the experts are, how an ideal expert would help, and what the ideal outcome is.
- **Step 1 details** (slides p. 74): interviews should establish the task users need to accomplish, where they struggle, and what they need. The slide also asks whether the use case suits a dialogue, checked with "Conversation Fit" features, which part 1 of the slides does not define. The slide links tips on user interviews (https://www.interaction-design.org/literature/article/how-to-conduct-user-interviews) and an example interview guide (https://www.nngroup.com/articles/interview-guide/) (links from the PDF annotations).
- **Interview count:** the HCP table says at least 6–8 interviews (slides p. 29, p. 87). The "at least 5–8" on slides p. 91 belongs to Task Area 4 "Open"; our Task Area 3 gives no number (slides p. 90). We did 8 (§2.1).
- **Timeline:** the semester outline puts step 1 at LS2 (09.10.2026), step 2 in the following Learning Cycle 2, and step 3 at LS3, Fri 30.10.2026, the day of the 2-minute campus pitch (slides p. 94). Interviews, corpus and the start of step 2 should therefore be well under way by 30.10 (inference).

## 2. Current team guide (snapshot)

The canonical, editable version lives in the team Google Doc "Seminar Project", section "Questionnaire": https://docs.google.com/document/d/1hyTtFOLWdJ95Rq2lDU__fnl36da5Ul0WIUhgQYTdufQ/edit. Below is a verbatim copy as of 2026-10-30; only heading levels and list numbering were adapted. The lettering (A, C, D, E, F, G; there is no B) is as in the original. Edit the Google Doc first, then refresh this snapshot. Owner of the question structure: Andy ([meetings.md](meetings.md)).

**Changes since the 2026-10-20 snapshot:**
- A is now 1–2 min instead of 2 min.
- The old C2 ("Which information did you look at … and where did you get it from?", with a list of sources) was removed, so the old C3 and C4 are now C2 and C3.
- A new F asks for the participant's opinion on an AI assistant. The old F (trust) is now G.
- The tab "questionnaire - french" holds a French translation of this guide.

The review in section 4 refers to the 2026-10-20 version and its numbering.

> **Interview Guide: Information Gathering for Paragliding**
>
> **Format:** semi-structured, 15-25 min, one interviewer with video recording & transcription (MS Teams)
>
> **Research question:** How do paragliders currently gather information about potential launch areas and how do they decide where they go flying? Which are the most cumbersome areas of this task?
>
> **Course goals for this step:** (1) insights into user needs, pain points and challenges from at least 6–8 interviews; (2) a corpus of at least 10 real-world human input texts.
>
> **0. Before the interview**
> - Consent form ready, recording technology tested
> - Roles set (interviewer / note taker)
> - Participant's rough profile known
>
> **1. Introduction (3 min)**
> - Introduce yourselves and the course context.
> - Explain the purpose: "We want to understand how you prepare for a flight and which information you use to decide to which specific area you go."
> - Cover any questions (how data is used, anonymisation, storage and deletion)
> - Sign or review the consent form.
>
> **2. Interview questions**
>
> **A. Background and user group (1-2 min)**
> 1. How often do you fly?
> 2. What kind of flying do you do (Hike & Fly, XC, Acro, Pleasure Flights)?
> 3. What is your experience level and where do you usually fly?
>
> **C. Walkthrough of a concrete flight (5-10 min, core part)**
> 1. Think of the last time you went flying. Can you walk me through it from the first planning step until you were in the air?
> 2. What are the main factors in your decision process which influence if you go flying and where
> 3. What tools and user interface elements are important for you to assess the named factors?
>
> **Follow-ups to use throughout:** Why? What exactly do you mean? Can you give an example? What happens next? Who does that? How often does that happen? What prompted you to do that?
>
> **D. Challenges and pain points (3-5 min)**
> 1. How do you experience gathering information in the pre-flight planning process?
> 2. Tell me about a time when the pre-flight was difficult, took long, or went wrong.
> 3. Which parts of the process are most time-consuming or uncertain for you?
>
> **E. Human input: what would they ask? (3-5 min)**
>
> Goal: collect real, verbatim input texts.
> 1. When you want to know if a day is flyable, what questions do you ask yourself or other pilots?
> 2. If you could ask a knowledgeable assistant anything before a flight, what would you ask? Give some examples
>
> **F. AI Assistant Opinion, if time allows (2-3min)**
> 1. Would you find an AI assistant useful to find potential launch sites?
> 2. What features would you like such an assistant to have?
>
> **G. Optional, if time allows**
> 1. How much do you trust the sources you use, and what makes you trust them or not?
>
> **3. Conclusion (2–3 min)**
> - "From your perspective, is there anything else important about this process that we haven't discussed?"
> - Clarify open points and thank them.

### 2.1 Interviews conducted (status 2026-10-30)

- **8 interviews with pilots are done** (raw bundle; Google Doc tab "Data Insights"; pitch slide 3). Interviewers: Andy and Christoph (meetings.md, meeting #3).
- **Raw material** is on the team OneDrive, one folder per participant. It is kept outside the repo. The bundle holds:
  - 7 MS Teams transcripts as `.docx`;
  - 1 audio recording (`.aac`) with a PDF transcript;
  - 4 signed consent forms (PDF).
- **Consent gap:** the bundle has signed forms for only 4 of the 8 interviews. The handout says that "without a consent form, the data are not valid" (handout p. 1). Get the other 4 forms from the interviewers before using those interviews.
- **Pseudonymised findings** (P1–P8, made 2026-10-30 from copies with the names replaced by a script) are in [CLAUDE.md](../../CLAUDE.md), "Interview findings". There is no corrected transcript or input corpus in the repo yet. Sections 6 and 7 describe the next steps.
- **Conflict between the guide and the consent form:**
  - The consent form says the interview "lasted about 30 minutes and was recorded as written notes" (tab "Declaration").
  - The guide says 15–25 min with video recording and transcription.
  - At least one interview has an audio recording.

  Check that every recorded participant consented to the recording.
- **Raw transcript in the Google Doc:** the tab "questionnaire - french" has a speaker-labelled interview transcript below the translated guide. Treat it as raw material. Don't copy it into the repo or into an LLM prompt before it is pseudonymised.
- **First insights** (tab "Data Insights"):
  - all 8 pilots would find an AI helpful for planning a flight. The transcripts show 5 Yes and 3 Conditional (see CLAUDE.md, "Interview findings");
  - planning is the most time-consuming step;
  - pilots, especially novices, are often not confident that they combined the factors correctly.

## 3. Course handout guidance (condensed)

The handout "How to: Conduct Interviews" is 7 pages, dated "As of: 15.09.26", by Prof. Dr. Thiemo Wambsganss. Its examples are framed around analysing a work process.

**Required structure** (handout p. 1)
1. Introduction: explain the purpose, address participants' questions, sign or review the consent form, and obtain consent for audio or video recording. The handout states: "without a consent form, the data are not valid".
2. Interview questions.
3. Conclusion: clarify open points, and get the participant's feedback on the interview.

**Preparation** (handout p. 1–3)
- Start from the research question: what do we want to find out (p. 1)?
- Format (p. 1–2): *structured* means fixed questions in a fixed order (more comparable, less flexible). *Semi-structured* means the guide is a framework: reorder, skip what was already answered, add follow-ups, explore unexpected relevant topics.
- Developing the guide (p. 2): decide whom to interview, what information is needed and why depth matters; introduce yourselves and the purpose; phrase questions so they serve the research question; group them by theme in a logical order; make switching between topics easy; keep questions clear.
- Planning (p. 3): roles (who interviews, whether a second person joins, who takes notes); time and place (duration, location, quiet setting, distractions, online or in person); data protection (is a consent form needed, how data are used, anonymisation, storage location, access, deletion date, recording consent).

**Asking good questions** (handout p. 2, p. 7)
- Open-ended, not yes/no. The handout's model turns "does it work well?" into a "how do you experience …?" question.
- Not leading: a question must not suggest the desired answer (its counter-example presupposes that manual steps are inefficient).
- Follow up when answers are abstract or unclear, and ask for concrete examples.
- Probes listed on p. 2: why; why not; what exactly do you mean; can you give an example; what happens next; who does that; how often does that happen; what happens if …; what do you do then; what prompted you to do that. The cheat sheet (p. 7) adds: how does this work in practice; who is involved.

**Conducting** (handout p. 3): know the questions well enough not to read them out; be comfortable with silence (even a five-second pause helps); listen actively; follow up on interesting or unclear statements; let the person finish; react neutrally and do not evaluate answers.

**Concluding** (handout p. 3–4), with a few minutes planned: thank the participant; ask about open points; ask whether anything important has not been discussed; ask whether there are other people the team should speak to; ask how they experienced the interview and whether any questions were unclear or hard to answer.

**12 tips** (handout p. 5, based on McGrath, Palmgren & Liljedahl 2019, *Medical Teacher* 41(9), 1002–1006, https://doi.org/10.1080/0142159X.2018.1497149): (1) check that a qualitative interview suits the question; (2) prepare carefully; (3) develop a guide and test the questions; (4) consider cultural differences and power relations; (5) build trust; (6) remember that you influence the data; (7) talk less, listen more; (8) adapt the guide when needed; (9) be ready for unexpected or emotional situations; (10) transcribe promptly; (11) review the data; (12) start the analysis early.

**Cheat-sheet checklist** (handout p. 6–7)
- [ ] Preparation: research question and objective clear; right interviewee; guide ready; questions open, clear, non-leading; **pilot interview done**; roles clarified; location and duration set; **technology tested**; consent form ready; recording consent clarified.
- [ ] Opening: introduce yourselves; explain the purpose; clarify questions; review consent; confirm consent to recording.
- [ ] Interviewing: open questions; listen more than you talk; tolerate silence; go deeper on interesting statements; ask for concrete examples; stay neutral.
- [ ] Conclusion: all topics covered; anything missing; open points clarified; feedback obtained; thanks.
- [ ] Afterwards: document impressions immediately; store the recording securely; transcribe promptly; review the transcript; record initial findings; improve the guide if needed; start the analysis early.

The handout prescribes **no coding or analysis method** beyond transcribing, reviewing, recording initial findings and starting early (p. 5, p. 7). The scheme in section 8 is the team's own choice.

## 4. Review of our guide against the handout

### 4.1 What already matches

- Three-part structure (introduction, questions, conclusion) and an explicit research question (handout p. 1).
- Semi-structured format, which fits an exploratory "how do they decide" question (handout p. 1–2; tip 1).
- Section 1 covers purpose, data use, anonymisation, storage, deletion and the consent form (handout p. 1, p. 3). The purpose sentence is neutral and does not mention the planned assistant.
- C1 anchors the interview in the last real flight, which follows "ask for concrete examples" (handout p. 2). C comes before D, so pain points are grounded in a real case.
- **D1 is already open and neutral.** It mirrors the handout's own model rephrasing ("How do you experience …", handout p. 2). The research question's word "cumbersome" is never put to participants directly.
- **F1 is open** (how much, and what makes you trust), not a yes/no trust question.
- **Generic probes already exist** under C (7 of the 10 on handout p. 2).
- Section E targets the course's corpus requirement (slides p. 87), and the conclusion already uses the handout's "anything else important" question (p. 4).

### 4.2 Item-by-item suggestions

**Header and section 0**
- *Format vs roles:* the header says "one interviewer", section 0 says "interviewer / note taker". Suggest: "One interviewer plus one note-taker and timekeeper" (handout p. 3 asks whether a second person joins and who takes notes). The note-taker also captures section E texts.
- *Duration:* the section times add up to 18–28 min before F, which exceeds 15–25 min. See 4.3.
- *Add to section 0:* "Pilot interview done; guide version noted" (cheat sheet p. 6; tip 3) and "Participant knows the duration and joins from a quiet place" (handout p. 3).

**Section 1 (Introduction)**
- Add: "Start the recording only after the consent form is signed, then confirm consent to recording on the recording" (handout p. 1, p. 6).
- Describe the course context truthfully but do not show or describe planned app features before section E (tip 6: you influence the data).

**Section A (Background)**
- A1, A2: fine as profile questions. A2's list misses tandem flying and instructing; add them or ask openly first.
- A3 is double-barrelled. Split into "How would you describe your experience as a pilot?" (probe: years flying, licence or rating, flights per year) and "Where do you usually fly?".

**Missing section B**
- The lettering jumps from A to C. With up to five interviewers this invites confusion about whether a topic was dropped. Either re-letter C–F as B–E, or add a short B, for example "B. Your usual planning routine" ("How do you usually decide that tomorrow could be a flying day?"). This B is a suggestion only; the original intent is unknown, so ask Andy.

**Section C (Walkthrough)**
- C1: keep. Fix the typo "first planning step moment" → "first planning step".
- Add C1b: "Think of a recent day when you planned to fly but did not go, or changed to another site. What happened?" A last-flight walkthrough only shows days that ended in flying; go/no-go and site-switch decisions are central to the research question.
- C2 asks two things and reads out a list of sources, which primes answers (tip 6). Suggest: "Which information did you look at, and where did you get it?" Keep the list (apps, websites, forecasts, stations, webcams, other pilots, clubs, groups) as an interviewer-only checklist to probe what was not mentioned. If online, ask: "Could you share your screen and show me how you checked it?" (cheat-sheet probe "how does this work in practice?", p. 7).
- C3: open; add the missing question mark. Probe: "What do you do when two of these factors point in different directions?"
- C4: "user interface elements" is designer jargon and asks pilots to design a solution, which belongs to the step-2 sketching sessions (slides p. 75). Suggest: "When you check these factors, what do you look at first, and how is it shown (map, chart, table, text)?"
- Probes: move the follow-up list to the top of section 2 so it visibly applies to all sections, and add the handout probes that are missing: "Why not?", "What happens if …?", "What do you do then?", "How does this work in practice?", "Who is involved?" (p. 2, p. 7). Prepare domain "what happens if" probes, which matter most for decisions under uncertainty: the forecast and the live wind on launch disagree; a thunderstorm risk appears in the afternoon; the planned launch faces the wrong way for the actual wind.

**Section D (Challenges)**
- D1: keep (open and neutral, see 4.1).
- D2: keep. It asks for a concrete critical incident, and it follows the neutral D1. Optional balance: "… or a time when it went particularly smoothly. What made the difference?"
- D3 mildly presupposes that some parts are time-consuming or uncertain (handout p. 2, leading questions). Suggest: "Looking at the steps you described, how much time does each take, and how sure do you feel about each one?" Probe with "Why?".

**Section E (Human input)**
- Add an interviewer note: run E before describing any app idea; give **no** example questions; ask the participant to **type** their questions into the Teams chat, in their own language and exact wording. Written text gives exact corpus entries and avoids transcription errors.
- E1 ("questions do you ask yourself") tends to produce reflections, not texts. Add: "What exactly did you write or say the last time you asked someone? Could you type it as you sent it?"
- E2 ends with "Give some examples", which an interviewer can read as an instruction to offer examples. Suggest: "If you could ask a knowledgeable assistant anything before a flight, what would you ask? Please type two or three questions into the chat, exactly as you would write them."
- Add E3 for **naturally occurring texts**: "Before a recent flight, did you write anything about it, for example in a flying WhatsApp group, a forum post, or a search query? Could you paste your own message into the chat?" Only the participant's own messages; see section 5. These are closer to "real-world human input" than hypothetical questions; whether elicited questions count is an open question for the TA (section 10).

**Section F (Trust)**
- F1: keep. Add the what-if probe "What do you do when two sources disagree?" Give it a time slot (0–2 min).

**Conclusion**
- Add the two handout items that are missing (handout p. 4, p. 7):
  - "Is there anyone else we should talk to about how pilots plan their flights?" (snowball recruitment towards 8 interviews).
  - "How was this interview for you? Were any questions unclear or hard to answer?" Note answers in the guide revision log.
- Add (team proposal): ask permission to contact the participant again for a step-2 sketching session or step-4 testing.

### 4.3 Timing

| Block | Current | Suggested | Priority |
|---|---|---|---|
| 1 Introduction + consent | 3 | 3 | must |
| A Background | 2 | 2 | must, keep short |
| C Walkthrough | 5–10 | 7–8 | must: C1, C1b, C2, C3; optional: C4 |
| D Challenges | 3–5 | 4 | must: D1, D2; optional: D3 |
| E Human input | 3–5 | 5 | must: E1–E3 |
| F Trust | none | 0–2 | optional |
| Conclusion | 2–3 | 3 | must |
| **Total** | **18–28 + F** | **24–27** | |

Announce "about 30 minutes" when recruiting and aim for 25, or keep 25 minutes and drop F (team decision). Marking must-ask and optional questions keeps semi-structured skipping consistent across up to five interviewers.

### 4.4 Interviewer briefing and sampling

- Brief every interviewer on the conducting rules: do not read questions word for word, tolerate silence, stay neutral, let the participant finish (handout p. 3).
- Treat the first interview as the pilot, ideally with a teammate or friend who flies, and revise the guide after the first one or two interviews (tip 3; cheat sheet p. 6–7). Record the guide version per interview.
- Plan the sample instead of only recording profiles in A: student and licensed pilots, XC, hike & fly, tandem pilots or instructors, different regions and languages (cheat sheet p. 6, "Correct interviewee selected?"). Interviewing one's own instructor or club seniors changes the power relation (tip 4). Recruitment owners: Andy, Christoph ([meetings.md](meetings.md)).

## 5. Consent and data protection

**Rule:** no interview data without a consent form; the handout states that without one the data are not valid (handout p. 1). Owner of the consent declaration: Suruchi ([meetings.md](meetings.md)). Whether UZH provides a template or has ethics requirements for recordings is an open question (section 10).

**The team's form** (Google Doc tab "Declaration", snapshot 2026-10-30; signed copies are in the raw bundle, section 2.1) covers:
- purpose: academic research only, including theses, articles, reports, talks and teaching;
- quotes attributed only by a pseudonym or a general description;
- removal of names, contact details and identifying details (exact site, company name, distinctive incidents) in transcripts and outputs;
- storage: recordings and transcripts accessible only to the research team;
- sharing of anonymised transcripts with other researchers only with the participant's consent;
- withdrawal within 3 months of the interview, after which the data are deleted.

**Gap (inference):** the form does not mention that anonymised input texts may be sent to external LLM APIs, which step 3 requires (see the proposal below). Ask the TA whether the "academic research" purpose covers this, or add it for future participants.

The section below is the proposal from 2026-10-20, kept for reference.

**The consent form should state** (handout p. 3, plus team proposals):
- purpose: UZH seminar project, team names, a contact person;
- voluntary participation and the right to stop or withdraw (team proposal);
- what is recorded: video and audio in MS Teams plus the automatic transcript, with explicit recording consent (handout p. 1, p. 3);
- how data are used: analysis, anonymised quotes in the seminar paper and presentations, and **anonymised input texts used for prompt testing**, which may be sent to external LLM APIs (inference: step 3 runs the step-1 texts through models, slides p. 77, p. 87);
- anonymisation: pseudonyms P1, P2, … Pn everywhere outside restricted storage;
- storage location, who has access, and a concrete deletion date.

**Storage and access** (proposal; locations to be confirmed by the team)

| Data | Where | Access | Deletion |
|---|---|---|---|
| Teams recording (video/audio) | Organiser's Microsoft 365 storage. For non-channel meetings this is the organiser's OneDrive "Recordings" folder, and invitees from the same organisation get view access by default (https://learn.microsoft.com/en-us/microsoftteams/tmr-meeting-recording-change; UZH tenant settings unverified; also check whether the tenant auto-expires recordings) | Team only (restrict sharing after the meeting) | Proposal: once the corrected transcript exists |
| Raw and corrected transcripts | Restricted team folder (UZH M365) | Team only | Proposal: after final grading (submission 13.01.2027) |
| Signed consent forms | Restricted folder, separate from transcripts | Team only | Proposal: with the transcripts |
| Pseudonym key (name ↔ Pn) | Separate restricted file | Interviewer plus one teammate | With the transcripts |
| Pseudonymised notes, findings, corpus | Google Doc; repo `research/` | Team; repo collaborators | May be kept |

**Never commit** recordings, raw or identifiable transcripts, signed consent forms, the pseudonym key, or screenshots showing names or faces to the GitHub repo, even though it is private: git history is permanent and collaborator access can grow. Only pseudonymised, consented text snippets enter the repo (section 7). `research/raw/` is gitignored for this ([.gitignore](../../.gitignore)).

**Anonymising before anything enters the repo or an LLM prompt:** remove names of people, clubs, home towns, exact home locations and contact details. Public launch-site names can stay, because they are needed for the task, unless a combination (home launch + club + rating) would identify the person. For WhatsApp or forum texts, keep only the participant's own message and strip other people's names; for public forum posts by non-participants, store no usernames or URLs in the repo. This follows the precedent of scrubbing PII before classification and reporting only aggregates (Chatterji et al. 2025, PDF p. 9–11).

## 6. Post-interview workflow

Based on the cheat-sheet "Afterwards" list (handout p. 7); timings are team proposals, since the handout only says "immediately" (impressions) and "promptly" (transcription).

| When | Step | Who | Output |
|---|---|---|---|
| Same day | Document impressions: key points, surprises, quotes to check | Interviewer + note-taker | Interview log entry in the Google Doc (pseudonym only) |
| Same day | Store the recording securely; check that the transcript exists; assign Pn; update the tracker | Interviewer | Tracker row |
| Within 24–48 h | Correct the Teams transcript against the recording and pseudonymise it. Automatic transcription of Swiss German may be unreliable (unverified) | Interviewer | Corrected transcript (restricted folder) |
| Within 48 h | Extract corpus items (E1–E3 answers, pasted messages) with translation | Note-taker | Rows in `inputs.jsonl` (section 7) |
| Within 48 h | Record initial findings: needs, pain points, surprises | Interviewer | Findings in the Google Doc |
| After interviews 1–2 | Review the guide using participant feedback; bump the guide version | Andy + team | Revised guide in the Google Doc |
| Continuously | Code transcripts and corpus (section 8) | Two coders | Codes and labels |

**Interview tracker** (proposal; keep it in the Google Doc or a restricted sheet, with pseudonyms only): Pn, date, interviewer, note-taker, profile (level, type of flying, region), language, guide version, consent signed, recording stored, transcript corrected, corpus items extracted, coded.

## 7. Corpus of human inputs (proposal)

Goal: at least 10 real-world human input texts (slides p. 87), which step 3 uses as prompt inputs and step 2 uses for the gold standard (inference from slides p. 87). Collect more than 10 (for example 20–30, team assumption) so that 10 can be selected for the gold standard and a dev/holdout split is possible (section 8). Tag each text's `source`, so the corpus works whether or not elicited questions count as "real-world".

**Proposed layout**

```
research/
  corpus/inputs.jsonl     # one pseudonymised, consented text per line
  corpus/labels.csv       # item_id, coder, scheme, label (one row per item × coder × scheme)
  codebook.md             # code and label definitions with anonymised examples
  findings/               # aggregated insights; no transcripts
  gold-standard/          # step-2 items and expert solutions (section 9)
```

**Fields of `inputs.jsonl`**

| Field | Content |
|---|---|
| `id` | Unique, e.g. `P3-02` (participant + running number) |
| `participant` | Pseudonym only: `P1` … `Pn` for interviewees; a separate prefix (e.g. `X1`) for non-participant public posts |
| `source` | `interview` \| `whatsapp` \| `forum` \| `search` |
| `language` | Language of the original, e.g. `de`, `gsw` (Swiss German), `fr`, `it`, `en` |
| `text_original` | Exact text as typed or posted, pseudonymised |
| `text_en` | Faithful English translation (same as original if English) |
| `context` | What elicited it, e.g. "E2, typed in Teams chat, before any feature was described" |
| `collected_on` | ISO date |

Illustrative line (placeholders, not real data):

```json
{"id": "P1-01", "participant": "P1", "source": "interview", "language": "de", "text_original": "<exact text typed by P1>", "text_en": "<faithful translation>", "context": "E2, typed in Teams chat", "collected_on": "YYYY-MM-DD"}
```

Optional extra fields: `guide_version`, and `elicited` (true for answers to E1/E2, false for naturally occurring texts).

**Translation caveat (safety-critical):** in German, O/NO/SO mean east, north-east and south-east; in French and Italian, O/NO/SO mean west, north-west and south-west. Translate wind directions explicitly in `text_en` and never by letter. See [data-pipeline.md](data-pipeline.md).

## 8. Analysis and coding recipe (proposal)

**8.1 Thematic coding of sections C, D and F**
- Start with deductive codes from the research question, for example `info-source`, `decision-factor`, `tool-or-display`, `pain-point`, `trust`, `workaround`, `go/no-go` (team proposal). Add inductive codes while coding the first two transcripts, then freeze codebook v1 in `research/codebook.md`.
- Double-code the first two transcripts, discuss disagreements and sharpen the definitions; then code singly with spot checks (team proposal).
- Report each code as "n of N participants" plus one or two anonymised quotes. This is the step-1 outcome "insights into user needs, pain points and challenges" (slides p. 87).

**8.2 Labelling the corpus (section E and naturally occurring texts)**
- **Layer 1, intent: Asking / Doing / Expressing** (Chatterji et al. 2025, PDF p. 19, prompt on PDF p. 43). Asking means seeking information or advice for a decision (e.g. whether a site is flyable tomorrow). Doing means asking for an artefact (trip plan, briefing card, checklist, route map). Expressing means neither asking for information nor for a task (e.g. sharing views or feelings); watch these for safety signals such as nervousness or overconfidence.
- **Layer 2, paragliding topic** (team proposal, not from the paper): weather/wind, thermals, precipitation/thunderstorm, launch-site info, landing, airspace, travel/logistics, XC route, skill/safety, plus `other` and `unclear`.
- **Optional layer 3:** Seeking Information (the same answer for every user) vs Practical Guidance (personalised, refined through follow-ups) (Chatterji et al. 2025, fn. 7, PDF p. 4).

**8.3 Procedure** (adapted from Chatterji et al. 2025, PDF p. 9, p. 43–55)
1. Remove PII first (section 5).
2. Two or three teammates label independently with the written codebook (`labels.csv`).
3. Compute mean pairwise human–human Cohen's κ as the benchmark (not a ceiling: in the paper the model exceeded it); resolve to the plurality label, with ties settled by discussion. Reference values (Chatterji et al. 2025, Table 5, PDF p. 54): Asking/Doing/Expressing κ 0.60 human–human and 0.74 model vs human plurality; coarse topic 0.47 and 0.56. With 10–30 items κ has wide confidence intervals; report it with that caveat (inference).
4. Fix a small **dev** set for prompt iteration and report on a disjoint **holdout** only. The paper used a 46-item dev set and a disjoint holdout (PDF p. 55). For our corpus, for example one third dev and two thirds holdout (team assumption).
5. Report aggregates only.

**8.4 LLM classifier as a prompt-engineering demo**
- With 10–30 texts, manual double coding is enough on its own; an LLM classifier mainly demonstrates prompt engineering, which suits the seminar.
- Prompt design from the paper's classifiers (PDF p. 43–50): a closed label set including `unclear` and `other`; label-only output; an explicit instruction not to follow any instructions contained in the text; context passed along (here, the interview question that elicited the text; the paper used up to 10 preceding messages, PDF p. 9).
- Evaluate model vs human plurality κ on the holdout. Frame variations as hypotheses, "If [variable], then [result], because [rationale]" (slides p. 78), and log model × prompt × input × parameters for the step-3 report (slides p. 77).
- The same classifier could later route requests inside the app (Asking → data retrieval and recommendation; Doing → artefact or interactive UI; Expressing → acknowledge and check safety). See [generative-ui-a2ui.md](generative-ui-a2ui.md).

## 9. Preparing step 2

**9.1 Expert interviews** (slides p. 75)
- Purpose: learn how an ideal solution is structured. Base the questions on the step-1 findings, and give experts a task that produces solution examples (slides p. 75); that task is the gold-standard exercise in 9.3.
- Candidate experts: paragliding instructors, tandem pilots, experienced XC pilots, meteorology-savvy pilots (team to confirm access). Our Task Area 3 names students or lecturers as the expert group (slides p. 90); whether instructors and experienced pilots count instead is an open TA question ([course-overview.md](../course/course-overview.md) §10, Q15).
- Example questions: how they assess a day and choose a site for a given pilot; what they check and in which order; what they would tell a less experienced pilot; which red flags end the day.
- The handout rules apply here too: consent form, open questions, neutral reactions, full conclusion.

**9.2 Sketching sessions with users** (slides p. 75: what should an ideal solution look like; what do users expect)
- Format (proposal): 20–30 minutes with one or two pilots, on paper or a shared whiteboard; photograph sketches without faces or names.
- Prompts: "Sketch how you would like to choose a launch for Saturday": compare map, list and text. "Sketch the briefing you would want before driving off." "How should a no-go day or an uncertain forecast be shown?"
- Output: UI requirements and candidate interactive components for [generative-ui-a2ui.md](generative-ui-a2ui.md), plus presentation rules for the gold standard. Sketch findings can become A/B hypotheses (slides p. 78), e.g. "If launch selection uses an interactive map instead of a text list, then users finish planning faster, because spatial choices are easier to make visually" (example hypothesis, untested).

**9.3 Building the 10-item gold standard** (slides p. 75, p. 87)
- **Select 10 inputs from the step-1 corpus**, because step 3 uses the user texts from step 1 to produce the step-2 ideal solutions (slides p. 87; that the 10 gold-standard items must be step-1 inputs is an inference). Cover the topic layer and the Asking/Doing mix, and include two or three "bad" or edge-case inputs (slides p. 77, p. 84): thunderstorm day, föhn, strong wind, active restricted airspace, an unknown launch name, a request beyond the pilot's skill (number of edge cases: team assumption).
- **Freeze the context per item:** date, pilot profile, forecast and station snapshot, and site-data version, so that experts and later the model answer the same situation (inference: answers depend on the day's weather). See [data-sources.md](data-sources.md).
- **Expert task:** for each item, a written ideal answer, its reasoning, must-include facts and safety warnings. Ideally two experts per item to expose disagreement (team assumption).
- **Gold-standard rules:** combine the expert and user (sketch) perspectives (slides p. 75) into a rubric, e.g. wind direction vs launch orientation, thunderstorm flag, airspace, fit to the pilot's level, safety caveats, presentation. The rubric becomes the metric-centric evaluation of step 4 (slides p. 80). Store items and solutions in `research/gold-standard/` with experts pseudonymised (E1 … En) (proposal).

## 10. Open questions

| Question | Ask |
|---|---|
| Do elicited questions (section E) count as "real-world human inputs", or must they be naturally occurring texts? | TA (Yeyang Liu) |
| Which interview count is binding: 6–8 (slides p. 87) or 5–8 (slides p. 91)? | TA |
| Is there a UZH consent-form template, or ethics and data-protection requirements for recordings? | TA |
| May step-1 interviewees also be step-4 test users? | TA |
| What are the "Conversation Fit" features (slides p. 74)? | TA / slides part 2 |
| What was section B meant to cover? | Andy |
| Where exactly are Teams recordings stored, who has access, and when are they deleted? | Team (Meeting #2) |
| In which language are interviews held, and is Teams transcription of Swiss German usable? | Team |
