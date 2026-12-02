import type { Collection, Document, Processing } from '@yada/core'
import { act, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { answer, json, pageFor, requests } from '@/test/api'
import { renderWithData } from '@/test/render'

import { HomePage } from './HomePage'

function document(id: string, processing: Processing = { status: 'ready' }): Document {
  return { id, name: `${id}.md`, file_type: 'md', created_at: '2026-12-02T10:00:00Z', processing }
}

function collection(id: string, documentCount: number): Collection {
  return { id, name: `Collection ${id}`, created_at: '2026-12-02T10:00:00Z', document_count: documentCount }
}

/** A library the fake API serves: its documents and collections, read again on every request. */
function library(state: { documents: Document[]; collections: Collection[] }) {
  answer((request, url) => {
    if (request.method === 'GET' && url.pathname === '/api/v1/documents') return json(pageFor(state.documents, url))
    if (request.method === 'GET' && url.pathname === '/api/v1/collections') return json(pageFor(state.collections, url))
    return undefined
  })
  return state
}

afterEach(() => {
  vi.useRealTimers()
})

describe('HomePage', () => {
  it('shows neither the welcome nor the library while the library is being read', () => {
    answer(() => new Promise<Response>(() => {})) // the API never answers

    renderWithData(<HomePage />)

    expect(screen.getByRole('main')).toHaveAttribute('aria-busy', 'true')
    expect(screen.queryByText('Welcome to YADA')).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Documents' })).not.toBeInTheDocument()
  })

  it('welcomes an empty library', async () => {
    library({ documents: [], collections: [] })

    renderWithData(<HomePage />)

    expect(await screen.findByRole('heading', { name: 'Welcome to YADA' })).toBeInTheDocument()
  })

  it('shows the library when it has documents', async () => {
    library({ documents: [document('notes')], collections: [] })

    renderWithData(<HomePage />)

    expect(await screen.findByText('notes.md')).toBeInTheDocument()
    expect(screen.queryByText('Welcome to YADA')).not.toBeInTheDocument()
  })

  it('shows the library, not the welcome, when it has collections but no documents', async () => {
    library({ documents: [], collections: [collection('c1', 0)] })

    renderWithData(<HomePage />)

    expect(await screen.findByText('Collection c1')).toBeInTheDocument()
    expect(screen.queryByText('Welcome to YADA')).not.toBeInTheDocument()
  })

  it('says the API cannot be reached, and never mistakes that for an empty library', async () => {
    answer(() => json({ detail: 'down for maintenance' }, 503))

    renderWithData(<HomePage />)

    expect(await screen.findByText(/Cannot reach the YADA API: down for maintenance/)).toBeInTheDocument()
    expect(screen.queryByText('Welcome to YADA')).not.toBeInTheDocument()
  })

  it('shows a document uploaded from the welcome in the library', async () => {
    const state = library({ documents: [], collections: [] })
    const user = userEvent.setup()
    const { container } = renderWithData(<HomePage />)
    await screen.findByText('Welcome to YADA')
    const served = answerUploads(state)

    await user.upload(container.querySelector<HTMLInputElement>('input[type="file"]')!, new File(['#'], 'new.md'))
    await user.click(screen.getByRole('button', { name: 'Upload' }))

    expect(await screen.findByText('new.md')).toBeInTheDocument()
    expect(served).toHaveLength(1)
  })

  it('reports a successful upload as done even when reading the documents again fails', async () => {
    library({ documents: [document('notes')], collections: [] })
    const user = userEvent.setup()
    const { container } = renderWithData(<HomePage />)
    await screen.findByText('notes.md')
    answer((request, url) => {
      if (request.method === 'POST' && url.pathname === '/api/v1/documents') return json(document('new'), 201)
      return json({ detail: 'the API went away' }, 503) // every read after the upload fails
    })

    await user.upload(container.querySelector<HTMLInputElement>('input[type="file"]')!, new File(['#'], 'new.md'))
    await user.click(screen.getByRole('button', { name: 'Upload' }))

    expect(await screen.findByText(/Document uploaded successfully/)).toBeInTheDocument()
    expect(screen.queryByText('new.md')).not.toBeInTheDocument() // not shown as still selected: it was uploaded
  })

  it('follows a processing document until it is ready', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const state = library({ documents: [document('notes', { status: 'queued' })], collections: [] })
    renderWithData(<HomePage />)
    expect(await screen.findByText('Waiting to be processed')).toBeInTheDocument()

    state.documents = [document('notes', { status: 'ready' })]
    await act(() => vi.advanceTimersByTimeAsync(1000))

    expect(await screen.findByText(/^Added /)).toBeInTheDocument()
    const polls = requests.filter((r) => new URL(r.url).pathname === '/api/v1/documents').length
    await act(() => vi.advanceTimersByTimeAsync(3000))
    expect(requests.filter((r) => new URL(r.url).pathname === '/api/v1/documents')).toHaveLength(polls) // stopped
  })

  it("reads the collections' counts again after a document is deleted", async () => {
    const state = library({ documents: [document('notes')], collections: [collection('c1', 1)] })
    const user = userEvent.setup()
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    renderWithData(<HomePage />)
    await screen.findByText('1 document')
    answerDeletes(state)

    const card = screen.getByText('notes.md').closest('li')!
    await user.click(within(card).getByRole('button', { name: 'Delete' }))

    expect(await screen.findByText('0 documents')).toBeInTheDocument()
  })
})

/** The fake API also accepts uploads: each becomes a queued document. Returns the uploads it served. */
function answerUploads(state: { documents: Document[]; collections: Collection[] }): Request[] {
  const served: Request[] = []
  const reads = library(state)
  answer((request, url) => {
    if (request.method === 'POST' && url.pathname === '/api/v1/documents') {
      served.push(request)
      const created = document('new', { status: 'queued' })
      reads.documents = [created]
      return json(created, 201)
    }
    if (request.method === 'GET' && url.pathname === '/api/v1/documents') return json(pageFor(reads.documents, url))
    if (request.method === 'GET' && url.pathname === '/api/v1/collections') return json(pageFor(reads.collections, url))
    return undefined
  })
  return served
}

/** The fake API also deletes documents, taking them out of every collection. */
function answerDeletes(state: { documents: Document[]; collections: Collection[] }): void {
  answer((request, url) => {
    const deleted = url.pathname.match(/^\/api\/v1\/documents\/([^/]+)$/)
    if (request.method === 'DELETE' && deleted) {
      state.documents = state.documents.filter((d) => d.id !== deleted[1])
      state.collections = state.collections.map((c) => ({ ...c, document_count: c.document_count - 1 }))
      return new Response(null, { status: 204 })
    }
    if (request.method === 'GET' && url.pathname === '/api/v1/documents') return json(pageFor(state.documents, url))
    if (request.method === 'GET' && url.pathname === '/api/v1/collections') return json(pageFor(state.collections, url))
    return undefined
  })
}
