# Course overview: Prompt Engineering – Innovation through Generative AI

_Last updated 2026-11-13 (task area in §1, §5.1, §6 and §10, per Lukas); the rest reflects 2026-10-20. Sources: [`course-material/slides/prompt-engineering-uzh-2026_slides-part-1.pdf`](../../course-material/slides/prompt-engineering-uzh-2026_slides-part-1.txt) (the `.txt` extraction is in git; the PDF is not) (deck part 1 of 2, 163 pages; cited as "slides p. N", where N is the PDF page, not the printed slide number), [`docs/project/meetings.md`](../project/meetings.md), and the repo file listing. Deck part 2 has not been received yet._

The organisational reference for the course: what is due when, how it is graded, and which artefacts the prescribed Human-Centered Prompting (HCP) method requires. Lecture content is in [lecture-notes.md](lecture-notes.md), the paper structure in [paper-writing-guide.md](paper-writing-guide.md), and interview practice in [../project/interview-guide.md](../project/interview-guide.md).

Repeated slides: the semester outline appears identically on slides pp. 25, 39, 94, 97 and 137; the course overview on pp. 24 and 38; the HCP table on pp. 29 and 87. This doc cites the first occurrence.

## 1. At a glance

| | |
|---|---|
| Course | "Prompt Engineering: Innovation through Generative AI", Department of Informatics, University of Zurich (slides p. 1) |
| Lecturer | Prof. Dr. Thiemo Wambsganss, Full Professor for Human-Computer Interaction and AI at Bern University of Applied Sciences (BFH), Director of the Human AI Learning Systems Lab, Bern; thiemo.wambsganss@bfh.ch, thiemowa.github.io (slides p. 2) |
| Teaching assistant | Yeyang Liu, M.Sc. student in Informatics at UZH; yeyang.liu@uzh.ch (slides p. 8) |
| Format | On-campus Friday sessions with online learning cycles ("OC") in between; a group innovation project (70%) and an individual handbook chapter (30%) (slides pp. 24–25, 30) |
| Learning outcomes | (1) Explain the fundamentals of NLP and LLMs. (2) Apply, analyse and evaluate methods and mechanisms of prompt engineering for business innovation. (3) Explain the opportunities and risks of GenAI for different business use cases (slides p. 11, p. 22) |
| Course frame | "House of Innovation through Generative AI": roof Business Innovation; pillars Fundamentals of NLP and LLMs, Prompt Engineering, Practical Use Case and Application; foundation Legal, Ethics and Bias of GenAI (slides p. 23) |
| Team | Andy, Christoph, Lukas, Maria, Suruchi ([meetings.md](../project/meetings.md)) |
| Project | Para-Oracle: a chat-based paragliding trip planner for the Swiss Alps with interactive in-chat UI; the meeting notes name A2UI as the UI protocol ([meetings.md](../project/meetings.md), [generative-ui-a2ui.md](../project/generative-ui-a2ui.md)) |
| Task area | **Task Area 3 "Generative User Interfaces"** (slides p. 90), per Lukas on 2026-11-13. Until then these docs assumed Task Area 4 "Open" (p. 91). Slide, fit and implications in §6 |

**Where we stand on 2026-10-20**

- **Course plan:** LS1 (18.09) and LS2 (09.10) are done. The class is in Learning Cycle 2 (paper reading), whose HCP step is 2 "Solution understanding"; step 1 "Problem understanding" was tied to LS2 (slides p. 25).
- **Next hard date:** LS3 on **Fri 30.10.2026 (in 10 days)** with the 2-minute Campus Pitch; HCP step 3 "Prompt engineering" belongs to this session (slides p. 25).
- **Team status:** topic decided on 15.10; interview questions drafted; interviewees not yet found; consent declaration and pitch slides open; meeting #2 on Wed 21.10, 15:30 ([meetings.md](../project/meetings.md)). No interviews, input corpus or gold standard exist yet, so the team is roughly one HCP step behind the course plan (inference).

## 2. Schedule and milestones

All on-campus sessions are Fridays in 2026; the submission deadline is a Wednesday. "Days" counts from 2026-10-20.

| Session | Date | Time | Room | Topic | Practical assignment | HCP step | Days |
|---|---|---|---|---|---|---|---|
| LS1 Kick-off | Fri 18.09.2026 | 13:00–14:00 (p. 25) or 15:00–16:00 (p. 24) | not stated | Introduction & organisational matters | – | – | done |
| Group allocation | between 18.09 and 09.10 (p. 24) | – | – | Groups form and pick a task area; in-class activity in deck part 1, which is dated 09.10 (pp. 1, 93) | – | – | done |
| OC Learning Cycle 1 (**optional**) | after 18.09 | online | – | DeepLearning.AI "AI for Everyone" | AI intro online course | – | – |
| LS2 "Foundational Session" | Fri 09.10.2026 | 14:00–18:00 | BIM-4-033 | Key concepts of GenAI and foundations of NLP/LLMs | – | 1 Problem understanding | done |
| OC Learning Cycle 2 | 09.10–30.10 | online | – | Foundations of NLP and LLM | Paper reading (§8.3) | 2 Solution understanding | **now** |
| **LS3 "Pitch Session"** | **Fri 30.10.2026** | 14:00–18:00 | BIM-4-033 | NLP and LLM | **Campus Pitch, 2 min** | 3 Prompt engineering | 10 |
| OC Learning Cycle 3 | 30.10–13.11 | online | – | DeepLearning.AI prompt-engineering course / working on your challenge | Prompt engineering course (§8.1) | 4 Prompt evaluation | – |
| LC4 "Method Session" | Fri 13.11.2026 | 14:00–18:00 | BIM-4-033 | Coaching | – | 5 Iteration & refinement | 24 |
| OC Learning Cycle 4 | 13.11–20.11 | online | – | Working on your challenge | Work on project | 6 Prototype deployment | – |
| LC5 | Fri 20.11.2026 | 14:00–18:00 | BIM-4-033 | Prompt engineering, security, legal, bias & final presentation | – | – | 31 |
| (no label) | Fri 11.12.2026 | 14:00–18:00 | BIM-4-033 (if this is session 5) | Final presentation | "13.01.27 EOD Paper and Chapter Submission" (printed in this row; see Submission) | Presentation | 52 |
| **Submission** | **Wed 13.01.2027, end of day** | – | – | "Paper and Chapters Submission in correct Format" (p. 24) | – | – | 85 |

Sources: session names, times and rooms from the course overview (slides p. 24); labels, topics, assignments and HCP steps from the semester outline (slides p. 25). Learning-cycle date ranges are inferred from the order of rows.

**Course phases** (slides p. 24)

- **Methods** (kick-off to 09.10): students understand the principles of generative AI and prompt engineering.
- **Group Projects** (09.10 to 13.11): use LLMs to solve practical problems using cutting-edge research and practice insights.
- **Finalization** (13.11 to the final presentation): present the final outcomes and write a scientific paper describing the development process, the literature and the experimentation.

**Ambiguities in the schedule** (all go to the TA, §10)

- **Final presentation: 20.11 vs 11.12.** The overview gives session 5 "Final Presentation" the date "20.11 /11.12" (p. 24). The outline gives LC5 on 20.11 the topic "… Bias & Final Presentation" and lists a separate, unlabelled 11.12 session "Final Presentation" with "Presentation" in the challenge column (p. 25). Presentations may be on 11.12 only, split across both dates, or prepared on 20.11. Being presentation-ready by 20.11 is the safe plan (team assumption).
- **Room: BIM-4-033 vs BIN-2.A.10.** The overview prints BIM-4-033 under sessions 2–5 (p. 24). The outline's column header reads "FORM (BIN-2.A.10)" (p. 25) but never says it is a room. BIN presumably refers to Binzmühlestrasse (unverified). Check the UZH course catalogue or ask the TA.
- **LS/LC labels.** The outline labels the on-campus sessions LS1–LS3, then LC4 and LC5, and leaves 11.12 unlabelled (p. 25). "LC" also means "Learning Cycle": the online rows are "Learning Cycle 1–4", the slides "LC2: Paper Reading" (p. 26) and "LC3: Prompting Course" (p. 28) refer to those online cycles, and the lead-question table (p. 98) uses LC1–LC5 for lecture blocks. "LC4" can therefore mean the 13.11 session or the online cycle after it. This doc keeps the session labels as printed and writes "Learning Cycle N" for the online cycles.
- **13.11 naming:** "Method Session" (p. 24) vs "Coaching" (p. 25).
- **Kick-off time:** 15:00–16:00 (p. 24) vs 13:00–14:00 (p. 25). In the past; no longer relevant.
- **Deadline:** printed "13.01.27 EOD" (pp. 24–25), read as Wednesday 13 January 2027, end of day. Time zone and exact cut-off are not stated.
- **Lecture content per date:** the outline gives LS3 the topic "NLP and LLM" (p. 25), while the lead-question table puts zero/few-shot, chain-of-thought and agentic frameworks in LC3, agents in LC4 and bias/ethics/legal in LC5 (p. 98; see §8.2). Mapping those blocks to dates is an inference.

## 3. Deliverables and grading

Weights from slides p. 30.

| Component | Weight | Due | Format / length | Notes |
|---|---|---|---|---|
| **Group innovation project** | **70%** | | | Team deliverables ("each team", p. 30) |
| Prototype creation and evaluation | 20% | Not stated | A prompt-engineering-based prototype that addresses a user-centred innovation, built and evaluated in small teams | "Both the technical and conceptual aspects" are assessed (p. 30). Criteria in §4.2, incl. `requirements.txt` (p. 32). HCP step 6 sits in Learning Cycle 4, before 20.11 (p. 25; inference) |
| Scientific paper | 30% | Wed 13.01.2027 EOD | 8–12 pages, ACM format; "in correct Format" (p. 24) | Documents the development process, technical implementation, evaluation and user-centred design of the prototype (p. 30). Criteria in §4.3 |
| Mid-term pitch + final presentation and discussion of paper and prototype | 20% | Pitch Fri 30.10.2026; final presentation 20.11 and/or 11.12 | Pitch: 2 min (p. 25). Final presentation length not stated | Each team presents its main contribution, implementation and evaluation and answers questions (p. 30). Criteria in §4.1. That the 30.10 "Campus Pitch" is the graded "mid-term pitch" is an inference |
| **Individual assessment** | **30%** | | | Graded per student (p. 30) |
| Individual handbook chapter | 30% | Wed 13.01.2027 EOD | About 2,500–3,500 words; "organized according to the given template"; detailed guidance at an "[Overleaf link]" that is only a placeholder on the slide (pp. 30, 34) | One per student, i.e. five for our team. Independently authored, research-based, on a seminar-related topic; "topics will be given and distributed at the beginning of the seminar" (p. 30). Must synthesise literature, include concrete examples or an evaluation, and critically discuss limitations and responsible use. Criteria in §4.4 |

**"Chapter" = the individual handbook chapter.** The outline says "Paper and Chapter Submission" (p. 25); the overview says "Paper and Chapters Submission in correct Format" (p. 24); the grading slide and criteria define the individual handbook chapter (pp. 30, 34).

**Not specified in deck part 1**

- Submission channel (OLAT, e-mail, Git link) for paper, chapters and prototype, and whether the prototype has its own deadline.
- Which ACM template applies, and whether references and appendices count towards the 8–12 pages. The course material contains 15 exemplar PDFs in `course-material/chi-lbw-examples/` (14 distinct papers, all CHI Extended Abstracts; the slides never mention "Late-Breaking Work", the label comes from the folder name and three original file names), which suggests a CHI EA / LBW-style format (inference; see [paper-writing-guide.md](paper-writing-guide.md)).
- Length and format of the final presentation; content of the 2-minute pitch beyond the presentation criteria.
- Attendance rules (the teaching contract only asks for "active participation", p. 10), group size ("small teams", p. 30), API access or credits, and AI-use rules beyond the GenAI use statement in the handbook chapter (p. 34).

**Repo state relevant to grading:** the repo root has `pyproject.toml` and `uv.lock` but no `requirements.txt` (2026-10-20), while p. 32 explicitly asks for a `requirements.txt` with all packages and version numbers.

## 4. Assessment criteria

### 4.1 Presentation (slides p. 31)

Criteria for content:
- The presented idea is innovative.
- Logical structure: clearly recognisable and goal-oriented.
- Content points are sensibly weighted.
- Literature: selection and presentation show careful treatment of the topic.
- **The hypothesis is well-founded and can be empirically tested.**
- **Research design and procedure are scientifically sound, correct and suitable** for investigating the present context.

Language and formalities:
- Clarity, volume, intelligibility.
- **Time keeping.**
- **Page numbers and references on the slides.**
- Visualisations and other media used sensibly.

### 4.2 Prototype (slides p. 32)

Technical execution:
- **The tool must effectively integrate generative AI and clearly demonstrate prompt-engineering techniques.**
- It is functional and demonstrates the core features and the users' requirements.
- The code is well organised, documented and follows software-development best practices.
- The use of libraries and frameworks is justified and optimised; **add a `requirements.txt` with all packages and version numbers.**

User experience:
- Intuitive UI that lets users interact with the AI effectively without unnecessary complexity.
- Clean, professional UI/UX aligned with the tool's purpose.
- Attention to visual design, navigation and **user feedback mechanisms**.

Implication (inference): the generative-UI layer must not hide the prompting work. Prompts, experiment logs and evaluation results should be visible in the repo and in the demo.

### 4.3 Written group paper (slides p. 33)

Criteria for content: the structure of a typical scientific paper:
1. Introduction / motivation
2. Literature review / theoretical background
3. **Derivation of hypotheses**
4. Description and justification of the methodological approach
5. Presentation of results
6. Discussion of central results linked to existing literature
7. Main contributions and implications for theory and practice
8. Limitations

Language and formalities:
- Logical structure.
- Conceptual precision; central terms are defined and explained.
- Literature selection and presentation.
- Correct data analysis and comprehensible presentation of results.
- In-depth discussion of results and limitations.

### 4.4 Individual handbook chapter (slides p. 34, p. 30)

Criteria for content: the structure of a handbook chapter: introduction; background and key concepts; student-defined explanatory sections; limitations and responsible use; summary; questions and tasks; answers and solutions; critical thinking question; **GenAI use statement**; references.

Language and formalities:
- Logical structure.
- Conceptual precision; central terms are defined and explained.
- Literature selection and presentation.
- Concrete examples or evaluation, and sensible use of figures, tables, questions, tasks and references.
- Readable textbook style and in-depth discussion of limitations and responsible-use considerations.

From p. 30: about 2,500–3,500 words, independently authored, research-based, graded individually, following the given template.

## 5. The Human-Centered Prompting (HCP) method

The course's prescribed project method: six steps (slides p. 29, repeated p. 87) grouped into three phases (p. 71). The semester outline ties each step to a session (p. 25; §2).

### 5.1 The six steps

| Step | Key questions | Goal | Methods / task | Required outputs |
|---|---|---|---|---|
| **1 Problem understanding** | Who is the user group? What is the user's main goal? What is the main challenge in reaching it? What is the user input? | Define and understand the problem from a human-centred perspective | Conduct **at least 6–8 initial user interviews** on users' tasks, goals and challenges | (1) Insights into user needs, pain points and challenges. (2) **Corpus of human input text, at least 10 real-world examples** |
| **2 Solution understanding** | Who are the experts for solving the problem? How would the ideal expert help users achieve their goal? What is the ideal outcome? | Define the ideal solution outcomes and the gold standard | **Sketching sessions** with users to visualise ideal outcomes, and **interviews with experts** | (1) Defined gold standard and solution goals, incl. the ideal help/support for the user. (2) **Gold-standard collection of 10 ideal solutions from human experts** |
| **3 Prompt engineering** | Which prompting techniques can be used? How do models and parameters affect the output? What does the initial output look like? Which techniques were used, and why? How effective were the prompts? How did model choice and parameters influence the output? | Generate initial prompts that take the problem (step 1) to an ideal solution (step 2) | Apply various techniques with different models and parameters to the **user texts from step 1** to artificially produce the ideal solutions of step 2. **Document techniques, models, parameters and results** | (1) Initial set of prompts and generated outputs. (2) **Comprehensive report on prompt effectiveness and techniques.** (3) **Hypothesis-based testing** |
| **4 Prompt evaluation** | How closely do outputs match the gold standard? What feedback did users provide? Which prompts performed best? | Evaluate generated solutions against the gold standard; test prompts with users | Compare outputs with the step-2 gold standard. **User-centric:** test the prompts with real users solving the task (**at least 6–8**). **Metric-centric:** define a metric and compare the outputs | (1) Best-performing prompts identified. (2) Final prompts chosen |
| **5 Iteration & refinement** | What changes were made to the prompts? How did they affect the output? How much closer is the output to the ideal solution? | Refine prompts and solutions based on feedback | Iteratively adjust prompts and techniques based on the evaluations | (1) Improved outputs closer to the gold standard |
| **6 Prototype deployment** | How can the app/prototype be developed? How does it solve the original problem? How well does it meet user needs and expectations? | Deploy the final solution in a small "GPT-powered app/prototype" | Develop and deploy the solution using the selected best prompts | (1) **A functional GPT app or prototype that solves the original problem** |

**Required quantities at a glance**

- ≥ 6–8 initial user interviews (step 1; p. 29). The "at least 5–8 user interviews" on p. 91 belongs to Task Area 4; our Task Area 3 gives no number (p. 90). We did 8 ([interview-guide.md](../project/interview-guide.md) §2.1).
- ≥ 10 real-world human input examples in a corpus (step 1).
- 10 ideal solutions from human experts as the gold standard (step 2), plus sketching sessions with users and expert interviews.
- Documented techniques × models × parameters on the step-1 inputs, with hypothesis-based testing (step 3).
- User-centric evaluation with ≥ 6–8 real users plus a metric-centric evaluation with a defined metric (step 4).

### 5.2 Three phases and the cycle

| Phase | Activity → output (slides p. 71) |
|---|---|
| **1st: human-centred approach to solution development** (pp. 73–75) | Problem understanding → (1) human-generated inputs, (2) insight into needs, pains and gains. Solution understanding → (1) golden standard, (2) human-generated solutions |
| **2nd: prompt development** (pp. 76–84) | Prompt engineering (loop) → (1) report of prompt effectiveness, (2) initial set of prompts. Prompt evaluation → (1) final prompts. Iteration and refinement (loop) → (1) best-performing prompt |
| **3rd: technical implementation** (p. 85) | Testing of technical aspects → test report. Testing with users (loop) → test report. Completion of prototype → finished prototype/agent. Continuous improvement (loop) → list of weaknesses and improvements |

**Cycle** (p. 72): step 1 feeds step 2, and both feed step 3. Steps 3 and 4 run back and forth. Step 4 leads to step 5, which loops back to step 3 or moves on to step 6 (prototype). An outer circle shows that the whole process repeats.

### 5.3 Phase 1: problem and solution understanding

**Step 1** (slides p. 74):
- Gain a clear understanding of the use case, exactly according to the users' requirements. The bot's function can be basic (e.g. searching the web) or specific (e.g. scheduling a sales meeting between an employee and a client).
- Interview end users: what task they need to accomplish, where they face challenges and pain points, and what they need to accomplish the task.
- Check whether the use case suits a dialogue, using the **"Conversation Fit" features**. These are not defined anywhere in deck part 1 (§10).
- Linked resources: https://www.interaction-design.org/literature/article/how-to-conduct-user-interviews (interview tips) and https://www.nngroup.com/articles/interview-guide/ (example interview guide). The course also provides `course-material/learning-material/how-to-conduct-interviews_handout.pdf`; the team guide is [interview-guide.md](../project/interview-guide.md).

**Step 2** (slides p. 75):
- Expert perspective: interview experts to understand how a solution to the problem is structured; use the user interviews to guide the expert questions; **develop a task for experts to collect solution examples**.
- User perspective: run sketching sessions with users. What should an ideal solution look like? What do they expect from it?
- Bring the insights from both groups together to **define the rules for the gold standard**.

### 5.4 Phase 2: prompt development

**Step 3** (slides p. 77):
- Develop an initial set of prompts. Test them with different input texts, models and model parameters, using a hypothesis-based testing approach.
- Build a report based on the hypotheses covering the models and parameters used, the prompt conditions, the text examples, and every combination tested (slide example: "gpt-4o + prompt 1 + text 2 / gpt-4o + prompt 1 + text 3 / …").
- Tips: start with a short prompt and work your way up; shorter is better; test the prompt with "bad" inputs.

**Hypothesis-based testing** (slides p. 78):

> "If [Variable], then [Result], because [Rationale]."

| Part | Meaning |
|---|---|
| Variable | The element that is changed. Isolate it for an A/B test (two different versions) |
| Result | The predicted result. Use data to determine the size of the effect |
| Rationale | Which assumptions are proven false in a drawn or lost experiment? |

**Worked example: emoji A/B test** (slides p. 79)

| Item | Content |
|---|---|
| Hypothesis (H2, confirmed) | If the evaluation bot uses limited emojis instead of many, users find this more appealing, as this does not make the survey lose its seriousness and still brings a certain looseness and interaction |
| Reason for H2 | Split opinion in survey 1 |
| Variants | Bot A: few emojis. Bot B: many emojis |
| Metrics | Appealing use; sympathy (likeability scale) |
| Success criteria (slide: "Requirement") | 20% more "rather/very appealing" for A; at least 70% likeability |
| Results | "Appealing" agreement: A 9 of 13 (69%) vs B 4 of 11 (36%), a lead of 33 points. Likeability: A 73%, B 65% |
| Decision | Use emojis only a little |

**A/B testing example** (slides p. 81):
- Target: a quantitative survey to confirm assumptions, test unclear trends from the first survey, and counteract the lack of specificity in the implementation to date.
- Setting: about 35 possible users; an online survey via Google Forms with two different surveys. Chatbot A with survey A (13 participants), chatbot B with survey B (11 participants), about 10 minutes per survey.
- Aspects queried: demographics, **7 predefined hypotheses**, and general scales and questions to tighten the design principles.
- Procedure: develop chatbots A and B → run surveys → evaluate and analyse the results in Excel → implement the learnings in the chatbot.
- The participant numbers match the emoji example, so both slides probably describe the same study (inference).

**Step 4** (slides p. 80):

| Approach | What | Methods / measures |
|---|---|---|
| User-centric | Develop a task for users to interact with your prompts | Open-answer feedback; post-use user interviews; direct comparison; (quasi-)experimental evaluation; field A/B tests with actual users; online experiment with recruited users; lab experiment controlling additional influences |
| Metric-centric | Evaluate the prompts' output from a technical perspective | Response accuracy, completion time, consistency, satisfaction, … Tools: LangChain evaluation, "specifically for agents" (https://python.langchain.com/docs/guides/evaluation/; outdated: on 2026-10-20 it redirects to the general LangChain overview, not an evaluation page); SuperGLUE benchmark for more traditional NLP tasks (https://super.gluebenchmark.com/) |

Tip: prioritise the feedback by the major deficiencies that must be fixed to fit the gold standard (p. 80). The glossary defines testing/evaluation as comparing outputs with a gold standard, user feedback or a defined metric (p. 161).

**Step 5 refinement tips** (slides p. 84):
- Refine the best-performing prompts: identify what is missing in the outputs and figure out how to instruct the model to address it.
- Try other techniques: a step-by-step structure, zero-shot prompting, few-shot prompting.
- Add details for relevance: "a story for kids" vs "a story for kids aged 4-7".
- Contextualise the model with an expert role: "you are an excellent expert with 10 years of experience".
- Reformulate instead of adding new instructions; keep it concise.
- Use edge cases and bad-input examples.

### 5.5 Phase 3: technical implementation (slides p. 85)

| Activity | Key questions | Output |
|---|---|---|
| Testing of technical aspects | How is it done (in-house or outsourced)? Which aspects are tested, and how? | Technical test report |
| Testing with users (loop) | How is it done? How do we get honest responses? Will users use the conversational agent the way it was designed? | User test report |
| Completion of prototype | What does it take to complete it? When are we satisfied? How many loops will we make? | Finished prototype |
| Continuous improvement (loop) | How do we improve the agent? How do we solve problems that could not be solved? How does the agent learn through NLP and AI? | List of weaknesses and improvements |

### 5.6 Research-method background (slides pp. 82–83)

- **Research in information systems** (p. 82): principles are (1) accuracy, (2) falsification, (3) research questions and hypotheses, (4) a systematic approach via quantitative methods, qualitative methods or design science research. Reference: Recker, J. (2012). *Scientific Research in Information Systems: A Beginner's Guide*. Springer, Heidelberg. https://www.springer.com/cn/book/9783642300479
- **Hypothesis** (p. 83): the empirical formulation of a proposition as a testable relationship between two or more variables. It must specify the variables and a directional or causal relationship (construct → construct, + or −), and it must allow the collection of meaningful data to evaluate it (principle of falsification).
- **Quantitative approach** (p. 83): generate models, theories and hypotheses → develop measurement instruments and methods → collect empirical data, partly through experimental control and manipulation of variables → model and analyse the data → evaluate the results.
- **Consequence:** the presentation is graded on a well-founded, empirically testable hypothesis and a sound research design (p. 31), and the paper on the derivation of hypotheses and a justified methodological approach (p. 33). A working demo alone does not meet the criteria (inference).

## 6. Task areas

| Area | Motivation (condensed) | Target group | Expert group | Literature to include |
|---|---|---|---|---|
| **1 Intelligent writing assistant** (p. 88) | Help people write a specific text type (motivation letter, essay, peer feedback, sales email, CV, creative writing) using the HCP method; prefer a small domain (~300–500 words) and one feedback/outcome dimension | General users who write such texts | Experienced writers | *A Design Space for Intelligent and Interactive Writing Assistants* (https://dl.acm.org/doi/10.1145/3613904.3642697); *A Cognitive Process Theory of Writing* (https://www.jstor.org/stable/356600) |
| **2 Intelligent tutoring tools** (p. 89) | Personalised learning support before, during or after an exercise or lecture; one subject and one concrete support (e.g. adaptive feedback, self-regulated learning) | Students | Students / lecturer | *The Power of Feedback* (https://www.jstor.org/stable/4624888) |
| **3 Generative user interfaces** (p. 90) | Generative UIs tailor not only content but also its graphical representation; investigate potential, benefits and challenges, **with a particular focus on educational contexts** | Students | Students / lecturer | Kyungho Lee (2025), *Towards a Working Definition of Designing Generative User Interfaces*, DIS '25 Companion, pp. 489–495, https://doi.org/10.1145/3715668.3736365; https://medium.com/design-bootcamp/generative-ui-the-future-of-dynamic-user-experiences-880b1781fcf4; https://uxdesign.cc/an-introduction-to-generative-uis-01dcf6bca808 |
| **4 Open** (p. 91) | Any problem area; creative solutions welcome. **The group is responsible for checking that the task fits the HCP method.** Groups "will have access to conduct at least 5–8 user interviews and gather information from experts" | A user group you can easily reach | An expert group you can easily reach | **Embed the solution in at least 2–3 key papers** |

Group formation (p. 93) was an in-class activity: form groups, pick a task area, discuss problem ideas, present the result in 2 minutes.

**Our task area: 3 "Generative User Interfaces"**

Per Lukas on 2026-11-13. Until then these docs assumed Task Area 4 "Open" and treated Task Area 3 as an overlap.

![Slide for Task Area 3 "Generative User Interfaces" (slides p. 90)](../../course-material/slides/task-area-3_generative-user-interfaces.png)

- **What fits:** the heart of Para-Oracle is a generative UI. The LLM chooses and fills interactive components in the chat, such as a clickable launch-site map, instead of answering in text only ([generative-ui-a2ui.md](../project/generative-ui-a2ui.md)).
- **What needs an argument:** the slide asks for "a particular focus on their applications in an educational context", with students as the target group and students or lecturers as experts (p. 90). Our users are paraglider pilots; our experts are instructors and experienced pilots. A possible bridge (inference; check with the TA, §10): 6 of 8 interviewees are newly licensed pilots who are still learning to plan flights, and several asked for explanations, a checklist and a plan review "as a trainer" ([CLAUDE.md](../../CLAUDE.md), "Interview findings"). Flight instructors would then stand in for lecturers.
- **Literature:** the paper must include Kyungho Lee (2025) and the two blog posts on the slide (p. 90). The design space by "Lee et al. (2023)" on p. 92 (task, user, interaction/UI/system, technology, ecosystem) can describe the UI; it appears to be the same work as the Task Area 1 DOI 10.1145/3613904.3642697 (inference), which resolves to Mina Lee et al., *A Design Space for Intelligent and Interactive Writing Assistants*, CHI 2024, so the slide's year 2023 is probably off.
- **Interview count:** Task Area 3 gives none, so the HCP table's ≥ 6–8 applies (p. 29; inference). The "at least 5–8" interviews and the "2–3 key papers" on p. 91 are Task Area 4 rules.
- The NLP difficulty ranking rates closed-domain conversation as medium and open-domain conversation as hard (p. 104), which supports the narrow scope (paragliding trip planning in the Swiss Alps).

## 7. Platform guidance (slides p. 86)

| | Low-code | Code |
|---|---|---|
| Platform | Add-ons to LangChain: FlowiseAI (https://flowiseai.com/), Langflow (https://github.com/logspace-ai/langflow; the repo now lives at https://github.com/langflow-ai/langflow) | Python or JavaScript |
| Pros | Drag and drop; pre-selected workable chains; easier transfer to business settings without coders | Daily-updated state of the art; modifiable; easier to build a novel solution |
| Cons | Depends on small developer teams; rigid | Requires coding skills |

The existing repo is Python (`extract_launch_site_data.py`, `scrape_hikeandfly_routes.py`, `airspace_briefing.py`), i.e. the "Code" option. The paper should state why code was chosen over low-code, e.g. the novel generative UI and live data integration (suggestion). Step 6 speaks of a "GPT-powered app" (p. 29); whether other LLM providers are acceptable is open (§10).

## 8. Self-study

### 8.1 Learning cycles

| Cycle | When | Content | Status per slides |
|---|---|---|---|
| Learning Cycle 1 | after 18.09 | DeepLearning.AI "AI for Everyone", https://www.deeplearning.ai/courses/ai-for-everyone/ (p. 25) | Marked **optional** |
| Learning Cycle 2 | 09.10–30.10 | Foundations of NLP and LLM; paper reading, see §8.3 (pp. 25–27) | Not marked optional |
| Learning Cycle 3 | 30.10–13.11 | "Complete the prompt engineering course by Andrew Ng": *ChatGPT Prompt Engineering for Developers*, https://www.deeplearning.ai/short-courses/chatgpt-prompt-engineering-for-developers/; the slide screenshot shows "in collaboration with OpenAI", Isa Fulford and Andrew Ng, 1 hour, "Beginner to Advanced", "Free for a limited time" (p. 28) | Not marked optional; no proof of completion mentioned |
| Learning Cycle 4 | 13.11–20.11 | Working on your challenge (p. 25) | – |

### 8.2 Lecture blocks and lead questions (slides p. 98)

| Block | Topic | Lead question |
|---|---|---|
| LC1 | Introduction and perspective of GenAI | What's your biggest opportunity or concern with AI right now? |
| LC1 | Dimensions of business innovation with GenAI | Where in your business could AI create the most impact? |
| LC1 | Human-Centered Prompting | What's your AI use case in the next 90 days and how to get started? |
| LC2 | Foundations of NLP and machine learning | What do you/your employees need to understand about AI to make better decisions? |
| LC2 | Large language models | What would change your mind about using LLMs in your organisation? |
| LC3 | Prompt engineering: zero-shot & few-shot prompting | How do/will your teams actually use GenAI tools? |
| LC3 | Prompt engineering: chain-of-thought prompting & agentic frameworks | How much should AI decide on its own? How to organise AI pipelines with traditional data science? |
| LC4 | Agentic AI | What is agentic AI? |
| LC4 | Defining and building AI agents | How to build AI use cases with novel agentic frameworks? How to define agents? |
| LC5 | Bias, ethics and legal of AI | What could go wrong with AI, and who is responsible? |

### 8.3 Learning Cycle 2 reading list (slides pp. 26–27)

Short notes in italics are team notes, not from the slides.

1. Brown, T. B., et al. (2020). Language models are few-shot learners. *NeurIPS 33*. https://proceedings.neurips.cc/paper/2020/hash/1457c0d6bfcb4967418bfb8ac142f64a-Abstract.html (*GPT-3; few-shot in-context learning*)
2. Guo, B., et al. (2023). How close is ChatGPT to human experts? Comparison corpus, evaluation, and detection. *arXiv*. https://doi.org/10.48550/arXiv.2301.07597 (*human vs ChatGPT answers; relevant to the expert gold standard*)
3. Madaan, A., et al. (2023). Self-Refine: Iterative refinement with self-feedback. *NeurIPS 36*. https://proceedings.neurips.cc/paper_files/paper/2023/hash/91edff07232fb1b55a505a9e9f6c0ff3-Abstract-Conference.html
4. Ouyang, L., et al. (2022). Training language models to follow instructions with human feedback. *NeurIPS 35*. https://doi.org/10.52202/068431-2011 (*InstructGPT / RLHF*)
5. Phoenix, J., & Taylor, M. (2024). *Prompt Engineering for Generative AI*. O'Reilly Media. https://www.oreilly.com/library/view/prompt-engineering-for/9781098153427/
6. Schulhoff, S., et al. (2024). The Prompt Report: A systematic survey of prompt engineering techniques. *arXiv*. https://doi.org/10.48550/arXiv.2406.06608 (*taxonomy of techniques; good master reference*)
7. Stiennon, N., et al. (2020). Learning to summarize with human feedback. *NeurIPS 33*. https://proceedings.neurips.cc/paper/2020/hash/1f89885d556929e98d3ef9b86448f951-Abstract.html
8. Sundberg, L., & Holmström, J. (2024). Innovating by prompting: How to facilitate innovation in the age of generative AI. *Business Horizons, 67*(5), 561–570. https://doi.org/10.1016/j.bushor.2024.04.014
9. White, J., et al. (2023). A prompt pattern catalog to enhance prompt engineering with ChatGPT. *arXiv*. https://doi.org/10.48550/arXiv.2302.11382 (*persona, template, flipped-interaction patterns*)
10. Yao, S., et al. (2023). ReAct: Synergizing reasoning and acting in language models. *ICLR*. https://openreview.net/forum?id=WE_vluYUL-X (*reasoning interleaved with tool calls; fits a weather/data-fetching agent*)
11. Zamfirescu-Pereira, J. D., et al. (2023). Why Johnny can't prompt: How non-AI experts try (and fail) to design LLM prompts. *CHI 2023*. https://doi.org/10.1145/3544548.3581388
12. Zhuo, J., et al. (2024). ProSA: Assessing and understanding the prompt sensitivity of LLMs. *Findings of EMNLP 2024*, 1950–1976. https://doi.org/10.18653/v1/2024.findings-emnlp.108 (*supports testing prompt variants*)
13. Ziegler, D. M., et al. (2019). Fine-tuning language models from human preferences. *arXiv*. https://doi.org/10.48550/arXiv.1909.08593

## 9. Project checklist (derived)

Every required artefact from §3–§5 with a **suggested** repo location. None of these folders exist yet (2026-10-20); the locations are proposals for the team to confirm, not course requirements. Interview artefacts go into the repo only as pseudonymised notes (P1…Pn): no recordings, identifiable transcripts or contact data.

**Before the pitch (30.10)**
- [ ] 2-minute pitch slides: user group, problem, idea, one testable hypothesis; page numbers and references on the slides; rehearse for time (pp. 25, 31) → suggested `presentations/2026-10-30-pitch/`
- [ ] Send the open questions in §10 to the TA

**Step 1: problem understanding**
- [ ] Consent declaration for interviewees ([meetings.md](../project/meetings.md)) → suggested `research/consent/` (blank template only; signed forms never go into git)
- [ ] ≥ 6–8 user interviews with pilots, planned for 8 (pp. 29, 91) → suggested `research/interviews/`
- [ ] Synthesis of user needs, pain points and gains (pp. 29, 71) → suggested `research/interviews/synthesis.md`
- [ ] "Conversation Fit" check of the use case (p. 74) → suggested `research/conversation-fit.md`
- [ ] Corpus of ≥ 10 real-world pilot inputs (p. 29) → suggested `research/corpus/`
- [ ] Bad-input and edge-case examples for later testing (pp. 77, 84) → suggested `research/corpus/edge-cases/`

**Step 2: solution understanding**
- [ ] Expert interviews (p. 75) → suggested `research/expert-interviews/`
- [ ] Expert task for collecting solution examples (p. 75) → suggested `research/gold-standard/expert-task.md`
- [ ] Sketching sessions with users (p. 75) → suggested `research/sketches/`
- [ ] Gold-standard rules combining both perspectives (p. 75) → suggested `research/gold-standard/rules.md`
- [ ] 10 ideal expert solutions for the corpus inputs (p. 29) → suggested `research/gold-standard/`

**Step 3: prompt engineering**
- [ ] Hypotheses in "If …, then …, because …" form with success criteria set in advance (pp. 78–79) → suggested `experiments/hypotheses.md`
- [ ] Versioned prompts (p. 29) → suggested `prompts/`
- [ ] Experiment log of model × prompt × input text × parameters × output (p. 77) → suggested `experiments/runs/`
- [ ] Report on prompt effectiveness and techniques (p. 29) → suggested `experiments/report.md`

**Step 4: prompt evaluation**
- [ ] Defined metric and metric-centric comparison against the gold standard (p. 80) → suggested `evaluation/metric-centric/`
- [ ] User-centric evaluation with ≥ 6–8 users (p. 29) → suggested `evaluation/user-study/`
- [ ] Best-performing and final prompts selected (p. 29) → suggested `prompts/final/`

**Step 5: iteration and refinement**
- [ ] Iteration log: what changed and how much closer to the gold standard (p. 29) → suggested `experiments/iterations.md`

**Step 6 and phase 3: prototype**
- [ ] Deployed prototype using the selected prompts (p. 29) → suggested `app/`
- [ ] `requirements.txt` with all packages and versions (p. 32) → repo root, exported from the app backend with `cd app/backend && uv export --format requirements.txt --no-hashes --no-emit-project -o ../../requirements.txt` (see `app/README.md`)
- [ ] Documented code and setup instructions (p. 32) → suggested `README.md` at the repo root
- [ ] User feedback mechanisms in the UI (p. 32) → `app/`
- [ ] Technical test report (pp. 71, 85) → suggested `evaluation/technical-test-report.md`
- [ ] User test report (pp. 71, 85) → suggested `evaluation/user-test-report.md`
- [ ] List of weaknesses and improvements (pp. 71, 85) → suggested `evaluation/weaknesses.md`
- [ ] Rationale for code vs low-code and for libraries/frameworks (pp. 32, 86) → suggested `docs/project/decisions.md`

**Final deliverables**
- [ ] Final presentation slides (p. 31) → suggested `presentations/final/`
- [ ] 2–3 key papers that embed the solution (p. 91) → suggested `paper/references.bib`
- [ ] Paper, 8–12 pages, ACM format, due 13.01.2027 EOD (pp. 30, 33) → suggested `paper/`
- [ ] Five individual handbook chapters with GenAI use statements, due 13.01.2027 EOD (pp. 30, 34) → written in the course template (Overleaf link pending); suggested `handbook/<name>/` for drafts

## 10. Open questions for the TA

**Schedule and logistics**
1. Final presentation: 20.11, 11.12, or split across both (p. 24 "20.11 /11.12"; p. 25)? How long is it, and what format?
2. Room: BIM-4-033 (p. 24) or BIN-2.A.10 (outline header, p. 25)? Does it apply to all remaining sessions incl. 11.12?
3. Is attendance at the on-campus sessions mandatory, incl. the 13.11 coaching?
4. Is the 30.10 "Campus Pitch, 2 min" the graded "mid-term pitch" (p. 30)? What must it contain, are slides required or allowed, and who presents?
5. When will lecture deck part 2 be distributed?

**Deliverables and submission**
6. Which ACM template applies to the paper (e.g. sigconf or CHI Late-Breaking Work)? Do references and appendices count towards the 8–12 pages (p. 30)?
7. Submission channel for paper, chapters and prototype (OLAT, e-mail, Git link)? Does the prototype have its own deadline, and does a private GitHub repo with grader access suffice?
8. Handbook chapter: what is the Overleaf template link (placeholder on p. 34)? Which topic is assigned to each of our five members (topics "given and distributed at the beginning of the seminar", p. 30)?
9. Do HCP steps 1–6 and the phase-3 reports have separate hand-ins, or are they documented in the paper only?
10. Are the Learning Cycle 2 paper reading and the Learning Cycle 3 DeepLearning.AI course mandatory or graded? Is proof of completion needed?

**Method**
11. Settled 2026-11-13: the "at least 5–8" interviews (p. 91) is a Task Area 4 rule, so the HCP table's ≥ 6–8 (p. 29) applies to us (inference; §6).
12. May the step-4 evaluation users be the same people as the step-1 interviewees? Is a formal study design (e.g. a within-subjects A/B test) expected?
13. Who counts as a "human expert" for the 10 gold-standard solutions? May team members who fly serve as experts?
14. What are the "Conversation Fit" features (p. 74)?
15. Our task area is 3 "Generative User Interfaces" (per Lukas, 2026-11-13). How strictly does its focus on educational contexts apply to a planner for mostly newly licensed pilots? May instructors and experienced pilots be the expert group instead of students or lecturers (p. 90)?

**Tools and policy**
16. "GPT-powered app" (p. 29): is any LLM provider acceptable (e.g. Anthropic Claude, Google Gemini, open models such as Apertus)? Does the course provide API access or credits?
17. Is a GenAI use statement also required in the group paper (it is required in the chapter, p. 34)? Are there rules on coding assistants for the prototype?
18. If the prototype has a JavaScript front end, what is expected in addition to the `requirements.txt` (p. 32), e.g. a lockfile?
