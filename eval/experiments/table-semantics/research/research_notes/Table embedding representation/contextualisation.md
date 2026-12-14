# Contextualisation of tables and table fragments for embedding-based retrieval

Scope: which context should travel with a table, or with a fragment of one (row, region), when it is embedded, judged by whether natural-language queries can find the table (discoverability), not by QA accuracy. Out of scope: extraction from source formats, descriptor prompt design, and choice of description model.

Evidence labels: **[EMP]** empirically demonstrated · **[PRAC]** established practice · **[REC]** author recommendation · **[HYP]** unvalidated hypothesis · **[OPEN]** open question. **QA-ONLY** marks evaluations that measure only end-to-end QA, not retrieval.

Method note: full texts were read for Herzig et al. 2021 (ar5iv), Wang et al. 2022 (PDF), Zhang & Balog 2018 (PDF), QGpT 2025 (HTML), the 3GPP study (HTML), Polaris 2026 (PDF), OTT-QA (ar5iv), Anthropic Contextual Retrieval, and the metadata-RAG paper 2601.11863. Only the abstract or landing page was read for late chunking, CDE, Kostić et al., Merola & Singh, Open-WikiTable and the placebo-controlled ablation 2610.10170. Those findings are marked as abstract-level.

---

## Q1. Effect on retrieval of each context field (title/caption, headers, row identifiers, document title, section hierarchy, surrounding prose, footnotes, metadata)

### Takeaway
Across Wikipedia-table benchmarks, the page title, section title, caption and headers carry much of the retrieval signal. In NQ-Tables, 71 of 100 sampled questions are matched by the title and headers alone. Even so, no paper I found ablates each field cleanly for a dense table retriever. Evidence that surrounding prose, footnotes, units and page metadata help is thin or negative. In one retrieval-only study, interleaving surrounding text with table chunks *reduced* accuracy. The effect depends strongly on the dataset: titles matter most where queries are written about Wikipedia pages.

### Cited Findings
- **[EMP] Herzig et al. 2021, DTR (NAACL).** The retriever encodes `TAPAS(page_title, flattened table)`. A variant that encodes only the title and headers ("DTR-Schema") reaches test R@1/R@10/R@50 of 34.36/74.24/88.37, against 36.24/76.02/90.25 for the full table, on NQ-Tables (corpus of 169,898 tables). Title and headers therefore recover most of the full-table performance, but table content still adds about 2 points at every cutoff. The paper says the title is useful but has **no title-only ablation**. Its abstract reports R@10 of 72.0→81.1 over a BERT retriever, and EM of 33.8→37.7 is the QA part. — [Herzig et al. 2021, arXiv:2103.12011](https://arxiv.org/abs/2103.12011); [ar5iv](https://ar5iv.arxiv.org/html/2103.12011); [ACL Anthology 2021.naacl-main.43](https://aclanthology.org/2021.naacl-main.43)
- **[EMP] Wang, Jiang, Nyberg & Neubig 2022.** A manual analysis of 100 NQ-Table questions found that 71 need only keyword matching: 18 match the **table title** fully and 53 match the title plus **headers**. The other 29 need simple row/column alignment; for example, 21 need a content cell to be located under its column header. Their linearisation is `[title].[header].[content_1]...[content_n]`. Plain DPR with no table training reaches R@1 of 57.04 against 63.98 for DTR-large. DPR fine-tuned on linearised tables reaches R@1 of 67.91, beating DTR. Explicit structure modules (row/column embeddings, attention masks) gave no significant gain. — [Wang et al. 2022, arXiv:2205.09843](https://arxiv.org/abs/2205.09843)
- **[EMP] Same paper: cell-to-header alignment matters once a model is trained on it.** For fine-tuned DPR-table, shuffling cells **within rows** drops R@1 from 67.91 to 55.18, and shuffling within columns drops it to 58.39. Removing all cell and row delimiters drops it to 56.63. For off-the-shelf DPR the same perturbations change little (R@1 55–58). The authors read this as "preserving semantic type alignment within each column is more important". Implication **[HYP]**: whether structure or header alignment matters depends on whether the encoder was trained on linearised tables. — [arXiv:2205.09843](https://arxiv.org/abs/2205.09843)
- **[EMP] Zhang & Balog 2018 (WWW), ad hoc table retrieval on WikiTables, 60 keyword queries.** Tables are represented by fields: page title, section title, caption, headings, body, plus a "catch-all" field. Baseline features include `qInPgTitle` and `qInTableTitle`, the ratio of query tokens found in the page title and in the caption. Multi-field document ranking beats single-field ranking (NDCG@20 0.5473 vs 0.5254). The learning-to-rank baseline reaches 0.6031, and adding semantic matching (STR) raises it to 0.6825. In STR, the table entities are drawn from the core column plus entities retrieved using the **page title** and the **caption**. Eight of the top ten features by Gini importance are the new semantic features. I could not recover per-field importance from the figure. This is a lexical and entity learning-to-rank system, not a dense embedder. — [Zhang & Balog 2018, arXiv:1802.06159](https://arxiv.org/abs/1802.06159)
- **[EMP] 3GPP telecom specs, retrieval-only (Roychowdhury et al. 2024).** The study ran 16 configurations: whole table vs row chunks, headers repeated per cell or not, pipe vs space separator, and interspersed text included or excluded. Corpus: 392 docs and 21,824 tables. Evaluation: 278 SME questions over 62 tables, top-k accuracy. Embedders: MPNet, MiniLM-L6, bge-large-en, llm-embedder, bge-m3. Findings: **including interspersed text lowered accuracy**, row chunks beat whole-table chunks, and repeating headers helped most models. Exact numbers are only in a bar chart. Captions were not varied. — [arXiv:2408.17008](https://arxiv.org/html/2408.17008v1)
- **[EMP] OTT-QA, Chen et al. 2021 (ICLR).** Tables are split into **row segments**, and each segment carries the headers, page title, section title, section text, and global max/min tokens. Title and section title are prefixed. This raises the candidate pool from about 400K tables to about 5M segments. There is **no ablation** of the context fields or of segment granularity. Retrieval HITS@4K: dense fusion retrieval 52.4% vs dense iterative 27.2%, sparse fusion 48.1%. Fusion means grouping a table segment with its linked passages. The headline result is **QA-ONLY**: EM rises from under 10% to over 27%. — [Chen et al. 2021, arXiv:2010.10439](https://arxiv.org/abs/2010.10439); [ar5iv](https://ar5iv.labs.arxiv.org/html/2010.10439)
- **[EMP] QGpT 2025, title ablation for question-augmented tables (OTT-QA, BGE-m3).** Generating questions with the table title raised the average recall from 71.80 to 78.69. Without titles it fell slightly to 71.23. Retrieval-only (Recall@k). — [Liang, Chang & Fan 2025, arXiv:2508.06168](https://arxiv.org/html/2508.06168v1)
- **[EMP] Polaris 2026, keyword (BM25) search over tables, six datasets.** In a multi-field ablation, removing the **table context field** (for example page-level metadata) "substantially hurts WTR, where the page-level metadata provides important topical signals". Expanding cryptic table and column names into full phrases improved LTER (+21.2% at @5), AW (+5.4%), Arctic (+6.6%) and WTR (+8.0%). The benefit was small on ECIR and WikiTables, which "rely on external context rather than table names". This is BM25, not dense retrieval. — [Cai, Phan & Doan 2026, arXiv:2608.17171](https://arxiv.org/abs/2608.17171)
- **[EMP] Document-level metadata prefix in SEC 10-K RAG (not table-specific).** The corpus is 25 10-K filings from five companies, 4,490 chunks of 350 tokens. Prefixing a key-value metadata header (company, form, section, fiscal year, and so on) before embedding raised Context@5 from 33.33 to 55.00 with text-embedding-3-small. With bge-m3 it rose from 26.67 to 61.67 (General query set). Removing company and year hurt both document-level and chunk-level hits. Removing **section** hurt chunk-level hits only modestly and left document-level hits unchanged. — [Yousuf et al. 2026, arXiv:2601.11863](https://arxiv.org/html/2601.11863)
- **[EMP] Heading paths with a placebo control (abstract-level, not table-specific).** Real heading paths beat placebo heading paths (shuffled across documents) by +0.010 cov-nDCG@10 on Wikipedia and +0.016 on QASPER. They beat contextualised fixed windows by +0.022 and +0.012. The effects are small (dz 0.06–0.11) but Holm-significant. Naive two-stage section-then-chunk retrieval *hurt* (−0.033 and −0.015). — [Kuehlkamp et al. 2026, arXiv:2610.10170](https://arxiv.org/abs/2610.10170)
- **[EMP] Open-WikiTable 2023.** The authors rewrote questions to be decontextualised, so that each carries enough context (page or section topic) to identify the table. They report this improved table retrieval in all their experiments, so the *query* side lacked context. A plain BERT encoder beat TAPAS for retrieval. — [Kweon et al. 2023, arXiv:2305.07288](https://arxiv.org/abs/2305.07288); Birdie notes that Open-WikiTable queries embed page title, section title and caption details, which makes lexical retrieval easier — [arXiv:2504.21282](https://arxiv.org/pdf/2504.21282)
- **[EMP] Kostić et al. 2021 (abstract-level).** Separate encoders for questions, texts and tables (tri-encoder) beat a shared text/table encoder on a multimodal NQ, HybridQA and OTT-QA set. I did not see a context-field ablation. — [arXiv:2108.04049](https://arxiv.org/abs/2108.04049)
- **[PRAC] NQ-Tables and DTR use the page title with the table.** OTT-QA uses page title, section title and section text. WikiTables (Zhang & Balog) uses page title, section title and caption fields. These are de facto defaults of the benchmarks, not ablated choices. — sources above.

### Inferences
- [HYP] On Wikipedia-derived benchmarks, the title and headers act as a compact "aboutness" key. Their large share of the retrieval signal may partly reflect how the queries were written (NQ questions about Wikipedia pages; Open-WikiTable decontextualised questions that reuse title and caption words). Transfer to enterprise or PDF documents, whose titles are less descriptive, is not established.
- [HYP] Fields that disambiguate *between documents* (company, year, page title) give the largest gains. Section headings give smaller gains, which fits the 10-K result and the small placebo-controlled heading-path effect.
- [OPEN] Units, notation, footnotes and row identifiers: I found no retrieval-only ablation for any of these.

### Gaps
- No clean per-field ablation (title only, caption only, section path only, headers only) for a modern general-purpose dense embedder on table retrieval.
- Feature-importance values for the individual fields in Zhang & Balog are in a figure I could not read.
- Footnotes, units, notation and page numbers have no evidence either way.
- The serialisation template for Open-WikiTable's corpus (IBM's HF release has linearised, markdown and structure formats) was not verified — [HF dataset](https://huggingface.co/datasets/ibm-research/OpenWikiTablesRetrieval/blob/main/README.md).

---

## Q2. Is a row or region embedded without its headers a meaningful retrieval representation? (header repetition, "header: value", contextual prefixes)

### Takeaway
Direct evidence is limited but leans one way. Repeating headers with each cell or row helped retrieval for most embedders in the one retrieval-only study that tested it. Row chunks beat whole-table chunks there. The largest benchmark that indexes rows (OTT-QA) always attaches headers and titles to each row. I found no study that embeds rows *without* headers as a controlled condition and measures discoverability.

### Cited Findings
- **[EMP]** In the 3GPP study, **repeating column headers per cell** improved top-5 retrieval accuracy for most of the five embedders, and **row-level chunks beat whole-table chunks**. Retrieval-only. Numbers are in charts only, and the improvement was not uniform across models. — [arXiv:2408.17008](https://arxiv.org/html/2408.17008v1)
- **[PRAC]** OTT-QA's retriever never indexes a bare row. Each segment carries headers, page title, section title and section text. — [ar5iv 2010.10439](https://ar5iv.labs.arxiv.org/html/2010.10439)
- **[EMP]** Breaking the cell–header alignment by shuffling within rows cuts R@1 of a table-fine-tuned DPR from 67.91 to 55.18. A trained retriever uses the pairing of values with their headers. — [arXiv:2205.09843](https://arxiv.org/abs/2205.09843)
- **[EMP] Per-row header repetition helps reading but costs context length (QA side).** A 2026 multimodal multi-turn table QA paper reports that repeating column names in each row helped the model read rows independently, at the cost of a longer context. Search-snippet level, not verified, and **QA-ONLY**. — [arXiv:2604.03393](https://arxiv.org/pdf/2604.03393)
- **[EMP]** Serialisation format alone changes retriever embeddings for the *same* table across dense, sparse and reasoning retrievers; the authors propose a geometric correction. Abstract and snippet level only. — [arXiv:2604.24040](https://arxiv.org/abs/2604.24040)
- **[EMP] Partial tables vs full tables (QGpT).** Embedding the title plus the top 10 rows as markdown matched a 1K-token truncation and **outperformed full tables** (up to about 8K tokens). For Jina-ColBERT-v2 the average was 64.96 for top-10 rows vs 57.68 for the full table. A small, header-bearing excerpt was therefore a better retrieval key than the whole table. — [arXiv:2508.06168](https://arxiv.org/html/2508.06168v1)
- **[EMP] Contextual prefixes on generic chunks (Anthropic).** Prepending a 50–100-token LLM-written, chunk-specific context cut the top-20 retrieval failure rate from 5.7% to 3.7% (−35%) with contextual embeddings. Adding contextual BM25 brought it to 2.9% (−49%), and reranking to 1.9% (−67%). Corpora were codebases, fiction, arXiv and science papers, not tables. Gemini and Voyage embedders gained most. "Generic summaries" (not chunk-specific) gave limited gains. This is a vendor evaluation. — [Anthropic, "Contextual Retrieval" 2024](https://www.anthropic.com/engineering/contextual-retrieval)
- **[EMP, abstract-level] Late chunking.** The whole long text is embedded first, then pooled per chunk, so each chunk embedding includes the surrounding context without any prepended text. The authors claim "superior results across various retrieval tasks" with no extra training. I did not obtain the quantitative results. — [Günther et al. 2024, arXiv:2409.04701](https://arxiv.org/abs/2409.04701)
- **[EMP, abstract-level]** Merola & Singh (ECIR 2025 workshop) compared late chunking and contextual retrieval. Contextual retrieval preserves semantic coherence better but costs more compute. Late chunking is cheaper but "tends to sacrifice relevance and completeness". — [arXiv:2504.19754](https://arxiv.org/abs/2504.19754)
- **[EMP, abstract-level]** Contextual Document Embeddings condition a document's embedding on its corpus neighbours. Gains are "especially pronounced out-of-domain". Tables were not tested. — [Morris & Rush 2024, arXiv:2410.02525](https://arxiv.org/abs/2410.02525)

### Inferences
- [HYP] A bare row such as `"2019 | 4.2 | 17%"` has almost no lexical or semantic anchor for a natural-language query. The positive header-repetition result, and OTT-QA's design choice, fit the view that headers (and probably the title) are what make a fragment findable. This is inferred, not measured as a "bare row" condition.
- [HYP] Late chunking is a non-textual alternative to repeating headers, because it pools token states that attended to the headers. Whether this works for tables (with long numeric runs and long-context embedders) is untested in the literature I found.

### Gaps
- No controlled retrieval comparison of a bare row, a "header: value" row, and a row with a title and section prefix on a public table benchmark with modern embedders.
- No evidence on hierarchical (multi-level) header paths specifically.
- Docling and Unstructured contextualised chunk serialisers (heading-path prefixes, triplet "row, column = value" table serialisation) are documented practices, but I did not fetch their docs in this pass and found no evaluation of them. Treat as **[PRAC], unverified here**.
- A practitioner blog advocates prepending the heading path and document title instead of an LLM context, with no benchmark — [dev.to](https://dev.to/kartikeyraj/free-contextual-chunk-headers-heading-aware-chunking-for-hybrid-retrieval-560) **[REC]**.

---

## Q3. LLM-generated enrichment (descriptions, summaries, synthetic questions, doc2query/HyDE-style): do the gains show up in retrieval or only in QA?

### Takeaway
Retrieval-only gains are demonstrated for generated questions attached to partial tables (QGpT) and for retrieval-optimised table descriptions (Polaris, BM25). The gains are modest and inconsistent across datasets and retrievers. Generic, fluency-oriented descriptions are explicitly reported as weaker. Questions-only representations can beat the raw partial table for some embedders.

### Cited Findings
- **[EMP] QGpT (TRL workshop 2025), retrieval-only (Recall@k).** LLaMA-3.1-8B generates at least ⌈|headers|/2⌉ questions from the title plus the top 10 rows. The questions are embedded together with the partial table. Datasets: OTT-QA, FeTaQA, E2E-WTQ, MiMoTable-EN; MMQA for multi-table. Retrievers: BGE-m3 and Jina-ColBERT-v2.
  - On MiMoTable, BGE-m3 R@10 rose from 75.27 to 80.80 and Jina-ColBERT from 81.97 to 83.26.
  - On OTT-QA, BGE-m3 R@10 rose only from 86.04 to 86.68, and R@1 *dropped* from 52.17 to 51.45.
  - On MiMoTable, questions alone beat the partial table for BGE-m3 (average 66.06 vs 62.19).
  - For Jina-ColBERT, QGpT (73.88) was slightly *below* partial table plus description (74.95).
  - Gains were largest on long, complex tables. — [arXiv:2508.06168](https://arxiv.org/html/2508.06168v1); [ACL Anthology 2025.trl-1.19](https://aclanthology.org/2025.trl-1.19)
- **[EMP] CGPT (2026), retrieval-only.** It criticises QGpT's first-rows sampling, which misses later content. It uses clustering-guided partial tables and LLM-generated queries as contrastive *training* signal for the embedder, reporting an average R@1 gain of 16.54% over QGpT on four benchmarks. This is fine-tuning, not pure index enrichment. — [arXiv:2601.15849](https://arxiv.org/html/2601.15849v1)
- **[EMP] Polaris (2026), BM25 keyword search over tables, six datasets.** The authors argue that LLM descriptions are "typically optimized for fluency rather than retrieval". Retrieval feedback with DPO beat AutoDDG, for example NDCG@100 on LTER 0.356→0.515 and NDCG@5 on AW 0.555→0.731. The two tied on WikiTables. Polaris descriptions were 47–59% shorter than AutoDDG's.
  - DPO **hurt** on ECIR (.495 vs .570 at @5), which the authors attribute to a high density of relevant tables.
  - A description used alone was "not perfect". Combining it with name expansions and table context beat description-only on five of six datasets, and the description remained the most important field. — [arXiv:2608.17171](https://arxiv.org/abs/2608.17171)
- **[EMP, abstract-level] AutoDDG.** LLM dataset descriptions "significantly improve" dataset retrieval in a search engine. — [arXiv:2502.01050](https://arxiv.org/html/2502.01050v3)
- **[EMP, snippet-level] CORE-T (text-to-SQL table retrieval).** An LLM-generated purpose description per table is added before embedding. Reported gains are in table-selection F1 (up to +22.7) and up to 42% fewer retrieved tables. The authors note dense retrieval already has high recall but returns many distractors, so the gains are in **precision and selection, not recall**. — [arXiv:2601.13111](https://arxiv.org/html/2601.13111)
- **[EMP] Generic vs specific context (Anthropic).** "Adding generic document summaries" gave limited gains, while chunk-specific context gave the reported −35% to −49% failure reduction. — [Anthropic 2024](https://www.anthropic.com/engineering/contextual-retrieval)

### Inferences
- [HYP] Enrichment helps most where raw table text is poor lexical or semantic material: long or complex tables, cryptic names (MiMoTable, LTER, AW). It helps least where titles are already descriptive (OTT-QA, WikiTables).
- [HYP] Generated questions and descriptions shift the representation towards "query space", an asymmetric match similar to doc2query. That none of the studies varies the embedder family widely suggests the effect may depend on the model.

### Gaps
- TableRAG-style schema and cell summaries, and HyDE for tables: not verified in this pass. TableRAG evaluates mainly QA within a single large table, which is **QA-ONLY** with respect to discoverability (from memory, unverified).
- No head-to-head comparison of deterministic context (title, section, headers) against LLM description against both, on the same dense embedder and a table benchmark.

---

## Q4. Can excessive or shared context hurt retrieval (dilution, drift, near-duplicate tables, long prefixes)?

### Takeaway
Yes, in several retrieval-only results: full tables underperform short excerpts, interleaved prose lowers table retrieval, naive hierarchical retrieval hurts, and DPO-tuned descriptions hurt on dense-relevance data. Evidence on near-duplicate confusion among sibling tables that share document context is essentially absent from controlled studies. It remains an open, important question.

### Cited Findings
- **[EMP] Length dilution (QGpT, Table 1).** Full tables (about 8K tokens) and longer truncations (2K, 5K) often scored below the top-10 rows. Jina-ColBERT-v2 English average: 57.68 for the full table vs 64.96 for top-10 rows. — [arXiv:2508.06168](https://arxiv.org/html/2508.06168v1)
- **[EMP] Interspersed prose hurts.** In the 3GPP study, including surrounding text in table chunks lowered top-5 accuracy. — [arXiv:2408.17008](https://arxiv.org/html/2408.17008v1)
- **[EMP] Distractors and precision.** CORE-T reports that dense retrieval returns many distractor tables despite high recall. — [arXiv:2601.13111](https://arxiv.org/html/2601.13111). OTT-QA's error analysis names "distraction" errors from fused blocks — [ar5iv 2010.10439](https://ar5iv.labs.arxiv.org/html/2010.10439).
- **[EMP] Prepended text shifts embeddings regardless of content.** The placebo-controlled study shows that real headings beat shuffled ones by only +0.010/+0.016 cov-nDCG@10. Much of any gain from "adding a prefix" could therefore be non-specific, and the specific benefit is small. — [arXiv:2610.10170](https://arxiv.org/abs/2610.10170)
- **[EMP] Near-duplicates are handled by benchmark construction, not studied.** NQ-Tables merges near-duplicate tables across page versions (unigram cosine > 0.91, ≤2 rows difference, same column count) to avoid scoring artefacts. Benchmarks treat near-duplicates as noise to remove, while real documents often contain many similar tables. — [ar5iv 2103.12011](https://ar5iv.arxiv.org/html/2103.12011)
- **[EMP] Shared document metadata separates documents but not siblings.** In the 10-K study, the metadata prefix raised the cosine-similarity margin between same-company-and-year pairs and all others: mean margin 0.054→~0.15, AUC 0.63→0.94. By construction this makes chunks *within* the same filing more alike. Same-company, different-year confusion was not tested separately. — [arXiv:2601.11863](https://arxiv.org/html/2601.11863)
- **[EMP, unverified attribution]** A search summary cited a 2026 paper as finding that Anthropic-style contextualisation helps in-corpus retrieval but **hurts in-document retrieval**, with only marginal gains in independent evaluation. I could not confirm which paper this was (possibly [arXiv:2601.05265](https://arxiv.org/pdf/2601.05265)). Treat as unverified.
- **[EMP] Naive section-first hierarchical retrieval hurts** (−0.033/−0.015 cov-nDCG@10), attributed to first-stage section recall. — [arXiv:2610.10170](https://arxiv.org/abs/2610.10170)
- **[REC] Anthropic** notes that more retrieved chunks (top-20 vs top-10 or top-5) helped, but "too much information can distract the model" at the generation stage. That caution concerns generation, not the embedding. — [Anthropic 2024](https://www.anthropic.com/engineering/contextual-retrieval)

### Inferences
- [HYP] Context shared verbatim across sibling tables (same document title, section path, long prose prefix) makes their embeddings converge, raising the risk of confusing similar tables (hubness). The discriminating fields (caption, headers, distinctive row labels) then carry relatively less weight. This follows from the 10-K margin result and from how mean pooling works, but no table study measures it.
- [HYP] Long LLM descriptions may dilute retrieval as much as long raw tables do; Polaris's better, shorter descriptions hint at this. Length was not isolated as a causal variable.

### Gaps
- No controlled study of retrieval among many structurally similar tables from one document (for example, a quarterly table per year) under different amounts of shared context.
- No study of prefix length vs dense retrieval effectiveness specifically for tables.
- No measurement of hubness in table embedding spaces.

---

## Q5. Dependence on embedding model, dataset, table type and objective

### Takeaway
Every effect above depends on the model and the dataset. Wikipedia benchmarks favour titles and headers. Long, complex or cryptically named tables benefit most from enrichment. Fine-tuned retrievers are more sensitive to structure and serialisation than off-the-shelf ones. Several of the most-cited numbers are QA (OTT-QA EM, DTR EM) rather than discoverability.

### Cited Findings
- **[EMP]** Off-the-shelf DPR is insensitive to shuffling and delimiters (R@1 about 55–58). After fine-tuning on linearised tables it becomes sensitive (R@1 67.91→55.18 when rows are shuffled). — [arXiv:2205.09843](https://arxiv.org/abs/2205.09843)
- **[EMP]** QGpT gains vary by dataset (MiMoTable large, OTT-QA near zero or negative at R@1) and by retriever (BGE-m3 vs ColBERT rankings flip between representations). — [arXiv:2508.06168](https://arxiv.org/html/2508.06168v1)
- **[EMP]** Anthropic reports that some embedders benefit more (Gemini, Voyage), though all combinations tested improved. — [Anthropic 2024](https://www.anthropic.com/engineering/contextual-retrieval)
- **[EMP]** The 10-K metadata prefix gave similar Context@5 gains for text-embedding-3-small and bge-m3. At the document (Title@5) level, bge-m3 was already at 93–95 without metadata, while OpenAI went 78→83 (General) and 75→93 (Deeper). — [arXiv:2601.11863](https://arxiv.org/html/2601.11863)
- **[EMP]** Polaris: name expansion helps data-lake and government tables with cryptic names (LTER, AW, Arctic) but adds little on WikiTables and ECIR, which rely on external page context. Table context matters most for Web data (WTR). — [arXiv:2608.17171](https://arxiv.org/abs/2608.17171)
- **[EMP]** In the 3GPP study, the header-repetition benefit held for "most" but not all of the five embedders, and the separator effect was inconsistent. — [arXiv:2408.17008](https://arxiv.org/html/2408.17008v1)
- **QA-ONLY flags:** OTT-QA headline EM (<10%→>27%) — [arXiv:2010.10439](https://arxiv.org/abs/2010.10439). DTR end-to-end EM 33.8→37.7, though DTR also reports retrieval recall — [arXiv:2103.12011](https://arxiv.org/abs/2103.12011). The multimodal per-row header repetition finding — [arXiv:2604.03393](https://arxiv.org/pdf/2604.03393).

### Inferences
- [HYP] Query style is a confound. Keyword queries (WikiTables, Polaris benchmarks) and NQ-style questions about a page (NQ-Tables, OTT-QA) reward different context fields, and conclusions should not move across query styles without checking.
- [OPEN] Whether conclusions drawn from Wikipedia HTML tables hold for tables in PDF reports (multi-level headers, footnotes, units, many sibling tables per document).

### Gaps
- No multi-embedder sweep (for example, five or more modern embedders) of context-field ablations on table retrieval.
- I found no table retrieval benchmark built from PDF or enterprise documents with discoverability-style queries and per-field ablations. The 3GPP study comes closest, but its data are not public in the material I saw.
