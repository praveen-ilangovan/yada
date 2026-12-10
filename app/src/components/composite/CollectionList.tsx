import type { Collection, Document } from '@yada/core'
import type { ReactNode } from 'react'

import { CollectionItem } from '@/components/domain/CollectionItem'
import { PREVIEW_SIZE } from '@/hooks/useCollectionPreviews'
import { useLoadMore } from '@/hooks/useLoadMore'
import { useMasonry } from '@/hooks/useMasonry'
import { cn } from 'cn'

interface Props {
  collections: Collection[]
  /** Each collection's first documents by its ID, once read (CollectionItem's preview). */
  previews?: ReadonlyMap<string, Document[]>
  /** Called when a collection is opened (CollectionItem). */
  onOpen?: (collection: Collection) => void
  /** The ID of the collection open (e.g. in its panel), marked as such. */
  selectedId?: string | null
  /**
   * Show only two collections for each column: two in one column, four in two, and so on up to twelve in six (CSS
   * hides the rest, so nothing is read again as the width changes).
   */
  preview?: boolean
  /** With `preview`: what leads to every collection (e.g. a "View all" link), shown only when some are left out. */
  viewAll?: ReactNode
  /** Whether more collections are there to load: the next page is loaded (`onLoadMore`) as the list's end is reached. */
  hasMore?: boolean
  loadingMore?: boolean
  onLoadMore?: () => void
}

/** For each collection of a preview: hidden where there are too few columns for it (two for each). */
const HIDDEN_BEYOND_TWO_EACH = [
  '',
  '',
  '@max-wall-2:hidden',
  '@max-wall-2:hidden',
  '@max-wall-3:hidden',
  '@max-wall-3:hidden',
  '@max-wall-4:hidden',
  '@max-wall-4:hidden',
  '@max-wall-5:hidden',
  '@max-wall-5:hidden',
  '@max-wall-6:hidden',
  '@max-wall-6:hidden',
]

/** For View all: hidden where the preview already shows all of `count` collections (enough columns). */
function hiddenWhenAllShown(count: number): string {
  if (count > 10) return '@wall-6:hidden'
  if (count > 8) return '@wall-5:hidden'
  if (count > 6) return '@wall-4:hidden'
  if (count > 4) return '@wall-3:hidden'
  return '@wall-2:hidden'
}

/** The space between collections, across and down (px): the grid's column gap, and each one's room below it. */
const GAP = 12

// CollectionItems as a masonry wall across the whole width: as many columns as fit at least 18rem each (up to six; the
// wall tokens, container queries), sharing the width evenly, each collection as tall as its contents and packed into
// its column with the same space all round; one column when narrow. A CSS grid places them, in order, row by row
// (useMasonry gives each its height in rows), so reading and keyboard order are the list's; widths and heights are
// measured again whenever they change (the window, the sidebar opening or closing, a preview arriving).
export function CollectionList({
  collections,
  previews,
  onOpen,
  selectedId = null,
  preview = false,
  viewAll,
  hasMore = false,
  loadingMore = false,
  onLoadMore = () => {},
}: Props) {
  const sentinel = useLoadMore(hasMore && !loadingMore, collections.length, onLoadMore)
  const grid = useMasonry<HTMLUListElement>(GAP, collections.length)

  if (collections.length === 0) return <p className="type-ui">No collections yet.</p>

  const shown = preview ? collections.slice(0, PREVIEW_SIZE) : collections
  return (
    <div className="@container">
      <ul
        ref={grid}
        className="grid auto-rows-[1px] grid-cols-1 items-start gap-x-3 @wall-2:grid-cols-2 @wall-3:grid-cols-3 @wall-4:grid-cols-4 @wall-5:grid-cols-5 @wall-6:grid-cols-6"
      >
        {shown.map((collection, index) => (
          // A preview holds two collections for each column there is: the rest are hidden until there are more.
          <li key={collection.id} className={cn('min-w-0', preview && HIDDEN_BEYOND_TWO_EACH[index])}>
            <CollectionItem
              collection={collection}
              preview={previews?.get(collection.id)}
              onOpen={onOpen}
              selected={collection.id === selectedId}
            />
          </li>
        ))}
      </ul>
      {preview && collections.length > 2 && (
        // More than twelve are left out at any width; fewer only where there are too few columns to show them all.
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
        <p role="status" className="mt-3 type-ui text-muted-foreground">
          Loading more…
        </p>
      )}
    </div>
  )
}
