// A Markdown document, fetched and rendered as Markdown is everywhere in the app (MarkdownContent: GitHub-flavoured
// Markdown; raw HTML shown as text; images described, not loaded; links opened in a new tab). Given a place in it
// (`focus.lines`: the source lines that show its blocks, as stored when it was parsed), the elements written there are
// outlined, and the first is scrolled into view.
import { errorMessage } from '@yada/core'
import { useEffect, useRef, useState } from 'react'

import { MarkdownContent } from '@/components/ui/markdown'

import type { RendererProps } from './DocumentViewer'
import { fetchFile } from './fetchFile'
import { ViewerError, ViewerLoading } from './ViewerStatus'

type State = { status: 'loading' } | { status: 'ready'; text: string } | { status: 'error'; message: string }

export default function MarkdownDocument({ source, focus }: RendererProps) {
  const [state, setState] = useState<State>({ status: 'loading' })
  const article = useRef<HTMLElement>(null)
  const lines = focus?.lines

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

  // Once the text and the lines are both in, the first highlighted element is brought into view.
  useEffect(() => {
    if (state.status === 'ready' && lines?.length) {
      article.current?.querySelector('[data-evidence]')?.scrollIntoView?.({ block: 'center' })
    }
  }, [state, lines])

  if (state.status === 'loading') return <ViewerLoading />
  if (state.status === 'error') return <ViewerError message={state.message} />
  return (
    <div className="h-full overflow-auto">
      <article
        ref={article}
        className="mx-auto max-w-3xl px-6 py-6 wrap-break-word [&_[data-evidence]]:rounded-sm [&_[data-evidence]]:bg-muted [&_[data-evidence]]:outline-2 [&_[data-evidence]]:outline-offset-4 [&_[data-evidence]]:outline-foreground"
      >
        <MarkdownContent highlightLines={lines}>{state.text}</MarkdownContent>
      </article>
    </div>
  )
}
