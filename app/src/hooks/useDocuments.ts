// The documents and what can be done to them. Components use this hook, never the API client, so its data
// fetching can move to TanStack Query later without changing them.
import {
  deleteDocument,
  listDocuments,
  retryIngestion,
  watchDocuments,
  type Document,
} from '@yada/core'
import { useCallback, useEffect, useRef, useState } from 'react'
import { client } from '../client.ts'

export interface DocumentsState {
  documents: Document[] | null
  /** Why the documents could not be read (the API may not be running). */
  loadError: string | null
  /** Read the documents again now (e.g. after one was uploaded), and keep them current. */
  refresh: () => void
  remove: (id: string) => Promise<void>
  retry: (id: string) => Promise<void>
}

function message(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}

/** Every document, kept current: polled about once a second while any ingestion is queued or running. */
export function useDocuments(): DocumentsState {
  const [documents, setDocuments] = useState<Document[] | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const stopWatching = useRef<(() => void) | null>(null)

  const watch = useCallback(() => {
    stopWatching.current?.()
    stopWatching.current = watchDocuments({
      load: () => listDocuments(client),
      onDocuments: (loaded) => {
        setDocuments(loaded)
        setLoadError(null)
      },
      onError: (error) => setLoadError(message(error)),
    })
  }, [])

  useEffect(() => {
    watch()
    return () => stopWatching.current?.()
  }, [watch])

  const remove = useCallback(
    async (id: string) => {
      await deleteDocument(client, id)
      watch()
    },
    [watch],
  )
  const retry = useCallback(
    async (id: string) => {
      await retryIngestion(client, id)
      watch()
    },
    [watch],
  )

  return { documents, loadError, refresh: watch, remove, retry }
}
