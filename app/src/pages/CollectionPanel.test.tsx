import type { Collection, Document } from '@yada/core'
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { answer, json, pageFor } from '@/test/api'
import { renderApp } from '@/test/render'

function document(id: string): Document {
  return { id, name: `${id}.md`, file_type: 'md', created_at: '2026-12-02T10:00:00Z', processing: { status: 'ready' } }
}

/**
 * A library served by the fake API: its documents, and its collections with their members (by document ID). It
 * renames and deletes collections, and takes documents out of them, as the API does, keeping their counts.
 */
function library(documents: Document[], members: Record<string, string[]>) {
  const state = {
    names: Object.fromEntries(Object.keys(members).map((id) => [id, `Collection ${id}`])),
    members,
    refuseDelete: null as string | null,
  }
  const collection = (id: string): Collection => ({
    id,
    name: state.names[id],
    created_at: '2026-12-02T10:00:00Z',
    document_count: state.members[id].length,
    is_default: false,
  })
  answer(async (request, url) => {
    const path = url.pathname
    if (request.method === 'GET' && path === '/api/v1/documents') return json(pageFor(documents, url))
    if (request.method === 'GET' && path === '/api/v1/collections')
      return json(pageFor(Object.keys(state.members).map(collection), url))
    const one = path.match(/^\/api\/v1\/collections\/([^/]+)$/)
    if (request.method === 'PATCH' && one) {
      state.names[one[1]] = ((await request.json()) as { name: string }).name
      return json(collection(one[1]))
    }
    if (request.method === 'DELETE' && one) {
      if (state.refuseDelete) return json({ detail: state.refuseDelete }, 409)
      delete state.members[one[1]]
      return new Response(null, { status: 204 })
    }
    const of = path.match(/^\/api\/v1\/collections\/([^/]+)\/documents$/)
    if (request.method === 'GET' && of) {
      return json(pageFor(documents.filter((d) => state.members[of[1]].includes(d.id)), url))
    }
    const out = path.match(/^\/api\/v1\/collections\/([^/]+)\/documents\/([^/]+)$/)
    if (request.method === 'DELETE' && out) {
      state.members[out[1]] = state.members[out[1]].filter((id) => id !== out[2])
      return new Response(null, { status: 204 })
    }
    return undefined
  })
  return state
}

const collections = () => within(screen.getByRole('region', { name: 'Collections' }))
/** The open collection's panel. */
const dialog = () => within(screen.getByRole('dialog'))

afterEach(() => vi.restoreAllMocks())

describe('a collection, opened from its card in its panel', () => {
  it('opens in the panel with its documents, beside the view it stays in, and closes with Escape', async () => {
    library([document('notes'), document('report'), document('other')], { research: ['notes', 'report'] })
    const user = userEvent.setup()
    const { router } = await renderApp()
    const card = await screen.findByRole('button', { name: 'Collection research' })

    await user.click(card)

    expect(await screen.findByRole('dialog')).toHaveTextContent('Collection research (2)')
    await waitFor(() =>
      expect(dialog().getAllByRole('button', { name: /\.md$/ }).map((b) => b.textContent)).toEqual([
        'notes.md',
        'report.md',
      ]),
    )
    expect(router.state.location.pathname).toBe('/')
    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(card).toHaveFocus() // back to what opened it
  })

  it('switches to another collection when it is clicked, marking the one open', async () => {
    library([document('notes')], { research: ['notes'], other: [] })
    const user = userEvent.setup()
    await renderApp()
    await user.click(await screen.findByRole('button', { name: 'Collection research' }))
    expect(await screen.findByRole('dialog')).toHaveTextContent('Collection research (1)')
    expect(screen.getByRole('button', { name: 'Collection research' })).toHaveAttribute('aria-current', 'true')

    await user.click(screen.getByRole('button', { name: 'Collection other' }))

    expect(await screen.findByRole('dialog')).toHaveTextContent('Collection other (0)')
    expect(screen.getByRole('button', { name: 'Collection other' })).toHaveAttribute('aria-current', 'true')
    expect(screen.getByRole('button', { name: 'Collection research' })).not.toHaveAttribute('aria-current')
  })

  it('says when the collection is empty, and closes from Close', async () => {
    library([], { research: [] })
    const user = userEvent.setup()
    await renderApp()
    await user.click(await screen.findByRole('button', { name: 'Collection research' }))

    expect(await dialog().findByText('No documents in this collection yet.')).toBeInTheDocument()
    await user.click(dialog().getByRole('button', { name: 'Close' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('takes a document out of the collection only: it stays in the Library, and the counts follow', async () => {
    const state = library([document('notes'), document('report')], { research: ['notes', 'report'] })
    const user = userEvent.setup()
    await renderApp()
    await user.click(await screen.findByRole('button', { name: 'Collection research' }))
    const row = (await dialog().findByRole('button', { name: 'notes.md' })).closest('li') as HTMLElement

    await user.click(within(row).getByRole('button', { name: 'Remove from collection' }))

    await waitFor(() => expect(dialog().queryByRole('button', { name: 'notes.md' })).not.toBeInTheDocument())
    expect(state.members.research).toEqual(['report'])
    expect(await screen.findByRole('dialog')).toHaveTextContent('Collection research (1)')
    expect(within(screen.getByRole('region', { name: 'Documents', hidden: true })).getByText('notes.md')).toBeInTheDocument()
  })

  it('is renamed in place from its header', async () => {
    library([], { research: [] })
    const user = userEvent.setup()
    await renderApp()
    await user.click(await screen.findByRole('button', { name: 'Collection research' }))
    await user.click(await dialog().findByRole('button', { name: 'Rename collection' }))

    const field = dialog().getByRole('textbox')
    await user.clear(field)
    await user.type(field, 'Field notes{Enter}')

    expect(await screen.findByRole('dialog')).toHaveTextContent('Field notes (0)')
  })

  it('is deleted from its header once confirmed, closing, and says why when it cannot be', async () => {
    const state = library([], { research: [], kept: [] })
    const user = userEvent.setup()
    const confirm = vi.spyOn(window, 'confirm')
    await renderApp()
    await user.click(await screen.findByRole('button', { name: 'Collection research' }))
    const deleteButton = () => dialog().getByRole('button', { name: 'Delete collection' })

    confirm.mockReturnValueOnce(false)
    await user.click(await dialog().findByRole('button', { name: 'Delete collection' }))
    expect(state.members).toHaveProperty('research') // not confirmed: kept

    state.refuseDelete = 'the collection has investigation sessions'
    confirm.mockReturnValueOnce(true)
    await user.click(deleteButton())
    expect(await dialog().findByRole('alert')).toHaveTextContent('investigation sessions')

    state.refuseDelete = null
    confirm.mockReturnValueOnce(true)
    await user.click(deleteButton())
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    await waitFor(() =>
      expect(collections().queryByRole('button', { name: 'Collection research' })).not.toBeInTheDocument(),
    )
    expect(collections().getByRole('button', { name: 'Collection kept' })).toBeInTheDocument()
  })
})
