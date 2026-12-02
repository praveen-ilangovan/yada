// One collection (its name and number of documents), read through the query cache. A rename or a membership change
// invalidates it (data/invalidation.ts). A collection that does not exist is reported as such, not as an error.
import { ApiError, getCollection, type Collection } from '@yada/core'
import { useQuery } from '@tanstack/react-query'

import { client } from '@/client'
import { queryKeys } from '@/data/queryKeys'

export interface CollectionState {
  /** The collection; null until read, or when it cannot be. */
  collection: Collection | null
  /** Whether the API says there is no such collection (404). */
  notFound: boolean
  /** Why it could not be read, otherwise. */
  loadError: string | null
}

export function useCollection(id: string): CollectionState {
  const query = useQuery({
    queryKey: queryKeys.collections.one(id),
    queryFn: () => getCollection(client, id),
  })
  const notFound = query.error instanceof ApiError && query.error.status === 404
  return {
    collection: query.data ?? null,
    notFound,
    loadError: query.error && !notFound ? (query.error instanceof Error ? query.error.message : String(query.error)) : null,
  }
}
