# ADR 0010: Document viewer

**Date:** 2026-12-01
**Status:** accepted. Agreed by Praveen and Mike after an evaluation of viewer libraries (including a measured test
on the benchmark's 2,043-page PDF); implemented as a minimal viewer.

## Context

YADA needs a read-only viewer for its documents: PDF, DOCX and Markdown. It must work fully offline and stay
practical for very large PDFs. Later it must open at a cited location, but that is not part of this decision.

## Decision

- **Established renderers, one per format; no rendering engine of our own.**
  - **PDF:** PDF.js (`pdfjs-dist`, Apache-2.0), using the **legacy build** for wider browser support, and its own
    viewer components (`PDFViewer`, `EventBus`, `PDFLinkService`).
  - **DOCX:** docx-preview (Apache-2.0; its dependency jszip is MIT or GPL-3.0-or-later).
  - **Markdown:** react-markdown with remark-gfm (MIT).
  - Each renderer, and its library, loads only when a document of its format is opened.
- **Unified viewers were rejected:**
  - @cyntler/react-doc-viewer renders DOCX through Microsoft Office Online, fetches its PDF worker from unpkg, and is
    abandoned;
  - omni-doc-viewer and Anyview are single-author projects, too immature to depend on;
  - the commercial SDKs can't ship with AGPL software.
- **`DocumentViewer`** (`app/src/components/domain/DocumentViewer/`) is given a source, a format and a name, and
  knows nothing of collections, investigations, ingestion or navigation.
  - It shows the name and the document. The caller decides where it is shown, and it fills the space it is given.
  - PDFs open at 100%, never fitted to the view. Large pages scroll both ways.
  - PDFs get previous and next buttons, an editable current page, and the page count.
  - DOCX and Markdown get no page numbers.
  - The renderers' own behaviour, such as text selection, is left as it is.
  - The PDF viewer instance is kept, so moving to a location can be added later without restructuring.
- **The original file:** `GET /api/v1/documents/{id}/file`.
  - It serves the original bytes, unchanged, with the format's media type and `Content-Disposition: inline`, whatever
    the document's ingestion state.
  - It supports byte ranges (Starlette's `FileResponse`), so PDF.js reads large files a part at a time.
  - A missing file is a 404; an unreadable one is a 500.
  - It finds the file through the storage abstraction, which gains `DocumentStorage.path()`: the object as a local
    file, to be read in place. Only local storage exists; no other provider was added.
- **Offline:**
  - PDF.js's worker is bundled. Its character maps, standard fonts, WebAssembly decoders and colour profiles are
    served at `/pdfjs/…` from the installed package, and copied into the build (`vite.config.ts`).
  - DOCX images and fonts come only from inside the file, as data URLs.
  - Markdown images are not loaded; their description is shown instead.
  - Links open only when followed, in a new tab.
  - Nothing goes to a CDN or a third-party service.

## Consequences

- A 2,043-page PDF opens in under a second. Jumping to any page takes tens of milliseconds, and PDF.js keeps about 10
  pages rendered, releasing the rest.
- Closing a document, or switching to another, ends PDF.js's worker and removes the rendered content.
- **Not yet done:** zoom, search, thumbnails, outlines, printing, downloading and citation highlighting.
  - For PDFs, a citation's page and fragments can be turned into rectangles on the page (shown in the evaluation).
  - Markdown blocks know their source lines; DOCX blocks know their paragraph indexes.
- **Rendering limits:**
  - DOCX has no true page layout (pages break only where the document says) and no tables of contents.
  - Fonts not embedded in a DOCX file are replaced by the system's fonts.
  - Markdown images and links to other files can't resolve, because only the Markdown file is stored.
