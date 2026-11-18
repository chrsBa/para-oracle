# Para-Oracle knowledge base

_Last updated 2026-11-13 (task-area slide in course material). Sources: the docs listed below and the files in [`../course-material/`](../course-material/)._

This folder holds the team's reference docs, distilled from the course material, the team Google Doc, the existing code, and web research done on 2026-10-20. The raw course material is in [`../course-material/`](../course-material/).

## Course

| Doc | What's in it |
|---|---|
| [course/course-overview.md](course/course-overview.md) | **Start here.** Schedule and deadlines, grading, assessment criteria, the Human-Centered Prompting method with its required artefacts, task areas, and open questions for the TA |
| [course/lecture-notes.md](course/lecture-notes.md) | Study sheet for lecture deck part 1: GenAI and business innovation, NLP/LLM foundations, the model landscape, limitations, the prompting techniques covered so far, and a glossary |
| [course/learning-material.md](course/learning-material.md) | "How People Use ChatGPT" (NBER 2025), Transformer, BERT, SpreadsheetLLM, and a guide to serialising our tabular data for the LLM |
| [course/paper-writing-guide.md](course/paper-writing-guide.md) | The 8–12-page ACM paper: analysis of the 15 exemplar CHI PDFs (14 distinct papers) and a proposed outline, research questions, hypotheses and study design for our paper |

## Project

| Doc | What's in it |
|---|---|
| [project/meetings.md](project/meetings.md) | Meeting notes, tasks and decision log (snapshot of the Google Doc) |
| [project/interview-guide.md](project/interview-guide.md) | Our interview guide, the course's interview guidance, a review of our guide, consent and privacy, the human-input corpus format, and coding |
| [project/generative-ui-a2ui.md](project/generative-ui-a2ui.md) | A2UI protocol research, alternatives, the recommended architecture, and the click-on-map flow |
| [project/data-sources.md](project/data-sources.md) | Weather, wind, launch-site, airspace, map and transport data sources, with licences, example API calls and wind-sector matching |
| [project/data-pipeline.md](project/data-pipeline.md) | The existing scrapers and airspace briefing: how to run them, output schemas, data-quality issues, conventions and next steps |

## Course material (`../course-material/`)

**Only the `.txt` files and one slide image are in git.** The image, `slides/task-area-3_generative-user-interfaces.png`, shows slides p. 90, the slide for our task area (added 2026-11-13). The PDFs are gitignored (`course-material/**/*.pdf`) to keep the repo small. Get them from the course platform or a teammate, and save them under the repo file names below, next to the matching `.txt`. Each `.txt` holds the extracted text of one PDF, with `===== PAGE N =====` markers so Claude and grep can search it and cite page numbers. N is the PDF page; the slide numbers printed on the slides differ.

To add new material, such as lecture deck part 2, create the `.txt` the same way. You need `pdftotext` (`brew install poppler`):

```bash
f=course-material/slides/new-file; : > "$f.txt"
for p in $(seq 1 "$(pdfinfo "$f.pdf" | awk '/^Pages/{print $2}')"); do
  echo "===== PAGE $p =====" >> "$f.txt"; pdftotext -layout -f "$p" -l "$p" "$f.pdf" - >> "$f.txt"
done
```

The files were renamed from the originals to avoid spaces and odd characters:

| Repo file | Original file name |
|---|---|
| `slides/prompt-engineering-uzh-2026_slides-part-1.pdf` | `Lecture Slides/202609_Prompt Engineering_UZH_(1_2).pdf` (part 1 of 2; part 2 not yet received) |
| `learning-material/chatterji-2025_how-people-use-chatgpt_nber-w34255.pdf` | `Learning Material/openAI usage (1).pdf` |
| `learning-material/how-to-conduct-interviews_handout.pdf` | `Learning Material/How to interview_en.pdf` |
| `learning-material/vaswani-2017_attention-is-all-you-need.pdf` | `Learning Material/Attention-is-all-you-need.pdf` |
| `learning-material/devlin-2019_bert.pdf` | `Learning Material/2019-BERT_Pre-training_of_Deep_Bidirectional_Transformers_for_Language_Understanding.pdf` |
| `learning-material/tian-2024_spreadsheetllm.pdf` | `Learning Material/SPREADSHEETLLM.pdf` |
| `chi-lbw-examples/2023_prog_programming-without-a-programming-language.pdf` | `Programming without a Programming Language- Challenges and Opportunities for Designing Developer Tools for Prompt Programming.pdf` |
| `chi-lbw-examples/2023_promptinfuser.pdf` | `PromptInfuser- Bringing User Interface Mock-ups to Life with Large Language Models.pdf` |
| `chi-lbw-examples/2023_mindfulness-awareness.pdf` | `Exploring the Use of Large Language Models for Improving the Awareness of Mindfulness.pdf` |
| `chi-lbw-examples/2023_closer-worlds.pdf` | `Closer Worlds- Using Generative AI to Facilitate Intimate Conversations.pdf` |
| `chi-lbw-examples/2024_educhat_advancing-knowledge-together.pdf` | `Advancing Knowledge Together- Integrating Large Language Model-based Conversational AI in Small Group Collaborative Learning.pdf` |
| `chi-lbw-examples/2024_autoethnography-custom-gpt.pdf` | `An Autoethnographic Reflection of Prompting a Custom GPT Based on Oneself .pdf` |
| `chi-lbw-examples/2024_we-need-structured-output.pdf` | `“We Need Structured Output”- Towards User-centered Constraints on Large Language Model Output.pdf` |
| `chi-lbw-examples/2024_lami-multimodal-hri.pdf` | `LaMI- Large Language Models for Multi-Modal Human-Robot Interaction.pdf` |
| `chi-lbw-examples/2024_vr-chatbots-autistic-job-communication.pdf` | `Exploring the Use of Large Language Model-Driven Chatbots in Virtual Reality to Train Autistic Individuals in Job Communication Skills.pdf` |
| `chi-lbw-examples/2024_storyprompt.pdf` | `StoryPrompt- Exploring the Design Space of an AI-Empowered Creative Storytelling System for Elementary Children.pdf` |
| `chi-lbw-examples/2025_mindmate_reflective-writing-ca.pdf` | `chi25g-sub8677-cam-i48-3.pdf` (MindMate) |
| `chi-lbw-examples/2025_spatialearn_xr-reflective-writing.pdf` | `CHI_25_Spatial_Learning_LBW.pdf` (SpatiaLearn) |
| `chi-lbw-examples/2025_sketchai.pdf` | `SketchAI_CHI_2025_LBW-2.pdf` |
| `chi-lbw-examples/2025_memoire_rag-reflective-writing.pdf` | `chi25g-sub3269-cam-i48-2.pdf` (Memoire, camera-ready) |
| `chi-lbw-examples/2025_memoire_submission-draft.pdf` | `CHI_25_LBW___Memoire (1).pdf` (Memoire, anonymous submission draft) |

The course material is copyrighted and was distributed to course participants only. **Keep this repository private.**

## Not in the repo yet

These items will be needed but were not in the material received by 2026-10-20. Ask the TA or add them when they arrive:
- lecture deck part 2;
- the handbook-chapter Overleaf template and the topic list (the slide p. 34 link is a placeholder);
- the exact ACM paper template;
- the pitch format;
- the papers on the reading list (cited only, slides pp. 26–27);
- a UZH consent-form template;
- the submission channel.

The full list of open questions is in [course/course-overview.md](course/course-overview.md) §10.

## Editing these docs

These conventions keep the knowledge base trustworthy as it grows:
- Start each doc with `_Last updated YYYY-MM-DD. Sources: …_`.
- Give every non-obvious fact a source:
  - a repo path with a page (`slides p. 29`, the PDF page);
  - a code file and line;
  - or a URL.
- Keep the uncertainty markers: `(unverified)`, `(inference)`, `(team assumption)`. Don't state an inference as fact.
- Use English, scannable sections and tables. Avoid process narration ("I checked…").
- Don't include team members' or interviewees' personal contact data. Staff contacts from the slides are fine.
- When a decision is made, update [project/meetings.md](project/meetings.md) and the Google Doc.
- When sources conflict, the primary source wins: slides and code over docs. Flag the conflict instead of resolving it silently.
