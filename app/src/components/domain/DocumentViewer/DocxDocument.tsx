// A DOCX document, rendered by docx-preview into the page as HTML: its own layout, styles, fonts and images, page by
// page where the document marks its page breaks. Images and fonts come only from inside the file (as data URLs, so
// nothing is left behind when it closes); a link to a web page opens only if followed.
import { errorMessage } from '@yada/core'
import { useEffect, useRef, useState } from 'react'

import type { RendererProps } from './DocumentViewer'
import { fetchFile } from './fetchFile'
import { ViewerError, ViewerLoading } from './ViewerStatus'

type State = { status: 'loading' } | { status: 'ready' } | { status: 'error'; message: string }

export default function DocxDocument({ source }: RendererProps) {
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
        fetchFile(source, controller.signal),
      ])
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
      if (!controller.signal.aborted) setState({ status: 'ready' })
    })().catch((error: unknown) => {
      if (!controller.signal.aborted) setState({ status: 'error', message: errorMessage(error) })
    })

    return () => {
      controller.abort()
      bodyElement?.replaceChildren()
      stylesElement?.replaceChildren()
    }
  }, [source])

  return (
    <div className="relative h-full min-h-0">
      {state.status === 'loading' && <ViewerLoading />}
      {state.status === 'error' && <ViewerError message={state.message} />}
      <div ref={styles} />
      {/* The rendered pages keep the document's own size and scroll both ways as needed. */}
      <div ref={body} className="absolute inset-0 overflow-auto" hidden={state.status !== 'ready'} />
    </div>
  )
}
