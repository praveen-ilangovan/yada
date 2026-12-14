# How table discoverability / table retrieval is evaluated

Objective codes used throughout:
- **(a)** finding a relevant table
- **(b)** finding a relevant region within a table (rows, columns, cells, sub-table)
- **(c)** finding specific values or facts
- **(d)** answering questions using retrieved tables (end-to-end QA, where retrieval is judged only through answer quality)

Evidence labels: **[EMP]** empirically demonstrated · **[EST]** established practice · **[AUTH]** author recommendation · **[HYP]** unvalidated hypothesis · **[OPEN]** open question.

Scope note: these notes were built from about 20 searches and fetches. The figures below come from primary papers (abstract pages, HTML versions or PDF text) unless a line says otherwise. Datasets I could not verify in this session are listed under Gaps, not in the catalogue.

---

## 1. Benchmarks and datasets: what exists, and which objective each one actually measures

### Takeaway
Most "table retrieval" datasets are QA datasets that were made open-domain. Their gold "relevant table" is simply the table the question was written from, so they measure objective (a) with a single positive per query, and often report (d) as the headline result. Only the Zhang & Balog WikiTables collection and WTR have graded human relevance judgements for pooled candidates. Region-level evaluation (b/c) is rare: TableRAG's column and cell recall is the clearest example. Data-lake discovery (union and join search) is a separate tradition with synthetic, partition-derived ground truth, and that ground truth has recently been shown to be flawed.

### Cited Findings

**Ad hoc (keyword) table retrieval with human judgements: objective (a)**
- **WikiTables (Zhang & Balog, WWW 2018, "Ad hoc Table Retrieval using Semantic Similarity", arXiv 1802.06159).**
  - Corpus: 1.6M Wikipedia tables (October 2015 dump).
  - Queries: 60 short keyword or topical queries. 30 (QS-1) come from Cafarella et al. and were collected from web users via crowdsourcing. 30 (QS-2) come from Google Squared query logs (Venetis et al.) and are formed as instance class + property.
  - Judgements: 3,120 judged query–table pairs (377 highly relevant, 474 relevant, 2,269 non-relevant) on a graded 0/1/2 scale.
  - Annotation: three trained judges per pair; majority vote, or the mean when there is no majority. Kappa = 0.47 (moderate).
  - Pooling: top 20 from each of five baselines.
  - Metrics: NDCG@5/10/15/20. Significance: two-tailed paired t-test at p < 0.05 and p < 0.005.
  - [EST] — [ar5iv 1802.06159](https://ar5iv.labs.arxiv.org/html/1802.06159)
- **WTR (Chen, Zhang & Davison, SIGIR 2021 resource track, arXiv 2105.02354).**
  - Corpus: built on the English WDC Web Table Corpus 2015 (50.8M relational HTML tables, filtered to 16.2M with at least one entity). The indexed corpus is 3M relational tables from 61,086 domains.
  - Queries: the same 60 queries as WikiTables.
  - Pooling: top 20 per method from BM25 over seven fields, giving 6,949 judged pairs.
  - Judgements: 0/1/2 graded, collected **separately for each field** (page title, text before, table, entities, text after). Three MTurk workers per pair, majority vote with ties averaged. Quality was controlled with 135 author-labelled test pairs.
  - Agreement was low: Fleiss' kappa 0.20 (entities) to 0.28 (page title).
  - Metrics: MAP, P@5, P@10, NDCG@5, NDCG@10. Best baseline (BERT-ROW-MAX): MAP 0.6346, NDCG@10 0.6327.
  - Baseline run files were released for comparability. [EST]/[EMP] — [ar5iv 2105.02354](https://ar5iv.labs.arxiv.org/html/2105.02354); [arXiv](https://arxiv.org/abs/2105.02354)
- WTR authors' criticisms of WikiTables:
  - WikiTables judges saw the context fields (page title and so on) together with the table but gave a single label, so a relevant page title can make an irrelevant table look relevant.
  - Prior work did not provide cross-validation splits, which hampers fair comparison.
  - [AUTH] — [ar5iv 2105.02354](https://ar5iv.labs.arxiv.org/html/2105.02354)

**Open-domain QA datasets repurposed for retrieval: objective (a), with (d) reported downstream**
- **NQ-Tables (Herzig, Müller, Krichene & Eisenschlos, NAACL 2021, arXiv 2103.12011).**
  - Construction: about 320K Natural Questions were mined, and the 12K examples whose answer resides in a table were kept.
  - Queries: real Google search questions (NL). The gold table is the table that contains the answer, i.e. answer containment within the NQ-annotated page.
  - Splits: NQ train was split into train/dev; NQ dev became the test set. The corpus is all tables from NQ articles.
  - Results:
    - BM25: R@1 16.77, R@10 40.06, R@50 58.39.
    - DTR-Text R@10 72.00; DTR-Schema 74.24.
    - DTR with hard negatives and pre-training reaches 81.1 R@10. End-to-end exact match (d) goes from 33.8 to 37.7.
  - [EST] — [arXiv 2103.12011](https://arxiv.org/abs/2103.12011); [ACL Anthology](https://aclanthology.org/2021.naacl-main.43)
- **OTT-QA (Chen et al., ICLR 2021, arXiv 2010.10439): mixed tables and text.**
  - Corpus: over 400K Wikipedia tables (about 320 words each including metadata), split into about 5M row-based segments, plus over 5M Wikipedia passages (about 94 words each).
  - Questions: about 45K (41,469 train / 2,214 dev / 2,158 test). They were decontextualised from HybridQA by crowd workers, who inserted title or section context and replaced pronouns. The worst 25% were sent back for rewriting.
  - Bias control: original HybridQA questions covered only about 13K tables. To limit artifacts, the authors sampled 1,100 new tables and wrote 2,200 new questions for dev/test.
  - Retrieval metric: HITS@4K, i.e. whether the gold block falls inside the retrieved 4,096 subword tokens. Fusion retriever: 48.1% sparse, 52.4% dense.
  - End-to-end EM: below 10% for the baseline, above 27% with fusion and a cross-block reader (d).
  - Objectives (a) plus (d), multi-hop across tables and text. [EST]/[EMP] — [ar5iv 2010.10439](https://ar5iv.labs.arxiv.org/html/2010.10439)
- **Open-WikiTable (Kweon et al., ACL Findings 2023, arXiv 2305.07288).**
  - Built from WikiSQL and WikiTableQuestions.
  - Questions were **rewritten because the originals were not specific enough to retrieve the right table**.
  - Size: 67,023 questions over 24,680 tables (one later paper reports 53,819 / 6,602 / 6,602 splits).
  - Each question carries a textual answer and SQL, so both readers and parsers can be tested.
  - Requires aggregation, comparison and sorting, not single-cell lookup. Objectives (a) plus (d).
  - [EST] — [arXiv 2305.07288](https://arxiv.org/abs/2305.07288); [ACL Anthology](https://aclanthology.org/2023.findings-acl.526)

**Unified retrieval benchmark**
- **TARGET (Ji et al., arXiv 2505.11545, 2025), "Benchmarking Table Retrieval for Generative Tasks".**
  - Datasets:

    | Task | Dataset | Tables (eval split) | Queries (eval split) |
    |---|---|---|---|
    | Open-domain QA | OTTQA | 789 (val) | 2.2K (val) |
    | Open-domain QA | FeTaQA | 2K (test) | 2K (test) |
    | Fact verification | TabFact | 1.7K (test) | 12.8K (test) |
    | Text-to-SQL | Spider | about 1K tables, 40 DBs (test) | 2.1K (test) |
    | Text-to-SQL | BIRD | 75 tables, 11 DBs (val) | 1.5K (val) |

  - Gold relevance:
    - QA and fact verification: the source table ID.
    - Text-to-SQL: the tables referenced in the gold SQL (extracted with sqlglot). This allows **multiple gold tables per query**, so it introduces capped recall CR@k = hits / min(k, |gold|).
  - Metrics: Recall@k, CR@k and retrieval time. Downstream: SacreBLEU (QA), P/R/F1 (fact verification), execution accuracy (SQL).
  - Covers (a) and (d) explicitly and separately. It has **no row or column gold labels**, so (b) is only assessed indirectly through generation.
  - [EST] — [arXiv HTML 2505.11545v1](https://arxiv.org/html/2505.11545v1)
- TARGET R@10 results [EMP] — [TARGET](https://arxiv.org/html/2505.11545v1):

  | Method | OTTQA | FeTaQA | TabFact | Spider (CR@10) | BIRD (CR@10) |
  |---|---|---|---|---|---|
  | BM25 | 0.967 | 0.082 | 0.338 | 0.544 | 0.700 |
  | Dense, LLM-summary metadata | 0.820 | 0.436 | 0.469 | 0.621 | 0.940 |
  | Dense table embedding (stella_en_400M_v5) | 0.963 | 0.741 | 0.824 | 0.657 | 0.961 |
  | Dense row-level | 0.951 | 0.711 | 0.848 | 0.665 | N/A |

  - Row-level embedding gave little gain over whole-table embedding.

**Multi-table retrieval**
- **MMQA (Wu et al., ICLR 2025).**
  - Built over Spider: 5,000 sampled samples with 2–3 tables each.
  - Multi-table SQL was generated from 45 hand-crafted templates. GPT-4-turbo turned the SQL into NL questions; two human experts annotated the answers.
  - About 3,312 tables in total.
  - Tasks: multi-table retrieval, text-to-SQL, multi-table QA, primary-key selection, foreign-key selection. Objectives (a) (set retrieval), (c), (d).
  - The proposed MTR method (question decomposition, then iterative single-table retrieval scoring question–table and table–table relevance) reports precision up to 72.3% and recall 64.7% (TableLlama variant).
  - BM25, TF-IDF and DTR are reported to "show poor performance on retrieval of multiple interconnected tables".
  - [EMP] — [ICLR 2025 paper](https://proceedings.iclr.cc/paper_files/paper/2025/file/794a425a2e47e05d29d30f79b79a692d-Paper-Conference.pdf); [poster page](https://iclr.cc/virtual/2025/poster/30290)
- **MultiTableQA (T-RAG, "RAG over Tables: Hierarchical Memory Index, Multi-Stage Retrieval, and Benchmarking", arXiv 2504.01346; ACL Findings 2026).**
  - 3 task types, 57,193 tables, 23,758 questions. An earlier version said 60K tables and 25K queries.
  - Reports accuracy, recall and runtime. The sources disagree on size across versions.
  - [EST] — [arXiv 2504.01346v4](https://arxiv.org/html/2504.01346v4); [ACL Findings 2026](https://aclanthology.org/2026.findings-acl.1902.pdf)
- **TQA-Bench (arXiv 2411.19504).**
  - Multi-table QA over real public relational datasets, with contexts sampled from 8K to 64K tokens and symbolic extensions to test reasoning beyond lookup.
  - It evaluates **QA (d) with tables supplied in context, not retrieval**.
  - [EST] — [arXiv 2411.19504](https://arxiv.org/html/2411.19504v1)

**Region and cell retrieval within large tables: objectives (b) and (c)**
- **TableRAG (Chen et al., NeurIPS 2024, arXiv 2410.04739).**
  - ArcadeQA: 48 tables and 130 questions; on average about 79K rows × 20.5 columns.
  - BirdQA: 53 tables and 308 questions; about 63K rows × 11.1 columns.
  - Synthetic TabFact scaled to 1,000 × 1,000.
  - Gold columns and cells are derived from the **program annotations** (the code or SQL) of the source datasets.
  - Metrics: column and cell recall, precision and F1.
  - Results [EMP]:

    | Dataset | Target | Method | Recall | Precision |
    |---|---|---|---|---|
    | ArcadeQA | cells | TableRAG | 85.4 | 3.4 |
    | ArcadeQA | cells | RowColRetrieval | 62.8 | 0.6 |
    | BirdQA | cells | TableRAG | 87.4 | 5.7 |
    | BirdQA | columns | ReadSchema (all columns) | 100 | 30.8 |
    | BirdQA | columns | TableRAG | 95.3 | 36.0 |

  - End-to-end accuracy (d) by retriever type, ArcadeQA / BirdQA: BM25 37.7 / 35.7, hybrid 46.2 / 44.5, embedding 49.2 / 45.5.
  - Accuracy falls from 83.1 to 68.4 as synthetic tables grow to 1,000 × 1,000.
  - [EMP] — [arXiv 2410.04739v3](https://arxiv.org/html/2410.04739v3); [NeurIPS](https://proceedings.neurips.cc/paper_files/paper/2024/hash/88dd7aa6979e352fda7c4952ca8eac59-Abstract.html)

**Text-and-table RAG over financial documents: objectives (a, at document or context level) and (d)**
- **T²-RAGBench (Strich et al., EACL 2026, arXiv 2506.12071).**
  - Size: 23,088 question–context–answer triples in the EACL version; arXiv v1 says 32,908.
  - Content: real financial reports with text and tables.
  - Questions were **reformulated to be context-independent**, and experts validated 91.3% of them as such.
  - The model must retrieve the right context before doing numerical reasoning.
  - Hybrid BM25 (dense + sparse) was best, yet even state-of-the-art retrievers get under 50% MRR@5.
  - [EMP] — [arXiv 2506.12071](https://arxiv.org/abs/2506.12071); [ACL Anthology](https://aclanthology.org/2026.eacl-long.8/)

**Data-lake table discovery (union, join, subset): objective (a), with a table or column as the query**
- **TUS, SANTOS, Pylon, UGEN, LakeBench.**
  - Sizes (non-query / query tables): SANTOS 500 / 50; TUS-Small 1,401 / 125; TUS-Large 4,944 / 100; Pylon 1,622 / 124; UGEN V1/V2 1,000 / 50; LB-OpenData 4,832 / 3,138; LB-Webtable 29,686 / 5,488.
  - How ground truth was built:
    - partitioning a seed table horizontally and vertically (TUS, SANTOS)
    - topic-based GitTables (Pylon)
    - LLM-generated pairs (UGEN)
    - hybrid synthetic plus human-labelled candidates (LakeBench)
  - Metrics are typically P@k and R@k.
  - [EST] — ["Something's Fishy in the Data Lake", arXiv 2505.21329](https://arxiv.org/html/2505.21329v2)
- LakeBench (PVLDB 17, pp. 1925–1938) has over 16M tables and covers unionability, joinability and subset tasks. [EST] — [VLDB PDF](https://vldb.org/pvldb/vol17/p1925-chai.pdf); [GitHub](https://github.com/RLGen/LakeBench); [arXiv 2307.04217](https://arxiv.org/pdf/2307.04217)
- SANTOS released **relabelled** ground truth for the TUS benchmark that takes binary column relationships into account. [EST] — [Zenodo](https://zenodo.org/records/7758091); [SANTOS arXiv 2209.13589](https://arxiv.org/pdf/2209.13589)

**Schema retrieval in databases (BIRD and Spider as discovery tasks)**
- In TARGET, the gold tables for Spider and BIRD are those referenced in the gold SQL.
- Dense whole-table embedding achieves CR@10 0.657 (Spider) and 0.961 (BIRD); BM25 achieves 0.544 and 0.700.
- Because "queries closely resemble schemas", column-name-only embeddings lose little: Spider 0.657 → 0.648, BIRD 0.961 → 0.932. [EMP] — [TARGET](https://arxiv.org/html/2505.11545v1)

### Inferences
- Four distinct relevance definitions coexist, and their numbers are not comparable:
  1. Human graded topical relevance: WikiTables, WTR.
  2. "Source table of a QA item": NQ-Tables, OTT-QA, Open-WikiTable, FeTaQA, TabFact in TARGET, T²-RAGBench.
  3. "Tables referenced by gold SQL or program": Spider and BIRD in TARGET, MMQA, TableRAG's column and cell gold.
  4. Synthetic partition or LLM-generated unionability: TUS, SANTOS, UGEN.
- The only resources that directly score (b) or (c) are TableRAG-style program-derived column and cell gold, and the per-field labels in WTR (which describe page context, not regions inside the table). Every other benchmark infers region quality from (d).

### Gaps
- I did not verify sizes or relevance methods in this session for the following, so they are not catalogued above:
  - WebQueryTable (Sun et al. 2019)
  - E2E-WTQ
  - FeTaQA-open
  - HiTab
  - MultiHiertt
  - TabMWP
  - TAT-QA and FinQA in RAG settings
  - MMTab
  - TableBench
  - SciTabQA
  - the Starmie paper's own benchmarks
  - any MTEB or BEIR table task
- From memory only (unverified): NQ-Tables' corpus is about 170K tables with about 1K test questions. HiTab and MultiHiertt are hierarchical-header QA datasets that are normally used **with the gold table given**, i.e. (d), not retrieval.
- I could not establish whether MTEB or BEIR contains a dedicated table retrieval task. [OPEN]

---

## 2. Metrics, relevance judgements, and query types

### Takeaway
Recall@k dominates QA-derived retrieval benchmarks because each query has one gold item. NDCG@k and MAP with graded labels appear only in the small human-judged collections. Multi-gold settings need capped recall. Region retrieval uses set precision, recall and F1 over columns or cells. Queries fall into two populations: short keyword or topical queries (WikiTables/WTR) and NL questions written by annotators **while looking at the table** (most QA sets). The question-style queries carry strong lexical overlap with titles and headers.

### Cited Findings
- **Metric choice by benchmark:**
  - WikiTables uses NDCG@5–20 with a paired t-test. [EST] — [Zhang & Balog](https://ar5iv.labs.arxiv.org/html/1802.06159)
  - WTR uses MAP, P@5/10 and NDCG@5/10. [EST] — [WTR](https://ar5iv.labs.arxiv.org/html/2105.02354)
  - NQ-Tables uses R@1/10/50. [EST] — [Herzig et al.](https://arxiv.org/abs/2103.12011)
  - OTT-QA uses HITS@4K tokens, a budget-based metric that is fairer across segment granularities (rows versus passages). [EST] — [OTT-QA](https://ar5iv.labs.arxiv.org/html/2010.10439)
  - TARGET uses R@k and CR@k. [EST] — [TARGET](https://arxiv.org/html/2505.11545v1)
  - T²-RAGBench uses MRR@5. [EST] — [T²-RAGBench](https://arxiv.org/abs/2506.12071)
  - TableRAG uses column and cell P/R/F1. [EST] — [TableRAG](https://arxiv.org/html/2410.04739v3)
  - Data-lake union search uses P@k and R@k. [EST] — [arXiv 2505.21329](https://arxiv.org/html/2505.21329v2)
- **Graded versus binary relevance.** Only WikiTables and WTR use graded 0/1/2 human labels, and agreement is modest: kappa 0.47 for WikiTables; Fleiss' kappa 0.20–0.28 for WTR's per-field crowdsourced labels. [EMP] — [Zhang & Balog](https://ar5iv.labs.arxiv.org/html/1802.06159); [WTR](https://ar5iv.labs.arxiv.org/html/2105.02354)
- **Gold from answer containment.** NQ-Tables keeps NQ questions whose answer resides in a table, so relevance means "contains the NQ-annotated answer". [EST] — [Herzig et al.](https://arxiv.org/abs/2103.12011) Self-mined tables "without answers" are used as hard negatives in training. That is a containment-based negative, which may include unlabelled relevant tables. [HYP] — [Wang et al. 2022](https://arxiv.org/abs/2205.09843)
- **Query types.**
  - WikiTables/WTR queries are short keyword queries from crowd users and Google Squared logs (class + property). [EST] — [Zhang & Balog](https://ar5iv.labs.arxiv.org/html/1802.06159)
  - OTT-QA and Open-WikiTable questions were rewritten so that they are self-contained enough to identify one table. [EST] — [OTT-QA](https://ar5iv.labs.arxiv.org/html/2010.10439); [Open-WikiTable](https://arxiv.org/abs/2305.07288)
  - MMQA questions are LLM-generated from template SQL. [EST] — [MMQA](https://proceedings.iclr.cc/paper_files/paper/2025/file/794a425a2e47e05d29d30f79b79a692d-Paper-Conference.pdf)
  - T²-RAGBench questions were reformulated to be context-independent. [EST] — [T²-RAGBench](https://arxiv.org/abs/2506.12071)
- **Lexical-overlap bias.**
  - Wang, Jiang, Nyberg & Neubig manually analysed 100 NQ-Tables samples. **71/100 need only keyword matching**: 18 match the table title fully, 53 match title plus headers. The other 29 need only simple row or column alignment.
  - A plain text DPR, fine-tuned on linearised tables, **outperformed** the table-specific DTR, especially at small k.
  - [EMP] — [arXiv 2205.09843](https://arxiv.org/abs/2205.09843); [ACL Anthology SUKI 2022](https://aclanthology.org/2022.suki-1.5)
- **Same effect in TARGET.**
  - On OTTQA, BM25 reaches R@10 0.967, which the authors attribute to title–question overlap. Removing titles drops it to 0.592.
  - On FeTaQA, where titles are uninformative IDs, BM25 reaches only 0.082.
  - [EMP] — [TARGET](https://arxiv.org/html/2505.11545v1)

### Inferences
- A retriever's ranking on OTT-QA or NQ-Tables largely reflects title and header matching. FeTaQA (titles absent) and TabFact are more informative probes of content-based table semantics. [HYP, supported by the TARGET ablations]
- No benchmark found samples **discovery-style** queries (a user who has not seen the table looking for "a table about X") at scale. The 60-query WikiTables/WTR set is the only such resource. [OPEN]

### Gaps
- I found no published measurement of lexical overlap between queries and tables that is comparable across benchmarks (for example, a token-overlap histogram per dataset).
- I found no graded multi-table relevance judgements.

---

## 3. Methodological issues

### Takeaway
The main threats to validity are documented and quantified:
- query–table lexical overlap from annotators who wrote questions while looking at the table
- single-positive gold sets that leave other relevant tables unlabelled (false negatives)
- synthetic union-search ground truth that trivialises the task
- metadata dependence (titles)
- scale effects (performance degrades as distractor tables are added)
- small judged collections (60 queries)

Mixed table-and-text corpora are evaluated mainly through OTT-QA and T²-RAGBench.

### Cited Findings
- **Trivial ground truth in union search.**
  - On partition-based TUS and SANTOS, "over 90% of ground truth pairs share ≥50% of exact column names".
  - Simple lexical baselines match the state of the art. On SANTOS, P@10 is 0.99 for TF-IDF and COUNT versus 0.98 for Starmie. On TUS, P@60 is about 0.99–1.00 for lexical methods.
  - A header-only SBERT gets P@10 0.98 on SANTOS.
  - On Pylon, generic SBERT (0.91) beats Starmie (0.81).
  - [EMP] — [arXiv 2505.21329](https://arxiv.org/html/2505.21329v2)
- **Missing positives (false negatives) in LakeBench.** A manual check of 20 sampled disagreements found 19 tables that were genuinely unionable but missing from the labels. UGEN's LLM-generated labels may apply unionability rules inconsistently. [EMP for LakeBench; HYP for UGEN] — [arXiv 2505.21329](https://arxiv.org/html/2505.21329v2)
- **Question rewriting for open-domain use.** Open-WikiTable rewrote WikiSQL and WTQ questions because the originals were "not specific enough" to retrieve the right table. This shows the gap between closed-setting QA questions and discovery queries. It also means rewritten questions inject table-identifying keywords. [EST; the second sentence is HYP] — [Open-WikiTable](https://arxiv.org/abs/2305.07288)
- **Distribution artifacts.** OTT-QA authors note that questions written on only about 13K HybridQA tables could create "unwanted statistical biases or artifacts". They mitigated this with 2,200 new questions on 1,100 newly sampled tables for dev/test. [AUTH] — [OTT-QA](https://ar5iv.labs.arxiv.org/html/2010.10439)
- **Scale and distractors.** In TARGET, adding GitTables to the FeTaQA corpus degraded dense retrieval noticeably beyond about 10K added tables. [EMP] — [TARGET](https://arxiv.org/html/2505.11545v1)
- **Retrieval–generation coupling.** The rank of the gold table correlates with downstream quality (average Spearman ρ ≈ −0.85). BM25 on FeTaQA produced *worse* SacreBLEU (1.618) than no context at all (6.761), so irrelevant tables actively hurt. [EMP] — [TARGET](https://arxiv.org/html/2505.11545v1)
- **Weak downstream metrics.** BERTScore was non-discriminative across retrievers, and SacreBLEU penalises verbose LLM answers. The authors argue for evaluating retrieval in isolation. [EMP/AUTH] — [TARGET](https://arxiv.org/html/2505.11545v1)
- **Metadata sensitivity.** Retrievers are sensitive to missing titles. Embedding column names only collapses FeTaQA R@10 from 0.741 to 0.208. LLM-generated table summaries ("dense metadata") help when titles are missing. [EMP] — [TARGET](https://arxiv.org/html/2505.11545v1)
- **Mixed corpora.**
  - OTT-QA mixes 400K tables (5M row segments) with 5M passages and uses a token-budget metric (HITS@4K). [EST] — [OTT-QA](https://ar5iv.labs.arxiv.org/html/2010.10439)
  - T²-RAGBench mixes text and tables within financial reports and finds MRR@5 under 50%. [EMP] — [T²-RAGBench](https://arxiv.org/abs/2506.12071)
- **Small test collections.** WikiTables and WTR have 60 queries each. WTR authors stress releasing run files and splits for comparability. [EST/AUTH] — [WTR](https://ar5iv.labs.arxiv.org/html/2105.02354)
- **Table-specific design debate.**
  - Wang et al. 2022 find that table-specific architecture is unnecessary on NQ-Tables. [EMP] — [arXiv 2205.09843](https://arxiv.org/abs/2205.09843)
  - A 2025 field-aware hybrid matching paper argues that titles and cells match queries differently and that table-specific retrievers are warranted. [AUTH; seen via search snippet only] — [arXiv 2503.02251](https://arxiv.org/html/2503.02251v1)

### Inferences
- Results on one QA-derived benchmark should not be read as "table retrieval ability". TARGET shows that method rankings flip across datasets: BM25 is best or near-best on OTTQA and near-zero on FeTaQA. [EMP-backed inference]
- Near-duplicate tables (Wikipedia tables that share templates, or partition-derived union sets) inflate scores, and single-positive gold penalises retrieving a duplicate. No benchmark I found deduplicates explicitly. [HYP]

### Gaps
- I found no study that quantifies contamination or leakage of table benchmarks into embedding-model pre-training. The data-lake re-evaluation only *suspects* that pre-training exposure makes the tasks easy. [HYP]
- I found no quantitative study of near-duplicate tables in NQ-Tables or OTT-QA corpora. [OPEN]

---

## 4. Which benchmarks include complex tables (hierarchical headers, merged cells, very long or wide tables)?

### Takeaway
Among the *retrieval* benchmarks verified here, only TableRAG's ArcadeQA and BirdQA (tens of thousands of rows, up to millions of cells) and BIRD in TARGET (about 52.4K rows on average) stress very long tables. Financial T²-RAGBench contains realistic report tables. Hierarchical-header datasets (HiTab, MultiHiertt) exist, but they are QA-with-gold-table (d) datasets, and I did not verify them in this session.

### Cited Findings
- ArcadeQA averages about 79K rows × 20.5 columns; BirdQA about 63K rows × 11 columns. [EST] — [TableRAG](https://arxiv.org/html/2410.04739v3)
- BIRD tables average 52.4K rows, which made row-level embedding impractical in TARGET. [EMP] — [TARGET](https://arxiv.org/html/2505.11545v1)
- T²-RAGBench is built on financial reports with mixed text and tables. [EST] — [T²-RAGBench](https://arxiv.org/abs/2506.12071)
- TQA-Bench scales multi-table context from 8K to 64K tokens. [EST] — [TQA-Bench](https://arxiv.org/html/2411.19504v1)

### Inferences
- Wikipedia-derived retrieval sets (WikiTables, NQ-Tables, OTT-QA, Open-WikiTable) are dominated by small, flat, single-header-row relational tables. Conclusions drawn from them may not transfer to PDF or report tables with merged or hierarchical headers. [HYP]

### Gaps
- I did not verify any retrieval benchmark (as opposed to a QA benchmark) whose corpus is dominated by hierarchical or merged-header tables. [OPEN]
- I did not verify HiTab or MultiHiertt sizes or structure statistics in this session.

---

## 5. Methodologies suited to controlled experiments

### Takeaway
The best-documented controlled designs are:
- **field ablations**: remove titles, use columns only, use LLM summaries (TARGET)
- **retriever-type ablations** with the downstream model held fixed (TableRAG, TARGET)
- **scale or distractor injection**: add GitTables (TARGET); grow synthetic tables to 1,000 × 1,000 (TableRAG)
- **manual error and bias audits** of 100 samples (Wang et al.) or of 20 sampled disagreements (data-lake re-evaluation)
- **trivial-baseline checks**: TF-IDF, header-only

Paired significance testing appears in the classic IR collections (two-tailed paired t-test in WikiTables) but is largely absent from the recent QA-derived benchmarks.

### Cited Findings
- WikiTables reports a two-tailed paired t-test at p < 0.05 and p < 0.005 over 60 queries. [EST] — [Zhang & Balog](https://ar5iv.labs.arxiv.org/html/1802.06159)
- TARGET's ablations:
  - removing titles (OTTQA BM25 0.967 → 0.592)
  - embedding column names only
  - varying k
  - injecting distractor corpora
  - correlating retrieval rank with generation quality
  - [EMP] — [TARGET](https://arxiv.org/html/2505.11545v1)
- TableRAG's ablations:
  - schema retrieval and cell retrieval switched on and off (both: 49.2 / 45.5; neither: 43.1 / 40.3)
  - BM25 versus hybrid versus embedding
  - top-K, encoding budget and query expansion
  - [EMP] — [TableRAG](https://arxiv.org/html/2410.04739v3)
- Trivial-baseline sanity checks (TF-IDF, COUNT, HASH, header-only SBERT) exposed benchmark flaws in union search. [EMP] — [arXiv 2505.21329](https://arxiv.org/html/2505.21329v2)
- Manual categorisation of 100 queries by the reasoning needed for retrieval (title match / header match / row-column alignment). [EMP] — [Wang et al. 2022](https://arxiv.org/abs/2205.09843)
- Releasing run files and fixed splits enables paired comparison across papers. [AUTH] — [WTR](https://ar5iv.labs.arxiv.org/html/2105.02354)

### Inferences
- For a small in-house collection (for example, YADA-scale), the practice that transfers best is a combination of:
  1. graded or explicit gold per query
  2. per-query paired comparison (paired t-test or permutation or bootstrap) between representation variants on the same queries
  3. a field-ablation grid (title / headers / cells / LLM description)
  4. BM25 and header-only baselines as bias detectors
  5. a distractor-scaling curve
  6. retrieval metrics (R@k, MRR, NDCG) reported separately from QA metrics

  [AUTH-derived recommendation; not validated as a package]
- Queries should be split into "written while viewing the table" and "written blind / discovery-style" and reported separately, because overlap bias is the dominant confound found in the literature. [HYP]

### Gaps
- I found no table-retrieval-specific study of statistical power or the minimum number of queries. General IR literature (for example, Sakai; Smucker et al. on randomisation tests) was not fetched in this session.
- I found no recent (2024–2026) table benchmark paper that reports per-query significance tests. [OPEN]
