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

// DocumentItems as one compact, borderless list, a row each, loading more as its end is reached (infinite scrolling).
// The same list wherever documents are listed (the Library, a collection), at every width: each row arranges itself
// (DocumentItem).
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
    <div>
      {error && (
        <p role="alert" className="my-2 type-ui">
          {error}
        </p>
      )}
      {/* Rows reach 12px past the content's edge on either side, so their names line up with the headings above while
          their hover surface has room around them. */}
      <ul className="-mx-3 flex flex-col">
        {documents.map((document) => (
          <li key={document.id} className="min-w-0">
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
        <p role="status" className="mt-3 type-ui text-muted-foreground">
          Loading more…
        </p>
      )}
    </div>
  )
}
