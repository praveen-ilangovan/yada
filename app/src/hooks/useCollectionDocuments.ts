// A collection's documents (or those whose name matches a search), as an infinite list read through the query cache,
// like the Library's. Kept current by the processing refresh and the membership changes' invalidation policies.
import { DEFAULT_PAGE_SIZE, listCollectionDocuments, type Document, type NameFilter } from '@yada/core'
import { keepPreviousData, useInfiniteQuery } from '@tanstack/react-query'

import { client } from '@/client'
import { listState, nextOffset, type ListState } from '@/data/pages'
import { queryKeys } from '@/data/queryKeys'

export function useCollectionDocuments(
  id: string,
  filters: NameFilter = {},
  limit: number = DEFAULT_PAGE_SIZE,
): ListState<Document> {
  return listState(
    useInfiniteQuery({
      queryKey: queryKeys.collections.documents(id, filters),
      queryFn: ({ pageParam }) => listCollectionDocuments(client, id, { ...filters, offset: pageParam, limit }),
      initialPageParam: 0,
      getNextPageParam: nextOffset,
      // A new search starts from the first page; until it is read, the last results stay on screen.
      placeholderData: keepPreviousData,
    }),
  )
}
