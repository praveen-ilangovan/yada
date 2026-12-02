import type { Document } from '@yada/core'
import { act, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { answer, json, page, pageFor } from '@/test/api'
import { renderApp } from '@/test/render'

const NOTES: Document = {
  id: 'notes',
  name: 'notes.md',
  file_type: 'md',
  created_at: '2026-12-02T10:00:00Z',
  processing: { status: 'ready' },
}

/** A library of one Markdown document. */
function library() {
  answer((_request, url) => {
    if (url.pathname === '/api/v1/documents') return json(pageFor([NOTES], url))
    if (url.pathname === '/api/v1/collections') return json(page([]))
    return undefined
  })
}

describe('the routes', () => {
  it('show the Library at /, inside the shell every view shares', async () => {
    library()

    await renderApp('/')

    expect(within(screen.getByRole('banner')).getByRole('img', { name: 'γada' })).toBeInTheDocument()
    expect(await screen.findByText('notes.md')).toBeInTheDocument()
  })

  it('keep the shell for a path that is not a view, say the page was not found, and lead back to the Library', async () => {
    library()
    const user = userEvent.setup()
    const { router } = await renderApp('/nowhere')

    expect(screen.getByRole('banner')).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
    expect(screen.queryByText('notes.md')).not.toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: 'Back to the Library' }))

    expect(await screen.findByText('notes.md')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/')
  })

  it('open a document in the shared preview, and close it back to the document', async () => {
    library()
    const user = userEvent.setup()
    await renderApp('/')

    const opener = await screen.findByRole('button', { name: 'notes.md' })
    await user.click(opener)
    expect(await screen.findByRole('dialog', { name: 'notes.md' })).toBeInTheDocument() // over the view
    await user.keyboard('{Escape}')

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(opener).toHaveFocus()
  })

  it('keep what has been read across navigation: coming back shows it at once', async () => {
    library()
    const { router } = await renderApp('/')
    await screen.findByText('notes.md')

    await act(() => router.navigate({ to: '/nowhere' as '/' }))
    expect(screen.queryByText('notes.md')).not.toBeInTheDocument()
    answer(() => new Promise<Response>(() => {})) // from now on the API never answers
    await act(() => router.navigate({ to: '/' }))

    expect(screen.getByText('notes.md')).toBeInTheDocument() // from the cache, not a new read
  })
})
