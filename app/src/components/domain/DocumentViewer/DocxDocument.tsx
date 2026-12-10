// A DOCX document, rendered by docx-preview into the page as HTML: its own layout, styles, fonts and images, page by
// page where the document marks its page breaks. Images and fonts come only from inside the file (as data URLs, so
// nothing is left behind when it closes); a link to a web page opens only if followed. Opened on a place in it (the
// evidence viewer), it renders the document's marked copy instead (`?view=marked`: every paragraph marked by the
// parser's numbering; the original is unchanged), and marks the paragraphs that show the place's blocks
// (`markParagraphs`), scrolling the first into view.
import { cn } from 'cn'
import { useEffect, useRef, useState } from 'react'

import type { RendererProps } from './DocumentViewer'
import { EVIDENCE_HIGHLIGHT, markParagraphs } from './evidenceHighlight'
import { fetchFile } from './fetchFile'
import { viewerFailure, type ViewerFailure } from './viewerFailure'
import { ViewerError, ViewerLoading } from './ViewerStatus'

type State = { status: 'loading' } | { status: 'ready'; marker: string } | { status: 'error'; failure: ViewerFailure }

export default function DocxDocument({ source, focus }: RendererProps) {
  const marked = focus !== undefined // opened on a place in it: its marked copy
  const paragraphs = focus?.paragraphs
  const body = useRef<HTMLDivElement>(null)
  const styles = useRef<HTMLDivElement>(null)
  const [state, setState] = useState<State>({ status: 'loading' })

  useEffect(() => {
    const controller = new AbortController()
    const bodyElement = body.current
    const stylesElement = styles.current

    void (async () => {
      const [{ renderAsync }, response] = await Promise.all([
        import('docx-preview'),
        fetchFile(marked ? `${source}?view=marked` : source, controller.signal),
      ])
      const marker = response.headers.get('X-Yada-Paragraph-Marker') ?? ''
      const file = await response.blob()
      if (controller.signal.aborted || !bodyElement || !stylesElement) return
      await renderAsync(file, bodyElement, stylesElement, {
        className: 'docx',
        inWrapper: true,
        breakPages: true,
        renderHeaders: true,
        renderFooters: true,
        renderFootnotes: true,
        renderEndnotes: true,
        useBase64URL: true,
      })
      if (!controller.signal.aborted) setState({ status: 'ready', marker })
    })().catch((error: unknown) => {
      if (!controller.signal.aborted) setState({ status: 'error', failure: viewerFailure(error) })
    })

    return () => {
      controller.abort()
      bodyElement?.replaceChildren()
      stylesElement?.replaceChildren()
    }
  }, [source, marked])

  // Once the document is rendered and the place located, its paragraphs are marked, and the first brought into view.
  useEffect(() => {
    if (state.status !== 'ready' || !body.current || !paragraphs) return
    markParagraphs(body.current, state.marker, paragraphs)[0]?.scrollIntoView?.({ block: 'center' })
  }, [state, paragraphs])

  return (
    <div className="relative h-full min-h-0">
      {state.status === 'loading' && <ViewerLoading />}
      {state.status === 'error' && <ViewerError failure={state.failure} />}
      <div ref={styles} />
      {/* The rendered pages keep the document's own size and scroll both ways as needed. */}
      <div
        ref={body}
        className={cn('absolute inset-0 overflow-auto', EVIDENCE_HIGHLIGHT)}
        hidden={state.status !== 'ready'}
      />
    </div>
  )
}
