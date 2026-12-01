// A page of the documents and what can be done to them. Pages use this hook; components never use the API client,
// so its data fetching can move to TanStack Query later without changing them.
import {
  DEFAULT_PAGE_SIZE,
  deleteDocument,
  listDocuments,
  offsetOfLastPage,
  retryIngestion,
  uploadDocument,
  watchDocuments,
  type Document,
} from '@yada/core'
import { useCallback, useEffect, useRef, useState } from 'react'
import { client } from '../client.ts'

export interface DocumentsState {
  /** The current page's documents, newest first; null until the first page has loaded. */
  documents: Document[] | null
  /** How many documents there are in all. */
  total: number
  offset: number
  limit: number
  /** Show the page starting at `offset`. */
  goTo: (offset: number) => void
  /** Why the documents could not be read (the API may not be running). */
  loadError: string | null
  /** Upload a file: its document is created and its ingestion queued; the page is read again. */
  upload: (file: File) => Promise<void>
  remove: (id: string) => Promise<void>
  retry: (id: string) => Promise<void>
}

function message(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}

/**
 * One page of the documents, kept current: the page is polled about once a second while any document on it is
 * queued or running. After an upload, retry or delete the same page is read again; a page left empty beyond the end
 * (its last document deleted) moves to the last page.
 */
export function useDocuments(limit: number = DEFAULT_PAGE_SIZE): DocumentsState {
  const [offset, setOffset] = useState(0)
  const [documents, setDocuments] = useState<Document[] | null>(null)
  const [total, setTotal] = useState(0)
  const [loadError, setLoadError] = useState<string | null>(null)
  const current = useRef(offset)
  const stopWatching = useRef<(() => void) | null>(null)

  // Watch the current page, replacing any earlier watcher: a stopped watcher reports nothing more, so a slow
  // response for another page never replaces this one.
  const watch = useCallback(() => {
    stopWatching.current?.()
    const asked = current.current
    stopWatching.current = watchDocuments({
      load: () => listDocuments(client, { offset: asked, limit }),
      onPage: (page) => {
        const last = offsetOfLastPage(page)
        if (last !== null) {
          setOffset(last) // the effect below watches the new page
          return
        }
        setDocuments(page.items)
        setTotal(page.total)
        setLoadError(null)
      },
      onError: (error) => setLoadError(message(error)),
    })
  }, [limit])

  useEffect(() => {
    current.current = offset
    watch()
    return () => stopWatching.current?.()
  }, [offset, watch])

  const goTo = useCallback((next: number) => setOffset(Math.max(0, next)), [])

  const upload = useCallback(
    async (file: File) => {
      await uploadDocument(client, file)
      watch()
    },
    [watch],
  )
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

  return { documents, total, offset, limit, goTo, loadError, upload, remove, retry }
}
