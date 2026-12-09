// One collection, as a quiet container that previews what it holds: its name and how many documents it holds, then
// the first few of them (each with its file type), and how many more there are; an empty collection says so in one
// line. Its height follows its contents. It is given the collection, its preview (the documents, once read) and what
// opening it does; it fetches nothing and knows nothing of lists or routes.
import { documentCountLabel, extensionLabel, type Collection, type Document } from '@yada/core'

import { FileTypeBadge } from '@/components/ui/file-type-badge'

interface Props {
  collection: Collection
  /** Its first documents, once read (up to `previewSize` are shown); until then, their room is kept. */
  preview?: Document[]
  /** How many documents its preview shows at most. */
  previewSize?: number
  /** Called when the collection is opened (it is clicked); it is not clickable without it. */
  onOpen?: (collection: Collection) => void
}

export function CollectionItem({ collection, preview, previewSize = 4, onOpen }: Props) {
  const count = collection.document_count
  const shown = preview?.slice(0, previewSize)
  // Until the preview is read, as many empty lines as it will show, so the container does not grow when it arrives.
  const lines = shown?.length ?? Math.min(count, previewSize)
  const more = count - lines

  return (
    // A quiet surface (the card colour, mostly transparent) with no boundary; hover and keyboard focus raise it.
    <div className="relative flex flex-col gap-3 rounded-xl bg-card/40 p-4 transition-colors hover:bg-card/60 has-focus-visible:bg-card/60">
      <div className="flex items-baseline justify-between gap-3">
        {onOpen ? (
          // The name opens the collection, and its ::after covers the container, so all of it is clickable.
          <button
            type="button"
            onClick={(event) => {
              event.currentTarget.focus() // (Safari does not focus a clicked button) so focus can come back to it
              onOpen(collection)
            }}
            className="min-w-0 text-left font-medium wrap-anywhere outline-none after:absolute after:inset-0 after:rounded-xl focus-visible:after:ring-2 focus-visible:after:ring-ring/60"
          >
            {collection.name}
          </button>
        ) : (
          <p className="min-w-0 font-medium wrap-anywhere">{collection.name}</p>
        )}
        <span className="shrink-0 text-xs text-muted-foreground tabular-nums">{documentCountLabel(count)}</span>
      </div>
      {count === 0 ? (
        <p className="text-xs text-muted-foreground">No documents yet</p>
      ) : (
        <div className="flex flex-col gap-2">
          <ul className="flex flex-col gap-1.5">
            {shown
              ? shown.map((document) => (
                  <li key={document.id} className="flex min-w-0 items-center gap-2 text-sm text-foreground/80">
                    <FileTypeBadge label={extensionLabel(document)} />
                    <span className="truncate">{document.name}</span>
                  </li>
                ))
              : Array.from({ length: lines }, (_, index) => <li key={index} aria-hidden className="h-5" />)}
          </ul>
          {more > 0 && <p className="text-xs text-muted-foreground">and {more} more</p>}
        </div>
      )}
    </div>
  )
}
