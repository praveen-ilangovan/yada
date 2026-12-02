// All Collections (`/collections`): every collection in the Library's grid, loaded as the list is scrolled, with a
// search by name (`?q=`) and the way back to the Library. It reads them (useCollections: the same list the Library's
// preview shows, or the matching ones while searching).
import { Link, useNavigate, useSearch } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'

import { CollectionList } from '@/components/composite/CollectionList'
import { Button } from '@/components/ui/button'
import { HeadingCount } from '@/components/ui/heading-count'
import { SearchField } from '@/components/ui/search-field'
import { useCollections } from '@/hooks/useCollections'
import { useDebouncedSearch } from '@/hooks/useDebouncedSearch'
import { cn } from 'cn'

export function CollectionsPage() {
  const { q = '' } = useSearch({ from: '/collections' })
  const navigate = useNavigate({ from: '/collections' })
  const searching = q.trim() !== ''
  const { collections, total, hasMore, loadingMore, loadMore, loadError, outdated } = useCollections({
    name: searching ? q : undefined,
  })
  // The search is applied once typing pauses (at once when cleared); the URL is replaced, not added to, so Back
  // leaves the view. Until a new search is applied and read, the collections shown are dimmed.
  const searchText = useDebouncedSearch(q, (text) => {
    void navigate({ search: text === '' ? {} : { q: text }, replace: true })
  })
  const updating = searchText.pending || outdated

  return (
    <main className="mx-auto flex w-full max-w-page flex-col gap-6 px-4 py-12">
      <div className="flex flex-col items-start gap-2">
        <Button asChild variant="link" className="h-auto px-0 has-[>svg]:px-0">
          <Link to="/">
            <ArrowLeft aria-hidden />
            Back to the Library
          </Link>
        </Button>
        <h1 className="text-2xl font-bold">
          Collections
          {collections !== null && <HeadingCount count={total} />}
        </h1>
      </div>
      <SearchField
        label="Search collections"
        placeholder="Search collections by name…"
        value={searchText.text}
        onChange={searchText.change}
        busy={updating}
      />
      <div
        aria-busy={updating}
        className={cn('transition-opacity motion-reduce:transition-none', updating && 'opacity-50')}
      >
        {loadError && <p role="alert">Cannot read the collections: {loadError}</p>}
        {collections === null
          ? !loadError && <p>Loading…</p>
          : collections.length === 0 && searching
            ? <p>No collections match “{q}”.</p>
            : (
            <CollectionList
              collections={collections}
              onOpen={(collection) =>
                void navigate({ to: '/collections/$collectionId', params: { collectionId: collection.id } })
              }
              hasMore={hasMore}
              loadingMore={loadingMore}
              onLoadMore={loadMore}
            />
          )}
      </div>
    </main>
  )
}
