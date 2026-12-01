// A read-only view of one document: its name above its content, rendered by the renderer for its format, which is
// loaded only when a document of that format is opened. It is given where the file is (`source`), its format and its
// name, and knows nothing else: not collections, investigations, ingestion or the app's navigation. It fills the
// space it is given; where that is, is the caller's business.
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
}

const RENDERERS = {
  pdf: lazy(() => import('./PdfDocument')),
  docx: lazy(() => import('./DocxDocument')),
  md: lazy(() => import('./MarkdownDocument')),
} satisfies Record<FileType, unknown>

export function DocumentViewer({ source, format, name, headerAction }: DocumentViewerProps) {
  const Renderer = RENDERERS[format]
  return (
    <section aria-label={name} className="flex h-full min-h-0 flex-col">
      <header className="flex shrink-0 items-start gap-2 border-b border-border py-2 pr-2 pl-4">
        <h2 className="min-w-0 flex-1 self-center font-medium wrap-anywhere">{name}</h2>
        {headerAction}
      </header>
      <div className="min-h-0 flex-1">
        <Suspense fallback={<ViewerLoading />}>
          {/* A new key for each document: the renderer starts afresh, and nothing of the previous one is kept. */}
          <Renderer key={source} source={source} />
        </Suspense>
      </div>
    </section>
  )
}
