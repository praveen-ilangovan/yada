// What can be done to documents: one mutation per action, each calling @yada/core and then its invalidation policy
// (data/invalidation.ts). Pages use these; components receive the actions as callbacks.
import { deleteDocument, retryIngestion, uploadDocument } from '@yada/core'
import { useMutation, useQueryClient } from '@tanstack/react-query'

import { client } from '@/client'
import { invalidate } from '@/data/invalidation'

/** Upload a file: its document is created and its ingestion queued. Resolves with the new document. */
export function useUploadDocument() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (file: File) => uploadDocument(client, file),
    onSuccess: () => invalidate.ingestionStarted(queryClient),
  })
}

/** Request a document's ingestion again (a failed one restarts from the beginning; ADR 0011). */
export function useRetryIngestion() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => retryIngestion(client, id),
    onSuccess: () => invalidate.ingestionStarted(queryClient),
  })
}

/** Delete a document; it leaves every collection it was in. */
export function useDeleteDocument() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => deleteDocument(client, id),
    onSuccess: (_result, id) => invalidate.documentDeleted(queryClient, id),
  })
}
