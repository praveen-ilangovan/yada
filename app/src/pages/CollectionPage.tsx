// A collection (`/collections/$collectionId`): its name, which Rename turns into the name's field in place; then its
// documents, with their count, in the Library's grid, loaded as they are scrolled, with a search by name (`?q=`) as in
// the Library. Each document opens in the shared preview and can be taken out of this collection (the document itself
// is kept, and so are its other collections). It reads the collection and its documents (useCollection,
// useCollectionDocuments) and connects them to the shared mutations, whose invalidation policies update every view: a
// rename shows wherever the collection is listed.
import { useParams } from '@tanstack/react-router'
import { Check, Pencil, Search } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { DocumentList } from '@/components/composite/DocumentList'
import { LibrarySection } from '@/components/composite/LibrarySection'
import { CollectionNameForm } from '@/components/domain/CollectionNameForm'
import { Button } from '@/components/ui/button'
import { Page, PageLoading } from '@/components/ui/page'
import { SearchField } from '@/components/ui/search-field'
import { useCollection } from '@/hooks/useCollection'
import { useCollectionDocuments } from '@/hooks/useCollectionDocuments'
import { useRemoveFromCollection, useRenameCollection } from '@/hooks/useCollectionMutations'
import { usePreview } from '@/hooks/usePreview'
import { useUrlSearch } from '@/hooks/useUrlSearch'
import { BackLink } from '@/pages/BackLink'
import { cn } from 'cn'

export function CollectionPage() {
  const { collectionId } = useParams({ from: '/collections/$collectionId' })
  const { q, searching, name, field: searchText } = useUrlSearch()
  const { collection, notFound, loadError } = useCollection(collectionId)
  const members = useCollectionDocuments(collectionId, { name })
  const rename = useRenameCollection()
  const remove = useRemoveFromCollection()
  const preview = usePreview()
  const updating = searchText.pending || members.outdated

  if (notFound) {
    return (
      <Page className="gap-6">
        <div className="flex flex-col items-start gap-2">
          <BackLink to="/collections">All collections</BackLink>
          <h1 className="text-2xl font-bold">Collection not found</h1>
        </div>
        <p>It may have been deleted.</p>
      </Page>
    )
  }
  if (collection === null) {
    return loadError ? (
      <Page className="items-start gap-6">
        <BackLink to="/collections">All collections</BackLink>
        <p role="alert">Cannot read the collection: {loadError}</p>
      </Page>
    ) : (
      <PageLoading />
    )
  }

  return (
    // As the Library's sections, the collection and its documents are 48px apart.
    <Page className="gap-12">
      {/* The way back above the collection's name, as in All Collections. */}
      <div className="flex flex-col gap-2">
        <div className="flex flex-col items-start">
          <BackLink to="/collections" preferHistory>
            All collections
          </BackLink>
        </div>
        <CollectionHeading
          name={collection.name}
          onRename={(name) => rename.mutateAsync({ id: collectionId, name })}
        />
      </div>

      <LibrarySection
        title="Documents"
        count={members.total}
        actions={[
          {
            // Open when the view opens with a search; closing it clears the search.
            label: 'Search',
            icon: Search,
            iconOnlyWhenNarrow: true,
            defaultOpen: searching,
            onClose: searchText.clear,
            panel: () => (
              <SearchField
                label="Search the collection's documents"
                placeholder="Search documents by name…"
                value={searchText.text}
                onChange={searchText.change}
                busy={updating}
              />
            ),
          },
        ]}
      >
        <div
          aria-busy={updating}
          className={cn('flex flex-col gap-8 transition-opacity motion-reduce:transition-none', updating && 'opacity-50')}
        >
          {members.loadError && <p role="alert">Cannot read the collection's documents: {members.loadError}</p>}
          {members.items &&
            (members.items.length === 0 ? (
              <p>{searching ? `No documents match “${q}”.` : 'No documents in this collection yet.'}</p>
            ) : (
              <DocumentList
                documents={members.items}
                onOpen={preview.open}
                onRemoveFromCollection={(documentId) => remove.mutateAsync({ collectionId, documentId })}
                hasMore={members.hasMore}
                loadingMore={members.loadingMore}
                onLoadMore={members.loadMore}
              />
            ))}
        </div>
      </LibrarySection>
    </Page>
  )
}

/**
 * The collection's name as the view's heading, with Rename beside it; Rename puts the name's field in its place
 * (pre-filled and selected), never both at once. Enter renames, Escape gives up; either way the heading returns, with
 * focus on Rename. A refused rename keeps the field, with the reason. The row is as tall as the field either way (its
 * 48px and its border), so what is below does not move.
 */
function CollectionHeading({ name, onRename }: { name: string; onRename: (name: string) => Promise<unknown> }) {
  const [renaming, setRenaming] = useState(false)
  const [returned, setReturned] = useState(false) // set when renaming ends, so focus goes back to Rename
  const renameButton = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (returned && !renaming) renameButton.current?.focus()
  }, [returned, renaming])

  const finish = () => {
    setRenaming(false)
    setReturned(true)
  }

  if (renaming) {
    return (
      <div className="flex min-h-12.5 items-center">
        {/* The view keeps its title for assistive technology while the name is being edited. */}
        <h1 className="sr-only">{name}</h1>
        <CollectionNameForm
          initialName={name}
          submitLabel="Rename"
          submitIcon={Check}
          busyLabel="Renaming…"
          selectOnOpen
          onSubmit={onRename}
          onDone={finish}
          onCancel={finish}
        />
      </div>
    )
  }
  return (
    <div className="flex min-h-12.5 items-center justify-between gap-4">
      <h1 className="min-w-0 text-2xl font-bold wrap-anywhere">{name}</h1>
      <Button
        ref={renameButton}
        type="button"
        variant="ghost"
        size="sm"
        onClick={() => {
          setReturned(false)
          setRenaming(true)
        }}
      >
        <Pencil aria-hidden />
        Rename
      </Button>
    </div>
  )
}
