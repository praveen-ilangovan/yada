# Table representation as embedding input for retrieval, and whether embedding models capture table structure

Scope: table discoverability through natural-language queries (retrieval). Table QA, extraction and OCR are out of scope. Every finding carries one evidence label: **[EMPIRICAL]** empirically demonstrated, **[PRACTICE]** established practice, **[AUTHOR-REC]** author recommendation, **[HYPOTHESIS]** unvalidated hypothesis, **[OPEN]** open question. Each finding also notes what it depends on: model (M), dataset (D), table type (T) and objective (O).

Naming correction to the brief: the 2022 paper "Table Retrieval May Not Necessitate Table-specific Model Design" is by **Zhiruo Wang, Zhengbao Jiang, Eric Nyberg and Graham Neubig** (CMU, arXiv 2205.09843). It is not by "Chen et al.". The paper by Chen et al. is the ACL 2024 "Is Table Retrieval a Solved Problem?" (Peter Baile Chen, Yi Zhang, Dan Roth).

Method note: I read the full text of Wang et al. 2022, TARGET (Ji et al. 2025), the TaDA 2026 budget-aware paper (Kang et al.) and TEmBed-T (HTML). I read Observatory (Cong et al.) in its HTML form, and DTR, GTR, EnrichIndex, QGpT and the "Platonic representation" paper at abstract level. Classic table encoders (TAPAS, TaBERT, TURL, TUTA, TABBIE, HyTrel, StructLM), RobuT and Sui et al. are cited from their primary arXiv records. I did not re-read their full text in this session, so these notes only give the claims that are well known from their abstracts.

---

## Q1. Which representations are used as embedding input, and what does each keep or lose (headers, spans, hierarchy, empty cells, units, footnotes, token cost)?

### Takeaway
In retrieval research the most common inputs are (a) a delimited row-wise linearisation ("title . header | … . row | …"), (b) Markdown, often truncated to the first N rows, (c) row-level "column is value" sentences, (d) LLM-generated metadata, summaries or synthetic questions used as a proxy for the table, and (e) structure-specific encodings (row/column position embeddings, structure-aware attention, graphs or hypergraphs). Retrieval papers almost never measure what each format preserves, such as merged cells, hierarchy, footnotes or units. That analysis exists mainly as design rationale in encoder papers.

### Cited Findings

**Flat, delimited row-wise linearisation (title + header + rows)**
- Wang et al. 2022 linearise as `[title].[header].[content_1]. … .[content_n]`. A period separates rows and a "|" separates cells. Long tables are cut to the first rows that fit DPR's roughly 100-word training window, even though BERT accepts 512 tokens. The truncation discards every later row. **[PRACTICE]** (M: DPR/BERT; D: NQ-tables) — [Wang, Jiang, Nyberg, Neubig 2022, arXiv 2205.09843](https://arxiv.org/abs/2205.09843)
- Header–cell association in this format is implicit. Only token order and delimiters convey it, and the paper's ablations show the delimiters carry measurable signal (see Q2). **[EMPIRICAL]** (M: fine-tuned DPR; D: NQ-tables) — [Wang et al. 2022](https://arxiv.org/abs/2205.09843)

**Row-wise vs column-wise serialisation inside table encoders**
- TURL, TAPAS and TaBERT serialise row-wise. DODUO serialises column-wise with one [CLS] per column. Vanilla LMs (BERT, RoBERTa, T5) have no native table format. Observatory keeps all columns and as many rows as fit in 512 tokens, found by binary search. **[PRACTICE]** — [Cong, Hulsebos, Sun, Groth, Jagadish, "Observatory", PVLDB 17 (2024), arXiv 2310.07736](https://arxiv.org/abs/2310.07736)

**Markdown**
- TARGET's "Dense Table Embedding" baseline serialises tables as Markdown in two variants, headers only or headers plus 100 rows, and embeds them with text-embedding-3-small, stella_en_400M_v5 or multilingual-e5-large-instruct. **[PRACTICE]** — [Ji, Glenn, Parameswaran, Hulsebos, "TARGET", arXiv 2505.11545 (2025)](https://arxiv.org/abs/2505.11545)
- Kang et al. (VLDB 2026 TaDA workshop) take Markdown with up to 100 sampled rows as the default, "following the Dense Table Embedding baseline from TARGET". **[PRACTICE]** — [Kang et al., "Towards Budget-Aware Dense Retrieval for Tables", TaDA@VLDB 2026](https://tabular-data-analysis.github.io/tada2026/papers/TaDA26_14.pdf)
- CORE-T (2026, text-to-SQL table retrieval) serialises each table as a Markdown header, an alignment row and 5 sampled rows, embedded with UAE-Large-V1. Source: search snippet only, full text not read. **[PRACTICE]** — [CORE-T, arXiv 2601.13111](https://arxiv.org/abs/2601.13111)

**CSV vs Markdown**
- TEmBed-T compares Markdown and CSV for MiniLM, Granite-R2 and GritLM. It notes that with headers only, the two formats are nearly identical. See Q2 for the numbers. **[EMPIRICAL]** — [Poostforoushan, Vogel, Binnig, "TEmBed-T", TaDA@VLDB 2026, arXiv 2607.24130](https://arxiv.org/abs/2607.24130)

**Key-value / "column is value" row sentences (templated natural-language linearisation)**
- TARGET's "Dense Row-level Embedding" turns each row into "[column] is [value]" sentences and embeds each row separately with stella_en_400M_v5. It was not run on BIRD because the tables are too large, so the cost is one vector per row. **[PRACTICE]** — [TARGET](https://arxiv.org/abs/2505.11545)
- Verbalising tables into fluent text (a data-to-text verbaliser) so they can be retrieved alongside passages is the approach of UDT-QA. The authors report large gains over text-only baselines for open-domain QA. In the sources I read, the gains are stated mostly as end-to-end QA results, and I did not obtain a retrieval-only number. **[EMPIRICAL for QA; retrieval-only numbers not obtained]** — [Ma et al., "Open Domain QA with A Unified Knowledge Interface", ACL 2022, arXiv 2110.08417](https://arxiv.org/abs/2110.08417)

**LLM-generated metadata or summaries as a retrieval proxy**
- TARGET's "Dense Metadata Embedding" has GPT-4o-mini write a table name and summary from the column names and the first 10 rows. Only the summary is embedded (text-embedding-ada-002). **[PRACTICE]** — [TARGET](https://arxiv.org/abs/2505.11545)
- EnrichIndex has an LLM enrich passages and tables in one offline pass. It reports average gains of +11.7 recall@10 and +10.6 NDCG@10 across five passage-and-table tasks, and 293.3x fewer online LLM tokens than online LLM re-ranking. A secondary search summary said an LLM table summary was the strongest single table enrichment (+5.77 R@10, +5.10 NDCG@10). I could not verify that table-specific figure against the paper. **[EMPIRICAL (aggregate); table-specific numbers unverified]** — [Chen, Wolfson, Cafarella, Roth, "EnrichIndex", arXiv 2504.03598 (2025)](https://arxiv.org/abs/2504.03598)
- QGpT has an LLM generate synthetic questions from partial table segments and embeds each question together with its segment. The authors report significant retrieval gains for dense and late-interaction retrievers. The abstract gives no numbers. **[EMPIRICAL per authors; numbers not obtained]** — [Liang, Chang, Fan, "Improving Table Retrieval with Question Generation from Partial Tables", TRL@ACL 2025, arXiv 2508.06168](https://arxiv.org/abs/2508.06168)
- Pneuma uses an LLM to generate schema summaries and row summaries for both full-text and vector indexes. The cost is LLM inference at ingestion, one call per column (search summary). **[PRACTICE]** — [Pneuma, arXiv 2504.09207](https://arxiv.org/abs/2504.09207)

**Structure-specific encodings**
- DTR (Herzig et al. 2021) extends a BERT bi-encoder with a separate segment for title and table, cell-wise reset positions, row index, column index and numeric rank embeddings (from TAPAS). It adds TAPAS MLM pre-training and Inverse Cloze Task pre-training on Wikipedia tables, then mined hard negatives. **[PRACTICE]** — [Herzig, Müller, Krichene, Eisenschlos, NAACL 2021, arXiv 2103.12011](https://arxiv.org/abs/2103.12011); embedding table reproduced in [Wang et al. 2022](https://arxiv.org/abs/2205.09843)
- Wang et al. 2022 group the explicit structure methods in prior work into three families: (1) auxiliary row/column embeddings (TAPAS, MATE, TUTA, TABBIE), (2) hard structure-aware attention masks (TURL, SAT, ETC, DoT, MATE, TUTA), and (3) soft relation-based attention bias (RAT-SQL, TableFormer). **[PRACTICE]** — [Wang et al. 2022](https://arxiv.org/abs/2205.09843)
- GTR represents each table as a multi-granular graph of cell, row and column nodes, encoded with a Graph Transformer and a graph-context-matching pre-training task. The design is explicitly motivated by complex layouts such as nested headers. **[PRACTICE / design rationale]** — [Wang, Sun, Chen, Pujara, Szekely, "Retrieving Complex Tables with Multi-Granular Graph Representation Learning", SIGIR 2021, arXiv 2105.01736](https://arxiv.org/abs/2105.01736)
- TUTA encodes hierarchical (bi-dimensional) headers with tree-based positional encodings and tree-attention. Its evaluations are cell-type and table-type classification, not retrieval. **[PRACTICE; no retrieval evidence]** — [Wang et al., "TUTA", KDD 2021, arXiv 2010.12537](https://arxiv.org/abs/2010.12537)
- HyTrel represents a table as a hypergraph with cells as nodes and rows, columns and the table as hyperedges, so that it is invariant to row and column permutation by construction. **[PRACTICE]** — [Chen et al., "HyTrel", NeurIPS 2023, arXiv 2307.08623](https://arxiv.org/abs/2307.08623)
- Other table encoders and generalist models: TAPAS ([Herzig et al., ACL 2020, arXiv 2004.02349](https://arxiv.org/abs/2004.02349)), TaBERT, which encodes the NL utterance with content snapshot rows ([Yin et al., ACL 2020, arXiv 2005.08314](https://arxiv.org/abs/2005.08314)), TURL, with structure-aware visibility masks ([Deng et al., PVLDB 2021, arXiv 2006.14806](https://arxiv.org/abs/2006.14806)), TABBIE, which has separate row and column transformers ([Iida et al., NAACL 2021, arXiv 2105.02584](https://arxiv.org/abs/2105.02584)), and StructLM, an instruction-tuned LLM for structured knowledge grounding ([Zhuang et al., 2024, arXiv 2402.16671](https://arxiv.org/abs/2402.16671)). None is primarily a dense retriever. **[PRACTICE]**

**Token cost**
- Kang et al. measure indexing time for 8 MTEB embedders under one fixed Markdown serialisation with up to 100 rows. For example, MiniLM takes 762 s for R@10 0.255 on FeTaQA, while STELLA (400M) takes 2,931 s for R@10 0.616. Qwen3-Embedding-0.6B, with a 22K-token context, recalls less than STELLA (512-token context) on FeTaQA (0.440 vs 0.616) and OTT-QA (0.515 vs 0.765). The authors conclude that "larger context length does not appear to help recall while it hurts runtime". **[EMPIRICAL]** (M; D: TARGET + NQTables distractors) — [Kang et al. 2026](https://tabular-data-analysis.github.io/tada2026/papers/TaDA26_14.pdf)
- Per-row embedding was infeasible on BIRD because of table size (TARGET). **[EMPIRICAL / practical]** — [TARGET](https://arxiv.org/abs/2505.11545)

### Inferences
- In every flat text format (linearised, Markdown, CSV), a cell is linked to its header only by position or adjacency. That link weakens as tables get wider and as rows are truncated or sampled. Row-level "column is value" sentences make the header–value binding explicit, but multiply the number of vectors.
- None of the retrieval studies I read reports how merged cells, multi-row headers, footnotes, units or empty cells are serialised, or whether that choice changes retrieval. The hierarchical-header handling I found (TUTA, GTR) is a design rationale inside structure-specific models.
- LLM summaries and questions replace the structure problem with a text-generation problem. What they preserve depends on what the LLM saw (for example, the first 10 rows in TARGET) and on what it chose to say.

### Gaps
- I found no controlled retrieval study that isolates hierarchical or merged headers, multi-paragraph cells, units or footnotes as a variable in the serialisation used for dense retrieval.
- I found no comparison of JSON or HTML against Markdown or CSV with token counts for retrieval specifically. A 2026 Freiburg master's thesis reportedly compares HTML, Markdown, plaintext and RDF triples for BM25 and dense retrieval, with plaintext better for dense retrieval (search snippet only). Its PDF could not be parsed here, so treat this as unverified and low-authority (thesis) — [Marlarvizhi 2026 thesis, Univ. Freiburg](https://ad-publications.informatik.uni-freiburg.de/theses/Master_Shantini_Marlarvizhi_2026.pdf).
- Sui et al. ("Table Meets LLM", WSDM 2024, [arXiv 2305.13062](https://arxiv.org/abs/2305.13062)) compare input formats (HTML, Markdown, JSON, NL with separators and others) for LLM structural-understanding and QA tasks. That is not retrieval, and I did not re-verify their per-format numbers in this session.

---

## Q2. Comparative retrieval evidence across representations (what is measured as retrieval and what as QA)

### Takeaway
On Wikipedia-style relational tables, a properly fine-tuned generic text bi-encoder over a delimited linearisation matches or beats a table-specific retriever (DTR), and adding explicit structure modules on top gives no gain (NQ-tables, retrieval accuracy@k). In the LLM-embedder era (TARGET), including row content matters a great deal on QA-style datasets but little on text-to-SQL schema-matching datasets. Titles and metadata dominate lexical retrieval when they are informative. Row-level and table-level dense embeddings score about the same. LLM summaries used alone underperform full-table dense embeddings on most datasets. Markdown versus CSV is a small, model-dependent effect.

### Cited Findings

**Retrieval metrics (recall@k, accuracy@k, MRR, NDCG)**
- **DTR vs BERT retriever (NQ-tables):** recall@10 rises from 72.0 to 81.1 and end-to-end exact match from 33.8 to 37.7. These are retrieval plus QA results. **[EMPIRICAL]** (M: BERT-family; D: NQ-tables, Wikipedia; T: mostly relational and infobox-like; O: OD-QA retrieval) — [Herzig et al. 2021](https://arxiv.org/abs/2103.12011)
- **Generic text retriever vs table-specific (Wang et al. 2022, NQ-tables, top-k retrieval accuracy = fraction of questions whose top-k tables contain the answer):** off-the-shelf DPR (trained only on text) scores @1/@10/@50 = 57.04/86.13/92.34, against DTR-large 63.98/89.65/95.65 and DTR-medium 62.32/86.75/94.26. DPR fine-tuned on NQ-tables with linearised tables ("DPR-table") scores **67.91**/88.72/92.86, the best at @1 and @5 but below DTR-large at @10–@50. BERT fine-tuned without text-retrieval pre-training scores 60.97/85.51/91.62. **[EMPIRICAL]** (M: BERT-base DPR vs DTR medium/large, so sizes are not strictly comparable, as the authors note; D: NQ-tables) — [Wang et al. 2022](https://arxiv.org/abs/2205.09843)
- **Manual analysis (100 NQ-tables samples):** 71 of the 100 need only keyword matching (18 match the table title, 53 more match the headers). 21 need row/column alignment, and 7 are ambiguous. **[EMPIRICAL, small sample]** (D-dependent: NQ questions over Wikipedia) — [Wang et al. 2022](https://arxiv.org/abs/2205.09843)
- **Explicit structure modules added to DPR-table give no gain:** baseline @1/@10/@50 = 67.91/88.72/92.86. With row/column embeddings: 65.73/86.02/92.86. With a hard attention mask: 62.11/86.96/93.06. With soft relation bias (TableFormer-style, 13 relations): 65.42/86.75/92.13. The authors conclude that "table-specific model design may not be necessary for table retrieval". **[EMPIRICAL]** (M: DPR; D: NQ-tables; T: Wikipedia tables) — [Wang et al. 2022](https://arxiv.org/abs/2205.09843)
- **GTR (graph representation):** reports "significant improvements over the state of the art" on two NL table retrieval benchmarks, plus better cross-dataset generalisation and better handling of complex tables. I did not obtain the numbers or dataset names from the abstract. The paper is commonly reported as evaluating on WikiTables and WebQueryTable with NDCG, but I did not verify this. **[EMPIRICAL per authors; specifics not verified]** — [Wang et al., SIGIR 2021](https://arxiv.org/abs/2105.01736)
- **TARGET (R@10; capped recall CR@10 for Spider and BIRD):**
  - Dense Markdown table embeddings with 100 rows (stella): OTTQA 0.963, FeTaQA 0.741, TabFact 0.824, Spider 0.657, BIRD 0.961.
  - The same model with **column names only**: 0.658, 0.208, 0.506, 0.648, 0.932. Removing rows cuts recall sharply on QA and fact-verification sets, but changes it by only about 1–5 points on text-to-SQL sets, where queries match the schema.
  - Row-level "column is value" embeddings: 0.951, 0.711, 0.848, 0.665, n/a.
  - LLM summary or metadata embedding: 0.820, 0.436, 0.469, 0.621, 0.940. That is below full-table dense on every dataset, though well above BM25 on FeTaQA (0.082) and BIRD (0.700).
  - BM25: 0.967 on OTTQA, falling to 0.592 without the table title. FeTaQA titles are uninformative (e.g. "example-10461").
  - **[EMPIRICAL]** (M: stella, OpenAI, e5; D: five datasets; O: retrieval, also downstream generation) — [TARGET](https://arxiv.org/abs/2505.11545)
- **TARGET model comparison (R@10, rows included vs columns only):** text-embedding-3-small 0.950/0.601 (OTTQA), 0.722/0.184 (FeTaQA). multilingual-e5-large-instruct 0.918/0.549 and 0.655/0.188. On BIRD, column-only scores *higher* than rows-included for text-embedding-3-small (0.908 vs 0.858) and e5 (0.909 vs 0.894). Adding rows can hurt when queries are schema-level. **[EMPIRICAL]** (M- and D-dependent) — [TARGET](https://arxiv.org/abs/2505.11545)
- **Scale:** dense table retrieval on FeTaQA degrades noticeably once more than about 10K GitTables distractors are added. **[EMPIRICAL]** — [TARGET](https://arxiv.org/abs/2505.11545)
- **The TARGET authors' slides** state that table rows can "distract" embeddings, particularly in relational databases, and that generating summaries or metadata can help. This is a presentation, not a paper result. **[AUTHOR-REC]** — [Ji, EPIC retreat slides, Fall 2024](https://epic.berkeley.edu/wiki/_media/retreats/2024fall/epic-24-retrievalsystemsforstructureddata.pdf)
- **Embedder choice (Kang et al. 2026, Markdown with up to 100 rows, R@10 on FeTaQA / OTT-QA / TabFact):** MiniLM 0.255/0.320/0.358, E5-Base 0.571/0.664/0.660, E5-Large 0.557/0.553/0.619, EmbeddingGemma-300M 0.629/0.731/0.683, STELLA-400M 0.616/0.765/0.681, Qwen3-Embedding-0.6B 0.440/0.515/n/a. BM25 rarely retrieves a gold table that STELLA misses. For example, on TabFact only 154 queries are BM25-only, against 6,852 dense-only. **[EMPIRICAL]** (D: TARGET + NQTables distractors) — [Kang et al. 2026](https://tabular-data-analysis.github.io/tada2026/papers/TaDA26_14.pdf)
- **Markdown vs CSV (TEmBed-T, MRR@10, 100 rows, mean over TARGET corpora):** GritLM md 0.6934 vs csv 0.6795. Granite-R2 md 0.6550 vs csv 0.6502. MiniLM md 0.4737 vs csv 0.4842. The best format varies by dataset, all transformers gain from row content (MiniLM much less), and "no format is uniformly better". **[EMPIRICAL]** (M- and D-dependent) — [TEmBed-T, arXiv 2607.24130](https://arxiv.org/abs/2607.24130)
- **Multi-table / join-aware retrieval:** Chen, Zhang and Roth argue that single-table retrieval is not "solved" when a question needs several joinable tables. Their join-aware re-ranking (a mixed-integer program over query–table and table–table relevance) improves table retrieval F1 by up to 9.3% and end-to-end QA accuracy by up to 5.4% on Spider and BIRD. **[EMPIRICAL]** (O: multi-table; D: text-to-SQL) — [Chen, Zhang, Roth, ACL 2024, arXiv 2404.09889](https://arxiv.org/abs/2404.09889)

**QA-only evidence (not retrieval)**
- UDT-QA (verbalised tables) is reported mainly through open-domain QA gains — [Ma et al. 2022](https://arxiv.org/abs/2110.08417).
- Sui et al. 2024 compare serialisation formats for LLM table understanding and QA, not retrieval — [arXiv 2305.13062](https://arxiv.org/abs/2305.13062).
- The Fang et al. survey covers LLMs on tabular data, including serialisation, mainly for prediction, QA and generation — [Fang et al., "Large Language Models (LLMs) on Tabular Data", TMLR 2024, arXiv 2402.17944](https://arxiv.org/abs/2402.17944).
- **[QA-only; do not read as retrieval evidence]**

### Inferences
- Across NQ-tables (2022) and TARGET (2025), one pattern recurs: retrieval is driven mostly by lexical and semantic overlap with titles, headers and cell content. Representations that keep that content, including the row content, matter more than representations that keep layout. This holds on Wikipedia-style relational tables. The evidence for complex or hierarchical tables is thin (GTR only).
- An LLM summary used *alone* lost to full-table dense embeddings on all five TARGET datasets. It helps most when titles are uninformative or the table is too big to embed. Whether summaries help *in addition* to table content is a separate question. EnrichIndex suggests it does, but I have only its aggregate numbers.
- Under a fixed 512-token-class embedder, truncating to the first or sampled rows is a hidden representation decision, and it interacts with the model's context length.

### Gaps
- I could not obtain GTR's exact numbers, or retrieval-only results for UDT-QA, QGpT or EnrichIndex on tables.
- I found no BEIR or MTEB table-retrieval subset with published per-model results. TARGET, and TEmBed-T built on it, is the closest thing to a standard table-retrieval benchmark for general embedders, and it is mostly Wikipedia or text-to-SQL data.
- No study I found compares representations on enterprise, financial or document-embedded tables with hierarchical headers.

---

## Q3. Table-aware encoders versus general embedders on tables

### Takeaway
Table-specific encoders (TAPAS, TaBERT, TURL, TUTA, TABBIE, HyTrel) were built for table understanding tasks. Few were evaluated as dense retrievers. DTR is the main table-specific dense retriever, and a fine-tuned DPR matches it at top ranks. In 2025–2026 benchmarks, general instruction-tuned text embedders (stella, GritLM, EmbeddingGemma, e5, OpenAI) over Markdown are the strong default for retrieval. A structure-aware encoder (HyTrel) is strongly order-invariant but weaker on other table-level tasks.

### Cited Findings
- **TEmBed-T:** GritLM has the best average rank across retrieval, shuffling and table-type detection, but "no approach ranks first on more than one task" and "no single embedding has all properties". HyTrel ranks last on table-type detection under all three probes (for example, XGBoost macro-F1 0.6439 against about 0.91 for GritLM and Granite). **[EMPIRICAL]** — [TEmBed-T](https://arxiv.org/abs/2607.24130)
- **Wang et al. 2022:** a generic DPR fine-tuned on linearised tables beats DTR at @1 and @5 on NQ-tables (67.91 vs 63.98 @1). **[EMPIRICAL]** — [Wang et al. 2022](https://arxiv.org/abs/2205.09843)
- **TARGET:** in its general-embedder comparison, stella_en_400M_v5 is best, ahead of text-embedding-3-small and multilingual-e5-large-instruct, on 4 of 5 datasets with rows included. **[EMPIRICAL]** — [TARGET](https://arxiv.org/abs/2505.11545)
- **Kang et al. 2026:** among 8 sub-1B MTEB models, there is a large gap between small (MiniLM, F2LLM-80M/160M) and medium (EmbeddingGemma, E5-Large, STELLA) models, with no graceful cost/quality frontier. A per-corpus MLP adapter that maps MiniLM embeddings into STELLA's space works as a first-stage retriever, but an adapter pre-trained on roughly 1M tables did not transfer. **[EMPIRICAL]** — [Kang et al. 2026](https://tabular-data-analysis.github.io/tada2026/papers/TaDA26_14.pdf)

### Inferences
- The "table-aware vs general" contrast depends on the objective. For NL-query retrieval over relational Wikipedia tables, general embedders over text serialisations are competitive or better. For tasks that need structure invariance (shuffled layouts) or column semantics, structure-aware encoders behave differently (see Q4).

### Gaps
- I found no published retrieval evaluation of TUTA, TABBIE or StructLM as dense retrievers.
- I found no MTEB or BEIR table-retrieval task results for Qwen3-Embedding, Jina, Nomic or BGE beyond Kang et al.'s Qwen3-0.6B row.

---

## Q4. Do embedding models actually encode structure (header–cell association, permutation sensitivity, merged or hierarchical headers)?

### Takeaway
The evidence is mixed. Generic text retrievers, once fine-tuned on linearised tables, become sensitive to row and cell order and to delimiters. That suggests they learn *some* implicit structure, though it may also reflect a mismatch between training and test formats. Zero-shot text embedders are largely insensitive to shuffling. Table encoders are inconsistent: some are column-order sensitive, and almost none reflect functional dependencies. Only a permutation-invariant-by-design model (HyTrel) shows strong invariance. I found no retrieval-oriented probing of merged or hierarchical headers.

### Cited Findings
- **Shuffling (Wang et al. 2022, NQ-tables @1):**
  - Off-the-shelf DPR barely changes when rows, columns or both are shuffled (57.04 → 55.18 / 57.04 / 57.97).
  - Fine-tuned DPR-table drops from 67.91 to 55.18 (row shuffle), 58.39 (column shuffle) and 54.76 (both). In-row shuffling hurts more than in-column shuffling, which suggests column semantic-type alignment matters more than entity alignment within a row.
  - DPR fine-tuned on shuffled tables reaches only 62.94 @1, so part of the order signal is real and not only a train/test mismatch.
  - **[EMPIRICAL]** (M: DPR; D: NQ-tables) — [Wang et al. 2022](https://arxiv.org/abs/2205.09843)
- **Delimiters (Wang et al. 2022):** removing the cell and row delimiters drops DPR-table @1 from 67.91 to 56.63. Training without delimiters gives 63.46 @1. Cell delimiters matter more than row delimiters for zero-shot DPR. **[EMPIRICAL]** — [Wang et al. 2022](https://arxiv.org/abs/2205.09843)
- **Observatory (9 models: BERT, RoBERTa, T5, TURL, DODUO, TAPAS, TaBERT, TaPEx, TapTap; column embeddings):**
  - Row-order: most models keep a first quartile above 0.97 cosine similarity under row shuffling (RoBERTa is the exception). DODUO is most sensitive (minimum below 0.75).
  - Column-order: column shuffling causes more variation than row shuffling. DODUO's median drops by more than 15%, and RoBERTa and T5 dispersion rises about fourfold.
  - Functional dependencies: "none of the models distinctly separate variance distributions", so FDs are not reflected (only TAPAS shows a weak expected pattern).
  - Heterogeneous context: TaBERT is insensitive to table context, DODUO is very sensitive, and TAPAS embeddings of non-text columns shift with full-table context.
  - Perturbation robustness: TaBERT is least robust to header synonyms and abbreviations, and RoBERTa has outliers.
  - **[EMPIRICAL]** (O: column/table embedding properties, not retrieval) — [Cong et al., PVLDB 2024](https://arxiv.org/abs/2310.07736); code [github.com/superctj/observatory](https://github.com/superctj/observatory)
- **TEmBed-T shuffling task (canonical-version identification accuracy):** HyTrel 0.8747, with 0.9995 for row-only reordering and about 0.97–0.98 for column-only. MiniLM (md) 0.1965, GritLM (md) 0.1802, Granite-R2 (md) 0.1286, hashing 0.0. On the ECB dataset HyTrel scores 1.0 and every text transformer scores 0. Silhouette scores are negative for the transformers ("systematic inversion"). **[EMPIRICAL]** (M- and D-dependent) — [TEmBed-T](https://arxiv.org/abs/2607.24130)
- **"Serialization bias":** Tchuitcheu, Lu and Dooms (2026) claim that minor layout permutations cause disproportionate shifts in LLM table embeddings. They propose CKA-based metrics and a structure-aware encoder that enforces cell–header alignment. Neither the abstract nor the arXiv preprint page gives numbers or names the models. **[EMPIRICAL per authors; not independently verified]** — [arXiv 2604.12133](https://arxiv.org/abs/2604.12133)
- **Wide tables:** Topo-RAG claims that recall for linearisation-based retrieval drops sharply as tables get wider ("vector dilution"). Source: search snippet only. **[HYPOTHESIS / author claim; not verified]** — [Topo-RAG, arXiv 2601.10215](https://arxiv.org/abs/2601.10215)
- **RobuT** studies table QA robustness to human-annotated perturbations of headers, content and questions. It is a QA study, not retrieval. **[QA-only]** — [Zhao et al., ACL 2023, arXiv 2306.14321](https://arxiv.org/abs/2306.14321)

### Inferences
- "Sensitive to order" and "encodes structure" are different properties. For retrieval, permutation sensitivity can be harmful, because the same content in a different layout lands in a different place. The TEmBed-T and Observatory evidence shows that general text embedders do not produce layout-invariant table vectors. Wang et al.'s evidence shows that fine-tuned retrievers exploit canonical ordering.
- No study I found tests whether an embedding binds a specific cell to its (possibly multi-level) header. Existing probes measure stability under perturbation, not header–cell association.

### Gaps
- I found no probing study on merged cells or multi-level headers for dense retrieval embeddings. TUTA and GTR are architectures, not probes.
- I found no study on whether empty cells, units or footnotes in a serialisation shift embeddings or affect recall.

---

## Q5. Do conclusions change with model, dataset, table type or objective?

### Takeaway
Yes, substantially. Whether row content helps depends on the dataset and query type (QA-style vs schema-style). Markdown versus CSV depends on the model and the dataset. Title metadata dominates lexical retrieval only when titles are informative. Structure-aware encoders win on invariance but lose on other table-level tasks. Most evidence comes from Wikipedia relational tables, so conclusions for complex or hierarchical tables are largely untested.

### Cited Findings
- Rows versus columns only: a large drop on OTTQA, FeTaQA and TabFact, but only 1–5 points on Spider and BIRD, where column-only sometimes scores higher. **[EMPIRICAL]** — [TARGET](https://arxiv.org/abs/2505.11545)
- Title dependence: BM25 on OTTQA goes from 0.967 to 0.592 without the title. FeTaQA titles carry no information. **[EMPIRICAL]** — [TARGET](https://arxiv.org/abs/2505.11545)
- Format preference flips by model (MiniLM prefers CSV, GritLM and Granite prefer Markdown) and by dataset. **[EMPIRICAL]** — [TEmBed-T](https://arxiv.org/abs/2607.24130)
- "No single model excels across all tasks", so judging table-embedding quality by retrieval alone is insufficient. **[EMPIRICAL / AUTHOR-REC]** — [TEmBed-T](https://arxiv.org/abs/2607.24130)
- In the NQ-tables analysis, 71% of questions need only title or header matching. The result is tied to Natural Questions and Wikipedia, and the authors frame it that way. **[EMPIRICAL, D-specific]** — [Wang et al. 2022](https://arxiv.org/abs/2205.09843)
- Multi-table objectives (joins) need table–table reasoning beyond single-table representations. **[EMPIRICAL]** — [Chen, Zhang, Roth 2024](https://arxiv.org/abs/2404.09889)
- Corpus scale beyond about 10K distractor tables degrades dense table retrieval. **[EMPIRICAL]** — [TARGET](https://arxiv.org/abs/2505.11545)
- GTR's authors argue that treating tables as plain text fails for complex layouts such as nested headers, and report gains on complex tables. **[EMPIRICAL per authors; numbers unverified here]** — [GTR, SIGIR 2021](https://arxiv.org/abs/2105.01736)

### Inferences
- The "table-specific design is unnecessary" result (Wang et al. 2022) rests on Wikipedia tables and NQ questions, which are largely title- and header-matchable. GTR is the main counter-evidence, and it specifically targets complex tables. Neither has been replicated with modern LLM embedders on hierarchical tables. **[OPEN]**

### Gaps
- **[OPEN]** How the representation affects retrieval of hierarchical, merged-header or document-embedded tables (financial, scientific) with modern embedders.
- **[OPEN]** Whether LLM summaries *combined* with table content beat either alone, controlled per dataset (only aggregate EnrichIndex evidence).
- **[OPEN]** Token-cost-normalised comparisons across Markdown, CSV, JSON, HTML and key-value formats for retrieval.
