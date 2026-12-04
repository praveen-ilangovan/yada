// A Markdown document, fetched and rendered as Markdown is everywhere in the app (MarkdownContent: GitHub-flavoured
// Markdown; raw HTML shown as text; images described, not loaded; links opened in a new tab).
import { errorMessage } from '@yada/core'
import { useEffect, useState } from 'react'

import { MarkdownContent } from '@/components/ui/markdown'

import type { RendererProps } from './DocumentViewer'
import { fetchFile } from './fetchFile'
import { ViewerError, ViewerLoading } from './ViewerStatus'

type State = { status: 'loading' } | { status: 'ready'; text: string } | { status: 'error'; message: string }

export default function MarkdownDocument({ source }: RendererProps) {
  const [state, setState] = useState<State>({ status: 'loading' })

  useEffect(() => {
    const controller = new AbortController()
    fetchFile(source, controller.signal)
      .then((response) => response.text())
      .then((text) => {
        if (!controller.signal.aborted) setState({ status: 'ready', text })
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setState({ status: 'error', message: errorMessage(error) })
      })
    return () => controller.abort()
  }, [source])

  if (state.status === 'loading') return <ViewerLoading />
  if (state.status === 'error') return <ViewerError message={state.message} />
  return (
    <div className="h-full overflow-auto">
      <article className="mx-auto max-w-3xl px-6 py-6 wrap-break-word">
        <MarkdownContent>{state.text}</MarkdownContent>
      </article>
    </div>
  )
}
