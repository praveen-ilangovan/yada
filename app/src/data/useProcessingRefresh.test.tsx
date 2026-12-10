import type { Document, Processing } from '@yada/core'
import { act, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { answer, json, page, pageFor, requests } from '@/test/api'
import { renderApp } from '@/test/render'

function document(id: string, processing: Processing): Document {
  return { id, name: `${id}.md`, file_type: 'md', created_at: '2026-12-02T10:00:00Z', processing }
}

const QUEUED: Processing = { status: 'queued' }
const READY: Processing = { status: 'ready' }
const FAILED: Processing = { status: 'failed', error: 'the model crashed' }

/** Whether `url` is the processing refresh's question (is anything processing?), not a group's list. */
const isProcessingAsk = (url: URL) => url.searchParams.get('limit') === '1'

/** A library served by the fake API: its documents, uploads, retries, and a hook to run when processing is asked. */
function library(documents: Document[], onProcessingAsked: () => void = () => {}) {
  const state = { documents }
  answer((request, url) => {
    const path = url.pathname
    if (request.method === 'GET' && path === '/api/v1/collections') return json(page([]))
    if (request.method === 'GET' && path === '/api/v1/documents') {
      if (isProcessingAsk(url)) onProcessingAsked()
      return json(pageFor(state.documents, url))
    }
    if (request.method === 'POST' && path === '/api/v1/documents') {
      const uploaded = document('uploaded', QUEUED)
      state.documents = [uploaded, ...state.documents]
      return json(uploaded, 201)
    }
    const retried = path.match(/^\/api\/v1\/documents\/([^/]+)\/ingestion$/)
    if (request.method === 'POST' && retried) {
      state.documents = state.documents.map((d) => (d.id === retried[1] ? { ...d, processing: QUEUED } : d))
      return json(state.documents.find((d) => d.id === retried[1]), 202)
    }
    return undefined
  })
  return state
}

/** How many times the processing refresh has asked whether anything is processing. */
const processingAsks = () => requests.filter((r) => isProcessingAsk(new URL(r.url))).length

/** Let `seconds` of polling go by. */
const pass = (seconds: number) => act(() => vi.advanceTimersByTimeAsync(seconds * 1000))

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
})

afterEach(() => {
  vi.useRealTimers()
})

describe('the processing refresh', () => {
  it('shows a document that finished before the first refresh as ready: one last refresh after processing ends', async () => {
    let finished = false
    const state = library([document('notes', READY)], () => {
      if (finished || !state.documents.some((d) => d.id === 'uploaded')) return
      state.documents = state.documents.map((d) => (d.id === 'uploaded' ? { ...d, processing: READY } : d))
      finished = true // the worker was quicker than the refresh
    })
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    const { container } = await renderApp()
    await screen.findByText('notes.md')

    await user.click(screen.getByRole('button', { name: 'Add document' })) // the uploader is revealed in place
    await user.upload(container.querySelector<HTMLInputElement>('input[type="file"]')!, new File(['#'], 'u.md'))
    await user.click(screen.getByRole('button', { name: 'Upload' }))
    await pass(1)

    const card = (await screen.findByText('uploaded.md')).closest('li')!
    expect(within(card).getByText(/^Added /)).toBeInTheDocument()
    const asked = processingAsks()
    await pass(3)
    expect(processingAsks()).toBe(asked) // nothing is processing: the refresh has stopped
  })

  it('refreshes the list even when its first answer already says nothing is processing', async () => {
    // The first list is read while a document is queued; it finishes before processing is first asked about.
    let listed = () => {}
    const listRead = new Promise<void>((resolve) => (listed = resolve))
    const state = { documents: [document('notes', QUEUED)] }
    answer(async (request, url) => {
      if (url.pathname === '/api/v1/collections') return json(page([]))
      if (url.pathname !== '/api/v1/documents' || request.method !== 'GET') return undefined
      if (!isProcessingAsk(url)) {
        const response = json(pageFor(state.documents, url))
        listed()
        return response
      }
      await listRead
      state.documents = [document('notes', READY)] // the worker finished in between
      return json(pageFor(state.documents, url))
    })

    await renderApp()

    expect(await screen.findByText(/^Added /)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^Processing/ })).not.toBeInTheDocument()
  })

  it('keeps every group current while a document is processing, then stops', async () => {
    // 60 documents: one processing (its group collapsed), and the ready ones beyond the first page never loaded.
    const documents = Array.from({ length: 60 }, (_, i) => document(`d${i}`, i === 55 ? QUEUED : READY))
    const state = library(documents)
    await renderApp()
    await screen.findByText('d0.md')
    expect(screen.getByRole('button', { name: 'Processing (1)' })).toBeInTheDocument()

    state.documents = [document('d0', FAILED), ...state.documents.slice(1)] // a ready document fails meanwhile
    await pass(1)
    expect(screen.getByRole('button', { name: 'Failed (1)' })).toBeInTheDocument()
    expect(screen.queryByText('d0.md')).not.toBeInTheDocument() // out of the ready documents, into its collapsed group

    state.documents = state.documents.map((d) => (d.id === 'd55' ? { ...d, processing: READY } : d))
    await pass(2)
    expect(screen.queryByRole('button', { name: /^Processing/ })).not.toBeInTheDocument()
    const asked = processingAsks()
    await pass(3)
    expect(processingAsks()).toBe(asked)
  })

  it('stays off while nothing is processing, and restarts after a retry until the document is ready', async () => {
    const state = library([document('notes', FAILED)])
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    await renderApp()
    await user.click(await screen.findByRole('button', { name: 'Failed (1)' }))
    await screen.findByText('The model crashed')
    const asked = processingAsks()
    await pass(3)
    expect(processingAsks()).toBe(asked) // off: nothing is processing

    await user.click(screen.getByRole('button', { name: 'Retry' }))
    // It moves to Processing, which expands to show it.
    expect(await screen.findByRole('button', { name: 'Processing (1)' })).toHaveAttribute('aria-expanded', 'true')
    expect(await screen.findByText('Waiting to be processed')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^Failed/ })).not.toBeInTheDocument()
    await pass(1)
    state.documents = [document('notes', READY)]
    await pass(2)

    expect(screen.getByText(/^Added /)).toBeInTheDocument()
    const stopped = processingAsks()
    await pass(3)
    expect(processingAsks()).toBe(stopped)
  })

  it('reads the documents again until the API can be reached', async () => {
    answer(() => json({ detail: 'starting' }, 503))
    await renderApp()
    expect(await screen.findByText(/Cannot reach the YADA API: starting/)).toBeInTheDocument()

    library([document('notes', READY)])
    await pass(1)

    expect(await screen.findByText('notes.md')).toBeInTheDocument()
    expect(screen.queryByText(/Cannot reach the YADA API/)).not.toBeInTheDocument()
  })
})
