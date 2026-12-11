# RQ1: Input representations of tables for LLM/VLM semantic understanding

Notes compiled 2026-12-10. Each source below was opened on arXiv (abstract page and/or full HTML) during this session. Numbers are quoted only as the source reports them. Some details come from the full-text HTML pages via a summarising fetch tool; the inconsistencies it found inside papers are recorded as found. Labels: [EMPIRICAL] = empirically established in the cited study (within its setting); [PRACTICE] = documented practice; [HYPOTHESIS] = the authors' hypothesis; [INTERP] = our interpretation; [OPEN] = open question.

**The caveat that matters most for YADA.** Every comparative study found evaluates question answering, fact verification, structural probe tasks (cell lookup, size detection, transposition) or table reconstruction. **None evaluates open-ended "what knowledge does this table make available" description.** The closest tasks are table-to-text (ToTTo, HiTab_T2T, E2E, LogicNLG), which are scored with BLEU against single-sentence highlights. That is a weak proxy for a faithful, complete description. Format rankings also flip across tasks, models and datasets, so results must not be compared across different tasks or datasets.

### Source register (verified to exist)

| # | Source | Authors / org | Date | ID / URL | Venue as stated |
|---|---|---|---|---|---|
| S1 | Table Meets LLM: Can LLMs Understand Structured Table Data? A Benchmark and Empirical Study | Sui, Zhou, Zhou, Han, Zhang (Microsoft) | arXiv 22 May 2023; v5 17 Jul 2024 | arXiv:2305.13062 https://arxiv.org/abs/2305.13062 | WSDM 2024 (per arXiv comments) |
| S2 | Tabular Representation, Noisy Operators, and Impacts on Table Structure Understanding Tasks in LLMs | Singha, Cambronero, Gulwani, Le, Parnin (Microsoft) | 16 Oct 2023 | arXiv:2310.10358 https://arxiv.org/abs/2310.10358 | arXiv preprint (no venue on page) |
| S3 | Tables as Texts or Images: Evaluating the Table Reasoning Ability of LLMs and MLLMs | Deng, Sun, He, Sikka, Chen, Ma, Zhang, Mihalcea | v1 19 Feb 2024; v5 17 Oct 2024 | arXiv:2402.12424 https://arxiv.org/abs/2402.12424 | Findings of ACL 2024 |
| S4 | Multimodal Table Understanding (Table-LLaVA / MMTab) | Zheng, Feng, Si, She, Lin, Jiang, Wang | 12 Jun 2024 | arXiv:2406.08100 https://arxiv.org/abs/2406.08100 | ACL 2024 main |
| S5 | Rethinking Tabular Data Understanding with Large Language Models | Liu (UCSD), Wang (USC), Chen (UC Davis) | 27 Dec 2023 | arXiv:2312.16702 https://arxiv.org/abs/2312.16702 | arXiv preprint (page shows no venue; widely cited as NAACL 2024, not verified here) |
| S6 | LLMs on Tabular Data: Prediction, Generation, and Understanding – A Survey | Fang, Xu, Tan, Zhang, Hu, Qi, Nickleach, Socolinsky, Sengamedu, Faloutsos (Amazon et al.) | v4 21 Jun 2024 | arXiv:2402.17944 https://arxiv.org/html/2402.17944 | OpenReview thread linked; venue not stated on page |
| S7 | TableVQA-Bench: A VQA Benchmark on Multiple Table Domains | Kim, Yim, Song | 30 Apr 2024 | arXiv:2404.19205 https://arxiv.org/abs/2404.19205 | Technical report |
| S8 | RealHiTBench: A Comprehensive Realistic Hierarchical Table Benchmark | Wu et al. (Zhejiang Univ.; vivo) | v2 14 Dec 2025 (v1 Jun 2025) | arXiv:2506.13405 https://arxiv.org/abs/2506.13405 | Page names no venue; a search snippet says ACL 2025 (unverified) |
| S9 | TABVERSE: Benchmarking Cross-Format Table Understanding in LLMs and VLMs | Ahsan, Ahmad, Hee, Lee, Nakov | 8 Jun 2026 | arXiv:2606.09578 https://arxiv.org/abs/2606.09578 | Submitted to ARR May 2026 (not peer-reviewed yet) |
| S10 | LTEM: LLM-Friendly Table-Enhanced Markdown for Table Understanding and Generation | Kim, Kang, Jung (Chungnam Nat. Univ.; EurekaAI) | v2 24 Oct 2026 | arXiv:2610.29188 https://arxiv.org/html/2610.29188 | Preprint |

Sources I could **not** verify in this session (do not cite without checking):
- "Is Table Reasoning Sensitive to Serialization?" No paper with this title was found in my searches. Treat it as unverified.
- TableBench (I did not open it; it is a reasoning benchmark and as far as I know not a format comparison).
- The Lu et al. survey (not opened).
- HiTab and AIT-QA original papers (not opened). They appear here only as datasets used in S4, S10 and in S6's summaries.
- Search snippets only, not opened: DeepTable (arXiv 2609.07707, tree-path encoding of headers), JTON (arXiv 2604.05865, token-efficient JSON), "Serialization Sensitivity as a First-Order Retrieval Variable" (arXiv 2604.24040, presumably), ASTRA (arXiv 2604.08999), and the survey arXiv 2508.00217.

---

## Q1. What published studies compare text serialisations (linearised, Markdown, HTML, XML, CSV/TSV, JSON, DFLoader, NL templates, key-value) and images, and what did they find?

### Takeaway
There is no universal best format. HTML/XML did best on GPT-3.5 structural probes and QA in S1. DFLoader/JSON did best, and Markdown worst, on flat Kaggle tables in S2. GPT models were largely insensitive to text format in S3. On modern frontier models, HTML, Markdown, MultiMarkdown and CSV are within about 0.5 nEM of each other on synthetic tables (S10). The findings conflict, and the conflicts follow task, model generation and table type.

### Cited Findings
- **S1 (Sui et al.), method** [EMPIRICAL]. Formats compared: NL+Sep, Markdown, JSON, XML, HTML. CSV and XLSX are listed but no results are reported. There are 7 "structural understanding capability" (SUC) tasks: table partition, cell lookup, reverse lookup, column retrieval, row retrieval, size detection, merged-cell detection. They use 1,500 Wikipedia tables per task, sampled from TabFact, FEVEROUS, SQA, HybridQA and ToTTo. Models: GPT-3.5 (text-davinci-003); GPT-4 on a 300-sample subset only. Temperature 0, single run. — [S1 full text](https://ar5iv.labs.arxiv.org/html/2305.13062)
- **S1, SUC accuracy by format (GPT-3.5, 1-shot)** [EMPIRICAL]. HTML: partition 96.67, cell lookup 44.00, reverse lookup 47.33, column retrieval 63.33, row retrieval 42.00, size detection 67.00, merged cell 76.67. NL+Sep: 93.00 / 39.67 / 52.00 / 60.67 / 31.00 / 42.00 / 71.33. Markdown: 92.33 / 43.33 / 51.00 / 35.33 / 42.33 / 40.67 / 78.00. The authors state: "using markup languages, specifically HTML, outperforms 'NL+Sep' with a 6.76% improvement." — [S1](https://ar5iv.labs.arxiv.org/html/2305.13062)
- **S1, downstream results by format (GPT-3.5)** [EMPIRICAL]. TabFact: HTML 71.33 vs NL+Sep 70.26 vs Markdown 68.40. ToTTo BLEU-4 (the only generation task): NL+Sep 12.70, HTML 12.30, Markdown 8.57, JSON 8.82, XML 8.82. So on the description-like task, HTML did not win. — [S1](https://ar5iv.labs.arxiv.org/html/2305.13062)
- **S1, why HTML helps** [HYPOTHESIS]. The authors attribute it to heavy web and code data in pretraining. This was not tested. — [S1](https://ar5iv.labs.arxiv.org/html/2305.13062)
- **S1, prompt-design ablations** [EMPIRICAL]. Removing the 1-shot example caused the largest drops (size detection −50.33, merged cell −38.67; average −30.38%). The authors conclude that "learning structural information is highly dependent on in-context learning." Removing partition marks helped cell lookup (+15.00) but hurt merged-cell detection (−6.33). Format explanations helped some tasks and hurt cell lookup. — [S1](https://ar5iv.labs.arxiv.org/html/2305.13062)
- **S1, internal inconsistencies** (reported by the fetch of the full text). The text cites 65.43% as the best configuration, while Table 3's HTML baseline averages about 62.4%. The FEVEROUS gain is +0.84% in the abstract but +0.76/+1.72 in Table 4. — [S1](https://ar5iv.labs.arxiv.org/html/2305.13062)
- **S2 (Singha et al.), method** [EMPIRICAL]. 8 formats: DFLoader (pandas code), JSON, Data-Matrix, Markdown, CSV, TSV, HTML, HTML-no-space. Tasks: fact-finding (navigation, column lookup, row lookup, data-type lookup) and transformation (reconstruction, transpose, column reorder). Model: text-davinci-003 only. Data: small Kaggle datasets with flat tables and one header row (Titanic, Iris, Wine, etc.). HTML had fewer test cases because of token limits. — [S2 full text](https://ar5iv.labs.arxiv.org/html/2310.10358)
- **S2, results** [EMPIRICAL]. Fact-finding pass@1 overall: DFLoader 79.79 (best), JSON 77.93, TSV 75.8, CSV 75.78, Data-Matrix 72.64, HTML-no-space 72.00, HTML 71.4, Markdown 67.32 (worst). Transformation F1: DFLoader 98.55, JSON 94.89, CSV 89.55, Markdown 36.11. The authors state that "HTML does not seem to provide the best performance", contradicting S1. They also say Markdown "should not be used for prompts for tabular data." — [S2](https://ar5iv.labs.arxiv.org/html/2310.10358)
- **S3 (Deng et al.), method** [EMPIRICAL]. Five text representations: Vanilla-T, Row-Identifier, Bracket, Column-JSON, Row-JSON. Three image representations: Vanilla-V, Column-Color, Row-Color. Datasets: WikiTQ, FinQA, TabFact, E2E, ToTTo, LogicNLG, with only 100 random test examples each. Models: GPT-3.5, GPT-4, Gemini Pro, Llama-2 7/13/70B; GPT-4o, Llama-3 and Gemma in the appendix. Only GPT-4 and Gemini Pro received image input. — [S3 full text](https://arxiv.org/html/2402.12424v5)
- **S3, results** [EMPIRICAL]. "Different table representations do not affect the performance of GPT models much." Bracket helps Gemini and Llama-2. Gemini scored 57.3% with Bracket+CoT vs 38.4% with Bracket and vanilla prompting, so prompting effects can exceed format effects. Image vs text for GPT-4/Gemini is "comparable" overall: images were better on FinQA, text better on WikiTQ and TabFact. — [S3](https://arxiv.org/html/2402.12424v5)
- **S10 (LTEM), STB synthetic benchmark** [EMPIRICAL; self-reported by authors proposing a new format]. 1,089 tables and 4,356 QA pairs across complexity levels L1–L6. Five models: GPT-5, Gemini 2.5 Pro, Llama-4-Maverick, Qwen3-235B-A22B-Instruct-2507, DeepSeek-R1. Average nEM: LTEM 0.813, HTML 0.812, MultiMarkdown 0.810, Markdown 0.810, CSV 0.808, LaTeX 0.777. — [S10](https://arxiv.org/html/2610.29188)
- **S6 (Fang et al. survey), catalogue of formats** [PRACTICE]. The survey lists the text serialisations used in the literature: DFLoader, JSON, Data Matrix, Markdown, LaTeX, X-separated, attribute-value pairs, HTML, and natural-language template sentences. It also lists embedding-based encoders (TAPAS, TaBERT, TURL, TUTA, etc.) and graph/tree representations, which it calls "less explored". — [S6](https://arxiv.org/html/2402.17944)
- **S6, findings it summarises from other work** [secondary, not verified at origin]. Dinh et al. (2022): natural-sentence serialisation beats equation-style serialisation. Hegselmann et al. (2023, TabLLM): a textual feature enumeration performed best, and LLM-generated serialisations were "unfaithful" and hallucinated. — [S6](https://arxiv.org/html/2402.17944)

### Inferences
- [INTERP] HTML's advantage in S1 comes from 2023 GPT-3.5 completion models. On 2025–26 frontier models (S10, S9), the gap between HTML, Markdown and CSV on simple tables is near zero. The newer the model, the less format choice matters for flat tables.
- [INTERP] S1's ToTTo result is the only format comparison on a generation task among the sources found. There, NL+Sep ≈ HTML > JSON/XML/Markdown. This is weak but directionally relevant evidence for description: markup formats did not obviously help sentence generation.
- [INTERP] The S1/S2 contradiction (HTML best vs DFLoader/JSON best, Markdown worst) is plausibly explained by table type and task type. S1 used Wikipedia tables with merged cells and partition tasks. S2 used flat numeric Kaggle tables and transformation tasks. Both used a single GPT-3-era model.

### Gaps
- [OPEN] No study found compares formats on open-ended table *description*, or measures completeness or faithfulness of the knowledge a description makes available.
- Natural-language templates and per-cell header-path / key-value formats have not been directly compared against Markdown/HTML in a verified study. Attribute-value pairs appear only in S6's catalogue. Token-efficient JSON (JTON) and tree-path encodings (DeepTable) were seen only in search snippets.
- No verified source found for "Is Table Reasoning Sensitive to Serialization?".

---

## Q2. Hybrid text+image inputs, and adding deterministic structural metadata alongside content

### Takeaway
Hybrid text+image input helps on some datasets and hurts on others (S3, S8). Text usually beats images alone for structure-sensitive work (S8, S9). Adding structure helps when it is explicit and constructed, such as a header tree (S8 TreeThinker) or format explanation plus 1-shot (S1). One secondary report says added header-hierarchy information hurt. No study tests deterministic metadata for description.

### Cited Findings
- **S3, hybrid for GPT-4** [EMPIRICAL, n=100 per dataset]. WikiTQ: hybrid 80.0% vs text 75.0% vs image 60.0%. FinQA: hybrid 61.0% vs text 43.0% vs image 57.0%. TabFact: text 71.6% beats hybrid 64.0%. The authors conclude that hybrid is "Not generally true" to help. — [S3](https://arxiv.org/html/2402.12424v5)
- **S3, image styling** [EMPIRICAL]. Row-Color images with CoT gave GPT-4 60.2% vs 51.8% with vanilla prompting. Visual row cues helped. — [S3](https://arxiv.org/html/2402.12424v5)
- **S8 (RealHiTBench), hierarchical tables** [EMPIRICAL]. Text inputs (LaTeX, chosen after a GPT-4 pilot in which LaTeX "outperform[ed]" HTML, CSV and Markdown), image (PNG) and image+text were tested on 25 models. GPT-4o text averages about 15 points above image; Gemini-1.5-Pro about 10. For Llama3.2-90B fact-checking EM: text 52.10, image 23.75, image+text 55.60. The authors treat images as a complement to text, not a replacement. — [S8](https://arxiv.org/html/2506.13405)
- **S8, explicit structure (TreeThinker)** [EMPIRICAL]. The model builds a header tree, aligns question keywords to it, then reasons over it. Ablation: removing tree generation drops GPT-4o's average by 8.02 points; removing tree-based reasoning drops it by 2.54. The tree is LLM-generated, not deterministic. The fetch also found a discrepancy: the text attributes an NR gain of 36.68→49.35 to text input, but Table 2 matches those figures to image input. — [S8](https://arxiv.org/html/2506.13405)
- **S9 (TABVERSE)** [EMPIRICAL, preprint]. QA exact match, image vs text: Gemma-3-27B 46.14 (image, HTML-rendered) vs 53.43 (text HTML). Gemini-3-Flash about 65 in all six conditions. GPT-5.2 54.57 (image, HTML-rendered) vs 57.43 (text HTML) and 58.00 (text Markdown). SmolVLM2 does better on images. SUC gains from text are largest on "row-boundary and header-sensitive subtasks." HTML is "often the most robust text format." No hybrid condition was tested. — [S9](https://arxiv.org/html/2606.09578)
- **S7 (TableVQA-Bench)** [EMPIRICAL]. "processing visual inputs is more challenging than text inputs": MLLMs given images scored lower than LLMs given text, despite higher compute. The number of vision queries significantly affects performance. — [S7](https://arxiv.org/abs/2404.19205)
- **S4 (Table-LLaVA)** [EMPIRICAL]. Image-trained Table-LLaVA 7B beats Llama-2 given oracle text on nearly all benchmarks. But TableLlama with oracle text beats it on WTQ, HiTab, FeTaQA and TabFact, which are in TableLlama's training data. On HiTab, TableLlama+Oracle text scores 64.71 vs Table-LLaVA (image) 10.09. The authors argue the Llama-2 bottleneck is instruction following, not OCR. **This is not a controlled format comparison**, because training differs. — [S4](https://arxiv.org/html/2406.08100)
- **S4, structure-aware pretraining** [EMPIRICAL]. Table-recognition pretraining (image → HTML/Markdown/LaTeX) raises the held-out average from 21.73 to 24.46. Teaching the model to recover structure helps its understanding. — [S4](https://arxiv.org/html/2406.08100)
- **S6, header hierarchy** [secondary]. The survey reports that Sui et al. (2023c) found adding "header hierarchy" information added complexity and *hurt* performance. The primary source was not opened; it is likely TAP4LLM. — [S6](https://arxiv.org/html/2402.17944)
- **S1, metadata** [EMPIRICAL]. Adding table size to prompts had a small effect, about 0.4% overall. — [S1](https://ar5iv.labs.arxiv.org/html/2305.13062)

### Inferences
- [INTERP] There is a contradiction about added structural metadata: a header tree helped in S8 while header hierarchy hurt in the S6 report. A plausible reconciliation is that structure helps when it is aligned to the task (keywords mapped onto a tree) and hurts when it is appended as extra verbose context. This is untested.
- [INTERP] For a local VLM on YADA's hardware, images are a fallback or complement, not a primary channel. Open VLMs show the largest text-over-image gaps (Gemma-3-27B, Llama3.2-90B), and only frontier closed models reach parity.

### Gaps
- [OPEN] No study tests *deterministically derived* metadata (row roles, span maps, header paths from the PDF parser) alongside content, for any task.
- Hybrid evidence rests on small samples (S3: n=100) or a few models (S8).

---

## Q3. Merged cells, multi-level headers and hierarchical tables (HiTab, AIT-QA): which formats lose information, and which preserve it but confuse models?

### Takeaway
Markdown and CSV cannot express spans or multi-level headers, so they lose information by construction. HTML and LaTeX preserve it. Even with lossless formats, accuracy drops sharply on hierarchical tables. Among lossless formats, HTML is the most reliable, especially for reconstruction and generation.

### Cited Findings
- **S10, HiTab understanding** [EMPIRICAL]. nEM: HTML 0.295, LaTeX 0.292, LTEM 0.289. All are low and close together. **HiTab generation** (ANLS): HTML 0.913, LaTeX 0.749, MultiMarkdown 0.734, LTEM 0.720, CSV 0.618, Markdown 0.549. On STB, accuracy falls from L2 to L3 and again at L4, where merging and multi-level headers appear. The per-level numbers are only in a chart. The authors note that format rankings differ between STB and HiTab. — [S10](https://arxiv.org/html/2610.29188)
- **S10, information loss** [PRACTICE/HYPOTHESIS]. Markdown and CSV "cannot directly express complex structures, such as merged cells" (search snippet of S10). The authors also note that pretraining contains far more HTML and Markdown, which favours those formats. — [S10](https://arxiv.org/pdf/2610.29188)
- **S10, LaTeX error rate** [EMPIRICAL]. LaTeX had 3.04% total error on STB, 2.67 points of it invalid output, vs HTML 0.41%. LaTeX preserves structure but is less reliable. — [S10](https://arxiv.org/html/2610.29188)
- **S8** [EMPIRICAL]. Realistic hierarchical tables yield "overall low scores (mainly below 70)" across 25 models. The authors conclude it is "still challenging for LLMs to understand realistic complex hierarchical table analysis." — [S8](https://arxiv.org/html/2506.13405)
- **S1, merged-cell detection** [EMPIRICAL]. GPT-3.5 scored 71.33 (NL+Sep) to 78.00 (Markdown). The Markdown/NL+Sep encodings used for merged cells in S1 are not documented in what was fetched. — [S1](https://ar5iv.labs.arxiv.org/html/2305.13062)
- **S4** [EMPIRICAL]. Table-LLaVA scores lowest on HiTab (10.09), and the authors attribute part of this to 336×336 resizing losing information on large tables. Image input loses resolution-dependent detail. — [S4](https://arxiv.org/html/2406.08100)
- **S2** [scope]. The study scoped out merged cells and multi-level headers entirely ("flat tables with a header row"). Its "ColumnMerger" noise joins values with a dash and is not true spans. — [S2](https://ar5iv.labs.arxiv.org/html/2310.10358)

### Inferences
- [INTERP] There are two kinds of preservation. *Lossless* formats (HTML with rowspan/colspan, LaTeX \multirow) keep the information, but the model must reconstruct header-to-cell scope itself, and accuracy on HiTab stays around 0.29 nEM even for 2025 frontier models. *Explicit-relation* formats (a header path per cell, tree encodings) do that scope resolution upstream. That is the theoretical case for YADA to resolve header paths deterministically. No verified study measures it against HTML. Their prominence in 2026 preprints (DeepTable, ASTRA, seen only in snippets) is consistent with that case.
- [INTERP] Markdown is acceptable only for flat tables. Hierarchical tables need a lossless format or explicit header paths.

### Gaps
- AIT-QA was not covered by any source opened here.
- [OPEN] No verified study shows head-to-head accuracy by format on merged-cell density, separate from overall complexity.

---

## Q4. Token cost per format, and robustness (row/column shuffling, transposition)

### Takeaway
Published token measurements are scarce. S10 gives per-format token counts, with HTML about 1.8× CSV on the same tables. Transposition is far more damaging than shuffling, especially for code-based agents. Header naming and transposition can wreck format-specific performance.

### Cited Findings
- **S10, tokens on STB** [EMPIRICAL]. Mean table tokens: CSV 149, MultiMarkdown 215, Markdown 217, LaTeX 227, LTEM 228, HTML 392. Prompt tokens: CSV 370 … HTML 612. LTEM claims a "favorable accuracy–token trade-off" vs HTML and LaTeX, though Markdown, MultiMarkdown and CSV score higher on its token-normalised metric. — [S10](https://arxiv.org/html/2610.29188)
- **S6** [secondary]. Sui et al. found HTML/XML "better understood" but at a higher token cost. Chen (2023) reported GPT-3 near random guessing beyond about 1,000 table tokens. — [S6](https://arxiv.org/html/2402.17944)
- **S8, long tables** [EMPIRICAL]. GPT-4o text accuracy falls from 56.45 (<10K tokens) to 30.77 (>20K); image accuracy falls from 42.54 to 13.48. — [S8](https://arxiv.org/html/2506.13405)
- **S1** [PRACTICE]. The paper uses random row sampling over a size threshold (4k context) and reports no token counts. — [S1](https://ar5iv.labs.arxiv.org/html/2305.13062)
- **S5 (Liu et al.), robustness on WikiTQ, GPT-3.5** [EMPIRICAL]. Direct prompting: original 59.50%, row shuffle 52.21%, transpose 51.14%, both 37.51%. Python-agent: 55.91% → 47.91% (shuffle), 12.45% (transpose), 8.96% (both). GPT-3.5 detects the need for transposition on only 32.54% of transposed tables. Normalisation (header-orientation detection plus re-sorting) keeps direct prompting at 57.71–58.66% across variants. Column shuffling was not tested ("minimal impact in prior work"). — [S5](https://ar5iv.labs.arxiv.org/html/2312.16702)
- **S2, noise** [EMPIRICAL]. TransposeTable on JSON: column lookup −65.00, row lookup −76.29. SequentialColumnNames (col_0…) on Data-Matrix: navigation −38.00. Header semantics matter a great deal. — [S2](https://ar5iv.labs.arxiv.org/html/2310.10358)
- **S6** [secondary]. Zhao et al. (2023) found TaPas, TableFormer, TaPEX, OmniTab and GPT-3 "not robust under adversarial attacks." — [S6](https://arxiv.org/html/2402.17944)

### Inferences
- [INTERP] For description, the robustness finding that matters is orientation. If the extractor gives the model a transposed or mis-headed table, the description will mis-assign roles. That argues for deterministic header and orientation detection before generation.
- [INTERP] HTML's roughly 1.8× token overhead vs CSV and Markdown (S10) is irrelevant for small tables on a 64 GB M4 Max. It matters for long tables, where S8 shows accuracy halving beyond 20K tokens.

### Gaps
- No verified per-format token measurements on real document tables, or for image tokens vs text tokens.
- No compute or latency measurements per format on local models.

---

## Q5. Preserving information vs helping understanding; transfer to description

### Takeaway
Preservation and comprehension are separable. HTML and LaTeX preserve spans; Markdown and CSV do not. Yet on simple tables, modern models understand all of them about equally (S10). On hierarchical tables, preservation alone does not produce understanding (HiTab nEM ≈ 0.29). Explicit, pre-resolved structure (header trees, normalisation) is what moved accuracy in S5 and S8. All evidence is from QA, fact verification and probe tasks; transfer to description is untested.

### Cited Findings
- Preserved but still poorly understood: S10 HiTab understanding, HTML 0.295 nEM. — [S10](https://arxiv.org/html/2610.29188)
- Pre-resolved structure helps: S8 tree generation +8.02 points on average for GPT-4o; S5 normalisation restores robustness. — [S8](https://arxiv.org/html/2506.13405); [S5](https://ar5iv.labs.arxiv.org/html/2312.16702)
- Model-dependence: S3 found GPT format-insensitive while Gemini and Llama-2 were sensitive. S10 notes format effects vary by model and advises validating on the model you deploy. — [S3](https://arxiv.org/html/2402.12424v5); [S10](https://arxiv.org/html/2610.29188)
- The only generation-task format evidence is S1's ToTTo BLEU-4 (NL+Sep 12.70 ≈ HTML 12.30 > JSON/XML 8.82 > Markdown 8.57) and S3's E2E/ToTTo/LogicNLG results. Both use reference-overlap metrics, not faithfulness or completeness. — [S1](https://ar5iv.labs.arxiv.org/html/2305.13062); [S3](https://arxiv.org/html/2402.12424v5)
- Unfaithful LLM-generated serialisations (Hegselmann et al., via S6) warn against using an LLM itself to write intermediate structure without checking it. — [S6](https://arxiv.org/html/2402.17944)

### Inferences
- [INTERP] Evidence that transfers to YADA: (1) a lossy format (Markdown or CSV for spanned tables) cannot support a faithful description of hierarchy; (2) orientation and header errors propagate; (3) format effects are model-specific, so YADA must test the formats on its own local model; (4) text beats images for open local VLMs.
- [INTERP] Evidence that does not transfer: rankings on cell lookup or EM accuracy. Description rewards coverage of the schema (dimensions, measures, units, header hierarchy), not retrieval of individual cells.
- [OPEN] Suggested YADA experiment (our proposal, not from the literature): with the same table and the same local model, compare (a) HTML with spans, (b) Markdown, (c) per-cell header-path records, and (d) HTML plus deterministic metadata (header tree, row roles, units). Score with a rubric for schema coverage and faithfulness, not BLEU.

### Gaps
- [OPEN] No published evaluation of table *description* quality by input format.
- [OPEN] No study of description quality vs header-path explicitness.
- [OPEN] No local-model (≤70B, quantised) format comparison on document-extracted tables (PDF parser output) rather than clean Wikipedia or synthetic HTML.
