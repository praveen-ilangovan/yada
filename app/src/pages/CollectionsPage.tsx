// All Collections (`/collections`): every collection in the Library's layout, each previewing its first documents, loaded as the list is scrolled, with a
// search by name (`?q=`) and the way back to the Library. It reads them (useCollections: the same list the Library's
// preview shows, or the matching ones while searching; useCollectionPreviews).
import { useNavigate } from '@tanstack/react-router'

import { CollectionList } from '@/components/composite/CollectionList'
import { HeadingCount } from '@/components/ui/heading-count'
import { Page } from '@/components/ui/page'
import { SearchField } from '@/components/ui/search-field'
import { useCollectionPreviews } from '@/hooks/useCollectionPreviews'
import { useCollections } from '@/hooks/useCollections'
import { useUrlSearch } from '@/hooks/useUrlSearch'
import { BackLink } from '@/pages/BackLink'
import { cn } from 'cn'

export function CollectionsPage() {
  const navigate = useNavigate()
  const { q, searching, name, field: searchText } = useUrlSearch()
  const { items: collections, total, hasMore, loadingMore, loadMore, loadError, outdated } = useCollections({ name })
  const previews = useCollectionPreviews(collections ?? [])
  // Until a new search is applied and read, the collections shown are dimmed.
  const updating = searchText.pending || outdated

  return (
    <Page className="gap-6">
      <div className="flex flex-col items-start gap-2">
        <BackLink to="/">Back to the Library</BackLink>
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
              previews={previews}
              onOpen={(collection) =>
                void navigate({ to: '/collections/$collectionId', params: { collectionId: collection.id } })
              }
              hasMore={hasMore}
              loadingMore={loadingMore}
              onLoadMore={loadMore}
            />
          )}
      </div>
    </Page>
  )
}
