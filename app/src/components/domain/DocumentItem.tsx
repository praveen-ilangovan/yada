// One document, as a compact row of a list: a small badge with its file type, its name, its details (when it was added,
// or where its processing is, with a status indicator while it is not ready) and its actions. It is given the document
// and the actions its parent offers (callbacks, and what Manage collections opens); it fetches nothing, and knows
// nothing of lists, routes, the viewer, or which collection it is shown in.
import {
  canDelete,
  canManageCollections,
  canRetry,
  extensionLabel,
  processingDetails,
  progressFraction,
  type Document,
} from '@yada/core'
import { cn } from 'cn'
import { CircleAlert, Clock, FileXCorner } from 'lucide-react'
import type { ReactNode } from 'react'

import { Button } from '@/components/ui/button'
import { FileTypeBadge } from '@/components/ui/file-type-badge'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { ProgressRing } from '@/components/ui/progress-ring'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'

interface Props {
  document: Document
  onRetry?: (document: Document) => void
  onDelete?: (document: Document) => void
  /** Called when the document is opened (the card is clicked); the card is not clickable without it. */
  onOpen?: (document: Document) => void
  /** What its Manage collections action opens, in a popover (only while open); ready documents only. */
  manageCollections?: (document: Document) => ReactNode
  /** Its parent's own action on it, where it lists a collection's documents: taking it out of that collection. */
  onRemoveFromCollection?: (document: Document) => void
}

const ADDED = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', year: 'numeric' })

export function DocumentItem({ document, onRetry, onDelete, onOpen, manageCollections, onRemoveFromCollection }: Props) {
  const details =
    document.processing.status === 'ready'
      ? [`Added ${ADDED.format(new Date(document.created_at))}`]
      : processingDetails(document.processing)
  const retry = onRetry && canRetry(document)
  const manage = manageCollections && canManageCollections(document)
  const remove = onDelete && canDelete(document)

  const hasActions = Boolean(retry || remove || manage || onRemoveFromCollection)
  return (
    // No boundary at rest: hovering raises it a step (the muted surface), and keyboard focus on its name rings it. Its
    // details sit on the right; its actions take their place (the same grid cell, so nothing moves) on hover, while
    // one of them has focus or its popover is open. Without hover (touch), the details go under the name and the
    // actions are always shown, below them.
    <div className="group relative grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-x-3 rounded-md px-3 py-2 transition-colors hover:bg-muted has-focus-visible:bg-muted hover-none:items-start">
      <FileTypeBadge label={extensionLabel(document)} className="col-start-1 row-start-1 hover-none:mt-0.5" />
      <div className="col-start-2 row-start-1 min-w-0">
        {onOpen ? (
          // The name opens the document; its ::after covers the row, so the whole row is clickable, while the actions
          // (later in the row) stay above it and remain their own buttons.
          <button
            type="button"
            title={document.name}
            onClick={(event) => {
              event.currentTarget.focus() // (Safari does not focus a clicked button) so focus can come back to it
              onOpen(document)
            }}
            className="block max-w-full truncate text-left font-mono text-sm outline-none after:absolute after:inset-0 after:rounded-md focus-visible:after:ring-2 focus-visible:after:ring-ring/60"
          >
            {document.name}
          </button>
        ) : (
          <p title={document.name} className="truncate font-mono text-sm">
            {document.name}
          </p>
        )}
      </div>
      <p
        className={cn(
          'col-start-3 row-start-1 flex items-center gap-1.5 justify-self-end text-xs text-muted-foreground tabular-nums',
          'hover-none:col-start-2 hover-none:row-start-2 hover-none:mt-0.5 hover-none:justify-self-start',
          hasActions && 'group-hover:invisible group-has-focus-visible:invisible group-has-data-[state=open]:invisible',
        )}
      >
        <Status document={document} />
        <span>{details.join(' · ')}</span>
      </p>
      {hasActions && (
        <div
          className={cn(
            'relative col-start-3 row-start-1 flex flex-wrap gap-1 justify-self-end opacity-0',
            'group-hover:opacity-100 group-has-focus-visible:opacity-100 group-has-data-[state=open]:opacity-100',
            'hover-none:col-span-2 hover-none:col-start-2 hover-none:row-start-3 hover-none:mt-2 hover-none:justify-self-start hover-none:opacity-100',
          )}
        >
          {manage && (
            <Popover>
              <PopoverTrigger asChild>
                <Button type="button" variant="outline" size="xs">
                  Manage collections
                </Button>
              </PopoverTrigger>
              <PopoverContent aria-label={`Collections of ${document.name}`}>{manageCollections(document)}</PopoverContent>
            </Popover>
          )}
          {retry && (
            <Button type="button" variant="outline" size="xs" onClick={() => onRetry(document)}>
              Retry
            </Button>
          )}
          {onRemoveFromCollection && (
            // "Remove", with what it removes from (the collection, not the Library) in its name and tooltip.
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  type="button"
                  variant="outline"
                  size="xs"
                  aria-label="Remove from collection"
                  onClick={() => onRemoveFromCollection(document)}
                >
                  <FileXCorner aria-hidden />
                  Remove
                </Button>
              </TooltipTrigger>
              <TooltipContent side="bottom">Remove from collection</TooltipContent>
            </Tooltip>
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

/** The status indicator, beside its details, while the document is not ready. */
function Status({ document }: { document: Document }) {
  const { status, progress } = document.processing
  switch (status) {
    case 'ready':
      return null
    case 'queued':
      return <Clock aria-label="Waiting to be processed" role="img" className="size-3.5 shrink-0" />
    case 'running':
      return (
        <ProgressRing
          value={progress ? progressFraction(progress) : null}
          label={`Processing ${document.name}`}
          className="size-4 shrink-0"
        />
      )
    case 'failed':
      return <CircleAlert aria-label="Processing failed" role="img" className="size-3.5 shrink-0" />
  }
}
