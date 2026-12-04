// A read-only view of one document: its name above its content, rendered by the renderer for its format, which is
// loaded only when a document of that format is opened. It is given where the file is (`source`), its format and its
// name, and knows nothing else: not collections, investigations, ingestion or the app's navigation. It fills the
// space it is given; where that is, is the caller's business. It may be given a place in the document to show
// (`focus`): what it is in a line under the name, and the renderer taken to it (a PDF to its first page; Markdown to
// its lines, highlighted). When some or all of its blocks could not be found in the document as stored now, a line
// says so: nothing is guessed in their place.
import type { FileType } from '@yada/core'
import { lazy, Suspense, type ReactNode } from 'react'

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
}

/** A place in a document: what it is, in a line ("[S6] · p. 642 · Chapter XII"), its pages (from 1; none where the
 * format has none) and its blocks; for Markdown, once located, the source lines that show its blocks (1-based, first
 * and last inclusive); and whether some or all of its blocks could not be found in the document as stored now. */
export interface ViewerFocus {
  caption: string
  pages: readonly number[]
  blockIds: readonly string[]
  lines?: readonly (readonly number[])[]
  notFound?: 'some' | 'all'
}

const NOT_FOUND = {
  some: 'Some of its blocks cannot be found in the document as stored now; those found are highlighted.',
  all: 'Its place in the document as stored now cannot be found.',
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

export function DocumentViewer({ source, format, name, headerAction, focus }: DocumentViewerProps) {
  const Renderer = RENDERERS[format]
  return (
    <section aria-label={name} className="flex h-full min-h-0 flex-col">
      <header className="flex shrink-0 items-start gap-2 border-b border-border py-2 pr-2 pl-4">
        <div className="min-w-0 flex-1 self-center">
          <h2 className="font-medium wrap-anywhere">{name}</h2>
          {focus && <p className="text-sm text-muted-foreground wrap-anywhere">{focus.caption}</p>}
          {focus?.notFound && <p className="text-sm">{NOT_FOUND[focus.notFound]}</p>}
        </div>
        {headerAction}
      </header>
      <div className="min-h-0 flex-1">
        <Suspense fallback={<ViewerLoading />}>
          {/* A new key for each document: the renderer starts afresh, and nothing of the previous one is kept. */}
          <Renderer key={source} source={source} focus={focus} />
        </Suspense>
      </div>
    </section>
  )
}
