import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Document, ProcessingStatus } from '../domain/documents.ts'
import { watchDocuments } from '../watch.ts'

const doc = (status: ProcessingStatus): Document => ({
  id: 'd1',
  name: 'a.pdf',
  file_type: 'pdf',
  created_at: 'now',
  processing: { status },
})

describe('watchDocuments', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('polls while a document is processing and stops when none is', async () => {
    const results = [[doc('queued')], [doc('running')], [doc('ready')]]
    const load = vi.fn(async () => results.shift() ?? [])
    const seen: ProcessingStatus[] = []

    watchDocuments({ load, onDocuments: (documents) => seen.push(documents[0].processing.status), interval: 1000 })
    await vi.runAllTimersAsync()

    expect(seen).toEqual(['queued', 'running', 'ready'])
    expect(load).toHaveBeenCalledTimes(3)
  })

  it('reports a failed load and tries again; stopping ends it', async () => {
    const load = vi.fn(async (): Promise<Document[]> => {
      throw new Error('offline')
    })
    const errors: unknown[] = []

    const stop = watchDocuments({ load, onDocuments: () => {}, onError: (e) => errors.push(e), interval: 1000 })
    await vi.advanceTimersByTimeAsync(2500)
    stop()
    await vi.advanceTimersByTimeAsync(5000)

    expect(errors).toHaveLength(3)
    expect(load).toHaveBeenCalledTimes(3)
  })
})
