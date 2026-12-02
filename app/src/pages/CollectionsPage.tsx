// All Collections (`/collections`): every collection in the Library's grid, loaded as the list is scrolled, with the
// way back to the Library. It reads them (useCollections, the same list the Library's preview shows).
import { Link } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'

import { CollectionList } from '@/components/composite/CollectionList'
import { Button } from '@/components/ui/button'
import { useCollections } from '@/hooks/useCollections'

export function CollectionsPage() {
  const { collections, hasMore, loadingMore, loadMore, loadError } = useCollections()

  return (
    <main className="mx-auto flex w-full max-w-page flex-col gap-6 px-4 py-12">
      <div className="flex flex-col items-start gap-2">
        <Button asChild variant="link" className="h-auto px-0 has-[>svg]:px-0">
          <Link to="/">
            <ArrowLeft aria-hidden />
            Back to the Library
          </Link>
        </Button>
        <h1 className="text-2xl font-bold">Collections</h1>
      </div>
      <div>
        {loadError && <p role="alert">Cannot read the collections: {loadError}</p>}
        {collections === null ? (
          !loadError && <p>Loading…</p>
        ) : (
          <CollectionList collections={collections} hasMore={hasMore} loadingMore={loadingMore} onLoadMore={loadMore} />
        )}
      </div>
    </main>
  )
}
