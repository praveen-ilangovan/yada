// Watching a page of documents while their ingestion runs: poll, report each result, stop when nothing on the page
// is processing.
import { anyProcessing, type Document } from './domain/documents.ts'
import type { PaginatedResponse } from './pagination.ts'

export interface WatchOptions {
  /** How to read the page (e.g. `() => listDocuments(client, { offset, limit })`). */
  load: () => Promise<PaginatedResponse<Document>>
  onPage: (page: PaginatedResponse<Document>) => void
  onError?: (error: unknown) => void
  /** Milliseconds between polls. */
  interval?: number
}

/**
 * Load the page now, then again every `interval` ms for as long as any of its documents is processing (queued or
 * running); stop by itself when none is, or when the returned function is called. A failed load is reported and
 * retried. Once stopped, nothing more is reported, not even a load already under way: a watcher for another page
 * can take over without being overwritten by this one's late results.
 */
export function watchDocuments({ load, onPage, onError, interval = 1000 }: WatchOptions): () => void {
  let stopped = false
  let timer: ReturnType<typeof setTimeout> | undefined

  const poll = async () => {
    let again = true
    try {
      const page = await load()
      if (stopped) return
      onPage(page)
      again = anyProcessing(page.items)
    } catch (error) {
      if (stopped) return
      onError?.(error)
    }
    if (again && !stopped) timer = setTimeout(poll, interval)
  }

  void poll()
  return () => {
    stopped = true
    clearTimeout(timer)
  }
}
