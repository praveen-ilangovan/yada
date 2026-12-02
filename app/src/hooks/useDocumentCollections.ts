// The collections a document is in (its memberships), read through the query cache. Every page is read before
// anything is shown, so a collection without a tick is one the document is truly not in. Membership changes
// invalidate it (data/invalidation.ts), and it is read again whole.
import { DEFAULT_PAGE_SIZE, listDocumentCollections, type Collection } from '@yada/core'
import { useQuery } from '@tanstack/react-query'

import { client } from '@/client'
import { queryKeys } from '@/data/queryKeys'

export interface DocumentCollectionsState {
  /** The collections the document is in, in the collections' order; null until every page has been read. */
  memberships: Collection[] | null
  /** Their IDs. */
  memberIds: ReadonlySet<string> | null
  /** Why they could not be read. */
  loadError: string | null
}

export function useDocumentCollections(documentId: string, limit: number = DEFAULT_PAGE_SIZE): DocumentCollectionsState {
  const query = useQuery({
    queryKey: queryKeys.documents.collectionsOf(documentId),
    queryFn: async () => {
      const collections: Collection[] = []
      for (let offset = 0; ; offset += limit) {
        const page = await listDocumentCollections(client, documentId, { offset, limit })
        collections.push(...page.items)
        if (page.items.length === 0 || offset + limit >= page.total) return collections
      }
    },
  })

  return {
    memberships: query.data ?? null,
    memberIds: query.data ? new Set(query.data.map((collection) => collection.id)) : null,
    loadError: query.error ? (query.error instanceof Error ? query.error.message : String(query.error)) : null,
  }
}
