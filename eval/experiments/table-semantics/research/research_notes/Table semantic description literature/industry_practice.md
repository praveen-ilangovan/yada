# How industry document-intelligence and retrieval systems handle tables, and whether they generate semantic descriptions

Researched 2026-12-10. Every claim below was checked against the cited source in this session, unless it is listed under Gaps. Labels used: **[documented]** = official docs or source code; **[empirical]** = measured result; **[marketing]** = vendor claim with no published method; **[interp]** = our interpretation; **[open]** = open question.

Source-code permalinks are pinned to the commits fetched on 2026-12-10:
- docling-core `3993800191ef10e2d863574fe8217d821bcab2f4`
- RAGFlow `a319f41ec0d3927278466111e7844fac78810f6f`
- LangChain cookbook at `a869f84c621534b55a63feb22e9d966ab0e5c4f3`, the parent of the commit that deleted `cookbook/` on 2025-10-06

LlamaIndex was read from `main` on 2026-12-10, without a pinned SHA.

## Key question 1: For each system, how are tables represented, are descriptions generated, what input does the describer get, is structure kept separately, which models, how are large tables chunked, and what evidence exists?

### Takeaway
Every major parser keeps a structured cell model: OTSL/JSON in Docling, cell blocks with header/title/footer/summary entity types in Textract, cell `kind` in Azure, `text_as_html` in Unstructured. Each also emits a text rendering for embedding: Markdown, HTML, "row, col = value" triplets, or flattened text. LLM-generated table descriptions exist in four places:
- Unstructured's "Table Description" enrichment
- LlamaIndex's element node parsers
- LangChain's semi-structured RAG cookbook
- Google Layout Parser's Gemini "table annotation" (preview/RC)

They are opt-in add-ons. None of them is the default embedding text in the systems surveyed, and none publishes an ablation showing that it helps.

### Cited findings

#### Docling / docling-core (IBM)
- **[documented] Representation.** `TableItem` holds `data: TableData`. Each `TableCell` carries the booleans `column_header`, `row_header` and `row_section` ("Whether the cell is a row section title"). These are set from bounding-box overlap (≥0.5) with detected header regions. — [docling-core table_data.py @3993800](https://github.com/docling-project/docling-core/blob/3993800191ef10e2d863574fe8217d821bcab2f4/docling_core/types/doc/items/table/table_data.py); [table.py](https://github.com/docling-project/docling-core/blob/3993800191ef10e2d863574fe8217d821bcab2f4/docling_core/types/doc/items/table/table.py)
- **[documented] Export formats** ("Serialization" concept page, docling-project.github.io, accessed 2026-12-10). Spans are handled differently per format:
  - JSON keeps the full `TableData` losslessly, including spans.
  - DocTags/Doclang serialise via OTSL, with LCEL/UCEL/XCEL span tokens.
  - HTML uses native `rowspan`/`colspan`.
  - Markdown flattens spans: text appears only at the origin cell and the other covered positions are empty.
  - LaTeX also flattens spans.

  The page recommends `export_to_html()` or `export_to_dict()` over Markdown when merged headers matter. — [Docling serialization](https://docling-project.github.io/docling/concepts/serialization/)
- **[documented] Chunking serialisation.** `ChunkingDocSerializer`, used by the chunkers, defaults to `TripletTableSerializer`. That serializer emits the caption, then `"{row_header}, {col_header} = {value}"` triplets joined by ". ", then footnotes. A single-column table becomes `"col = value"`. If the triplets come out empty, it falls back to flattened cell text. — [hierarchical_chunker.py @3993800](https://github.com/docling-project/docling-core/blob/3993800191ef10e2d863574fe8217d821bcab2f4/docling_core/transforms/chunker/hierarchical_chunker.py) (class `TripletTableSerializer`, approx. lines 68–175)
  - **[interp]** This is a deterministic, template-based "table to text" linearisation, not an LLM description.
- **[documented] Large tables.** `HybridChunker` has `repeat_table_header=True` (default) and `omit_header_on_overflow=False`. When a chunk is exactly one `TableItem` and the serializer is a `ChunkingDocSerializer`, it splits line by line and repeats the header. Rows too wide for the header plus the budget are split by columns, and tall tables by rows, "so that each resulting sub-table is a complete, valid Markdown table with matching headers." — [hybrid_chunker.py @3993800](https://github.com/docling-project/docling-core/blob/3993800191ef10e2d863574fe8217d821bcab2f4/docling_core/transforms/chunker/hybrid_chunker.py) (approx. lines 60–80, 340–410); [Docling chunking docs](https://docling-project.github.io/docling/concepts/chunking/)
  - **[open]** The docstring says "Markdown table", but the default chunking serializer is the triplet one. How header detection behaves under each serializer was not traced.
- **[documented] Structural metadata kept separately.** `DocChunk.meta` carries `doc_items` (references back to the `TableItem`), `headings`, and `captions` (deprecated). The original structured table therefore remains in the `DoclingDocument` and is linked from the chunk. — [doc_chunk.py @3993800](https://github.com/docling-project/docling-core/blob/3993800191ef10e2d863574fe8217d821bcab2f4/docling_core/transforms/chunker/doc_chunk.py)
- **[documented] Description slot exists, but no table describer ships.**
  - `TableItem` is a `FloatingItem` whose meta model `FloatingMeta` has `description: DescriptionMetaField` (`text`). `BaseMeta` also has `summary: SummaryMetaField`, documented as "A condensed natural-language summary of the content rooted at this node." — [meta.py @3993800](https://github.com/docling-project/docling-core/blob/3993800191ef10e2d863574fe8217d821bcab2f4/docling_core/types/doc/common/meta.py)
  - The documented Docling enrichments are code, formula, picture classification and **picture** description. Picture description uses SmolVLM-256M-Instruct, granite-vision-3.1-2b-preview, any Hugging Face VLM, or a remote API. No table description or summary enrichment is listed. — [Docling enrichments](https://docling-project.github.io/docling/usage/enrichments/)
  - `gh search code` for "TableDescription", "table description" and "do_table_description" in docling-project/docling returned no hits on 2026-12-10.
  - **[interp]** The data model anticipates per-table descriptions, but Docling does not generate them.
- **Evidence:** none published on description-versus-raw indexing for Docling.
- **Applicability to YADA:** high. The triplet serializer is a ready deterministic baseline, and `meta.description` is a natural storage slot.

#### Unstructured (unstructured.io)
- **[documented] Chunking.**
  - "A `Table` element is always isolated and never combined with another element."
  - An oversized table is split into `TableChunk` elements by text-splitting. Default `max_characters` is 500, and there are no table-specific parameters.
  - With hi_res, `orig_elements` keeps `image_base64` of the table.
  - The page does not say whether headers repeat or whether `text_as_html` survives in chunks.

  — [Unstructured chunking docs](https://docs.unstructured.io/open-source/core-functionality/chunking)
- **[documented] Table Description enrichment** (platform/API, not open-source core).
  - After partitioning, an LLM generates "a text-based summary of each detected table." The example uses GPT-4o.
  - The summary **replaces** the element's `text`. The example output still shows `metadata.text_as_html`.
  - When the table is chunked, each `TableChunk`'s text holds a summary of its own portion only, and `TableChunk` has no `image_base64`.
  - Embeddings are then computed on the new `text`.
  - Custom prompts are supported via `prompt_interface_overrides.prompt.user`, and in the Pipelines UI only for the OpenAI provider.
  - The page does not say whether the model sees the table image, the HTML, or both.

  — [Unstructured table descriptions](https://docs.unstructured.io/ui/enriching/table-descriptions)
- **Evidence:** none published. **[marketing]** risk: the value of the enrichment is asserted, not measured.
- **Applicability to YADA:** medium. It is the closest commercial analogue to "describe each table, embed the description". However, it overwrites the text field rather than keeping description and table as separate retrievable units.

#### LlamaIndex (`MarkdownElementNodeParser` / `UnstructuredElementNodeParser`, shared `BaseElementNodeParser`)
- **[documented] Prompt.** `DEFAULT_SUMMARY_QUERY_STR` asks: "What is this table about? Give a very concise summary (imagine you are adding a new caption and summary for this table), and output the real/existing table title/caption if context provided, and output the real/existing table id if context provided, and also output whether or not the table should be kept." — [base_element.py (main, 2026-12-10)](https://github.com/run-llama/llama_index/blob/main/llama-index-core/llama_index/core/node_parser/relational/base_element.py)
- **[documented] Output schema.** `TableOutput{summary, table_title, table_id, columns: [TableColumnOutput{col_name, col_type, summary}]}`. If structured output fails, it falls back to a plain-text summary. — same file
- **[documented] Describer input.** The table's raw text, plus up to 3 lines from the preceding and following text elements, **only if those lines start with "table"**. There is no image input and no truncation. — same file (`extract_table_summaries`)
- **[documented] Storage.**
  - An `IndexNode` holds the summary text, which is what gets embedded. It carries `col_schema` metadata, excluded from embedding.
  - It links to a `TextNode` containing summary + Markdown table, with `table_df` (`str(df.to_dict())`) excluded from embedding.
  - This is the "recursive retrieval" pattern: match on the summary, return the table.

  — same file (`get_nodes_from_elements`, `get_nodes_and_objects`)
- **[documented] Large tables.** No size handling: tables are neither chunked nor truncated before summarisation. — same file
- **Models:** whatever LLM the user configures; none is fixed.
- **Evidence:** none in the source.
  - **[interp]** TARGET (below) used LlamaIndex for its "dense metadata embedding" retriever with GPT-4o-mini summaries. That retriever underperformed embedding the header plus rows.
- **Applicability to YADA:** high as a design reference. Its column-level schema output is close to a faithful "what information this table contains" description. Its prompt, however, explicitly asks for a *summary* and a keep/drop decision.

#### LlamaParse (LlamaIndex cloud)
- **[documented]** The overview says tables are extracted "with cell structure preserved", with markdown, text or JSON output. The Fast tier "runs no AI model". — [LlamaParse overview](https://developers.llamaindex.ai/python/cloud/llamaparse/)
- **Gap:** the tables feature page returned 404, so table options (HTML output, merging across pages, summaries) are unverified.

#### LangChain: semi-structured RAG cookbook (multi-vector retriever)
- **[documented] Pipeline.**
  - Unstructured `partition_pdf(infer_table_structure=True, chunking_strategy="by_title", max_characters=4000, new_after_n_chars=3800, combine_text_under_n_chars=2000)`.
  - Tables are passed to the summariser as `str(element)`, which is Unstructured's flattened text and **not** `text_as_html`.
  - Prompt: "You are an assistant tasked with summarizing tables and text. Give a concise summary of the table or text. Table or text chunk: {element}". Model: `ChatOpenAI(model="gpt-4", temperature=0)`.
  - Summaries go into Chroma with `OpenAIEmbeddings`. Raw tables go into an `InMemoryStore`, linked by `id_key="doc_id"` (MultiVectorRetriever).

  — [Semi_Structured_RAG.ipynb @a869f84](https://github.com/langchain-ai/langchain/blob/a869f84c621534b55a63feb22e9d966ab0e5c4f3/cookbook/Semi_Structured_RAG.ipynb). The `cookbook/` directory was deleted from LangChain main on 2025-10-06 (commit a4c8bae, "chore: delete `cookbook/` (#33303)").
- **Evidence:** the cookbook contains no evaluation. **[interp]** It is a demo, not validated practice.
- **[empirical, weak] LangChain "Benchmarking RAG on tables"** (Ankush Gola, 2023-12-13):
  - 30 questions, 25 of them from tables, over 6 documents (~36k tokens).
  - Compared long context, chunk sizes, and a table-summary multi-vector retriever ensembled with text chunks.
  - The only number in the text is 30% accuracy for 50-token chunks.
  - Qualitative claims: "a simple approach worked well: build a retriever that focuses on tables" and "ensembling can prioritize table-derived text chunks to improve performance".
  - No isolated ablation of summary versus raw.

  — [LangChain blog](https://www.langchain.com/blog/benchmarking-rag-on-tables)

#### Microsoft Azure AI Document Intelligence (layout) and Azure AI Search
- **[documented] Cell model.** Table cells have row/column index, spans, bounding polygon, and a `span` offset/length into the top-level content. Cell kinds are `columnHeader`, `rowHeader`, `stubHead`, `content` and `description`. — [DocumentTableCellKind](https://learn.microsoft.com/en-us/python/api/azure-ai-documentintelligence/azure.ai.documentintelligence.models.documenttablecellkind); [Layout model docs (updated 2026-10-19)](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/layout)
- **[documented] Rendering in markdown.** "For v4.0 2024-11-30 (GA), the representation of tables is changed to HTML tables to enable rendering of items like merged cells and multirow headers" in markdown output. Bounding regions for tables "cover only the core content and exclude the associated caption and footnotes." Table analysis is not supported for XLSX input. — [Layout model docs](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/prebuilt/layout)
- **[documented] Multi-page tables.** For custom labelling, the docs advise splitting the PDF into pages and post-processing them into a single table. — same page
- **[documented] Azure AI Search Document Layout skill.**
  - Emits markdown sections, which the Text Split skill splits at `maximumPageLength: 2000` and `pageOverlapLength: 500` characters, then embeds.
  - No table-specific handling or table description is described.
  - The page now recommends the newer Content Understanding skill, which offers "AI-generated image descriptions, and improved document-embedded table extraction".

  — [Azure AI Search structure-aware chunking (updated 2026-11-19)](https://learn.microsoft.com/en-us/azure/search/search-how-to-semantic-chunking)
- **[interp]** Microsoft's pipeline embeds the HTML/markdown table text directly. No LLM table description is documented in Document Intelligence.
- **Gap:** Content Understanding's table handling and SpreadsheetLLM productisation were not verified.

#### Google Document AI Layout Parser / Vertex AI Search
- **[documented]** Output is a hierarchical `DocumentLayout` tree. Chunks are "context-aware" and include "ancestral headings and table headers". Gemini annotates figures, charts and tables "with rich, textual descriptions" (Preview). For PDFs, "Tables spanning multiple pages might be split in two tables." — [Layout parser: parse and chunk](https://docs.cloud.google.com/document-ai/docs/layout-parse-chunk)
- **[documented] Config.** `processOptions.layoutConfig.enableTableAnnotation` and `enableImageAnnotation` are booleans. `chunkingConfig.chunkSize` is in tokens. `includeAncestorHeadings` adds up to two heading levels. — [Layout parser quickstart](https://docs.cloud.google.com/document-ai/docs/layout-parse-quickstart)
- **[documented] Processor versions** — [layout-parse-chunk](https://docs.cloud.google.com/document-ai/docs/layout-parse-chunk):

  | Processor version | Model | Channel |
  |---|---|---|
  | `pretrained-layout-parser-v1.0-2024-06-03` | (default) | — |
  | `v1.5-2025-08-25` | Gemini 2.5 Flash | — |
  | `v1.5-pro` | Gemini 2.5 Pro | — |
  | `v1.6-pro-2025-12-01` | Gemini 3.0 Pro | — |
  | `v1.6-2026-01-13` | Gemini 3.0 Flash | — |
  | `v3.1-lite-2026-08-11` | Gemini 3.1 Flash Lite | — |
  | `v3.5-2026-07-09` | Gemini 3.5 Flash | Stable as of 2026-11-18 |
- **Not documented:** what a table annotation contains, what input it uses (image or structure), and whether it replaces or sits alongside the table text in chunks.
- **Evidence:** none. The claims that it "excels at extracting data from complex tables" are **[marketing]**.
- **Applicability:** moderate. This is the only hyperscaler that productises table-level LLM descriptions, and it is still preview.

#### AWS Textract and Amazon Bedrock Knowledge Bases
- **[documented] Textract.**
  - `TABLE` blocks have `EntityTypes` `STRUCTURED_TABLE` or `SEMI_STRUCTURED_TABLE`, with relationships `CHILD`, `MERGED_CELL`, `TABLE_TITLE` and `TABLE_FOOTER`.
  - `CELL` blocks always have span 1×1. Merged cells are separate `MERGED_CELL` blocks.
  - Cell `EntityTypes` are `TABLE_TITLE`, `TABLE_FOOTER`, `TABLE_SECTION_TITLE`, `COLUMN_HEADER` and `TABLE_SUMMARY`. Here TABLE_SUMMARY means summary cells such as totals, not an LLM summary.

  — [Textract tables](https://docs.aws.amazon.com/textract/latest/dg/how-it-works-tables.html)
- **[documented] Bedrock KB parsing.**
  - The default parser outputs text only.
  - For documents with tables, AWS recommends Bedrock Data Automation or a foundation-model parser. The FM parser's default prompt can be customised.
  - Extracted figures and tables can be stored in S3 and returned in responses or attribution.

  — [Bedrock KB parsing options](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-advanced-parsing.html)
- **Gap:** the default FM parsing prompt text, and whether it produces table descriptions versus markdown, were not verified.

#### RAGFlow (InfiniFlow)
- **[documented] Code.**
  - The ingestion pipeline is now in Go. `TableChunker` "keeps complete table rows as the unit of chunking". Each batch of up to `rows_per_chunk` (default 1) non-empty data rows "becomes one HTML table chunk carrying the full header rows and caption". The `include_header` parameter is configurable.
  - `splitLargeTable` is row-granular and "span-safe". A cut never falls inside a rowspan, and header rows plus caption are replicated into every part.

  — [table.go @a319f41](https://github.com/infiniflow/ragflow/blob/a319f41ec0d3927278466111e7844fac78810f6f/internal/ingestion/component/chunker/table.go); [table_split.go @a319f41](https://github.com/infiniflow/ragflow/blob/a319f41ec0d3927278466111e7844fac78810f6f/internal/ingestion/component/chunker/table_split.go)
- **[interp]** RAGFlow takes the "row-level, header-replicated HTML" approach. No LLM description appears in these files.
- **Gap:** the older Python "header: value" sentence conversion could not be re-verified at current HEAD.

### Inferences
- [interp] Three families of embedding text coexist. Each one keeps the structured table separately:
  1. raw rendering (Markdown/HTML), used by Azure, LlamaParse and Unstructured by default
  2. deterministic linearisation, such as Docling's triplets and RAGFlow's header-replicated rows
  3. LLM summary or description: Unstructured enrichment, LlamaIndex, LangChain, Google annotations
- [interp] Where an LLM description exists, the describer usually gets the **table text alone**:
  - LangChain passes flattened text, not even HTML.
  - LlamaIndex adds neighbouring lines only if they start with "table".
  - Unstructured and Google do not document the input.

  None documents feeding the section headings or document context deliberately. YADA's plan to supply caption and context would go beyond documented practice.
- [interp] Most describer prompts ask for a "concise summary". This is the opposite of YADA's goal of a faithful description of the information contained. LlamaIndex's per-column `TableColumnOutput` is the nearest match to "what information each table contains".
- [interp] Keeping descriptions separate from the original table is common in the LlamaIndex and LangChain patterns. Unstructured instead overwrites `text`, which risks losing the raw-text embedding.

### Gaps
- Not verified this session: Reducto, Marker, MinerU, Nougat pipelines, Unstract, Vectara, Pinecone, Ragie, Haystack, Jina, Weaviate, and the Anthropic/OpenAI cookbooks. They should be treated as unknown, not as absent.
- Google table-annotation content, input and storage, and Bedrock's default FM parsing prompt, were not verified.
- The LlamaParse tables page returned 404.
- Azure Content Understanding table handling and SpreadsheetLLM were not covered.

## Key question 2: Is there an accepted industry practice for generating table descriptions for embedding, or several competing approaches?

### Takeaway
There is no single accepted practice. The consensus is narrower: keep the structured table (cells and header roles) and the caption as separate metadata, and keep headers attached to every chunk of a split table. Whether to embed raw rendering, linearised triplets/rows, or an LLM summary is unsettled. The LLM-summary option is mostly an opt-in enrichment or a cookbook pattern.

### Cited findings
- Header retention across splits is common:
  - Docling's `repeat_table_header=True` default — [hybrid_chunker.py](https://github.com/docling-project/docling-core/blob/3993800191ef10e2d863574fe8217d821bcab2f4/docling_core/transforms/chunker/hybrid_chunker.py)
  - RAGFlow replicates header and caption per part — [table_split.go](https://github.com/infiniflow/ragflow/blob/a319f41ec0d3927278466111e7844fac78810f6f/internal/ingestion/component/chunker/table_split.go)
  - Google includes "table headers" in chunks — [Layout parser](https://docs.cloud.google.com/document-ai/docs/layout-parse-chunk)
- Header and cell-role metadata appear in every major extractor:
  - Docling `column_header`/`row_header`/`row_section` — [table_data.py](https://github.com/docling-project/docling-core/blob/3993800191ef10e2d863574fe8217d821bcab2f4/docling_core/types/doc/items/table/table_data.py)
  - Azure `columnHeader`/`rowHeader`/`stubHead`/`description` — [DocumentTableCellKind](https://learn.microsoft.com/en-us/python/api/azure-ai-documentintelligence/azure.ai.documentintelligence.models.documenttablecellkind)
  - Textract `COLUMN_HEADER`/`TABLE_SECTION_TITLE`/`TABLE_SUMMARY`/`TABLE_TITLE`/`TABLE_FOOTER` — [Textract tables](https://docs.aws.amazon.com/textract/latest/dg/how-it-works-tables.html)
- LLM descriptions are optional add-ons:
  - Unstructured "Table Description" enrichment node — [Unstructured](https://docs.unstructured.io/ui/enriching/table-descriptions)
  - Google `enableTableAnnotation` (Preview) — [quickstart](https://docs.cloud.google.com/document-ai/docs/layout-parse-quickstart)
  - LlamaIndex element parsers — [base_element.py](https://github.com/run-llama/llama_index/blob/main/llama-index-core/llama_index/core/node_parser/relational/base_element.py)
  - LangChain cookbook, now deleted from main — [cookbook @a869f84](https://github.com/langchain-ai/langchain/blob/a869f84c621534b55a63feb22e9d966ab0e5c4f3/cookbook/Semi_Structured_RAG.ipynb)
- Docling, a leading open-source parser, ships a picture describer but no table describer. It does reserve `meta.description`/`meta.summary` slots. — [Docling enrichments](https://docling-project.github.io/docling/usage/enrichments/); [meta.py](https://github.com/docling-project/docling-core/blob/3993800191ef10e2d863574fe8217d821bcab2f4/docling_core/types/doc/common/meta.py)

### Inferences
- [interp] The "summary + link to raw" multi-vector pattern, popularised by the LangChain and LlamaIndex material of late 2023, is the best-known LLM approach. Its prompts target *summaries* for retrieval, not faithful descriptions.
- [interp] YADA's design (faithful description embedded, plus structural metadata and original table kept separately) is architecturally consistent with the multi-vector/recursive-retrieval pattern. It differs in the content goal (description rather than summary) and in the inputs (caption and context).
- [open] Should the description be embedded *in addition to* a deterministic linearisation (Docling triplets) rather than instead of it? The evidence below suggests that dropping the raw or linearised table embedding costs recall.

### Gaps
- No vendor documents a prompt specifically for faithful, non-summarising table descriptions.

## Key question 3: What evidence supports these approaches, and what is anecdote?

### Takeaway
The only controlled comparison found is TARGET (arXiv 2505.11545, May 2025). LLM-generated table summaries (GPT-4o-mini, from column names plus the first 10 rows) retrieved **worse** than embedding column names plus rows on all five datasets. They beat column-names-only embedding on three of five. Their query time was also higher. Vendor and cookbook material offers no ablations.

### Cited findings
- **[empirical] TARGET setup.** Ji, Glenn, Parameswaran and Hulsebos, "TARGET: Benchmarking Table Retrieval for Generative Tasks", arXiv 2505.11545 v1, 2025-05-14 (preprint, cs.IR).
  - "Dense Metadata Embedding": GPT-4o-mini generates a table name and summary from column names plus the first 10 rows, embedded with text-embedding-ada-002 via LlamaIndex.
  - "Dense Table Embedding": column names, alone or with 100 rows, as markdown, embedded with stella_en_400M_v5 and others.
  - Row-level sentence embedding ("first name is John, last name is Doe").

  — [arXiv abs](https://arxiv.org/abs/2505.11545); [arXiv HTML](https://arxiv.org/html/2505.11545)
- **[empirical] TARGET results at k=10.** Summaries versus header+rows (stella) versus header-only:

  | Dataset | Metric | LLM summaries | Header + rows | Header only |
  |---|---|---|---|---|
  | OTTQA | R@10 | 0.820 | 0.963 | 0.658 |
  | FeTaQA | R@10 | 0.436 | 0.741 | 0.208 |
  | TabFact | R@10 | 0.469 | 0.824 | 0.506 |
  | Spider | CR@10 | 0.621 | 0.657 | 0.648 |
  | BIRD | CR@10 | 0.940 | 0.961 | 0.932 |

  Downstream scores also favour table embedding: TabFact F1 0.40 vs 0.49, BIRD EX 0.266 vs 0.291. — [arXiv HTML](https://arxiv.org/html/2505.11545)
- **[empirical, caveat] TARGET's text and table disagree.** The paper says "LLM-generated table summaries with dense metadata embeddings can significantly improve retrieval performance". That holds relative to header-only and sparse baselines, not relative to embedding the table contents. Its claim of "strong" metadata performance on text-to-SQL conflicts with its own Table 3. A search snippet suggested that a later CWI-hosted version states that LlamaIndex summaries yield lower performance. This was not opened, so it is unverified. — [arXiv HTML](https://arxiv.org/html/2505.11545); [CWI PDF (unverified)](https://ir.cwi.nl/pub/34818/34818.pdf)
- **[empirical, weak] LangChain** (2023-12-13): 30 questions and 6 documents, with a qualitative "table-focused retriever worked well". No summary-versus-raw ablation is published. — [LangChain blog](https://www.langchain.com/blog/benchmarking-rag-on-tables)
- **[anecdote/marketing]** Unstructured, Google and LlamaIndex present table descriptions as features, with no published retrieval metrics. — [Unstructured](https://docs.unstructured.io/ui/enriching/table-descriptions); [Google](https://docs.cloud.google.com/document-ai/docs/layout-parse-chunk)
- Related, from search snippets only and not opened:
  - Pneuma (arXiv 2504.09207) reports that LLM summary generation is its main computational bottleneck, and that table-level embeddings struggle with row-level keyword queries — [Pneuma](https://arxiv.org/pdf/2504.09207)
  - TEmBed-T (arXiv 2607.24130) compares markdown versus CSV serialisation for table retrieval — [TEmBed-T](https://arxiv.org/pdf/2607.24130)

### Inferences
- [interp] TARGET's setting differs from YADA's. TARGET does open-domain table-corpus retrieval with table-only input, a "summary" objective and a small describer. YADA retrieves within documents, would supply caption and context, and wants faithful descriptions. TARGET therefore cannot directly refute YADA's approach. It does show that a description-only index can lose to embedding the table contents.
- [interp] The safest evidence-aligned design is hybrid: index the description *and* a content rendering (triplets, rows, or markdown with repeated headers). Then measure on YADA's own benchmark whether the description adds recall over the rendering alone.
- [open] No study found isolates "faithful description with document context" versus "concise summary" versus "raw table" for in-document RAG.

### Gaps
- Not opened: the later TARGET version (CWI), Pneuma, TEmBed-T, and STAR (arXiv 2601.15860).
- No vendor ablation exists for Unstructured Table Description, Google table annotation or LlamaIndex summaries.
- No academic evaluation of describer inputs (image versus HTML versus with or without caption/context) was found.
