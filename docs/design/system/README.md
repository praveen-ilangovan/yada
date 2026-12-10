# γada

The design system for the YADA application: the desktop or web interface for YADA (Yet Another Document Analyser), an investigation agent for documents. The brand identity is locked; tokens and components have not been decided yet. Praveen, Donna and Mike will settle them together.

## The product

YADA lets a language model search, read and navigate a collection of documents, then answer with citations checked against the evidence it was shown. The application turns this into four experiences, built in this order:

1. **Ingestion.** A first-run welcome screen inviting the person to add a document. A reusable progress component shows the real ingestion stages and progress. Ingestion keeps running when the interface closes, and its status comes back when the interface reopens. The first ingested document goes into a Default Collection.
2. **Documents and collections.** Viewing documents, and creating, renaming and managing collections and what they contain.
3. **Settings.** Investigation models, providers, embeddings, the curator and API credentials.
4. **Investigation.** An investigation workspace, not a chat. It shows progress, answers and interactive citations. Opening a citation shows the source document with the cited unit, block or span highlighted, in an existing document viewer.

## Brand identity (locked 2026-11-30, ADR 0005)

- **Symbol:** lowercase gamma, **γ**, in Noto Serif Display, weight 300.
- **Wordmark:** **γada**: γ in Noto Serif Display 300, ada in Jura 400. Scale 1.0, baseline shift 0, letter spacing 0, no added γ–a gap.
- **Colour:** monochrome. Black `#000000` on light grounds, white `#FFFFFF` on dark grounds.
- **Purely typographic:** no magnifying glass or other motif.
- **Character:** minimalistic, futuristic, sophisticated.
- **Avoid:** the conventional AI chatbot look, such as chat bubbles as the main surface, sparkle icons and purple-to-blue gradients.
- **App icon, favicon and avatar:** the γ, unchanged, centred on a full-bleed square: black on white or white on black.
- **Assets:** outlined SVG and PNG in `docs/design/brand/` in the repository.

## Vocabulary the interface will need

These terms come from YADA's own model and documentation:

- document, collection, ingestion
- section, block, FEU (retrieval unit), span, page
- investigation, session, step, evidence key (`[S3]`)
- citation status: valid, partially valid, unverifiable

## Open questions

- Brand usage: clear space, minimum size and a symbol and wordmark lockup.
- Palette and theme: light first, dark first, or both from the start.
- Interface typefaces: display, text and monospace (for evidence keys and passages).
- Ingestion stages: what the progress component names and shows.
- Citation states: how valid, partially valid and unverifiable are told apart without depending on colour alone.
- Platform: desktop app, local web app or both. This affects the components.
