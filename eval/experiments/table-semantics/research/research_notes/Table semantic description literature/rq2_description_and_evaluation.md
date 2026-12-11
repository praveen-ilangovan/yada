# Table semantic description: generation and evaluation literature (RQ2)

Scope note (2026-12-10): research covering table-to-text, table captioning and summarisation, dataset and column description generation, semantic table annotation, description-aided table retrieval, and evaluation methods. The question is whether any work targets "what knowledge the table CONTAINS" (coverage or schema level) as opposed to "what the table SHOWS" (findings).

Verification legend:
- **[V]**: fetched or search-verified in this session (abstract, HTML or search-result text).
- **[K]**: well-known paper cited from prior knowledge, with its arXiv or ACL ID. Not re-fetched this session. Check details before quoting numbers.

Epistemic labels: EMP = empirically established, DOC = documented practice, HYP = authors' hypothesis, INT = our interpretation, OPEN = open question.

---

## Q1. What output do table-to-text datasets target? Does any target schema- or coverage-level description?

### Takeaway
Every mainstream table-to-text benchmark targets **content verbalisation**: a biography sentence, a game recap, a highlighted-cell sentence, a logical inference, a query answer or summary, or a scientific finding. None targets a description of the table's schema, coverage or available knowledge. The closest existing work is in the **data-management community** (dataset and column description generation), not in NLG. Q2 covers it.

### Cited Findings
- **WikiBio** (Lebret, Grangier, Auli; EMNLP 2016; arXiv 1603.07771). Infobox to the first sentence of a Wikipedia biography. Output: one sentence of selected facts. DOC [K] — https://arxiv.org/abs/1603.07771
- **ROTOWIRE** (Wiseman, Shieber, Rush; EMNLP 2017; arXiv 1707.08052). NBA box scores to multi-paragraph game summaries. Output: a narrative of salient findings. It introduced extractive evaluation (Relation Generation, Content Selection, Content Ordering), where an information-extraction model checks generated records against the table. DOC [K] — https://arxiv.org/abs/1707.08052
- **WebNLG** (Gardent et al.; ACL/INLG 2017). Sets of RDF triples to text. Output: a verbalisation of every input triple, so the target is full coverage of the given facts. Its later challenges added human ratings of semantic adequacy. DOC [K] — https://aclanthology.org/P17-1017/
- **ToTTo** (Parikh et al., Google; EMNLP 2020; arXiv 2004.14373). Wikipedia table plus highlighted cells to one sentence. Annotators revised existing Wikipedia sentences so they are faithful to the highlighted cells. Output: a single faithful sentence about the selected cells (controlled generation). Human evaluation rated fluency, faithfulness and coverage of the highlighted cells. Automatic metrics were BLEU and PARENT. DOC [K] — https://arxiv.org/abs/2004.14373
- **LogicNLG** (Chen et al.; ACL 2020; arXiv 2004.10404). Table to statements requiring logical inference (superlatives, counts, comparisons). Output: insights and findings. Fidelity was evaluated with parsing-based and NLI-based (TabFact-trained) metrics. DOC [K] — https://arxiv.org/abs/2004.10404
- **Logic2Text** (Chen et al.; Findings of EMNLP 2020; arXiv 2004.14579). Table plus a logical form to a sentence. Output: a controlled logical finding. DOC [K] — https://arxiv.org/abs/2004.14579
- **FeTaQA** (Nan et al.; TACL 2022; arXiv 2104.00369). Table plus question to a free-form answer. Output: a query-focused answer. DOC [K] — https://arxiv.org/abs/2104.00369
- **QTSumm** (Zhao et al.; EMNLP 2023; arXiv 2305.14303). Table plus query to a paragraph summary. The EMNLP version reports 7,111 human-annotated query-summary pairs over 2,934 Wikipedia tables. An earlier arXiv version reported 5,625 pairs over 2,437 tables, so the counts differ across versions. Human evaluation covered comprehensiveness, faithfulness and fluency. Its TAPAS-Acc faithfulness metric uses TAPAS fine-tuned on TabFact. Output: query-focused analysis. DOC [V] — https://arxiv.org/abs/2305.14303 ; https://aclanthology.org/2023.emnlp-main.74
- **SciGen** (Moosavi et al.; NeurIPS Datasets 2021; arXiv 2104.08296) and **numericNLG** (Suadaa et al.; ACL 2021). Scientific result tables to descriptions that require arithmetic reasoning. Each has about 1.3K expert-annotated tables. Output: an analysis of results ("X outperforms Y by…"). DOC [V via search summary] — https://arxiv.org/abs/2104.08296 ; https://aclanthology.org/2021.acl-long.115/
- **Chart-to-Text** (Kantharaj et al.; ACL 2022; arXiv 2203.06486). Chart to a summary of its trends and key points. Output: findings. DOC [K] — https://arxiv.org/abs/2203.06486
- **TabGenie** (Kasner et al.; ACL 2023 demo; arXiv 2302.14169). A toolkit that unifies table-to-text datasets (ToTTo, LogicNLG, SciGen, WebNLG, ROTOWIRE, etc.) in one format. It shows the field's datasets all share a "data to text about the data" framing. DOC [K] — https://arxiv.org/abs/2302.14169
- **Zhao et al. 2023**, "Investigating Table-to-Text Generation Capabilities of LLMs in Real-World Information Seeking Scenarios" (EMNLP 2023 Industry, pp. 160–175; arXiv 2305.14987). Frames LLM table-to-text as two scenarios: **data insight generation** (LogicNLG, the new LoTNLG) and **query-based generation** (FeTaQA, the new F2WTQ). Neither scenario is descriptive of coverage. EMP [V] — https://arxiv.org/abs/2305.14987
- **Xu, Shinden, Kato 2021**, "Table Caption Generation in Scholarly Documents Leveraging Pre-trained Language Models" (arXiv 2108.08111). Releases DocBank-TB. Argues scholarly table captions often depend on body text outside the table, and compares methods that retrieve relevant body sentences. Captions are the nearest NLG artefact to "what the table contains", but they are author-style and brief. DOC/HYP [V] — https://arxiv.org/abs/2108.08111
- **SciTables** (Alizade, Kong, Maity; PVLDB vol. 19, 2026). A dataset and evaluation framework for complex scientific table-to-text built from arXiv CS papers. Evaluation uses similarity metrics, human evaluation and LLM-as-judge. DOC [V via search summary; not read in full] — https://www.vldb.org/pvldb/vol19/p3400-maity.pdf

### Inferences
- INT: NLG benchmarks define the target as **propositions entailed by cell values**: findings, comparisons and answers. YADA wants **meta-level propositions about the table**: what entities, attributes, units, coverage and conventions exist. In the NLG literature these are treated as input context (titles, headers) or ignored. No NLG reference set exists for YADA's target.
- INT: ToTTo's "highlighted cells" and WebNLG's "verbalise every triple" give a useful contrast. WebNLG-style full coverage of a structured input matches YADA's aim, provided the "input" is redefined as a structured profile of the table (entities, dimensions, units, coverage) rather than its cells.
- INT: SciGen, numericNLG and LogicNLG reward exactly what YADA must avoid: findings and derived numerical claims. Prompting a model trained or tuned toward these styles may push it toward over-interpretation.

### Gaps
- No NLG dataset of "table content descriptions" (schema, coverage, conventions) was found. OPEN.
- Not checked: whether any SemEval or INLG shared task in 2025–2026 defined a descriptive (non-findings) table verbalisation target.

---

## Q2. Table captioning, summarisation, and dataset or column description generation (data lakes, text-to-SQL, SemTab)

### Takeaway
The closest prior work to YADA's objective is **AutoDDG** (NYU; PACMMOD 2026). It generates dataset descriptions from a data-driven profile plus an LLM semantic profile covering temporal and spatial coverage, entity types and domain types. It produces a **Search-Focused Description** for indexing, and evaluates through retrieval gain, faithfulness and completeness. Column-description work for text-to-SQL and SemTab-style column type and property annotation supply the per-attribute layer.

### Cited Findings
- **AutoDDG: Automated Dataset Description Generation using LLMs.** Haoxiang Zhang, Yurong Liu, Aécio Santos, Wei-Lun (Allen) Hung, Juliana Freire (NYU). arXiv 2502.01050 (v3 Dec 2025). The VIDA-NYU page lists it as Proceedings of the ACM on Management of Data 2026; the fetched HTML says "JACM, 2025", so venue labels differ. Code: https://github.com/VIDA-NYU/AutoDDG. [V] — https://arxiv.org/abs/2502.01050 ; https://vida.engineering.nyu.edu/publications/2026-autoddg
  - **Objective:** improve dataset findability by generating descriptions that are accurate and grounded in the data.
  - **Method:** a content profile (Datamart Profiler over all rows: row and column counts, types, value distributions, uniqueness, min/max ranges) plus a semantic profile (an LLM fills per-column fields: temporal and spatial flags with resolution, entity type, domain-specific type, function or usage context such as "Aggregation Key", and a 2–3 word topic). Two outputs follow from the same profiles:
    - a **User-Focused Description (UFD)**: readable; temporal extent and resolution, record count, value ranges, possible uses;
    - a **Search-Focused Description (SFD)**: keyword-dense; overview, related topics, concepts and synonyms, applications, additional context.
    - DOC
  - **Models:** GPT-4o-mini and Llama-3.1-8B-Instruct. Baselines: original descriptions, Header+Sample, MVP, ReasTAP, Pneuma, LLM-only (5 sampled rows).
  - **Benchmarks:**
    - ECIR-DDG: 120 queries, 2,417 data.gov CSVs. Original relevance labels had a 9.87% true-positive rate, so relevant sets were supplemented via Google Dataset Search.
    - NTCIR-DDG: 32 queries, 615 CSVs.
  - **Evaluation:**
    - retrieval: NDCG@5/10/15/20 with BM25 and SPLADE;
    - reference-based: METEOR, ROUGE, BERTScore against original descriptions;
    - LLM judge: 0–10 scores for completeness, conciseness and readability, plus pairwise win rates, with cross-model judging to reduce self-bias;
    - human evaluation: 3 annotators, 48 datasets, 192 descriptions, rated 1–10 on completeness, conciseness, readability and faithfulness, z-normalised, with agreement measured by Pearson r.
  - **Results as reported:**
    - BM25 NDCG@20 on ECIR-DDG: original 0.694, AutoDDG-SFD-GPT 0.887 (headline: "up to 30%" improvement).
    - BM25 NDCG@20 on NTCIR-DDG: 0.688 vs 0.705.
    - Human faithfulness: original 5.47±1.65; LLM-only GPT 7.59±1.19; UFD-GPT 9.00±0.89; SFD-GPT 9.09±0.82.
    - LLM-judge completeness (ECIR, GPT): original 4.07, SFD-GPT 8.96.
    - Cost: about $0.003 per dataset with gpt-4o-mini.
    - EMP
  - **Limitations (authors):**
    - Hallucination remains. User evaluation found errors traced to profiler bugs, for example **misidentified temporal coverage or units**.
    - No functional-dependency analysis.
    - Small query sets; English CSVs only.
    - LLM-judge bias; low human agreement on conciseness and readability.
    - EMP/DOC
  - **Applicability:** high. The semantic profile fields map almost directly onto YADA's list (subject, entities, temporal and geographic coverage, units, categories). The SFD vs UFD split matches the "embedding description vs human description" question. Data-driven grounding is the authors' answer to hallucination. Caveat: the domain is standalone CSV datasets with no document context, footnotes or captions. INT
- **Synthetic SQL Column Descriptions and Their Impact on Text-to-SQL Performance** (Wretblad, Holmström, Larsson, et al., Linköping; arXiv 2408.04691, v1 Aug 2024 / v4 Nov 2024; a NeurIPS 2024 virtual page also exists, workshop status unconfirmed). [V] — https://arxiv.org/abs/2408.04691
  - Builds gold column descriptions over BIRD-Bench (ColSQL) by refining LLM output manually, with a taxonomy of how difficult columns are to describe.
  - Models struggled most with **inherently ambiguous columns**, which the authors say still need expert input. EMP
  - Generated descriptions consistently improved text-to-SQL for larger models (GPT-4o, Qwen2 72B, Mixtral 8x22B). EMP
  - **Qwen2 descriptions, judged by annotators to contain superfluous information, outperformed manually curated gold descriptions.** The authors suggest models benefit from more detailed metadata than humans expect. EMP (finding) / HYP (explanation)
  - Per search-result text of one version, the LLM-as-judge did not align well with human evaluation for this task. EMP [V via search snippet]
  - Applicability: shows that "verbose enrichment" can help a downstream machine consumer even when humans rate it as superfluous. This is relevant to YADA's enrichment-vs-faithfulness trade-off. INT
- **TACO: Task-Aware Column Description Generation Using LLMs** (arXiv 2606.21685, 2026). Evaluates column descriptions by retrieval: is the correct column in the top-K? Uses SSCD (Wretblad et al.) as a baseline. DOC [V via search summary only; not read]. — https://arxiv.org/pdf/2606.21685
- **Pneuma** (Balaka, Alexander, Wang, Gong, Krisnadhi, Castro Fernandez; SIGMOD 2025; arXiv 2504.09207).
  - LLM-based table representation that keeps schema and row-level information, for table discovery through hybrid full-text and vector retrieval.
  - Benchmarks simulate discovery workloads on six real-world datasets, and the authors report it outperforms full-text search and RAG baselines. EMP [V abstract]
  - Per search-result text, it uses LLM-written column descriptions, including for abbreviations, and notes that key context often sits in external PDF documentation. DOC [V via search summary]
  - — https://arxiv.org/abs/2504.09207
- **SemTab challenge (Semantic Table Annotation)** (Jiménez-Ruiz et al.; ISWC challenge since 2019). Tasks:
  - CEA (cell to KG entity);
  - CTA (column to the most specific KG type);
  - CPA (column pair to KG property).
  - DOC [V for the task definitions via the CEUR 2024 paper; series origin K] — https://ceur-ws.org/Vol-3889/paper3.pdf
- **Column Type Annotation using ChatGPT** (Korini & Bizer, Univ. Mannheim; arXiv 2306.00745, TaDA@VLDB 2023). Zero-shot and few-shot ChatGPT on a SOTAB subset gave "competitive results" with no or minimal demonstrations. Proposes a two-step pipeline (first predict the table's domain, then the column types) for large label spaces. EMP [V] — https://arxiv.org/abs/2306.00745
  - Follow-up: "Evaluating Knowledge Generation and Self-Refinement Strategies for LLM-based CTA" (arXiv 2503.02718, 2025). [V title only] — https://arxiv.org/abs/2503.02718
  - Other LLM CTA work named in the search results: ArcheType (open-source zero-shot CTA; arXiv 2310.18208) and TableLlama (Llama-7B fine-tuned on tasks including CTA and CPA). Per one search summary, LLMs are applied to CTA much more than CPA. DOC [V titles via search]
- **Table summarisation surveys:** search found 2025 surveys on tabular understanding (arXiv 2508.00217, "Tabular Data Understanding with LLMs") and on table understanding with multimodal LLMs (arXiv 2507.00152). No dedicated survey on table captioning or descriptive table summarisation was found. [V titles only] — https://arxiv.org/html/2508.00217v1 ; https://arxiv.org/html/2507.00152

### Inferences
- INT: The YADA target ("what knowledge is available") sits between three fields that rarely cite each other:
  - NLG table-to-text (verbalising content);
  - data-management dataset and column description (AutoDDG, Pneuma, ColSQL, TACO), which describes what a dataset holds;
  - semantic-web table annotation (SemTab CTA/CPA), which types columns and relations against a KG.

  AutoDDG is the only work found that explicitly combines structural profiling, semantic typing (including temporal and spatial coverage) and description generation for search.
- INT: CTA and CPA give a **closed-vocabulary, checkable** version of "entities, attributes and relationships between dimensions". They could serve as an intermediate structured layer that a natural-language description must then cover. That would make coverage measurable: does the description mention each annotated type and property?
- INT: The ColSQL result (verbose descriptions beat human gold for a model consumer) and the AutoDDG result (keyword-dense SFD beats readable UFD for BM25) both suggest that **embedding-oriented descriptions may benefit from enrichment** (synonyms, related concepts). That enrichment is exactly where unsupported interpretation can creep in. The trade-off is not resolved in the literature. OPEN

### Gaps
- No work found that describes tables **embedded in documents** (PDF reports with captions, footnotes, notation) for discovery. AutoDDG, Pneuma and TARGET all work on standalone tables or CSVs.
- No work found that explicitly evaluates descriptions for **footnotes, special values, notation or qualifications/scope**. OPEN
- TACO and SciTables were not read in full.

---

## Q3. Semantic table retrieval and its use of descriptions or summaries

### Takeaway
Evidence is **mixed and setup-dependent**. In TARGET, LLM summaries generated from the column names and first 10 rows retrieved worse than dense embeddings of the table itself (headers plus up to 100 rows) on QA and fact-verification, and slightly worse on text-to-SQL. AutoDDG's profile-grounded, search-focused descriptions substantially improved BM25 dataset retrieval over original human descriptions. Descriptive titles and metadata matter most for lexical retrievers and when titles are uninformative.

### Cited Findings
- **TARGET: Benchmarking Table Retrieval for Generative Tasks.** Xingyu Ji, Parker Glenn, Aditya G. Parameswaran, Madelon Hulsebos (UC Berkeley, Capital One, CWI); arXiv 2505.11545 (May 2025). [V] — https://arxiv.org/abs/2505.11545 ; https://target-benchmark.github.io/
  - Datasets: OTTQA, FeTaQA (QA); TabFact (fact verification); Spider, BIRD-validation (text-to-SQL).
  - The "LLM summaries" retriever uses GPT-4o-mini to generate a table name and summary from the column names plus the **first 10 rows**. These are embedded with text-embedding-ada-002 and retrieved through LlamaIndex.
  - R@10 as reported, metadata summaries vs dense table embedding (stella):

    | Dataset | Summaries | Dense table |
    |---|---|---|
    | OTTQA | 0.820 | 0.963 |
    | FeTaQA | 0.436 | 0.741 |
    | TabFact | 0.469 | 0.824 |
    | Spider (CR@10) | 0.621 | 0.657 |
    | BIRD | 0.940 | 0.961 |

    EMP
  - Downstream generation was also lower with summaries than with dense table embeddings (e.g. TabFact F1 0.40 vs 0.49). Summary retrieval was slower (OTTQA 0.297 s vs 0.001 s per query). EMP
  - Other findings:
    - Removing titles drops BM25 on OTTQA from 0.967 to 0.592.
    - Column names alone hurt dense retrieval badly on QA (FeTaQA 0.741 to 0.208).
    - Adding more than about 10K GitTables distractors degrades dense retrieval.
    - Authors' summary: descriptive metadata (titles, summaries) is key for lexical retrievers, and generating descriptive titles can help when the originals are non-descriptive (FeTaQA).
    - EMP/HYP
  - **Contradiction to note:** the v1 PDF and project materials describe the summaries as able to "significantly improve retrieval performance", while the reported numbers show them below dense table embeddings everywhere. The improvement holds only relative to lexical baselines. Also, the paper names GPT-4o-mini as the generator in the methods but GPT-4o in the limitations. [V]
  - Limitations: one generator; summaries only from the first 10 rows; no in-table relevance labels.
- **AutoDDG** (see Q2). SFD-GPT improved BM25 NDCG@20 from 0.694 (original descriptions) to 0.887 on ECIR-DDG, and from 0.688 to 0.705 on NTCIR-DDG. EMP [V]
  - INT: this is not a contradiction of TARGET. The baselines differ (human descriptions vs dense table embedding), as do the retrievers (BM25/SPLADE vs dense), the corpora (dataset portals vs QA tables) and the description inputs (full-data profile vs 10 rows). Do not compare across them.
- **UrbanTrace** (arXiv 2607.25124, 2026). Per the search summary, reports that the largest gains in spatial data discovery came from profile-derived AutoDDG descriptions. [V via search summary only] — https://arxiv.org/pdf/2607.25124
- **CRAFT** (arXiv 2505.14984). Enriches table representations with Gemini-1.5-Flash-generated titles and descriptions, and reports better retrieval than sparse, dense and hybrid baselines. [V via search summary only] — https://arxiv.org/abs/2505.14984
- **QGpT** (arXiv 2508.06168). Indexes synthetic questions generated from table portions (Doc2Query-style for tables) instead of describing whole tables. [V via search summary only] — https://arxiv.org/abs/2508.06168
- **CGPT** (arXiv 2601.15849). Uses cluster-guided partial tables with LLM-generated supervision for table retrieval. [V title only] — https://arxiv.org/html/2601.15849
- **Practice:** an Elastic blog describes converting PDF tables into LLM summaries before embedding, with no formal evaluation. DOC — https://www.elastic.co/search-labs/blog/alternative-approach-for-parsing-pdfs-in-rag
- [K] Other benchmarks named in the brief and not re-verified this session: NQ-Tables (Herzig et al. 2021, arXiv 2103.12011), OTT-QA (Chen et al. 2021, arXiv 2010.10439), Open-WikiTable (Kweon et al. 2023, arXiv 2305.07288). Their queries are QA-style, not discovery-style.

### Inferences
- INT: TARGET's negative summary result comes from a weak description generator: 10 rows, a generic summary prompt, and no profiling. It is evidence that **naive summaries lose information that raw-table embeddings keep**, especially cell-level entities needed for QA. It is not evidence against coverage-oriented descriptions. YADA's descriptions are meant for **discovery** ("which table holds X-type knowledge"), which is closer to AutoDDG's dataset-search setting than to TARGET's cell-answer QA setting.
- INT: A design implication, recorded but not deep-dived: descriptions may need to be **complementary to**, not a **replacement for**, a content-level representation (table text or row chunks). TARGET's numbers argue against description-only indexing for fact-seeking queries.

### Gaps
- No study found that measures the retrieval effect of descriptions for **tables inside documents**, or that isolates description-only vs table-only vs both on discovery-style queries. OPEN
- CRAFT, QGpT and UrbanTrace numbers were not verified.

---

## Q4. Evaluation methodologies, and which could be adapted for coverage, faithfulness, unsupported interpretation and enrichment

### Takeaway
Four families exist:
1. **Table-aware overlap** (PARENT);
2. **Entailment or verification against the table** (TabFact/TAPAS-based, NLI, IE-based RG/CS/CO);
3. **Decompose-and-entail** (TabEval: break the reference into atomic statements, score precision and recall by entailment);
4. **Human and LLM-judge rubrics, including span-level error annotation** (Thomson & Reiter; Kasner & Dušek).

Automatic metrics have low correlation with human judgements on long-form table outputs. The most adaptable recipe for YADA is decompose-and-check: a checklist of table facets as the recall side, and atomic description claims checked against the table and context as the precision side.

### Cited Findings
- **PARENT** (Dhingra et al.; ACL 2019; arXiv 1906.01081). Computes n-gram precision and recall against **both the reference and the table**. Precision credits n-grams entailed by the table; recall is against the reference and the table. It was shown to correlate better with human judgements than BLEU on WikiBio when references diverge from the table. PARENT-T, a table-only variant, needs no reference. DOC/EMP [K] — https://arxiv.org/abs/1906.01081
- **ROTOWIRE extractive metrics** (Wiseman et al. 2017): Relation Generation (precision of extracted records against the table), Content Selection (precision and recall of records against the reference), Content Ordering. DOC [K] — https://arxiv.org/abs/1707.08052
- **TabFact / NLI-based fidelity** (TabFact: Chen et al., ICLR 2020, arXiv 1909.02164). Used in LogicNLG as SP-Acc and NLI-Acc, and in QTSumm as TAPAS-Acc. These judge whether a statement is **entailed by the table**. DOC [V for QTSumm TAPAS-Acc; K otherwise]
- **TabEval** ("Is This a Bad Table? A Closer Look at the Evaluation of Table Generation from Text"; Ramu, Garimella, Bandyopadhyay; EMNLP 2024; arXiv 2406.14829). [V] — https://arxiv.org/abs/2406.14829
  - TabUnroll uses chain-of-thought to turn a table (with its caption or description) into **atomic natural-language statements**.
  - Precision is the mean over predicted statements of the maximum entailment against the reference statements; recall is the reverse; F1 is their harmonic mean.
  - Validated on text descriptions for 1,250 Wikipedia tables, with "significantly higher correlations with human ratings" than existing metrics in most scenarios. EMP
  - A follow-up, TabXEval (arXiv 2505.22176), extends this. [V title]
- **Zhao et al. 2023** (EMNLP Industry; arXiv 2305.14987). GPT-4 with chain-of-thought as a **reference-free evaluator** aligned better with human judgements of fluency and faithfulness than prior metrics. Open models (Tulu, LLaMA-2) lagged GPT-4. EMP [V]
- **LFTQA-Eval** (EMNLP 2024; ACL Anthology 2024.emnlp-main.815). 2,988 human annotations of faithfulness and comprehensiveness on QTSumm and FeTaQA LLM outputs. "All the examined automated metrics exhibit low correlations with human judgments." EMP [V via search snippet] — https://aclanthology.org/2024.emnlp-main.815.pdf
- **FACTS** (arXiv 2510.13920, 2025). Human evaluation on 100 QTSumm examples. Automatic metrics mainly capture surface overlap and semantic similarity, not factual correctness. EMP [V via search snippet] — https://arxiv.org/abs/2510.13920
- **Span-level error annotation** (Thomson & Reiter 2020, INLG; a protocol for annotating factual errors in ROTOWIRE-style texts by category: incorrect number, name, word, context, not checkable, other). Kasner & Dušek 2024 adopt it. DOC [K for Thomson & Reiter; V that Kasner & Dušek follow it]
- **Kasner & Dušek 2024**, "Beyond Traditional Benchmarks: Analyzing Behaviors of Open LLMs on Data-to-Text Generation" (ACL 2024; arXiv 2401.10186; v1 title "Beyond Reference-Based Metrics"). [V] — https://arxiv.org/abs/2401.10186
  - Builds Quintd-1: structured records freshly collected from public APIs to avoid contamination.
  - Uses word-level error spans from human annotators and GPT-4 as the judge.
  - Results are in Q5. A 2025 follow-up on LLM span annotation reuses the scheme (arXiv 2504.08697). [V via search snippet]
- **AutoDDG evaluation design** (Q2): retrieval gain, reference-based overlap, LLM-judge completeness and conciseness, and human faithfulness on a 1–10 scale with z-normalisation and cross-model judging. DOC [V]
- **StructText** (VLDB 2025 TaDA workshop; arXiv 2507.21340). An LLM-judge rubric over factuality, hallucination and coherence, plus hybrid checks for numeric and temporal accuracy. The authors note that LLM-as-judge "lack[s] standardized application to table-to-text benchmarks". DOC [V via search snippet] — https://arxiv.org/abs/2507.21340
- **ColSQL** (Q2): an LLM judge aligned poorly with humans on column-description quality (per search snippet). EMP [V snippet]

### Inferences (adaptation for YADA, our interpretation)
- **Semantic coverage (recall):** adapt TabEval's recall side and WebNLG's verbalise-every-input idea. Build a per-table **reference facet checklist** (subject, entity types, attributes and measures, units, temporal coverage, geographic coverage, scope and qualifications, categories, special values and footnotes), annotated by a human or derived from CTA/CPA-style typing plus caption and footnote parsing. Score whether each facet is present and correct in the description, through entailment or an LLM judge per facet. This is a checklist or rubric recall metric. INT
- **Faithfulness (precision):** adapt TabEval's precision side and ROTOWIRE's RG. Decompose the description into atomic claims and verify each against the **table plus its document context** (caption, footnotes, surrounding text). Claims the context does not support count as hallucinations. A TAPAS or TabFact verifier would not suit meta-level claims such as "covers 2010–2020" or "values in thousands"; an LLM or NLI judge with the context would. INT
- **Unsupported interpretation vs enrichment:** add a three-way label per atomic claim:
  - (a) supported by the table or context;
  - (b) enrichment, meaning world-knowledge synonyms or concept expansion that describes but does not assert new facts about the data (e.g. "GDP = gross domestic product");
  - (c) unsupported interpretation, meaning a finding, trend, cause or evaluation.

  Thomson & Reiter's "context" and "not checkable" categories and Kasner & Dušek's span annotations are the precedent for category-level error spans. A "finding vs description" category would be new. INT / OPEN
- **Extrinsic check:** AutoDDG and TARGET style retrieval gain (NDCG/Recall@k for discovery queries) as a downstream validation. Not a substitute for faithfulness: ColSQL shows "superfluous" text can still help a machine consumer. INT
- **Judge validation:** because LFTQA-Eval, ColSQL and FACTS report low metric–human alignment, any LLM judge should be calibrated on a small human-annotated set before use. AutoDDG's cross-model judging (judge model differs from generator) is a documented mitigation. INT/DOC

### Gaps
- No published metric targets "describes contents without asserting findings". The finding-vs-description distinction would need a new rubric. OPEN
- The PARENT, TabFact, WebNLG, ToTTo and Thomson & Reiter details are from prior knowledge [K] and were not re-fetched this session.

---

## Q5. Known failure modes: hallucination rates, numerical errors, over-interpretation

### Takeaway
LLM data-to-text output often contains semantic errors. In Kasner & Dušek's zero-shot setting with 7B open models, 80% of outputs had an error per human annotators (91% per GPT-4). The documented failure modes are numerical and reasoning errors, hallucinated entities or values, misidentified coverage or units, and ambiguity in uninformative headers. Over-interpretation (asserting findings) is the default behaviour encouraged by insight-style benchmarks, but it is rarely measured as a distinct error class.

### Cited Findings
- Kasner & Dušek 2024: Llama 2, Mistral and Zephyr (7B, zero-shot) on Quintd-1. Fluent and coherent output, but **80% of outputs contained a semantic error per human annotators, 91% per GPT-4**. EMP [V] — https://arxiv.org/abs/2401.10186
- AutoDDG: residual hallucinations came from profiler bugs, i.e. **misidentified temporal coverage or units**. LLM-only descriptions without data grounding were rated less faithful by humans (7.59 vs about 9.0 for grounded ones; scale 1–10). EMP [V] — https://arxiv.org/abs/2502.01050
- ColSQL: LLMs struggle most with **inherently ambiguous columns** (uninformative names, coded values). EMP [V] — https://arxiv.org/abs/2408.04691
- Zhao et al. 2023: a significant faithfulness gap between open LLMs (Tulu, LLaMA-2) and GPT-4 on insight and query-based table-to-text. EMP [V] — https://arxiv.org/abs/2305.14987
- SciGen and numericNLG were designed around arithmetic reasoning. Numerical reasoning is the known weak point of table-to-text models. DOC [V via search summary; K for details]
- Search results name "When LLMs Read Tables Carelessly: Measuring and Reducing Data Referencing Errors" (arXiv 2606.32029, 2026) and STAT-TO-TEXT (INLG 2026; faithful quantified statements from statistical tables, i.e. claims that do not over-generalise). [V titles only; not read] — https://arxiv.org/pdf/2606.32029 ; https://aclanthology.org/2026.inlg-long.19.pdf
- TARGET: LLM summaries from only 10 rows lose retrievable content (Q3). This is a coverage failure caused by input truncation. EMP [V]

### Inferences
- INT: For YADA the highest-risk failure modes are likely:
  - over-stated coverage ("covers 2000–2020" inferred from a sample);
  - wrong units or scale (thousands vs units; percent vs percentage points);
  - invented scope (a country or population not stated);
  - leakage of findings or trends into what should be a description;
  - mis-expansion of abbreviations or codes.

  AutoDDG and ColSQL's evidence supports grounding coverage claims in a deterministic profile computed over all rows, not a sample. Captions and footnotes supply scope and units.
- INT: No study found reports a rate of "over-interpretation" (findings asserted where description was requested). It would need YADA's own annotation. OPEN

### Gaps
- No hallucination rates were found for **descriptive (non-findings)** table outputs specifically.
- The 2026 data-referencing-error and STAT-TO-TEXT papers were not read. Their rates are unknown here.
