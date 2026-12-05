// One collection, shown as a fanned bundle of files on a card: its icon, full name and how many documents it holds.
// It is given the collection, and what opening it does; it fetches nothing and knows nothing of lists or routes.
import { documentCountLabel, type Collection } from '@yada/core'

import { FileStackIcon } from '@/components/ui/file-stack-icon'

interface Props {
  collection: Collection
  /** Called when the collection is opened (the card is clicked); the card is not clickable without it. */
  onOpen?: (collection: Collection) => void
}

export function CollectionItem({ collection, onOpen }: Props) {
  return (
    // DocumentItem's card: the same boundary, padding (which reserves its actions' band), icon size and type.
    <div className="relative flex items-center gap-3 rounded-xl border border-input bg-card px-4 py-8">
      <FileStackIcon />
      <div className="min-w-0 flex-1">
        {onOpen ? (
          // As DocumentItem's: the name opens the collection, and its ::after covers the card, so all of it is
          // clickable.
          <button
            type="button"
            onClick={(event) => {
              event.currentTarget.focus() // (Safari does not focus a clicked button) so focus can come back to it
              onOpen(collection)
            }}
            className="block text-left wrap-anywhere outline-none after:absolute after:inset-0 after:rounded-xl focus-visible:after:ring-3 focus-visible:after:ring-ring/50"
          >
            {collection.name}
          </button>
        ) : (
          <p className="wrap-anywhere">{collection.name}</p>
        )}
        <p className="mt-0.5 text-xs text-muted-foreground">{documentCountLabel(collection.document_count)}</p>
      </div>
    </div>
  )
}
