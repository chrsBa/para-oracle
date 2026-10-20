# Lecture notes: deck part 1 (content)

_Last updated 2026-10-20. Sources: `course-material/slides/prompt-engineering-uzh-2026_slides-part-1.pdf` (163 pages, part 1 of 2; text in the `.txt` next to it), `course-material/learning-material/chatterji-2025_how-people-use-chatgpt_nber-w34255.pdf`, plus the URLs cited inline._

Study sheet for the lecture content of deck part 1: GenAI and business innovation, NLP and LLM foundations, the 2026 model landscape, limitations, the prompting techniques covered so far, and the deck's glossary. Organisation, schedule, grading and the Human-Centered Prompting (HCP) method are in [course-overview.md](course-overview.md); the Transformer, BERT and ChatGPT-usage papers are summarised in [learning-material.md](learning-material.md).

**Citation convention:** "slides p. N" is the PDF page. The slide numbers printed on the slides differ (e.g. p. 137 prints 154). Many content slides are image-only; their facts were read from the rendered pages.

**Course frame** (slides p. 23, 99, 138): the "House of Innovation through Generative AI" has the roof *Business Innovation*, three pillars (*Fundamentals of NLP and LLMs*, *Prompt Engineering*, *Practical Use Case and Application*) and the foundation *Legal, Ethics and Bias of AI* (p. 23 prints "of GenAI"). Deck part 1 covers the roof and the first pillar; the prompt-engineering pillar and the foundation are mostly in deck part 2 (see §6).

---

## 1. GenAI and business innovation

### 1.1 Market signals and labour impact

- **Adoption speed** (p. 12): log-scale "days to 1M / 100M users" curves (Instagram, Spotify, Facebook, Netflix, Twitter), framed as a "bandwagon effect". Source on slide: twitter.com/kylelf_, 16 Feb 2023.
- **Statistics** (p. 14; Statista 2024, McKinsey Global Institute 2023, MIT Technology Review Insights 2024, Second Talent 2025, Penn Wharton Budget Model 2025):
  - Adoption: 72% of companies use GenAI in at least one business function; 65% of organisations already use it; 87% of large enterprises have implemented AI.
  - Investment: average annual AI investment "6.5 trillion USD" (as printed); 82% of C-suite leaders call scaling AI a top priority; 46% of CIOs call AI and automation their #1 strategic imperative.
  - Workforce: 40% of GDP is in sectors with high GenAI task exposure; mid- to high-earning jobs are most affected; 67% of jobs in AI-mature firms require AI skills.
  - Barriers: 73% cite data quality as the biggest challenge; 45% cite data integration and pipelines as the #1 AI-readiness issue.
- **More statistics** (p. 15; BCG 2025, NTT DATA 2025): 60% of organisations expect GenAI to be a game changer within two years; 70% of executives are optimistic but unsure how to scale; 80% of AI investments at leading firms target core business transformation, not just productivity.
- **Labour displacement** (p. 20–21; Goldman Sachs Research 2023): rate of labour displacement in 10 years, in percentage points, across scenarios from "much less powerful AI" to "much more powerful AI", split into displacement, re-employment and productivity gains of non-displaced workers. Discussion prompt: "Will Gen AI make us unemployed?"
- **Public sentiment** (p. 100; Ipsos AI Monitor): share "excited" vs "nervous" about AI by country. Anglosphere countries are most nervous, Asian countries most excited; European countries are less nervous than the Anglosphere but similarly unexcited; Switzerland roughly 42% excited / 51% nervous (estimated from the chart).

### 1.2 Definitions and time to ship

- **GenAI** (p. 16): "a class of machine learning algorithms that can learn from content such as text, images, and audio in order to generate new content." Diagram: data (text, images, speech, structured data, 3D signals) → training → Transformer model → tasks (question answering, sentiment analysis, information extraction, image captioning, object recognition).
- **Taxonomy** (p. 17; Muehmel 2023): AI ⊃ machine learning ⊃ deep learning; NLP overlaps ML/DL; **LLMs sit at the intersection of deep learning and NLP**.
- **Time to ship** (p. 18), the core argument for prompting as an innovation tool:

  | Approach | Steps (duration) |
  |---|---|
  | Supervised learning | get labelled data (2 months) → train the model (3 months) → deploy and call (3 months) |
  | Prompt-based AI | specify the prompt (minutes/hours) → deploy and call (hours/days) |

- **From rule-based to open-domain dialog** (p. 19): a rule-based bot loops on "Please select an option above" until the user writes "This bot is stupid"; an LLM given a scenario, a role and a format constraint writes a fitting reply (details in §6).

### 1.3 Landscape, three dimensions and the use-case map

- **GenAI landscape** (p. 42; Sequoia Capital 2022), applications and models by modality: text (marketing, sales, support, note taking, finance; OpenAI GPT, DeepMind, Facebook OPT, Hugging Face, Anthropic, spelled "Antropic"), code (code generation, documentation, text-to-SQL; OpenAI GPT, Tabnine, Stability.ai), image (DALL-E 2, Stable Diffusion, Craiyon), speech (voice synthesis; OpenAI), video (Microsoft X-CLIP, Meta Make-A-Video), 3D (DreamFusion, NVIDIA GET3D), other (biology/chemistry, music, audio, gaming). Text and code are highlighted.
- **Three dimensions of integrating GenAI in corporations** (p. 43): from a starting point along *external focus* (frontstage → user/consumer), *internal focus* (backstage → digital processes) and *result focus* (→ products and services); all three together give a "GenAI-enabled business".
- **Use-case map** (p. 51; repeated with one area highlighted on p. 52, 56, 64):

  | Area | Use cases on the slide |
  |---|---|
  | Customer support (customer focus, frontstage) | improve customer acquisition; 24/7 customer support |
  | GenAI in/as the product (result focus) | personalisation to the user; lead generation through gathering user preferences |
  | Process optimisation & automatisation (internal focus, backstage) | automation that reduces manual work; automated routing |

### 1.4 Cases: Shein and Stack Overflow

- **Shein facts** (p. 44; Statista 2025, Apptunix 2025, Untaylored 2024, Sustainability Magazine 2025): founder Chris Xu; founded October 2008; HQ Guangzhou; e-commerce / fast fashion; ~43.7M app users (estimated); valuation ~USD 100B; funding ~USD 2.1B.
- **Business model** (p. 45): digital-first, direct-to-consumer; tiny on-demand test batches, scaling only proven sellers; real-time app and web data to spot micro-trends; marketplace expansion; price-sensitive Gen Z / Millennial audience; personalised feeds, gamification, influencer-led growth.
- **Working mechanism** (p. 46): a flywheel of real-time data analytics and a vertically integrated supply chain (back end) with superior UX and aggressive user acquisition (front end), fed by third-party data (Google Trends, competitor sites) and social channels.
- **Differentiation** (p. 47): an extreme example of data-driven speed, automation and demand sensing, under growing scrutiny over sustainability, labour and regulation.
- **Impact of LLMs** (p. 48): real-time trend detection → micro-batch production → algorithmic task orchestration → extreme speed with minimal inventory.
- **Stack Overflow** (p. 49): page-view chart 2018–2023 illustrating ChatGPT's impact on the business model. In the PDF the line stops around mid-2021 and the ChatGPT annotation is cut off (probably an animation build), so the post-ChatGPT decline is implied but not visible.

### 1.5 GenAI in customer service

- **Value** (p. 53): improve existing businesses, enable new businesses, change service delivery. Google Cloud examples: Wendy's (automated drive-thru), **Priceline (trip planning and hotel booking for customers**, plus campaign creation and developer productivity), GitLab (Vertex AI for vulnerability detection).
- **BCG's five levels of customer service** (p. 54; https://www.bcg.com/publications/2023/how-generative-ai-transforms-customer-service). Levels 3–5 are "enabled by generative AI":
  1. Self-service for simplest transactions (contact centre, app, online portal).
  2. Self-service for simple journeys (basic chatbots, natural-language IVR, RPA).
  3. Human-like self-service for more complex journeys (versatile voice and chat bots; agents augmented with AI).
  4. Proactive AI-enabled support for most journeys (bots indistinguishable from humans, customised to the customer profile; proactive outreach).
  5. AI-enabled continuous assistance for all journeys (fully customer-centric assistant that predicts needs, solves problems, makes suggestions).
- **GenAI-powered customer-service value chain** (p. 55): *preempt* (survey and review analytics, sentiment analysis) → *self-heal* (workflow analysis and insights) → *self-service* (conversational interface, text translation, next-generation IVR, knowledge management, contextual help creation) → *support response* (receive/review: case classification, contextual routing; resolve: query summarisation, in-call sentiment analysis, next-best-action recommendation, response drafting, automated follow-up) → *continuous improvement* (performance management, personal real-time coaching). Across all stages: capacity planning, demand forecasting.

### 1.6 Human cases, software engineering and automation

- **Three human cases with AI** (p. 57): *coding* (copying code is accepted; compilers check syntax and execution, so AI fits smoothly), *writing* (copying is plagiarism; tools check grammar but not facts; risk of producing text you don't understand), *reading* (AI helps understand, summarise, explain: augmentation, not replacement).
- **Augmented coding** (p. 58): code from natural-language prompts; less time on drafts, correction, refactoring and design; claimed productivity potential of "20-45% of annual function spending".
- **Automated software development** (p. 59): MetaGPT (https://github.com/geekan/MetaGPT) as a multi-agent "software company" with roles such as product manager, architect, engineer and QA.
- **Technology and writing** (p. 60–61; Sampson 1985): papyrus (~3000 BCE) → printing press (1440) → hardware word processing (1960s–80s) → software and collaborative writing (1990–) → AI-human writing (2020–, e.g. ArgueLearn, ArguTutor).
- **Automation examples** (p. 62–63, 65): a service-ticket engine routing telephone, chat and e-mail to agents (visits, payments, contracts); automatic ticket triage; log-file analysis for predictive maintenance; ChatGPT as a personal assistant.

### 1.7 Innovation process, creativity and multimodality

- **Innovation process** (p. 66; Kohli & Melville 2019, OECD 2005): *conception* (requirement analysis, idea generation, idea refinement, idea evaluation, project planning) → *implementation* (development, prototype, pilot application, testing) → *exploitation* (production, market launch). Creativity drives the conception phase.
- **Creative process** (p. 67; Guilford 1956, Rhodes 1961, Clegg et al. 2022, Kornish & Ulrich 2014): idea refinement alternates divergent and convergent creativity; an LLM can help explore ideas, improve them and select the best.
- **Multimodal trend** (p. 68; IBM 2024): models combine text, vision, audio and video in one interaction; benefits are more intuitive and versatile applications and richer training data (example: Lumiere text/image-to-video).

### 1.8 What people use ChatGPT for

Slide p. 69 shows the topic breakdown of ~1.1M sampled conversations (15 May 2024 to 26 June 2025). No source is printed; the caption matches Figure 9 of Chatterji et al. 2025 (`course-material/learning-material/chatterji-2025_how-people-use-chatgpt_nber-w34255.pdf`, PDF p. 18). Full paper summary: [learning-material.md](learning-material.md).

| Category | Share | Subtopics |
|---|---|---|
| Practical guidance | 28.3% | tutoring/teaching 10.2%, how-to advice 8.5%, health/fitness/beauty/self-care 5.7%, creative ideation 3.9% |
| Writing | 28.1% | edit/critique provided text 10.6%, personal writing/communication 8.0%, translation 4.5%, argument/summary generation 3.6%, write fiction 1.4% |
| Seeking information | 21.3% | specific info 18.3%, purchasable products 2.1%, cooking/recipes 0.9% |
| Technical help | 7.5% | computer programming 4.2%, mathematical calculation 3.0%, data analysis 0.4% |
| Multimedia | 6.0% | create an image 4.2%, generate/retrieve other media 1.1%, analyse an image 0.6% |
| Other / unknown | 4.6% | other/unknown 4.1%, asking about the model 0.4% |
| Self-expression | 4.3% | greetings/chitchat 2.0%, relationships/personal reflection 1.9%, games/role play 0.4% |

---

## 2. NLP foundations

- **Definitions** (p. 113): NLP is the AI subfield for interaction between computers and humans through natural language. Deep learning uses models with multiple processing layers that learn representations at multiple levels of abstraction.
- **History** (p. 103):

  | Period | Paradigm | Characteristics |
  |---|---|---|
  | 1950s – early 1990s | Rule-based systems | hand-written grammar rules; much effort; not scalable |
  | 1990s – late 2000s | Machine learning | early statistical models; learning from data; early machine translation |
  | 2000–2010 | Word vectors | LSA (dimension reduction of a term-document matrix); words in a semantic space; word embeddings |
  | 2010s – present | Deep learning | word2vec, RNNs, LSTMs, Transformers (e.g. BERT); contextual nuance |

- **Task difficulty ranking** (p. 104; Vajjale 2023), easiest to hardest: spell checking, keyword-based information retrieval, topic modelling, text classification, information extraction, **closed-domain conversation (around "medium")**, text summarisation, question answering, machine translation, **open-domain conversation ("hard")**.
- **Task tiers** (p. 106): NLP is the interdisciplinary combination of linguistics and computer science (computational linguistics), implemented through "tasks". *Simple:* tokenisation, stemming, lemmatisation, POS tagging, topic modelling, classification. *Difficult:* named-entity recognition, information retrieval, relation extraction, sentiment, text similarity, coreference. *Very difficult:* question answering, summarisation, text simplification, text and code generation, machine translation, chatbots / dialogue systems.
- **Syntax vs semantics** (p. 105): syntactic analysis (parsing) identifies the grammatical structure and dependency relations between words (parse tree). Semantic analysis identifies meaning; because language is polysemous and ambiguous, it is among the hardest areas of NLP.
- **Classic supervised pipeline** (p. 115–118; based on Bird et al. 2009, p. 222): toy task "is this term a Swiss company name?" (Transgourmet, Helvetia, SBB = 1; person names = 0). Training: input + label → feature extraction → ML algorithm; prediction: new input → feature extraction → classifier → label. p. 116 stresses building labelled corpora; p. 117 shows a decision tree over hand-made features (number of words, specificity, readability, spelling errors); p. 118 replaces feature extraction + learning with neural networks.

### 2.1 Embeddings

- A word becomes a vector, e.g. the 50-dimensional GloVe vector for "king" trained on Wikipedia (p. 107); vectors enable comparison and pattern recognition.
- **Distributional hypothesis** (p. 108): words that appear in similar contexts tend to have similar meanings.
- **Vector arithmetic:** king − man + woman ≈ queen, shown with a gensim-style `most_similar` call (p. 109); Bern − Switzerland + Germany ≈ Berlin (p. 114).
- **Similarity** (p. 114): cosine distance; on the slide dog–cat 0.23 vs cat–car 0.78.
- **Word2vec (2013)** (p. 110) captures analogies such as gender (man/woman, king/queen), capital–country (Paris/France), plural, pronouns and comparatives (slow/slower/slowest).
- **Embedding Projector** (p. 111; https://projector.tensorflow.org): Word2Vec 10K, 10,000 points in 200 dimensions, shown with PCA.

---

## 3. LLM fundamentals

### 3.1 Transformer, encoder and decoder

- **Transformer** (p. 119–120; "Attention is All You Need", see [learning-material.md](learning-material.md)): a neural architecture for sequence-to-sequence tasks such as machine translation. Recurrent models process tokens one after another; the Transformer uses **attention** to weigh all parts of the input simultaneously, capturing context and relationships between words rather than relying on position alone.
- **Encoder–decoder** (p. 120): maps an input to an output (understand the input, then create the output).
- **Decoder-only** (p. 120): creates diverse and novel content after learning structure and patterns from data.
- **BERT** (p. 119): Bidirectional Encoder Representations from Transformers, "a major development"; bidirectionality gives it the full context.
- **Masked language modelling** (p. 121, 134): hide a token and predict it from the surrounding words. Examples: a Wikipedia text about Zurich with "Zurich", "is" and "country" masked (p. 121); BERT on "[CLS] how are [MASK] doing today [SEP]" with "you" most probable (p. 134).
- **MLM benefits** (p. 135): bidirectional context; pre-train once on large corpora, then fine-tune per task (better than training from scratch); transfer learning with less labelled data.
- **GPT** (p. 140): *Generative* (predicts the next word), *Pre-trained* (on large amounts of data), *Transformer*. Chat properties: keeps a conversation going by remembering context; text streams in real time; **the same question gets different answers (random sampling)**. Takeaway on the slide: ChatGPT "has been designed to provide a human experience and please us."
- **Inconsistency:** p. 140 calls GPT's Transformer "encoder-decoder based", while p. 120 presents decoder-only models as the generative family. GPT models are decoder-only in the standard literature (inference from general knowledge; treat p. 140's wording as a slip).

### 3.2 Tokenization, next-token prediction and scale

- **Tokenization** (p. 142): all text becomes one long list of integers. Typical vocabulary ~10–100K tokens; **1 token ≈ 0.75 words**. Algorithms: Byte Pair Encoding (OpenAI), SentencePiece BPE (Llama 2). Why: simplification, efficient processing, handling a large vocabulary, flexible granularity.
- **Next-token prediction** (p. 145): for the context "The boy went to the" the model outputs a probability distribution, e.g. Playground 0.4, School 0.3, Park 0.15, Cafe 0.1, Hospital 0.05. Generation samples from this distribution, which is why outputs vary between runs (p. 140).
- **Model sizes** (p. 123; Momentum Works graphic): "small" (≤100B parameters) e.g. ELMo 94M, GPT-1 117M, BERT 340M, GPT-2 1.5B, LLaMA 65B; "large" (>100B) e.g. LaMDA 137B, GPT-3 175B ("the base of ChatGPT"), Gopher 280B, MT-NLG 530B, PaLM 540B, PaLM-E 562B; GPT-4 undisclosed.
- **Two example models** (p. 143; OpenAI 2020, Meta AI 2023):

  | | GPT-3 (2020) | LLaMA (2023) |
  |---|---|---|
  | Vocabulary | 50,257 | 32,000 |
  | Context length | 2,048 | 2,048 |
  | Parameters | 175B | 65B |
  | Training tokens | 300B | 1–1.4T |
  | Hardware / time | ~1,000–10,000 V100 GPUs, ~1 month (estimates) | 2,048 A100 GPUs, 21 days |
  | Cost | ~USD 1–10M | ~USD 5M |

- **Why scale** (p. 144): richer representations; better generalisation without task-specific training; **few-shot learning** (GPT-3 performs tasks from a few in-context examples). Challenges: high compute cost and possible bias amplification.

### 3.3 Pretraining data, compute and energy

- **LLaMA data mix** (p. 122; 1.4T tokens): CommonCrawl 67% (3.3 TB), C4 15% (783 GB), GitHub 4.5% (328 GB), Wikipedia 4.5% (83 GB), Books 4.5% (85 GB), ArXiv 2.5% (92 GB), StackExchange 2% (78 GB).
- **Common Crawl** (p. 124): the August 2025 crawl holds 2.44 billion web pages (424 TiB uncompressed).
- **Compute race** (p. 125, news headlines): OpenAI/Oracle Stargate (USD 500B, >5 GW); xAI plan for 50 million H100-scale units in 5 years; xAI's 100K-GPU Colossus cluster; a UAE AI campus.
- **Energy** (p. 126): Wells Fargo forecast of GenAI electricity demand reaching 652 TWh (vs 4,000 TWh total US demand in 2023). Google study (Aug 2025), per median text prompt: ~0.24 Wh (≈ 9 s of TV), 0.26 ml water (≈ 5 drops), ~0.03 g greenhouse gas (≈ loading one web page). Google's figures are for the median *Gemini Apps* text prompt (blog post of 21 Aug 2025, https://cloud.google.com/blog/products/infrastructure/measuring-the-environmental-impact-of-ai-inference), not for LLMs in general.

### 3.4 Training pipeline: pretraining → SFT → RM → RL

Built up over p. 141, 148, 150, 154; complete on p. 156.

| Stage | Dataset | Algorithm | Model | Notes |
|---|---|---|---|---|
| Pretraining | raw internet text, trillions of words (low quality, large quantity) | language modelling: predict the next token | base model | 1000s of GPUs, months; e.g. GPT, LLaMA, PaLM; can be deployed |
| Supervised finetuning (SFT) | demonstrations: ~10–100K ideal (prompt, response) pairs written by contractors (low quantity, high quality) | language modelling | SFT model | 1–100 GPUs, days; e.g. Vicuna-13B; can be deployed |
| Reward modelling (RM) | 100K–1M comparisons written by contractors | binary classification: predict rewards consistent with preferences | RM model | 1–100 GPUs, days |
| Reinforcement learning (RL) | ~10K–100K prompts written by contractors | RL: generate tokens that maximise the reward | RL model | 1–100 GPUs, days; e.g. ChatGPT, Claude; can be deployed |

RM + RL together = **RLHF** (p. 151, 154).

- **Base model** (p. 146): step 1 "pretraining" on a large unsupervised dataset, step 2 "finetuning" on a small supervised dataset (GPT-1-style input formats for classification, entailment, similarity, multiple choice).
- **Base models are not trained for dialogue** (p. 147): they only complete internet documents and often answer a question with more questions. Workaround: **"make your model look like a document"**, e.g. a reading passage followed by Q/A pairs ending in an open "A:", so GPT-2 is "tricked" into answering by completing the document.
- **Instruction tuning** (p. 149): SFT data are tuples of (task instruction, input, ground-truth output); example prompt on "monopsony" in economics with a model answer. Labelling instructions: **be helpful, be truthful, be harmless**. The guideline excerpt on the slide states that for most tasks, being truthful and harmless is more important than being helpful. The exception: rate the more helpful output higher only if it is much more helpful, only slightly less truthful/harmless, and the task is not in a "high stakes domain" (the excerpt's examples include loan applications, therapy, medical or legal advice). The excerpt appears to come from the InstructGPT labelling instructions, Ouyang et al. 2022 (inference).
- **RLHF steps** (p. 151–153, 156): sample prompts and generate several outputs each; humans rank them (p. 152: three answers ranked 1–3); train a reward model on the rankings, reading only the output at a special `<|reward|>` token, with a loss that measures consistency with the labelled ordering (p. 153); then optimise the policy against the reward. The glossary names Proximal Policy Optimization (p. 163).
- **Why RLHF works** (p. 155): **it is easier to discriminate than to generate** (spotting a good review is easier than writing one); plain supervised learning tends towards a "middle response"; reward signals adapt through iteration; reward modelling reduces inappropriate responses and hallucinations.
- **Base vs instruction-tuned:** a base model completes documents and is "not chat" (p. 147, 162); SFT/instruction tuning and RLHF turn it into an assistant (p. 149, 156). The open/proprietary timeline on p. 130 colours pre-trained models blue and instruction-tuned models orange.

---

## 4. Model landscape 2026 (as stated on the slides)

Names, parameter counts and scores below are reproduced from the slides, which cite https://lifearchitect.ai/models-table/ (p. 127–128). They were not independently verified.

- **New LLMs in summer 2026** (p. 127): 15 models listed, 11 Mixture-of-Experts and 4 dense. Examples (total / active parameters): GPT-6 Astra (OpenAI, 10,000B / 250B, MoE), Claude Fable 5.1 (Anthropic, 10,000B / 150B, MoE), Qwen3.8-Max-0902 (Alibaba, 2,400B / 95B, MoE), DeepSeek-V4.1-Flash (DeepSeek-AI, 552B / 16B, MoE), Gemini 3.8 Flash (Google DeepMind, 500B / 25B, MoE), Muse Spark 1.3 (Meta AI, 500B / 50B, MoE), K2 Horizon 375B-A23B (IFM/MBZUAI, UAE, MoE). Dense: Mercury 2.5 (Inception Labs, 300B), Quasar 438B (Multiverse Computing, Spain), Atlas (World Labs, 30B), Spark-X2.5-4B (iFlytek, 4B).
- **Benchmarks summer 2026** (p. 128):
  - GPQA top 5: GPT-6 Astra 96, Gemini 3.8 Flash 95.3, Claude Mythos Preview 94.5, GPT-5.4 94.4, Gemini 3.1 Pro 94.3.
  - HLE top 5: Claude Fable 5.1 65 (Sep 2026), Claude Opus 5 64.7 (Jul 2026), Claude Mythos Preview 64.7 (Apr 2026), Claude Mythos 5 64.5 (Jun 2026), DeepSeek-V4.1-Flash 63.9.
- **AI vs human baseline** (p. 129; International AI Safety Report 2025): on the benchmarks shown (MNIST, Switchboard, ImageNet, SQuAD 1.1/2.0, GLUE, MMLU, Big Bench, MATH, GPQA) AI performance climbs to roughly the human baseline; most curves reach or pass it, while the newest ones (Big Bench, GPQA) end just below it (read from the chart). Slide title: LLMs are "surpassing human-level performance in most tasks".
- **Open vs proprietary gap** (p. 131; Lewis Tunstall, Hugging Face, 7 May 2025): on LMSYS ELO the lag of open models shrank from ~1 year (GPT-4-0314) to ~2 months (DeepSeek-R1).
- **Arena 2026** (p. 132; Arena 2026, chart from the 2026 AI Index report): top closed model 1,503 (claude-opus-4-6-thinking), top open model 1,454 (glm-5).
- **Closed vs open source** (p. 157; Fiddler 2023):

  | | Closed source | Open source |
  |---|---|---|
  | Models | OpenAI GPT, Anthropic Claude, Grok, Gemini | LLaMA, Mistral, Qwen, DeepSeek, Kimi, EuroLLM |
  | Properties | direct use through API; fully managed; no control; very limited customisation; **data leaves the enterprise** | highly adaptive; customisable; fine-tuning possible; **data can stay within the enterprise** |

- **Apertus** (p. 133; https://huggingface.co/swiss-ai/Apertus-v1.5-70B): fully open Swiss LLM by ETH Zurich, EPFL and CSCS, launched 2025, with public weights, code and training recipes (inspection, adaptation, self-hosting). v1 was trained on 15T tokens in 1,800+ languages; the Swiss multilingual focus includes Swiss German and Romansh. **v1.5 (2026)** continues training with multimodal data and adds image/audio input, tool use, an optional thinking mode and context up to 262,144 tokens; the slide shows a v1.5 evaluation averaged over 44 text benchmarks. The Hugging Face model card (as of 2026-10-20) adds: Apache 2.0 licence plus an acceptable-use policy, thinking mode off by default, and **tool calling not supported in thinking mode**.
- **Comparing LLMs** (p. 159): table of GPT-4, LLaMA 3.1 and Claude (training data, special features, access, multimodality, use cases, parameter size, safety, strengths, open source). **Caveat: this table is outdated** next to the 2026 slides (e.g. Claude "52 Billion" parameters and "not multimodal", GPT-4 "estimated 1.5 Trillion+", LLaMA 3.1 "70 Billion+"). Use it only as an illustration of comparison criteria.
- **Dimensions for comparing LLMs** (p. 160): model size (parameters), training-data volume (TB/PB), performance (benchmark score, e.g. GLUE), generality (task list), training methodology, architecture, resource consumption (FLOPs, kWh), ethics and bias (qualitative), intended application domain. Leaderboard: Arena (https://chat.lmsys.org/?leaderboard on the slide; that host no longer resolves, and https://lmarena.ai/leaderboard redirects to https://arena.ai/leaderboard as of 2026-10-20).

---

## 5. Limitations and risks

- **Five limitations of GenAI and their enterprise risks** (p. 158):

  | Limitation | Risk | Headline on the slide |
  |---|---|---|
  | Hallucinations | libel | Australian mayor readies defamation suit over ChatGPT content |
  | Bias | reputational | OpenAI chatbot produces biased output despite guardrails |
  | Data privacy | security, confidentiality | Samsung bans staff AI use after a ChatGPT data leak |
  | Unclear sourcing | legal, IP/copyright | Getty Images sues the creators of Stable Diffusion for scraping |
  | Deliberate misuse | operational | AI used to spread misinformation |

- **Randomness** (p. 140): identical questions give different answers because of sampling.
- **Scaling costs** (p. 144): high compute cost and possible amplification of bias.
- **Energy and water** (p. 126): see §3.3.
- **Data pollution** (p. 112; Research Live, 26 Sep 2024): an open-source word-frequency project stopped updating because generative AI had "polluted" web text.
- **Writing risks** (p. 57): no guaranteed fact-checking; risk of producing text you don't fully understand.
- **Designed to please** (p. 140): "ChatGPT has been designed to provide a human experience and please us."
- Bias, ethics, legal and security are scheduled for LC5 / deck part 2 (p. 25, 98).

---

## 6. Prompting techniques covered so far

Deck part 1 teaches techniques only in passing, mostly inside the HCP method slides. Method context (step 3 prompt engineering, hypothesis template, evaluation) is in [course-overview.md](course-overview.md).

| Technique / practice | What the slides say | Source |
|---|---|---|
| Role + context + format | Scenario (Mrs. Schmidt's online-shop order is unusually slow; she asks when it will arrive) + role ("customer service representative Mark") + channel and style (reply by e-mail, "short and to the point"). The model returns a polite, concise e-mail signed by Mark | slides p. 19 |
| Expert role | "you are an excellent expert with 10 years of experience" | p. 84 |
| Add details for relevance | "a story for kids" vs "a story for kids aged 4-7" | p. 84 |
| Close the gaps | identify what is missing in outputs and instruct the model to address it | p. 84 |
| Zero-shot / few-shot | listed as techniques to try during refinement; GPT-3 can do tasks from a few in-context examples | p. 84, 144 |
| Step-by-step structure | "incorporate a step-by-step structure" | p. 84 |
| Conciseness | start with a short prompt and work up; "shorter is better"; reformulate instead of adding new instructions | p. 77, 84 |
| Bad-input testing | check outputs for "bad" inputs; use edge cases | p. 77, 84 |
| Systematic variation | test prompts across input texts × models × model parameters with hypothesis-based testing; report models, parameters, prompt conditions, text examples and the combinations tested | p. 77–78 |
| Document framing | for base models, make the prompt look like a document (passage + Q/A pairs) | p. 147 |
| Expect variation | same question, different answers (random sampling) | p. 140 |

**Definitions** (p. 163): *prompt engineering* is designing and refining inputs to guide a language model towards specific, desired outputs; *prompting* is guiding model behaviour by adding task-specific input text. Both happen at runtime, unlike fine-tuning or instruction tuning (post-training).

**Still to come (expected in deck part 2, not yet in the repo).** The lead-question table (p. 98) schedules:

| Cycle | Topic | Lead question (paraphrased) |
|---|---|---|
| LC3 | Prompt engineering: zero-shot & few-shot prompting | How do/will your teams actually use GenAI tools? |
| LC3 | Prompt engineering: chain-of-thought prompting & agentic frameworks | How much should AI decide on its own? How to organise AI pipelines with traditional data science? |
| LC4 | Agentic AI | What is agentic AI? |
| LC4 | Defining and building AI agents | How to build AI use cases with novel agentic frameworks? How to define agents? |
| LC5 | Bias, ethics and legal of AI | What could go wrong with AI, and who is responsible? |

The semester outline gives LS3 (30.10) the topic "NLP and LLM" and LC5 (20.11) "Prompt Engineering, Security, Legal, Bias & Final Presentation" (p. 25, 137), so the session in which the technique lectures fall is not certain. Until part 2 arrives, the self-study sources are the LC3 DeepLearning.AI short course "ChatGPT Prompt Engineering for Developers" (p. 28) and the LC2 reading list (p. 26–27), which includes Brown et al. 2020 (few-shot), Madaan et al. 2023 (Self-Refine), Schulhoff et al. 2024 (The Prompt Report), White et al. 2023 (prompt pattern catalog), Yao et al. 2023 (ReAct) and Zhuo et al. 2024 (ProSA, prompt sensitivity).

---

## 7. Glossary (slides p. 161–163)

| Term | Definition (paraphrased) | When used |
|---|---|---|
| Natural Language Processing (NLP) | AI subfield for the computational processing of human language | Fundamentals of NLP |
| Testing / Evaluation | compare outputs with a gold standard, user feedback, or a defined metric | Prompt evaluation |
| Data collection | gathering data from sources such as interviews, records or websites | Before training or testing |
| Syntactic analysis | grammatical structure of text and relationships between words | NLP analysis |
| Semantic analysis | identifying the meaning of language | NLP analysis |
| Data crawling | automatically browsing the web to collect website content | Pretraining data |
| Supervised learning | training on labelled examples to predict labels for new examples | Model training |
| Unsupervised learning | finding patterns in data without explicit labels | Model training |
| Parameter size | number of model parameters, usually in millions or billions | Model comparison |
| Large language model (LLM) | language model with many parameters trained on a large quantity of text | Training & inference |
| Base model | initial pre-trained model on a large text corpus; broad knowledge, not specialised, not chat | Pretraining |
| Pretraining | initial training on large text data | Pretraining |
| Fine-tuning | training a base model further on a smaller, task-specific dataset | Post-training |
| Instruction tuning | fine-tuning on a narrow dataset with explicit instructions in prompts; guides behaviour at inference | Post-training |
| Inference | using a trained model to predict or generate outputs for new, unseen data | Runtime |
| RLHF | humans rank the model's predictions; the model is fine-tuned with Proximal Policy Optimization | Post-training |
| Prompt engineering | designing and refining inputs to guide a model to specific, desired outputs | Runtime |
| Prompting | guiding model behaviour by adding task-specific input text | Runtime |

---

## 8. What this means for Para-Oracle

These are the team's readings of the lecture content (inference), not course requirements.

- **Scope argument:** closed-domain conversation ranks "medium" and open-domain conversation "hard" (p. 104). Restricting Para-Oracle to paragliding trip planning in the Swiss Alps is a defensible design choice for the paper ([paper-writing-guide.md](paper-writing-guide.md)).
- **Business framing for the pitch:** Para-Oracle sits in "GenAI in/as the product" (personalisation, p. 51) and resembles Google Cloud's Priceline trip-planning example (p. 53). In BCG terms it aims at level 3–4: human-like, proactive self-service (p. 54).
- **Rule-based vs open dialog** (p. 19): the in-chat UI combines free-text conversation with structured picks (e.g. clicking a launch site on a map), keeping the flexibility of open dialog while avoiding typed site names ([../project/generative-ui-a2ui.md](../project/generative-ui-a2ui.md)).
- **Hallucination is listed first** among the five limitations (p. 158), and truthful/harmless outrank helpful, with the helpfulness exception excluded for high-stakes domains (p. 149); flight planning counts as high-stakes. In a safety-critical domain, answers must come from tool/data output with source and timestamp, and lean towards "don't fly / check again" when data is missing or marginal ([../project/data-sources.md](../project/data-sources.md)).
- **Ambiguous semantics are real in our data** (p. 105): German O/NO/SO means E/NE/SE but French/Italian O/NO/SO means W/NW/SW. Normalise wind text deterministically in code, not in the LLM ([../project/data-pipeline.md](../project/data-pipeline.md)).
- **Sampling randomness** (p. 140): use low temperature for briefings, run each test prompt several times, and log model, parameters and prompt version per run, as the step-3 report requires (p. 77) (team assumption on temperature).
- **Token budget** (p. 142: 1 token ≈ 0.75 words): forecast and airspace payloads are large; return compact, ID-keyed tool results instead of raw dumps.
- **Evaluation:** "easier to discriminate than to generate" (p. 155) supports letting pilots rank or compare candidate answers pairwise, alongside the expert gold standard (p. 29, 87; glossary p. 161) ([../project/interview-guide.md](../project/interview-guide.md)).
- **Model choice:** justify it with the p. 160 dimensions and the closed/open trade-offs (p. 157). Trip plans and locations sent to a closed API leave the organisation (p. 157–158); Apertus v1.5 (p. 133) is a Swiss open alternative with tool use and a 262K context; its model card says tool calling does not work in thinking mode (fitness for our tool loop unverified). Avoid citing the outdated p. 159 table.
- **Sustainability figure** for the paper's limitations: ~0.24 Wh per median Gemini Apps text prompt (p. 126; Google's own figure, not transferable to other models without a caveat).

---

## Source caveats

- PDF page numbers differ from printed slide numbers; some pages repeat earlier slides (e.g. p. 133 prints "78"; p. 99/101/138/139 repeat the House of Innovation).
- p. 140 calls GPT "encoder-decoder based"; p. 120 and the standard literature treat GPT as decoder-only (§3.1).
- p. 159's LLM comparison is outdated relative to p. 127–133 (§4).
- p. 49 (Stack Overflow) is truncated in the PDF; find the original chart before citing the traffic decline.
- p. 69 prints no source; attributed to Chatterji et al. 2025, Figure 9, by matching the caption.
- Model names and scores on p. 127–128 are as printed (lifearchitect.ai); unverified. The static text of https://lifearchitect.ai/models-table/ (2026-10-20) does not mention most of these names (e.g. GPT-6 Astra, Claude Fable 5.1); the table itself appears to be embedded and may differ.
- Session numbering differs between the lead-question table (p. 98, "LC1–LC5") and the semester outline (p. 25/137, "LS1–LS3, LC4–LC5"); see [course-overview.md](course-overview.md).
