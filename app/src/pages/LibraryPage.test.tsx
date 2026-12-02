import type { Collection, Document, Processing } from '@yada/core'
import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { answer, json, pageFor, requests } from '@/test/api'
import { renderApp } from '@/test/render'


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

describe('LibraryPage', () => {
  it('shows neither the welcome nor the library while the library is being read', async () => {
    answer(() => new Promise<Response>(() => {})) // the API never answers

    await renderApp()

    expect(screen.getByRole('main')).toHaveAttribute('aria-busy', 'true')
    expect(screen.queryByText('Welcome to YADA')).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Documents' })).not.toBeInTheDocument()
  })

  it('welcomes an empty library', async () => {
    library({ documents: [], collections: [] })

    await renderApp()

    expect(await screen.findByRole('heading', { name: 'Welcome to YADA' })).toBeInTheDocument()
  })

  it('shows the library when it has documents', async () => {
    library({ documents: [document('notes')], collections: [] })

    await renderApp()

    expect(await screen.findByText('notes.md')).toBeInTheDocument()
    expect(screen.queryByText('Welcome to YADA')).not.toBeInTheDocument()
  })

  it('shows the library, not the welcome, when it has collections but no documents', async () => {
    library({ documents: [], collections: [collection('c1', 0)] })

    await renderApp()

    expect(await screen.findByText('Collection c1')).toBeInTheDocument()
    expect(screen.queryByText('Welcome to YADA')).not.toBeInTheDocument()
  })

  it('shows the collections above the documents, each with its action beside its heading', async () => {
    library({ documents: [document('notes')], collections: [collection('c1', 1)] })

    await renderApp()

    await screen.findByText('notes.md')
    expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)).toEqual(['Collections', 'Documents'])
    const [collections, documents] = screen.getAllByRole('region')
    expect(within(collections).getByRole('button', { name: 'New collection' })).toBeInTheDocument()
    expect(within(collections).getByText('Collection c1')).toBeInTheDocument()
    expect(within(documents).getByRole('button', { name: 'Add document' })).toBeInTheDocument()
    expect(within(documents).getByText('notes.md')).toBeInTheDocument()
  })

  it('creates a collection from the revealed creator, lists it, and closes the creator', async () => {
    const state = library({ documents: [document('notes')], collections: [] })
    const user = userEvent.setup()
    await renderApp()
    await screen.findByText('notes.md')
    answerCreations(state)

    await user.click(screen.getByRole('button', { name: 'New collection' }))
    await user.keyboard('Field notes{Enter}')

    expect(await screen.findByText('Field notes')).toBeInTheDocument()
    const action = screen.getByRole('button', { name: 'New collection' })
    expect(action).toHaveAttribute('aria-expanded', 'false')
    expect(action).toHaveFocus()
    expect(screen.queryByText('Collection created successfully.')).not.toBeInTheDocument()
  })

  it('says the API cannot be reached, and never mistakes that for an empty library', async () => {
    answer(() => json({ detail: 'down for maintenance' }, 503))

    await renderApp()

    expect(await screen.findByText(/Cannot reach the YADA API: down for maintenance/)).toBeInTheDocument()
    expect(screen.queryByText('Welcome to YADA')).not.toBeInTheDocument()
  })

  it('shows a document uploaded from the welcome in the library', async () => {
    const state = library({ documents: [], collections: [] })
    const user = userEvent.setup()
    const { container } = await renderApp()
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
    const { container } = await renderApp()
    await screen.findByText('notes.md')
    answer((request, url) => {
      if (request.method === 'POST' && url.pathname === '/api/v1/documents') return json(document('new'), 201)
      return json({ detail: 'the API went away' }, 503) // every read after the upload fails
    })

    await user.click(screen.getByRole('button', { name: 'Add document' })) // the uploader is revealed in place
    await user.upload(container.querySelector<HTMLInputElement>('input[type="file"]')!, new File(['#'], 'new.md'))
    await user.click(screen.getByRole('button', { name: 'Upload' }))

    // Done: the uploader closes (a refused upload keeps it open, with the reason), though the list cannot be read again.
    const action = screen.getByRole('button', { name: 'Add document' })
    await waitFor(() => expect(action).toHaveAttribute('aria-expanded', 'false'))
    expect(screen.queryByText('new.md')).not.toBeInTheDocument()
  })

  it('follows a processing document until it is ready', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const state = library({ documents: [document('notes', { status: 'queued' })], collections: [] })
    await renderApp()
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
    await renderApp()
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

/** The fake API also creates collections. */
function answerCreations(state: { documents: Document[]; collections: Collection[] }): void {
  answer(async (request, url) => {
    if (request.method === 'POST' && url.pathname === '/api/v1/collections') {
      const { name } = (await request.json()) as { name: string }
      const created = { id: 'new', name, created_at: '2026-12-02T11:00:00Z', document_count: 0 }
      state.collections = [created, ...state.collections]
      return json(created, 201)
    }
    if (request.method === 'GET' && url.pathname === '/api/v1/documents') return json(pageFor(state.documents, url))
    if (request.method === 'GET' && url.pathname === '/api/v1/collections') return json(pageFor(state.collections, url))
    return undefined
  })
}
