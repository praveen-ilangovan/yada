// One document, shown as a file on a card: its icon, full name, a footnote with its details, a status indicator
// while it is not ready, and its actions. It is given the document and the actions' callbacks; it fetches nothing
// and knows nothing of lists, collections or the viewer.
import { canDelete, canRetry, extensionLabel, processingDetails, progressFraction, type Document } from '@yada/core'
import { CircleAlert, Clock } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { FileIcon } from '@/components/ui/file-icon'
import { ProgressRing } from '@/components/ui/progress-ring'

interface Props {
  document: Document
  onRetry?: (document: Document) => void
  onDelete?: (document: Document) => void
  /** Called when the document is opened (the card is clicked); the card is not clickable without it. */
  onOpen?: (document: Document) => void
}

const ADDED = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', year: 'numeric' })

export function DocumentItem({ document, onRetry, onDelete, onOpen }: Props) {
  const details =
    document.processing.status === 'ready'
      ? [`Added ${ADDED.format(new Date(document.created_at))}`]
      : processingDetails(document.processing)
  const retry = onRetry && canRetry(document)
  const remove = onDelete && canDelete(document)

  return (
    // The vertical padding is equal top and bottom, so the content stays centred; the bottom padding is also the
    // band the actions appear in, so revealing them never resizes the card, moves the content or covers it.
    <div className="group relative flex items-center gap-3 rounded-xl border border-input px-4 py-8">
      <FileIcon label={extensionLabel(document)} />
      <div className="min-w-0 flex-1">
        {onOpen ? (
          // The name opens the document; its ::after covers the card, so the whole card is clickable, while the
          // actions (positioned later) stay above it and remain their own buttons.
          <button
            type="button"
            onClick={(event) => {
              event.currentTarget.focus() // (Safari does not focus a clicked button) so focus can come back to it
              onOpen(document)
            }}
            className="block text-left wrap-anywhere outline-none after:absolute after:inset-0 after:rounded-xl focus-visible:after:ring-3 focus-visible:after:ring-ring/50"
          >
            {document.name}
          </button>
        ) : (
          <p className="wrap-anywhere">{document.name}</p>
        )}
        <p className="mt-0.5 text-xs text-muted-foreground">{details.join(' · ')}</p>
      </div>
      <Status document={document} />
      {(retry || remove) && (
        // Shown on hover or when one of them has keyboard focus, and always on devices without hover.
        <div className="absolute right-2 bottom-1 flex gap-1 opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 hover-none:opacity-100">
          {retry && (
            <Button type="button" variant="outline" size="xs" onClick={() => onRetry(document)}>
              Retry
            </Button>
          )}
          {remove && (
            <Button type="button" variant="outline" size="xs" onClick={() => onDelete(document)}>
              Delete
            </Button>
          )}
        </div>
      )}
    </div>
  )
}

/** The status indicator, on the right, while the document is not ready. */
function Status({ document }: { document: Document }) {
  const { status, progress } = document.processing
  switch (status) {
    case 'ready':
      return null
    case 'queued':
      return <Clock aria-label="Waiting to be processed" role="img" className="size-5 shrink-0" />
    case 'running':
      return (
        <ProgressRing
          value={progress ? progressFraction(progress) : null}
          label={`Processing ${document.name}`}
          className="size-8 shrink-0"
        />
      )
    case 'failed':
      return <CircleAlert aria-label="Processing failed" role="img" className="size-5 shrink-0" />
  }
}
