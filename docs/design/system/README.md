# γada

The design system for the YADA application: the desktop or web interface for YADA (Yet Another Document Analyser), an investigation agent for documents. This is a starting brief. No tokens, components or assets have been decided yet. Praveen, Donna and Mike will settle them together.

## The product

YADA lets a language model search, read and navigate a collection of documents, then answer with citations checked against the evidence it was shown. The application turns this into four experiences, built in this order:

1. **Ingestion.** A first-run welcome screen inviting the person to add a document. A reusable progress component shows the real ingestion stages and progress. Ingestion keeps running when the interface closes, and its status comes back when the interface reopens. The first ingested document goes into a Default Collection.
2. **Documents and collections.** Viewing documents, and creating, renaming and managing collections and what they contain.
3. **Settings.** Investigation models, providers, embeddings, the curator and API credentials.
4. **Investigation.** An investigation workspace, not a chat. It shows progress, answers and interactive citations. Opening a citation shows the source document with the cited unit, block or span highlighted, in an existing document viewer.

## Identity brief (agreed so far)

- **Symbol:** lowercase gamma, **γ**, stands alone as the brand symbol.
- **Wordmark:** built on **γada**.
- **Motif to explore:** a magnifying glass, possibly combined with the γ.
- **Character:** minimalistic, futuristic, sophisticated.
- **Avoid:** the conventional AI chatbot look, such as chat bubbles as the main surface, sparkle icons and purple-to-blue gradients.

## Vocabulary the interface will need

These terms come from YADA's own model and documentation:

- document, collection, ingestion
- section, block, FEU (retrieval unit), span, page
- investigation, session, step, evidence key (`[S3]`)
- citation status: valid, partially valid, unverifiable

## Open questions

- Wordmark: the γ treatment, letter case, and how the magnifying glass appears.
- Palette and theme: light first, dark first, or both from the start.
- Typefaces: display, text and monospace (for evidence keys and passages).
- Ingestion stages: what the progress component names and shows.
- Citation states: how valid, partially valid and unverifiable are told apart without depending on colour alone.
- Platform: desktop app, local web app or both. This affects the components.
