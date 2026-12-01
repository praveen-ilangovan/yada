// Watching documents while their ingestion runs: poll, report each result, stop when nothing is processing.
import { anyProcessing, type Document } from './domain/documents.ts'

export interface WatchOptions {
  /** How to read the documents (e.g. `() => listDocuments(client)`). */
  load: () => Promise<Document[]>
  onDocuments: (documents: Document[]) => void
  onError?: (error: unknown) => void
  /** Milliseconds between polls. */
  interval?: number
}

/**
 * Load the documents now, then again every `interval` ms for as long as any is processing (queued or running);
 * stop by itself when none is, or when the returned function is called. A failed load is reported and retried.
 */
export function watchDocuments({ load, onDocuments, onError, interval = 1000 }: WatchOptions): () => void {
  let stopped = false
  let timer: ReturnType<typeof setTimeout> | undefined

  const poll = async () => {
    let again = true
    try {
      const documents = await load()
      if (stopped) return
      onDocuments(documents)
      again = anyProcessing(documents)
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
