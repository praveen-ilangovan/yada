import { describe, expect, it } from 'vitest'
import {
  anyProcessing,
  canDelete,
  canRetry,
  describeProcessing,
  isSupportedFile,
  progressFraction,
  type Document,
  type Processing,
} from '../domain/documents.ts'

const document = (processing: Processing): Document => ({
  id: 'd1',
  name: 'notes.md',
  file_type: 'md',
  created_at: '2026-12-01T00:00:00Z',
  processing,
})

describe('documents', () => {
  it('describes counted progress with its unit, and uncounted progress by its stage', () => {
    expect(
      describeProcessing({
        status: 'running',
        progress: { stage: 'analyse_layout', done: 12, total: 40, finished: false },
      }),
    ).toBe('Analysing layout: 12 of 40 pages')
    expect(
      describeProcessing({ status: 'running', progress: { stage: 'parse', done: 0, total: null, finished: false } }),
    ).toBe('Parsing')
    expect(describeProcessing({ status: 'running' })).toBe('Starting')
    expect(describeProcessing({ status: 'failed', error: 'the model crashed' })).toBe('Failed: the model crashed')
  })

  it('gives a fraction only for counted progress', () => {
    expect(progressFraction({ stage: 'embed', done: 5, total: 20, finished: false })).toBe(0.25)
    expect(progressFraction({ stage: 'parse', done: 3, total: null, finished: true })).toBeNull()
    expect(progressFraction({ stage: 'embed', done: 0, total: 0, finished: true })).toBeNull()
  })

  it('knows which documents are processing, retryable and deletable', () => {
    const queued = document({ status: 'queued' })
    const running = document({ status: 'running' })
    const failed = document({ status: 'failed', error: 'x' })
    const ready = document({ status: 'ready' })
    expect(anyProcessing([ready, failed])).toBe(false)
    expect(anyProcessing([ready, queued])).toBe(true)
    expect([queued, running, failed, ready].map(canRetry)).toEqual([false, false, true, false])
    expect([queued, running, failed, ready].map(canDelete)).toEqual([true, false, true, true])
  })

  it('accepts the supported extensions in any case', () => {
    expect(['a.PDF', 'b.docx', 'c.md', 'd.txt', 'md'].map(isSupportedFile)).toEqual([true, true, true, false, false])
  })
})
