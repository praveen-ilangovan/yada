# RQ3a: General-purpose LLMs and VLMs that could write semantic descriptions of tables (as of 2026-12-10)

Scope: this is a list of open-weight models (most important) and hosted models (for reference) that could describe tables in YADA, a local-first agent running on an M4 Max with 64 GB of memory through Ollama. Research covered 15 tool calls (web search and fetch). No models were run.

Labels used throughout:
- **[E]** empirically established: a measured result in a primary source.
- **[D]** documented: stated on an official model card, library page or report.
- **[H]** hypothesis.
- **[I]** our interpretation.
- **[OQ]** open question.
- **[UNVERIFIED]** not confirmed against a primary source in this session.

Benchmark scores are never compared across different datasets or metrics.

---

## Q1. Which open-weight model families are current in late 2026, and what are their facts (architecture, parameters, modalities, context, image limits, document benchmarks, licence, local footprint)?

### Takeaway
The strongest locally runnable candidates that we could verify are:
- **Qwen3.6-35B-A3B**, an MoE vision-language model under Apache-2.0. It is already installed, and its card reports the best OmniDocBench1.5, CC-OCR and CharXiv figures among the models it compares.
- **Gemma 4 31B and 26B-A4B**, which take images and have a configurable visual-token budget for documents.
- **Qwen3.8-27B**, which is installed and takes text and images, but has almost no documented facts beyond the Ollama page.

Older but well-documented references are Qwen3-VL (2B to 235B), InternVL3.5, Mistral Small 3.2 24B and Llama 4 Scout. gpt-oss-20b takes text only. Every published benchmark we found measures parsing, OCR or QA. None measures table description.

### Cited Findings

#### Installed models (Ollama)

**Qwen3.6-35B-A3B** (Alibaba Qwen; Hugging Face card, April 2026)
- [D] It is a "Causal Language Model with Vision Encoder" with image and video input. It is a mixture of experts (MoE) with 35B total and 3B active parameters. — [HF Qwen/Qwen3.6-35B-A3B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)
- [D] It has 40 layers in a hybrid layout: "10 × (3 × (Gated DeltaNet → MoE) → 1 × (Gated Attention → MoE))". It has 256 experts, of which 8 routed experts and 1 shared expert are active. It was trained with multi-token prediction. — [HF card](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)
- [D] Context is 262,144 tokens natively and can be extended to about 1,010,000 with YaRN. The licence is Apache-2.0. The card follows "the February release of the Qwen3.5 series"; the collection was updated on 22 April and the citation gives 2026. — [HF card](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)
- [D] The card says nothing about the vision encoder's size or its image-resolution limits. — [HF card](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)
- [D] Vision and document benchmarks reported by the vendor, all from one table on the card:

  | Benchmark | Qwen3.6-35B-A3B | Qwen3.5-35B-A3B | Qwen3.5-27B | Gemma4-31B | Gemma4-26BA4B | Claude-Sonnet-4.5 |
  |---|---|---|---|---|---|---|
  | OmniDocBench1.5 | 89.9 | 89.3 | 88.9 | 80.1 | 74.4 | 85.8 |
  | CC-OCR | 81.9 | 80.7 | 81.0 | 75.7 | 74.5 | 68.1 |
  | CharXiv(RQ) | 78.0 | 77.5 | 79.5 | 67.9 | 69.0 | 67.2 |
  | AI2D_TEST | 92.7 | 92.6 | 92.9 | 89.0 | 88.3 | 87.0 |
  | HallusionBench | 69.8 | 67.9 | 70.0 | 67.4 | 66.1 | 59.9 |

  — [HF card](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)
- [D] The card does not report OCRBench, DocVQA, ChartQA or MMLongBench-Doc. — [HF card](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)
- [D] On Ollama, the qwen3.6 tags are 27b (18–19 GB), 35b (23 GB; this is also `latest`), 27b-mlx (19 GB) and 35b-mlx (23 GB). All have a 256K context, and the inputs are text and image. Ollama's stated aim for the release is "substantial upgrades in agentic coding and thinking preservation". — [Ollama qwen3.6](https://ollama.com/library/qwen3.6)
- [UNVERIFIED] The installed tag `qwen3.6:35b-a3b` did not appear in the tag list we retrieved; we assume it is the 23 GB `35b` build. We also found no Hugging Face card for the Qwen3.6-27B dense model in this session.

**Qwen3.8-27B** (Ollama)
- [D] The Ollama page lists qwen3.8 at 27B, with text and image input, tool use and thinking. It has a 256K context and an 18 GB build (`27b` and `27b-mlx`). The readme says "Native support for image and video understanding, from STEM diagrams and documents to hour-scale videos." Thinking is on by default, and the page names `reasoning_effort` and `preserve_thinking` controls. — [Ollama qwen3.8](https://ollama.com/library/qwen3.8)
- [UNVERIFIED] We did not find the architecture, licence, release date, Hugging Face card or tech report. The page shows benchmarks only as chart images, with no numbers in the text.

**Gemma 4** (Google DeepMind; Hugging Face card and Ollama)

Variants, all documented on the Ollama page:
- [D] **31B** is dense, with 30.7B parameters, 60 layers and a 256K context.
- [D] **26B A4B** is an MoE with 25.2B total and 3.8B active parameters. It uses 8 of 128 experts plus 1 shared expert, has 30 layers and a 256K context.
- [D] **E2B and E4B** have 2.3B and 4.5B "effective" parameters and a 128K context. They also take audio.
- [D] A **12B** variant is listed, but the page gives no architecture for it.

Source for the variants: [Ollama gemma4](https://ollama.com/library/gemma4)

- [D] The vision encoder has about 550M parameters on the 31B and 26B A4B, and about 150M on the edge models. Images can have variable aspect ratio and resolution. A visual-token budget of 70, 140, 280, 560 or 1120 sets the resolution; the page says higher budgets suit "OCR, document parsing, and reading small text". For multimodal prompts, put the image before the text. — [Ollama gemma4](https://ollama.com/library/gemma4); [HF google/gemma-4-31B-it](https://huggingface.co/google/gemma-4-31B-it)
- [D] Pre-training data covers "web documents, code, images, audio, with a cutoff date of January 2025". The card does not mention tables or charts in the training data. — [HF card](https://huggingface.co/google/gemma-4-31B-it)
- [D] OmniDocBench 1.5 is reported as average edit distance, where lower is better:

  | Model | OmniDocBench 1.5 edit distance |
  |---|---|
  | Gemma 4 31B | 0.131 |
  | Gemma 4 26B A4B | 0.149 |
  | Gemma 4 E4B | 0.181 |
  | Gemma 4 E2B | 0.290 |
  | Gemma 3 27B | 0.365 |

  Neither page reports DocVQA, ChartQA or OCRBench. — [Ollama gemma4](https://ollama.com/library/gemma4); [HF card](https://huggingface.co/google/gemma-4-31B-it)
- [I] The two Gemma 4 OmniDocBench figures use different metrics and must not be compared. Google reports an edit distance of 0.131 for the 31B. Qwen's card reports 80.1 for the same model, which looks like an overall score where higher is better.
- [D] Ollama sizes: 31b is 19–20 GB, 26b is 16–19 GB, 12b is 7.7–8.0 GB and e4b is 6.6–9.5 GB. — [Ollama gemma4](https://ollama.com/library/gemma4)
- [D] Licence: the Hugging Face metadata says `apache-2.0`, but the licence link points to a file named `gemma_4_license`. — [HF card](https://huggingface.co/google/gemma-4-31B-it)
- [OQ] The exact licence terms are unclear from these two sources.

**gpt-oss-20b** (OpenAI)
- [D] It is an MoE with 21B total and 3.6B active parameters and takes text only. The MoE weights are MXFP4-quantised after training. It "can run within 16GB of memory" and is under Apache-2.0. The paper is dated 8 August 2025. — [HF openai/gpt-oss-20b](https://huggingface.co/openai/gpt-oss-20b)
- [UNVERIFIED] The card we fetched did not state a context window.
- [I] It can only describe tables given as text (Markdown, HTML, JSON or DOCX XML). It cannot read page images.

#### Not installed: open-weight references

**Qwen3-VL** (Alibaba; Qwen3-VL Technical Report, arXiv:2511.21631, 26 November 2025)
- [D] Dense sizes are 2B, 4B, 8B and 32B. MoE sizes are 30B-A3B and 235B-A22B. Context is a native 256K for interleaved text, images and video. — [arXiv 2511.21631](https://arxiv.org/abs/2511.21631)
- [D] The 32B-Instruct card lists 33B parameters under Apache-2.0, with context "Native 256K… expandable to 1M". The architecture uses Interleaved-MRoPE and DeepStack, and OCR covers 32 languages. — [HF Qwen3-VL-32B-Instruct](https://huggingface.co/Qwen/Qwen3-VL-32B-Instruct)
- [UNVERIFIED] Neither the abstract nor the card text gives document or table benchmark numbers, because the card's charts are images.

**InternVL3.5** (Shanghai AI Lab / OpenGVLab; blog of 26 August 2025; arXiv 2508.18265)
- [D] Dense sizes are 1B, 2B, 4B, 8B, 14B (15.12B) and 38B (38.40B). MoE sizes are 20B-A4B, 30B-A3B (30.85B) and 241B-A28B. The language models are "initialized from Qwen3 and GPT-OSS". The vision encoders are InternViT-300M and InternViT-6B. Images use dynamic tiling, "max to 36 tiles of 448 × 448 in training, max to 128 tiles in testing". Pre-training used a 32K sequence length. — [InternVL3.5 blog](https://internvl.github.io/blog/2025-08-26-InternVL-3.5)
- [UNVERIFIED] Licence and the document benchmark numbers were not extracted, because the blog shows them as images.

**Llama 4 Scout** (Meta; Hugging Face card, released 5 April 2025)
- [D] It is an MoE with 17B active and 109B total parameters and 16 experts. It is natively multimodal (early fusion) and takes text and image. Context is 10M tokens. The card says it "can fit within a single H100 GPU with on-the-fly int4 quantization". — [HF Llama-4-Scout](https://huggingface.co/meta-llama/Llama-4-Scout-17B-16E-Instruct)
- [D] The Llama 4 Community License requires a separate licence above 700M monthly active users, plus "Built with Llama" attribution and compliance with the Acceptable Use Policy. — [HF Llama-4-Scout](https://huggingface.co/meta-llama/Llama-4-Scout-17B-16E-Instruct)
- [E] Instruction-tuned scores from the vendor: DocVQA (test) ANLS 94.4 and ChartQA relaxed accuracy 88.8. — [HF Llama-4-Scout](https://huggingface.co/meta-llama/Llama-4-Scout-17B-16E-Instruct)
- [H] At 109B total parameters, a 4-bit build would need roughly 55–60 GB. That is marginal on a 64 GB machine. This is arithmetic, not a measurement.

**Mistral Small 3.2 24B** (Mistral; `Mistral-Small-3.2-24B-Instruct-2506`)
- [D] It has 24B parameters and takes text and vision. The licence is Apache-2.0. It "requires ~55 GB of GPU RAM in bf16 or fp16". — [HF Mistral-Small-3.2](https://huggingface.co/mistralai/Mistral-Small-3.2-24B-Instruct-2506)
- [E] Vendor scores: DocVQA 94.86%, ChartQA 87.4%, AI2D 92.91%. — [HF Mistral-Small-3.2](https://huggingface.co/mistralai/Mistral-Small-3.2-24B-Instruct-2506)
- [UNVERIFIED] The card does not state the context window. Newer Mistral models (Mistral Small 4, Ministral 3, Magistral) were not checked.

**General VLMs on the OmniDocBench v1.6_full end-to-end leaderboard**

| Model | Overall | Table TEDS | Table TEDS-S |
|---|---|---|---|
| Ovis2.6-30B-A3B | 93.70 | 89.44 | 92.40 |
| Gemini 3 Pro | 92.91 | 89.15 | 92.96 |
| Gemini 3 Flash | 92.62 | 89.29 | 93.51 |
| Qwen3-VL-235B | 89.78 | 83.07 | 86.75 |
| GPT-5.2 | 86.59 | 82.95 | 87.93 |
| Kimi K2.5 | 84.53 | 80.76 | 84.00 |
| InternVL3.5-241B | 83.76 | 74.35 | 79.78 |

For contrast, specialised parsers reach a Table TEDS of about 97 (Youtu-Parsing-Omni 97.13, TeleOCR 96.82). — [OmniDocBench README](https://raw.githubusercontent.com/opendatalab/OmniDocBench/main/README.md)

- [D] OmniDocBench moved from v1.6 to v1.7 on 2026-04-30, and scores from different versions are not directly comparable. A preprint from May 2026 argues that top scores have saturated above 90% and that the benchmark may be contaminated. — [OmniDocBench README](https://raw.githubusercontent.com/opendatalab/OmniDocBench/main/README.md); [arXiv 2605.07492 (PureDocBench)](https://arxiv.org/html/2605.07492)
- [I] Ovis2.6-30B-A3B is a 30B-A3B model that sits at the top of the general-VLM group on table TEDS. It could be a local candidate, but we did not verify its card, licence or Ollama availability.

### Inferences
- [I] **Local feasibility on 64 GB.** Every installed model fits comfortably: qwen3.6 35b at 23 GB, gemma4 31b at 19–20 GB, qwen3.8 at 18 GB and gpt-oss-20b in about 16 GB. That leaves room for context and the KV cache.
- [I] **Throughput.** Qwen3.6-35B-A3B (3B active) and Gemma 4 26B-A4B (3.8B active) should decode faster than the dense 27B and 31B models, because fewer parameters are active per token.
  - [OQ] No published throughput measurements on an M4 Max were found.
- [I] **Description from page images.** Only the vision-capable models (qwen3.6, qwen3.8, gemma4) can describe a table from an image. gpt-oss-20b is limited to text serialisations of the table.
- [I] **Strongest documented candidate.** Among the installed models, Qwen3.6-35B-A3B has the strongest documented document-parsing evidence (OmniDocBench1.5, CC-OCR, CharXiv). Those benchmarks test transcription and chart reasoning, not description.

### Gaps
- The following families were not verified in this session: GLM-4.5V/4.6V, MiniCPM-V 4.5, Phi-4-multimodal, DeepSeek V3/R1 and DeepSeek-OCR, Pixtral, Molmo, olmOCR base models, Kimi-VL, newer Mistral models and Ovis2.6. Facts about them should be gathered separately or treated as unverified.
  - The only partial figure found is MiniCPM-V 4.5 8B at 58.8 on the OCRBench v2 English average. It comes from an aggregated leaderboard page that we did not check against the primary source. — [OCRBench v2](https://99franklin.github.io/ocrbench_v2/)
- The Qwen3.8 licence and architecture, the Qwen3.6-27B card, the vision-encoder resolution limits for Qwen3.6, and the Qwen3-VL and InternVL3.5 document benchmark numbers (shown only as images) all remain unverified.
- No vendor reported TableBench, WikiTQ, TabFact or MMTab results for these model families in the sources we read.

## Q2. Hosted references (OpenAI, Gemini, Claude)

### Takeaway
On the general-VLM part of OmniDocBench v1.6_full, Gemini 3 Pro and Flash lead table TEDS among hosted models at about 89. GPT-5.2 scores 82.95. Qwen's card lists Claude Sonnet 4.5 at 85.8 on OmniDocBench1.5. We did not fetch any pricing pages.

### Cited Findings
- [E] OmniDocBench v1.6_full Table TEDS: Gemini 3 Pro 89.15, Gemini 3 Flash 89.29, GPT-5.2 82.95. — [OmniDocBench README](https://raw.githubusercontent.com/opendatalab/OmniDocBench/main/README.md)
- [E] As reported by Qwen, Claude-Sonnet-4.5 scores 85.8 on OmniDocBench1.5 and 68.1 on CC-OCR. These are vendor-run comparisons. — [HF Qwen3.6-35B-A3B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)
- [E] Among the models compared in the table-understanding study (Borisova et al., 2025), Gemini-2.0-Flash performed best overall, including on table-to-text. — [arXiv 2507.00152](https://arxiv.org/html/2507.00152v1)

### Inferences
- [I] Hosted models are useful mainly as an upper-bound reference or as a judge. Their table-structure scores are close to those of the best open general VLMs and well below specialised parsers.

### Gaps
- Pricing pages and documented table or file-input capabilities for OpenAI, Gemini and Anthropic were not fetched in this session. They need a separate lookup.

## Q3. Which capability does each model have: extraction, structure recognition, encoding, QA or description?

### Takeaway
The published evidence covers extraction and structure (OmniDocBench TEDS, CC-OCR, OCRBench) and QA (DocVQA, ChartQA, CharXiv). No model card reports a table-description metric.

### Cited Findings
- [D] OmniDocBench's overall score is ((1 − text edit distance) × 100 + Table TEDS + Formula CDM) / 3. TEDS scores the structure and content of the table HTML, and TEDS-S scores structure only. This is a transcription measure. — [OmniDocBench README](https://raw.githubusercontent.com/opendatalab/OmniDocBench/main/README.md)
- [D] DocVQA (ANLS) and ChartQA (relaxed accuracy) score short-answer QA. — [HF Llama-4-Scout](https://huggingface.co/meta-llama/Llama-4-Scout-17B-16E-Instruct); [HF Mistral-Small-3.2](https://huggingface.co/mistralai/Mistral-Small-3.2-24B-Instruct-2506)

### Inferences
Capability by model, based on the evidence above:

| Model | Extraction / structure (from images) | QA | Description |
|---|---|---|---|
| Qwen3.6, Qwen3.5 | [E] OmniDocBench, CC-OCR | [E] CharXiv | none reported |
| Gemma 4 | [E] OmniDocBench edit distance | none reported | none reported |
| Qwen3-VL-235B, InternVL3.5-241B | [E] OmniDocBench table TEDS | — | none reported |
| Llama 4 Scout, Mistral Small 3.2 | — | [E] DocVQA, ChartQA | none reported |
| gpt-oss-20b | no image extraction | — | none reported |

- [I] For gpt-oss-20b, any table-description ability is only a hypothesis. It is the expected behaviour of a general LLM given a text serialisation of the table.
- [I] A high TEDS score suggests the model can read a table image accurately, which is necessary for describing it faithfully but not sufficient. QA scores show the model can locate cells, not that it can write a complete, non-interpretive description of what the table contains.

### Gaps
- [OQ] Does TEDS or QA accuracy correlate with description faithfulness? No source tested this.

## Q4. Published evaluations of LLMs or VLMs that generate table descriptions, summaries or captions

### Takeaway
The evidence is thin. Studies of table-to-text find that image input modestly beats text serialisations for small multimodal LLMs, that scientific tables are much harder, and that n-gram metrics and LLM judges are unreliable for this task. We found no benchmark of neutral "what this table contains" descriptions.

### Cited Findings
- [E] **Borisova et al. (DFKI and others), arXiv 2507.00152, 30 June 2025.**
  - Setup: they evaluated Gemini-2.0-Flash, Qwen2.5-VL 3B and 7B, LLaVA-NeXT 8B, Idefics3 8B, Llama-3.2-3B, Qwen2.5 3B and 14B and Mistral-Nemo 12B. Tables were given as Image, Dict, HTML, XML and LaTeX, and the table-to-text sets were numericNLG, SciGen, LogicNLG and Logic2Text.
  - Image vs. text: "The use of images outperforms the use of text across all metrics by approximately 1-13%." Averaged over table-to-text, Image scored BertScore F1 0.86 and ROUGE-L 0.32, against 0.85 and 0.24 for Dict.
  - Text formats differed by at most about 4%.
  - Domain: scientific tables were markedly worse (ROUGE-L 0.15 vs. 0.36 for non-scientific tables), and SciGen scored lowest (ROUGE-L 0.13).
  - Size: the authors found "no correlation between model size and accuracy".

  — [arXiv 2507.00152](https://arxiv.org/html/2507.00152v1)
- [E] **Synthetic SQL column descriptions (arXiv 2408.04691).**
  - Setup: they built a gold set from BIRD-Bench column descriptions corrected by humans.
  - Results: GPT-4o and Command R+ produced the best descriptions. LLM-as-judge "did not align well with human evaluations". This is the closest published task to describing table contents. — [arXiv 2408.04691](https://arxiv.org/html/2408.04691v3)
- [D] **FreshTab (arXiv 2510.13598)** is a live benchmark of Wikipedia table-to-text insights. It reports that automatic metrics performed poorly and that LLM judges were more reliable. — [arXiv 2510.13598](https://arxiv.org/pdf/2510.13598)
- [D] **TabXEval (arXiv 2505.22176)** argues that BLEU and ROUGE miss structural and semantic table errors. It addresses text-to-table generation, not description. — [arXiv 2505.22176](https://arxiv.org/html/2505.22176v1)

### Inferences
- [I] Table-to-text benchmarks such as SciGen and LogicNLG reward descriptions of findings or logical claims. That is the opposite of YADA's goal, which is to describe what information a table contains. Their scores are only weak evidence of suitability.
- [I] The image-beats-text result comes from 3B–8B models of the 2024–25 generation and may not hold for current models.
- [OQ] Whether the image advantage holds for Qwen3.6 or Gemma 4 against clean HTML is untested. YADA would need to run its own A/B test.
- [I] The two sources above disagree on LLM judges: the column-description paper found poor agreement with humans, while FreshTab found judges better than automatic metrics. This argues for calibrating any judge against human labels before relying on it.

### Gaps
- No evaluation of 2026 models (Qwen3.5/3.6, Gemma 4, gpt-oss) on table description was found.
- Several candidate faithfulness studies were not read in full: TabFaith (STAF metric), LOOMSUM (arXiv 2609.00241), VALOR-EVAL (arXiv 2404.13874) and arXiv 2409.03961. Each search snippet showed only a reference list.
- No published table-description results were found for MMTab/Table-LLaVA in this session.
