// The first documents of each of some collections, for previewing them (CollectionItem): one small read per
// collection, through the query cache. Its key is under the collection's documents, so the same invalidation policies
// keep it current (a membership change, a deletion).
import { listCollectionDocuments, type Collection, type Document } from '@yada/core'
import { useQueries } from '@tanstack/react-query'

import { client } from '@/client'
import { queryKeys } from '@/data/queryKeys'

/** How many collections the Library's preview of them holds at most (two for each of six columns: CollectionList). */
export const PREVIEW_SIZE = 12

/** How many of a collection's documents its preview shows. */
export const PREVIEW_DOCUMENTS = 4

/** Each collection's first documents by its ID, once read (absent until then). */
export function useCollectionPreviews(collections: readonly Collection[]): Map<string, Document[]> {
  const results = useQueries({
    queries: collections.map((collection) => ({
      queryKey: queryKeys.collections.preview(collection.id),
      queryFn: () => listCollectionDocuments(client, collection.id, { offset: 0, limit: PREVIEW_DOCUMENTS }),
      // An empty collection has nothing to preview: no read.
      enabled: collection.document_count > 0,
    })),
  })
  const previews = new Map<string, Document[]>()
  collections.forEach((collection, index) => {
    const page = results[index]?.data
    if (page) previews.set(collection.id, page.items)
  })
  return previews
}
