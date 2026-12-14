# Table embedding representation: industry and open-source practice (as of 2026-12-12)

Scope: what production systems and open-source frameworks do with a table after its content has been extracted and before it is embedded. Parser extraction quality is out of scope. The goal is to make tables findable by natural-language queries.

Labels used on every item:
- **[EIP]** established implementation practice: a shipped default or code path in a widely used library or service
- **[VR]** author or vendor recommendation: the docs, cookbook or blog advises it, without numbers
- **[ED]** empirically demonstrated: numbers plus a stated method
- **[UH]** unvalidated hypothesis

Verification status:
- **(src-verified)** I read the source code in this session, from a shallow clone dated 2026-12-12:
  - docling-core 2.110.0 (commit 3993800, 2026-12-09)
  - unstructured 0.27.40-dev (commit 375c32e, 2026-12-12)
  - ragflow (commit 08663ef, 2026-12-12)
  - llama_index main, file `base_element.py`
- **(doc-verified)** I fetched the docs page in this session.
- **(recall)** This comes from my prior knowledge. I did not re-fetch it this session, so the report writer should treat it as lower confidence.

## Q1. Per system: what is embedded, at what granularity, how oversized tables are split, and what context is attached

### Takeaway
The libraries converge on a few practices. A table is kept as its own chunk, never merged with prose. An oversized table is split on row boundaries, with the header row(s) repeated by default in both Docling and Unstructured. Section headings and the caption are attached as context. What gets embedded differs a lot:
- Docling embeds "row, column = value" triplet text by default.
- Unstructured embeds plain cell text, with the HTML kept in metadata.
- LlamaIndex and LangChain embed an LLM-generated summary and point it to the raw table.
- RAGFlow emits one row per chunk, as an HTML table that includes the header.

None of these defaults is justified in its docs or code by a published retrieval evaluation.

### Cited Findings

**Docling (docling-core 2.110.0)**

- **[EIP] (src-verified) The default chunk serializer uses triplets, not Markdown.**
  - `ChunkingDocSerializer(MarkdownDocSerializer)` sets `table_serializer = TripletTableSerializer()`.
  - For a multi-column table it emits `"{row_header}, {col_header} = {value}"` for every body cell, joined by `". "`. The row header is the first column and the column header is the header row.
  - Single-column tables become `"{first_cell} = {value}"`.
  - Header-only tables emit only the header text.
  - If the triplet output is empty, a fallback joins the cell texts with `". "`.
  - The caption is serialized before the table text and footnotes after it.
  - Sources: [hierarchical_chunker.py](https://github.com/docling-project/docling-core/blob/main/docling_core/transforms/chunker/hierarchical_chunker.py), [chunking concepts](https://docling-project.github.io/docling/concepts/chunking/).
- **[EIP] (src-verified) `contextualize()` is the text intended for embedding.**
  - It serializes the chunk metadata, excluding `schema_name`, `version`, `doc_items` and `origin`, and joins it in front of the chunk text with `delim`.
  - In practice this prepends the heading path (`headings`), plus `captions`, which is marked deprecated in `doc_chunk.py`. The docstring says "This implementation is embedding-targeted."
  - The document title or filename (`origin`) is excluded from the embedded text.
  - Sources: [base.py](https://github.com/docling-project/docling-core/blob/main/docling_core/transforms/chunker/base.py), [doc_chunk.py](https://github.com/docling-project/docling-core/blob/main/docling_core/transforms/chunker/doc_chunk.py).
- **[EIP] (src-verified) HierarchicalChunker makes one chunk per document element, so each table is its own chunk.** HybridChunker then:
  - splits chunks that exceed the token limit
  - merges undersized neighbouring chunks that share headings and captions (`merge_peers=True`)
  - Source: [chunking concepts](https://docling-project.github.io/docling/concepts/chunking/).
- **[EIP] (src-verified) Oversized tables: `repeat_table_header=True` by default and `omit_header_on_overflow=False`.**
  - When a chunk holds exactly one TableItem, `segment()` asks the table serializer for header and body lines, then splits line by line with `LineBasedTokenChunker`, using the header as a prefix on every segment.
  - The caption, if present, appears only in the first segment.
  - If a single body row cannot fit next to the header, the table is split vertically by columns, so each piece is a valid Markdown sub-table with matching headers.
  - Source: [hybrid_chunker.py](https://github.com/docling-project/docling-core/blob/main/docling_core/transforms/chunker/hybrid_chunker.py).
- **[UH / implementation observation] (src-verified) Header repetition does nothing with the default serializer.**
  - `get_header_and_body_lines` is overridden only by the Markdown and HTML table serializers.
  - The base implementation, which `TripletTableSerializer` inherits, returns no header lines.
  - So with the default triplet serializer, header repetition is effectively a no-op. The triplet form already repeats the column header inside every cell triplet.
  - Header repetition takes effect only when you switch to `MarkdownTableSerializer` through a custom `ChunkingSerializerProvider`, as shown in the docs example "Advanced chunking & serialization" ([docs example](https://docling-project.github.io/docling/examples/advanced_chunking_and_serialization/), recall).
  - Source: [serializer/base.py](https://github.com/docling-project/docling-core/blob/main/docling_core/transforms/serializer/base.py).
- **[EIP] (src-verified) The default tokenizer for `max_tokens` is `sentence-transformers/all-MiniLM-L6-v2`**, whose `max_seq_length` sets the limit unless you override it. Source: [tokenizer/huggingface.py](https://github.com/docling-project/docling-core/blob/main/docling_core/transforms/chunker/tokenizer/huggingface.py).
- **[UH] Practitioner critique of the triplet form.** A third-party write-up says triplets lose cell-to-header bindings for complex or multi-level headers. I found no numbers. Source: [Dosu "Table Chunking" note](https://app.dosu.dev/097760a8-135e-4789-8234-90c8837d7f1c/documents/51499d1a-09e1-4eb3-aec8-ee691cb9599f).

**Unstructured (0.27.40-dev)**

- **[EIP] (doc + src-verified) Tables are always isolated.**
  - "A `Table` element is always isolated and never combined with another element."
  - Code: `isolate_table` defaults to `True`. Setting it to `False` restores the older behaviour, before PR #4307, which allowed merging.
  - `skip_table_chunking` is a new option that requires isolation.
  - Sources: [chunking docs](https://docs.unstructured.io/open-source/core-functionality/chunking), [chunking/base.py](https://github.com/Unstructured-IO/unstructured/blob/main/unstructured/chunking/base.py).
- **[EIP] (src-verified) The embedded text is plain text; HTML is kept separately.**
  - A `Table` element's `.text` is the flattened cell text. Its `.metadata.text_as_html` holds the structure (see the [document elements docs](https://docs.unstructured.io/open-source/concepts/document-elements), recall).
  - Unless the user re-serializes, embedders such as the Unstructured ingest embed step embed `.text`.
  - The chunker writes a "compactified" HTML into `text_as_html` even when it does not split.
- **[EIP] (src-verified) Oversized tables become `TableChunk` elements.**
  - `_HtmlTableSplitter` splits "on an even row boundary whenever possible, falling back to even cell and even word boundaries".
  - Rows bound by an active `rowspan` are kept together.
  - Each chunk's `text_as_html` is a parseable `<table>` fragment.
  - `repeat_table_headers` defaults to `True`: detected leading header rows are prepended to continuation chunks, and `metadata.num_carried_over_header_rows` records this.
  - If there is no HTML, or `max_characters` is below 50 (below 15 tokens in token mode), the table is text-split like prose.
  - Overlap applies only to splits of oversized elements, unless `overlap_all` is set.
  - Source: [chunking/base.py](https://github.com/Unstructured-IO/unstructured/blob/main/unstructured/chunking/base.py).
- **[EIP] (doc-verified) `chunk_by_title` starts a new chunk at every `Title`.**
  - The `orig_elements` metadata keeps source elements, with `image_base64` for Tables in hi_res mode.
  - Headings are not prepended to the chunk text. Section context comes only from co-location in the chunk, and an isolated table has none.
  - Source: [chunking docs](https://docs.unstructured.io/open-source/core-functionality/chunking).

**LlamaIndex (llama-index-core main)**

- **[EIP] (src-verified) `UnstructuredElementNodeParser` and `MarkdownElementNodeParser` produce two nodes per table.** Both use `BaseElementNodeParser`.
  - The LLM summary prompt is `DEFAULT_SUMMARY_QUERY_STR`: "What is this table about? Give a very concise summary (imagine you are adding a new caption and summary for this table), and output the real/existing table title/caption if context provided… table id… whether or not the table should be kept."
  - The LLM fills a `TableOutput(summary, table_title, table_id, columns: [TableColumnOutput(col_name, col_type, summary)])`.
  - Node 1 is an `IndexNode`. Its text is the summary, plus "with the following table title:" and the title, plus "with the following columns:" and one `- col: col summary` line per column. This is what gets embedded.
  - Node 2 is a `TextNode`. Its text is the summary followed by the full Markdown table. It is reached through `index_id`, so a hit on the summary returns the whole table (recursive retrieval).
  - `table_df` and `table_summary` are excluded from the embedded metadata.
  - Source: [base_element.py](https://github.com/run-llama/llama_index/blob/main/llama-index-core/llama_index/core/node_parser/relational/base_element.py).
- **[VR] (recall) Recursive retrieval over tables is presented as the recommended pattern** in the "Recursive Retriever + Node References" and "Joint Tabular/Semantic QA over Tesla 10K" / "Embedded tables (Unstructured)" cookbooks, with no retrieval numbers. Source: [LlamaIndex docs, recursive retriever examples](https://docs.llamaindex.ai/en/stable/examples/retrievers/recursive_retriever_nodes/).

**LangChain**

- **[VR] (recall, not re-fetched; the GitHub notebook path returned 404) The semi-structured RAG cookbook and blog, October 2023.**
  - Partitioning uses Unstructured `partition_pdf(infer_table_structure=True, chunking_strategy="by_title", max_characters=4000, new_after_n_chars=3800, combine_text_under_n_chars=2000)`.
  - An LLM summarises each table and text chunk, using a prompt similar to "You are an assistant tasked with summarizing tables and text. Give a concise summary of the table or text."
  - `MultiVectorRetriever` embeds the summaries in the vector store and returns the raw table from a docstore by `doc_id`.
  - The motivation given is that a raw table chunk may embed poorly.
  - No evaluation numbers.
  - Source: [LangChain blog "Semi-structured RAG"](https://blog.langchain.dev/semi-structured-multi-modal-rag/).

**RAGFlow (08663ef; core now in Go under `internal/`)**

- **[EIP] (src-verified) The "Table" chunk method makes row-level chunks.**
  - `TableChunker` "emits chunks grouped by upstream table rows (default 1 row per chunk, configurable via rows_per_chunk)", with a maximum of 100.
  - Each batch becomes "one HTML table chunk carrying the full header rows and caption". `include_header` is a boolean.
  - A table with no data rows stays as one chunk.
  - The docs say the method is for XLSX and CSV/TXT, and "Each row is typically treated as an individual chunk."
  - The older Python `rag/app/table.py`, now gone from main (404), emitted "column: value" text per row (recall).
  - Sources: [chunker/table.go](https://github.com/infiniflow/ragflow/blob/main/internal/ingestion/component/chunker/table.go), [docs/guides/dataset/configuration.md](https://github.com/infiniflow/ragflow/blob/main/docs/guides/dataset/configuration.md).
- **[EIP] (src-verified, file names only)** Separate `table_split.go` and `general_table_policy` code exist for tables inside general documents. I did not inspect them.

**Google Vertex AI Search (layout parser)**

- **[EIP] (doc-verified) Layout-aware chunking and ancestor headings.**
  - "All text in a chunk will come from the same layout entity."
  - `chunkSize` defaults to 500 tokens, with a range of 100–500.
  - `includeAncestorHeadings` defaults to `false`. The docs say turning it on "can help prevent context loss in chunk retrieval and ranking" [VR].
  - Table detection covers HTML, PDF, DOCX, PPTX, XLSX and XLSM.
  - Source: [Parse and chunk documents](https://docs.cloud.google.com/generative-ai-app-builder/docs/parse-chunk-documents).
- **[VR] (doc-verified) Table annotation is an optional add-on.** "when a table is detected… [it] is assigned a chunk along with its description", and the annotation "determines if the chunk should be returned in a search result".
  - It is effectively an LLM table description attached to the table chunk.
  - The docs do not state the chunk format (Markdown or HTML) or how oversized tables are split.
  - No evaluation is cited.
  - Source: [Parse and chunk documents](https://docs.cloud.google.com/generative-ai-app-builder/docs/parse-chunk-documents).

**AWS Bedrock Knowledge Bases**

- **[VR] (doc-verified) Parser choice for documents with tables.**
  - The default parser outputs text only. AWS "recommend[s] using Amazon Bedrock Data Automation or a foundation model as a parser… if your documents include… tables".
  - The foundation-model parser has a customisable extraction prompt.
  - The page does not say how table output is then chunked.
  - Source: [Parsing options](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-advanced-parsing.html).
- **[EIP] (recall) Chunking strategies are generic.** The options are fixed-size, hierarchical (parent and child token sizes; the child chunk is embedded and the parent returned), semantic, none, or a custom Lambda. I am not aware of a table-specific rule. Source: [How content chunking works](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-chunking.html).

**Azure Document Intelligence and Azure AI Search**

- **[VR] (doc-verified, page updated 2026-11-17) Layout model to Markdown.**
  - The Layout model outputs Markdown, so you can "create specific chunks for tables". The sample splits on `#`/`##`/`###` with LangChain `MarkdownHeaderTextSplitter`, which attaches the header path as metadata.
  - "Azure OpenAI on your data applies the… Layout model to… chunk long text based on tables and paragraphs."
  - No numbers.
  - Source: [RAG with Document Intelligence](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/concept/retrieval-augmented-generation).
- **[EIP] (recall) Azure AI Search Document Layout skill.** It chunks Markdown output by section header and emits header fields (h1–h3) as metadata. A Text Split skill applies token windows afterwards. Source: [Document Layout skill](https://learn.microsoft.com/en-us/azure/search/cognitive-search-skill-document-intelligence-layout).

**Anthropic Contextual Retrieval (2024-09-19)**

- **[ED] (recall) Not table-specific, but the strongest public numbers for "attach context before embedding".**
  - An LLM writes 50–100 tokens of chunk-specific context from the whole document, and that context is prepended before both embedding and BM25 indexing.
  - Reported results, as the reduction in top-20 retrieval failure rate across codebases, fiction, ArXiv and science-paper datasets:
    - −35% with contextual embeddings (5.7% to 3.7%)
    - −49% when contextual BM25 is added
    - −67% when reranking is added as well
  - Sources: [Anthropic: Contextual Retrieval](https://www.anthropic.com/news/contextual-retrieval), [cookbook guide](https://github.com/anthropics/anthropic-cookbook/blob/main/skills/contextual-embeddings/guide.ipynb).
- **[UH]** That this transfers to tables, for example by giving a context sentence to a table chunk or row chunk, is not tested in the post.

**OpenAI file search**

- **[EIP] (recall)** Default chunking is 800 tokens with 400 overlap, configurable up to 4096 tokens per chunk. The documentation describes no table-specific treatment. Source: [File search docs](https://platform.openai.com/docs/assistants/tools/file-search).

**Haystack**

- **[EIP] (recall)**
  - Haystack 1.x had `content_type="table"` documents (pandas DataFrame), a table-aware `TableTextRetriever` (tri-encoder), and a "Open-Domain QA on Tables" tutorial.
  - Haystack 2.x deprecated the `dataframe` field. Tables are now usually converted to text, CSV or Markdown and split with `DocumentSplitter`. There is also a `CSVDocumentSplitter` and a `CSVDocumentCleaner`.
  - Source: [Haystack docs](https://docs.haystack.deepset.ai/docs/csvdocumentsplitter).

**Marker and MinerU (output only)**

- **[EIP] (recall)**
  - MinerU writes tables into its Markdown output as HTML `<table>` blocks.
  - Marker writes Markdown pipe tables by default. It also offers HTML and JSON outputs and a "chunks" output that flattens top-level blocks.
  - Neither ships embedding-time table logic. Sources: [MinerU](https://github.com/opendatalab/MinerU), [Marker](https://github.com/datalab-to/marker).

**Jina late chunking**

- **[VR/ED] (recall)**
  - Late chunking embeds the whole document with a long-context model, then mean-pools token embeddings per chunk span, so every chunk carries document context.
  - Jina reports nDCG gains on BEIR-style sets. No table-specific evaluation was found.
  - Sources: [Jina blog](https://jina.ai/news/late-chunking-in-long-context-embedding-models/), [arXiv 2409.04701](https://arxiv.org/abs/2409.04701).

### Inferences
- Several frameworks independently do the same four things: isolate tables from prose, split on row boundaries, repeat header rows by default, and attach heading or caption context. Docling, Unstructured and RAGFlow all repeat headers by default. This is the strongest sign of an established practice, but it rests on engineering reasoning, not on cited retrieval experiments.
- Practice divides into two families:
  - "Embed the table text": Docling triplets, Unstructured plain text, RAGFlow row HTML, Azure Markdown.
  - "Embed a generated description and return the raw table": LlamaIndex, the LangChain multi-vector retriever, Vertex table annotation.
  - The second family is aimed directly at discoverability by natural-language queries.
- Docling's default embedded text includes headings and the caption but not the document title. Unstructured's default embedded table text includes neither.

### Gaps
- I did not inspect the source for Vespa, Elastic or Weaviate table guides. I found no specific table-chunking guidance from them in this session.
- I could not confirm whether the Vertex layout parser emits table chunks as Markdown or HTML, or how it splits a table over 500 tokens.
- I could not confirm the table output format of Bedrock Data Automation, or how that output feeds hierarchical chunking.
- I did not re-verify the LangChain cookbook parameters; the notebook path returned 404.

## Q2. Embedding-model documentation guidance on tables and structured data

### Takeaway
Embedding-model vendors say almost nothing specific about embedding tables. The clearest guidance comes from Cohere:
- Rerank: serialize structured records, for example to YAML.
- Embed v4: tables and charts as images or interleaved content.

Other vendors (OpenAI, Voyage, Nomic, Qwen3-Embedding, BGE-M3) give only generic advice: task or query instructions, context length, and asymmetric query/document prefixes.

### Cited Findings
- **[VR] (recall)** Cohere's Rerank best-practices docs support semi-structured inputs, such as emails, tables and JSON. They recommend converting each record to a YAML-formatted string and choosing which fields rank (`rank_fields`). Source: [Cohere rerank best practices](https://docs.cohere.com/docs/reranking-best-practices).
- **[VR] (recall)** Cohere Embed v4 (April 2025) is promoted for multimodal and "interleaved" documents containing tables, charts and screenshots, with a 128k-token context. Cohere reports internal retrieval benchmarks, but none specific to table serialization. Source: [Cohere Embed 4 blog](https://cohere.com/blog/embed-4).
- **[VR] (recall)** Qwen3-Embedding and BGE-M3 docs recommend a task instruction prefix on queries, and BGE-M3 exposes dense, sparse and multi-vector outputs. Neither gives a table format recommendation. Sources: [Qwen3-Embedding](https://github.com/QwenLM/Qwen3-Embedding), [BGE-M3](https://huggingface.co/BAAI/bge-m3).
- **[VR] (recall)** Nomic Embed requires the `search_document:` and `search_query:` prefixes. It gives no table guidance. Source: [nomic-embed-text-v1.5](https://huggingface.co/nomic-ai/nomic-embed-text-v1.5).

### Inferences
- In the vendor docs I know of, the choice of table serialization for embeddings is left to the framework layer.

### Gaps
- I found no OpenAI, Voyage or Jina documentation section on embedding tables. Absence from my recall is not proof that none exists. These were not searched this session.

## Q3. Spreadsheets, DataFrames and databases: schema, column and row embedding, and table discovery

### Takeaway
For structured stores, the established discovery pattern is to embed a text description of each table and retrieve tables by it, before any SQL is generated. The description is the table name plus schema or context, optionally with sample rows. Row-level embedding is used when the question needs specific values. Vendors present both as recommended patterns without published retrieval numbers.

### Cited Findings
- **[EIP] (recall)** LlamaIndex `SQLTableRetrieverQueryEngine` works like this:
  - It builds an `ObjectIndex` over `SQLTableSchema(table_name, context_str)` objects and embeds the table schema string plus the optional `context_str`, which is a human or LLM description.
  - It retrieves the top-k tables before text-to-SQL.
  - The "Text-to-SQL advanced" guide also indexes each table's rows in a per-table vector index, so the model can retrieve example rows and values, and it generates table names and summaries with an LLM.
  - Sources: [SQL index demo](https://docs.llamaindex.ai/en/stable/examples/index_structs/struct_indices/SQLIndexDemo/), [Advanced text-to-SQL](https://docs.llamaindex.ai/en/stable/examples/workflow/advanced_text_to_sql/).
- **[VR] (recall)** Vanna "trains" a retrieval store on three kinds of data: DDL statements, documentation strings, and question-to-SQL pairs. At query time it retrieves the relevant DDL, documentation and examples. Source: [Vanna docs](https://vanna.ai/docs/).
- **[EIP] (recall)** Bedrock Knowledge Bases' structured-data option (Redshift) generates SQL. It lets you supply table and column descriptions, inclusions and exclusions, and curated example queries to improve query generation. Source: [Bedrock structured KB](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base-build-structured.html).
- **[EIP] (src-verified)** RAGFlow handles spreadsheets and CSV with row chunks that carry the header (see Q1). Source: [chunker/table.go](https://github.com/infiniflow/ragflow/blob/main/internal/ingestion/component/chunker/table.go).
- **[EIP] (recall)** Haystack 2.x `CSVDocumentSplitter` splits CSV documents into sub-tables, by row and column, separated by empty rows or columns. Source: [Haystack docs](https://docs.haystack.deepset.ai/docs/csvdocumentsplitter).

### Inferences
- In text-to-SQL systems, "table discovery" is effectively done by embedding metadata (name, columns, descriptions), not cell content. In document RAG systems, discovery is done by embedding the content or an LLM summary. LlamaIndex's element parsers combine both: the summary text includes per-column descriptions.

### Gaps
- Data catalog search (DataHub, OpenMetadata, Unity Catalog AI search) was not investigated this session.

## Q4. Which practices cite evaluations, and are there public ablations with numbers?

### Takeaway
None of the framework defaults inspected cite a retrieval evaluation in their code or docs. This covers Docling triplets, Unstructured header repetition, RAGFlow 1-row-per-chunk, LlamaIndex summaries and Vertex ancestor headings. Public numbers exist mainly for two things:
- Generic contextualisation of chunks (Anthropic, Jina), not tables.
- Table format effects on LLM QA, which is reading tables rather than retrieving them.

Evidence specifically on table discoverability through embeddings is thin, and model- and task-dependent.

### Cited Findings
- **[ED] (recall)** Anthropic Contextual Retrieval reports the −35%, −49% and −67% reductions in top-20 failure rate on non-table corpora described in Q1. Source: [Anthropic](https://www.anthropic.com/news/contextual-retrieval).
- **[ED, but QA rather than retrieval] (search-snippet level; secondary source)** TQA-Bench reportedly found Markdown beat CSV, JSON and HTML for multi-table QA across 22 LLMs. Sources: [gist summary](https://gist.github.com/sabriguenes/90e663262c0f403d9688155795177f30), [arXiv 2411.19504](https://arxiv.org/abs/2411.19504).
- **[ED, QA] (search-snippet level)** OfficeQA Pro reportedly found HTML best overall by a slight margin, improving 7 of 11 agents. Some models benefited from hierarchical Markdown, which suggests the effect is model-dependent. Source: [arXiv 2603.08655](https://arxiv.org/pdf/2603.08655).
- **[ED, generation context] (search-snippet level)**
  - HtmlRAG argues HTML can beat plain text as retrieved context.
  - PIXELRAG (2026) reports that raw HTML pipelines did worse than plain-text RAG on most benchmarks.
  - These conflict, and neither measures table embedding recall.
  - Sources: [HtmlRAG arXiv 2411.02959](https://arxiv.org/pdf/2411.02959), [PIXELRAG arXiv 2606.28344](https://arxiv.org/pdf/2606.28344).
- **[VR/UH] (search-snippet level, practitioner blogs)**
  - Claims that HTML costs about 25% more tokens than Markdown pipes and JSON rows 40–60% more.
  - Claims that converting small tables (under 10 rows) to prose with an LLM "dramatically" improves retrieval.
  - Neither gives a controlled method.
  - Sources: [DEV Community](https://dev.to/kolmopdf/why-flattened-pdf-tables-break-rag-and-how-to-preserve-cell-semantics-in-markdown-42dn), [ai-tldr guide](https://ai-tldr.dev/learn/rag/chunking-and-ingestion/chunk-code-tables-markdown/).
- **[ED, preprocessing as a variable] (search-snippet level)** RAGit (2026) frames document preprocessing, including table handling, as an experimental variable for RAG. I did not read its table-specific numbers. Source: [arXiv 2610.24659](https://arxiv.org/pdf/2610.24659).

### Inferences
- The defaults listed in Q1 are best labelled established implementation practice or vendor recommendation, not empirically demonstrated. Results on format effects for LLM QA conflict, and should not be read as evidence about embedding retrieval.

### Gaps
- I found no vendor blog with a controlled retrieval-recall ablation of table serialization or granularity, such as Markdown vs. triplet vs. summary, or whole table vs. row groups, for natural-language table discovery. I could not verify the academic table-retrieval benchmarks (TARGET 2025; "Is Table Retrieval a Solved Problem?" 2024; Wang et al. 2022 "Table retrieval may not necessitate table-specific model design") this session. They are presumably covered by the academic-literature researcher.
