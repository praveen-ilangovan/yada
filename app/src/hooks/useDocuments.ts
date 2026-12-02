// The documents, or those with given statuses, as an infinite list read through the query cache. Pages use this hook; components never use the
// API client. While anything is processing, the list is kept current by the app's processing refresh
// (data/useProcessingRefresh.ts), whatever is loaded; what can be done to documents is in useDocumentMutations.
import { DEFAULT_PAGE_SIZE, listDocuments, type Document, type DocumentFilters } from '@yada/core'
import { keepPreviousData, useInfiniteQuery } from '@tanstack/react-query'

import { client } from '@/client'
import { itemsOf, nextOffset } from '@/data/pages'
import { queryKeys } from '@/data/queryKeys'

/** How often, in milliseconds, a list that could not be read is tried again. */
const RECOVERY_INTERVAL = 1000

export interface DocumentsState {
  /** The loaded documents, newest first; null until the first page has loaded. */
  documents: Document[] | null
  /** How many documents there are in all. */
  total: number
  /**
   * Whether more documents can be loaded now, and loading the next page of them: not while the list is being read (e.g.
   * again, after a change), since fetching the next page would cancel that; once it has been read, it is offered
   * again, so a list scrolled to its end in the meantime still loads more.
   */
  hasMore: boolean
  loadMore: () => void
  /** Whether the next page is being loaded. */
  loadingMore: boolean
  /** Whether what is shown is the previous list's, while this one (e.g. a new search) is first read. */
  outdated: boolean
  /** Why the documents could not be read (the API may not be running). */
  loadError: string | null
}

export function useDocuments(filters: DocumentFilters = {}, limit: number = DEFAULT_PAGE_SIZE): DocumentsState {
  const query = useInfiniteQuery({
    queryKey: queryKeys.documents.list(filters),
    queryFn: ({ pageParam }) => listDocuments(client, { ...filters, offset: pageParam, limit }),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
    // A new search starts from the first page; until it is read, the last results stay on screen.
    placeholderData: keepPreviousData,
    // A list that cannot be read is tried again until it can (the API may be starting).
    refetchInterval: (current) => (current.state.status === 'error' ? RECOVERY_INTERVAL : false),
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
    loadError: query.error ? message(query.error) : null,
  }
}

function message(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}
