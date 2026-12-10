// A read-only view of one document: its name above its content, rendered by the renderer for its format, which is
// loaded only when a document of that format is opened. It is given where the file is (`source`), its format and its
// name, and knows nothing else: not collections, investigations, ingestion or the app's navigation. It fills the
// space it is given; where that is, is the caller's business. It may be given a place in the document to show
// (`focus`): what it is in a line under the name, and the renderer taken to it (a PDF to its first page; Markdown to
// its lines, DOCX to its paragraphs and PDF to its regions, highlighted), with any notes on it (that some of its blocks cannot be found,
// or cannot be highlighted here) under the caption: nothing is guessed in their place. When it cannot be shown, it says
// so by its name, in the same words for every format; why its file was not found is the caller's to tell
// (`whyNotFound`), since the viewer reads nothing but the file.
import type { FileType } from '@yada/core'
import { lazy, Suspense, type ReactNode } from 'react'

import type { MarkedRange } from './evidenceHighlight'
import { ViewerDocument, type WhyNotFound } from './viewerFailure'
import { ViewerLoading } from './ViewerStatus'

export interface DocumentViewerProps {
  /** Where the document's original file is served. */
  source: string
  format: FileType
  name: string
  /** Something the caller places at the end of the header (e.g. a control to close the view); nothing by default. */
  headerAction?: ReactNode
  /** A place in the document to show, if any. */
  focus?: ViewerFocus
  /** When its file is not found: whether its document is still there (its original file missing) or gone. */
  whyNotFound?: WhyNotFound
}

/** A place in a document: what it is, in a line ("[S6] · p. 642 · Chapter XII"), its pages (from 1; none where the
 * format has none) and its blocks; once located, for Markdown the source lines that show its blocks (1-based, first
 * and last inclusive), for DOCX the paragraphs of the marked copy that do, for PDF their regions ([page, x0, y0, x1,
 * y1]: ADR 0014); and notes on it, each a line. */
export interface ViewerFocus {
  caption: string
  pages: readonly number[]
  blockIds: readonly string[]
  lines?: readonly (readonly number[])[]
  paragraphs?: readonly MarkedRange[]
  regions?: readonly (readonly number[])[]
  notes?: readonly string[]
}


/** What every renderer is given. */
export interface RendererProps {
  source: string
  focus?: ViewerFocus
}

const RENDERERS = {
  pdf: lazy(() => import('./PdfDocument')),
  docx: lazy(() => import('./DocxDocument')),
  md: lazy(() => import('./MarkdownDocument')),
} satisfies Record<FileType, unknown>

export function DocumentViewer({ source, format, name, headerAction, focus, whyNotFound }: DocumentViewerProps) {
  const Renderer = RENDERERS[format]
  return (
    <section aria-label={name} className="flex h-full min-h-0 flex-col">
      <header className="flex shrink-0 items-start gap-2 border-b border-border py-2 pr-2 pl-4">
        <div className="min-w-0 flex-1 self-center type-body">
          <h2 className="type-identifier wrap-anywhere">{name}</h2>
          {focus && <p className="type-ui text-muted-foreground wrap-anywhere">{focus.caption}</p>}
          {focus?.notes?.map((note) => (
            <p key={note} className="type-ui">
              {note}
            </p>
          ))}
        </div>
        {headerAction}
      </header>
      <div className="min-h-0 flex-1">
        <Suspense fallback={<ViewerLoading />}>
          {/* A new key for each document: the renderer starts afresh, and nothing of the previous one is kept. */}
          <ViewerDocument.Provider value={{ name, whyNotFound }}>
            <Renderer key={source} source={source} focus={focus} />
          </ViewerDocument.Provider>
        </Suspense>
      </div>
    </section>
  )
}
