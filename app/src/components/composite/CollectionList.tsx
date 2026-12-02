import type { Collection } from '@yada/core'
import type { ReactNode } from 'react'

import { CollectionItem } from '@/components/domain/CollectionItem'
import { useLoadMore } from '@/hooks/useLoadMore'
import { cn } from 'cn'

interface Props {
  collections: Collection[]
  /** Called when a collection is opened (CollectionItem). */
  onOpen?: (collection: Collection) => void
  /**
   * Show only the first two rows: four collections where the grid has two columns, two where it has one (CSS hides
   * the third and fourth there, so nothing is read again as the width changes).
   */
  preview?: boolean
  /** With `preview`: what leads to every collection (e.g. a "View all" link), shown only when some are left out. */
  viewAll?: ReactNode
  /** Whether more collections are there to load: the next page is loaded (`onLoadMore`) as the list's end is reached. */
  hasMore?: boolean
  loadingMore?: boolean
  onLoadMore?: () => void
}

/** How many collections two rows hold at most (two columns). */
const PREVIEW_SIZE = 4

// CollectionItems in the same responsive grid as DocumentList, loading more as its end is reached. The columns
// follow the list's own width (a container query), not the window's: two when it is at least 36rem wide.
export function CollectionList({
  collections,
  onOpen,
  preview = false,
  viewAll,
  hasMore = false,
  loadingMore = false,
  onLoadMore = () => {},
}: Props) {
  const sentinel = useLoadMore(hasMore && !loadingMore, collections.length, onLoadMore)

  if (collections.length === 0) return <p>No collections yet.</p>

  const shown = preview ? collections.slice(0, PREVIEW_SIZE) : collections
  return (
    <div className="@container">
      <ul className="grid gap-3 @xl:grid-cols-2">
        {shown.map((collection, index) => (
          // A one-column preview holds two rows of one: the third and fourth are hidden until there are two columns.
          <li key={collection.id} className={cn('grid min-w-0', preview && index >= 2 && '@max-xl:hidden')}>
            <CollectionItem collection={collection} onOpen={onOpen} />
          </li>
        ))}
      </ul>
      {preview && collections.length > 2 && (
        // More than four are left out at any width; a third or fourth only where the grid has one column.
        <div className={cn('mt-4 flex justify-end', collections.length <= PREVIEW_SIZE && '@xl:hidden')}>{viewAll}</div>
      )}
      {hasMore && <div ref={sentinel} aria-hidden className="h-px" />}
      {loadingMore && (
        <p role="status" className="mt-3 text-sm text-muted-foreground">
          Loading more…
        </p>
      )}
    </div>
  )
}
