// Choosing which collections a document is in: a search, then the collections it is in (ticked), then the others
// (loading more as their end is reached), each once; choosing a collection adds the document to it or takes it out.
// It is given the collections, the memberships and what is under way; it fetches nothing and changes nothing itself.
import { documentCountLabel, type Collection } from '@yada/core'
import { Check, LoaderCircle } from 'lucide-react'
import { Fragment } from 'react'

import { CollectionIcon } from '@/components/domain/CollectionIcon'
import { HeadingCount } from '@/components/ui/heading-count'
import { SearchField } from '@/components/ui/search-field'
import { useLoadMore } from '@/hooks/useLoadMore'
import { cn } from 'cn'

interface Props {
  /** The collections to choose from (those matching the search, a page at a time); null until the first page is read. */
  collections: Collection[] | null
  /**
   * The collections the document is in that match the search, wherever they are in `collections`: shown first, in
   * this order. Null until they are all known (no ticks, no choosing until then).
   */
  members: Collection[] | null
  /** The IDs of every collection the document is in, whatever the search. */
  memberIds: ReadonlySet<string> | null
  /** The collections whose membership is being changed. */
  changing: ReadonlySet<string>
  onToggle: (collection: Collection) => void
  search: string
  onSearchChange: (search: string) => void
  /** Whether what is shown is not yet the search's result. */
  searching: boolean
  hasMore: boolean
  loadingMore: boolean
  onLoadMore: () => void
  /** Why something could not be read or changed. */
  error: string | null
}

export function CollectionPicker({
  collections,
  members,
  memberIds,
  changing,
  onToggle,
  search,
  onSearchChange,
  searching,
  hasMore,
  loadingMore,
  onLoadMore,
  error,
}: Props) {
  const sentinel = useLoadMore(hasMore && !loadingMore, collections?.length ?? 0, onLoadMore)
  const loading = collections === null || members === null || memberIds === null
  // The document's collections first, then the others in their order: one list, so a collection that moves between
  // the two (once its membership has changed) keeps its focus.
  const others = loading ? [] : collections.filter((collection) => !memberIds.has(collection.id))
  const shown = loading ? [] : [...members, ...others]
  // Between the two, when both have something to show: the Library's rule (a plain <hr />), and nothing more.
  const separatedAfter = !loading && members.length > 0 && others.length > 0 ? members.length - 1 : -1

  return (
    <div className="flex flex-col gap-3">
      <SearchField
        label="Search collections"
        placeholder="Search collections…"
        value={search}
        onChange={onSearchChange}
        busy={searching}
      />
      {error && (
        <p role="alert" className="type-ui">
          {error}
        </p>
      )}
      {loading ? (
        !error && (
          <p role="status" className="px-1 type-ui text-muted-foreground">
            Loading collections…
          </p>
        )
      ) : shown.length === 0 ? (
        <p className="px-1 type-ui text-muted-foreground">
          {search.trim() === '' ? 'No collections yet.' : `No collections match “${search}”.`}
        </p>
      ) : (
        // The list scrolls within the popover; what is shown during a new search is dimmed, not passed off as matches.
        <ul
          aria-busy={searching}
          className={cn(
            'max-h-72 overflow-y-auto transition-opacity motion-reduce:transition-none',
            searching && 'opacity-50',
          )}
        >
          {shown.map((collection, index) => {
            const member = memberIds.has(collection.id)
            const busy = changing.has(collection.id)
            return (
              <Fragment key={collection.id}>
                <li>
                  <button
                    type="button"
                    aria-pressed={member}
                    // Not `disabled` while its change is under way: a browser takes focus off a disabled button, and
                    // focus must stay on it as it moves (to the top once added, back among the others once taken out).
                    aria-disabled={busy}
                    onClick={() => {
                      if (!busy) onToggle(collection)
                    }}
                    className="flex w-full items-center gap-3 rounded-md px-2 py-2 text-left outline-none hover:bg-muted focus-visible:bg-muted aria-disabled:opacity-60"
                  >
                    <span className="flex min-w-0 flex-1 items-baseline gap-2 type-entity-name-sm">
                      <CollectionIcon />
                      <span className="min-w-0 wrap-anywhere">
                        {collection.name}
                        <HeadingCount
                          count={collection.document_count}
                          description={documentCountLabel(collection.document_count)}
                        />
                      </span>
                    </span>
                    {busy ? (
                      <LoaderCircle aria-hidden className="size-4 shrink-0 animate-spin motion-reduce:animate-none" />
                    ) : (
                      <Check aria-hidden className={cn('size-4 shrink-0', !member && 'invisible')} />
                    )}
                  </button>
                </li>
                {index === separatedAfter && (
                  <li role="none" className="py-1">
                    <hr />
                  </li>
                )}
              </Fragment>
            )
          })}
          {hasMore && <li ref={sentinel} aria-hidden className="h-px" />}
          {loadingMore && (
            <li role="status" className="px-2 py-2 type-ui text-muted-foreground">
              Loading more…
            </li>
          )}
        </ul>
      )}
    </div>
  )
}
