import { errorMessage, type Document } from '@yada/core'
import { useState, type ReactNode } from 'react'

import { DocumentItem } from '@/components/domain/DocumentItem'
import { useLoadMore } from '@/hooks/useLoadMore'

interface Props {
  documents: Document[]
  onRetry?: (id: string) => Promise<unknown>
  onDelete?: (id: string) => Promise<unknown>
  /** Where the documents are a collection's: taking one out of it (DocumentItem). */
  onRemoveFromCollection?: (id: string) => Promise<unknown>
  /** Called when a document is opened; documents are not clickable without it. */
  onOpen?: (document: Document) => void
  /** What a ready document's Manage collections action opens (DocumentItem). */
  manageCollections?: (document: Document) => ReactNode
  /** Whether more documents are there to load: the next page is loaded (`onLoadMore`) as the list's end is reached. */
  hasMore?: boolean
  loadingMore?: boolean
  onLoadMore?: () => void
}

// DocumentItems in a responsive grid, loading more as its end is reached (infinite scrolling). The cards keep one width,
// and the grid has as many columns (up to four) as its own width fits (container queries, not the window's): the
// card grid tokens in index.css.
export function DocumentList({
  documents,
  onRetry,
  onDelete,
  onOpen,
  manageCollections,
  onRemoveFromCollection,
  hasMore = false,
  loadingMore = false,
  onLoadMore = () => {},
}: Props) {
  const [error, setError] = useState<string | null>(null)
  const sentinel = useLoadMore(hasMore && !loadingMore, documents.length, onLoadMore)

  const act = async (action: () => Promise<unknown>) => {
    setError(null)
    try {
      await action()
    } catch (failure) {
      setError(errorMessage(failure))
    }
  }

  return (
    <div className="@container">
      {error && (
        <p role="alert" className="my-2">
          {error}
        </p>
      )}
      <ul className="grid gap-3 @cards-2:grid-cols-cards-2 @cards-3:grid-cols-cards-3 @cards-4:grid-cols-cards-4">
        {documents.map((document) => (
          // A grid item: its DocumentItem fills the cell, so cards in a row are as tall as the tallest; min-w-0 lets
          // the cell narrow, so long names wrap instead of overflowing.
          <li key={document.id} className="grid min-w-0">
            <DocumentItem
              document={document}
              onOpen={onOpen}
              manageCollections={manageCollections}
              onRetry={onRetry && ((item) => void act(() => onRetry(item.id)))}
              onDelete={
                onDelete &&
                ((item) => {
                  if (window.confirm(`Delete ${item.name}?`)) void act(() => onDelete(item.id))
                })
              }
              onRemoveFromCollection={
                onRemoveFromCollection && ((item) => void act(() => onRemoveFromCollection(item.id)))
              }
            />
          </li>
        ))}
      </ul>
      {hasMore && <div ref={sentinel} aria-hidden className="h-px" />}
      {loadingMore && (
        <p role="status" className="mt-3 text-sm text-muted-foreground">
          Loading more…
        </p>
      )}
    </div>
  )
}
