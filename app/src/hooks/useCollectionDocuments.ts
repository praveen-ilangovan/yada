// A collection's documents (or those whose name matches a search), as an infinite list read through the query cache,
// like the Library's. Kept current by the processing refresh and the membership changes' invalidation policies.
import { DEFAULT_PAGE_SIZE, listCollectionDocuments, type NameFilter } from '@yada/core'
import { keepPreviousData, useInfiniteQuery } from '@tanstack/react-query'

import { client } from '@/client'
import { itemsOf, nextOffset } from '@/data/pages'
import { queryKeys } from '@/data/queryKeys'
import type { DocumentsState } from '@/hooks/useDocuments'

export function useCollectionDocuments(
  id: string,
  filters: NameFilter = {},
  limit: number = DEFAULT_PAGE_SIZE,
): DocumentsState {
  const query = useInfiniteQuery({
    queryKey: queryKeys.collections.documents(id, filters),
    queryFn: ({ pageParam }) => listCollectionDocuments(client, id, { ...filters, offset: pageParam, limit }),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
    // A new search starts from the first page; until it is read, the last results stay on screen.
    placeholderData: keepPreviousData,
  })

  const pages = query.data?.pages
  return {
    documents: pages ? itemsOf(pages) : null,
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
