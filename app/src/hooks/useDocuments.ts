// The documents, as an infinite list read through the query cache, and what can be done to them. Pages use this
// hook; components never use the API client. While anything is processing, the list is kept current by the app's
// processing refresh (data/useProcessingRefresh.ts), whatever is loaded.
import { DEFAULT_PAGE_SIZE, deleteDocument, listDocuments, retryIngestion, uploadDocument, type Document } from '@yada/core'
import { useInfiniteQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback } from 'react'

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
  /** Whether more documents are there to load, and loading the next page of them. */
  hasMore: boolean
  loadMore: () => void
  /** Why the documents could not be read (the API may not be running). */
  loadError: string | null
  /** Upload a file: its document is created and its ingestion queued. */
  upload: (file: File) => Promise<void>
  remove: (id: string) => Promise<void>
  retry: (id: string) => Promise<void>
}

export function useDocuments(limit: number = DEFAULT_PAGE_SIZE): DocumentsState {
  const queryClient = useQueryClient()
  const query = useInfiniteQuery({
    queryKey: queryKeys.documents.list(),
    queryFn: ({ pageParam }) => listDocuments(client, { offset: pageParam, limit }),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
    // A list that cannot be read is tried again until it can (the API may be starting).
    refetchInterval: (current) => (current.state.status === 'error' ? RECOVERY_INTERVAL : false),
  })

  // After an upload or a retry something is processing: the lists are read again, and the processing refresh is
  // asked again, which restarts it. After a deletion, the lists are read again. Reading them again never fails the
  // action: invalidating does not throw when a list cannot be read (the list shows that error itself), so an upload
  // that succeeded is reported as done whatever happens to the refresh.
  const changed = useCallback(
    async (processing: boolean) => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: queryKeys.documents.lists }),
        processing && queryClient.invalidateQueries({ queryKey: queryKeys.processing }),
      ])
    },
    [queryClient],
  )

  const upload = useCallback(
    async (file: File) => {
      await uploadDocument(client, file)
      await changed(true)
    },
    [changed],
  )
  const remove = useCallback(
    async (id: string) => {
      await deleteDocument(client, id)
      await changed(false)
    },
    [changed],
  )
  const retry = useCallback(
    async (id: string) => {
      await retryIngestion(client, id)
      await changed(true)
    },
    [changed],
  )

  const pages = query.data?.pages
  return {
    documents: pages ? itemsOf(pages) : null,
    total: pages?.[0]?.total ?? 0,
    hasMore: query.hasNextPage,
    loadMore: () => void query.fetchNextPage(),
    loadError: query.error ? message(query.error) : null,
    upload,
    remove,
    retry,
  }
}

function message(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}
