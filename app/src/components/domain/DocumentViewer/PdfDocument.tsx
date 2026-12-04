// A PDF, rendered by PDF.js's own viewer (PDFViewer): it draws only the pages near the view and releases the rest,
// reads the file in byte ranges, and keeps its text layer, so text can be selected as the browser allows. Pages are
// shown at their natural size (100%); a page wider or taller than the view scrolls.
//
// Given a place in it (`focus`), it opens at that place's first page. The viewer is kept in a ref, so later work can
// move it to a point on a page through the same instance.
import { errorMessage } from '@yada/core'
import 'pdfjs-dist/legacy/web/pdf_viewer.css'

import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'

import { Button } from '@/components/ui/button'

import type { RendererProps } from './DocumentViewer'
import { loadPdfjs, PDFJS_ASSETS } from './pdfjs'
import { ViewerError, ViewerLoading } from './ViewerStatus'

type PDFViewer = import('pdfjs-dist/legacy/web/pdf_viewer.mjs').PDFViewer

type State = { status: 'loading' } | { status: 'ready'; pages: number } | { status: 'error'; message: string }

export default function PdfDocument({ source, focus }: RendererProps) {
  const firstPage = focus?.pages[0]
  const container = useRef<HTMLDivElement>(null)
  const pagesElement = useRef<HTMLDivElement>(null)
  const viewer = useRef<PDFViewer | null>(null)
  const [state, setState] = useState<State>({ status: 'loading' })
  const [page, setPage] = useState(1)

  useEffect(() => {
    let closed = false
    let release = () => {}

    void (async () => {
      const { pdfjs, viewer: components } = await loadPdfjs()
      if (closed || !container.current || !pagesElement.current) return
      const eventBus = new components.EventBus()
      // A link to a web page opens in a new tab, so following one never leaves the app.
      const linkService = new components.PDFLinkService({
        eventBus,
        externalLinkTarget: components.LinkTarget.BLANK,
        externalLinkRel: 'noopener noreferrer nofollow',
      })
      const pdfViewer = new components.PDFViewer({
        container: container.current,
        viewer: pagesElement.current,
        eventBus,
        linkService,
      })
      linkService.setViewer(pdfViewer)
      eventBus.on('pagesinit', () => {
        pdfViewer.currentScaleValue = '1' // 100%: the page's own size, never fitted to the view
        if (firstPage !== undefined) pdfViewer.currentPageNumber = Math.min(Math.max(1, firstPage), pdfViewer.pagesCount)
      })
      eventBus.on('pagechanging', ({ pageNumber }: { pageNumber: number }) => setPage(pageNumber))

      const task = pdfjs.getDocument({ url: source, ...PDFJS_ASSETS })
      release = () => {
        // Closing, or switching documents: the viewer lets go of its pages, and the document and its worker end.
        pdfViewer.setDocument(null as never)
        linkService.setDocument(null)
        void task.destroy()
        viewer.current = null
      }
      const pdf = await task.promise
      if (closed) return
      pdfViewer.setDocument(pdf)
      linkService.setDocument(pdf)
      viewer.current = pdfViewer
      setState({ status: 'ready', pages: pdf.numPages })
    })().catch((error: unknown) => {
      if (!closed) setState({ status: 'error', message: pdfFailure(error) })
    })

    return () => {
      closed = true
      release()
    }
  }, [source, firstPage])

  const goTo = (pageNumber: number) => {
    if (viewer.current && state.status === 'ready') {
      viewer.current.currentPageNumber = Math.min(Math.max(1, pageNumber), state.pages)
    }
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      {state.status === 'ready' && <PageNavigation page={page} pages={state.pages} onGoTo={goTo} />}
      {state.status === 'loading' && <ViewerLoading />}
      {state.status === 'error' && <ViewerError message={state.message} />}
      <div className="relative min-h-0 flex-1">
        {/* PDF.js requires its container to be absolutely positioned; it scrolls both ways as the pages need. */}
        <div ref={container} className="absolute inset-0 overflow-auto">
          <div ref={pagesElement} className="pdfViewer" />
        </div>
      </div>
    </div>
  )
}

/** Previous, the current page (editable, to go straight to another), the page count, and next. */
function PageNavigation({ page, pages, onGoTo }: { page: number; pages: number; onGoTo: (page: number) => void }) {
  const [typed, setTyped] = useState<string | null>(null) // what is being typed, until it is applied
  const id = useId()

  const apply = () => {
    if (typed === null) return
    const wanted = Number.parseInt(typed, 10)
    if (Number.isInteger(wanted)) onGoTo(wanted)
    setTyped(null)
  }

  return (
    <nav aria-label="Pages" className="flex shrink-0 items-center justify-center gap-2 border-b border-border px-2 py-1">
      <Button
        type="button"
        variant="ghost"
        size="icon-sm"
        aria-label="Previous page"
        disabled={page <= 1}
        onClick={() => onGoTo(page - 1)}
      >
        <ChevronLeft aria-hidden />
      </Button>
      <label htmlFor={id} className="sr-only">
        Page
      </label>
      <input
        id={id}
        inputMode="numeric"
        value={typed ?? String(page)}
        onChange={(event) => setTyped(event.target.value.replace(/\D/g, ''))}
        onKeyDown={(event) => {
          if (event.key === 'Enter') apply()
          if (event.key === 'Escape') setTyped(null)
        }}
        onBlur={apply}
        className="h-8 w-16 rounded-md border border-input bg-background px-2 text-right text-sm tabular-nums outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
      />
      <span className="text-sm text-muted-foreground tabular-nums">of {pages}</span>
      <Button
        type="button"
        variant="ghost"
        size="icon-sm"
        aria-label="Next page"
        disabled={page >= pages}
        onClick={() => onGoTo(page + 1)}
      >
        <ChevronRight aria-hidden />
      </Button>
    </nav>
  )
}

/** Why the PDF cannot be shown. PDF.js reports a failed request by its status alone (not the server's reason). */
function pdfFailure(error: unknown): string {
  const status = (error as { status?: unknown } | null)?.status
  if (status === 404) return 'its original file is missing, or the document no longer exists'
  if (typeof status === 'number') return `the file could not be read (${status})`
  return errorMessage(error)
}
