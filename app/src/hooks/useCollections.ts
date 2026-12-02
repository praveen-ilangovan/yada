// The collections, as an infinite list read through the query cache. Never polled: they change only through the
// app's own actions, whose invalidation policies (data/invalidation.ts) read them again. Creating and changing
// collections is in useCollectionMutations.
import { DEFAULT_PAGE_SIZE, listCollections, type Collection } from '@yada/core'
import { useInfiniteQuery } from '@tanstack/react-query'

import { client } from '@/client'
import { itemsOf, nextOffset } from '@/data/pages'
import { queryKeys } from '@/data/queryKeys'

export interface CollectionsState {
  /** The loaded collections, newest first; null until the first page has loaded. */
  collections: Collection[] | null
  /** How many collections there are in all. */
  total: number
  /** Whether more collections are there to load, and loading the next page of them. */
  hasMore: boolean
  loadMore: () => void
  /** Why the collections could not be read (the API may not be running). */
  loadError: string | null
}

export function useCollections(limit: number = DEFAULT_PAGE_SIZE): CollectionsState {
  const query = useInfiniteQuery({
    queryKey: queryKeys.collections.list(),
    queryFn: ({ pageParam }) => listCollections(client, { offset: pageParam, limit }),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
  })

  const pages = query.data?.pages
  return {
    collections: pages ? itemsOf(pages) : null,
    total: pages?.[0]?.total ?? 0,
    hasMore: query.hasNextPage,
    loadMore: () => void query.fetchNextPage(),
    loadError: query.error ? (query.error instanceof Error ? query.error.message : String(query.error)) : null,
  }
}
