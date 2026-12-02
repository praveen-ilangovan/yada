// The documents, or those with given statuses or names, as an infinite list read through the query cache. Pages use
// this hook; components never use the API client. While anything is processing, the list is kept current by the
// app's processing refresh (data/useProcessingRefresh.ts), whatever is loaded; what can be done to documents is in
// useDocumentMutations.
import { DEFAULT_PAGE_SIZE, listDocuments, type Document, type DocumentFilters } from '@yada/core'
import { keepPreviousData, useInfiniteQuery } from '@tanstack/react-query'

import { client } from '@/client'
import { listState, nextOffset, type ListState } from '@/data/pages'
import { queryKeys } from '@/data/queryKeys'

/** How often, in milliseconds, a list that could not be read is tried again. */
const RECOVERY_INTERVAL = 1000

export function useDocuments(filters: DocumentFilters = {}, limit: number = DEFAULT_PAGE_SIZE): ListState<Document> {
  return listState(
    useInfiniteQuery({
      queryKey: queryKeys.documents.list(filters),
      queryFn: ({ pageParam }) => listDocuments(client, { ...filters, offset: pageParam, limit }),
      initialPageParam: 0,
      getNextPageParam: nextOffset,
      // A new search starts from the first page; until it is read, the last results stay on screen.
      placeholderData: keepPreviousData,
      // A list that cannot be read is tried again until it can (the API may be starting).
      refetchInterval: (current) => (current.state.status === 'error' ? RECOVERY_INTERVAL : false),
    }),
  )
}
