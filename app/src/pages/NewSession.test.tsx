import type { Collection, Document, Processing, Session } from '@yada/core'
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { answer, json, pageFor, requests } from '@/test/api'
import { renderApp } from '@/test/render'

function document(id: string, processing: Processing = { status: 'ready' }): Document {
  return { id, name: `${id}.md`, file_type: 'md', created_at: '2026-12-02T10:00:00Z', processing }
}

function collection(id: string, count: number): Collection {
  return { id, name: `Collection ${id}`, created_at: '2026-12-02T10:00:00Z', document_count: count, is_default: false }
}

/** The library's default collection, which every document joins as it becomes ready. */
function allDocs(count: number): Collection {
  return { id: 'all', name: 'All docs', created_at: '2026-12-01T10:00:00Z', document_count: count, is_default: true }
}

/**
 * A library served by the fake API: its documents and collections, the collections a session can analyse (those with
 * documents, `?eligible=true`), each collection's documents, and creating a session.
 */
function library(documents: Document[], collections: Collection[]) {
  answer(async (request, url) => {
    const path = url.pathname
    if (request.method === 'GET' && path === '/api/v1/documents') return json(pageFor(documents, url))
    if (request.method === 'GET' && path === '/api/v1/collections') {
      const eligible = url.searchParams.get('eligible') === 'true'
      return json(pageFor(eligible ? collections.filter((c) => c.document_count > 0) : collections, url))
    }
    if (request.method === 'GET' && /^\/api\/v1\/collections\/[^/]+\/documents$/.test(path)) {
      return json(pageFor(documents.filter((d) => d.processing.status === 'ready'), url))
    }
    if (request.method === 'GET' && path === '/api/v1/sessions') return json(pageFor([], url))
    if (request.method === 'POST' && path === '/api/v1/sessions') {
      const { collection_id } = await request.clone().json()
      const created: Session = {
        id: 's-new',
        title: 'Session 1',
        collection_id,
        collection_name: `Collection ${collection_id}`,
        created_at: 'now',
        last_active_at: 'now',
        investigation: null,
      }
      return json(created, 201)
    }
    if (request.method === 'GET' && path === '/api/v1/sessions/s-new/conversation') {
      return json({ session: { id: 's-new', title: 'Session 1' }, turns: [], cursor: 0 })
    }
    return undefined
  })
}

const created = () => requests.filter((r) => r.method === 'POST' && new URL(r.url).pathname === '/api/v1/sessions')

describe('New session', () => {
  it('is the Library workspace, titled New session, guiding to a collection when one can be analysed', async () => {
    library([document('notes')], [collection('c1', 1)])
    await renderApp('/sessions/new')

    expect(await screen.findByText('Select a collection to start your analysis.')).toBeInTheDocument()
    expect(within(screen.getByRole('banner')).getByRole('heading', { level: 1, name: 'New session' })).toBeInTheDocument()
    expect(screen.getByRole('region', { name: 'Documents' })).toBeInTheDocument() // the Library's documents, too
  })

  it('starts an analysis only from Start analysis, and opens the session', async () => {
    library([document('notes')], [collection('c1', 1)])
    const user = userEvent.setup()
    const { router } = await renderApp('/sessions/new')

    await user.click(await screen.findByRole('button', { name: 'Collection c1' }))
    const panel = within(await screen.findByRole('dialog'))
    expect(created()).toHaveLength(0) // selecting it creates nothing
    await user.click(panel.getByRole('button', { name: 'Start analysis' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/sessions/s-new'))
    expect(await created()[0].clone().json()).toEqual({ collection_id: 'c1' })
  })

  it('says why an empty collection cannot be analysed', async () => {
    library([document('notes')], [collection('c1', 1), collection('c2', 0)])
    const user = userEvent.setup()
    await renderApp('/sessions/new')

    await user.click(await screen.findByRole('button', { name: 'Collection c2' }))

    const start = within(await screen.findByRole('dialog')).getByRole('button', { name: 'Start analysis' })
    expect(start).toBeDisabled()
    expect(start).toHaveAccessibleDescription(/no documents yet/)
  })

  it('starts the first analysis from the default collection, which cannot be deleted', async () => {
    library([document('notes')], [allDocs(1)])
    const user = userEvent.setup()
    const { router } = await renderApp('/sessions/new')

    await user.click(await screen.findByRole('button', { name: 'All docs' }))
    const panel = within(await screen.findByRole('dialog'))
    expect(panel.getByRole('button', { name: 'Rename collection' })).toBeInTheDocument()
    expect(panel.queryByRole('button', { name: 'Delete collection' })).not.toBeInTheDocument()
    await user.click(panel.getByRole('button', { name: 'Start analysis' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/sessions/s-new'))
    expect(await created()[0].clone().json()).toEqual({ collection_id: 'all' })
  })

  it('says documents join the default collection once ready, while they are processed', async () => {
    library([document('draft', { status: 'running', progress: null })], [allDocs(0)])
    await renderApp('/sessions/new')

    expect(await screen.findByText('Add documents to a collection to start your analysis.')).toBeInTheDocument()
    expect(screen.getByText(/join your default collection as soon as they are ready/)).toBeInTheDocument()
  })

  it('guides to adding documents when every collection is empty, saying why', async () => {
    library([document('notes')], [allDocs(0), collection('c1', 0)]) // its document taken out of the default
    await renderApp('/sessions/new')

    expect(await screen.findByText('Add documents to a collection to start your analysis.')).toBeInTheDocument()
    expect(screen.getByText(/add ready documents to one with Manage collections/)).toBeInTheDocument()
  })

  it('invites the first analysis in an empty library, its empty default collection notwithstanding', async () => {
    library([], [allDocs(0)])
    await renderApp('/sessions/new')

    expect(await screen.findByRole('heading', { name: 'Start your first analysis' })).toBeInTheDocument()
    expect(
      screen.getByText("Add documents to get started. They'll automatically be added to your default collection."),
    ).toBeInTheDocument()
  })
})
