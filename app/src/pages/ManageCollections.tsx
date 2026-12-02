// Managing a document's collections, inside its popover: the collections it is in first (all of them, read whole,
// searched here as the API searches the rest), then the others (searchable, loaded as they are scrolled), connected
// to the membership mutations. A change goes through the
// shared mutation and its invalidation policy, which reads again the document's memberships and every list of
// collections (their counts), wherever they are shown. Rendered only while the popover is open.
import { nameMatches, type Collection, type Document } from '@yada/core'
import { useState } from 'react'

import { CollectionPicker } from '@/components/domain/CollectionPicker'
import { useAddToCollection, useRemoveFromCollection } from '@/hooks/useCollectionMutations'
import { useCollections } from '@/hooks/useCollections'
import { useDebouncedSearch } from '@/hooks/useDebouncedSearch'
import { useDocumentCollections } from '@/hooks/useDocumentCollections'

export function ManageCollections({ document }: { document: Document }) {
  // The search is the popover's own (not the URL's), applied once typing pauses, as in the views.
  const [applied, setApplied] = useState('')
  const searchText = useDebouncedSearch(applied, setApplied)
  const catalogue = useCollections({ name: applied.trim() === '' ? undefined : applied })
  const { memberships, memberIds, loadError: membershipError } = useDocumentCollections(document.id)
  // The document's collections, all of them already read, are searched here as the API searches the others.
  const members = memberships && memberships.filter((collection) => nameMatches(collection.name, applied))
  const add = useAddToCollection()
  const remove = useRemoveFromCollection()
  const [changing, setChanging] = useState<ReadonlySet<string>>(new Set())
  const [failure, setFailure] = useState<string | null>(null)

  const toggle = async (collection: Collection) => {
    if (memberIds === null) return
    const member = memberIds.has(collection.id)
    const membership = { collectionId: collection.id, documentId: document.id }
    setFailure(null)
    setChanging((current) => new Set(current).add(collection.id))
    try {
      // Resolves once the memberships and counts have been read again, so the tick is the API's, not a guess.
      await (member ? remove.mutateAsync(membership) : add.mutateAsync(membership))
    } catch (error) {
      const reason = error instanceof Error ? error.message : String(error)
      setFailure(`Could not ${member ? 'remove it from' : 'add it to'} “${collection.name}”: ${reason}`)
    } finally {
      setChanging((current) => {
        const next = new Set(current)
        next.delete(collection.id)
        return next
      })
    }
  }

  const loadError = membershipError ?? catalogue.loadError
  return (
    <CollectionPicker
      collections={catalogue.collections}
      members={members}
      memberIds={memberIds}
      changing={changing}
      onToggle={(collection) => void toggle(collection)}
      search={searchText.text}
      onSearchChange={searchText.change}
      searching={searchText.pending || catalogue.outdated}
      hasMore={catalogue.hasMore}
      loadingMore={catalogue.loadingMore}
      onLoadMore={catalogue.loadMore}
      error={failure ?? (loadError && `Cannot read the collections: ${loadError}`)}
    />
  )
}
