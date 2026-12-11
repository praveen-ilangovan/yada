# Prior work circles table description without testing it

**Bottom line.** No published study, benchmark, metric or vendor pipeline in the research notes generates and evaluates what YADA wants: a faithful description of *what knowledge a table makes available*, as opposed to its findings or the answer to a question. The evidence is adjacent. Table-to-text benchmarks reward findings and highlighted-cell sentences ([ToTTo](https://arxiv.org/abs/2004.14373); [QTSumm](https://arxiv.org/abs/2305.14303)). Format studies measure question answering (QA), fact verification and structural probes, not description ([Sui et al.](https://arxiv.org/abs/2305.13062); [LTEM](https://arxiv.org/html/2610.29188)). The closest work is dataset-description generation for search, and it comes from the data-management community. Its best example, **AutoDDG, grounds an LLM in a deterministic profile computed over all rows; humans rated the profile-grounded descriptions as more faithful (about 9.0 out of 10) than descriptions written by an LLM alone (7.59)** ([AutoDDG](https://arxiv.org/abs/2502.01050)). Four transferable lessons are well supported:

- A format that cannot express spans (Markdown, CSV) cannot carry header hierarchy.
- Format effects depend on the model, so YADA must test on its own models.
- Explicit, pre-resolved structure helps more than lossless-but-implicit structure, at least for QA.
- Putting the whole table in the prompt fails at scale, where schema-plus-statistics profiles do better, again for QA.

Industry has no consensus on *what to embed*. It does agree on keeping the structured table, header roles and caption as separate metadata, and on repeating headers in every chunk. LLM table "summaries" are opt-in add-ons. Their prompts ask for concise summaries, not faithful descriptions, and none comes with a published ablation. The one controlled retrieval comparison found that naive summaries lost to embedding the table itself ([TARGET](https://arxiv.org/abs/2505.11545)). The plan's design (separate components, a constant context block, a rubric-based judge with human calibration) is therefore consistent with the evidence. Most of its contrasts test questions that genuinely require YADA's own experiment. The changes the literature supports are modest:

- add a deterministic triplet linearisation as a further baseline;
- record image resolution and the model build;
- make the judge's claim decomposition and error categories explicit;
- reshape Run 3 around profiles rather than row sampling.

**How to read the evidence labels.** The notes' labels are kept throughout:

| Label | Meaning |
|---|---|
| **[EMPIRICAL]** | Empirically established within the cited study's setting |
| **[DOCUMENTED PRACTICE]** | Documented on a model card or in official documentation, source code or a paper's method, but not measured against alternatives |
| **[AUTHORS' HYPOTHESIS]** | Stated by the source's authors, not tested |
| **[OUR INTERPRETATION]** | The research team's reading or this report's |
| **[OPEN QUESTION]** | Not answered by any source in the notes |
| **[UNVERIFIED]** | Search-snippet only, prior knowledge not re-fetched, or detail not confirmed in the session |

Benchmark scores are never compared across different tasks, datasets or metrics.

---

## A. Research landscape: three communities that rarely cite each other

YADA's target sits between three bodies of work that the notes found largely disconnected **[OUR INTERPRETATION]** ([RQ2 synthesis of AutoDDG, SemTab and table-to-text](https://arxiv.org/abs/2502.01050)).

**Natural-language generation (NLG): table-to-text verbalises content, not coverage.** The benchmarks are WikiBio, ROTOWIRE, WebNLG, ToTTo, LogicNLG, Logic2Text, FeTaQA, QTSumm, SciGen and numericNLG. Each targets propositions entailed by cell values: a biography sentence, a game recap, one sentence about highlighted cells, a logical inference, a query-focused answer, or an analysis of scientific results **[DOCUMENTED PRACTICE]** ([ToTTo](https://arxiv.org/abs/2004.14373); [QTSumm](https://arxiv.org/abs/2305.14303); [SciGen](https://arxiv.org/abs/2104.08296); [LogicNLG, UNVERIFIED this session](https://arxiv.org/abs/2004.10404)). Zhao et al. frame LLM table-to-text as two scenarios: "data insight generation" and "query-based generation". Neither describes coverage **[EMPIRICAL]** ([Zhao et al. 2023](https://arxiv.org/abs/2305.14987)). Scholarly table captioning is the nearest NLG artefact to "what the table contains", but captions are brief, written in the authors' style, and often depend on body text **[DOCUMENTED PRACTICE / AUTHORS' HYPOTHESIS]** ([Xu, Shinden, Kato 2021](https://arxiv.org/abs/2108.08111)). The notes found no NLG dataset of schema-, coverage- or convention-level table descriptions **[OPEN QUESTION]**.

**Data management: dataset and column description is the closest relative.** Two works stand out.

- **AutoDDG** builds a content profile (counts, types, distributions, ranges) over all rows. An LLM then fills a semantic profile for each column: temporal and spatial flags with resolution, entity type, domain type, usage context and topic. From these the system generates a readable User-Focused Description and a keyword-dense Search-Focused Description, and evaluates them by retrieval gain, LLM-judge completeness and human faithfulness **[DOCUMENTED PRACTICE / EMPIRICAL]** ([AutoDDG](https://arxiv.org/abs/2502.01050)).
- **Synthetic column descriptions for text-to-SQL** (ColSQL). LLM-written descriptions consistently helped larger models. Descriptions that annotators judged superfluous still beat curated gold descriptions **[EMPIRICAL]**; the authors' explanation, that models benefit from more detailed metadata than humans expect, is **[AUTHORS' HYPOTHESIS]** ([Wretblad et al.](https://arxiv.org/abs/2408.04691)).

Pneuma (table discovery) uses LLM-written column descriptions, including expansions of abbreviations, and notes that key context often sits in external documentation **[DOCUMENTED PRACTICE, partly UNVERIFIED]** ([Pneuma](https://arxiv.org/abs/2504.09207)).

**Semantic web: column typing gives a checkable vocabulary.** The SemTab challenge defines three tasks: cell-entity annotation (CEA), column-type annotation (CTA) and column-pair property annotation (CPA) **[DOCUMENTED PRACTICE]** ([SemTab 2024](https://ceur-ws.org/Vol-3889/paper3.pdf)). ChatGPT gave "competitive" zero- and few-shot CTA results **[EMPIRICAL]** ([Korini & Bizer](https://arxiv.org/abs/2306.00745)). The notes read CTA/CPA as a closed-vocabulary, checkable version of "entities, attributes and relationships between dimensions" that a description could be scored against **[OUR INTERPRETATION]**.

**Around these three sit three further strands:**

- **Table-representation studies** (format, image versus text, structure probes) measure QA and structure, not description ([Sui et al.](https://arxiv.org/abs/2305.13062); [Deng et al.](https://arxiv.org/abs/2402.12424); [TABVERSE](https://arxiv.org/abs/2606.09578)).
- **Large-table methods** (TableRAG, SpreadsheetLLM, Chain-of-Table) are query-conditioned and evaluated on QA or detection ([TableRAG](https://arxiv.org/html/2410.04739v3); [SpreadsheetLLM](https://arxiv.org/html/2407.09025v2)).
- **Document parsers** (OmniDocBench, TATR, Docling) measure structure fidelity, not meaning ([OmniDocBench](https://github.com/opendatalab/OmniDocBench)).

The net effect is that every component of YADA's question has evidence nearby, but **the composite task has none** **[OPEN QUESTION]**.

---

## B. Evidence matrix

Scores are reproduced only as the notes report them. "Applicability" is **[OUR INTERPRETATION]** unless stated otherwise.

| Source | Date | Identifier | Objective | Method | Models / data | Evaluation | Key findings | Limitations | Applicability to YADA |
|---|---|---|---|---|---|---|---|---|---|
| Sui et al. (Microsoft), *Table Meets LLM* | 2023 (WSDM 2024) | arXiv:2305.13062 | Probe LLM structural understanding; format and prompt effects | 7 structural probe tasks; NL+Sep, Markdown, JSON, XML, HTML; self-augmented prompting | GPT-3.5 (davinci-003); GPT-4 on 300 samples; 1,500 Wikipedia tables per task | Accuracy; BLEU-4 on ToTTo | HTML best on probes (+6.76% vs NL+Sep). On ToTTo BLEU-4: NL+Sep 12.70, HTML 12.30, Markdown 8.57. Removing the 1-shot example cost about 30% on average. Context after the table cost 6.81%. Self-augmentation +5.68% on ToTTo. Size metadata about 0.4% **[EMPIRICAL]** | One 2023 completion model; internal inconsistencies between the text and the tables | Only format comparison on a generation task. Supports context-before-table and cheap metadata |
| Singha et al. (Microsoft) | 2023-10-16 | arXiv:2310.10358 | Format and noise effects on structure tasks | 8 formats; noise operators | davinci-003; flat Kaggle tables | pass@1, F1 | DFLoader 79.79 and JSON 77.93 best; Markdown 67.32 worst. Transposition on JSON cost −65 to −76 **[EMPIRICAL]** | Flat tables only; one model | Contradicts Sui on HTML. Shows that orientation and header names matter |
| Deng et al., *Tables as Texts or Images* | 2024 (Findings ACL) | arXiv:2402.12424 | Text vs image table reasoning | 5 text and 3 image representations | GPT-3.5/4, Gemini Pro, Llama-2; 100 examples per dataset (WikiTQ, FinQA, TabFact, E2E, ToTTo, LogicNLG) | Task accuracy and generation metrics | GPT models largely format-insensitive. Hybrid input helped GPT-4 on WikiTQ and FinQA, hurt on TabFact. Chain-of-thought (CoT) effects can exceed format effects **[EMPIRICAL]** | n=100 | Format effects are model-specific; prompting matters |
| Zheng et al., Table-LLaVA / MMTab | 2024-06 (ACL) | arXiv:2406.08100 | Multimodal table understanding | Image-trained MLLM; table-recognition pretraining | Table-LLaVA 7B; 23 benchmarks | Task metrics | Structure-recovery pretraining raised the held-out average from 21.73 to 24.46. HiTab image 10.09, partly attributed to 336×336 resizing **[EMPIRICAL]** | Not a controlled format comparison | Resolution loss matters for images |
| Liu, Wang, Chen, *Rethinking Tabular Data Understanding* | 2023-12-27 | arXiv:2312.16702 | Robustness to shuffling and transposition | Perturbation; normalisation | GPT-3.5; WikiTQ | Accuracy | Transposition damages most (Python agent 55.91% → 12.45%). Normalisation restores 57.71–58.66% **[EMPIRICAL]** | One model | Deterministic orientation and header detection before generation |
| Fang et al. (survey) | v4 2024-06-21 | arXiv:2402.17944 | Survey of tabular LLM work | Catalogue | — | — | Lists serialisations. Reports that header-hierarchy information *hurt* (Sui et al. 2023c) and that LLM-generated serialisations were unfaithful (TabLLM) **[secondary, UNVERIFIED at origin]** | Secondary | Warns against unchecked LLM-written intermediate structure |
| Kim, Yim, Song, TableVQA-Bench | 2024-04-30 | arXiv:2404.19205 | Table VQA across domains | Benchmark | MLLMs vs LLMs | Accuracy | Visual input is harder than text; the number of vision queries matters **[EMPIRICAL]** | Technical report | Text is the primary channel for local VLMs |
| Wu et al., RealHiTBench | v2 2025-12-14 | arXiv:2506.13405 | Realistic hierarchical tables | LaTeX, image, image+text; TreeThinker | 25 models | EM and other task metrics | Scores mainly below 70. GPT-4o text about 15 points above image. Removing header-tree generation cost 8.02 points. GPT-4o text accuracy 56.45 → 30.77 from <10K to >20K tokens **[EMPIRICAL]** | LLM-generated tree; a text/table discrepancy | Explicit header structure helps; long inputs degrade |
| Ahsan et al., TABVERSE | 2026-06-08 | arXiv:2606.09578 | Cross-format understanding in LLMs and VLMs | Image vs text formats | Gemma-3-27B, Gemini-3-Flash, GPT-5.2, SmolVLM2 | QA EM; structural probes | Gemma-3-27B image 46.14 vs HTML text 53.43. HTML "often the most robust text format" **[EMPIRICAL, preprint]** | Not peer reviewed; no hybrid | Open VLMs prefer text |
| Kim, Kang, Jung, LTEM | v2 2026-10-24 | arXiv:2610.29188 | New table format | Synthetic STB plus HiTab | GPT-5, Gemini 2.5 Pro, Llama-4, Qwen3-235B, DeepSeek-R1 | nEM, ANLS, tokens | STB nEM: HTML 0.812, Markdown 0.810, CSV 0.808. HiTab nEM: HTML 0.295. Tokens: HTML 392 vs CSV 149 **[EMPIRICAL, self-reported]** | Authors propose a competing format | Flat-table format parity on frontier models; hierarchy remains hard |
| Parikh et al. (Google), ToTTo | 2020 (EMNLP) | arXiv:2004.14373 | Controlled one-sentence table-to-text | Highlighted cells plus page and section titles | BERT-to-BERT; Wikipedia | BLEU, PARENT, human | Metadata: subtable BLEU 36.9 → 43.9, PARENT 42.6 → 52.6. Full table 26.8 vs subtable 43.9 BLEU (with metadata) **[EMPIRICAL]** | Wikipedia; one sentence; surface metrics | Titles and headings help; region focus helps |
| Zhao et al., QTSumm | 2023 (EMNLP) | arXiv:2305.14303 | Query-focused table summarisation | Dataset; TAPAS-Acc | 7,111 pairs over 2,934 tables (EMNLP version) | Human comprehensiveness and faithfulness; TAPAS-Acc | Pair counts differ across versions **[DOCUMENTED PRACTICE]** | Query-focused findings | Wrong target; faithfulness metric idea |
| Zhao et al., table-to-text in information-seeking | 2023 (EMNLP Industry) | arXiv:2305.14987 | LLMs as generator and evaluator | Insight and query scenarios | GPT-4, Tulu, LLaMA-2 | Human and automatic | GPT-4 effective as generator and evaluator; significant gap to open models **[EMPIRICAL]** | 2023-era open models | Supports an LLM judge from a stronger family |
| Zhang et al. (NYU), AutoDDG | 2025–26 (venue labels differ) | arXiv:2502.01050 | Dataset descriptions for findability | Data profile plus LLM semantic profile → UFD and SFD | GPT-4o-mini, Llama-3.1-8B; ECIR-DDG, NTCIR-DDG | NDCG; METEOR, ROUGE, BERTScore; LLM judge; human 1–10 | BM25 NDCG@20 0.694 → 0.887 (ECIR). Human faithfulness: SFD-GPT 9.09, LLM-only 7.59. Errors came from misidentified temporal coverage and units **[EMPIRICAL]** | Standalone CSVs; no captions or footnotes; small query sets | Closest prior work; profile grounding |
| Wretblad et al., ColSQL | 2024 | arXiv:2408.04691 | Column descriptions for text-to-SQL | LLM descriptions vs gold | GPT-4o, Qwen2 72B, Mixtral; BIRD | Text-to-SQL accuracy; human; LLM judge | Verbose Qwen2 descriptions beat gold. Ambiguous columns hardest. Judge aligned poorly with humans **[EMPIRICAL; last point UNVERIFIED snippet]** | SQL databases | Enrichment can help machines; judges need calibration |
| Balaka et al., Pneuma | 2025 (SIGMOD) | arXiv:2504.09207 | Table discovery | LLM table representation; hybrid retrieval | Six datasets | Retrieval | Beats full-text and RAG baselines **[EMPIRICAL, abstract]** | Details unread | Descriptions plus content for discovery |
| Korini & Bizer, CTA with ChatGPT | 2023 (TaDA) | arXiv:2306.00745 | Column-type annotation | Zero- and few-shot; two-step domain-then-type | ChatGPT; SOTAB | F1 | Competitive with minimal demonstrations **[EMPIRICAL]** | Closed label sets | Checkable attribute layer |
| Ji et al., TARGET | 2025-05-14 | arXiv:2505.11545 | Table retrieval benchmark | LLM summaries (10 rows) vs table embeddings | GPT-4o-mini; OTTQA, FeTaQA, TabFact, Spider, BIRD | R@10, CR@10 | Summaries below header+rows everywhere (e.g. FeTaQA 0.436 vs 0.741). Text claims "significantly improve" **[EMPIRICAL; internal contradiction]** | Weak summariser; one generator | Descriptions should complement, not replace, content |
| Ramu et al., TabEval | 2024 (EMNLP) | arXiv:2406.14829 | Evaluate table generation | Unroll tables into atomic statements; entailment precision and recall | 1,250 Wikipedia tables | Correlation with humans | Significantly higher human correlation than existing metrics **[EMPIRICAL]** | Text-to-table direction | Template for coverage and faithfulness scoring |
| Kasner & Dušek | 2024 (ACL) | arXiv:2401.10186 | Open LLM data-to-text behaviour | Fresh Quintd-1 data; span errors | 7B open models; GPT-4 annotator | Human and GPT-4 error spans | 80% of outputs had a semantic error (humans); 91% (GPT-4) **[EMPIRICAL]** | 7B, zero-shot | Error-span protocol; high base error rate |
| LFTQA-Eval | 2024 (EMNLP) | ACL 2024.emnlp-main.815 | Metrics for long-form table QA | 2,988 human annotations | QTSumm, FeTaQA outputs | Correlation | All automatic metrics correlate poorly with humans **[EMPIRICAL, UNVERIFIED snippet]** | QA outputs | Avoid overlap metrics |
| Borisova et al. | 2025-06-30 | arXiv:2507.00152 | Table understanding with MLLMs | Image, Dict, HTML, XML, LaTeX | Gemini-2.0-Flash, Qwen2.5-VL 3/7B, others; numericNLG, SciGen, LogicNLG, Logic2Text | BERTScore, ROUGE-L | Image beat text by about 1–13%. Text formats within about 4%. Scientific tables much worse. No correlation between size and accuracy **[EMPIRICAL]** | Small 2024–25 models; findings-style targets | Tension with TABVERSE and RealHiTBench on images |
| Zhuang et al., StructLM | v7 2024-10 | arXiv:2402.16671 | Structured-knowledge LLM | 1.1M instructions | Mistral/CodeLlama 7–34B | BLEU and task metrics | Held-out WikiTableText BLEU 8.3–17.1 vs SoTA 33.7. 7B → 34B "marginal" **[EMPIRICAL]** | Academic formats | Table-tuned models transfer poorly to unseen targets |
| Zhang et al., TableLlama | 2023 (NAACL 2024) | arXiv:2311.09206 | Generalist table LLM | LongLoRA on TableInstruct | Llama 2 7B | Task metrics | Matches task SOTA on 7 of 8 in-domain tasks **[DOCUMENTED PRACTICE]** | QA and annotation targets | Not a description model |
| Dong et al. (Microsoft), SpreadsheetLLM | v2 2025-04-02 | arXiv:2407.09025 | Encode spreadsheets | Anchors, inverted index, format aggregation | GPT-4, Llama3, Mistral | Detection F1, QA | 24.79× fewer tokens; GPT-4 in-context F1 0.154 → 0.410 **[EMPIRICAL]** | Detection and QA only | Deterministic profile and compression components |
| Chen et al. (Google), TableRAG | 2024 (NeurIPS) | arXiv:2410.04739 | Million-token tables | Schema and cell retrieval | GPT-3.5, Gemini 1.0 Pro, Mistral Nemo; ArcadeQA, BirdQA | EM | ReadTable 1.5–9.1. ReadSchema 30.8–43.1. TableRAG 42.3–49.2. Synthetic 1,000×1,000: 83.1 → 68.4 **[EMPIRICAL]** | QA; query-conditioned | Schema plus statistics beats row sampling |
| Wang et al., Chain-of-Table | 2024-01 | arXiv:2401.04398 | Operation-based reasoning | Iterative table operations | PaLM 2; WikiTQ | Accuracy by size | >4k tokens: 44.87 vs Binder 6.41 **[EMPIRICAL]** | QA | Decomposition and group-by |
| Zhang et al., Sato | 2020 (VLDB) | arXiv:1911.06311 | Contextual column typing | Topic model plus structured prediction | — | F1 | Weighted F1 0.925 **[EMPIRICAL, abstract]** | Share of the gain due to context not separated | Context inside the table matters |
| OmniDocBench | README to 2026-12-07 | github.com/opendatalab/OmniDocBench | End-to-end document parsing | TEDS, edit distance | Parsers and VLMs | TEDS / TEDS-S | PaddleOCR-VL 0.9B 90.65 vs GPT-5.2 82.95 (v1.6_full table TEDS) **[DOCUMENTED PRACTICE; UNVERIFIED rows]** | Versions not comparable; possible saturation and contamination | Structure fidelity only |

---

## C. Representation comparison: preservation and comprehension are different properties

The research separates two properties that YADA's inputs I1–I9 mix:

- **information preservation**: can the format express spans, multi-level headers, notes and row roles at all?
- **comprehension**: does the model actually use them?

On preservation the evidence is clear. Markdown and CSV cannot express merged cells or multi-level headers **[DOCUMENTED PRACTICE]** ([LTEM](https://arxiv.org/pdf/2610.29188)). Docling's own documentation says Markdown export "flattens spans" and recommends HTML or dict export when merged headers matter **[DOCUMENTED PRACTICE]** ([Docling serialization](https://docling-project.github.io/docling/concepts/serialization/)). Azure Document Intelligence switched its Markdown output to HTML tables "to enable rendering of items like merged cells and multirow headers" **[DOCUMENTED PRACTICE]** ([Azure layout](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/layout)).

On comprehension the picture is conditional. On flat synthetic tables, 2025–26 frontier models score 0.808–0.812 nEM across HTML, Markdown, MultiMarkdown and CSV **[EMPIRICAL, self-reported]** ([LTEM](https://arxiv.org/html/2610.29188)). On hierarchical HiTab, lossless formats still score only about 0.29 nEM **[EMPIRICAL]** ([LTEM](https://arxiv.org/html/2610.29188)): preserving structure does not by itself produce understanding.

| Representation | Preserves spans and hierarchy? | Evidence it aids understanding | Token cost (as reported) | Evidence on description? |
|---|---|---|---|---|
| Flattened or raw text (NL+Sep, PDF text) | No | Comparable to HTML on ToTTo BLEU-4 (12.70 vs 12.30) with GPT-3.5 **[EMPIRICAL]** ([Sui](https://arxiv.org/abs/2305.13062)) | Lowest | Only ToTTo BLEU |
| Markdown | No (flattens spans) | Worst on flat structure tasks (Singha); roughly at parity on frontier models (LTEM); lowest HiTab generation ANLS 0.549 **[EMPIRICAL]** ([Singha](https://arxiv.org/abs/2310.10358); [LTEM](https://arxiv.org/html/2610.29188)) | About 217 tokens vs CSV 149 (STB) | None |
| HTML with rowspan/colspan | Yes | Best on GPT-3.5 probes (Sui); "often most robust" (TABVERSE); best HiTab generation ANLS 0.913 **[EMPIRICAL]** | About 392 tokens (about 1.8× CSV) | None |
| LaTeX | Yes | Chosen after a GPT-4 pilot for RealHiTBench; 3.04% error rate vs HTML 0.41% **[EMPIRICAL]** ([LTEM](https://arxiv.org/html/2610.29188)) | About 227 | None |
| JSON / DFLoader | Depends on schema | Best on flat Kaggle structure tasks with davinci-003 **[EMPIRICAL]** ([Singha](https://arxiv.org/abs/2310.10358)) | Not reported comparably | None |
| XML | Yes | Comparable to HTML on Sui probes **[EMPIRICAL]**; no evidence for raw OOXML (DOCX) | High | None |
| Explicit cell–header relations (header paths, triplets, tree) | Yes, and resolved | Header tree +8.02 points (RealHiTBench, LLM-built). Normalisation restores robustness (Liu). DeepTable and ASTRA seen only in snippets **[EMPIRICAL / UNVERIFIED]** | Docling triplets deterministic; YADA's cell JSON is the largest input | None |
| Image | Visually yes; resolution-dependent | Open VLMs: text > image (TABVERSE, RealHiTBench, TableVQA-Bench). Small MLLMs: image > text on table-to-text by about 1–13% (Borisova) **[EMPIRICAL; tension]** | About 1.1K per page (YADA's estimate) | Borisova (findings-style targets) |
| Hybrid image + text | Yes | GPT-4: helped WikiTQ and FinQA, hurt TabFact (n=100). Llama3.2-90B fact-checking: image+text 55.60 vs text 52.10 **[EMPIRICAL]** ([Deng](https://arxiv.org/abs/2402.12424); [RealHiTBench](https://arxiv.org/abs/2506.13405)) | Sum of both | None |
| Deterministic structural metadata | Adds what the body lacks | Size about 0.4% (Sui). Header tree helps (RealHiTBench). Header hierarchy hurt (Sui 2023c, via survey) **[EMPIRICAL / secondary; contradiction]** | Small | None (deterministic metadata untested for any task) **[OPEN QUESTION]** |

**Contradictions to keep explicit.**

1. HTML was best in Sui et al., while DFLoader/JSON were best and Markdown worst in Singha et al. Both used GPT-3-era models, but on different table types (Wikipedia tables with merges versus flat Kaggle tables) and different tasks ([Sui](https://arxiv.org/abs/2305.13062); [Singha](https://arxiv.org/abs/2310.10358)).
2. Images beat text for small MLLMs on table-to-text ([Borisova](https://arxiv.org/html/2507.00152v1)), but text beat images for open VLMs on QA and structure tasks ([TABVERSE](https://arxiv.org/html/2606.09578); [RealHiTBench](https://arxiv.org/html/2506.13405); [TableVQA-Bench](https://arxiv.org/abs/2404.19205)). These are different tasks and metrics, so the scores cannot be compared. The directions conflict.
3. An LLM-built header tree helped ([RealHiTBench](https://arxiv.org/html/2506.13405)), while appended header-hierarchy information was reported to hurt ([survey, secondary](https://arxiv.org/html/2402.17944)). The notes' reconciliation is untested: structure helps when aligned to the task and hurts when appended as verbose context **[OUR INTERPRETATION]**.

**Our reading** **[OUR INTERPRETATION]**: for description, a lossy format caps what can be said about hierarchy. Pre-resolved header paths are the theoretically strongest input for hierarchical tables, but no study measures them against HTML for any generative task. Token growth is not a concern for small tables on 64 GB, but long inputs degrade accuracy: GPT-4o text accuracy fell from 56.45 to 30.77 beyond 20K tokens ([RealHiTBench](https://arxiv.org/html/2506.13405)). That bears directly on YADA's 43,826-token (I4) and 62,797-token (I5) inputs for T09.

---

## D. Model landscape and a justified shortlist

**No model card, benchmark or paper in the notes reports a table-description metric for any 2026 model** **[OPEN QUESTION]**. What exists measures three other capabilities:

- extraction and structure (OmniDocBench TEDS, CC-OCR);
- QA (DocVQA, ChartQA, CharXiv);
- findings-style table-to-text (Borisova; StructLM's BLEU).

A high TEDS score is necessary for faithful description from images but not sufficient. QA scores show cell location, not complete non-interpretive description **[OUR INTERPRETATION]** ([RQ3a](https://raw.githubusercontent.com/opendatalab/OmniDocBench/main/README.md)).

The capabilities separate cleanly by model class:

- **Specialised parsers solve extraction and structure recognition cheaply.** PaddleOCR-VL (0.9B), MinerU2.5 (1.2B), dots.ocr (3B), Granite-Docling (about 0.3B) and TATR (about 110 MB) produce HTML, OTSL or Markdown. On OmniDocBench v1.6_full, PaddleOCR-VL scores table TEDS 90.65 against GPT-5.2's 82.95 **[DOCUMENTED PRACTICE; rows flagged for manual check]** ([OmniDocBench](https://github.com/opendatalab/OmniDocBench)). None of these parsers generates descriptions. Granite-Docling's card disclaims general image understanding, and Marker hands complex tables to a general LLM **[DOCUMENTED PRACTICE]** ([Granite-Docling](https://huggingface.co/ibm-granite/granite-docling-258M); [Marker](https://github.com/datalab-to/marker)).
- **Encoders (TUTA, and by design TAPAS, TaBERT, TURL, TABBIE) cannot generate text** **[DOCUMENTED PRACTICE for TUTA; others UNVERIFIED]** ([TUTA](https://arxiv.org/abs/2010.12537)).
- **Table-tuned decoders (TableLlama, StructLM, TableLLM, TableGPT2, Table-LLaVA) generate text, but were trained on QA, verification, SQL and highlighted-cell targets.** StructLM's held-out WikiTableText BLEU (8.3–17.1 against a SoTA of 33.7, with TableLlama at 3.4) shows poor transfer to an unseen description format, and scaling from 7B to 34B brought "marginal benefits" **[EMPIRICAL]** ([StructLM](https://arxiv.org/html/2402.16671v7)). The notes caution that BLEU here mostly measures conformity to a reference style **[OUR INTERPRETATION]**.

**Justified shortlist (local first).** Vendor benchmarks are quoted only within a single vendor's table and metric.

| Rank | Model | Role | Why | Caveats |
|---|---|---|---|---|
| 1 | **qwen3.6:35b-a3b** (Qwen3.6-35B-A3B) | Primary describer, all inputs | Vision-language MoE with 35B total and 3B active parameters; 262,144-token context; Apache-2.0; 23 GB build **[DOCUMENTED PRACTICE]**. In its own vendor table, it reports the highest OmniDocBench1.5 (89.9), CC-OCR (81.9) and HallusionBench (69.8) among the models compared, including Gemma4-31B **[DOCUMENTED PRACTICE, vendor-run]** ([HF card](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)) | Card gives no vision-encoder resolution limits. Installed tag-to-build mapping **[UNVERIFIED]** ([Ollama](https://ollama.com/library/qwen3.6)). All benchmarks are transcription or QA, not description |
| 2 | **gemma4:31b** | Second local describer for Run 4; image-capable cross-family check | Dense 30.7B; 256K context; about 550M-parameter vision encoder with a visual-token budget of 70–1120, higher budgets recommended for document parsing; OmniDocBench 1.5 edit distance 0.131 (Google's metric) **[DOCUMENTED PRACTICE]** ([Ollama gemma4](https://ollama.com/library/gemma4); [HF card](https://huggingface.co/google/gemma-4-31B-it)) | Licence unclear (`apache-2.0` metadata vs a `gemma_4_license` file) **[OPEN QUESTION]**. Google's 0.131 and Qwen's 80.1 for the same model use different metrics and must not be compared |
| 3 | **gpt-oss:20b** | Text-only arms (I1–I5, I9) and baselines | 21B total, 3.6B active, text only, runs in about 16 GB, Apache-2.0 **[DOCUMENTED PRACTICE]** ([HF card](https://huggingface.co/openai/gpt-oss-20b)) | Cannot read images (I6–I8). Context window not stated on the fetched card **[UNVERIFIED]**. Description ability is a hypothesis |
| 4 (exploratory) | **qwen3.8:27b** | Optional exploratory arm | 27B; text and image; 256K; thinking on by default **[DOCUMENTED PRACTICE]** ([Ollama qwen3.8](https://ollama.com/library/qwen3.8)) | Architecture, licence, release date and benchmarks **[UNVERIFIED]**. Not a primary candidate until documented |
| Reference | Hosted OpenAI model | Upper bound and/or judge | Hosted models' table structure scores sit close to the best open general VLMs: GPT-5.2 table TEDS 82.95, Gemini 3 Pro 89.15 **[DOCUMENTED PRACTICE]** ([OmniDocBench README](https://raw.githubusercontent.com/opendatalab/OmniDocBench/main/README.md)). A stronger-family evaluator aligned better with humans in 2023 **[EMPIRICAL]** ([Zhao et al.](https://arxiv.org/abs/2305.14987)) | No evidence in the notes on gpt-6.2-sol specifically; pricing not fetched |
| Front end (not a describer) | Docling/TableFormer, Granite-Docling, PaddleOCR-VL, dots.ocr, TATR | Recover structure from PDFs (a production question) | Sub-3B parsers rival frontier models on TEDS; permissive licences for Granite-Docling (Apache-2.0), dots.ocr (MIT) and TATR (MIT, archived repo) **[DOCUMENTED PRACTICE]** ([OmniDocBench](https://github.com/opendatalab/OmniDocBench); [TATR](https://github.com/microsoft/table-transformer); [dots.ocr](https://huggingface.co/rednote-hilab/dots.ocr)) | MinerU licence in flux **[UNVERIFIED]**; Marker weights restricted for commercial use; no Apple Silicon latency figures |

**Less suitable, and why.**

- **Table-tuned LLMs** (TableLlama, StructLM, TableGPT2, Table-LLaVA) are tuned toward answers and findings. They transfer poorly to unseen description formats, and their weight licences are unverified ([StructLM](https://arxiv.org/html/2402.16671v7); [TableLlama](https://arxiv.org/abs/2311.09206)).
- **Encoders** cannot generate.
- **Llama 4 Scout** has 109B total parameters. By arithmetic, not measurement, a 4-bit build would need roughly 55–60 GB, which is marginal on 64 GB **[AUTHORS' HYPOTHESIS → our arithmetic]**. Its licence also has conditions ([HF](https://huggingface.co/meta-llama/Llama-4-Scout-17B-16E-Instruct)).
- **Mistral Small 3.2, Qwen3-VL, InternVL3.5 and Ovis2.6-30B-A3B** are not installed. Their document benchmarks are partly unverified (shown only as images, or the card was not checked), so they offer no documented advantage over the installed set ([Mistral](https://huggingface.co/mistralai/Mistral-Small-3.2-24B-Instruct-2506); [Qwen3-VL](https://arxiv.org/abs/2511.21631); [InternVL3.5](https://internvl.github.io/blog/2025-08-26-InternVL-3.5)). Ovis2.6-30B-A3B tops the general-VLM table TEDS group (89.44) and could be a later local candidate **[UNVERIFIED card, licence and Ollama availability]**.

**Could smaller specialised models replace large general ones?** For structure, the answer is **yes** **[DOCUMENTED PRACTICE]** ([OmniDocBench](https://github.com/opendatalab/OmniDocBench)). For description, the answer is **untested, and the indirect evidence is negative for table-tuned models** **[EMPIRICAL indirect]** ([StructLM](https://arxiv.org/html/2402.16671v7)). There is a tension: Borisova et al. found "no correlation between model size and accuracy" among 2024–25 small models on findings-style table-to-text ([Borisova](https://arxiv.org/html/2507.00152v1)), while Zhao et al. found a significant GPT-4-to-open-model faithfulness gap in 2023 ([Zhao et al.](https://arxiv.org/abs/2305.14987)). A plausible small route is a specialist parser followed by a general 7–14B instruction model. Distilling a small model on YADA gold descriptions is also possible. Both are **[AUTHORS' HYPOTHESIS / OUR INTERPRETATION]** with no published test.

---

## E. Industry practice: agreement on keeping structure, none on what to embed

Every major extractor keeps a structured cell model with header roles:

- **Docling**: `column_header`, `row_header` and `row_section` flags on each cell ([docling-core](https://github.com/docling-project/docling-core/blob/3993800191ef10e2d863574fe8217d821bcab2f4/docling_core/types/doc/items/table/table_data.py)).
- **Azure**: cell kinds `columnHeader`, `rowHeader`, `stubHead` and `description` ([Azure](https://learn.microsoft.com/en-us/python/api/azure-ai-documentintelligence/azure.ai.documentintelligence.models.documenttablecellkind)).
- **Textract**: `COLUMN_HEADER`, `TABLE_TITLE`, `TABLE_FOOTER`, `TABLE_SECTION_TITLE`, and `TABLE_SUMMARY` (which marks totals, not an LLM summary) ([Textract](https://docs.aws.amazon.com/textract/latest/dg/how-it-works-tables.html)).
- **Unstructured**: `text_as_html` ([Unstructured](https://docs.unstructured.io/open-source/core-functionality/chunking)).

Headers are repeated or attached in each chunk:

- Docling's `repeat_table_header=True` ([hybrid_chunker](https://github.com/docling-project/docling-core/blob/3993800191ef10e2d863574fe8217d821bcab2f4/docling_core/transforms/chunker/hybrid_chunker.py));
- RAGFlow's span-safe, header- and caption-replicated row splitting ([table_split.go](https://github.com/infiniflow/ragflow/blob/a319f41ec0d3927278466111e7844fac78810f6f/internal/ingestion/component/chunker/table_split.go));
- Google's chunks that include "ancestral headings and table headers" ([Layout Parser](https://docs.cloud.google.com/document-ai/docs/layout-parse-chunk)).

All of this is **[DOCUMENTED PRACTICE]**.

| System | Embedding text for tables | LLM description? | Describer input | Structure kept separately? | Evidence |
|---|---|---|---|---|---|
| Docling | Deterministic triplets: caption, then `row_header, col_header = value`, then footnotes | No table describer (a picture describer exists); `meta.description` and `meta.summary` slots reserved | — | Yes (`TableItem`, linked from chunk meta) | None published |
| Unstructured | Flattened text; optional enrichment *replaces* `text` with an LLM summary (GPT-4o in the example) | Yes (platform) | Not documented (image or HTML) | `text_as_html` retained in metadata | None published **[marketing risk]** |
| LlamaIndex element parsers | LLM summary embedded; summary plus Markdown table returned | Yes: "very concise summary", title, id, per-column name, type and summary, keep/drop | Raw table text plus neighbouring lines only if they start with "table"; no image; no size handling | Yes (recursive retrieval) | None |
| LangChain cookbook (deleted 2025-10-06) | GPT-4 "concise summary" embedded | Yes | `str(element)`: flattened text, not HTML | Yes (MultiVectorRetriever) | Blog: 30 questions; no ablation **[EMPIRICAL, weak]** |
| Azure Document Intelligence / AI Search | HTML tables inside Markdown; character-split chunks | Not documented | — | Yes (cell model) | None |
| Google Layout Parser | Context-aware chunks with headings and table headers; optional Gemini "table annotation" (Preview) | Yes (Preview) | Not documented | Yes (layout tree) | Claims **[marketing]** |
| AWS Textract / Bedrock KB | Default parser outputs text; FM parser with a customisable prompt | Possibly (FM parser); not verified | Not verified | Yes (blocks; tables in S3) | None |
| RAGFlow | One HTML row-chunk per row with header and caption | No (in the files read) | — | Yes | None |

Sources: [Docling serialization](https://docling-project.github.io/docling/concepts/serialization/), [Docling enrichments](https://docling-project.github.io/docling/usage/enrichments/), [Unstructured table descriptions](https://docs.unstructured.io/ui/enriching/table-descriptions), [LlamaIndex base_element.py](https://github.com/run-llama/llama_index/blob/main/llama-index-core/llama_index/core/node_parser/relational/base_element.py), [LangChain cookbook](https://github.com/langchain-ai/langchain/blob/a869f84c621534b55a63feb22e9d966ab0e5c4f3/cookbook/Semi_Structured_RAG.ipynb), [LangChain blog](https://www.langchain.com/blog/benchmarking-rag-on-tables), [Azure AI Search chunking](https://learn.microsoft.com/en-us/azure/search/search-how-to-semantic-chunking), [Google quickstart](https://docs.cloud.google.com/document-ai/docs/layout-parse-quickstart), [Bedrock parsing](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-advanced-parsing.html), [RAGFlow table.go](https://github.com/infiniflow/ragflow/blob/a319f41ec0d3927278466111e7844fac78810f6f/internal/ingestion/component/chunker/table.go).

**Is there a consensus? Partly.** There is consensus on two points: keep structure, header roles and caption as separate metadata, and keep headers attached to split tables. There is **no consensus** on embedding a raw rendering, a deterministic linearisation, or an LLM summary **[OUR INTERPRETATION from DOCUMENTED PRACTICE]**.

The one controlled comparison went against summaries. In TARGET, GPT-4o-mini summaries built from column names plus 10 rows retrieved worse than embeddings of header plus rows on all five datasets (e.g. TabFact R@10 0.469 vs 0.824), while beating header-only embeddings on three of five **[EMPIRICAL]**. The paper's own text claims summaries "significantly improve retrieval performance", which holds only against weaker baselines, and it names GPT-4o-mini in the methods but GPT-4o in the limitations **[contradiction]** ([TARGET](https://arxiv.org/html/2505.11545)). AutoDDG's profile-grounded descriptions substantially *improved* BM25 dataset search over original human descriptions ([AutoDDG](https://arxiv.org/abs/2502.01050)). Baselines, retrievers, corpora and describer inputs all differ, so the two results are not contradictory and must not be compared numerically **[OUR INTERPRETATION]**.

YADA's design departs from industry practice in three ways **[OUR INTERPRETATION]**:

- it supplies document context deliberately, whereas no vendor documents doing so;
- it asks for a *faithful description*, whereas every documented prompt asks for a "concise summary";
- it keeps the description separate from the table, like LlamaIndex and LangChain and unlike Unstructured's overwrite.

LlamaIndex's per-column `TableColumnOutput` is the nearest industry analogue to "what information each column holds" ([LlamaIndex](https://github.com/run-llama/llama_index/blob/main/llama-index-core/llama_index/core/node_parser/relational/base_element.py)).

---

## F. Research gaps: what nobody has tested versus what YADA has not yet tested

**Genuine research gaps** (no source in the notes addresses them; all **[OPEN QUESTION]**):

- **Task and metrics.**
  - No benchmark, dataset or metric exists for describing *available knowledge* as opposed to findings. No published metric targets "describes contents without asserting findings", so a "finding versus description" error category would be new ([RQ2](https://arxiv.org/abs/2406.14829)).
  - No rate of over-interpretation is reported for descriptive outputs, and there are no hallucination rates for non-findings table outputs ([Kasner & Dušek](https://arxiv.org/abs/2401.10186) report errors for findings-style outputs only).
- **Inputs and representation.**
  - No format comparison on open-ended description; no comparison of explicit header-path records against HTML for any generative task ([RQ1](https://arxiv.org/html/2610.29188)).
  - No test of *deterministically derived* structural metadata alongside content for any task.
  - No format comparison on PDF-extracted (rather than clean Wikipedia or synthetic) tables with quantised local models of 70B or less.
- **Context.**
  - No study isolates footnotes or table notes. No verified caption ablation for LLMs (CAPTR is **[UNVERIFIED]**) ([CAPTR PDF](https://aclanthology.org/2026.emnlp-main.826.pdf)).
- **Large tables.**
  - No large-table method is evaluated on description. No verified evidence on stratified sampling, bounded visual representations (crops or tiles), or multi-page table stitching ([TableRAG](https://arxiv.org/html/2410.04739v3)).
- **Retrieval.**
  - No study isolates description-only, table-only and both together on discovery-style queries over tables embedded in documents ([TARGET](https://arxiv.org/abs/2505.11545)).
- **Models and judges.**
  - No small-versus-large comparison on schema-level description faithfulness; no 2026 model evaluated on table description.
  - Whether TEDS or QA accuracy predicts description faithfulness is untested ([RQ3a](https://raw.githubusercontent.com/opendatalab/OmniDocBench/main/README.md)).
  - Whether LLM judges are reliable for this task is contested: poor alignment for column descriptions ([ColSQL](https://arxiv.org/abs/2408.04691), snippet) versus better-than-metrics in FreshTab ([FreshTab](https://arxiv.org/pdf/2510.13598)).

**Questions unanswered only within YADA** (answerable by YADA's own runs, and not research gaps): which of YADA's current extractions limits description most; how qwen3.6 responds to images at 110 dpi versus text; whether YADA's structure block helps qwen3.6; whether context from YADA's documents introduces findings; how T09-sized inputs behave on the M4 Max; and run-to-run variability of qwen3.6 at temperature 0.3. Several published effects are also model-specific ([Deng](https://arxiv.org/abs/2402.12424); [LTEM](https://arxiv.org/html/2610.29188)), so even settled findings must be re-checked on YADA's models **[OUR INTERPRETATION]**.

---

## G. Implications for the experiment (PLAN-phase1.md)

The plan's structure is **consistent with the literature on every major choice**:

- the three-component separation mirrors multi-vector practice (LlamaIndex, LangChain);
- the rubric mirrors decompose-and-check evaluation (TabEval, WebNLG coverage);
- cross-family judging with human calibration mirrors AutoDDG and responds to evidence of unreliable metrics;
- context before the table follows Sui et al.'s ordering result.

The recommendations below are mostly **retain**, with small modifications and two additions.

| Plan element | Recommendation | Justification (evidence label) |
|---|---|---|
| **The 4 tables (T02, T03, T05, T09)** | **Retain** | Together they cover header hierarchy, merges, units in three places, notes, a missing caption and one large multi-page table. These are the features where the literature shows format and comprehension diverge: hierarchy degrades accuracy ([RealHiTBench](https://arxiv.org/html/2506.13405); [LTEM](https://arxiv.org/html/2610.29188)), and units and temporal coverage are AutoDDG's residual error sources ([AutoDDG](https://arxiv.org/abs/2502.01050)) **[EMPIRICAL → OUR INTERPRETATION]**. T05's "columns are journeys" layout probes orientation, which Liu et al. found highly damaging when mishandled ([Liu](https://arxiv.org/abs/2312.16702)) |
| **I1 raw extracted text** | **Retain** | It is what YADA observes today. Orientation and header errors propagate ([Liu](https://arxiv.org/abs/2312.16702); [Singha](https://arxiv.org/abs/2310.10358)) **[EMPIRICAL]**. Its contrast with I9 is the plan's test of deterministic metadata, which is a genuine gap |
| **I2 Markdown** | **Retain** | Lossy for spans by construction ([Docling](https://docling-project.github.io/docling/concepts/serialization/)) but at parity on flat tables for frontier models ([LTEM](https://arxiv.org/html/2610.29188)). I2 vs I3 on T03 and T05 isolates the cost of the lost spans **[DOCUMENTED PRACTICE / EMPIRICAL]** |
| **I3 HTML (ground-truth control)** | **Retain** | Lossless; "often the most robust text format" ([TABVERSE](https://arxiv.org/html/2606.09578)); best HiTab generation ANLS ([LTEM](https://arxiv.org/html/2610.29188)); Azure moved to it ([Azure](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/layout)) **[EMPIRICAL / DOCUMENTED PRACTICE]** |
| **I4 cell JSON with header paths (control)** | **Retain**, and **note the token confound** | It is the only "explicit relation" arm, and its value against HTML is a genuine gap **[OPEN QUESTION]**. But T09's 43,826 tokens fall in the range where GPT-4o accuracy roughly halved beyond 20K ([RealHiTBench](https://arxiv.org/html/2506.13405)), so I3 vs I4 on T09 confounds explicitness with length. Read the T09 contrast separately from T02, T03 and T05 **[OUR INTERPRETATION]** |
| **I5 DOCX XML** | **Retain** in the primary run; **modify** the stability check (below) | It is observed today and the agent receives it, so its cost must be measured. There is no literature on raw OOXML. At 62,797 tokens for T09, the same long-input caution applies **[EMPIRICAL → OUR INTERPRETATION]** |
| **I6 page image (110 dpi)** | **Retain; modify: record image tokens per page and check legibility, considering a higher resolution if small text is unreadable** | Evidence on image vs text conflicts: open VLMs do better with text ([TABVERSE](https://arxiv.org/html/2606.09578); [TableVQA-Bench](https://arxiv.org/abs/2404.19205)), small MLLMs do better with images on table-to-text ([Borisova](https://arxiv.org/html/2507.00152v1)). Resolution loss hurt Table-LLaVA ([MMTab](https://arxiv.org/html/2406.08100)). Gemma 4's documentation recommends higher visual budgets for documents ([Ollama gemma4](https://ollama.com/library/gemma4)). Qwen3.6's card does not state its resolution limits ([HF](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)). Granite-Docling reports results at 150 dpi ([HF](https://huggingface.co/ibm-granite/granite-docling-258M)). That 110 dpi may be too low is **[OUR INTERPRETATION]** and untested |
| **I7 image + raw text** | **Retain** | Hybrid helped on some datasets and hurt on others ([Deng](https://arxiv.org/abs/2402.12424)); image+text slightly above text for Llama3.2-90B ([RealHiTBench](https://arxiv.org/html/2506.13405)) **[EMPIRICAL, mixed]**. Untested for description |
| **I8 image + structure** | **Retain** | Tests whether explicit structure rescues the image channel. No prior test **[OPEN QUESTION]** |
| **I9 raw text + structure** | **Retain** (the key metadata contrast) | Deterministic metadata alongside content is untested for any task **[OPEN QUESTION]**. Pre-resolved structure helped QA ([RealHiTBench](https://arxiv.org/html/2506.13405); [Liu](https://arxiv.org/abs/2312.16702)) |
| **HTML + structure arm** | **Defer** | The notes propose it as a contrast (does metadata help when structure is already lossless?). It is not needed for the smallest experiment **[OUR INTERPRETATION]** |
| **The structure block** | **Retain; modify: add header orientation (which axis holds headers) if cheaply derivable; keep it compact** | Size metadata helped slightly (about 0.4%) and merged-cell positions helped ([Sui](https://arxiv.org/html/2305.13062v5)); a header tree helped ([RealHiTBench](https://arxiv.org/html/2506.13405)); orientation errors are the largest robustness hazard ([Liu](https://arxiv.org/abs/2312.16702)) **[EMPIRICAL]**. Appended hierarchy reportedly hurt ([survey, secondary](https://arxiv.org/html/2402.17944)) and extra cues are not monotonically helpful ([Sui](https://arxiv.org/html/2305.13062v5)), so keep the block small. Keeping it deterministic avoids the unfaithful LLM serialisations reported via the survey **[UNVERIFIED at origin]** |
| **Constant context block (all context, before the table)** | **Retain; modify: have the judge record whether each interpretation claim restates the context prose** | Titles and headings measurably helped generation ([ToTTo](https://arxiv.org/html/2004.14373v3)); context before the table is supported ([Sui](https://arxiv.org/html/2305.13062v5)) **[EMPIRICAL]**. No vendor documents feeding context ([industry notes](https://github.com/run-llama/llama_index/blob/main/llama-index-core/llama_index/core/node_parser/relational/base_element.py)). Surrounding prose may contain findings the model then repeats; flagging the source of such claims is **[OUR INTERPRETATION]** |
| **Deterministic baselines B1–B3** | **Retain; add B4: a Docling-style triplet linearisation (caption, then `row header, column header = value`, then notes)** | B4 is the documented default embedding text of a leading open-source parser ([docling-core](https://github.com/docling-project/docling-core/blob/3993800191ef10e2d863574fe8217d821bcab2f4/docling_core/transforms/chunker/hierarchical_chunker.py)) **[DOCUMENTED PRACTICE]**. It gives criterion 7 a realistic deterministic competitor, and TARGET suggests content renderings retrieve well ([TARGET](https://arxiv.org/abs/2505.11545)). Scoring it with the rubric shows what a model adds beyond verbalising the cells **[OUR INTERPRETATION]** |
| **Single model qwen3.6:35b-a3b** | **Retain; modify: record the model digest in the manifest** | The only installed model with vision, a 262K context and the strongest documented document benchmarks in its vendor's table **[DOCUMENTED PRACTICE]** ([HF](https://huggingface.co/Qwen/Qwen3.6-35B-A3B)). Format effects are model-specific ([Deng](https://arxiv.org/abs/2402.12424); [LTEM](https://arxiv.org/html/2610.29188)), so Run 4 is essential. The installed tag-to-build mapping is **[UNVERIFIED]** |
| **Settings: temperature 0, seed 0, thinking off, num_ctx 131,072, no system prompt** | **Retain for Run 1; defer thinking-on as its own later variable** | Prompting effects can exceed format effects: CoT raised Gemini from 38.4% to 57.3% ([Deng](https://arxiv.org/abs/2402.12424)), and LLM self-generated structural knowledge gave +5.68% on ToTTo ([Sui](https://arxiv.org/html/2305.13062v5)) **[EMPIRICAL]**. Thinking off may therefore understate what the model can do, but it keeps Run 1 fast and controlled **[OUR INTERPRETATION]**. num_ctx covers I5 for T09 (about 63K) |
| **describe-v2 prompt** | **Retain** | No faithful-description prompt exists in the literature or in industry, where documented prompts ask for "concise summary" ([LlamaIndex](https://github.com/run-llama/llama_index/blob/main/llama-index-core/llama_index/core/node_parser/relational/base_element.py); [LangChain](https://github.com/langchain-ai/langchain/blob/a869f84c621534b55a63feb22e9d966ab0e5c4f3/cookbook/Semi_Structured_RAG.ipynb)) **[DOCUMENTED PRACTICE]**. Its facet list matches AutoDDG's semantic profile ([AutoDDG](https://arxiv.org/abs/2502.01050)), and "say what is not stated" targets AutoDDG's and ColSQL's failure modes. **Defer** a 1-shot variant: removing the 1-shot example cost about 30% on structural probes ([Sui](https://arxiv.org/html/2305.13062v5)), but an example risks style leakage **[OUR INTERPRETATION]** |
| **Rubric and scoring rules** | **Retain; modify: (a) decompose descriptions into atomic claims before labelling; (b) tag contradicted and unsupported claims with an error category (number, name, unit, context, not checkable)** | The rubric's recall and precision structure matches TabEval's atomic-statement method ([TabEval](https://arxiv.org/abs/2406.14829)) **[EMPIRICAL]** and WebNLG-style full coverage **[UNVERIFIED this session]**. Error categories follow Thomson & Reiter as adopted by Kasner & Dušek ([Kasner & Dušek](https://arxiv.org/abs/2401.10186)) **[DOCUMENTED PRACTICE]**. The three-way split of supported, enrichment and interpretation has no precedent and is new **[OUR INTERPRETATION / OPEN QUESTION]** |
| **Judge gpt-6.2-sol with human calibration** | **Retain; modify: report judge–human agreement separately for target verdicts and claim labels; include at least one interpretation-heavy description in the human sample** | Cross-model judging is a documented mitigation ([AutoDDG](https://arxiv.org/abs/2502.01050)). Judge reliability is contested ([ColSQL](https://arxiv.org/abs/2408.04691) poor; [FreshTab](https://arxiv.org/pdf/2510.13598) better than metrics; [Zhao et al.](https://arxiv.org/abs/2305.14987) a stronger evaluator aligned better). Automatic overlap metrics correlate poorly with humans ([LFTQA-Eval](https://aclanthology.org/2024.emnlp-main.815.pdf), snippet) **[EMPIRICAL, mixed]**. A single annotator with 12 descriptions is a small calibration set, compared with AutoDDG's 3 annotators **[OUR INTERPRETATION]**. Nothing in the notes concerns gpt-6.2-sol itself **[UNVERIFIED]** |
| **Stability check (T02, T09 × 9 inputs × 3 runs at 0.3)** | **Retain; modify: consider excluding or reducing T09-I5 repeats, which dominate cost, and add one repeat at temperature 0 to confirm determinism** | No literature measures sampling variability in table descriptions **[OPEN QUESTION]**. Small-sample instability elsewhere (n=100 per dataset, [Deng](https://arxiv.org/abs/2402.12424)) argues for checking variance before reading differences. The cost trade-off is **[OUR INTERPRETATION]** |
| **Run 2: context** | **Retain** | Caption and footnote ablations are genuine gaps **[OPEN QUESTION]**. Titles and headings have measured value ([ToTTo](https://arxiv.org/html/2004.14373v3)). More context is not monotonically better ([Sui](https://arxiv.org/html/2305.13062v5)) **[EMPIRICAL]**. Including T06 and T11 (unit only in the caption) targets the unit errors AutoDDG reports |
| **Run 3: size** | **Modify: centre the arms on (a) schema only; (b) a deterministic column profile (type and format class, min/max, null rate, top-k or all distinct values when few) computed over all rows; (c) an inverted-index rendering; (d) per-region describe-then-compose. Keep head/tail and random sampling as comparators** | Schema plus statistics beat random row sampling for QA ([TableRAG](https://arxiv.org/html/2410.04739v3)); format aggregation and the inverted index compress losslessly or nearly so ([SpreadsheetLLM](https://arxiv.org/html/2407.09025v2)); a profile over all rows prevents over-stated coverage ([AutoDDG](https://arxiv.org/abs/2502.01050)); a focused subtable beat the full table for generation ([ToTTo](https://arxiv.org/html/2004.14373v3)) **[EMPIRICAL, QA/generation → OUR INTERPRETATION for description]**. Stratified sampling has no evidence either way **[OPEN QUESTION]** |
| **Run 4: breadth** | **Retain; modify: use gemma4:31b as the second local model, so every input including images can be compared; run gpt-oss:20b on the text arms only if time allows; keep table-tuned LLMs out** | gemma4 is vision-capable with a document-oriented visual budget; gpt-oss is text-only ([Ollama gemma4](https://ollama.com/library/gemma4); [HF gpt-oss](https://huggingface.co/openai/gpt-oss-20b)) **[DOCUMENTED PRACTICE]**. Table-tuned models transfer poorly to unseen targets ([StructLM](https://arxiv.org/html/2402.16671v7)) **[EMPIRICAL]** |
| **Run 5: scale towards 1,000 × 100** | **Retain (bounded strategies only)** | Full-table input collapses on large tables (ReadTable 1.5–9.1 EM, infeasible at 100×100 and above), and even TableRAG degraded from 83.1 to 68.4 at 1,000×1,000 ([TableRAG](https://arxiv.org/html/2410.04739v3)) **[EMPIRICAL, QA]**. For 100 columns, header *selection* is lossy, so enumerate grouped columns **[AUTHORS' HYPOTHESIS in notes]** |
| **Later retrieval experiment (out of scope)** | **Defer; record that descriptions should be tested as a complement to a content rendering** | Description-only indexing lost to table embedding in TARGET ([TARGET](https://arxiv.org/abs/2505.11545)) **[EMPIRICAL]**. A hybrid index is the evidence-aligned design **[OUR INTERPRETATION]** |

### The eleven success questions

**(1) Effective representations.** For flat tables, format barely matters on current frontier models (STB nEM 0.808–0.812 across HTML, Markdown, MultiMarkdown and CSV) ([LTEM](https://arxiv.org/html/2610.29188)). For hierarchical tables, only lossless formats (HTML, LaTeX) can carry spans, and HTML is the most reliable of them; even so, comprehension stays low ([LTEM](https://arxiv.org/html/2610.29188); [TABVERSE](https://arxiv.org/html/2606.09578)). Explicit, pre-resolved structure (header trees, normalisation) improved QA ([RealHiTBench](https://arxiv.org/html/2506.13405); [Liu](https://arxiv.org/abs/2312.16702)). Open VLMs do better with text than images. Format effects are model-specific. **[EMPIRICAL]** All of this was measured on QA or structure tasks, never on description.

**(2) Established methods for generating descriptions.** None exists for YADA's target. The closest method is AutoDDG: a deterministic profile plus an LLM semantic profile, fed into description generation ([AutoDDG](https://arxiv.org/abs/2502.01050)) **[DOCUMENTED PRACTICE / EMPIRICAL]**. Industry offers summary-plus-raw-table patterns (LlamaIndex, LangChain) and deterministic triplets (Docling) **[DOCUMENTED PRACTICE]**.

**(3) Alignment with describing available knowledge.** Weak. Table-to-text targets findings, answers and highlighted cells ([Zhao et al.](https://arxiv.org/abs/2305.14987); [ToTTo](https://arxiv.org/abs/2004.14373)). Industry prompts ask for concise summaries. Only AutoDDG's semantic profile and LlamaIndex's per-column schema output approach coverage-level description. No work explicitly distinguishes describing from summarising **[OUR INTERPRETATION / OPEN QUESTION]**.

**(4) Credible candidate models.** In order: qwen3.6:35b-a3b (vision, 262K context, strongest vendor-documented document benchmarks, Apache-2.0); gemma4:31b (vision, document visual budget, licence unclear); gpt-oss:20b for text arms only. qwen3.8:27b is exploratory until documented. A hosted model serves as upper bound and judge. See section D. **[DOCUMENTED PRACTICE]** None has any description evidence **[OPEN QUESTION]**.

**(5) Do specialised or smaller models offer advantages?** For structure recognition, yes: sub-3B parsers rival frontier models on TEDS ([OmniDocBench](https://github.com/opendatalab/OmniDocBench)) **[DOCUMENTED PRACTICE]**. For description, there is no evidence of an advantage, and table-tuned models transfer poorly ([StructLM](https://arxiv.org/html/2402.16671v7)) **[EMPIRICAL, indirect]**. Size effects conflict between Borisova (no size correlation) and Zhao et al. (a GPT-4 gap). The question is **unresolved**.

**(6) Structural metadata, captions, notes and context.** Page and section titles measurably helped generation ([ToTTo](https://arxiv.org/html/2004.14373v3)). Context belongs before the table, and size and merged-cell metadata help slightly ([Sui](https://arxiv.org/html/2305.13062v5)) **[EMPIRICAL]**. Added hierarchy information has mixed reports **[contradiction]**. The effects of captions and footnotes are **unresolved**: no isolating study exists.

**(7) Large tables without every cell.** Demonstrated for QA and detection only:

- schema plus statistics plus distinct-value retrieval ([TableRAG](https://arxiv.org/html/2410.04739v3));
- structural compression and inverted indexes ([SpreadsheetLLM](https://arxiv.org/html/2407.09025v2));
- operation-based decomposition ([Chain-of-Table](https://arxiv.org/html/2401.04398)).

Random row sampling was no better than schema-only **[EMPIRICAL]**. For description these approaches are **unresolved**.

**(8) Established industry practice.** Industry agrees on keeping structure and header roles separately and repeating headers in chunks. It does not agree on what to embed. LLM descriptions are opt-in, unevaluated, and summary-oriented. The only controlled comparison (TARGET) favoured embedding the table over naive summaries **[DOCUMENTED PRACTICE / EMPIRICAL]**.

**(9) Which of YADA's hypotheses have been tested elsewhere.** Only in adjacent forms:

- lossy formats lose hierarchy (tested on QA);
- explicit structure helps (QA);
- titles and headings help (one-sentence generation);
- full tables fail at scale while profiles do better (QA);
- profile grounding improves faithfulness (dataset descriptions);
- descriptions alone lose to table embeddings (retrieval, with naive summaries).

None was tested on knowledge-level description **[OUR INTERPRETATION]**.

**(10) What genuinely requires YADA's own experiment.** Six questions:

- which input yields the best knowledge-level description from a local model;
- whether deterministic structure helps lossy text and images;
- whether images recover what PDF text loses for qwen3.6;
- what captions, notes and prose each contribute;
- which bounded representation preserves description coverage on large tables;
- whether a model adds faithful enrichment over deterministic text, including triplets.

**[OPEN QUESTION]**

**(11) How the literature should shape the smallest useful next experiment.** Run 1 should go ahead essentially as planned, with these changes:

- add B4 (deterministic triplets);
- record image resolution and tokens, and the model digest;
- decompose descriptions into atomic claims, with error categories;
- report judge agreement per label type;
- interpret T09's I4 and I5 arms separately because of input length;
- trim the T09-I5 stability repeats.

Run 3 should be redesigned around deterministic profiles rather than row sampling. All of this is **[OUR INTERPRETATION]** grounded in the evidence cited in section G.

---

## Conclusion

The literature reframes YADA's question in a useful way. The hard part is unlikely to be *reading* the table: specialist parsers and current VLMs handle structure well, and frontier models are close to format-indifferent on flat tables. The hard part is *saying the right kind of thing* about it. No benchmark rewards knowledge-level description, every industry prompt asks for summaries, and the best-documented failure modes all sit in the facets YADA cares most about: over-stated coverage, misread units, and findings leaking into descriptions ([AutoDDG](https://arxiv.org/abs/2502.01050); [Kasner & Dušek](https://arxiv.org/abs/2401.10186)). The rubric, with its explicit interpretation category, is therefore not a detail of the experiment but its main research contribution. It defines a task the field has not yet defined.

Two strategic implications follow. First, the strongest external evidence (AutoDDG's grounded profiles, TableRAG's schema statistics, Docling's deterministic triplets) points toward a **hybrid design**: deterministic layers supply what can be computed (structure, coverage ranges, distinct categories), and the model supplies what cannot (subject, terminology, relationships, qualifications). Run 1's comparison of B1–B4 with model outputs is the first direct test of where that boundary lies. Second, because the published effects are model-specific and task-specific, YADA's results will be novel evidence rather than replications. They are worth recording carefully enough (rubric, claim labels, judge agreement) to be reused beyond YADA **[OUR INTERPRETATION]**.

---

## References

Each entry gives title; authors or organisation; date; identifier or URL. **[UNVERIFIED]** marks sources the notes cite from prior knowledge or from search snippets only.

1. Table Meets LLM: Can Large Language Models Understand Structured Table Data? A Benchmark and Empirical Study. Sui, Zhou, Zhou, Han, Zhang (Microsoft et al.). arXiv 22 May 2023; v5 17 Jul 2024; WSDM 2024. arXiv:2305.13062. https://arxiv.org/abs/2305.13062
2. Tabular Representation, Noisy Operators, and Impacts on Table Structure Understanding Tasks in LLMs. Singha, Cambronero, Gulwani, Le, Parnin (Microsoft). 16 Oct 2023. arXiv:2310.10358. https://arxiv.org/abs/2310.10358
3. Tables as Texts or Images: Evaluating the Table Reasoning Ability of LLMs and MLLMs. Deng, Sun, He, Sikka, Chen, Ma, Zhang, Mihalcea. 2024 (Findings of ACL 2024). arXiv:2402.12424. https://arxiv.org/abs/2402.12424
4. Multimodal Table Understanding (Table-LLaVA / MMTab). Zheng, Feng, Si, She, Lin, Jiang, Wang. 12 Jun 2024 (ACL 2024). arXiv:2406.08100. https://arxiv.org/abs/2406.08100
5. Rethinking Tabular Data Understanding with Large Language Models. Liu, Wang, Chen. 27 Dec 2023. arXiv:2312.16702. https://arxiv.org/abs/2312.16702
6. Large Language Models (LLMs) on Tabular Data: Prediction, Generation, and Understanding – A Survey. Fang et al. v4 21 Jun 2024. arXiv:2402.17944. https://arxiv.org/html/2402.17944
7. TableVQA-Bench: A Visual Question Answering Benchmark on Multiple Table Domains. Kim, Yim, Song. 30 Apr 2024. arXiv:2404.19205. https://arxiv.org/abs/2404.19205
8. RealHiTBench: A Comprehensive Realistic Hierarchical Table Benchmark. Wu et al. (Zhejiang Univ.; vivo). v2 14 Dec 2025. arXiv:2506.13405. https://arxiv.org/abs/2506.13405
9. TABVERSE: Benchmarking Cross-Format Table Understanding in LLMs and VLMs. Ahsan, Ahmad, Hee, Lee, Nakov. 8 Jun 2026 (preprint). arXiv:2606.09578. https://arxiv.org/abs/2606.09578
10. LTEM: LLM-Friendly Table-Enhanced Markdown for Table Understanding and Generation. Kim, Kang, Jung. v2 24 Oct 2026. arXiv:2610.29188. https://arxiv.org/html/2610.29188
11. ToTTo: A Controlled Table-To-Text Generation Dataset. Parikh, Wang, Gehrmann, Faruqui, Dhingra, Yang, Das (Google). 2020 (EMNLP). arXiv:2004.14373. https://arxiv.org/abs/2004.14373
12. Logical Natural Language Generation from Open-Domain Tables (LogicNLG). Chen et al. 2020 (ACL). arXiv:2004.10404. https://arxiv.org/abs/2004.10404 [UNVERIFIED]
13. QTSumm: Query-Focused Summarization over Tabular Data. Zhao et al. 2023 (EMNLP). arXiv:2305.14303. https://arxiv.org/abs/2305.14303
14. SciGen: a Dataset for Reasoning-Aware Text Generation from Scientific Tables. Moosavi et al. 2021 (NeurIPS Datasets). arXiv:2104.08296. https://arxiv.org/abs/2104.08296
15. Towards Table-to-Text Generation with Numerical Reasoning (numericNLG). Suadaa, Kamigaito, Funakoshi, Okumura, Takamura. 2021 (ACL-IJCNLP). DOI 10.18653/v1/2021.acl-long.115. https://aclanthology.org/2021.acl-long.115/
16. Investigating Table-to-Text Generation Capabilities of LLMs in Real-World Information Seeking Scenarios. Zhao et al. (Yale). 2023 (EMNLP Industry). arXiv:2305.14987. https://arxiv.org/abs/2305.14987
17. Table Caption Generation in Scholarly Documents Leveraging Pre-trained Language Models. Xu, Shinden, Kato. 2021. arXiv:2108.08111. https://arxiv.org/abs/2108.08111
18. AutoDDG: Automated Dataset Description Generation using Large Language Models. Zhang, Liu, Santos, Hung, Freire (NYU). v3 Dec 2025; PACMMOD 2026 per lab page (venue labels differ). arXiv:2502.01050. https://arxiv.org/abs/2502.01050
19. Synthetic SQL Column Descriptions and Their Impact on Text-to-SQL Performance. Wretblad, Holmström, Larsson et al. (Linköping). Aug–Nov 2024. arXiv:2408.04691. https://arxiv.org/abs/2408.04691
20. Pneuma: Leveraging LLMs for Tabular Data Representation and Retrieval. Balaka, Alexander, Wang, Gong, Krisnadhi, Castro Fernandez. 2025 (SIGMOD). arXiv:2504.09207. https://arxiv.org/abs/2504.09207
21. SemTab challenge task definitions (CEUR-WS Vol-3889, paper 3). Jiménez-Ruiz et al. 2024. https://ceur-ws.org/Vol-3889/paper3.pdf
22. Column Type Annotation using ChatGPT. Korini, Bizer (Univ. Mannheim). 2023 (TaDA@VLDB). arXiv:2306.00745. https://arxiv.org/abs/2306.00745
23. TARGET: Benchmarking Table Retrieval for Generative Tasks. Ji, Glenn, Parameswaran, Hulsebos. 14 May 2025. arXiv:2505.11545. https://arxiv.org/abs/2505.11545
24. Is This a Bad Table? A Closer Look at the Evaluation of Table Generation from Text (TabEval). Ramu, Garimella, Bandyopadhyay. 2024 (EMNLP). arXiv:2406.14829. https://arxiv.org/abs/2406.14829
25. Beyond Traditional Benchmarks: Analyzing Behaviors of Open LLMs on Data-to-Text Generation. Kasner, Dušek. 2024 (ACL). arXiv:2401.10186. https://arxiv.org/abs/2401.10186
26. LFTQA-Eval (evaluation of long-form table QA). 2024 (EMNLP). ACL Anthology 2024.emnlp-main.815. https://aclanthology.org/2024.emnlp-main.815.pdf [UNVERIFIED: snippet]
27. FreshTab. 2025. arXiv:2510.13598. https://arxiv.org/pdf/2510.13598
28. Table understanding with multimodal LLMs. Borisova et al. (DFKI and others). 30 Jun 2025. arXiv:2507.00152. https://arxiv.org/html/2507.00152v1
29. StructLM: Towards Building Generalist Models for Structured Knowledge Grounding. Zhuang et al. v7 Oct 2024. arXiv:2402.16671. https://arxiv.org/abs/2402.16671
30. TableLlama: Towards Open Large Generalist Models for Tables. Zhang, Yue, Li, Sun (OSU). 2023 (NAACL 2024). arXiv:2311.09206. https://arxiv.org/abs/2311.09206
31. TUTA: Tree-based Transformers for Generally Structured Table Pre-training. Wang et al. (Microsoft). 2021 (KDD). arXiv:2010.12537. https://arxiv.org/abs/2010.12537
32. SpreadsheetLLM: Encoding Spreadsheets for Large Language Models. Dong et al. (Microsoft). v2 2 Apr 2025. arXiv:2407.09025. https://arxiv.org/abs/2407.09025
33. TableRAG: Million-Token Table Understanding with Language Models. Chen et al. (Google Cloud AI Research / NTU). 2024 (NeurIPS). arXiv:2410.04739. https://arxiv.org/abs/2410.04739
34. Chain-of-Table: Evolving Tables in the Reasoning Chain for Table Understanding. Wang et al. (UCSD / Google). Jan 2024. arXiv:2401.04398. https://arxiv.org/abs/2401.04398
35. OmniDocBench (README and leaderboard). opendatalab. Accessed 2026-12-10 (entries to 2026-12-07). https://github.com/opendatalab/OmniDocBench
36. Qwen3.6-35B-A3B model card. Alibaba Qwen. Apr 2026. https://huggingface.co/Qwen/Qwen3.6-35B-A3B ; Ollama qwen3.6. https://ollama.com/library/qwen3.6
37. Ollama qwen3.8 library page. Accessed 2026-12-10. https://ollama.com/library/qwen3.8
38. Gemma 4 (31B-it card; Ollama page). Google DeepMind. Accessed 2026-12-10. https://huggingface.co/google/gemma-4-31B-it ; https://ollama.com/library/gemma4
39. gpt-oss-20b model card. OpenAI. 8 Aug 2025. https://huggingface.co/openai/gpt-oss-20b
40. Qwen3-VL Technical Report. Alibaba Qwen. 26 Nov 2025. arXiv:2511.21631. https://arxiv.org/abs/2511.21631
41. InternVL3.5 blog. OpenGVLab / Shanghai AI Lab. 26 Aug 2025. https://internvl.github.io/blog/2025-08-26-InternVL-3.5
42. Llama-4-Scout-17B-16E-Instruct model card. Meta. 5 Apr 2025. https://huggingface.co/meta-llama/Llama-4-Scout-17B-16E-Instruct
43. Mistral-Small-3.2-24B-Instruct-2506 model card. Mistral AI. 2025. https://huggingface.co/mistralai/Mistral-Small-3.2-24B-Instruct-2506
44. Granite-Docling-258M model card. IBM. 17 Sep 2025. https://huggingface.co/ibm-granite/granite-docling-258M
45. Table Transformer (TATR) repository. Microsoft. Accessed 2026-12-10. https://github.com/microsoft/table-transformer
46. dots.ocr model card. rednote-hilab. 30 Jul 2025. https://huggingface.co/rednote-hilab/dots.ocr
47. Marker repository. Datalab. Accessed 2026-12-10. https://github.com/datalab-to/marker
48. Docling serialization concept page. Docling project (IBM). Accessed 2026-12-10. https://docling-project.github.io/docling/concepts/serialization/
49. Docling enrichments. Docling project. Accessed 2026-12-10. https://docling-project.github.io/docling/usage/enrichments/
50. docling-core source (table_data.py; hierarchical_chunker.py; hybrid_chunker.py) @3993800. Docling project. https://github.com/docling-project/docling-core/tree/3993800191ef10e2d863574fe8217d821bcab2f4
51. Unstructured chunking documentation. Unstructured. https://docs.unstructured.io/open-source/core-functionality/chunking
52. Unstructured table descriptions enrichment. Unstructured. https://docs.unstructured.io/ui/enriching/table-descriptions
53. LlamaIndex base_element.py (main, read 2026-12-10). LlamaIndex. https://github.com/run-llama/llama_index/blob/main/llama-index-core/llama_index/core/node_parser/relational/base_element.py
54. Semi_Structured_RAG.ipynb @a869f84. LangChain. Cookbook deleted 6 Oct 2025. https://github.com/langchain-ai/langchain/blob/a869f84c621534b55a63feb22e9d966ab0e5c4f3/cookbook/Semi_Structured_RAG.ipynb
55. Benchmarking RAG on tables. Ankush Gola (LangChain). 13 Dec 2023. https://www.langchain.com/blog/benchmarking-rag-on-tables
56. Azure AI Document Intelligence layout model (updated 2026-10-19). Microsoft. https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/layout ; DocumentTableCellKind. https://learn.microsoft.com/en-us/python/api/azure-ai-documentintelligence/azure.ai.documentintelligence.models.documenttablecellkind
57. Azure AI Search structure-aware chunking (updated 2026-11-19). Microsoft. https://learn.microsoft.com/en-us/azure/search/search-how-to-semantic-chunking
58. Document AI Layout Parser: parse and chunk; quickstart. Google Cloud. Accessed 2026-12-10. https://docs.cloud.google.com/document-ai/docs/layout-parse-chunk ; https://docs.cloud.google.com/document-ai/docs/layout-parse-quickstart
59. Amazon Textract tables; Bedrock Knowledge Bases parsing options. AWS. Accessed 2026-12-10. https://docs.aws.amazon.com/textract/latest/dg/how-it-works-tables.html ; https://docs.aws.amazon.com/bedrock/latest/userguide/kb-advanced-parsing.html
60. RAGFlow table.go and table_split.go @a319f41. InfiniFlow. https://github.com/infiniflow/ragflow/blob/a319f41ec0d3927278466111e7844fac78810f6f/internal/ingestion/component/chunker/table.go
61. Sato: Contextual Semantic Type Detection in Tables. Zhang, Suhara, Li, Hulsebos, Demiralp, Tan. 2020 (VLDB). arXiv:1911.06311. https://arxiv.org/abs/1911.06311
62. CAPTR (EMNLP 2026 main, paper 826). 2026. https://aclanthology.org/2026.emnlp-main.826.pdf [UNVERIFIED: not read]
63. PureDocBench. May 2026. arXiv:2605.07492. https://arxiv.org/html/2605.07492

---

## What the research did not cover or could not verify

**Not covered or unverified in the notes:**

- **Format and representation papers.** Named only in snippets: "Is Table Reasoning Sensitive to Serialization?", DeepTable (arXiv 2609.07707), JTON (2604.05865), ASTRA (2604.08999), "Serialization Sensitivity as a First-Order Retrieval Variable" (2604.24040). The primary sources for TabLLM and Sui et al. 2023c, which the survey reports, were not read.
- **Description and faithfulness papers.**
  - Not read in full: TACO, SciTables, TabXEval, StructText, CRAFT, QGpT, CGPT, UrbanTrace, TEmBed-T, STAR, the 2026 data-referencing-errors paper, STAT-TO-TEXT, TabFaith, LOOMSUM, VALOR-EVAL, and the later CWI version of TARGET.
  - Taken from prior knowledge without re-fetching: PARENT, WebNLG, Thomson & Reiter, TabFact and LogicNLG details.
- **Context and scale papers.** No caption or footnote ablation for LLMs was found. Not verified: CAPTR, TableRouter, Dater (beyond its baseline numbers), TableMaster, Table-Critic, TableLoRA, TabLib, MMQA, DataBench, TableBench, TQA-Bench per-size numbers, full CABINET and TabSQLify numbers, AIT-QA, and the context fields in Herzig et al.
- **Models.**
  - Details unverified: Qwen3.8's architecture, licence and benchmarks; the Qwen3.6-27B card; Qwen3.6's image-resolution limits; the installed qwen3.6 tag's build; the Gemma 4 licence terms; gpt-oss-20b's context window; Ovis2.6.
  - Families not checked: GLM-4.5V/4.6V, MiniCPM-V 4.5, Phi-4-multimodal, DeepSeek-OCR, Pixtral, Molmo, Kimi-VL and newer Mistral models.
  - Not checked for specialised models: their weight licences (TableLlama, StructLM, TableGPT2, Table-LLaVA); MinerU's current licence; the OmniDocBench v1.6 rows for PaddleOCR-VL-1.8, MonkeyOCR V2, Gemini 3 and GPT-5.2 (flagged for manual check).
  - No Apple Silicon latency or memory measurements were found for any model.
  - Nothing in the notes concerns **gpt-6.2-sol** or current OpenAI pricing.
- **Industry systems.**
  - Not verified: Reducto, MinerU and Nougat pipelines, Unstract, Vectara, Pinecone, Ragie, Haystack, Jina, Weaviate, and the Anthropic and OpenAI cookbooks.
  - Unknown: the content and input of Google's table annotations, Bedrock's default FM parsing prompt, Azure Content Understanding's table handling, and LlamaParse's table options (its tables page returned 404).
- **Internal inconsistencies recorded in sources.** Sui et al. (its abstract vs its tables); RealHiTBench (a gain attributed to text input whose figures match image input); TARGET (text vs Table 3, and GPT-4o-mini vs GPT-4o); QTSumm (pair counts across versions); AutoDDG (venue labels); dots.ocr (88.6 vs 87.18 TEDS across benchmark versions); TableRAG (a "77 million cells" maximum inconsistent with its averages); ToTTo's "82% require page title" figure, read only through a summary.
