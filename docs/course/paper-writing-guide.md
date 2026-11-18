# Paper-writing guide: CHI exemplars and the Para-Oracle paper

_Last updated 2026-11-13 (task area in §1.1 and §1.3); the rest reflects 2026-10-20. Sources: `course-material/slides/prompt-engineering-uzh-2026_slides-part-1.pdf` (slides p. 24–25, 29–34, 78, 87, 90–91); the 15 PDFs in `course-material/chi-lbw-examples/`; [course-overview.md](course-overview.md); [data-pipeline.md](../project/data-pipeline.md)._

This guide covers what the course requires for the group paper, what the 15 exemplar PDFs (14 distinct papers) do, and an outline, hypotheses, study designs and logging plan for our own 8–12-page ACM paper (due **Wed 13.01.2027, EOD**).

**Citation convention.** "MindMate p. 4" means PDF page 4 of that exemplar's file (see the catalogue in §2). Every PDF has a `.txt` extraction next to it with `===== PAGE N =====` markers. Memoire page numbers refer to the camera-ready unless marked "(draft)". "(W)" marks papers co-authored by Prof. Wambsganss.

---

## 1. What the course requires

### 1.1 Hard requirements

| Requirement | Detail | Source |
|---|---|---|
| Length and format | "8–12-page scientific paper in ACM format" | slides p. 30 |
| Content scope | Documents the development process, technical implementation, evaluation and user-centred design of the prototype | slides p. 30 |
| Weight | 30% of the course grade (group project 70% = prototype 20% + paper 30% + pitch/final presentation 20%) | slides p. 30 |
| Deadline | "13.01.27 EOD", paper and handbook chapters "in correct Format" | slides p. 24–25 |
| Hypotheses | Presentation must have a "well-founded" hypothesis that "can be empirically tested" and a sound research design; paper rubric requires "derivation of hypotheses" | slides p. 31, p. 33 |
| Hypothesis form | "If [variable], then [result], because [rationale]." | slides p. 78 |
| Prompt engineering visible | Prototype must "clearly demonstrate prompt engineering techniques" (the paper is where we document them) | slides p. 32 |
| Method numbers (HCP) | ≥6–8 user interviews, corpus of ≥10 real user inputs, gold standard of 10 expert solutions, documented techniques × models × parameters, user-centric test with ≥6–8 users plus a metric-centric evaluation | slides p. 29 / p. 87 |
| Task-area literature | Our Task Area 3 "Generative User Interfaces" lists Kyungho Lee (2025), *Towards a Working Definition of Designing Generative User Interfaces*, DIS '25 Companion, pp. 489–495 (https://doi.org/10.1145/3715668.3736365), plus two blog posts (Medium "Design Bootcamp" and UX Collective). The area focuses on educational contexts; how that applies to pilots is open ([course-overview.md](course-overview.md) §6) | slides p. 90 |

### 1.2 Grading rubric for the written group work (slides p. 33) mapped to our paper

| Rubric item | Our section (see §6) | Exemplar to imitate |
|---|---|---|
| Introduction / motivation | 1 Introduction | Memoire p. 2, SpatiaLearn p. 2 |
| Literature review / theoretical background | 2 Related Work (separate section) | Mindfulness Sec. 2, StoryPrompt Sec. 2 |
| **Derivation of hypotheses** | 3 Hypotheses (own section) | SketchAI p. 2 states one; most exemplars have none |
| Description and justification of method | 4 System, 5 Method | Memoire Sec. 2–3, SpatiaLearn Sec. 3 |
| Presentation of results | 6 Results | MindMate Sec. 4, Memoire Sec. 4 |
| Discussion linked to existing literature | 7 Discussion | VR-Autism Sec. 5 (answers each RQ) |
| Contributions and implications for theory and practice | 1 (bullets) + 7 | SpatiaLearn p. 2 |
| **Limitations** | 8 Limitations and ethics | VR-Autism Sec. 6 (limitations), Mindfulness Sec. 3.7 (ethics) |

Language and formalities on the same slide: logical structure; conceptual precision with central terms defined; literature selection; correct data analysis and comprehensible results; in-depth discussion of results and limitations (slides p. 33). For us, "central terms" include generative UI, A2UI, tool calling, gold standard and launch orientation.

### 1.3 Still unclear (ask the TA)

- **Which ACM template.** Two-column (CHI EA / sigconf camera-ready) or single-column (review manuscript, as in the Memoire draft)? The same Memoire content is 8 pages two-column and 12 pages single-column, so the choice changes the effective length by about 1.5× (Memoire p. 2; Memoire draft p. 1).
- **Whether references and appendices count** toward the 8–12 pages. The slides do not say (slides p. 30).
- **Whether the exemplars are the official template.** The "Late-Breaking Work" label comes from file and folder names (the original file names of SpatiaLearn, SketchAI and the Memoire draft contain "LBW") and from Memoire's self-description. Slides part 1 never mentions CHI LBW or a specific template (only "ACM format", slides p. 30); part 2 is not in the repo yet. The 14 published PDFs are all CHI Extended Abstracts (the Memoire draft names no venue); only Memoire calls itself "this late-breaking work" (Memoire p. 1; Memoire draft p. 1).
- **RQs, hypotheses or both.** The rubric asks for hypotheses; most exemplars state RQs only. We plan both (see §6.3).
- **Other open points:** anonymised or named submission; whether a GenAI-use statement is required in the paper (it is required in the handbook chapter, slides p. 34); submission channel and whether code goes in with the paper; UZH ethics/consent requirements for user studies; whether a non-OpenAI model is acceptable (the HCP method says "GPT-powered app/prototype", slides p. 29); expected sample size and statistics; how the educational focus of our Task Area 3 applies to a planner for pilots (slides p. 90). The task area itself was settled on 2026-11-13: Task Area 3, not 4 "Open". See [course-overview.md](course-overview.md) §6 and §10.

---

## 2. Catalogue of the 15 exemplar PDFs

All files are in `course-material/chi-lbw-examples/`. Pages = total pages from the ACM reference line on p. 1 (or p. 2). All are two-column CHI EA camera-ready except the Memoire draft.

| # | File | Short name | Full title | Venue | Pp. | N and method | LLM used | Where prompts are reported |
|---|---|---|---|---|---|---|---|---|
| 1 | `2023_prog_programming-without-a-programming-language.pdf` | PROG | Programming without a Programming Language: Challenges and Opportunities for Designing Developer Tools for Prompt Programming | CHI EA '23, Hamburg | 7 | 8 (7 expert prompt writers, 1 novice); exploratory pilot sessions with 4 design probes | Not named | Example prompts as figures only (Figs. 2–3) |
| 2 | `2023_promptinfuser.pdf` | PromptInfuser | PromptInfuser: Bringing User Interface Mock-ups to Life with Large Language Models | CHI EA '23, Hamburg | 6 | 5 professional designers, design probe (~30 min); tool itself only informally tried by authors | A LaMDA version ("promptable like GPT-3") | Only inside figures (Figs. 1–3) |
| 3 | `2023_mindfulness-awareness.pdf` | Mindfulness | Exploring the Use of Large Language Models for Improving the Awareness of Mindfulness | CHI EA '23, Hamburg | 7 | 189 valid MTurk participants (of 209); 2×2×2 between-subjects online pilot; descriptive only | GPT-3, zero-shot | Both prompts verbatim in body (p. 3) |
| 4 | `2023_closer-worlds.pdf` | Closer Worlds | Closer Worlds: Using Generative AI to Facilitate Intimate Conversations | CHI EA '23, Hamburg | 15 (body ends p. 6) | 24 (12 pairs), between-subjects vs. shortened "fast-friends" baseline; Wilcoxon, Mann-Whitney U, thematic | DALL-E 2 (image model; no text LLM found) | Image prompt template described (p. 3) but not printed; 13-question game script in App. C; final image prompts in figure captions (Figs. 2–7) |
| 5 | `2024_educhat_advancing-knowledge-together.pdf` | EduChat | Advancing Knowledge Together: Integrating Large Language Model-based Conversational AI in Small Group Collaborative Learning | CHI EA '24, Honolulu | 9 | Formative: Wizard-of-Oz (3) + participatory design (5, incl. the 3); evaluation: 1 group of 3, surveys + focus group | GPT-3.5 | Segment-labelled excerpts in App. B (p. 9) |
| 6 | `2024_autoethnography-custom-gpt.pdf` | AUTO | An Autoethnographic Reflection of Prompting a Custom GPT Based on Oneself | CHI EA '24, Honolulu | 9 | N = 1, one-month autoethnography | GPT-4 (custom GPT) | Final instruction template in body (p. 4); chat excerpts in App. A |
| 7 | `2024_we-need-structured-output.pdf` | Structured Output | "We Need Structured Output": Towards User-centered Constraints on Large Language Model Output | CHI EA '24, Honolulu | 9 | Survey of 51 professionals (134 use cases) + informal tests with 5 experts | GPT-3.5-class model + FSM constrained decoding | Example prompts only inside UI figure (Fig. 2); survey instrument in App. A |
| 8 | `2024_lami-multimodal-hri.pdf` | LaMI | LaMI: Large Language Models for Multi-Modal Human-Robot Interaction | CHI EA '24, Honolulu | 10 | No user study; 4 scripted scenarios ("preliminary test") | GPT-4 tool calling, fixed seed | Excerpt in body; full system prompt, function docstrings, examples and raw log in App. A–B (pp. 7–10) |
| 9 | `2024_vr-chatbots-autistic-job-communication.pdf` | VR-Autism | Exploring the Use of Large Language Model-Driven Chatbots in Virtual Reality to Train Autistic Individuals in Job Communication Skills | CHI EA '24, Honolulu | 7 | 3 autistic trainees + 2 job coaches; lab session, focus group, interview; thematic | `gpt-3.5-turbo-16k-0613` | Two one-line system prompts verbatim in body (p. 3) |
| 10 | `2024_storyprompt.pdf` | StoryPrompt | StoryPrompt: Exploring the Design Space of an AI-Empowered Creative Storytelling System for Elementary Children | CHI EA '24, Honolulu | 8 | Formative: 3 teachers + 18 children; evaluation: 8 children + 3 HCI experts; 1–10 ratings, interviews | ChatGPT + custom-trained Stable Diffusion | Fragments only, in body (p. 4) |
| 11 | `2025_mindmate_reflective-writing-ca.pdf` | MindMate (W) | MindMate: Exploring the Effect of Conversational Agents on Reflective Writing | CHI EA '25, Yokohama | 9 | 10 formative interviews; field experiment N = 55, 3 between-subjects conditions; ANOVA / Kruskal-Wallis, Cohen's d | None (intent-based retrieval, by choice) | n/a |
| 12 | `2025_spatialearn_xr-reflective-writing.pdf` | SpatiaLearn (W) | SpatiaLearn: Exploring XR Learning Environments for Reflective Writing | CHI EA '25, Yokohama | 11 | N = 19, within-subjects (laptop vs. Vision Pro), randomised order; Likert, logs, interviews; no inferential stats | GPT-4 | Full system prompt in App. D (p. 11) |
| 13 | `2025_sketchai.pdf` | SketchAI (W) | SketchAI: A "Sketch-First" Approach to Incorporating Generative AI into Fashion Design | CHI EA '25, Yokohama | 7 | n = 29 apprentices; qualitative workshop (role-play, written reflections, focus group) | GPT-4 (prompt refinement, vision), GPT-4o-mini; Flux/Recraft/Bria image models | One refinement example (p. 3); system prompts not printed; analysis prompts and scripts available "at request" (p. 4) |
| 14 | `2025_memoire_rag-reflective-writing.pdf` | Memoire (W) | User-centric Reflective Writing Assistance: Leveraging RAG for Enhanced Personalized Support | CHI EA '25, Yokohama | 8 | N = 100, within-subjects classroom study; RM-ANOVA, Friedman, Wilcoxon (BH-corrected) | GPT-4o + text-embedding-3-small (RAG) | All 3 prompts verbatim as [System]/[User] templates in App. (p. 8) |
| 15 | `2025_memoire_submission-draft.pdf` | Memoire draft (W) | Same title as #14 | Anonymous review manuscript; ACM line reads "Anonymous Author(s). 2024", venue blank | 12 (single-column) | Same study as #14 | Same as #14 | App. pp. 11–12 |

**Memoire appears twice:** #14 is the camera-ready, #15 the anonymous single-column submission with line numbers (body pp. 1–8, references pp. 9–10, appendix pp. 11–12). Together they show how one paper looks at submission vs. publication.

**Closest style models (W):** Prof. Wambsganss co-authored MindMate (p. 1), SpatiaLearn (p. 1), SketchAI (p. 1) and Memoire (p. 1). MindMate and Memoire come from the same EPFL group (Neshaei, Käser); SpatiaLearn and SketchAI share Davis and Müller (Neshaei is also on SpatiaLearn, Käser on SketchAI). That these four best reflect what he expects is an inference, not a stated rule.

---

## 3. Per-paper summaries

### 3.1 Closest style models (W)

**MindMate** (`2025_mindmate_reflective-writing-ca.pdf`)
- **RQ:** RQ1, does a conversational-agent (CA) interface improve reflective texts; RQ2, how does it affect learners' experience (p. 2).
- **System:** Flask web app around Gibbs' reflective cycle with a guidance CA and a writing CA. The CA is intent-based retrieval (Chatomatic library; two experts wrote the intents, 16 of which instruct on reflective writing). The authors avoided generative LLMs for control and to avoid bias and hallucination (pp. 3–4). Designed after 10 interviews of ~15 min (p. 3).
- **Study:** 60–90-min in-class field experiment, 55 of 60 nursing/care apprentices; V1 CA+CA (n = 19), V2 CA + text boxes (n = 18), control (n = 18). TAM-style 1–7 constructs; two annotators scored texts (92% agreement on a 15% sample) (p. 4; Fig. 2 p. 5).
- **Finding:** V2 best. Reflection quality V2 > control (p < .05, d = .88); intention to use (d = .95) and enjoyment (d = .82) V2 > V1. Chat-based writing lost to plain text boxes because sequential questions made earlier answers hard to revisit (pp. 5–6; Tables 4–5 p. 9).
- **Borrow:** RQ1 outcome / RQ2 perception split; study-flow figure listing constructs; two-annotator rubric scoring; stats tables in the appendix; GitHub supplement link (p. 1). The chat-vs-text-box result is literature support for widgets over chat for structured input.

**SpatiaLearn** (`2025_spatialearn_xr-reflective-writing.pdf`)
- **RQ:** RQ1, how XR affects engagement and performance in LLM-supported reflective writing; RQ2, how learners perceive it; 3 contribution bullets (pp. 2–3).
- **System:** SwiftUI app on Apple Vision Pro and macOS; Flask back end calls GPT-4 and logs interactions (p. 3). System prompt (role, six Gibbs stages with example questions, procedure, one paragraph ≤150 words) refined by two researchers in a workshop; printed in full in App. D (p. 11).
- **Study:** within-subjects, randomised order, N = 19, 90–120 min, USD 60. 5-point Likert, quiz, log metrics (messages, text length, time, normalised efficiency), interviews coded by three researchers (deductive then inductive) into 4 categories / 20 subcategories (pp. 3–4; Table 1 p. 9). No inferential statistics.
- **Finding:** 89.4% found XR engaging (a 5.3% increase over the laptop); quiz 3.79 vs. 3.63. Participants felt slower in XR but measured efficiency was the same (0.35 vs. 0.34): perception and behaviour diverged (pp. 4–5; Table 2 p. 10). Table 2's "Total Time" has no unit.
- **Borrow:** small-N within-subjects design; procedure figure with minutes per step (Fig. 2 p. 4); log-based behaviour metrics next to self-report; full prompt in the appendix.

**SketchAI** (`2025_sketchai.pdf`)
- **RQ:** three RQs (perception of sketch-first UI, workflow tensions, future tool design) plus a stated hypothesis that sketch-first is more supportive, which the results contradicted (p. 2).
- **System:** SwiftUI tablet app; GPT-4 expands short user requests into detailed prompts and reads the canvas (vision); diffusion parameters reported (guidance scale 7.0–8.5; 50/30/25 inference steps; fallback 50→30) (pp. 3–4). Architecture as a sequence diagram in the appendix (Fig. 5 p. 7).
- **Study:** workshop with 29 fashion-design apprentices: demo, free exploration, two role-play briefs, post-it reflections, moderated discussion. Deductive analysis on 3 themes, assisted by GPT-4, o1 and noScribe, with researcher validation (p. 4).
- **Finding:** liked versatility (n = 8) and speed (n = 5); disliked accuracy (n = 12) and usability (n = 10); intention to use mixed; genAI may threaten creative identity, aversion may be a novelty effect (pp. 4–6).
- **Borrow:** an explicit hypothesis reported honestly when contradicted; disclosure of LLM-assisted analysis. **Avoid:** system prompts not printed (analysis prompts only "at request", p. 4); text says "four models" while Fig. 3 lists five; no limitations section.

**Memoire** (`2025_memoire_rag-reflective-writing.pdf`; draft `2025_memoire_submission-draft.pdf`)
- **RQ:** how learners perceive the usefulness and effectiveness of personalised RAG-based suggestions (p. 2); three contributions in prose; extends a GenAI-LA @ LAK 2025 workshop paper (p. 1).
- **System:** React app with 3 suggestion types (critical questions, autocomplete sentence, summary of the most similar past reflection). Retriever text-embedding-3-small (1536-dim, cosine); generator GPT-4o, chosen over LLaMA for speed and output quality. Prompts refined by 3 researchers rating relevance, coherence and quality (pp. 3–4).
- **Study:** N = 100 nursing apprentices, within-subjects, ≤60 min, randomised order; four 5-point items per suggestion type, drag-and-drop ranking, seven 7-point constructs, open feedback (p. 4; Fig. 2 p. 5).
- **Finding:** ratings did not differ (RM-ANOVA, BH-corrected), rankings did (Friedman χ²(2) = 9.62, p = .008); critical questions ranked first by 44, summaries last by 49; BH-corrected Wilcoxon critical questions vs. summary p = .021 (pp. 4–5). No effect sizes.
- **Borrow:** the most complete template for us: merged "Introduction and Related Work", System (Interaction Design / Suggestion Types / RAG Implementation), study-flow figure, diverging Likert chart, [System]/[User] prompt templates with `{placeholders}` and "Respond in the same language that the user uses" (p. 8).

### 3.2 Topically closest: LLM output that drives a UI

**PromptInfuser** (`2023_promptinfuser.pdf`)
- **RQ:** RQ1, how combining prompt programming with UI design changes prototyping; RQ2, how to support designers authoring LLM-infused mock-ups (pp. 1–2).
- **System:** Figma plugin with two bindings: input-output (a text element fills an `[[input]]` placeholder, the completion fills another element) and frame-change (a few-shot classification prompt with a stop word routes to a Figma frame) (pp. 3–5).
- **Study:** design probe with 5 professional designers (~30 min, incl. a 10-min weather-to-outfit mock-up task); tool evaluated only by the authors' own observations (pp. 2, 5–6).
- **Finding:** UI and prompt co-evolve (P1 changed the prompt to output a list to fit a UI list, Fig. 1); prompt decomposition forces UI changes; debugging prompts derails users (pp. 2–6).
- **Borrow:** intent classification that routes to a UI "frame" is the same idea as choosing which widget to render. **Avoid:** 5 references, no tool evaluation, no limitations.

**Structured Output** (`2024_we-need-structured-output.pdf`)
- **RQ:** RQ1, real-world use cases for output constraints; RQ2, benefits; RQ3, GUI vs. natural language for expressing them (p. 2).
- **Study:** two-week online survey (fall 2023, USD 10, IRB) of 51 experienced prompt designers at one company → 134 use cases, inductive analysis (p. 2).
- **Finding:** taxonomy (Table 1 p. 3): format/template 26.1%, multiple choice 23.9%, valid JSON 16.4%, length 16.4%. A user-facing benefit is fitting UI bounds (Table 2 p. 4). GUI preferred for low-level constraints, natural language for high-level ones (Fig. 1 p. 5).
- **System:** ConstraintMaker compiles GUI constraints into a regex enforced by FSM constrained decoding on a GPT-3.5-class model; informal tests with 5 experts (pp. 5–7).
- **Borrow:** UI-rendering output must be guaranteed valid (schema / structured-output mode); keep the task prompt separate from the format constraint; taxonomy tables for qualitative results.

**LaMI** (`2024_lami-multimodal-hri.pdf`)
- **Goal:** no formal RQs; replace hand-designed robot behaviour flows with GPT-4 tool calling steered by guidance, atomic actions and examples (pp. 1–2).
- **System:** Scene Narrator → Planner (GPT-4 tool API, 8 atomic functions) → Expresser; failed actions return RESULT/SUGGESTION feedback; rule-based "thinking" gestures cover 1–5 s latency; fixed seed (pp. 2–5).
- **Study:** 4 scripted scenarios, no participants, no quantitative measures (pp. 5–6).
- **Finding (lessons, p. 6):** medium-granularity functions work best (single-fact functions bloat the context, all-in-one dumps are less reliable); a stop() function helps; ~3 examples suffice for unfamiliar outputs; feedback during latency raises tolerance.
- **Borrow:** appendix with full system prompt, function docstrings, examples and a raw interaction log (pp. 7–10); figure colouring LLM vs. rule-based steps. **Avoid:** "Trovato and Tobin" template header left in; no limitations.

**PROG** (`2023_prog_programming-without-a-programming-language.pdf`)
- **Goal:** IDE-style support (highlighting, refactoring, autosuggest) for prompts that have no formal grammar; no RQs, three contribution bullets (pp. 1–2).
- **System:** four probes (TagStruct, SelectStruct with manual labelling; AutoStruct, AutoStruct+ inferring a "just-in-time grammar" with regex heuristics) (pp. 2–4). The model is never named.
- **Study:** 8 participants, 30–60-min video sessions; the authors say it was not a rigorous evaluation (pp. 4–5).
- **Finding:** structure inference must be automatic and "fail softly"; keep visual markup separate from the text sent to the model; users split between freeform and structured views (p. 5).
- **Borrow:** findings as full-sentence subheadings; "fail softly" as a design principle (fall back to text when a widget fails).

### 3.3 Other exemplars

**Mindfulness** (`2023_mindfulness-awareness.pdf`)
- **RQ:** three questions comparing LLM chatbots with video-based mindfulness methods (p. 3).
- **System:** two GPT-3 chatbots with zero-shot prompts giving identity, intent and behaviour per OpenAI guidelines; prompts verbatim in the body, plus a scripted first message and starter suggestions for users (p. 3).
- **Study:** "ablation-style" 2×2×2 between-subjects pilot, 189 valid MTurk participants, two 7-point items; separate ethics section (Sec. 3.7, p. 4).
- **Finding:** descriptive only; any chatbot removed the lowest overall-experience ratings; the informational bot wrote ~299 words per session vs. ~35 from users (pp. 4–5).
- **Borrow:** ethics subsection; starter suggestions. **Avoid:** four names for one condition (pp. 2–5).

**Closer Worlds** (`2023_closer-worlds.pdf`)
- **Goal:** two-player world-building game with DALL-E 2 images to foster intimate conversation; design hypotheses stated in the rationale (p. 3), contradicted moments reported (p. 4).
- **System:** React; turns of ≤20 words accumulate into a prompt template; hidden style tags ("cinematic lighting", "Studio Ghibli"); artificial loading delay to prompt talk (pp. 3–4).
- **Study:** 24 participants (12 pairs) vs. the validated "fast-friends" procedure; validated scales (IOS, IMI, NPS); Wilcoxon, Mann-Whitney U, thematic analysis (pp. 3–4).
- **Finding:** control produced more self-disclosure; similar closeness gains; game more enjoyable but mostly not significant (Tables 1–5, pp. 12–13). Recommends multiple choice instead of open text for users who struggle (p. 6).
- **Borrow:** comparison against an established baseline; disclosure of hidden prompt augmentation.

**EduChat** (`2024_educhat_advancing-knowledge-together.pdf`)
- **RQ:** does a facilitator bot meet three design goals (balanced participation, discussion stages, knowledge construction); how do students perceive it (p. 4).
- **System:** React/Node/Socket.io/Firebase chat; rule-based stage and participation layers + a GPT-3.5 "chime-in" gate (returns "CHIME" or a placeholder) + a GPT-3.5 behaviour layer; few-shot examples co-designed with students (p. 4; Fig. 3 p. 5).
- **Study:** Wizard-of-Oz (3 students) and participatory design (5 students, 2 months) before building; evaluation with one group of 3, surveys, focus group, IRB (pp. 2, 4).
- **Finding:** bot handled stage transitions but never challenged or connected ideas; students converged on an idea the bot raised (over-reliance) (pp. 4–5).
- **Borrow:** architecture figure separating rule-based and LLM parts; LLM-as-gate pattern; App. B prompts with segments labelled Instruction / Few-shot example / Syntax (p. 9).

**AUTO** (`2024_autoethnography-custom-gpt.pdf`)
- **RQ:** how to build a custom-GPT persona of oneself, and how doing so changes the author's view of chatbots and of herself (p. 1).
- **System:** custom GPT "Mimesis" in GPT Builder (GPT-4) with knowledge files and the Persona Pattern (pp. 2–4).
- **Study:** one-month autoethnography, N = 1, digital diary and narrative analysis; responses judged on human-likeness, retrieval accuracy, plausibility (p. 2).
- **Finding:** broke character, horoscope-like futures, verbose advice, demographic stereotyping, truncated instructions; fixing one issue broke another (pp. 3–5).
- **Borrow:** a diary of every prompt iteration. **Avoid:** citing a model's self-report as fact (ChatGPT's claimed ~4,096-token limit, which the author then equates with "around 1024 characters", p. 3).

**VR-Autism** (`2024_vr-chatbots-autistic-job-communication.pdf`)
- **RQ:** RQ1, user experience of a VR chatbot for job-communication training; RQ2, job coaches' perspectives (p. 2).
- **System:** Unity + Meta Quest; speech → `gpt-3.5-turbo-16k-0613` (chosen for availability, speed, token capacity) → text-to-speech; full history resent each turn; prompts say "Do not exceed 180 characters" because of a 20-s TTS cap; prompts kept in an editable text file (p. 3).
- **Study:** 3 trainees + 2 coaches, USD 30, ethics approval; two scenarios; focus group and interview; thematic analysis (p. 4).
- **Finding:** role-play worked, but one scenario drifted until a coach intervened: prompts need explicit requirements and ending criteria (pp. 5–6).
- **Borrow:** exact model snapshot with justification; numbered pipeline teaser (Fig. 1a). Session length is ambiguous (trainee session ≤60 min on p. 4 vs. "two-hour session" in the limitations, p. 6); check before citing.

**StoryPrompt** (`2024_storyprompt.pdf`)
- **RQ:** how a genAI storytelling tool can help elementary children co-create creative stories (p. 2).
- **Formative:** 3 teachers + 18 children in 3 focus groups → design implications DI#1–DI#5, cited inline in the feature descriptions (pp. 2–4).
- **System:** Unity; ChatGPT generates 8 keywords per scene (4 strongly, 4 weakly associated); ChatGPT → custom Stable Diffusion chain for comic images; only prompt fragments quoted (p. 4).
- **Study and finding:** 8 children + 3 HCI experts; ratings 1–10: system 8.75 ± 1.28, story 8.75 ± 0.88, images 7.75 ± 2.05 (pp. 4–5). Favourite-function counts use a denominator of 7 although 8 children took part (unexplained).
- **Borrow:** formative study → DI#n → feature traceability. **Avoid:** no full prompts.

---

## 4. Cross-paper synthesis

### 4.1 Format and length
- **Total:** 6–11 pages two-column for 13 of the 14 distinct papers; Closer Worlds reaches 15 only through appendices. References start on p. 6 in every two-column paper except Structured Output (p. 7), so the body is about 5–6 pages (roughly 3,500–5,300 words incl. front matter, rough automated estimates, unverified).
- **References:** 5 (PromptInfuser) to 78 (MindMate); typical 31–44.
- **Appendix:** 0 to ~7.5 pages (Closer Worlds pp. 8–15 is the extreme); holds prompts, function schemas, logs, instruments, stats and demographic tables, extra figures.
- **Implication:** our 8–12 pages is longer than an exemplar body. If references count and the format is two-column, budget ~7–8 body pages (inference; see §6.1).

### 4.2 Section order
Canonical order (deviations in brackets):
1. Title "Name: descriptive subtitle" (MindMate, SpatiaLearn, SketchAI, LaMI, PromptInfuser, StoryPrompt, Closer Worlds; Structured Output uses a quote).
2. Full-width teaser Fig. 1 on p. 1 in 8 of 14 (MindMate, SpatiaLearn, SketchAI, Memoire, LaMI, Mindfulness, VR-Autism, Closer Worlds).
3. Abstract (~120–200 words: problem → gap → system → study with N → key finding), CCS Concepts, Keywords.
4. Introduction: context → gap → explicit RQs (often as bullets) → 2–4 contribution bullets. Related work is folded into the introduction in 9 papers (PROG, PromptInfuser, Structured Output, LaMI, VR-Autism and all four (W) papers); a separate Related Work / Background section appears in Mindfulness, Closer Worlds, EduChat, AUTO and StoryPrompt.
5. Optional formative study → design goals or design implications (StoryPrompt, EduChat, MindMate, PromptInfuser, Structured Output).
6. System: interaction design with annotated screenshot, architecture, implementation stack in 1–2 sentences, model choice, prompting.
7. Method: participants (N, demographics, recruitment, compensation, consent/ethics), design, procedure, measures, analysis.
8. Results, usually organised by RQ.
9. Discussion (implications, answers to RQs), Limitations (section, paragraph, or missing), Conclusion / Future Work.
10. Acknowledgments, References, Appendix.

### 4.3 Study sizes and methods

| N | Paper | Design | Analysis |
|---|---|---|---|
| 0 | LaMI | scripted scenarios | lessons learned |
| 1 | AUTO | autoethnography | narrative analysis |
| 3 (+3 WoZ, +5 co-design) | EduChat | one group, pre/post + focus group | qualitative |
| 3 + 2 | VR-Autism | single lab session | thematic |
| 5 | PromptInfuser | design probe + interview | quotes by P-ID |
| 8 | PROG | exploratory pilot | qualitative |
| 8 + 3 experts (formative 3 + 18) | StoryPrompt | preliminary evaluation | descriptive, ratings |
| 19 | SpatiaLearn | within-subjects, randomised order | descriptive + content analysis |
| 24 | Closer Worlds | between-subjects vs. baseline | Wilcoxon, Mann-Whitney U, thematic |
| 29 | SketchAI | workshop | deductive coding, counts |
| 51 (+5) | Structured Output | survey (+ informal tests) | inductive coding, percentages |
| 55 (+10 interviews) | MindMate | between-subjects field experiment, 3 conditions | ANOVA/Tukey or Kruskal-Wallis/Dunn, Cohen's d |
| 100 | Memoire | within-subjects classroom study | RM-ANOVA, Friedman, Wilcoxon, BH correction |
| 189 | Mindfulness | 2×2×2 between-subjects online | descriptive |

- Studies are single sessions of 20–120 min (AUTO's one-month autoethnography is the exception). Every paper hedges ("preliminary", "pilot", "early insights") and promises a larger or longitudinal study.
- Only MindMate, Memoire and Closer Worlds report inferential statistics; only MindMate reports effect sizes.
- Common instruments: TAM-style constructs (usefulness, ease of use, intention to use, enjoyment), per-condition Likert items, ranking, rubric scoring by annotators, interaction logs, semi-structured interviews.

### 4.4 How prompts and models are reported

| Practice | Papers |
|---|---|
| Full prompts verbatim in appendix | Memoire (p. 8), SpatiaLearn (p. 11), LaMI (pp. 7–10); Closer Worlds prints the player-facing game script (App. C) and final image prompts in captions, but not its image prompt template |
| Labelled excerpts in appendix | EduChat (p. 9) |
| Short prompts verbatim in body | Mindfulness (p. 3), VR-Autism (p. 3), AUTO (p. 4) |
| Prompts only inside figures | PROG, PromptInfuser, Structured Output |
| Fragments only / withheld | StoryPrompt (p. 4) / SketchAI (system prompts not printed; analysis prompts "at request", p. 4) |
| Exact model snapshot | VR-Autism only (`gpt-3.5-turbo-16k-0613`) |
| Model choice justified | Memoire (GPT-4o over LLaMA), VR-Autism, MindMate (no LLM) |
| Sampling parameters | None reports temperature; LaMI reports a fixed seed; SketchAI reports diffusion parameters only |
| Prompt iteration described | expert rating (Memoire), researcher workshop (SpatiaLearn), co-design with students (EduChat), trial and error (VR-Autism), literature + repeated tests (Mindfulness), diary (AUTO) |

Techniques named across papers: zero-/few-shot, role/persona, output-length limits (SpatiaLearn 150 words, VR-Autism 180 characters), RAG, tool/function calling, LLM as classifier/gate, hybrid rule-based + LLM pipelines, prompt chaining, constrained decoding, hidden prompt augmentation, structured error feedback.

### 4.5 Figure and table conventions
- **Fig. 1:** annotated UI screenshot or end-to-end flow with callouts (F1–F6, A/B/C, numbered steps) that the text refers to.
- **Architecture/pipeline diagram:** EduChat Fig. 3 (rule-based vs. LLM legend), VR-Autism Fig. 1a, LaMI Fig. 3/5, SketchAI Fig. 5.
- **Study-flow diagram** with conditions, constructs and minutes: MindMate Fig. 2, SpatiaLearn Fig. 2, Memoire Fig. 2.
- **Results:** diverging stacked Likert bars (Memoire Fig. 3, Structured Output Fig. 1, SpatiaLearn Fig. 4, Mindfulness Fig. 2); mean/SD/p/d tables (MindMate, Closer Worlds); theme/subtheme/quote or taxonomy tables (SpatiaLearn Table 1, Structured Output Tables 1–2).
- **Counts:** 0–6 figures (AUTO has none in the body, Closer Worlds one, LaMI six) and 0–2 tables in the body; more go to the appendix. Captions are full sentences that state the point.

### 4.6 Hypotheses in the exemplars
Only SketchAI (p. 2) and Closer Worlds (p. 3) state hypotheses, and both report them as (partly) contradicted. EduChat mentions "hypotheses" only generically. No exemplar derives a testable hypothesis from literature in a dedicated section, so this is where our paper must go beyond the exemplars (slides p. 33).

---

## 5. Weaknesses in the exemplars to avoid

- **No hypotheses** (12 of 14) and **no limitations discussion at all** (SketchAI, LaMI, PromptInfuser; Mindfulness and Closer Worlds mention limitations only in the conclusion or discussion, without a heading). Both are graded (slides p. 33).
- **Model not named or vague** (PROG; "GPT-4", "ChatGPT" without version elsewhere); **no sampling parameters** anywhere.
- **Prompts withheld or fragmentary** (SketchAI, StoryPrompt).
- **No evaluation of the final tool** (PromptInfuser, LaMI), or one only by the authors.
- **Statistics without effect sizes** (Memoire) or results only descriptive while the design invites tests (Mindfulness, SpatiaLearn).
- **Inconsistent naming** of one condition (Mindfulness: four names) and **text vs. figure mismatch** (SketchAI: "four models" vs. five).
- **Template leftovers** ("Trovato and Tobin" header, duplicated emails in LaMI).
- **Too few references** (PromptInfuser: 5).
- **Unclear durations or denominators** (VR-Autism ≤60-min trainee session vs. "two-hour session"; StoryPrompt x/7 with 8 children); unitless table values (SpatiaLearn "Total Time").
- **Citing model self-reports as fact** (AUTO's token/character claim).
- **Over-reliance not measured** although observed (EduChat); safety-critical framing would make this mandatory for us.

---

## 6. Proposed outline for the Para-Oracle paper

### 6.1 Page budget (team assumption: two-column ACM, references counted)

| # | Section | Content | Pages |
|---|---|---|---|
| – | Title, abstract, CCS, keywords, Fig. 1 | "Para-Oracle: …"; abstract 150–200 words | 0.75 |
| 1 | Introduction | Problem (weather, wind, site and airspace data are scattered; spatial decisions are poorly served by text), gap, RQs, 3 contribution bullets | 0.75 |
| 2 | Related Work | Generative UI (Lee 2025, slides p. 90); structured output (Structured Output); prompt-UI co-design (PromptInfuser); tool calling (LaMI, ReAct); RAG/grounding (Memoire); chat vs. structured input (MindMate, Closer Worlds); over-reliance (EduChat) | 1.0 |
| 3 | Hypotheses | Derivation of H1–H5 from §2 (see §6.3) | 0.5 |
| 4 | Para-Oracle | 4.1 Design process (HCP steps 1–2: interviews, input corpus, gold standard, DI#n); 4.2 Interaction design (Fig. 1 callouts); 4.3 Architecture (Fig. 2); 4.4 Prompt engineering (techniques, model + version + parameters, iterations) | 1.75 |
| 5 | Method | Study B (gold standard), Study A (users): participants, design, procedure (Fig. 3), measures, analysis | 1.0 |
| 6 | Results | By RQ/hypothesis; Table 1, Fig. 4; themes with counts and P-IDs | 1.25 |
| 7 | Discussion | Link to literature; implications for theory and practice | 0.75 |
| 8 | Limitations and ethics | Safety-critical domain, data freshness, small N, novelty effect, model non-determinism | 0.4 |
| 9 | Conclusion | | 0.2 |
| – | References | ~30–45 entries | 1.0–1.5 |
| – | Appendix | See §6.6 | 2–3 |

The rows up to the conclusion sum to ~8.35 pages; with references and appendix the total is ~11.4–12.9 pages, so the appendix must shrink if it counts toward the 12-page limit. If the template is single-column, multiply by ~1.5 (Memoire 8 → 12 pages) and cut the appendix first.

**Candidate title (team assumption):** "Para-Oracle: Exploring Generative User Interfaces in a Conversational Assistant for Paragliding Trip Planning". **Contributions:** (1) the system and its prompt/tool/UI-schema design; (2) a gold-standard evaluation of prompt configurations; (3) a preliminary user study comparing text-only and generative-UI chat, with design implications.

### 6.2 Safety framing (must appear in Intro, System and Limitations)
Para-Oracle is decision support, not a go/no-go authority ("This briefing may be incomplete or even incorrect. The user is responsible to verify all presented information. All liability is disclaimed.", `CLAUDE.md`). The paper should cover grounding in real data, showing sources and data timestamps, how uncertainty is shown, fallback to text when a widget fails, over-reliance, and the fact that go/no-go thresholds are team heuristics that must be reviewed by an experienced pilot (`CLAUDE.md`). Known data caveats to report: the committed airspace briefings are a snapshot dated 2026-10-15 without DABS (live point queries include DABS); hike&fly routes have no coordinates; wind text has 129 spellings and O/NO/SO means E/NE/SE in German but W/NW/SW in French/Italian ([data-pipeline.md](../project/data-pipeline.md)).

### 6.3 Candidate RQs and hypotheses

- **RQ1 (prompt engineering, metric-centric):** Which prompt configuration (tool grounding, few-shot examples, structured output) best reproduces the expert gold standard for flight-day plans?
- **RQ2 (outcome, user-centric):** How does a generative-UI chat affect planning efficiency and plan quality compared with a text-only chat?
- **RQ3 (perception):** How do pilots perceive generative-UI vs. text-only chat in usefulness, ease of use and trust?

| ID | Hypothesis (If / then / because) | Derived from | Test |
|---|---|---|---|
| H1 | If pilots plan with the generative-UI chat (map click to pick a launch, wind/forecast widgets) instead of text-only chat, then they reach a complete plan in less time and with fewer turns, because structured selection replaces free-text disambiguation of places and dates. | MindMate p. 6; Closer Worlds p. 6; Structured Output p. 5 | Study A logs; Wilcoxon signed-rank (RQ2) |
| H2 | If pilots use the generative-UI chat, then they rate perceived usefulness and ease of use higher, because launch orientation vs. wind direction and airspace limits are easier to judge on a map than in prose. | TAM constructs (MindMate, Memoire); perception ≠ behaviour (SpatiaLearn p. 5) | Study A questionnaire + ranking (RQ3) |
| H3 | If the model answers through tool calls on curated site, weather and airspace data instead of from its parametric knowledge, then its recommendations match the expert gold standard more often and contain fewer factual errors, because it cannot invent sites or conditions it was given explicitly. | Memoire (RAG); LaMI (tool calling); HCP step 3–4 (slides p. 29) | Study B rubric scores (RQ1) |
| H4 | If wind-sector fit is computed in code from language-normalised wind data and passed to the model, instead of the model reading the raw multilingual wind text, then wind-sector matching errors drop, because German O/NO/SO and French/Italian O/NO/SO denote opposite directions. | [data-pipeline.md](../project/data-pipeline.md); "compute deterministic things in code" rule (`CLAUDE.md`) | Study B items with French/Italian sites (RQ1) |
| H5 | If the model requests widgets through small strict-schema UI tools (the server builds the A2UI message) instead of writing A2UI JSON itself from prose format instructions, then a higher share of assistant turns render as valid widgets, because the output space is constrained to the schema. | Structured Output pp. 3–7; [generative-ui-a2ui.md](../project/generative-ui-a2ui.md) | Study B automated validity rate (RQ1) |

Report every hypothesis outcome, including rejected ones (SketchAI p. 2 is a model for this).

### 6.4 Candidate study designs

**Study B: expert-scored gold-standard comparison (metric-centric; run first, HCP steps 3–4).**
- Inputs: ≥10 real user requests from the interviews; gold standard: 10 ideal expert solutions (slides p. 29). See [interview-guide.md](../project/interview-guide.md).
- Variants: incremental ablation (inference, after Mindfulness's "ablation-style" design): V0 zero-shot without tools → V1 + tools → V2 + few-shot → V3 + structured output; at least two models with fixed, documented parameters (slides p. 29). Repeat each input × variant several times because outputs are non-deterministic (team assumption: 3–5 runs).
- Scoring: two raters (experienced pilots or instructors), blind to variant, using a rubric: launch suits wind direction and strength; rain/thunderstorm risk flagged; airspace restrictions mentioned; landing reachable; no invented sites or values; safety caveat present. Agreement on an overlap sample (MindMate: 92% on 15%) or Cohen's κ.
- Automated metrics: schema validity of UI messages, tool-call correctness, latency, tokens, cost.
- Analysis: Table 1 (variant × model × criterion); with 10 items, mainly descriptive, Friedman/Wilcoxon only as supporting evidence.

**Study A: within-subjects user study, text-only vs. generative-UI chat (user-centric).**
- Participants: ≥6–8 pilots (slides p. 29); target 12–16 so order and scenario can be fully counterbalanced (team assumption). Mixed licence levels; report flying experience.
- Conditions: identical model, core prompt, tools and data; only the output channel differs (text vs. A2UI components, see [generative-ui-a2ui.md](../project/generative-ui-a2ui.md)). This isolates the UI effect.
- Tasks: two matched scenarios (different region/date) on frozen data snapshots, so all participants see the same conditions; 2×2 Latin square over condition order × scenario.
- Procedure (~55 min, Fig. 3): consent + pre-survey (5) → tutorial (5) → task 1 (12) + questionnaire (3) → task 2 (12) + questionnaire (3) → ranking + semi-structured interview (15).
- Measures: time to plan, turns, typed vs. clicked inputs, widget errors/fallbacks (logs); plan quality on the Study B rubric; 7-point TAM items (usefulness, ease of use, intention to use), per-condition Likert, optional SUS; preference ranking; interview.
- Analysis: Wilcoxon signed-rank with effect size r; diverging Likert chart; thematic analysis with counts and P-IDs. Hedge as preliminary; discuss order, learning and novelty effects (SketchAI).
- Optional before building: Wizard-of-Oz test of the map-click flow (EduChat) and design implications DI#1…n from the interviews (StoryPrompt).

### 6.5 Figure plan

| Fig. | Content | Model |
|---|---|---|
| 1 (teaser, p. 1) | Annotated chat with map widget: request → map click on launch → wind/forecast widget → recommendation with sources and timestamps; callouts F1–Fn | Memoire Fig. 1, MindMate Fig. 1, SketchAI Fig. 1 |
| 2 (architecture) | Deterministic data layer (`extract_launch_site_data.py`, `scrape_hikeandfly_routes.py`, `airspace_briefing.py`, weather sources) → tools → LLM orchestration (model + version) → A2UI messages → renderer → user events back to the LLM; LLM vs. deterministic parts colour-coded | EduChat Fig. 3, VR-Autism Fig. 1a |
| 3 (study flow) | Study A procedure with minutes, conditions and measures | SpatiaLearn Fig. 2, MindMate Fig. 2 |
| 4 (results) | Diverging Likert bars per condition + paired plot of time/turns | Memoire Fig. 3 |
| Table 1 | Study B scores per variant × model × rubric criterion | MindMate Tables 4–5 |

### 6.6 Appendix plan

| App. | Content | Model |
|---|---|---|
| A | Full system prompt(s) verbatim as [System]/[User] templates with `{placeholders}`; segments labelled (Role / Instruction / Few-shot / Format / Safety) | Memoire p. 8, EduChat p. 9, SpatiaLearn p. 11 |
| B | Tool / function schemas with descriptions | LaMI App. A.2 |
| C | UI component schema (A2UI component catalogue) with one example message | none of the exemplars (our addition) |
| D | One full example session: turns, tool calls and results, UI messages, user events | LaMI App. B |
| E | Prompt iteration history (version, date, change, reason, Study B score) | AUTO diary; HCP step 5 |
| F | Gold-standard rubric, scoring sheet, inter-rater agreement | MindMate Table 2 |
| G | Study instruments: scenarios, questionnaire items, interview guide | Structured Output App. A, StoryPrompt App. A–B |
| H | Demographics and full statistics tables; link to code/supplement | MindMate Tables 3–5, p. 1 GitHub link |

The repo is private, so the team must decide how to share code and supplements (public mirror, archive, or "on request").

---

## 7. What to log from now on

Every number and prompt in the paper must be traceable to a logged artefact. None of the exemplars reports sampling parameters (§4.4); logging them is an easy way to do better.

| What | Minimum fields | Feeds |
|---|---|---|
| Prompt versions | prompt ID, file path, git commit, date, author, change note; prompts kept as files in the repo, never only in a UI (VR-Autism p. 3) | §4.4, App. A, App. E |
| Model and parameters | provider, exact model snapshot ID, temperature, top_p, max tokens, seed, tool-choice and structured-output settings, date | §4.4, Table 1 |
| Experiment runs (Study B) | run ID, input ID, prompt ID, model config, full output, tool calls with arguments and results, UI JSON + validity, latency, tokens, cost, timestamp | Table 1, H3–H5 |
| Data snapshots | which site/weather/airspace data version each run or scenario used, with retrieval timestamp | Reproducibility, limitations (data freshness) |
| Interaction logs (Study A) | pseudonymous participant ID, condition, order, scenario; every turn, widget render and click with timestamp; typed vs. clicked; errors and fallbacks | H1, Fig. 4, App. D |
| Evaluation data | raw questionnaire answers, rubric scores per rater, agreement sample, interview notes/transcripts, codebook and coded segments | §6 Results, App. F–H |
| Formative material | interview notes (count toward 6–8), input corpus (≥10), gold standard (10 expert solutions), sketches | §4.1, Study B |
| Decision log | date, decision, alternatives, rationale (e.g. model choice, A2UI, tool granularity) | Design rationale, Discussion |
| GenAI use | where LLMs were used for transcription, coding or writing, and how humans validated it (SketchAI p. 4) | Method, possible GenAI statement |

Conventions (team assumption): append-only JSONL, one event per line, ISO-8601 UTC timestamps; freeze model snapshot and prompt version before each study and record both; never log API keys; pseudonymise participants and keep consent forms and raw recordings outside git.
