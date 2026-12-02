// The collections, as an infinite list read through the query cache. Never polled: they change only through the
// app's own actions, whose invalidation policies (data/invalidation.ts) read them again. Creating and changing
// collections is in useCollectionMutations.
import { DEFAULT_PAGE_SIZE, listCollections, type Collection, type NameFilter } from '@yada/core'
import { keepPreviousData, useInfiniteQuery } from '@tanstack/react-query'

import { client } from '@/client'
import { itemsOf, nextOffset } from '@/data/pages'
import { queryKeys } from '@/data/queryKeys'

export interface CollectionsState {
  /** The loaded collections, newest first; null until the first page has loaded. */
  collections: Collection[] | null
  /** How many collections there are in all. */
  total: number
  /**
   * Whether more collections can be loaded now, and loading the next page of them: not while the list is being read (e.g.
   * again, after a change), since fetching the next page would cancel that; once it has been read, it is offered
   * again, so a list scrolled to its end in the meantime still loads more.
   */
  hasMore: boolean
  loadMore: () => void
  /** Whether the next page is being loaded. */
  loadingMore: boolean
  /** Whether what is shown is the previous list's, while this one (e.g. a new search) is first read. */
  outdated: boolean
  /** Why the collections could not be read (the API may not be running). */
  loadError: string | null
}

export function useCollections(filters: NameFilter = {}, limit: number = DEFAULT_PAGE_SIZE): CollectionsState {
  const query = useInfiniteQuery({
    queryKey: queryKeys.collections.list(filters),
    queryFn: ({ pageParam }) => listCollections(client, { ...filters, offset: pageParam, limit }),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
    // A new search starts from the first page; until it is read, the last results stay on screen.
    placeholderData: keepPreviousData,
  })

  const pages = query.data?.pages
  return {
    collections: pages ? itemsOf(pages) : null,
    total: pages?.[0]?.total ?? 0,
    hasMore: query.hasNextPage && !query.isFetching,
    loadMore: () => {
      if (!query.isFetching) void query.fetchNextPage()
    },
    loadingMore: query.isFetchingNextPage,
    outdated: query.isPlaceholderData,
    loadError: query.error ? (query.error instanceof Error ? query.error.message : String(query.error)) : null,
  }
}
