import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Document, ProcessingStatus } from '../domain/documents.ts'
import type { PaginatedResponse } from '../pagination.ts'
import { watchDocuments } from '../watch.ts'

const doc = (status: ProcessingStatus, id = 'd1'): Document => ({
  id,
  name: `${id}.pdf`,
  file_type: 'pdf',
  created_at: 'now',
  processing: { status },
})

const page = (items: Document[], offset = 0, total = items.length): PaginatedResponse<Document> => ({
  items,
  total,
  offset,
  limit: 50,
})

describe('watchDocuments', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it("polls while a document on the page is processing and stops when none is", async () => {
    const results = [page([doc('queued')]), page([doc('running')]), page([doc('ready')])]
    const load = vi.fn(async () => results.shift() ?? page([]))
    const seen: ProcessingStatus[] = []

    watchDocuments({ load, onPage: (loaded) => seen.push(loaded.items[0].processing.status), interval: 1000 })
    await vi.runAllTimersAsync()

    expect(seen).toEqual(['queued', 'running', 'ready'])
    expect(load).toHaveBeenCalledTimes(3)
  })

  it('stops when nothing on its page is processing, whatever the total', async () => {
    // Documents processing on other pages are not shown, so they do not keep this page's polling going.
    const load = vi.fn(async () => page([doc('ready'), doc('failed', 'd2')], 50, 120))

    watchDocuments({ load, onPage: () => {}, interval: 1000 })
    await vi.runAllTimersAsync()

    expect(load).toHaveBeenCalledTimes(1)
  })

  it('reports a failed load and tries again; stopping ends it', async () => {
    const load = vi.fn(async (): Promise<PaginatedResponse<Document>> => {
      throw new Error('offline')
    })
    const errors: unknown[] = []

    const stop = watchDocuments({ load, onPage: () => {}, onError: (e) => errors.push(e), interval: 1000 })
    await vi.advanceTimersByTimeAsync(2500)
    stop()
    await vi.advanceTimersByTimeAsync(5000)

    expect(errors).toHaveLength(3)
    expect(load).toHaveBeenCalledTimes(3)
  })

  it('reports nothing after it is stopped, not even a load already under way', async () => {
    // A watcher for the first page is replaced by one for the second while its load is still out: its late result
    // must not replace the second page.
    let finishFirst: (value: PaginatedResponse<Document>) => void = () => {}
    const first = new Promise<PaginatedResponse<Document>>((resolve) => (finishFirst = resolve))
    const shown: number[] = []
    const onPage = (loaded: PaginatedResponse<Document>) => shown.push(loaded.offset)

    const stopFirst = watchDocuments({ load: () => first, onPage })
    stopFirst()
    watchDocuments({ load: async () => page([doc('ready')], 50, 60), onPage })
    finishFirst(page([doc('ready')], 0, 60))
    await vi.runAllTimersAsync()

    expect(shown).toEqual([50])
  })
})
