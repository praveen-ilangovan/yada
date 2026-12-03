// New session (`/sessions/new`): the collections a session can investigate (those with documents), in the Library's
// grid, loaded as the list is scrolled. Choosing one creates the session and opens it (Q3: an empty session is a
// session). With none to choose, it says why and leads to the Library. It reads them (useEligibleCollections) and
// creates the session (useCreateSession), whose invalidation policy adds it to Recents.
import { errorMessage } from '@yada/core'
import { Link, useNavigate } from '@tanstack/react-router'

import { CollectionList } from '@/components/composite/CollectionList'
import { Page } from '@/components/ui/page'
import { useEligibleCollections } from '@/hooks/useEligibleCollections'
import { useCreateSession } from '@/hooks/useSessionMutations'
import { cn } from 'cn'

export function NewSessionPage() {
  const navigate = useNavigate()
  const { items: collections, hasMore, loadingMore, loadMore, loadError } = useEligibleCollections()
  const create = useCreateSession()

  return (
    <Page className="gap-6">
      <div className="flex flex-col gap-2">
        <h1 className="text-2xl font-bold">New session</h1>
        <p className="text-muted-foreground">Choose the collection to investigate.</p>
      </div>
      {loadError && <p role="alert">Cannot read the collections: {loadError}</p>}
      {create.error && <p role="alert">Cannot create the session: {errorMessage(create.error)}</p>}
      {collections === null ? (
        !loadError && <p>Loading…</p>
      ) : collections.length === 0 ? (
        <p>
          No collection has documents yet. Add documents to a collection in the{' '}
          <Link to="/" className="underline underline-offset-4">
            Library
          </Link>{' '}
          first.
        </p>
      ) : (
        <div
          aria-busy={create.isPending}
          className={cn('transition-opacity motion-reduce:transition-none', create.isPending && 'opacity-50')}
        >
          <CollectionList
            collections={collections}
            onOpen={(collection) => {
              if (create.isPending) return
              create.mutate(collection.id, {
                onSuccess: (session) =>
                  void navigate({ to: '/sessions/$sessionId', params: { sessionId: session.id } }),
              })
            }}
            hasMore={hasMore}
            loadingMore={loadingMore}
            onLoadMore={loadMore}
          />
        </div>
      )}
    </Page>
  )
}
