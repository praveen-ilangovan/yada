# Embedding granularity and segmentation of tables for dense retrieval (including very large tables)

Research date: 2026-12-12. Scope: which unit of a table is embedded, what decides the unit, and how tables that exceed an embedding model's context are segmented. The objective is **discoverability**: finding a table or a region of a table from a natural-language query. QA-only evaluations are flagged **[QA-ONLY]**. Source-format extraction and industry frameworks are out of scope.

Evidence labels:
- **[EMP]**: empirically demonstrated, meaning a measured comparison in a cited source.
- **[PRACTICE]**: established practice, meaning a method widely used or described, but not compared against alternatives.
- **[AUTHOR]**: an author recommendation or conclusion that goes beyond the authors' own data.
- **[HYP]**: unvalidated hypothesis.
- **[OPEN]**: open question.

Verification:
- I read the full text of TARGET, the SAG paper (Tian et al.), the 3GPP study, LI-RAGE, TableRAG and T-RAG, extracted from PDF or HTML.
- For GTR, MoG, LongEmbed, Late Chunking, DTR and "Table Retrieval May Not Necessitate…", I read the arXiv abstract pages only. The CGPT figures come from a fetch summary of its HTML.
- Items read only through search snippets are marked "(snippet only)".

---

## Q1. What granularities have been studied for table retrieval, and what evidence compares them?

### Takeaway
The literature has studied these units:
- the whole table, as one vector
- schema or metadata only (caption, headers, LLM summary)
- the row, usually with the header repeated
- multi-row chunks
- partial tables: header plus sampled rows, giving several units per table
- columns and distinct column–value "cells" (TableRAG)
- cell, row and column graph nodes (GTR)
- token-level late interaction (ColBERT-style)
- clusters of tables (T-RAG hypergraph)

Few studies compare granularities directly on retrieval of the table itself, and their results conflict, depending on query type, table size, dataset and model:
- **TARGET** finds whole-table embeddings (header plus sampled rows) about as good as row-level embeddings for finding the table, at far lower cost.
- **The SAG paper** (8K-token sibling tables) finds row-level multi-vector retrieval with max aggregation better than single-vector table embeddings.
- **The 3GPP study** finds row chunks with repeated headers better than whole-table chunks.
- **Within a table**, row-level units beat 10- and 20-row chunks (SAG).

### Cited Findings

**Whole table vs row vs schema vs metadata (table discovery).**
TARGET is the most directly relevant benchmark: Ji, Glenn, Parameswaran, Hulsebos, arXiv:2505.11545, 2025 ([arXiv](https://arxiv.org/abs/2505.11545), [PDF](https://arxiv.org/pdf/2505.11545)).

Setup, as described in the paper:
- Retrieval target: the gold table, measured with recall@10 (capped recall for text-to-SQL).
- "Dense Table Embedding": column names plus 100 rows, serialised as markdown. Models are text-embedding-3-small, stella_en_400M_v5 and multilingual-e5-large-instruct.
- "Dense Row-level Embedding": each row is serialised as "[col] is [value], …". The top rows are retrieved and mapped to their tables.
- "Dense Metadata Embedding": an LLM generates a table name and summary from column names plus the first 10 rows. The summary is embedded with ada-002.
- BM25 and TF-IDF, each with and without the title.

R@10 results, Table 3, best dense model stella_en_400M_v5 **[EMP]**:

| Representation | OTTQA | FeTaQA | TabFact | Spider | BIRD |
|---|---|---|---|---|---|
| Table (columns + 100 rows) | 0.963 | 0.741 | 0.824 | 0.657 | 0.961 |
| Columns only | 0.658 | 0.208 | 0.506 | 0.648 | 0.932 |
| Row-level | 0.951 | 0.711 | 0.848 | 0.665 | N/A |
| LLM metadata | 0.820 | 0.436 | 0.469 | 0.621 | 0.940 |

- Row-level was not run on BIRD, whose tables average 52.4k rows. The authors say row-level embedding "can become impractical for very large tables with hundreds of thousands of rows". Row-level retrieval also took 0.27–6.08 s per query, against about 0.001 s for whole-table retrieval. **[EMP] for latency; [AUTHOR] for "impractical".**
- The authors conclude that "with relatively small performance gains, row-level embeddings may not be practical for large-scale table retrieval". **[AUTHOR]**
- On the text-to-SQL datasets, adding data rows changes recall by only ±5%, because queries resemble schemas. On QA and fact-verification datasets, embedding column names only "significantly curtail[s]" recall. **[EMP]** So the value of content rows depends on the query distribution.
- Recall falls as the corpus grows: FeTaQA plus up to 40k distractor tables from GitTables, with the decline "progressively more noticeable" beyond 10K added tables. **[EMP]** Granularity was not varied in this experiment.

**Row-level multi-vector vs single-vector table embeddings (long tables, similar sibling tables).**
Source: Tian et al., "Semantically Similar, Yet Not Answerable: Diagnosing the Semantic-Answerability Gap in Table RAG", ICLR 2027, arXiv:2607.17742 ([arXiv](https://arxiv.org/abs/2607.17742)). TCR-Bench tables are about 6.5K–7.8K tokens. Each target table has sibling distractor tables that share its schema and entities.

- In row-level multi-vector retrieval, each row is concatenated with the header and embedded separately, and the scores are aggregated to the table by max. Max beat mean and top-k averaging. **[EMP]**
- Row-level multi-vector reached R@1 0.249–0.282 across Qwen3-Embedding 0.6B, 4B and 8B. Single-vector Qwen3-E4B reached R@1 about 0.172 at full table length (Appendix D.5). **[EMP]**
- Table 9 compares this with other paradigms at R@1:
  - ColBERT-style long-context checkpoints: 0.086–0.172
  - splade-v3: 0.091
  - BM25: 0.005
  - dense + BM25 hybrid: 0.215
  - DTR (TAPAS): ≤0.010
  - THYME (column/field-oriented): ≤0.062

  The authors call row-level multi-vector "the strongest first-stage paradigm in this comparison". **[EMP]** This holds on a synthetic-plus-real benchmark with tables of about 8K tokens. The headline QA numbers are [QA-ONLY], but the R@k figures are retrieval metrics.
- Within a target table (retrieving the relevant row or a chunk containing it), rows beat 10-row chunks by a wide margin (Table 20) **[EMP]**:
  - Qwen3-E4B R@1: 0.871 for rows, 0.387 for 10-row chunks.
  - Stella R@1: 0.852 for rows, 0.497 for chunks.
- Moving from 10-row to 20-row chunks gives inconsistent changes: Qwen3-E4B Sen R@1 goes from 0.387 to 0.432, and SenSS R@3 falls for Stella. **[EMP]**
- The authors interpret this as dilution: "aggregating multiple rows can dilute the information most relevant to the query". **[AUTHOR]** This interpretation is consistent with the row-sampling result under Q4.

**Row vs whole-table chunks in documents (table association as the metric).**
Source: Roychowdhury et al. (Ericsson), "Evaluation of Table Representations to Answer Questions from Tables in Documents: A Case Study using 3GPP Specifications", arXiv:2408.17008, 2024 ([arXiv](https://arxiv.org/abs/2408.17008)).

- Setup: 278 expert questions over 62 tables. Most tables have fewer than 10 rows.
- Metric: the share of questions whose correct table is associated with any retrieved row, header or caption in the top-k. This is effectively a table-discovery metric.
- Models: bge-large-en, llm-embedder, bge-m3 and others.
- Findings:
  - "Chunking at row level gives better performance than chunking at table level", across models and separators. **[EMP]**
  - Repeating the header in every cell or row improves accuracy when tables are interspersed with text. **[EMP]**
- Limitations: small telecom-domain dataset, small tables, results reported as plots only.

**Columns and distinct cell values (TableRAG).**
Source: Chen, Miculicich, Eisenschlos et al. (Google), "TableRAG: Million-Token Table Understanding with Language Models", arXiv:2410.04739, NeurIPS 2024 ([arXiv](https://arxiv.org/abs/2410.04739)).

- Units:
  - Schema retrieval embeds each column name. The retrieved column is returned with its type and min/max values or its top-3 categories.
  - Cell retrieval embeds distinct (column, value) pairs. Rows are never embedded.
  - If distinct pairs exceed the budget B (10,000), only the B most frequent pairs are embedded.
  - The embedding model is text-embedding-3-large.
- Tables are very large: ArcadeQA averages about 79k rows × 20.5 columns, and BirdQA about 63k rows × 11 columns. **[QA-ONLY task, but the paper reports retrieval recall for columns and cells.]**
- Retrieval recall:
  - Column recall: 98.3 (Arcade) and 95.3 (Bird).
  - Cell recall: 85.4 and 87.4, against RowColRetrieval at 62.8 and 52.7.
  - Cell precision is very low (3.4–5.7). **[EMP]**
- Accuracy with GPT-3.5: TableRAG 49.2 / 45.5, against RowColRetrieval 37.7 / 39.6, ReadSchema 43.1 / 40.3 and random row sampling 42.3 / 34.7. **[EMP, QA-ONLY]**
- RowColRetrieval embeds each row and column, truncating to B/(2M) rows. It gets worse as the budget grows, while TableRAG stays stable. **[EMP]** This is evidence that whole-row and whole-column units degrade on very large tables.
- Relevance to discoverability: the setting is intra-table region finding for a single known table, not finding the table in a corpus. **[OPEN]** whether these units help corpus-level discovery.

**Cell, row and column nodes (GTR).**
Source: Wang, Sun, Chen, Pujara, Szekely, "Retrieving Complex Tables with Multi-Granular Graph Representation Learning", SIGIR 2021, arXiv:2105.01736 ([arXiv](https://arxiv.org/abs/2105.01736), [code](https://github.com/FeiWang96/GTR)).

- Each table becomes a graph of cell, row and column nodes, encoded by a Graph Transformer with graph-context-matching pre-training. The authors target complex layouts and nested headers.
- They report "significant improvements" on two benchmarks. **[EMP per authors; abstract only, I did not verify the numbers.]**
- The output is still one table-level relevance score. The multi-granularity is in the encoder, not in the index.

**Token-level late interaction (ColBERT-style).**
Source: Lin, Blloshmi, Byrne, de Gispert, Iglesias (Amazon/Cambridge), "LI-RAGE", ACL 2023 short, [ACL Anthology 2023.acl-short.133](https://aclanthology.org/2023.acl-short.133), [code](https://github.com/amazon-science/robust-tableqa).

- Motivation: "encoding into a fixed size vector risks information loss" for large heterogeneous tables.
- Retrieval Recall@K, Table 2 **[EMP]**:
  - E2E-WTQ R@1: ColBERT 68.46, DPR 33.61, BM25 58.09.
  - NQ-TABLES R@5: 87.90 against 84.35 for DPR.
- The authors attribute the large E2E-WTQ margin to that dataset's "generally long tables with diverse information". **[AUTHOR]**
- The SAG paper found ColBERT-style long-context checkpoints, used without table fine-tuning, below row-level multi-vector on about 8K-token tables. **[EMP]** This is an apparent conflict, but the models, training and datasets differ.

**Partial tables (header plus sampled rows, several units per table).**
CGPT: Chou, Yu, Hsu, Fan, "Cluster-Guided Partial Tables with LLM-Generated Supervision for Table Retrieval", WWW 2026, arXiv:2601.15849 ([arXiv](https://arxiv.org/abs/2601.15849)).

- Method:
  - Rows are K-means clustered, with k = min(⌈rows/10⌉, 5).
  - Each partial table is the header plus 5 rows sampled from one cluster.
  - An LLM writes synthetic queries per partial table, and bge-m3 is fine-tuned on them.
- R@1 against QGpT (first 10 rows plus synthetic queries) **[EMP]**:
  - OTTQA: 86.86 against 51.45.
  - E2E-WTQ: 72.2 against 41.49.
  - FeTaQA: 34.9 against 33.95.
- The gain conflates the partial-table unit, query generation and fine-tuning. The paper does not say how partial-table scores aggregate to tables, and it gives no full-table baseline per dataset. Its ablation of sampling within clusters does not include a no-clustering arm.
- QGpT (arXiv:2508.06168) uses first-10-row partial tables. **(snippet only)**

**Cluster or hypergraph levels over whole tables (T-RAG).**
Source: Zou, Fu et al., "RAG over Tables: Hierarchical Memory Index, Multi-Stage Retrieval, and Benchmarking", arXiv:2504.01346; the search listing gives Findings of ACL 2026 ([arXiv](https://arxiv.org/abs/2504.01346), [code](https://github.com/jiaruzouu/T-RAG)).

- The units are whole tables, linearised as caption plus headers only. Cells are excluded.
- "Hierarchy" means K-means clusters (K=10) over semantic, structural and TF-IDF features, then Personalized PageRank on a local subgraph.
- TFV Accuracy@10: 36.1 against Table-E5 at 23.4. **[EMP]**
- This is hierarchy over the corpus, not within a table. It offers no handling of large tables because content is never embedded.

**Table-specific vs general encoders at whole-table granularity.**
- DTR (Herzig et al., NAACL 2021, arXiv:2103.12011, [arXiv](https://arxiv.org/abs/2103.12011)): a table-aware retriever with R@10 of 72.0 → 81.1 on NQ-Tables. **[EMP, abstract only]**
- Wang, Jiang, Nyberg, Neubig, arXiv:2205.09843 ([arXiv](https://arxiv.org/abs/2205.09843)): on NQ-table, structure plays "a negligible role in more than 70% of the cases". DPR fine-tuned on linearised tables beats DTR, and the row/column structure encodings tested gave no significant gains. **[EMP, abstract only]**
- In the SAG benchmark, DTR scored R@1 below 0.01 and THYME at most 0.062 on long tables. **[EMP]**

**Hybrid table+text units (OTT-QA).**
- Chen et al., "Open Question Answering over Tables and Text", ICLR 2021, arXiv:2010.10439 ([arXiv](https://arxiv.org/abs/2010.10439)):
  - Retrieves "fused blocks": table segments entity-linked to passages.
  - The authors argue that table segments "often lack context" on their own. **[AUTHOR]**
  - Reported gains are QA. **[QA-ONLY] (snippet only)**
- HELIOS (arXiv:2603.02248) characterises early fusion as pre-aligning a table *row* with its linked passages, and criticises such query-independent units as including irrelevant content. **(snippet only)**

**Dynamic granularity.**
- Mix-of-Granularity (MoG): Zhong et al., COLING 2025, arXiv:2406.00456 ([arXiv](https://arxiv.org/abs/2406.00456)).
  - A trained router picks the chunk granularity per query.
  - Evaluated on (medical) text. I found no table-specific results. **[OPEN] for tables.**

### Inferences
- The evidence splits by **retrieval target**:
  - *Finding which table* in a corpus where queries are topical or schema-like: a whole-table vector of header plus a row sample matches or nearly matches row-level units (TARGET).
  - *Finding which region*, or telling apart sibling tables that differ only in content: row-level units win (SAG intra-table; 3GPP).
- **Query type** also moderates the result. Schema-like analytical queries gain almost nothing from embedded rows (TARGET text-to-SQL), while entity or value lookup queries do.
- Multi-row chunking that ignores row boundaries appears to be the weakest of the content-bearing options tested (SAG). **[EMP within one benchmark]**
- None of these studies was designed around "discoverability by natural-language description of a region" as distinct from QA-derived queries. Nearly all queries come from QA, fact-verification or SQL datasets.

### Gaps
- I found no paper that embeds **columns or column groups as discovery units for wide tables** and compares them with rows on table discovery. TableRAG's column units are intra-table and QA-driven. THYME's column-oriented representation (arXiv:2503.02251) was seen only through the SAG reproduction.
- I found no study evaluating **arbitrary rectangular regions or sub-tables** (row × column blocks) as embedding units for retrieval. FGTR (arXiv:2603.12702) constructs sub-tables by LLM reasoning (snippet only). CGPT partial tables are row subsets with all columns.
- I found no study applying **Dense X-style propositions** (Chen et al., arXiv:2312.06648) to tables. Row-to-sentence templates in TARGET and the Sen/SenS/SenSS variants in SAG are the closest analogues. In SAG, the minimal "sufficient subset" sentence (SenSS) was *worse* than the full row sentence (row R@1 0.619 against 0.871 for Qwen3-E4B).
- I found no study applying **RAPTOR-style recursive summaries to the inside of a large table**, for example summaries of row groups rolled up to a table summary, with a retrieval evaluation. T-RAG's hierarchy is over the corpus. TARGET's LLM summary is one level and underperforms content embedding.
- I could not read the numbers for GTR and DTR (abstracts only) or the Section 3.3.2 granularity discussion in the Gomm/de Rijke/Hulsebos survey (arXiv:2609.07629, truncated fetch). The survey reports that 41 of the 58 systems it reviewed lack table retrieval.

---

## Q2. How do approaches trade off semantic coherence, retrieval specificity, context limits, index size and number of vectors?

### Takeaway
Measured trade-offs exist mainly for latency and recall. They are:
- TARGET: row-level is far slower and was infeasible on BIRD.
- TableRAG: whole-row and whole-column units degrade as the budget grows, while distinct-value units stay bounded by a budget.
- SAG: chunks dilute the signal, while rows are specific.

Storage and vector-count costs are mostly argued rather than measured. Semantic coherence, meaning whether a unit carries enough context to be interpretable, is usually handled by repeating headers or prepending titles. Its benefit is measured in two places: the 3GPP header-repetition study and TARGET's title/metadata ablations.

### Cited Findings
- **Vector count and latency.**
  - Row-level retrieval in TARGET costs 0.27–6.08 s per query against about 0.001–0.003 s for whole-table retrieval (Table 3). It was not run on BIRD, whose tables average 52.4k rows. — [TARGET](https://arxiv.org/abs/2505.11545) **[EMP]**
  - The vector count for row-level indexing is O(total rows), against O(tables) for whole-table indexing. **[PRACTICE / arithmetic]**
- **Bounded encoding.**
  - TableRAG states the encoding cost as O(min(D, B)) distinct values, against O(NM) for row-column retrieval. The LM context is O(K), independent of table size.
  - Building the cell database takes O(NM) CPU time, which the authors call negligible beside LM calls.
  - The worst case is O(NM) when most values are distinct, which frequency truncation "may not fully handle".
  - — [TableRAG](https://arxiv.org/abs/2410.04739) **[AUTHOR analysis + EMP budget ablation]**
- **Specificity vs dilution.**
  - Rows reach R@1 about 0.85–0.87 within a table, against about 0.39–0.50 for 10-row chunks (two embedding models). — [SAG, arXiv:2607.17742](https://arxiv.org/abs/2607.17742) **[EMP]**
  - Single-vector embeddings of about 8K-token tables struggle to separate sibling tables. Sibling distractors differ by "localized content and row-column bindings". — [SAG](https://arxiv.org/abs/2607.17742) **[EMP]**
- **Precision cost of fine units.**
  - TableRAG cell retrieval has recall around 85–87 but precision of only 3.4–5.7 — [TableRAG](https://arxiv.org/abs/2410.04739) **[EMP]**
  - Fine units return many near-duplicate partial matches, so the caller must tolerate or rerank noise. **[INT]**
- **Coherence via headers, titles and metadata.**
  - Repeating headers per row improves retrieval in the 3GPP corpus. — [arXiv:2408.17008](https://arxiv.org/abs/2408.17008) **[EMP]**
  - BM25 on OTTQA falls from R@10 0.967 to 0.592 without the table title.
  - LLM-generated summaries help where titles are missing, but are below content embeddings: FeTaQA 0.436 against 0.741.
  - — [TARGET](https://arxiv.org/abs/2505.11545) **[EMP]**
- **Late-interaction storage.** LI-RAGE reports compute costs and index building of about 5 minutes for its corpora (Appendix D). Token-level indexes store one vector per token, a well-known cost of ColBERT-style indexes. — [LI-RAGE](https://aclanthology.org/2023.acl-short.133) **[PRACTICE; I did not extract index sizes from the paper]**
- **Corpus scale.** Whole-table dense recall degrades once distractors pass about 10K tables. — [TARGET](https://arxiv.org/abs/2505.11545) **[EMP]**

### Inferences
- The main axes behind the choice of unit appear to be:
  1. Whether the query targets the table's topic or a specific value or record.
  2. Table length and width relative to the embedder's effective context.
  3. Corpus size and how many near-duplicate or sibling tables it contains.
  4. The acceptable vector count and latency.

  No paper fits a model across these axes. **[INT]**
- A multi-vector index with max aggregation (rows scored, table ranked by best row) combines row specificity with a table-level result. It was the strongest first stage in SAG, but TARGET also shows its cost on very long tables. **[INT from EMP]**

### Gaps
- I found no study reporting index size in bytes or vector counts across granularities on the same corpus.
- I found no study measuring the coherence/specificity trade-off for **column** units on wide tables.

---

## Q3. How are tables segmented when they exceed the embedding (or LLM) context?

### Takeaway
Measured evidence for segmenting oversized tables comes from:
- row sampling (TARGET's fixed 100-row sample; SAG's sampling ablation; CGPT's cluster-based partial tables)
- schema and value-profile representations (TableRAG)
- row-level splitting (SAG)

Several common segmentation techniques have no comparative evidence for tables in this literature:
- row batches with repeated headers
- column splitting for wide tables
- overlap and sliding windows
- parent-child or small-to-big retrieval

They are established practice in frameworks, or appear only as author suggestions. Evidence separating long, wide and hierarchical or merged-header tables is close to absent.

### Cited Findings
- **Fixed row sampling.** TARGET embeds column names plus 100 rows as the whole-table representation. Its LLM summary sees column names plus the first 10 rows. — [TARGET](https://arxiv.org/abs/2505.11545) **[PRACTICE; not compared with other sample sizes]**
- **Row sampling reduces dilution, but only partly.**
  - The SAG paper samples every candidate table to 1/n of its rows (n = 2 to 16), keeping answer rows. Retrieval improves as tables shrink:
    - Qwen3-E4B R@1: 0.172 → 0.254.
    - Stella DS@1: 0.182 → 0.388.
  - R@1 never exceeds 0.26, so length "partially mitigates" but does not explain the residual errors.
  - — [SAG](https://arxiv.org/abs/2607.17742) **[EMP; the oracle-aware sampling is not deployable as is]**
- **Cluster-based partial tables.** These cover the row distribution better than first-k rows: CGPT against QGpT, with large R@1 gains on OTTQA and E2E-WTQ. The comparison is confounded by fine-tuning and query generation. — [CGPT](https://arxiv.org/abs/2601.15849) **[EMP, confounded]**
- **Schema plus value profile (no row embedding).** For tables of tens of thousands of rows, TableRAG embeds column names and the budget-capped distinct values. ReadTable fails beyond about 100×100 because of context limits. — [TableRAG](https://arxiv.org/abs/2410.04739) **[EMP, QA-ONLY task]**
- **Row-and-column retrieval with truncation** to B/(2M) rows is a weaker baseline that degrades with budget. — [TableRAG](https://arxiv.org/abs/2410.04739) **[EMP]**
- **Row-level splitting with the header concatenated** is the multi-vector design in SAG, with max aggregation chosen over mean and top-k. — [SAG](https://arxiv.org/abs/2607.17742) **[EMP]**
- **10-row and 20-row chunks** (no explicit header repetition reported) underperform rows within a table. — [SAG](https://arxiv.org/abs/2607.17742) **[EMP]**
- **Author suggestion.** For tables exceeding transformer limits (BART/TaPEx, about 1024 tokens), "applying sampling strategies to pick the rows and columns that are most relevant", or larger-capacity models. — [LI-RAGE](https://aclanthology.org/2023.acl-short.133) **[AUTHOR]**
- **Previews instead of segment indexes (agentic).** TableSeek (arXiv:2609.34157) treats complete tables as evidence units:
  - It uses grep-style pattern matching on cells and schema.
  - It shows large tables as a header plus up to 5 matched rows: an 800-character preview, with rows truncated at 400 characters.
  - Removing structure (matched rows only) lowers R@all from 0.507 to 0.440 at 10 steps.
  - — [TableSeek](https://arxiv.org/abs/2609.34157) **[EMP, retrieval + QA, not dense]**
- **Late chunking.**
  - The whole document is embedded with a long-context model, and token embeddings are pooled per chunk afterwards, so each chunk carries global context such as headers.
  - The authors report "superior results" over naive chunking on text retrieval and need no training.
  - — Günther et al. (Jina), arXiv:2409.04701 ([arXiv](https://arxiv.org/abs/2409.04701)) **[EMP on text; abstract only; untested on tables, so HYP for tables]**
- **Industry frameworks** offer row batches with repeated headers, parent-child or small-to-big retrieval, and table summaries plus raw-table nodes. These are **[PRACTICE]**, and another researcher covers them.

### Inferences
- For *long* tables, the evidence supports two families:
  - (a) many small units (rows, or partial tables) aggregated to the table
  - (b) one profile unit (schema, value sample, summary)

  Which wins depends on whether queries hit specific records. **[INT]**
- For *wide* tables, the only measured analogue is TableRAG's column-name units (intra-table). Whether splitting columns harms discoverability by breaking the row binding (the "row-column binding" weakness that SAG documents for dense models) is **[OPEN]**.

### Gaps
- I found no measured comparison of: header repetition per row batch against none (except 3GPP, at the row level); chunk overlap or sliding windows for tables; column splitting for wide tables; parent-child or small-to-big retrieval for tables.
- I found no retrieval evaluation stratified by **hierarchical or merged-header** tables. GTR targets nested headers, but I could not verify its per-type results. TARGET's datasets are mostly flat web or SQL tables.
- I found no evaluation of sampling strategy (first-k, random, stratified, cluster) for whole-table discovery holding everything else fixed.

---

## Q4. What is the effect of embedding-model context length and truncation on long serialised tables?

### Takeaway
Long-context embedding benchmarks show that effective context is often much shorter than nominal context. On tables specifically:
- The SAG length ablation shows dense single-vector retrieval improves as tables are shortened, which is consistent with dilution.
- TARGET avoids the issue by sampling 100 rows.

I found no table-specific "lost in the middle" study for embedders, meaning a study of whether rows deep in a serialised table are under-represented in the vector.

### Cited Findings
- LongEmbed (Zhu et al., arXiv:2404.12096, [arXiv](https://arxiv.org/abs/2404.12096)):
  - Existing embedding models were limited to windows "not exceeding 8k tokens", and the benchmark (two synthetic and four real tasks, "dispersed target information") shows "huge room for improvement". **[EMP, text, abstract only]**
  - Training-free position interpolation can extend context "by several folds".
  - RoPE models benefit from NTK and SelfExtend, and the authors conclude RoPE is better than absolute position encoding for extension. **[EMP/AUTHOR]**
  - The released models include E5-Base-4k and E5-RoPE-Base.
- SAG: the evaluated embedders support 8K–32K tokens and the tables are 3K–8K tokens. Shrinking the tables still improves all three models, so being inside the nominal window does not prevent dilution. — [SAG](https://arxiv.org/abs/2607.17742) **[EMP]**
- SAG also notes that "schema tokens typically occur near the beginning of serialized tables" (line-level remark in Appendix). This is relevant to positional bias, but I could not confirm whether a positional analysis was run. **[OPEN]**
- LI-RAGE names reader and retriever token limits (about 1024 tokens) as a limitation that becomes "more obvious when tables grow longer". — [LI-RAGE](https://aclanthology.org/2023.acl-short.133) **[AUTHOR]**
- Late chunking relies on a long-context embedder to give chunk vectors global context. — [arXiv:2409.04701](https://arxiv.org/abs/2409.04701) **[EMP text / HYP tables]**

### Inferences
- When a table is truncated to an embedder's window, the head rows decide the vector by construction. Whether an untruncated long table is better than a head sample depends on the model's effective, not nominal, context, which LongEmbed suggests is limited. **[INT]**

### Gaps
- I found no position-of-evidence (needle) study inside serialised tables for embedding models.
- I found no direct comparison of short-context and long-context embedders on identical long tables for table discovery.

---

## Q5. What is evidence, and what is only practice or recommendation?

### Takeaway
Evidence is limited to a handful of controlled comparisons, each tied to particular datasets and models:
- TARGET: whole table vs row vs schema vs summary, on QA, fact-verification and SQL datasets.
- SAG: rows vs chunks; multi-vector vs single-vector; length sampling (synthetic sibling tables of about 8K tokens).
- 3GPP: rows vs tables, and header repetition (small telecom set).
- TableRAG: column/value units vs row/column units (QA, very large tables).
- LI-RAGE: late interaction vs DPR (QA datasets).
- CGPT: partial tables (confounded with fine-tuning).

The following remain author recommendation, framework practice or untested:
- column splitting, overlap and sliding windows, parent-child retrieval
- hierarchical summaries within tables, propositions for tables
- MoG-style routing for tables

### Cited Findings
- **[EMP]** Whole-table (header + 100 rows) ≈ row-level for table discovery on OTTQA, FeTaQA, TabFact and Spider. — [TARGET](https://arxiv.org/abs/2505.11545)
- **[EMP]** Row-level multi-vector (max) > single-vector table, ColBERT-style, sparse and table-specific retrievers on long sibling tables. — [SAG](https://arxiv.org/abs/2607.17742)
- **[EMP]** Rows > 10- and 20-row chunks for locating the region within a table. — [SAG](https://arxiv.org/abs/2607.17742)
- **[EMP]** Row chunks with repeated headers > whole-table chunks (3GPP, small tables). — [arXiv:2408.17008](https://arxiv.org/abs/2408.17008)
- **[EMP, QA-ONLY task]** Schema plus distinct-value units scale to million-cell tables better than row/column units. — [TableRAG](https://arxiv.org/abs/2410.04739)
- **[EMP]** Token-level late interaction > single-vector DPR on E2E-WTQ, a dataset of long tables. — [LI-RAGE](https://aclanthology.org/2023.acl-short.133)
- **[AUTHOR]** "Row-level embeddings may not be practical for large-scale table retrieval." — [TARGET](https://arxiv.org/abs/2505.11545)
- **[AUTHOR]** Early fusion of table segments with text is needed because segments lack context. — [OTT-QA](https://arxiv.org/abs/2010.10439) (snippet only)
- **[AUTHOR]** Sample relevant rows and columns for over-length tables. — [LI-RAGE](https://aclanthology.org/2023.acl-short.133)
- **[PRACTICE]** Header repetition per chunk, small-to-big retrieval and table summaries plus raw-table nodes are used in frameworks but not compared in this literature.
- **[HYP]** Late chunking, Dense X propositions, RAPTOR trees and Mix-of-Granularity routing would carry over to tables. — [Late Chunking](https://arxiv.org/abs/2409.04701), [Dense X](https://arxiv.org/abs/2312.06648), [MoG](https://arxiv.org/abs/2406.00456). None was evaluated on table retrieval in the sources I read.

### Inferences
- Results conflict across benchmarks: TARGET says row-level gains are small, while SAG says row-level is the strongest first stage. The conflict is plausibly explained by table length (TARGET samples 100 rows from mostly short tables) and by distractor design (SAG's siblings share schema and entities). **[INT]** No study varies these factors jointly.
- Every benchmark here reuses QA, SQL or fact-verification questions as retrieval queries. A natural-language *descriptive* discovery query ("the table listing supplier delays by quarter") is not the evaluated query type. **[INT]**

### Gaps
- I found no benchmark built for table or region **discoverability** with descriptive queries and region-level relevance labels.
- I found no study that crosses granularity with table shape (long, wide, hierarchical) under a fixed embedder.
- I did not verify the HELIOS (arXiv:2603.02248), FGTR (arXiv:2603.12702), QGpT (arXiv:2508.06168), THYME (arXiv:2503.02251) or enterprise RAG (arXiv:2507.12425) papers beyond search snippets or abstracts. The enterprise paper reports P@5 90 against 75 for its full pipeline against "conventional RAG", but its abstract does not isolate row-level against table-level indexing.
