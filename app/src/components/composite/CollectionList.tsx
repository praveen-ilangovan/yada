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
   * Show only the first two rows, whatever the columns: two collections in one column, four in two, six in three,
   * eight in four (CSS hides the rest, so nothing is read again as the width changes).
   */
  preview?: boolean
  /** With `preview`: what leads to every collection (e.g. a "View all" link), shown only when some are left out. */
  viewAll?: ReactNode
  /** Whether more collections are there to load: the next page is loaded (`onLoadMore`) as the list's end is reached. */
  hasMore?: boolean
  loadingMore?: boolean
  onLoadMore?: () => void
}

/** How many collections two rows hold at most (four columns). */
const PREVIEW_SIZE = 8

/** For each collection of a preview: hidden where two rows have no room for it (fewer columns than it needs). */
const HIDDEN_BEYOND_TWO_ROWS = [
  '',
  '',
  '@max-cards-2:hidden',
  '@max-cards-2:hidden',
  '@max-cards-3:hidden',
  '@max-cards-3:hidden',
  '@max-cards-4:hidden',
  '@max-cards-4:hidden',
]

/** For View all: hidden where two rows already show all of `count` collections (enough columns). */
function hiddenWhenAllShown(count: number): string {
  if (count > 6) return '@cards-4:hidden'
  if (count > 4) return '@cards-3:hidden'
  return '@cards-2:hidden'
}

// CollectionItems in the same responsive grid as DocumentList (cards of one width, as many columns as fit), loading
// more as its end is reached.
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
      <ul className="grid gap-3 @cards-2:grid-cols-cards-2 @cards-3:grid-cols-cards-3 @cards-4:grid-cols-cards-4">
        {shown.map((collection, index) => (
          // A preview holds two rows of however many columns there are: the rest are hidden until there are more.
          <li key={collection.id} className={cn('grid min-w-0', preview && HIDDEN_BEYOND_TWO_ROWS[index])}>
            <CollectionItem collection={collection} onOpen={onOpen} />
          </li>
        ))}
      </ul>
      {preview && collections.length > 2 && (
        // More than eight are left out at any width; fewer only where there are too few columns to show them all.
        <div
          className={cn(
            'mt-4 flex justify-end',
            collections.length <= PREVIEW_SIZE && hiddenWhenAllShown(collections.length),
          )}
        >
          {viewAll}
        </div>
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
