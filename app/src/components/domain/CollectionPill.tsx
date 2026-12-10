// The collection a view belongs to, named in the navbar (a session's): its mark and name in a quiet outlined pill, the
// same on every screen. It opens the collection's panel beside the view, and closes it again; it says which
// (aria-expanded). A long name gives way (truncates; the full name is its tooltip), never the view's own title beside
// it: the pill takes at most `max-w-[40%]` of the row.
import type { Ref } from 'react'

import { CollectionIcon } from '@/components/domain/CollectionIcon'
import { COLLECTION_OPENER } from '@/components/domain/collectionPanelTargets'
import { cn } from 'cn'

interface Props {
  id: string
  name: string
  /** Whether its panel is open. */
  open: boolean
  onToggle: () => void
  ref?: Ref<HTMLButtonElement>
  className?: string
}

export function CollectionPill({ id, name, open, onToggle, ref, className }: Props) {
  return (
    <button
      ref={ref}
      type="button"
      title={name}
      aria-expanded={open}
      {...{ [COLLECTION_OPENER]: id }}
      onClick={onToggle}
      className={cn(
        'flex min-w-0 max-w-[40%] shrink-0 items-center gap-2 rounded-full border border-border px-3 py-1 type-entity-name-sm',
        'outline-none transition-colors hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring aria-expanded:bg-muted',
        className,
      )}
    >
      <CollectionIcon />
      <span className="sr-only">Collection:</span>{' '}
      <span className="min-w-0 truncate">{name}</span>
    </button>
  )
}
