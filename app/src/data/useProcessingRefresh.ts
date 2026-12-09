// The app's one processing refresh (ADR 0012): while any document's ingestion is queued or running, anywhere in the
// library, every list of documents is read again about once a second; once nothing is processing, they are read one
// last time, and the refresh stops.
//
// It does not try to work out which documents changed. Whether anything is processing is one small request
// (`?status=queued&status=running&limit=1`); every answer invalidates every document list (the first too, and the
// last, which says nothing is processing any more), so whatever is shown (any page, any filter) is at most a second
// behind. A document can only change status while it has an active job, so the last refresh comes after every
// change.
//
// It restarts when the app is opened, when the window regains focus, and whenever something may have started
// processing: upload and retry invalidate `queryKeys.processing`.
import { listDocuments } from '@yada/core'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'

import { client } from '@/client'

import { invalidate } from './invalidation'
import { queryKeys } from './queryKeys'

/** How often, in milliseconds, whether anything is processing is asked while something is. */
const PROCESSING_REFRESH_INTERVAL = 1000

export function useProcessingRefresh(): void {
  const queryClient = useQueryClient()
  const { data: processing, dataUpdatedAt } = useQuery({
    queryKey: queryKeys.processing,
    queryFn: async () => {
      const page = await listDocuments(client, { status: ['queued', 'running'], limit: 1 })
      return page.total > 0
    },
    refetchInterval: (query) => (query.state.data ? PROCESSING_REFRESH_INTERVAL : false),
  })

  // Every answer refreshes the lists of documents (invalidate.processingAnswered): while something is processing,
  // the last one (nothing is processing any more), and the first, since the lists may have been read before a
  // document finished and this answer after. While something is processing, and on the answer after, the collections
  // too: a document that became ready joined the default collection.
  const wasProcessing = useRef(false)
  useEffect(() => {
    if (processing === undefined) return
    void invalidate.processingAnswered(queryClient, processing || wasProcessing.current)
    wasProcessing.current = processing
  }, [processing, dataUpdatedAt, queryClient])
}
