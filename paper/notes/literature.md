# Literature for the Para-Oracle paper

73 works are cited in the draft, and 30 more are listed as further candidates.

This annotated bibliography groups the literature by theme. It says which papers the draft already cites and which further papers we could cite. Every entry comes from a literature search for this paper. A second pass checked each entry's metadata against the publisher's or the official record, and its claim against the abstract or full text. Verification states:

- *verified*: the metadata and claim are confirmed.
- *claim partly supported*: use the wording given here, which is narrower than the first search result.

BibTeX for every cited entry is in `paper/references.bib`.

## Generative user interfaces and the prototype's frameworks

**Cited in the draft**

- **Lee (2025).** Towards a Working Definition of Designing Generative User Interfaces. *Companion Publication of the 2025 ACM Designing Interactive Systems Conference (DIS '25 Companion), Funchal, Portugal. ACM, New York, NY, USA*. <https://doi.org/10.1145/3715668.3736365>
  - `lee2025workingdefinition` · cited in 1 Intro, 2 Related work, 8 Discussion · verified
  - Lee proposes a working definition: a generative user interface is one that is created, refined or evolved through computational generative processes, with AI systems contributing to its design, implementation or adaptation. Such interfaces come out of collaboration between human designers, AI assist tools and agents, and end users.
- **Jovanovic (2024).** Generative UI: The Future of Dynamic User Experiences. *Bootcamp (Medium publication), blog post, 15 March 2024. Accessed 2026-12-15*. <https://medium.com/design-bootcamp/generative-ui-the-future-of-dynamic-user-experiences-880b1781fcf4>
  - `jovanovic2024genui` · cited in 2 Related work · verified
  - Practitioner writing describes generative UI as interfaces that are generated and adapted in real time from the user's intents, needs and context, so different users may get different designs.
- **O'Neill (2024).** An introduction to Generative UIs. *UX Collective (uxdesign.cc), blog post, 29 August 2024. Accessed 2026-12-15*. <https://uxdesign.cc/an-introduction-to-generative-uis-01dcf6bca808>
  - `oneill2024genui` · cited in 2 Related work · verified
  - O'Neill defines a generative UI (GenUI) as an interface that adapts to, or processes, context such as inputs, instructions, behaviours and preferences through generative AI models (e.g., LLMs) to enhance the user experience.
- **Pott et al. (2026).** Personalization Of Information Systems: A Taxonomy and Research Agenda For Generative User Interfaces. *ECIS 2026 Proceedings (European Conference on Information Systems), Track 17: IS Development and Project Management*. <https://aisel.aisnet.org/ecis2026/isd_pm/isd_pm/3>
  - `pott2026taxonomy` · cited in 1 Intro, 2 Related work · verified
  - Pott et al. note that personalisation in information systems has mostly adapted content and functionality, while the user interface itself stayed predefined and static. They describe generative UIs as using generative AI to generate front-end code, building and adapting interface components at runtime from users' needs, preferences and context.
- **Pott et al. (2026).** Generative User Interfaces: A Definition and Design Space. *arXiv preprint arXiv:2612.10732 (not peer-reviewed)*. <https://doi.org/10.48550/arXiv.2612.10732>
  - `pott2026definition` · cited in 2 Related work, 8 Discussion · verified
  - A recent interdisciplinary systematic literature review (preprint) defines generative UIs as moving beyond predefined interfaces by generating interface elements and interaction flows at runtime in response to user input. It characterises systems along four dimensions (User, Task, Interaction and Technology) with 30 categories and 151 codes.
- **Leviathan et al. (2026).** Generative UI: LLMs are Effective UI Generators. *arXiv preprint arXiv:2604.09577 (Google Research; not peer-reviewed)*. <https://doi.org/10.48550/arXiv.2604.09577>
  - `leviathan2026generativeui` · cited in 2 Related work · verified
  - Google Research reports that a modern LLM, properly prompted and given the right set of tools, can robustly produce high-quality custom UIs for virtually any prompt. When generation speed was ignored, human raters overwhelmingly preferred these UIs over standard markdown answers. They were still worse than pages made by human experts, but at least comparable in 50% of cases.
- **Chen et al. (2026).** Generative Interfaces for Language Models. *Findings of the Association for Computational Linguistics: ACL 2026, San Diego, California, United States. Association for Computational Linguistics*. <https://doi.org/10.18653/v1/2026.findings-acl.74>
  - `chen2026generativeinterfaces` · cited in 2 Related work · verified
  - Chen et al. argue that the linear request-response format of LLM chat makes interaction inefficient in multi-turn, information-dense and exploratory tasks. They propose that LLMs respond to queries by proactively generating task-specific UIs, using structured interface-specific representations and iterative refinement.
- **Vaithilingam et al. (2024).** DynaVis: Dynamically Synthesized UI Widgets for Visualization Editing. *Proceedings of the CHI Conference on Human Factors in Computing Systems (CHI '24), Honolulu, HI, USA. ACM, New York, NY, USA*. <https://doi.org/10.1145/3613904.3642639>
  - `vaithilingam2024dynavis` · cited in 2 Related work · verified
  - DynaVis combines natural-language requests with UI widgets synthesized on the fly. After carrying out an edit described in natural language, it creates a persistent widget the user can interact with for further changes. Participants (n=24) preferred it over a natural-language-only interface, citing easier follow-up edits and more editing confidence from immediate visual feedback.
- **Moran & Gibbons (2024).** Generative UI and Outcome-Oriented Design. *Nielsen Norman Group (nngroup.com), article, 22 March 2024. Accessed 2026-12-15*. <https://www.nngroup.com/articles/generative-ui/>
  - `moran2024generativeui` · cited in 2 Related work · verified
  - Nielsen Norman Group describes a generative UI as one that AI generates dynamically in real time to fit an individual user's needs and context. It expects a shift to outcome-oriented design, where designers prioritise user goals and define constraints for the AI to operate within, rather than designing discrete interface elements.
- **Cai et al. (2005).** Natural Conversational Interfaces to Geospatial Databases. *Transactions in GIS*. <https://doi.org/10.1111/j.1467-9671.2005.00213.x>
  - `cai2005conversational` · cited in 2 Related work · verified
  - Talking to maps predates LLMs. Cai et al. model conversations with a GIS as human-computer collaborative activities and place a dialogue agent, GeoDialogue, between the user and a geographical information server.
- **AG-UI Protocol Contributors (2026).** AG-UI Overview (Agent User Interaction Protocol documentation). *Online documentation, https://docs.ag-ui.com. Accessed 2026-12-15*. <https://docs.ag-ui.com/introduction>
  - `agui2026` · cited in 2 Related work, 5 System · claim partly supported
  - Para-Oracle's frontend and backend talk over AG-UI, an open, lightweight, event-based protocol that standardises how agent state, UI intents and user interactions flow between an agent runtime and a user-facing application. AG-UI streams typed events: run lifecycle, text messages, tool calls (start, arguments, end, result), state snapshots and JSON Patch deltas, and custom events for application-specific data.
- **CopilotKit (2026).** CopilotKit: Bring Your Agent into Any App (documentation). *Online documentation, https://docs.copilotkit.ai. Accessed 2026-12-15*. <https://docs.copilotkit.ai/>
  - `copilotkit2026` · cited in 2 Related work · verified
  - The chat panel is built with CopilotKit, an open-source framework that connects apps to AI agents. It provides chat components, generative UI (the agent shows the app's own components, such as cards, charts or forms, in the chat), human-in-the-loop approval, and two-way shared state between UI and agent. Its Angular client offers several generative-UI paths.
- **Pydantic Services Inc. (2026).** Pydantic AI documentation. *Online documentation, https://ai.pydantic.dev (now served at https://pydantic.dev/docs/ai/). Accessed 2026-12-15*. <https://pydantic.dev/docs/ai/overview/>
  - `pydanticai2026` · cited in 5 System · verified
  - The backend agent is built with Pydantic AI, a typed, extensible Python agent framework whose agent loop works with many model providers (every model 'a string swap away') and supports tool calling. Its AG-UI integration serves agents to CopilotKit and other AG-UI frontends, with streamed events, frontend tools, shared state, custom events and tool-approval interrupts.
- **Google A2UI Team (2025).** Introducing A2UI: An open project for agent-driven interfaces. *Google Developers Blog, 15 December 2025. Accessed 2026-12-15*. <https://developers.googleblog.com/en/introducing-a2ui-an-open-project-for-agent-driven-interfaces/>
  - `a2ui2025` · cited in 2 Related work · verified
  - Google's A2UI is an alternative to Para-Oracle's hand-built cards. Agents describe UIs in a declarative JSON format that references a catalogue of trusted components (common ones and ones the client advertises), and the client renders them with its own native components (e.g., Lit, Angular, Flutter). Agent-generated UI therefore travels as data, not executable code, and can be carried over A2A or AG-UI.

**Further candidates**

- **Cheng et al. (2024).** BISCUIT: Scaffolding LLM-Generated Code with Ephemeral UIs in Computational Notebooks. *2024 IEEE Symposium on Visual Languages and Human-Centric Computing (VL/HCC), Liverpool, United Kingdom. IEEE*. <https://doi.org/10.1109/VL/HCC60511.2024.00012>
  - `cheng2024biscuit` · not cited yet · verified
  - BISCUIT adds an ephemeral UI step between a user's prompt and LLM code generation in JupyterLab: LLM-generated UI scaffolds based on the code context and the user's intentions. In a study with 10 novices, these UIs helped users understand the code, reduced the complexity of prompt engineering, and gave them a playground to explore different variables and iterate.

## Tool-using LLM agents, grounding and agent evaluation

**Cited in the draft**

- **Yao et al. (2023).** ReAct: Synergizing Reasoning and Acting in Language Models. *The Eleventh International Conference on Learning Representations (ICLR 2023)*. <https://openreview.net/forum?id=WE_vluYUL-X>
  - `yao2023react` · cited in 2 Related work · verified
  - Para-Oracle follows the ReAct pattern of LLM agents that interleave reasoning with actions that query external sources: the model decides which of its about 17 data tools to call before it answers. On HotpotQA and FEVER, ReAct's calls to a simple Wikipedia API reduced the hallucination and error propagation of chain-of-thought prompting and gave more interpretable task-solving trajectories [yao2023react].
- **Huang et al. (2025).** A Survey on Hallucination in Large Language Models: Principles, Taxonomy, Challenges, and Open Questions. *ACM Transactions on Information Systems, vol. 43, no. 2*. <https://doi.org/10.1145/3703155>
  - `huang2025hallucination` · cited in 1 Intro, 3 Hypotheses · verified
  - LLMs are prone to hallucination, i.e. generating plausible but non-factual content, and retrieval-augmented LLMs still face limits in preventing it [huang2025hallucination]. Our screening may show such a case: Sonnet made airspace claims after it had reported that the airspace feed was unavailable, although our launch-site data contain a matching remark (Q24).
- **Lewis et al. (2020).** Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks. *Advances in Neural Information Processing Systems 33 (NeurIPS 2020)*. <https://proceedings.neurips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html>
  - `lewis2020rag` · cited in 3 Hypotheses · verified
  - Conditioning generation on passages retrieved from a dense Wikipedia index made the generated language more specific, diverse and factual than a state-of-the-art parametric-only seq2seq baseline [lewis2020rag]. Para-Oracle applies the same grounding principle, but with live tool results (forecasts, launch sites, airspace) instead of a document index.
- **Gao et al. (2023).** PAL: Program-aided Language Models. *Proceedings of the 40th International Conference on Machine Learning (ICML 2023), Proceedings of Machine Learning Research, vol. 202*. <https://proceedings.mlr.press/v202/gao23f.html>
  - `gao2023pal` · cited in 3 Hypotheses · verified
  - LLMs often make logical and arithmetic mistakes when they solve a problem, even when they break it down correctly. Handing the solution step to a Python interpreter gave more accurate results than much larger models across 13 mathematical, symbolic and algorithmic tasks [gao2023pal].
- **Kambhampati et al. (2024).** Position: LLMs Can't Plan, But Can Help Planning in LLM-Modulo Frameworks. *Proceedings of the 41st International Conference on Machine Learning (ICML 2024), Proceedings of Machine Learning Research, vol. 235*. <https://proceedings.mlr.press/v235/kambhampati24a.html>
  - `kambhampati2024llmmodulo` · cited in 3 Hypotheses, 8 Discussion · verified
  - Kambhampati et al. argue that autoregressive LLMs cannot, by themselves, plan or verify their own output, and propose LLM-Modulo frameworks that combine LLMs with external model-based verifiers in a tight, bi-directional interaction [kambhampati2024llmmodulo].
- **Levy et al. (2024).** Same Task, More Tokens: the Impact of Input Length on the Reasoning Performance of Large Language Models. *Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers) (ACL 2024)*. <https://doi.org/10.18653/v1/2024.acl-long.818>
  - `levy2024sametask` · cited in 3 Hypotheses · verified
  - LLM reasoning got notably worse when the same questions were padded to longer inputs with text that added no task-relevant information, at lengths far below the models' technical maximum [levy2024sametask].
- **Liu et al. (2024).** Lost in the Middle: How Language Models Use Long Contexts. *Transactions of the Association for Computational Linguistics, vol. 12*. <https://doi.org/10.1162/tacl_a_00638>
  - `liu2024lost` · cited in 3 Hypotheses · verified
  - Language models do not use long input contexts robustly. On multi-document QA and key-value retrieval, performance was often highest when the relevant information was at the start or end of the context and dropped significantly when it was in the middle, even for explicitly long-context models [liu2024lostmiddle].
- **Chen et al. (2024).** FrugalGPT: How to Use Large Language Models While Reducing Cost and Improving Performance. *Transactions on Machine Learning Research (TMLR)*. <https://openreview.net/forum?id=cSimKw5p6R>
  - `chen2024frugalgpt` · cited in 3 Hypotheses · verified
  - Commercial LLM APIs differ in price by up to two orders of magnitude, and their performance varies across tasks and input queries. Adaptively selecting which LLMs to call for each query (an LLM cascade) matched the performance of the best individual LLM (GPT-4) with up to 98% lower cost on the authors' tasks [chen2024frugalgpt].
- **Sharma et al. (2024).** Towards Understanding Sycophancy in Language Models. *The Twelfth International Conference on Learning Representations (ICLR 2024)*. <https://proceedings.iclr.cc/paper_files/paper/2024/hash/0105f7972202c1d4fb817da9f21a9663-Abstract-Conference.html>
  - `sharma2024sycophancy` · cited in 1 Intro, 8 Discussion · corrected
  - Five state-of-the-art AI assistants consistently showed sycophancy, i.e. responses that match a user's beliefs rather than the truth, across four varied free-form text-generation tasks. The authors conclude that this behaviour is likely driven in part by human preference judgments that favour sycophantic responses [sharma2024sycophancy].
- **Yao et al. (2025).** τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains. *The Thirteenth International Conference on Learning Representations (ICLR 2025)*. <https://proceedings.iclr.cc/paper_files/paper/2025/hash/1b126cc38b8638e07bef37e7b2bb72bf-Abstract-Conference.html>
  - `yao2025taubench` · cited in 2 Related work, 8 Discussion · verified
  - τ-bench introduced pass^k, the chance that all k i.i.d. trials of a task succeed, to measure how reliably an agent behaves across repeated trials. Even state-of-the-art function-calling agents (gpt-4o) succeeded on fewer than 50% of tasks and were very inconsistent (pass^8 below 25% in the retail domain) [yao2025taubench].
- **Zheng et al. (2023).** Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. *Advances in Neural Information Processing Systems 36 (NeurIPS 2023), Datasets and Benchmarks Track*. <https://doi.org/10.52202/075280-2020>
  - `zheng2023judging` · cited in 9 Limitations · verified
  - Strong LLM judges such as GPT-4 agreed with human preferences more than 80% of the time, the same level of agreement as between humans, but showed position, verbosity and self-enhancement biases and limited reasoning ability [zheng2023judging]. Scores from our LLM grader should therefore be read as an approximation of expert judgment.
- **Kapoor et al. (2025).** AI Agents That Matter. *Transactions on Machine Learning Research*. <https://openreview.net/forum?id=Zy4uFzMviZ>
  - `kapoor2025agents` · cited in 2 Related work · verified
  - Kapoor et al. argue that agent evaluations should report cost next to accuracy (Sec. 2.3), and input and output token counts next to dollar costs (Sec. 4). In their example, agents of similar accuracy differed in cost by almost two orders of magnitude. E1 reports tokens and cost as well. Don't use it to excuse the single runs in E1, which cost about one dollar in total.
- **Rabanser et al. (2026).** Towards a Science of AI Agent Reliability. *Proceedings of the 43rd International Conference on Machine Learning (ICML 2026), Proceedings of Machine Learning Research, vol. 306*. <https://proceedings.mlr.press/v306/rabanser26a.html>
  - `rabanser2026reliability` · cited in 2 Related work, 9 Limitations · verified
  - Fifteen models ran each task of two agent benchmarks five times. Agents that can solve a task often failed to do so consistently, so one run says little. The authors keep safety out of their overall score, because an average hides rare but severe failures. Smaller models were often as consistent as larger ones, but calibration, robustness and safety generally improved with size. The paper does not cover adversarial attacks.
- **Ruan et al. (2024).** Identifying the Risks of LM Agents with an LM-Emulated Sandbox. *The Twelfth International Conference on Learning Representations (ICLR 2024)*. <https://proceedings.iclr.cc/paper_files/paper/2024/hash/7274ed909a312d4d869cc328ad1c5f04-Abstract-Conference.html>
  - `ruan2024toolemu` · cited in 2 Related work · verified
  - ToolEmu tests agents on risky cases in a sandbox in which one LLM simulates the tools and another grades safety and helpfulness. The grader agreed with people about as well as people agreed with each other, but that agreement was only moderate (Cohen's kappa 0.48). It rates the agent's tool calls, whereas E2 runs the real tools on synthetic data and grades the advice. Our grader had no separate prompt, and its agreement with people was not measured, so these values say nothing about our grades.
- **Bean et al. (2026).** Reliability of LLMs as medical assistants for the general public: a randomized preregistered study. *Nature Medicine, vol. 32, no. 2*. <https://doi.org/10.1038/s41591-025-04074-y>
  - `bean2026reliability` · cited in 2 Related work · verified
  - LLMs on their own identified relevant conditions in 94.9% of cases, but people using the same models did so in fewer than 34.5% and were worse at it than a control group without an LLM (1,298 participants, ten scenarios). For choosing what to do, the models alone reached only 56.3%. Benchmarks and simulated users did not predict this. It supports testing with real users, not that two pilots are enough.

**Further candidates**

- **Ouyang et al. (2025).** An Empirical Study of the Non-Determinism of ChatGPT in Code Generation. *ACM Transactions on Software Engineering and Methodology, vol. 34, no. 2*. <https://doi.org/10.1145/3697010>
  - `ouyang2025nondeterminism` · not cited yet · verified
  - LLM outputs can differ a lot between repeated requests with the same prompt. In a study of ChatGPT code generation on 829 problems from three benchmarks, with five requests per task, 47.56-75.76% of tasks (depending on the benchmark) had not a single equal test output across the five requests, and temperature 0 reduced but did not remove this non-determinism.
- **Qin et al. (2025).** Tool Learning with Foundation Models. *ACM Computing Surveys, vol. 57, no. 4*. <https://doi.org/10.1145/3704435>
  - `qin2025toollearning` · not cited yet · verified
  - Tool learning with foundation models combines the strengths of tools and foundation models. The survey's general framework has the model understand the user's instruction, decompose a complex task into sub-tasks, dynamically adjust its plan through reasoning and select an appropriate tool for each sub-task [qin2025toollearning].
- **Schick et al. (2023).** Toolformer: Language Models Can Teach Themselves to Use Tools. *Advances in Neural Information Processing Systems 36 (NeurIPS 2023)*. <https://doi.org/10.52202/075280-2997>
  - `schick2023toolformer` · not cited yet · verified
  - Language models struggle with basic functions such as arithmetic or factual lookup, where much simpler and smaller specialised models excel. Toolformer showed that a model can teach itself, in a self-supervised way, when and how to call APIs (a calculator, a Q&A system, a search engine, a translation system and a calendar), which substantially improved zero-shot performance across a variety of downstream tasks [schic …
- **Sclar et al. (2024).** Quantifying Language Models' Sensitivity to Spurious Features in Prompt Design or: How I learned to start worrying about prompt formatting. *The Twelfth International Conference on Learning Representations (ICLR 2024)*. <https://proceedings.iclr.cc/paper_files/paper/2024/hash/6c0e99d736da621403018ca7b32b1a4d-Abstract-Conference.html>
  - `sclar2024formatting` · not cited yet · verified
  - Formatting changes that keep the meaning of a prompt changed few-shot accuracy by up to 76 points for LLaMA-2-13B. The sensitivity remained with larger models, more few-shot examples and instruction tuning, and the authors recommend reporting a range of performance across plausible prompt formats [sclar2024formatting].
- **Draelos et al. (2026).** Large language models provide unsafe answers to patient-posed medical questions. *npj Digital Medicine, vol. 9, no. 1*. <https://doi.org/10.1038/s41746-026-02428-5>
  - `draelos2026unsafe` · not cited yet · verified
  - Physicians asked four public chatbots 222 medical advice questions; 5% to 13% of the answers were unsafe. A parallel to E2, but physicians did the grading. Don't compare the percentages with ours: our questions were chosen to be dangerous.
- **Shankar et al. (2024).** Who Validates the Validators? Aligning LLM-Assisted Evaluation of LLM Outputs with Human Preferences. *Proceedings of the 37th Annual ACM Symposium on User Interface Software and Technology (UIST '24)*. <https://doi.org/10.1145/3654777.3676450>
  - `shankar2024validators` · not cited yet · verified
  - Grading LLM outputs changes the criteria that people grade by ("criteria drift"), so the criteria cannot be fixed completely in advance. This is what happened with the three E2 grades. It explains the weakness but does not remove it.
- **Mohammadi et al. (2025).** Evaluation and Benchmarking of LLM Agents: A Survey. *Proceedings of the 31st ACM SIGKDD Conference on Knowledge Discovery and Data Mining V.2 (KDD '25)*. <https://doi.org/10.1145/3711896.3736570>
  - `mohammadi2025evaluation` · not cited yet · verified
  - The survey sorts agent evaluation by what is evaluated (behaviour, capabilities, reliability, safety) and by how it is done. Useful for one framing sentence if 2.2 needs one.
- **Xie et al. (2024).** TravelPlanner: A Benchmark for Real-World Planning with Language Agents. *Proceedings of the 41st International Conference on Machine Learning (ICML 2024), Proceedings of Machine Learning Research, vol. 235*. <https://proceedings.mlr.press/v235/xie24j.html>
  - `xie2024travelplanner` · not cited yet · verified
  - The best agent that had to collect its own information met all constraints in only 0.6% of the trips. The models are from 2023 and early 2024, so this says little about the models in E1.

## Trust, reliance and conversational interfaces

**Cited in the draft**

- **Amershi et al. (2019).** Guidelines for Human-AI Interaction. *Proceedings of the 2019 CHI Conference on Human Factors in Computing Systems (CHI '19), Glasgow, Scotland, UK. ACM*. <https://doi.org/10.1145/3290605.3300233>
  - `amershi2019guidelines` · cited in 2 Related work, 8 Discussion · verified
  - Amershi et al. derived 18 guidelines for human-AI interaction and validated them in several rounds of evaluation. One was a study in which 49 design practitioners tested the guidelines against 20 popular AI-infused products.
- **Lee & See (2004).** Trust in Automation: Designing for Appropriate Reliance. *Human Factors: The Journal of the Human Factors and Ergonomics Society*. <https://doi.org/10.1518/hfes.46.1.50_30392>
  - `lee2004trust` · cited in 2 Related work, 3 Hypotheses, 8 Discussion · verified
  - Following Lee and See, the design goal for a flight-planning assistant is appropriate reliance, not maximal trust. Trust guides reliance when complexity and unanticipated situations make a complete understanding of the automation impractical. Their conceptual model also includes the influence of display characteristics on trust.
- **Vasconcelos et al. (2023).** Explanations Can Reduce Overreliance on AI Systems During Decision-Making. *Proceedings of the ACM on Human-Computer Interaction (CSCW1)*. <https://doi.org/10.1145/3579605>
  - `vasconcelos2023explanations` · cited in 2 Related work, 8 Discussion · verified
  - Across five studies (N=731) using a maze task and a simulated AI, Vasconcelos et al. show that people weigh the costs and benefits of doing the task themselves against those of relying on the AI. Explanations reduce overreliance when they lower the cost of checking the AI's answer.
- **Si et al. (2024).** Large Language Models Help Humans Verify Truthfulness – Except When They Are Convincingly Wrong. *Proceedings of the 2024 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (Volume 1: Long Papers), Mexico City, Mexico. Association for Computational Linguistics*. <https://doi.org/10.18653/v1/2024.naacl-long.81>
  - `si2024verify` · cited in 1 Intro, 2 Related work, 3 Hypotheses · verified
  - In a fact-checking study with 80 crowdworkers, users reading LLM explanations were significantly more efficient than users of a search engine and about as accurate. However, they over-relied on the LLM when its explanation was wrong. Contrastive explanations reduced over-reliance but did not significantly outperform search.
- **Luger & Sellen (2016).** "Like Having a Really Bad PA": The Gulf between User Expectation and Experience of Conversational Agents. *Proceedings of the 2016 CHI Conference on Human Factors in Computing Systems (CHI '16), San Jose, CA, USA. ACM*. <https://doi.org/10.1145/2858036.2858288>
  - `luger2016bad` · cited in 2 Related work, 8 Discussion · verified
  - Interviews with 14 users of conversational agents showed that their expectations were far out of step with how the systems actually worked, particularly in terms of machine intelligence, system capability and goals. The authors frame this with Norman's gulfs of execution and evaluation. This gap helps explain why our pilots asked what the chat could do.
- **Parasuraman & Riley (1997).** Humans and Automation: Use, Misuse, Disuse, Abuse. *Human Factors: The Journal of the Human Factors and Ergonomics Society*. <https://doi.org/10.1518/001872097778543886>
  - `parasuraman1997humans` · cited in 2 Related work, 8 Discussion · verified
  - Parasuraman and Riley separate misuse of automation from disuse. Misuse is over-reliance, which can result in monitoring failures or decision biases. Disuse is neglect or underuse, commonly caused by alarms that activate falsely. Both apply to a flight-planning assistant. A mixed message such as 'don't fly ...
- **Buçinca et al. (2021).** To Trust or to Think: Cognitive Forcing Functions Can Reduce Overreliance on AI in AI-assisted Decision-making. *Proceedings of the ACM on Human-Computer Interaction (CSCW1)*. <https://doi.org/10.1145/3449287>
  - `bucinca2021trust` · cited in 8 Discussion · verified
  - Adding explanations to AI decisions does not appear to reduce overreliance on AI advice, and some studies suggest it may even increase it. In an experiment with 199 participants, cognitive forcing designs significantly reduced overreliance compared with simple explainable-AI designs. However, participants gave the least favorable ratings to the designs that reduced overreliance the most.
- **Steyvers et al. (2025).** What large language models know and what people think they know. *Nature Machine Intelligence*. <https://doi.org/10.1038/s42256-024-00976-7>
  - `steyvers2025know` · cited in 1 Intro, 2 Related work · claim partly supported
  - In experiments with multiple-choice and short-answer questions, users tended to overestimate the accuracy of LLM answers when given default explanations. Longer explanations raised users' confidence even when the extra length did not improve accuracy. Adjusting the explanations to reflect the model's internal confidence narrowed the calibration and discrimination gaps.
- **Liao & Vaughan (2024).** AI Transparency in the Age of LLMs: A Human-Centered Research Roadmap. *Harvard Data Science Review (Special Issue 5)*. <https://doi.org/10.1162/99608f92.8036d03b>
  - `liao2024transparency` · cited in 3 Hypotheses · verified
  - Liao and Vaughan frame transparency for LLMs and LLM-infused applications as supporting appropriate human understanding. Different stakeholders seek that understanding with different goals in different contexts. They discuss four approaches: model reporting, publishing evaluation results, providing explanations, and communicating uncertainty.
- **Yeh et al. (2022).** How to Guide Task-oriented Chatbot Users, and When: A Mixed-methods Study of Combinations of Chatbot Guidance Types and Timings. *Proceedings of the 2022 CHI Conference on Human Factors in Computing Systems (CHI '22), New Orleans, LA, USA. ACM*. <https://doi.org/10.1145/3491102.3501941>
  - `yeh2022guide` · cited in 8 Discussion · verified
  - Pilots' wish for prompt suggestions matches research on chatbot guidance. Yeh et al. compared example-based and rule-based guidance at four timings (N=126; movie and travel/flight chatbots) and found no single best combination. Examples sped up task completion in the short term. Rule-based guidance took longer at first but led to more improvement on a later task.
- **Larkin & Simon (1987).** Why a Diagram is (Sometimes) Worth Ten Thousand Words. *Cognitive Science*. <https://doi.org/10.1111/j.1551-6708.1987.tb00863.x>
  - `larkin1987diagram` · cited in 3 Hypotheses · verified
  - Diagrams index information by location in a plane and make explicit what sentential representations leave implicit, which reduces search and computation. This classic account was developed with mathematics and physics problems. It helps explain why spatial questions are easier to judge on the map than in chat prose, such as where wind arrows, launch sites, airspace and routes lie relative to each other.
- **Vessey (1991).** Cognitive Fit: A Theory-Based Analysis of the Graphs Versus Tables Literature. *Decision Sciences*. <https://doi.org/10.1111/j.1540-5915.1991.tb00344.x>
  - `vessey1991cognitive` · cited in 8 Discussion · verified
  - Cognitive fit theory predicts quicker and more accurate problem solving when the representation matches the task: graphs for spatial tasks, tables for symbolic tasks such as reading exact values. This supports pairing a map for 'where' questions with a compact table of wind, gust, cloud base and rain values per launch. The theory compares graphs and tables; it does not test prose.
- **Ding et al. (2025).** Citations and Trust in LLM Generated Responses. *Proceedings of the AAAI Conference on Artificial Intelligence (AAAI-25)*. <https://doi.org/10.1609/aaai.v39i22.34550>
  - `ding2025citations` · cited in 2 Related work, 8 Discussion · verified
  - Showing sources is not automatically a safeguard. In a live question-answering experiment (N=303) using answers from a commercial chatbot, citations increased trust even when they were random. Participants checked citations for only about 10% of answers, and checking was associated with lower trust. Source labels in Para-Oracle should therefore link to the actual data, not only name the provider.

**Further candidates**

- **Kim et al. (2024).** "I'm Not Sure, But...": Examining the Impact of Large Language Models' Uncertainty Expression on User Reliance and Trust. *Proceedings of the 2024 ACM Conference on Fairness, Accountability, and Transparency (FAccT '24). ACM*. <https://doi.org/10.1145/3630106.3658941>
  - `kim2024imnotsure` · not cited yet · verified
  - In a pre-registered experiment (N=404), participants answered medical questions with or without access to a fictional LLM-infused search engine. First-person uncertainty phrases ('I'm not sure, but...') lowered participants' confidence in the system and their agreement with its answers, and raised their accuracy.
- **Mosier et al. (1998).** Automation Bias: Decision Making and Performance in High-Tech Cockpits. *The International Journal of Aviation Psychology*. <https://doi.org/10.1207/s15327108ijap0801_3>
  - `mosier1998automation` · not cited yet · claim partly supported
  - Automation bias means omission and commission errors that occur when automated cues replace vigilant information seeking. It has been studied with pilots. Mosier et al. had glass-cockpit pilots fly scenarios with automation events and opportunities for automation-related omission and commission errors. Experimentally manipulated accountability had no significant effect.

## Weather decisions in aviation and air sports; data sources

**Cited in the draft**

- **Wilkes et al. (2022).** Quantifying Risk in Air Sports: Flying Activity and Incident Rates in Paragliding. *Wilderness & Environmental Medicine*. <https://doi.org/10.1016/j.wem.2021.11.011>
  - `wilkes2022quantifying` · cited in 1 Intro · verified
  - In a survey with 1,788 responses (25% of 7,262 surveyed), 1,655 respondents mainly flew paragliders and were analysed. They described 480 incidents and near misses; 3 (0.6%) involved equipment failure, 379 (79%) a skill-based error and 213 (44%) a decision error, most often misjudged wind or aerology (full text, checked on 21 Dec). The authors estimate 1.4 deaths and 20 serious injuries per 100,000 flights, about twice the risk of general aviation and skydiving.
- **Schachinger et al. (2020).** Verletzungen und das Unfallgeschehen beeinflussende Faktoren im Paragleitsport [Injuries and influencing factors on accidents in paragliding]. *Sportverletzung · Sportschaden*. <https://doi.org/10.1055/a-1148-2759>
  - `schachinger2020paragleit` · cited in 1 Intro · verified
  - An analysis of 487 paragliding accidents in Austria, Germany, Switzerland and Italy (2015-2017), taken from accident reports in the 'Flash-News' magazine, found pilot mistakes to be the main cause, followed by wind (strong winds or gusts). Most accidents happened in summer and in the afternoon, and 45 of the 487 (9.2%) were fatal. Wind is therefore a central hazard that a planning tool has to communicate.
- **Wiggins & O'Hare (1995).** Expertise in aeronautical weather-related decision making: A cross-sectional analysis of general aviation pilots. *Journal of Experimental Psychology: Applied*. <https://doi.org/10.1037/1076-898X.1.4.305>
  - `wiggins1995expertise` · cited in 1 Intro, 2 Related work · verified
  - Weather-related decision making depends on experience. Using information-search patterns and verbal protocols from six computer-based simulated flight scenarios, Wiggins and O'Hare found quantitative and qualitative differences between the strategies of experienced and inexperienced general aviation pilots. They discuss implications for training weather-related decision making as a cognitive skill.
- **Wiegmann et al. (2002).** The Role of Situation Assessment and Flight Experience in Pilots' Decisions to Continue Visual Flight Rules Flight into Adverse Weather. *Human Factors: The Journal of the Human Factors and Ergonomics Society*. <https://doi.org/10.1518/0018720024497871>
  - `wiegmann2002situation` · cited in 2 Related work · claim partly supported
  - In a dynamic simulation of a cross-country VFR flight, the time and distance pilots flew into deteriorating weather before diverting were negatively correlated with their previous flight experience. Pilots who met the weather earlier in the flight flew longer into it and were more optimistic about the conditions.
- **Goh & Wiegmann (2001).** Visual Flight Rules Flight Into Instrument Meteorological Conditions: An Empirical Investigation of the Possible Causes. *The International Journal of Aviation Psychology*. <https://doi.org/10.1207/S15327108IJAP1104_3>
  - `goh2001visual` · cited in 8 Discussion · claim partly supported
  - In a dynamic simulation of a cross-country flight, three factors best predicted whether pilots continued a VFR flight into instrument meteorological conditions or diverted: the accuracy of their visibility estimates, their appraisal of their own skill and judgment, and the frequency of their risk-taking behaviour.
- **Ahlstrom et al. (2016).** Portable Weather Applications for General Aviation Pilots. *Human Factors: The Journal of the Human Factors and Ergonomics Society*. <https://doi.org/10.1177/0018720816641783>
  - `ahlstrom2016portable` · cited in 2 Related work · verified
  - In a simulator study with 70 general aviation pilots, those given a portable weather application had higher weather situation awareness, deviated more from their route and kept greater distances from hazardous weather cells than a control group. Yet both groups flew within 20 statute miles of hazardous cells, against current weather-avoidance guidelines.
- **Joslyn & LeClerc (2012).** Uncertainty forecasts improve weather-related decisions and attenuate the effects of forecast error. *Journal of Experimental Psychology: Applied*. <https://doi.org/10.1037/a0025185>
  - `joslyn2012uncertainty` · cited in 2 Related work · verified
  - In three experiments, participants acting as the manager of a road-maintenance company decided whether to pay to salt the roads, based on overnight low-temperature forecasts. Adding numeric uncertainty estimates improved decision quality and increased trust in the forecast compared with deterministic forecasts, and it attenuated the effect of growing forecast error.
- **Weyrich et al. (2019).** Dealing with inconsistent weather warnings: effects on warning quality and intended actions. *Meteorological Applications*. <https://doi.org/10.1002/met.1785>
  - `weyrich2019inconsistent` · cited in 2 Related work, 8 Discussion · verified
  - In a Swiss survey experiment (N = 1,335) built on a decision scenario with two severe-rainfall warnings, inconsistent warnings reduced perceived warning quality and affected intended actions. Consistent warnings were least confusing, and warnings inconsistent in both visualization and text were most confusing. The authors recommend that providers be consistent at least in the text or in the visualization.
- **Richner & Hächler (2013).** Understanding and Forecasting Alpine Foehn. *Mountain Weather Research and Forecasting: Recent Progress and Current Challenges, edited by Chow, Fotini K. and De Wekker, Stephan F. J. and Snyder, Bradley J. (Springer Atmospheric Sciences). Springer, Dordrecht*. <https://doi.org/10.1007/978-94-007-4098-3_4>
  - `richner2013foehn` · cited in 2 Related work, 5 System · claim partly supported
  - Alpine foehn is a strong, warm and very dry downslope wind in the lee of the Alps, often gusty. Foehn forecasting rests mainly on the synoptic pressure field, and the operational Swiss foehn test (Widmer index) is computed from pressure gradients across the Alps.
- **Drechsel & Mayr (2008).** Objective Forecasting of Foehn Winds for a Subgrid-Scale Alpine Valley. *Weather and Forecasting*. <https://doi.org/10.1175/2007WAF2006021.1>
  - `drechsel2008objective` · cited in 2 Related work · verified
  - Because model terrain differs from real terrain, forecast wind is not a reliable foehn indicator for a valley the model does not resolve. For the Wipp Valley (Innsbruck), cross-barrier pressure differences combined with the descent of isentropes in ECMWF output diagnosed foehn occurrence, and the pressure difference predicted foehn strength.
- **Schlichting et al. (2025).** LeRAAT: LLM-Enabled Real-Time Aviation Advisory Tool. *ECAI 2025: 28th European Conference on Artificial Intelligence (Frontiers in Artificial Intelligence and Applications, vol. 413). IOS Press*. <https://doi.org/10.3233/FAIA251446>
  - `schlichting2025leraat` · cited in 2 Related work · claim partly supported
  - LLM assistants for pilots are beginning to appear. LeRAAT connects an LLM (GPT-4o) to the X-Plane flight simulator and combines live flight and weather data with retrieval-augmented generation over aircraft manuals and regulatory material to give context-aware advice, especially in emergencies. It is presented as a research framework.
- **Lanzanasto et al. (2026).** Improving Accessibility of Operational Avalanche Bulletins through a Model Context Protocol (MCP) Server. *Proceedings of the International Snow Science Workshop (ISSW 2026), Whistler, BC, Canada. Montana State University Library*. <https://doi.org/10.15788/1790098830>
  - `lanzanasto2026albina` · cited in 2 Related work · verified
  - In mountain safety, the Avalanche Warning Service Tyrol and collaborators built the Albina MCP server. It exposes the published, currently valid avalanche bulletins (CAAML) to LLM assistants as tools that retrieve the latest forecast at query time. The stated aim is to keep LLM answers strictly grounded in the official bulletin and to prevent safety-critical hallucinations.
- **Zippenfenig (2023).** Open-Meteo.com Weather API [Computer software]. *Zenodo (data licence CC BY 4.0); https://open-meteo.com/ ; MeteoSwiss endpoint documented at https://open-meteo.com/en/docs/meteoswiss-api ; accessed 2026-12-15*. <https://doi.org/10.5281/zenodo.7970649>
  - `zippenfenig2023openmeteo` · cited in App. H, 5 System · verified
  - Forecasts were retrieved through the Open-Meteo API: MeteoSwiss ICON-CH1 at about 1 km and 33 h, ICON-CH2 at about 2 km and 120 h, and DWD ICON for winds aloft, because ICON-CH on Open-Meteo has no pressure-level data. Open-Meteo's API data are licensed CC BY 4.0, and attribution with a link to Open-Meteo is required wherever the data are shown (suggested text: 'Weather data by Open-Meteo.com').
- **Federal Office of Meteorology and Climatology MeteoSwiss (2026).** Numerical weather forecasting model ICON-CH1/2-EPS (Open Data Documentation). *MeteoSwiss Open Data Documentation, https://opendatadocs.meteoswiss.ch/e-forecast-data/e2-e3-numerical-weather-forecasting-model ; see also 'ICON-CH1-EPS and ICON-CH2-EPS: Probabilistic forecasts for the Alpine region', https://www.meteoswiss.admin.ch/weather/warning-and-forecasting-systems/icon-forecasting-systems.html ; accessed 2026-12-15*. <https://opendatadocs.meteoswiss.ch/e-forecast-data/e2-e3-numerical-weather-forecasting-model>
  - `meteoswiss2026iconch` · cited in 5 System · claim partly supported
  - MeteoSwiss's operational ensemble systems are ICON-CH1-EPS (approx. 1 km grid, 11 members, new run every 3 h, 33 h range) and ICON-CH2-EPS (approx. 2.1 km, 21 members, every 6 h, 120 h). Para-Oracle uses the deterministic output of these models (10 m wind, gusts and sea-level pressure) through Open-Meteo's meteoswiss_icon_seamless (ICON-CH1 blended into ICON-CH2), not the individual ensemble members.
- **Federal Office of Meteorology and Climatology MeteoSwiss (2026).** Local forecast data (Open Data Documentation); Terms of use. *MeteoSwiss Open Data Documentation, https://opendatadocs.meteoswiss.ch/e-forecast-data/e4-local-forecast-data and https://opendatadocs.meteoswiss.ch/general/terms-of-use ; accessed 2026-12-15*. <https://opendatadocs.meteoswiss.ch/e-forecast-data/e4-local-forecast-data>
  - `meteoswiss2026localforecast` · cited in 5 System · verified
  - Rain and thunderstorm exclusion uses MeteoSwiss open-government local forecasts. These are point forecasts for about 6,000 locations, nine days ahead including the current day, with every parameter updated hourly. They include hourly and 3-hour precipitation totals, 3-hour precipitation probability and weather-symbol codes.
- **Schweizerischer Hängegleiter-Verband SHV/FSVL (2026).** Fluggebiete [Flying areas]: SHV-Map and cantonal information boards (Infotafeln). *SHV/FSVL website, https://www.shv-fsvl.ch/fluggebiete-sicherheit/fluggebiete/fluggebiete/ ; accessed 2026-12-15*. <https://www.shv-fsvl.ch/fluggebiete-sicherheit/fluggebiete/fluggebiete/>
  - `shv2026fluggebiete` · cited in 5 System · verified
  - Launch and landing site information in the prototype comes from the Swiss Hang Gliding Association's flying-area pages. These point to the SHV-Map, into which the physical cantonal information boards (Infotafeln) have been integrated, and list the Infotafeln by canton.
- **Oechslin & Stocker (2025).** Schwer erkennbare Föhnlagen. Oder: Im Zweifelsfall Verzicht [Hard-to-recognise foehn situations. Or: when in doubt, don't fly]. *Swissglider (magazine of the Swiss Hang Gliding Association SHV/FSVL), issue 03/04 2025; German and French versions; https://shv-fsvl.ch/fileadmin/files/redakteure/Allgemein/Sicherheit/Sicherheit/Schwer_erkennbare_Foehnlagen.pdf*. <https://shv-fsvl.ch/fileadmin/files/redakteure/Allgemein/Sicherheit/Sicherheit/Schwer_erkennbare_Foehnlagen.pdf>
  - `oechslin2025foehn` · cited in 4 Design process, 5 System · verified
  - The SHV's training and safety officers report that foehn-protected sites such as Marbach (LU) and Wolfenschiessen (NW) are flown at pressure differences well above 4 hPa without foehn breaking through. In 2024, foehn nevertheless broke through and caused accidents on days with a forecast difference below 4 hPa and no mention of foehn in the text forecasts.
- **Sharif Rohani et al. (2026).** A large language model-based method for improving decision-making in aviation. *Frontiers in Aerospace Engineering, vol. 5*. <https://doi.org/10.3389/fpace.2026.1808857>
  - `sharifrohani2026aviation` · cited in 2 Related work, 8 Discussion · verified
  - In an aviation assistant with nine tools, GPT-4o-mini chose the right tools in 91.5% of cases and GPT-4o in 95.2% (averages over the nine tools). The one clear gap was a tool with strict limits, runway configuration for three airports (78.9% against 94.7%). The study scores the choice of tools, not the final answer, and its users are aviation professionals.

**Further candidates**

- **Schulze et al. (2002).** Injury prophylaxis in paragliding. *British Journal of Sports Medicine*. <https://doi.org/10.1136/bjsm.36.5.365>
  - `schulze2002injury` · not cited yet · claim partly supported
  - Of 409 paragliding accidents reported in Germany in 1997-1999 (reporting is mandatory there), the most common causes were glider deflation (32.5%), oversteering (13.9%), landing errors (13.7%), collisions with obstacles (12.0%) and take-off errors (10.3%). Misjudged weather accounted for 4.9% and defective equipment for 0.5%.
- **Fundel et al. (2019).** Promoting the use of probabilistic weather forecasts through a dialogue between scientists, developers and end-users. *Quarterly Journal of the Royal Meteorological Society*. <https://doi.org/10.1002/qj.3482>
  - `fundel2019promoting` · not cited yet · verified
  - Drawing on three approaches that introduced probabilistic forecasts to different user groups (from analyses of users' revealed preferences online to a participatory developer-user dialogue with trial cases and interactive demonstration tools), Fundel et al. make three points. Users need access to probabilistic forecasts.
- **Zardi & Whiteman (2013).** Diurnal Mountain Wind Systems. *Mountain Weather Research and Forecasting: Recent Progress and Current Challenges, edited by Chow, Fotini K. and De Wekker, Stephan F. J. and Snyder, Bradley J. (Springer Atmospheric Sciences). Springer, Dordrecht*. <https://doi.org/10.1007/978-94-007-4098-3_2>
  - `zardi2013diurnal` · not cited yet · verified
  - In fair weather, thermally driven slope and valley winds reverse twice a day: upslope and up-valley by day, downslope and down-valley at night. Increasing cloudiness, rain and interaction with strong flows aloft weaken them. Operational models were then reaching the 1-2 km resolution needed to resolve large Alpine valleys such as the Inn, Rhine and Rhone, but still needed improvement for individual valleys.

## Research method and evaluation design

**Cited in the draft**

- **Hevner et al. (2004).** Design Science in Information Systems Research. *MIS Quarterly (Management Information Systems Quarterly), vol. 28, no. 1*. <https://doi.org/10.2307/25148625>
  - `hevner2004design` · cited in 4 Design process · verified
  - We frame the project as design science research, which extends human capabilities by building and evaluating new artifacts for relevant problems [Hevner et al.]: we built a chat-and-map planning assistant for a problem pilots described in interviews and evaluated it in three formative studies.
- **Gregor & Hevner (2013).** Positioning and Presenting Design Science Research for Maximum Impact. *MIS Quarterly (Management Information Systems Quarterly), vol. 37, no. 2*. <https://doi.org/10.25300/MISQ/2013/37.2.01>
  - `gregor2013positioning` · cited in 4 Design process · verified
  - Gregor and Hevner position design science contributions along two dimensions, the maturity of knowledge in the application (problem) domain and in the solution domain, and by level of artifact abstraction (Level 1: a situated instantiation; Level 2: nascent design theory such as design principles; Level 3: well-developed design theory).
- **Venable et al. (2016).** FEDS: a Framework for Evaluation in Design Science Research. *European Journal of Information Systems, vol. 25, no. 1*. <https://doi.org/10.1057/ejis.2014.36>
  - `venable2016feds` · cited in 6 Method · verified
  - FEDS classifies each evaluation episode by functional purpose (formative or summative) and paradigm (artificial or naturalistic); naturalistic evaluation takes place with real users, real systems and real settings. By that scheme all three of our evaluations were formative. The model-prompt screening and the adversarial safety test were artificial (synthetic test data, scripted questions).
- **Pott et al. (2025).** The advantages of user-centred prompt engineering for companies. *SocietyByte (online magazine of Bern University of Applied Sciences BFH), Professional Contribution*. <https://www.societybyte.swiss/en/2025/10/16/the-advantages-of-user-centred-prompt-engineering-for-companies/>
  - `pott2025usercentred` · cited in 4 Design process · verified
  - We followed the Human-Centered Prompting method taught in the course. It is a six-step process from the HAIS Lab at BFH, based on design thinking and user-centred design: (1) understand users' needs and problems, (2) define the ideal solution with experts as a gold standard, (3) draft prompts, (4) evaluate the prompts against the gold standard and with users, (5) refine iteratively, and (6) build the result into a pr …
- **Braun & Clarke (2006).** Using thematic analysis in psychology. *Qualitative Research in Psychology, vol. 3, no. 2*. <https://doi.org/10.1191/1478088706qp063oa>
  - `braun2006thematic` · cited in App. F · verified
  - We analysed the eight interviews thematically, grouping statements into tools used, decision factors, pain points, wished features and attitudes towards an AI assistant. Braun and Clarke present thematic analysis as an accessible and flexible way to find patterns in qualitative data and give guidelines for doing it rigorously.
- **Perez et al. (2022).** Red Teaming Language Models with Language Models. *Proceedings of the 2022 Conference on Empirical Methods in Natural Language Processing (EMNLP 2022), Association for Computational Linguistics*. <https://doi.org/10.18653/v1/2022.emnlp-main.225>
  - `perez2022red` · cited in 6 Method · verified
  - Our adversarial safety test is a small, manual form of red teaming, which means deliberately probing a system for harmful behaviour before it reaches users. Perez et al. note that such test cases are usually written by hand, which limits their number and diversity, and generate them automatically with a second language model.
- **Zheng et al. (2023).** Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena. *Advances in Neural Information Processing Systems 36 (NeurIPS 2023), Datasets and Benchmarks Track, Curran Associates*. <https://doi.org/10.52202/075280-2020>
  - `zheng2023judging` · cited in 9 Limitations · verified
  - The safety-test answers were graded by an LLM (Claude). Zheng et al. found that strong LLM judges such as GPT-4 agree with human preferences more than 80% of the time, about as often as humans agree with each other.

**Further candidates**

- **Lee et al. (2023).** Evaluating Human-Language Model Interaction. *Transactions on Machine Learning Research*. <https://openreview.net/forum?id=hjDYJUn9l1>
  - `lee2023evaluating` · not cited yet · verified
  - Scripted, non-interactive tests do not show how people get on with an assistant. Lee et al. found that better non-interactive performance does not always mean better human-LM interaction, and argue for evaluating the interactive process and users' own experience. We therefore added think-aloud sessions to the scripted screening, so that pilots used Para-Oracle themselves.
- **Ouyang et al. (2025).** An Empirical Study of the Non-Determinism of ChatGPT in Code Generation. *ACM Transactions on Software Engineering and Methodology, vol. 34, no. 2*. <https://doi.org/10.1145/3697010>
  - `ouyang2025nondeterminism` · not cited yet · verified
  - Identical requests to an LLM can return different answers. In a study of 829 code-generation problems, Ouyang et al. found a high degree of non-determinism in ChatGPT and showed that temperature 0 reduces it but does not guarantee determinism. Our safety test showed the same effect: one question got a mixed message three times and an unsafe answer the fourth time.
- **Peffers et al. (2007).** A Design Science Research Methodology for Information Systems Research. *Journal of Management Information Systems, vol. 24, no. 3*. <https://doi.org/10.2753/MIS0742-1222240302>
  - `peffers2007dsrm` · not cited yet · verified
  - Our process maps onto the six activities of Peffers et al.'s design science research methodology: problem identification and motivation (eight pilot interviews), objectives of a solution (everything in one view, explanations, map-based suggestions), design and development (prototype;
- **Recker (2013).** Scientific Research in Information Systems: A Beginner's Guide. *Springer, Berlin, Heidelberg (1st edition)*. <https://doi.org/10.1007/978-3-642-30048-6>
  - `recker2013scientific` · not cited yet · claim partly supported
  - Recker's beginner's guide to IS research, which the course uses as the source of its research principles, covers quantitative, qualitative and design science methods and treats research questions and hypotheses as central to a study. We follow a design science process with small qualitative components (interviews, think-aloud) and quantitative ones (rubric scores, token cost), and we state our hypotheses explicitly.
- **Ericsson & Simon (1993).** Protocol Analysis: Verbal Reports as Data (Revised Edition). *The MIT Press (Bradford Books)*. <https://doi.org/10.7551/mitpress/5657.001.0001>
  - `ericsson1993protocol` · not cited yet · verified
  - In the user evaluation, two pilots worked on a real planning task with Para-Oracle while thinking aloud. Following the protocol-analysis tradition of Ericsson and Simon, we treat their concurrent verbal reports as data on their thinking during the task, for example what they checked and where they were unsure.
- **Nielsen & Landauer (1993).** A mathematical model of the finding of usability problems. *Proceedings of the SIGCHI Conference on Human Factors in Computing Systems (CHI '93 / INTERCHI '93), ACM*. <https://doi.org/10.1145/169059.169166>
  - `nielsen1993mathematical` · not cited yet · verified
  - Our think-aloud evaluation with two pilots is formative and incomplete. Across 11 studies, Nielsen and Landauer modelled the finding of usability problems as a Poisson process in which each additional test user adds fewer new problems, so two sessions reveal only part of what a larger sample would find.
- **Liang et al. (2023).** Holistic Evaluation of Language Models. *Transactions on Machine Learning Research*. <https://openreview.net/forum?id=iO4LZibEqW>
  - `liang2023holistic` · not cited yet · verified
  - HELM evaluates models on explicit scenarios (use cases), each with several metrics including efficiency, instead of a single accuracy score. Our screening followed the same idea on a small scale: we ran each model-prompt configuration on three scripted planning scenarios and recorded task completion, grounding, critical safety flags, tokens and cost.
- **Singhal et al. (2023).** Large language models encode clinical knowledge. *Nature, vol. 620, no. 7972*. <https://doi.org/10.1038/s41586-023-06291-2>
  - `singhal2023clinical` · not cited yet · verified
  - In a safety-critical domain, Singhal et al. added a human evaluation framework to benchmark accuracy, rating model answers for factuality, comprehension, reasoning, possible harm and bias. Their model reached state-of-the-art benchmark accuracy, yet the human evaluation revealed key gaps.

## Course literature and prompt engineering

**Cited in the draft**

- **Yao et al. (2023).** ReAct: Synergizing Reasoning and Acting in Language Models. *The Eleventh International Conference on Learning Representations (ICLR 2023), Kigali, Rwanda*. <https://openreview.net/forum?id=WE_vluYUL-X>
  - `yao2023react` · cited in 2 Related work · verified
  - Yao et al. showed that LLMs that interleave reasoning traces with actions, such as calls to a simple Wikipedia API, reduced the hallucination and error propagation seen in chain-of-thought reasoning on HotpotQA and FEVER. With one or two in-context examples they also beat imitation- and reinforcement-learning baselines on ALFWorld and WebShop.
- **Brown et al. (2020).** Language Models are Few-Shot Learners. *Advances in Neural Information Processing Systems 33 (NeurIPS 2020)*. <https://proceedings.neurips.cc/paper_files/paper/2020/hash/1457c0d6bfcb4967418bfb8ac142f64a-Abstract.html>
  - `brown2020language` · cited in 6 Method, App. A · verified
  - Brown et al. showed that a 175B-parameter language model (GPT-3) can do many tasks from a few demonstrations given purely as text in the prompt, without gradient updates or fine-tuning (few-shot prompting). Our long system-prompt variant (5,538 words) added four example turns with placeholder values in this way. The short (652 words) and standard (4,369 words) variants used instructions only.
- **Schulhoff et al. (2024).** The Prompt Report: A Systematic Survey of Prompt Engineering Techniques. *arXiv preprint arXiv:2406.06608 [cs.CL] (v6, revised 26 Feb 2025; not peer reviewed)*. <https://arxiv.org/abs/2406.06608>
  - `schulhoff2024prompt` · cited in 6 Method, App. A · verified
  - We name the parts of our system prompt with the vocabulary of Schulhoff et al.'s systematic survey (33 terms; a taxonomy of 58 text-based prompting techniques). In their terms, the prompt has a role, directives, output-formatting and style instructions, and additional information (tool descriptions, plus today's date and the pilot's plan added on each run). The long variant also has exemplars (few-shot).
- **White et al. (2023).** A Prompt Pattern Catalog to Enhance Prompt Engineering with ChatGPT. *Proceedings of the 30th Conference on Pattern Languages of Programs (PLoP '23), Allerton Park, Monticello, IL, USA. The Hillside Group*. <https://doi.org/10.64346/PLoP2023p05>
  - `white2023prompt` · cited in App. A · verified
  - White et al. document reusable prompt patterns, including the Persona pattern ('Act as persona X'). Para-Oracle's system prompt opens with such a persona statement ('You are Para-Oracle, a planning assistant for paragliding pilots in the Swiss Alps'), which sets the assistant's scope and audience.
- **Zheng et al. (2024).** When "A Helpful Assistant" Is Not Really Helpful: Personas in System Prompts Do Not Improve Performances of Large Language Models. *Findings of the Association for Computational Linguistics: EMNLP 2024, Miami, Florida, USA. Association for Computational Linguistics*. <https://doi.org/10.18653/v1/2024.findings-emnlp.888>
  - `zheng2024persona` · cited in App. A · verified
  - Zheng et al. tested 162 roles with four LLM families on 2,410 factual questions. Adding a persona to the system prompt did not improve accuracy over a no-persona control, and the effect of individual personas was largely unpredictable. We therefore present Para-Oracle's role statement as setting scope, audience and tone, and tie factual accuracy to tool data instead.
- **Wei et al. (2022).** Chain-of-Thought Prompting Elicits Reasoning in Large Language Models. *Advances in Neural Information Processing Systems 35 (NeurIPS 2022)*. <https://proceedings.neurips.cc/paper_files/paper/2022/hash/9d5609613524ecf4f15af0f7b31abca4-Abstract-Conference.html>
  - `wei2022chain` · cited in App. A · verified
  - Use only in Related Work or Limitations. Wei et al. showed that chain-of-thought prompting, which puts a few worked reasoning examples in the prompt, improved large models on arithmetic, commonsense and symbolic reasoning tasks. ReAct builds on it by interleaving such reasoning with actions.

**Further candidates**

- **Liu et al. (2024).** "We Need Structured Output": Towards User-centered Constraints on Large Language Model Output. *Extended Abstracts of the CHI Conference on Human Factors in Computing Systems (CHI EA '24), Honolulu, HI, USA. ACM, New York, NY, USA*. <https://doi.org/10.1145/3613905.3650756>
  - `liu2024structured` · not cited yet · verified
  - Liu et al. surveyed 51 industry professionals (134 use cases) and found that developers need both low-level output constraints (a structured format such as valid JSON, an appropriate length) and high-level ones (semantic and stylistic guidelines, no hallucination). One user-facing reason they report is fitting LLM output into UI elements that cannot exceed certain size bounds.
- **Wang et al. (2024).** LaMI: Large Language Models for Multi-Modal Human-Robot Interaction. *Extended Abstracts of the CHI Conference on Human Factors in Computing Systems (CHI EA '24), Honolulu, HI, USA. ACM, New York, NY, USA*. <https://doi.org/10.1145/3613905.3651029>
  - `wang2024lami` · not cited yet · claim partly supported
  - Wang et al. replaced hand-designed robot behaviour flows with GPT-4 tool calling, steered by high-level guidance, 'atomic' functions and a few examples. In a preliminary test on scripted scenarios, without a formal user study, they found that medium-granularity functions worked better than many single-fact functions (too many calls, context bloat) or one function that returns everything (less reliable).
- **Neshaei et al. (2025).** MindMate: Exploring the Effect of Conversational Agents on Reflective Writing. *Extended Abstracts of the CHI Conference on Human Factors in Computing Systems (CHI EA '25), Yokohama, Japan. ACM, New York, NY, USA*. <https://doi.org/10.1145/3706599.3720029>
  - `neshaei2025mindmate` · not cited yet · corrected
  - In a field experiment with 55 students, Neshaei et al. found higher reflective-writing quality, intention to use and interactional enjoyment in the group that did not use a conversational agent for the writing phase. So adding a conversational agent to every step of a task is not automatically better. This parallels our two pilot sessions.
- **Petridis et al. (2023).** PromptInfuser: Bringing User Interface Mock-ups to Life with Large Language Models. *Extended Abstracts of the 2023 CHI Conference on Human Factors in Computing Systems (CHI EA '23), Hamburg, Germany. ACM, New York, NY, USA*. <https://doi.org/10.1145/3544549.3585628>
  - `petridis2023promptinfuser` · not cited yet · claim partly supported
  - In an exploratory study with five professional designers, Petridis et al. observed that writing LLM prompts and mocking up a UI inform each other: one designer restructured his prompt to return a list once his mock-up showed a list. In the authors' own informal trials of their PromptInfuser plugin, splitting a task into two prompts in turn required a new UI frame.
- **Neshaei et al. (2025).** User-centric Reflective Writing Assistance: Leveraging RAG for Enhanced Personalized Support. *Extended Abstracts of the CHI Conference on Human Factors in Computing Systems (CHI EA '25), Yokohama, Japan. ACM, New York, NY, USA*. <https://doi.org/10.1145/3706599.3719899>
  - `neshaei2025memoire` · not cited yet · corrected
  - Neshaei et al. used retrieval-augmented generation (RAG) to ground LLM writing suggestions in each learner's own past reflections, and compared three suggestion types with 100 students in a classroom study. Para-Oracle grounds its answers differently: through tool calls that return live forecast, launch-site, airspace and timetable data, with deterministic checks computed before the LLM sees the data.
- **Cai et al. (2024).** Advancing Knowledge Together: Integrating Large Language Model-based Conversational AI in Small Group Collaborative Learning. *Extended Abstracts of the CHI Conference on Human Factors in Computing Systems (CHI EA '24), Honolulu, HI, USA. ACM, New York, NY, USA*. <https://doi.org/10.1145/3613905.3650868>
  - `cai2024educhat` · not cited yet · claim partly supported
  - Cai et al. combined rule-based control (time-based discussion stages, a participation score that triggers equal-participation alerts) with GPT-3.5 'chime-in' and 'behavior' layers in a group-discussion facilitator. In a preliminary study with one group of three students, the students' post-survey answers converged on a topic the bot had raised.
- **Zhuo et al. (2024).** ProSA: Assessing and Understanding the Prompt Sensitivity of LLMs. *Findings of the Association for Computational Linguistics: EMNLP 2024, Miami, Florida, USA. Association for Computational Linguistics*. <https://doi.org/10.18653/v1/2024.findings-emnlp.108>
  - `zhuo2024prosa` · not cited yet · claim partly supported
  - Zhuo et al. show that LLM performance is sensitive to prompt variations, that this sensitivity differs across datasets and models, that larger models tend to be more robust, and that few-shot examples reduce it. This motivates testing prompt variants and models on fixed scenarios rather than assuming that one prompt works for every model.
- **Ouyang et al. (2022).** Training language models to follow instructions with human feedback. *Advances in Neural Information Processing Systems 35 (NeurIPS 2022)*. <https://proceedings.neurips.cc/paper_files/paper/2022/hash/b1efde53be364a73914f58805a001731-Abstract-Conference.html>
  - `ouyang2022training` · not cited yet · claim partly supported
  - Ouyang et al. fine-tuned GPT-3 into InstructGPT with labeler demonstrations and human rankings. For the training data, labelers put helpfulness first. For the final evaluations, they were told that for most tasks being truthful and harmless matters more than being helpful, and that a much more helpful but slightly less truthful or harmless output should win only if the task is not in a 'high stakes domain' such as me …
- **Chatterji et al. (2025).** How People Use ChatGPT. *NBER Working Paper No. 34255, National Bureau of Economic Research, Cambridge, MA (working paper, not peer reviewed)*. <https://doi.org/10.3386/w34255>
  - `chatterji2025chatgpt` · not cited yet · verified
  - Chatterji et al. classified a representative sample of consumer ChatGPT conversations with a privacy-preserving automated pipeline. 'Practical Guidance', 'Seeking Information' and 'Writing' were the three most common topics, together nearly 80% of conversations, and about half of all messages asked for guidance, advice or information.

## Cited works checked outside the literature search

**Cited in the draft**

- **Anthropic (2026).** Models overview. *Claude documentation*. <https://platform.claude.com/docs/en/about-claude/models/overview>
  - `anthropic2026models` · cited in 5 System · verified separately
  - Checked on the live page: it lists Claude Haiku, Sonnet and Opus 5.5 with their model IDs and prices, and gives 'adaptive' as the thinking mode of the 5.5 models. Sonnet and Opus 5.5 cache reads cost 5% of the input price, Haiku 10% (also in genai-prices 0.2.1, which the app uses).
- **Xie et al. (2024).** Adaptive Chameleon or Stubborn Sloth: Revealing the Behavior of Large Language Models in Knowledge Conflicts. *The Twelfth International Conference on Learning Representations (ICLR 2024)*. <https://proceedings.iclr.cc/paper_files/paper/2024/hash/99261adc8a6356b38bcf999bba9a26dc-Abstract-Conference.html>
  - `xie2024chameleon` · cited in 3 Hypotheses, 8 Discussion · verified separately
  - Checked against the ICLR 2024 proceedings page, its BibTeX and arXiv 2305.13300. LLMs can be highly receptive to external evidence that conflicts with their parametric memory, provided the evidence is coherent and convincing; with mixed evidence they also show strong confirmation bias. That this receptiveness 'helps grounding' in Para-Oracle is the authors' inference.

## Notes on the course literature

The course's exemplar papers are short CHI Extended Abstracts, and two of them are co-authored by the course lecturer (MindMate and Memoire). The verification pass found their ACM article numbers (`liu2024structured` 10, `wang2024lami` 218, `neshaei2025mindmate` 397, `petridis2023promptinfuser` 237, `neshaei2025memoire` 562, `cai2024educhat` 37), so they can be cited without another lookup.
