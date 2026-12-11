# RQ3b: Specialised table models vs large general LLMs for semantic table descriptions

Scope: models specialised for tables or documents, and whether they can replace a 30B+ general LLM for YADA's task, which is to write faithful natural-language descriptions of *what information a table contains* (not findings, not QA) for later embedding. Research date: 2026-12-10. Target hardware: Apple M4 Max, 64 GB.

Labels used: **[EST]** empirically established (a reported, peer-reviewed or reproducible measurement); **[DOC]** documented (stated by a model card, README or abstract, not independently checked); **[HYP]** hypothesis; **[INT]** our interpretation; **[OPEN]** open question.

Verification note: I fetched every source cited below during this session (arXiv abstract pages, arXiv HTML, GitHub READMEs, Hugging Face cards). Most arXiv pages were abstract-only, so the per-dataset numbers often come from model cards or READMEs rather than the papers themselves. A small, fast model summarised each fetched page. Numbers are reproduced as the pages stated them; anything I could not confirm is listed under Gaps.

Capability taxonomy (used throughout):
1. Table extraction/detection: finding where tables are on a page.
2. Table structure recognition (TSR): rows, columns, spans and cells, output as HTML, OTSL or Markdown.
3. Table encoding/representation learning: learned embeddings of tables or cells.
4. Table QA/reasoning: answering questions or verifying facts over tables.
5. Natural-language description generation: table-to-text.

---

## Q1. Table extraction, structure recognition and document-parsing models: what they output, how they score, size, licence, local feasibility

### Takeaway
Capabilities 1 and 2 are mature and cheap. Sub-1B to 3B document VLMs (PaddleOCR-VL 0.9B, MinerU2.5 1.2B, Granite-Docling 258M, dots.ocr 3B) and the 110 MB TATR detectors produce HTML, OTSL or Markdown table structure that competes with frontier general models on OmniDocBench. None of them generates semantic descriptions, so for YADA they are a front end (structure in), not a replacement for the description model.

### Cited Findings

**OmniDocBench (end-to-end document parsing benchmark, opendatalab)**
- [DOC] The README's current version is v1.6, with leaderboard additions dated as late as 2026-12-07. The v1.6_full end-to-end table reports these Table TEDS / TEDS-S scores: PaddleOCR-VL (0.9B) 90.65 / 93.74; MinerU-2.5 (1.2B) 87.88 / 91.47; dots.ocr (3B) 87.18 / 90.58; MonkeyOCR-pro-3B 84.35 / 88.62; olmOCR (7B) 83.00 / 87.17; Nanonets-OCR-s (3B) 80.18 / 84.51; Marker 65.77 / 73.24; Gemini 3 Pro 89.15 / 92.96; Gemini 3 Flash 89.29 / 93.51; GPT-5.2 82.95 / 87.93; Qwen3-VL-235B 83.07 / 86.75. It also lists a "PaddleOCR-VL-1.8" (0.9B) at 96.63 / 98.33 and "MonkeyOCR V2" at 88.26 / 91.24. — [OmniDocBench GitHub](https://github.com/opendatalab/OmniDocBench)
- [DOC] An older v1.0 table-only subset reports a single overall TEDS, including GOT-OCR 72.2 and Qwen2-VL-7B 70.2. The README notes this subset is a different evaluation, so these scores are not comparable with v1.6. — [OmniDocBench GitHub](https://github.com/opendatalab/OmniDocBench)
- [INT] On this benchmark, sub-3B specialist parsers match or exceed frontier general models (GPT-5.2, Qwen3-VL-235B) on table *structure* fidelity. This is a statement about structure recognition only.

**Table Transformer (TATR, Microsoft; PubTables-1M)**
- [DOC] The repo provides a DETR-R18 table detector and four structure models: TATR-v1.0 on PubTables-1M; v1.1-Pub; v1.1-Fin on FinTabNet.c; and v1.1-All on both. Each is about 110 MB. PubTables-1M has 575,305 page images and 947,642 tables. — [microsoft/table-transformer](https://github.com/microsoft/table-transformer)
- [DOC] Reported detection scores: AP50 0.995, AP 0.970. Structure (v1.0): GriTS-Top 0.9849, GriTS-Con 0.9850, AccCon 0.8243. The output can be HTML or CSV. The licence is MIT. TATR needs separate OCR or PDF text extraction for cell content. The repository is archived (read-only). — [microsoft/table-transformer](https://github.com/microsoft/table-transformer)

**TableFormer (IBM; used in Docling)**
- [DOC] Nassar, Livathinos, Lysak and Staar, arXiv:2203.01017 (March 2022). TableFormer adds a cell-detection decoder so cell text can be taken directly from programmatic PDFs, and it replaces the LSTM decoders with transformers. The abstract reports TEDS rising from 91% to 98.5% on simple tables and from 88.7% to 95% on complex tables; the abstract page does not name the dataset for these figures. — [arXiv:2203.01017](https://arxiv.org/abs/2203.01017)

**Granite-Docling-258M and SmolDocling-256M (IBM / Hugging Face)**
- [DOC] Granite-Docling is built on Idefics3, with a SigLIP2-base-512 encoder and a Granite 165M LM. The card lists about 0.3B parameters in safetensors. It outputs DocTags, with tables in OTSL. Licence: Apache-2.0. Released 2025-09-17. On FinTabNet at 150 dpi it reports TEDS-structure 0.97 and TEDS-with-content 0.96, against 0.82 and 0.76 for SmolDocling-256M-preview. The card says it is "not intended for general image understanding" and recommends using it within Docling. — [HF granite-docling-258M](https://huggingface.co/ibm-granite/granite-docling-258M)
- [DOC] SmolDocling has 256M parameters and outputs DocTags. The authors say it "competes with other Vision Language Models that are up to 27 times larger". — [arXiv:2503.11576](https://arxiv.org/abs/2503.11576)

**PaddleOCR (PP-StructureV3, PaddleOCR-VL)**
- [DOC] The PaddleOCR 3.0 Technical Report (arXiv:2507.05595, July 2025) covers PP-OCRv5, PP-StructureV3 (hierarchical document parsing) and PP-ChatOCRv4. It describes the toolkit as "Apache-licensed". The abstract page does not mention SLANet, SLANeXt or PP-DocLayout. — [arXiv:2507.05595](https://arxiv.org/abs/2507.05595)
- [DOC] PaddleOCR-VL (arXiv:2510.14528, October 2025; v4 November 2025) is a 0.9B VLM: a NaViT-style dynamic-resolution encoder plus ERNIE-4.5-0.3B. It covers 109 languages and handles text, tables, formulas and charts, with claimed SOTA on page- and element-level benchmarks. The abstract gives no speed figures. — [arXiv:2510.14528](https://arxiv.org/abs/2510.14528)

**MinerU2.5 (opendatalab)**
- [DOC] A 1.2B decoupled VLM. It analyses layout on a downsampled page, then recognises content in native-resolution crops. The paper was submitted September 2025. — [arXiv:2509.22186](https://arxiv.org/abs/2509.22186)
- [DOC, secondary source] Licensing is in flux. Older MinerU releases and the MinerU2.5-2509-1.2B weights were reported as AGPL-3.0. Newer releases reportedly moved to a custom Apache-2.0-based licence with scale and attribution conditions. I did not read the official LICENSE file. — [search summary incl. wikidocs licence survey](https://wikidocs.net/441164); [Voxel51 model zoo entry](https://docs.voxel51.com/model_zoo/models/opendatalab_MinerU2_5_2509_1_2B.html)

**dots.ocr (rednote-hilab)**
- [DOC] Safetensors lists 3B parameters, and the text describes a "1.7B-parameter LLM foundation". Licence: MIT. Tables are output as HTML. The card reports OmniDocBench TableTEDS of 88.6 (EN) and 89.0 (ZH), which differs from the 87.18 on the v1.6 leaderboard, presumably because of a different benchmark version. Released 2025-07-30. Stated limitations: "not yet perfect for high-complexity tables", repetition loops on runs of special characters, and no optimisation for high throughput. — [HF rednote-hilab/dots.ocr](https://huggingface.co/rednote-hilab/dots.ocr)

**olmOCR (AllenAI)**
- [DOC] Listed at 7B on OmniDocBench (Table TEDS 83.00 in v1.6) — [OmniDocBench](https://github.com/opendatalab/OmniDocBench). Code and weights are reported as Apache-2.0; the olmOCR-7B-0725 card carries license: apache-2.0. — [olmOCR-7B-0725 README](https://huggingface.co/allenai/olmOCR-7B-0725/blob/d0409792bb38151d3258ca38331ea398d2c78b7b/README.md)

**Marker (Datalab)**
- [DOC] The code is Apache-2.0. The weights use a modified AI Pubs Open Rail-M licence, free for research, personal use and startups under $5M in funding or revenue; other commercial use requires payment. Tables are output as Markdown, or as HTML via TableConverter. Marker uses Surya 2.5 (a 0.69B VLM) and Indra ONNX models. The optional `--use_llm` mode sends tables to an external or Ollama LLM for merging and formatting. Self-reported table scores: OmniParseBench table family 78.3 (vllm mode) against docling 72.0; olmOCR-bench Tables 90.9 (vllm). — [datalab-to/marker](https://github.com/datalab-to/marker)

**UniTable**
- [DOC] Peng et al., arXiv:2403.04822 (March 2024). Self-supervised pretraining on unannotated table images, with structure, cell content and bounding boxes all cast as language modelling. It claims SOTA on "four of the largest TR datasets" and claims to beat GPT-4o, GPT-4V and LLaVA. The abstract gives no numbers, and code is public. — [arXiv:2403.04822](https://arxiv.org/abs/2403.04822)

### Inferences
- [INT] Every model in this group outputs *structure plus cell text* (HTML, OTSL/DocTags or Markdown). None is trained to produce a semantic description. They solve capabilities 1 and 2 only.
- [INT] Local feasibility on an M4 Max with 64 GB is not a constraint for this group: 0.3B to 7B parameters, and 110 MB for TATR. Practical blockers are runtime support (several assume CUDA or vLLM; Granite-Docling warns about bf16 and vLLM weight issues) and licences (Marker weights; MinerU AGPL or conditional terms).
- [INT] The scores measure structure fidelity (TEDS, GriTS) against ground-truth HTML. They do not measure whether downstream descriptions are faithful. A high TEDS is necessary but not sufficient for YADA.
- [HYP] Better structure input (correct header hierarchy and spans) likely improves the faithfulness of descriptions from any downstream LLM, because misread headers would otherwise propagate into the description. This is untested here.

### Gaps
- Not fetched this session, so no verified claims: Nougat (Meta, arXiv:2308.13418), GOT-OCR2.0 (arXiv:2409.01704), Florence-2, docTR, Nanonets-OCR (only its OmniDocBench row is verified), PP-DocLayout, SLANet/SLANeXt per-module PubTabNet TEDS, and MonkeyOCR's paper. Their architectures, licences and PubTabNet/FinTabNet numbers are unverified.
- The OmniDocBench v1.6 rows for PaddleOCR-VL-1.8, MonkeyOCR V2, Gemini 3 and GPT-5.2 came through an automated page summary. They should be checked by hand against the README before anyone quotes them.
- No published latency figures on Apple Silicon were found for any of these models.
- MinerU's current official licence text was not read; only secondary sources were.

---

## Q2. Table encoders, representation learning and table-reasoning LLMs: objectives, and whether they can generate descriptions

### Takeaway
Encoder-only table models such as TUTA (and, by their published designs, TAPAS, TaBERT, TURL and TABBIE) learn cell and table representations for classification, retrieval or QA. They cannot generate text. Table-tuned decoder LLMs (TableLlama 7B, StructLM 7–34B, TableLLM 8B, TableGPT2 7B/72B, Table-LLaVA) can generate text, but they were trained on QA, fact-checking, SQL, manipulation and highlighted-cell table-to-text. None was trained on schema-level "what does this table contain" descriptions.

### Cited Findings

**Encoders (capability 3)**
- [DOC] TUTA (Wang et al., Microsoft; KDD'21; arXiv:2010.12537) uses a "bi-dimensional coordinate tree" with tree-based attention and position embeddings to model hierarchical and spatial structure. It is pretrained with three progressive objectives at the token, cell and table levels, and fine-tuned for cell-type and table-type classification, with SOTA claimed on five datasets. — [arXiv:2010.12537](https://arxiv.org/abs/2010.12537)
- [INT] TUTA's downstream tasks are classification, so it is an understanding encoder, not a generator. Its handling of hierarchical headers is relevant if YADA wanted a header-role classifier as preprocessing.

**Table-tuned generative LLMs (capabilities 4 and partly 5)**
- [DOC] TableLlama (Zhang, Yue, Li, Sun; OSU; NAACL 2024; arXiv:2311.09206) is Llama 2 7B fine-tuned with LongLoRA on TableInstruct. On 7 of 8 in-domain tasks it is comparable to or better than task-specific SOTA, and on 6 held-out datasets it gains 5–44 points over its base model. The abstract compares against task-specific SOTA, not GPT-4. — [arXiv:2311.09206](https://arxiv.org/abs/2311.09206)
- [DOC] TableInstruct (CC-BY-4.0) has these in-domain evaluation sets: column population, column type, entity linking, FeTaQA, HiTab, relation extraction, row population and TabFact. The out-of-domain sets are FEVEROUS, HybridQA, KVRET, ToTTo, WikiSQL and WikiTQ. — [HF osunlp/TableInstruct](https://huggingface.co/datasets/osunlp/TableInstruct)
- [DOC] StructLM (Zhuang et al.; arXiv:2402.16671, v7 October 2024) is trained on about 1.1M instruction examples (about 700k structured-knowledge examples plus SlimOrca), using Mistral-7B and CodeLlama 7B/13B/34B. It beats task-specific models on 16 of 18 datasets, and on 6 held-out tasks it beats TableLlama by about 35% on average. Scaling from 7B to 34B gave "marginal benefits". — [arXiv:2402.16671](https://arxiv.org/abs/2402.16671); [HTML v7](https://arxiv.org/html/2402.16671v7)
- [DOC] StructLM's stated limitations: the training data is academic datasets with specific formatting conventions, so the model may overfit those conventions, and held-out evaluation relies on heuristic output matching. — [arXiv HTML v7](https://arxiv.org/html/2402.16671v7)
- [DOC] TableLLM (arXiv:2403.19318; v3 February 2025) is an 8B model for table manipulation in documents and spreadsheets in real office scenarios. It is trained with distant supervision and cross-way validation of generated data. The abstract does not describe description generation. — [arXiv:2403.19318](https://arxiv.org/abs/2403.19318)
- [DOC] TableGPT2 (Su et al.; arXiv:2411.02059, November 2024) comes in 7B and 72B. It adds a dedicated table encoder, for schema- and cell-level information, fused into the decoder in the style of a vision-language model. It is trained on more than 593.8K tables and 2.36M query-table-output tuples, and reports average gains of 35.20% (7B) and 49.32% (72B) across 23 benchmark metrics. The abstract does not state a weights licence. — [arXiv:2411.02059](https://arxiv.org/abs/2411.02059)
- [DOC] Table-LLaVA / MMTab (Zheng et al.; ACL 2024; arXiv:2406.08100) is a multimodal LLM that takes table *images*. It "significantly outperforms recent open-source MLLM baselines on 23 benchmarks". The abstract does not state the size or give a GPT-4V comparison. — [arXiv:2406.08100](https://arxiv.org/abs/2406.08100)

### Inferences
- [INT] Generation ability is architectural. The encoder-only models (TUTA, and by design TAPAS, TaBERT, TURL and TABBIE) would need a decoder added and fine-tuned to describe anything. The decoder LLMs can generate, but their training targets are answers, verdicts, SQL or one-sentence highlighted-cell statements.
- [INT] TableGPT2's table-encoder design is the only one found that resembles "table representation fed into a generator". Its targets are still query-driven (query-table-output), not descriptions.
- [HYP] Because these models are tuned to academic prompt formats (StructLM's own limitation), they may follow a free-form "describe what this table contains" instruction worse than a general instruction-tuned model of the same size. See the WikiTableText evidence in Q4.

### Gaps
- Not fetched this session, so no verified claims: TAPAS (Google, arXiv:2004.02349; Apache-2.0 per its repo, unverified), TaBERT (Meta, arXiv:2005.08314), TURL (arXiv:2006.14806), TABBIE (arXiv:2105.02584), TaPEx (arXiv:2107.07653), and TabSQLify. Their objectives (MLM, cell masking, masked column prediction, SQL-execution pretraining) are recalled from training knowledge and not verified here.
- Weights licences for TableLlama, StructLM, TableLLM, TableGPT2 and Table-LLaVA were not checked on their HF cards. TableLlama inherits the Llama 2 licence, but that is unverified.
- TableGPT2's base model is not on its abstract page (believed to be Qwen2.5, unverified).
- I found no GPT-4 comparison in the TableLlama abstract. Any "TableLlama vs GPT-4" numbers would need the full paper.

---

## Q3. Specialised table-to-text models (ToTTo, LogicNLG, FeTaQA, QTSumm, WikiTableText) and reported faithfulness

### Takeaway
Table-to-text research is about *content* statements: one sentence about highlighted cells (ToTTo), logical inferences (LogicNLG/PLOG), or query-focused answers and summaries (FeTaQA, QTSumm). Baselines are fluent but hallucinate. Fine-tuned small models score well on their own dataset's n-gram metrics but transfer poorly. No benchmark found targets YADA's kind of description, which is about what information a table contains.

### Cited Findings
- [EST] ToTTo (Parikh et al., Google; EMNLP 2020; arXiv:2004.14373): over 120k training examples. Given a Wikipedia table and highlighted cells, produce a one-sentence description. Annotators revised the targets for faithfulness. Baselines are "usually fluent" but often include phrases the table does not support. — [arXiv:2004.14373](https://arxiv.org/abs/2004.14373)
- [EST] PLOG (Liu, Dong, Okazaki, Han, Zhang; Microsoft/Tokyo Tech; EMNLP 2022; arXiv:2205.12697) pretrains on table-to-logical-form generation, using forms collected without human annotation, then fine-tunes for table-to-text on LogicNLG and the new ContLog. It "outperforms strong baselines by a large margin on the logical fidelity". The abstract does not state backbone sizes. — [arXiv:2205.12697](https://arxiv.org/abs/2205.12697)
- [EST] Zhao et al. (Yale; EMNLP 2023 Industry; arXiv:2305.14987) evaluated LLMs on LogicNLG, LoTNLG, FeTaQA and F2WTQ. GPT-4 "can work effectively" as a table-to-text generator, evaluator and feedback generator, with a "significant performance gap" to open models such as Tulu and LLaMA-2. — [arXiv:2305.14987](https://arxiv.org/abs/2305.14987)
- [DOC] QTSumm (arXiv:2305.14303) has 7,111 human-annotated query-summary pairs over 2,934 tables. It compares fine-tuned BART-family systems (TAPEX, OmniTab, ReasTAP) with zero-shot LLMs. — [QTSumm PDF](https://arxiv.org/pdf/2305.14303). I could not read the results table reliably, so I make no claim on which scored higher.
- [DOC] LFTQA-Eval (EMNLP 2024) collects human faithfulness judgements of LLM outputs on QTSumm and benchmarks automatic metrics against them. — [ACL Anthology 2024.emnlp-main.815](https://aclanthology.org/2024.emnlp-main.815.pdf) (search snippet only; not fetched in full)
- [DOC, unverified beyond snippet] TabFaith (2026) reports that BLEU, PARENT and BERTScore correlate poorly with human structural-faithfulness judgements (r ≤ 0.60). — [ACL Anthology 2026.surgellm-1.21](https://aclanthology.org/2026.surgellm-1.21/)
- [EST] StructLM reports BLEU on data-to-text (ToTTo, FeTaQA, DART held-in; WikiTableText held-out); see Q4 for the numbers. — [arXiv HTML v7](https://arxiv.org/html/2402.16671v7)

### Inferences
- [INT] Task mismatch with YADA: ToTTo, LogicNLG, FeTaQA and QTSumm all produce *findings* (facts, inferences, answers). YADA explicitly does not want findings. It wants a description of the table's scope: entities, measures, dimensions, units, period and granularity. A model that is excellent on ToTTo is optimised for the wrong output.
- [INT] The metrics used (BLEU, ROUGE, PARENT) are reference-overlap metrics and, per TabFaith's claim, poorly aligned with human faithfulness judgements. Reported "faithfulness" therefore does not carry over to YADA's goal.
- [HYP] The closest proxies would be table captioning or schema/metadata generation for table retrieval. These were outside this sub-question and are probably covered by sibling research questions.

### Gaps
- No small (<10B) open model fine-tuned specifically for *schema-level* table description was found, so whether one exists is still an open question [OPEN].
- PLOG's backbone sizes, ToTTo's metric values, and QTSumm's numeric results were not verified (abstract pages only).
- Whether T5/BART ToTTo checkpoints are publicly released with weights and licences was not checked.

---

## Q4. Could a smaller specialised pipeline replace a 30B+ general model for descriptions? Evidence and mismatches

### Takeaway
The evidence supports a split. Small specialised models can replace large models for *structure* (Q1) and match or beat larger models on *in-distribution* table tasks. On held-out description formats, table-tuned 7–34B models collapse (WikiTableText BLEU 3.4–17.1 against a SoTA of 33.7), and scaling 7B→34B barely helps. A fine-tuned small model replacing a general model for YADA's novel description task is therefore an untested hypothesis with negative indirect evidence. "Structure recogniser + small general instruction-tuned LLM" is the plausible small-model route, but it needs YADA's own evaluation.

### Cited Findings
- [EST] StructLM BLEU results (paper's Table; SoTA / ChatGPT / TableLlama / StructLM-7B-Mistral / 7B / 13B / 34B):
  - ToTTo (held-in): 49.9 / 20.7 / – / 49.8 / 49.4 / 49.3 / 50.2
  - FeTaQA (held-in): 39.0 / 7.4 / 39.0 / 37.5 / 36.0 / 35.6 / 37.5
  - DART (held-in): 52.0 / 59.0 / – / 63.2 / 62.2 / 61.4 / 61.8
  - WikiTableText (held-out): 33.7 / 3.8 / 3.4 / 17.1 / 8.3 / 9.3 / 8.8

  — [arXiv HTML v7](https://arxiv.org/html/2402.16671v7)
- [EST] StructLM authors: going from 7B to 34B brings "marginal benefits", and StructLM-34B does not clearly beat 7B. — [arXiv:2402.16671](https://arxiv.org/abs/2402.16671)
- [EST] TableLlama 7B matches task-specific SOTA in-domain (7 of 8 tasks) and gains 5–44 points over its base model out of domain. — [arXiv:2311.09206](https://arxiv.org/abs/2311.09206)
- [EST] Zhao et al.: a significant gap between GPT-4 and open models (Tulu, LLaMA-2) on table-to-text in information-seeking scenarios (2023-era open models). — [arXiv:2305.14987](https://arxiv.org/abs/2305.14987)
- [DOC] Sub-3B parsers rival frontier general models on table structure (OmniDocBench v1.6: PaddleOCR-VL 0.9B at 90.65 TEDS vs GPT-5.2 at 82.95 and Qwen3-VL-235B at 83.07). — [OmniDocBench](https://github.com/opendatalab/OmniDocBench)
- [DOC] Granite-Docling's card disclaims general image understanding, and Marker's optional `--use_llm` hands complex tables to a general LLM. Specialist parsers present themselves as front ends, not reasoners. — [granite-docling](https://huggingface.co/ibm-granite/granite-docling-258M); [marker](https://github.com/datalab-to/marker)

### Inferences
- [INT] The BLEU numbers mainly show *style conformity to references*. ChatGPT's 20.7 on ToTTo and 3.8 on WikiTableText reflect zero-shot style mismatch more than unfaithfulness. They must not be read as "specialised models describe tables better than general LLMs". These are also different tasks and must not be compared with each other or with TEDS.
- [INT] The WikiTableText held-out drop (StructLM-7B-M 17.1, TableLlama 3.4, against SoTA 33.7) is the most relevant evidence in this note. Table-tuned generalists do *not* transfer well to an unseen description target format. YADA's schema-level description is unseen by all of them.
- [INT] Dataset and task mismatches for YADA:
  - Training tables are mostly Wikipedia or web tables (ToTTo, WikiTQ, FeTaQA), plus some financial and hierarchical ones (HiTab, FinQA). YADA's tables come from PDFs, with multi-level headers, units, footnotes and captions.
  - Training targets are answers or findings, not scope descriptions.
  - The evaluations are 2023–2024 comparisons against ChatGPT or Llama-2-era baselines, not against current 30B-class general models.
- [HYP] A viable small-model architecture for YADA: a specialist parser (Docling/TableFormer or Granite-Docling, PaddleOCR-VL or MinerU2.5) producing HTML/OTSL plus caption and context, followed by a *general* instruction-tuned 7–14B LLM with a constrained schema-description prompt. Fine-tuning a 1–8B model on a few hundred YADA-specific gold descriptions (possibly distilled from a 30B+ model) could close the gap, but no published evidence tests this for scope descriptions.
- [HYP] Specialist table LLMs (TableLlama, StructLM) are unlikely to beat a current general 7–14B instruct model on free-form description, because their tuning narrows prompt formats (StructLM's own stated limitation). This needs testing.
- [OPEN] How a 1–8B model's description faithfulness compares with a 30B+ model on *document* tables when both get the same parsed structure. No source measured this.

### Gaps
- No study compares small and large models on schema-level table description faithfulness. All available evidence is indirect (BLEU on content-level table-to-text).
- No GPT-4 numbers for TableLlama or StructLM were verified (StructLM does not evaluate GPT-4).
- No Apple Silicon latency or memory measurements were found for any table-specialised LLM. Memory estimates would be parameter arithmetic only, and are not given here.
