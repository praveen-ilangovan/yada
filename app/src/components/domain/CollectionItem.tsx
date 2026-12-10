// One collection, as a quiet container that previews what it holds: its name and how many documents it holds
// ("Treaties (12)", as the Library's headings show their counts), then
// the first few of them (each with its file type), and how many more there are; an empty collection says so in one
// line. Its height follows its contents. It is given the collection, its preview (the documents, once read) and what
// opening it does; it fetches nothing and knows nothing of lists or routes.
import { documentCountLabel, extensionLabel, type Collection, type Document } from '@yada/core'

import { CollectionIcon } from '@/components/domain/CollectionIcon'
import { COLLECTION_OPENER } from '@/components/domain/collectionPanelTargets'
import { FileTypeBadge } from '@/components/ui/file-type-badge'
import { HeadingCount } from '@/components/ui/heading-count'
import { cn } from 'cn'

interface Props {
  collection: Collection
  /** Its first documents, once read (up to `previewSize` are shown); until then, their room is kept. */
  preview?: Document[]
  /** How many documents its preview shows at most. */
  previewSize?: number
  /** Called when the collection is opened (it is clicked); it is not clickable without it. */
  onOpen?: (collection: Collection) => void
  /** Whether it is the one open (e.g. in the collection panel): its surface is raised a step further. */
  selected?: boolean
}

export function CollectionItem({ collection, preview, previewSize = 4, onOpen, selected = false }: Props) {
  const count = collection.document_count
  const shown = preview?.slice(0, previewSize)
  // Until the preview is read, as many empty lines as it will show, so the container does not grow when it arrives.
  const lines = shown?.length ?? Math.min(count, previewSize)
  const more = count - lines

  return (
    // A quiet surface (the card colour) with no boundary; hover and keyboard focus raise it to the selected surface.
    // The one open stays raised, with a faint edge.
    <div
      className={cn(
        'relative flex flex-col gap-3 rounded-xl bg-card p-4 transition-colors',
        'hover:bg-muted has-focus-visible:bg-muted',
        selected && 'bg-muted ring-1 ring-primary/40 ring-inset hover:bg-muted',
      )}
    >
      {/* The collection's mark, its name and its count; a long name gives way (truncates), never the count. The count is beside the name,
          not in it, so the name alone names what opens it. */}
      <div className="flex min-w-0 items-baseline gap-2 type-entity-name">
        <CollectionIcon />
        <div className="flex min-w-0 items-baseline">
          {onOpen ? (
            // The name opens the collection, and its ::after covers the container, so all of it is clickable.
            <button
              type="button"
              title={collection.name}
              aria-current={selected || undefined}
              {...{ [COLLECTION_OPENER]: collection.id }}
              onClick={(event) => {
                event.currentTarget.focus() // (Safari does not focus a clicked button) so focus can come back to it
                onOpen(collection)
              }}
              className="min-w-0 truncate text-left outline-none after:absolute after:inset-0 after:rounded-xl focus-visible:after:ring-2 focus-visible:after:ring-ring/60"
            >
              {collection.name}
            </button>
          ) : (
            <span title={collection.name} className="min-w-0 truncate">
              {collection.name}
            </span>
          )}
          <span className="shrink-0 whitespace-pre type-numeric">
            <HeadingCount count={count} description={documentCountLabel(count)} />
          </span>
        </div>
      </div>
      {count === 0 ? (
        <p className="type-meta text-muted-foreground">No documents yet</p>
      ) : (
        <div className="flex flex-col gap-2">
          <ul className="flex flex-col gap-1.5">
            {shown
              ? shown.map((document) => (
                  <li key={document.id} className="flex min-w-0 items-center gap-2 type-ui text-foreground/80">
                    <FileTypeBadge label={extensionLabel(document)} />
                    <span className="truncate type-technical">{document.name}</span>
                  </li>
                ))
              : Array.from({ length: lines }, (_, index) => <li key={index} aria-hidden className="h-5" />)}
          </ul>
          {more > 0 && <p className="type-meta text-muted-foreground">and {more} more</p>}
        </div>
      )}
    </div>
  )
}
