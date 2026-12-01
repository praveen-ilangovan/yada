import { describe, expect, it } from 'vitest'
import {
  anyProcessing,
  canDelete,
  canRetry,
  extensionLabel,
  isSupportedFile,
  SUPPORTED_EXTENSIONS,
  SUPPORTED_FORMAT_NAMES,
  processingDetails,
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
  it('details processing: a counted stage with its unit, an uncounted one by name, and nothing when ready', () => {
    expect(
      processingDetails({
        status: 'running',
        progress: { stage: 'analyse_layout', done: 12, total: 40, finished: false },
      }),
    ).toEqual(['Analysing layout', '12 of 40 pages'])
    expect(
      processingDetails({ status: 'running', progress: { stage: 'parse', done: 0, total: null, finished: false } }),
    ).toEqual(['Parsing'])
    expect(processingDetails({ status: 'running' })).toEqual(['Starting'])
    expect(processingDetails({ status: 'queued' })).toEqual(['Waiting to be processed'])
    expect(processingDetails({ status: 'failed', error: 'not a readable PDF' })).toEqual(['Not a readable PDF'])
    expect(processingDetails({ status: 'ready' })).toEqual([])
  })

  it('labels the extension from the file type', () => {
    expect(extensionLabel(document({ status: 'ready' }))).toBe('MD')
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

  it('names each supported format, in the order of its extension', () => {
    expect(SUPPORTED_FORMAT_NAMES.length).toBe(SUPPORTED_EXTENSIONS.length)
    expect(SUPPORTED_FORMAT_NAMES).toEqual(['PDF', 'DOCX', 'Markdown'])
  })

  it('accepts the supported extensions in any case', () => {
    expect(['a.PDF', 'b.docx', 'c.md', 'd.txt', 'md'].map(isSupportedFile)).toEqual([true, true, true, false, false])
  })
})
