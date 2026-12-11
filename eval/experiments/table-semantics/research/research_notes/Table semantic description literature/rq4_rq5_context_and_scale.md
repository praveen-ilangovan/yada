# RQ4/RQ5: Context outside the table, and handling large tables without presenting every cell

Research date: 2026-12-10. Scope: (a) how much information outside a table (captions, titles, section headings, footnotes, prose, metadata) a model needs to understand the table; (b) how large tables are handled without presenting every cell, and the measured trade-offs.

Evidence labels used: **[EMP]** empirically established (a measured result in a cited source); **[DOC]** documented practice (a method described in a source, not an effect measured against alternatives); **[HYP]** hypothesis; **[INT]** our interpretation; **[OPEN]** open question.

Verification note: every numbered finding below was read from the source's arXiv/ACL page or full HTML text during this session. Where only an abstract was read, this is stated. Items the brief named but that I could not verify in this session are listed under Gaps. I did not record any result for them.

---

## (a) How much context outside the table is needed for a model to understand it?

### Takeaway
Only one source read here directly ablates table context against a description-like generation target. ToTTo (Wikipedia, page title plus section title) shows large gains from adding that metadata: +7.0 BLEU and +10.0 PARENT on highlighted subtables, and +5.9 BLEU and +8.5 PARENT on full tables. Most other "table + text" work (hybrid QA, financial reports, column type annotation) uses context without isolating its effect. I found no study that isolates footnotes, and none that ablates captions for LLM table understanding.

### Source records

**1. ToTTo: A Controlled Table-To-Text Generation Dataset**
- Authors and organisation: Parikh, Wang, Gehrmann, Faruqui, Dhingra, Yang, Das (Google Research). EMNLP 2020. arXiv:2004.14373, submitted 2020-04-29, v3 2020-10-06. [Abstract](https://arxiv.org/abs/2004.14373), [full text](https://arxiv.org/html/2004.14373v3)
- Objective: controlled table-to-text. Given a Wikipedia table and highlighted cells, generate a one-sentence description.
- Method: the metadata is the page title, the section title and up to the first two sentences of section text, prepended to the table. The authors state that "the table section text is ignored, since it is usually missing or irrelevant", so in practice only the page and section titles are used. — [ToTTo full text](https://arxiv.org/html/2004.14373v3)
- Findings **[EMP]**: BERT-to-BERT (Books), multiple references, Table 10 — [ToTTo full text](https://arxiv.org/html/2004.14373v3)

  | Input | BLEU | PARENT |
  |---|---|---|
  | subtable with metadata | 43.9 | 52.6 |
  | subtable without metadata | 36.9 | 42.6 |
  | full table with metadata | 26.8 | 30.7 |
  | full table without metadata | 20.9 | 22.2 |

- Metadata helps in both formats. Restricting the input to the relevant subtable helps more than metadata does: full table to subtable is +17.1 BLEU with metadata. **[EMP]** — [ToTTo](https://arxiv.org/html/2004.14373v3)
- The paper's linguistic analysis reports that 82% of examples require reference to the page title and 19% to the section title. **[EMP, as reported]** I read this figure through the fetch summary only and did not see the table directly; verify it before quoting. — [ToTTo](https://arxiv.org/html/2004.14373v3)
- Limitations: Wikipedia only; one-sentence targets about highlighted cells rather than whole-table descriptions; fine-tuned BERT-to-BERT rather than a modern LLM; BLEU and PARENT are surface metrics.
- Applicability to YADA: the strongest direct evidence that title and section-heading context improves fidelity of generated table text. It also suggests that "describe everything at once" (full table) is harder than describing a focused region. **[INT]**

**2. Table Meets LLM: Can Large Language Models Understand Structured Table Data? A Benchmark and Empirical Study (SUC)**
- Authors and organisation: Sui et al. (National University of Singapore, Microsoft, The University of Hong Kong). WSDM '24, March 2024. arXiv:2305.13062. [Full text](https://arxiv.org/html/2305.13062v5)
- Objective: probe LLM structural understanding of tables with seven tasks: table partition, cell lookup, reverse lookup, column retrieval, row retrieval, size detection and merged cell detection. Also test prompt design and "self-augmented" prompting.
- Models: GPT-3.5 (text-davinci-003), and GPT-4 on 300-sample subsets.
- Findings **[EMP]** — all from [Table Meets LLM](https://arxiv.org/html/2305.13062v5):
  - **Order of context**: placing external information (for example the question) after the table reduced overall performance by 6.81%. The authors suggest putting context before the table.
  - **Self-augmented prompting**: the model first generates structural knowledge (format explanation, critical values/ranges, structural description), which is then fed back into a second prompt. Gains over 1-shot: TabFact +2.31%, HybridQA +2.13%, SQA +2.72%, FEVEROUS +0.84%, ToTTo +5.68%. Critical values/ranges identification gave an overall 3.26% improvement across tasks.
  - **Size information**: removing table-size information caused a small drop (about 0.4% overall). Adding size and merged-cell positions helped downstream performance.
  - **Partition marks and format explanations**: these hurt cell lookup ("may bias the searching and retrieval process") but helped merged cell detection. Manually written format explanations hurt FEVEROUS, which the authors attribute to irregular table structure.
  - **Captions**: the paper does not ablate captions. Its ethics section says metadata such as column names and data types matters and is task-dependent, and leaves this for future work.
- Applicability to YADA **[INT]**: deterministic metadata (shape, merged cells) is cheap and helps a little. Placing document context before the table is supported. Self-generated "critical values/ranges" is effectively an LLM-computed column profile, and it helped most on ToTTo, the only description task in that set.

**3. Sato: Contextual Semantic Type Detection in Tables**
- Authors and organisation: Zhang, Suhara, Li, Hulsebos, Demiralp, Tan (Megagon Labs / MIT). VLDB 2020. arXiv:1911.06311. [Abstract](https://arxiv.org/abs/1911.06311)
- Method **[DOC]**: a hybrid column type annotator that combines single-column features with table-level context (a topic model over the whole table plus structured prediction across columns).
- Findings **[EMP]**: support-weighted F1 0.925 and macro-average F1 0.735, which the authors say exceed the state of the art "by a significant margin". The abstract does not give the share of the improvement due to context alone. The paper reports component ablations that I did not read. — [Sato](https://arxiv.org/abs/1911.06311)
- Applicability **[INT]**: for heterogeneous or sparse columns, other columns in the same table act as context for interpreting each column. This is evidence for intra-table context, not document context.

**4. Open Domain Question Answering over Tables via Dense Retrieval**
- Authors and organisation: Herzig, Müller, Krichene, Eisenschlos (Google). NAACL 2021. arXiv:2103.12011. [Abstract](https://arxiv.org/abs/2103.12011)
- Findings **[EMP]**: a retriever "designed to handle tabular context" improves recall@10 from 72.0 to 81.1, and end-to-end exact match from 33.8 to 37.7, over a BERT-based retriever. These figures compare retrievers, not context fields. I did not verify from the full text which context fields (page title, section title) are encoded, or whether they were ablated. — [Herzig et al.](https://arxiv.org/abs/2103.12011)

**5. Benchmarking Table Comprehension in the Wild (TableQuest)**
- Authors and organisation: Pan, Zhu, Xie, Liu (Boson AI / University of Toronto). arXiv:2412.09884, 2024-12-13. [Full text](https://arxiv.org/html/2412.09884v1)
- Method **[DOC]**: QA over annual financial filings, with the surrounding text "context" included in the prompt. Average table size is about 10–11 rows by 13–14 columns. Truncation at 16k tokens affected under 2% of samples.
- No ablation with and without surrounding text, and footnotes are not mentioned. **[EMP: absence]** — [TableQuest](https://arxiv.org/html/2412.09884v1)

**6. Towards Table-to-Text Generation with Numerical Reasoning (numericNLG)**
- Authors and organisation: Suadaa, Kamigaito, Funakoshi, Okumura, Takamura. ACL-IJCNLP 2021. DOI [10.18653/v1/2021.acl-long.115](https://aclanthology.org/2021.acl-long.115/)
- **[DOC]**: a dataset pairing scientific tables with descriptive paragraphs from papers. The authors concede the generated text "still lacks fidelity to the table contents". I read only the abstract, so whether captions are inputs and whether they were ablated is unverified. — [ACL Anthology](https://aclanthology.org/2021.acl-long.115/)

### Cited Findings (summary)
- Adding page title and section title to the table input raised BLEU from 36.9 to 43.9 and PARENT from 42.6 to 52.6 on highlighted subtables, and BLEU from 20.9 to 26.8 and PARENT from 22.2 to 30.7 on full tables. **[EMP]** — [ToTTo](https://arxiv.org/html/2004.14373v3)
- ToTTo discards section body text as "usually missing or irrelevant". This is a design decision, not an ablation. **[DOC]** — [ToTTo](https://arxiv.org/html/2004.14373v3)
- Putting external information after the table cost 6.81% overall on SUC. **[EMP]** — [Table Meets LLM](https://arxiv.org/html/2305.13062v5)
- LLM-generated structural self-augmentation (including critical values and ranges) gave +5.68% on ToTTo and +0.84% to +2.72% on QA and fact-verification sets. **[EMP]** — [Table Meets LLM](https://arxiv.org/html/2305.13062v5)
- Removing table-size metadata cost about 0.4%. **[EMP]** — [Table Meets LLM](https://arxiv.org/html/2305.13062v5)
- Table-level context in column typing contributes to F1 0.925 (weighted) and 0.735 (macro). The share due to context is not separated in the abstract. **[EMP, partial]** — [Sato](https://arxiv.org/abs/1911.06311)
- A financial-report table benchmark includes surrounding text but does not measure its effect, and does not address footnotes. **[EMP: absence]** — [TableQuest](https://arxiv.org/html/2412.09884v1)
- A search for caption ablations in LLM table understanding found no clean study. One hit was an EMNLP 2026 paper, "CAPTR", described in a search snippet as using captions to prune tables, where detailed captions allow more aggressive pruning. **I could not read the PDF**, so treat this as **unverified**. — [ACL Anthology PDF](https://aclanthology.org/2026.emnlp-main.826.pdf)

### Inferences
- **[INT]** Titles and section headings are the context with the best-measured value, at least for Wikipedia-style one-sentence descriptions, and they are cheap: they are deterministic metadata from the document parse. This supports YADA always including the document title, the heading path and the caption.
- **[INT]** Restricting input to the relevant region helped more than adding metadata (ToTTo). For whole-table descriptions this argues for describing per region or per column group, then composing, rather than one pass over the whole table.
- **[HYP]** Surrounding prose is less reliably useful than titles. ToTTo found section text "usually missing or irrelevant", but Wikipedia section text differs from scientific or financial prose, which often defines abbreviations and units. This needs testing on YADA's documents.
- **[HYP]** Footnotes carry units, restatements, exclusions and definitions that change what a cell means. No study measured this (see Gaps), so including footnotes is a principled default, not an evidence-based one.
- **[INT]** Context goes before the table, per the 6.81% ordering effect. That was measured for questions, not for document context, so the transfer is our interpretation.

### Gaps
- **[OPEN]** No source found that isolates **footnotes or table notes** (financial or scientific) and measures their effect. The search surfaced financial benchmarks (TableQuest, FinTagging, FAITH, FinAR-Bench), but none, as far as I could read, ablates footnotes.
- **[OPEN]** No verified **caption ablation for LLMs**. The CAPTR (EMNLP 2026) claims could not be read.
- Not verified this session, so no results are recorded:
  - SciGen (Moosavi et al. 2021) and its input context.
  - SciCap-style captioning with paragraph context; the main works are on figures, not tables.
  - TAT-QA, FinQA, HybridQA, MultiHiertt, and whether any of them ablates text versus table.
  - TabFact with and without captions.
  - Which fields Herzig et al. encode for dense retrieval.
  - Table union and discovery metadata studies.
  - The context ablation numbers inside Sato's full paper.
- **[OPEN]** Nearly all measured effects are on QA, fact verification or one-sentence generation. None measures whole-table *description* faithfulness as YADA defines it.
- Contradiction or tension: Table Meets LLM found that extra structural cues such as partition marks and format explanations *hurt* some tasks (cell lookup, FEVEROUS) while helping others. "More context" is not monotonically better. **[EMP]** — [Table Meets LLM](https://arxiv.org/html/2305.13062v5)

---

## (b) How are large tables handled without presenting every cell, and what are the measured trade-offs?

### Takeaway
Feeding the full table fails at scale. TableRAG reports ReadTable at 1.5–9.1% exact match on tables averaging about 60–80k rows, and Chain-of-Table's baselines collapse above 4k tokens. The measured winners are:
- **Schema plus statistics plus retrieved distinct values** (TableRAG): 42–49% exact match, independent of table size in token cost.
- **Structural compression** (SpreadsheetLLM): about 25x fewer tokens with detection F1 going *up*.
- **Decomposition into sub-tables** (Chain-of-Table, TabSQLify, CABINET).

All of these are evaluated on QA or table detection, not on whole-table description, and most are query-conditioned. YADA has no query at description time.

### Source records

**7. SpreadsheetLLM: Encoding Spreadsheets for Large Language Models (SheetCompressor)**
- Authors and organisation: Dong, Zhao, Tian, Xiong, Xia, Zhou, Lin, Cambronero, He, Han, Zhang (Microsoft). arXiv:2407.09025, v1 2024-07-12, v2 2025-04-02. [Abstract](https://arxiv.org/abs/2407.09025), [full text](https://arxiv.org/html/2407.09025v2)
- Method **[DOC]**:
  - **Structural-anchor extraction**: keep rows and columns within k of heterogeneous boundary rows and columns. k=4 is chosen, which preserves "over 97% of the border rows and columns"; extraction filters out 75% of content.
  - **Inverted-index translation**: lossless. A dictionary from value to address ranges, merging identical values and dropping empty cells.
  - **Data-format-aware aggregation**: groups adjacent cells by number-format type (Year, Integer, Float, Percentage, Scientific, Date, Time, Currency, Email, Others). The first nine types cover about 55% of cells.
- Token compression, Table 1, test set **[EMP]** — [SpreadsheetLLM](https://arxiv.org/html/2407.09025v2):

  | Modules | Tokens | Ratio |
  |---|---|---|
  | None | 1,548,577 | 1.00x |
  | Anchors | 350,946 | 4.41x |
  | Inverted index | 580,912 | 2.67x |
  | Format aggregation | 213,890 | 7.24x |
  | Anchors + index | 103,880 | 14.91x |
  | Anchors + aggregation | 96,365 | 16.07x |
  | Index + aggregation | 211,445 | 7.32x |
  | All three | 62,469 | 24.79x (about 96% reduction) |

- Table detection F1 **[EMP]** (vanilla, then compressed):
  - GPT-4 in-context: 0.154, then 0.410.
  - Fine-tuned GPT-4: 0.520, then 0.759; 0.789 without aggregation, the headline "78.9%".
  - Fine-tuned Llama3: 0.471, then 0.719.
  - Fine-tuned Mistral-v2: 0.542, then 0.726.
  - TableSense-CNN baseline: 0.666.
- Anchor neighbourhood k: k=2 gives 0.712, k=4 gives 0.759, k=8 gives 0.744. **[EMP]**
- Spreadsheet QA, 307 items from 64 spreadsheets **[EMP]**: GPT-4 0.466; GPT-4 with compression 0.684; with compression and fine-tuning 0.743; Binder 0.622; TaPEx 0.378.
- Trade-offs and limitations **[EMP/DOC]**:
  - Format aggregation lowered detection F1 slightly (0.789 to 0.759); NFS types appear harder for LLMs to interpret.
  - Adding cell formatting dropped fine-tuned GPT-4 from 0.520 to 0.315.
  - Colours and borders are not encoded.
  - Extraction can lose information, so the QA pipeline re-encodes the detected table without extraction.
  - There is no semantic compression of natural-language cells.
- Applicability to YADA **[INT]**:
  - The inverted index is a lossless way to show the distinct values of sparse or repetitive tables.
  - Format aggregation is a deterministic "column profile by type".
  - Both are directly reusable. The evaluation, however, is detection and QA, not description.

**8. TableRAG: Million-Token Table Understanding with Language Models**
- Authors and organisation: Chen, Miculicich, Eisenschlos, Wang, Wang, Chen, Fujii, Lin, Lee, Pfister (Google Cloud AI Research / National Taiwan University). NeurIPS 2024. arXiv:2410.04739. [Full text](https://arxiv.org/html/2410.04739v3)
- Method **[DOC]**:
  - An LM expands the question into schema queries and cell queries.
  - **Schema retrieval** returns the column name, data type and example values: min and max for numeric and datetime columns, and the top-3 most frequent categories for categorical columns.
  - **Cell retrieval** searches a database of distinct column-value pairs, capped by an encoding budget B=10,000 that keeps the most frequent values.
  - A program-aided ReAct solver answers. Top K=5.
- Benchmarks **[DOC]**:
  - ArcadeQA: 48 tables, 130 questions, average 79,376 rows by 20.5 columns, about 50.6k distinct values.
  - BirdQA: 53 tables, 308 questions, average 62,813 rows by 11.1 columns.
  - Synthetic TabFact up to 1,000 by 1,000.
- Exact match, ArcadeQA / BirdQA **[EMP]** — [TableRAG](https://arxiv.org/html/2410.04739v3):

  | Method | GPT-3.5 Turbo | Gemini 1.0 Pro | Mistral Nemo |
  |---|---|---|---|
  | ReadTable (full table) | 4.6 / 9.1 | 1.5 / 4.9 | 5.4 / 8.4 |
  | ReadSchema (names and types only) | 43.1 / 40.3 | 30.8 / 31.8 | 32.3 / 35.7 |
  | RandRowSampling (K=30) | 42.3 / 34.7 | 20.8 / 25.3 | 28.5 / 33.4 |
  | RowColRetrieval | 37.7 / 39.6 | 16.9 / 21.8 | 30.0 / 36.4 |
  | TableRAG | 49.2 / 45.5 | 42.3 / 44.2 | 46.2 / 45.1 |

- Ablations **[EMP]**:
  - Schema retrieval adds up to 9.4 points and cell retrieval up to 11.5 points.
  - Embedding retrieval beats BM25 (49.2 vs 37.7 on ArcadeQA).
  - Larger K lengthens prompts without consistently improving accuracy.
  - Scaling synthetic TabFact to 1,000 by 1,000 reduced TableRAG "moderately from 83.1 to 68.4". ReadTable was infeasible at 100 by 100 and beyond.
- Token complexity **[DOC]**: TableRAG uses O(min(D, B)) encoding and O(K) reasoning tokens, independent of the N by M table size. ReadSchema is O(M) but has no cell content.
- Limitations (from the paper) **[DOC]**:
  - If nearly all values are distinct, cell retrieval approaches O(NM), and frequency truncation "could lose key information".
  - Evaluated only on QA and verification.
  - No error bars.
  - Code and data not released at the time.
- Applicability **[INT]**:
  - The schema-plus-statistics representation (type, min/max, top-3 categories) is query-independent and could serve directly as the "profile" input for a description.
  - Cell retrieval is query-dependent, so YADA would need a different selector at description time.
  - ReadSchema alone was surprisingly competitive (43.1 vs 49.2 on Arcade with GPT-3.5). Headers carry much of the signal for QA, which does not prove they suffice for faithful description.

**9. Chain-of-Table: Evolving Tables in the Reasoning Chain for Table Understanding**
- Authors and organisation: Wang, Zhang, Li, Eisenschlos, Perot, Wang, Miculicich, Fujii, Shang, Lee, Pfister (UCSD / Google). arXiv:2401.04398, January 2024 (ICLR 2024; the venue is not printed on the page I read). [Full text](https://arxiv.org/html/2401.04398)
- Method **[DOC]**: the LLM iteratively applies table operations (f_add_column, f_select_row, f_select_column, f_group_by, f_sort_by) to shrink and reshape the table before answering.
- WikiTQ accuracy by table size, PaLM 2 **[EMP]** — [Chain-of-Table](https://arxiv.org/html/2401.04398):

  | Method | Small (<2k tokens) | Medium (2k–4k) | Large (>4k) |
  |---|---|---|---|
  | Binder | 56.54 | 26.13 | 6.41 |
  | Dater | 62.50 | 42.34 | 34.62 |
  | Chain-of-Table | 68.13 | 52.25 | 44.87 |

- Ablations **[EMP]**: removing f_group_by caused the largest WikiTQ drop (−5.43); removing f_select_row the largest TabFact drop (−4.40).
- Applicability **[INT]**: every method degrades sharply with size even at under 4k-token scale. Group-by (an aggregated representation) matters. These are QA results.

**10. CABINET: Content Relevance based Noise Reduction for Table Question Answering**
- Authors and organisation: Patnaik, Changwal, Aggarwal, Bhatia, Kumar, Krishnamurthy (Adobe). ICLR 2024 spotlight. arXiv:2402.01155. [Abstract](https://arxiv.org/abs/2402.01155)
- Method **[DOC]**: an unsupervised relevance scorer, trained jointly with the QA LLM, weights table content, aided by a weakly supervised parser that highlights relevant rows and columns.
- Findings: the abstract claims state of the art on WikiTQ, FeTaQA and WikiSQL, greater robustness to noise, and retained gains across table sizes. I read only the abstract, so no numbers are recorded. **[EMP, numbers unverified]**

**11. TabSQLify: Enhancing Reasoning Capabilities of LLMs Through Table Decomposition**
- Authors and organisation: Nahid, Rafiei (University of Alberta). NAACL 2024. arXiv:2404.10150. [Abstract](https://arxiv.org/abs/2404.10150)
- Method **[DOC]**: text-to-SQL selects a sub-table relevant to the question, and the LLM reasons over it.
- Findings **[EMP]**: WikiTQ 64.7% and TabFact 79.5%. The abstract says the reduction in table size is "significant" but gives no percentage on the page I read.

**12. TQA-Bench and related scaling observations**
- TQA-Bench (arXiv:2411.19504): a multi-table QA benchmark with context lengths of 8K to 64K tokens, built to measure scaling. **[DOC]** — [TQA-Bench](https://arxiv.org/html/2411.19504v1)
- A search snippet relayed per-size accuracy declines, including a sharp drop beyond 4K input for column subtraction, except for GPT-4o-mini. I did not read the full paper, so treat the specific numbers as **unverified**.

### Cited Findings (summary)
- The full table in the prompt is not viable at scale: 1.5–9.1% exact match on tables averaging 63k–79k rows. **[EMP]** — [TableRAG](https://arxiv.org/html/2410.04739v3)
- **Headers or schema only** reached 30.8–43.1% on the same benchmarks, far above full-table input and competitive with random row sampling. **[EMP]** — [TableRAG](https://arxiv.org/html/2410.04739v3)
- **Random row sampling** (30 rows) was at best equal to schema-only and often worse (Gemini 20.8 vs 30.8 on Arcade). **[EMP]** — [TableRAG](https://arxiv.org/html/2410.04739v3)
- **Schema plus per-column statistics plus distinct-value retrieval** performed best: 42.3–49.2 on Arcade and 44.2–45.5 on Bird. It degraded from 83.1 to 68.4 on 1,000 by 1,000 synthetic tables. **[EMP]** — [TableRAG](https://arxiv.org/html/2410.04739v3)
- **Structural compression**: 24.79x fewer tokens while table detection F1 *rose* (GPT-4 in-context 0.154 to 0.410). Format aggregation trades a little accuracy (0.789 to 0.759) for compression. Adding format and styling hurt (0.520 to 0.315). **[EMP]** — [SpreadsheetLLM](https://arxiv.org/html/2407.09025v2)
- **Decomposition** via operations, including group-by, kept 44.87% on >4k-token WikiTQ tables, against 6.41% for Binder. **[EMP]** — [Chain-of-Table](https://arxiv.org/html/2401.04398)
- **Focusing on a region** beats the full table even for generation (ToTTo full table 26.8 BLEU vs subtable 43.9). **[EMP]** — [ToTTo](https://arxiv.org/html/2004.14373v3)
- **LLM-generated critical values and ranges** (a profile) improved downstream tasks by 3.26% overall. **[EMP]** — [Table Meets LLM](https://arxiv.org/html/2305.13062v5)

### Inferences
- **[INT]** A query-independent "table card" fits the evidence for YADA's description use case. It would hold:
  - The heading path and caption.
  - The shape.
  - The header hierarchy.
  - Per-column type and format class (SpreadsheetLLM's format aggregation).
  - For numeric columns: min, max and null rate.
  - For categorical columns: top-k values or all distinct values when that count is small (TableRAG schema retrieval, SpreadsheetLLM inverted index).

  Most of this is deterministic. Of the components above, only "schema-only" and "schema + statistics" have measured value, and only on QA.
- **[INT]** Evidence ranks random head/tail row sampling below schema-plus-statistics, which matters for YADA's 1,000-row by 100-column target.
- **[HYP]** For wide tables (100 columns), schema retrieval's column F1 of 36.6–48.8 suggests that even header selection is lossy. A description would therefore need to enumerate all columns, perhaps grouped, rather than retrieve a subset.
- **[HYP]** The inverted index (value to address ranges) should compress sparse and repetitive tables well, because it drops empty cells. It degrades toward O(NM) when most values are distinct, the same limit TableRAG notes.
- **[INT]** All measured trade-offs are QA, fact verification or detection accuracy against tokens. None measures *semantic coverage* or *information loss* of a description directly. YADA must build that evaluation itself, for example checking which columns, entities and value ranges the description mentions against a deterministic profile.

### Gaps
- **[OPEN]** No source read here evaluates large-table handling for **description or summarisation**. All are QA, verification or detection.
- **[OPEN]** No verified evidence on **stratified or semantic row sampling**, **bounded visual representations** (cropping or tiling page images of tables), or **multi-page table stitching** effects.
- Named in the brief but **not verified this session**, so no results are recorded:
  - Dater (beyond its numbers as a baseline in Chain-of-Table).
  - TableMaster, Table-Critic, TableLoRA, TabLib.
  - MMQA, DataBench, TableBench, "LongTableBench".
  - Full CABINET numbers.
  - TabSQLify size-reduction percentages.
  - TQA-Bench per-size numbers.
  - The EMNLP 2026 CAPTR paper and the "TableRouter" (arXiv:2611.32006) paper, both seen only as search results.
- Data-quality caveat: TableRAG states ArcadeQA's maximum as "77 million cells", which looks inconsistent with its average table statistics. Treat that figure with caution. — [TableRAG](https://arxiv.org/html/2410.04739v3)
- Comparability warning: the numbers above come from different tasks and metrics (exact match, F1, BLEU/PARENT, accuracy) and must not be compared across sources.
