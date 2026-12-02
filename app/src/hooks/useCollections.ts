// The collections, as an infinite list read through the query cache, and creating them. Never polled: nothing
// changes them in the background. Read again after a creation, and when asked to (`refresh`).
import { createCollection, DEFAULT_PAGE_SIZE, listCollections, type Collection } from '@yada/core'
import { useInfiniteQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback } from 'react'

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
  /** Read the collections again (e.g. after deleting a document changed their counts). */
  refresh: () => void
  /** Why the collections could not be read (the API may not be running). */
  loadError: string | null
  /** Create an empty collection named `name`; the collections are then read again (it is first: newest first). */
  create: (name: string) => Promise<void>
}

export function useCollections(limit: number = DEFAULT_PAGE_SIZE): CollectionsState {
  const queryClient = useQueryClient()
  const query = useInfiniteQuery({
    queryKey: queryKeys.collections.list(),
    queryFn: ({ pageParam }) => listCollections(client, { offset: pageParam, limit }),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
  })

  const refresh = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: queryKeys.collections.lists })
  }, [queryClient])

  const create = useCallback(
    async (name: string) => {
      await createCollection(client, name)
      await queryClient.invalidateQueries({ queryKey: queryKeys.collections.lists })
    },
    [queryClient],
  )

  const pages = query.data?.pages
  return {
    collections: pages ? itemsOf(pages) : null,
    total: pages?.[0]?.total ?? 0,
    hasMore: query.hasNextPage,
    loadMore: () => void query.fetchNextPage(),
    refresh,
    loadError: query.error ? (query.error instanceof Error ? query.error.message : String(query.error)) : null,
    create,
  }
}
