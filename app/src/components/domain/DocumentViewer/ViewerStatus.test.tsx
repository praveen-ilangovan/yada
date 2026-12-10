// A document that cannot be shown says so by its name, in the same words for every format, telling a missing original
// file from a deleted document only when asked whether the document is still there, and any other failure as it is.
import { ApiError } from '@yada/core'
import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { DocumentViewer } from './DocumentViewer'
import { viewerFailure } from './viewerFailure'

afterEach(() => vi.unstubAllGlobals())

function serves(status: number, body: unknown = { detail: 'the original file of document "d1" is missing' }) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status })))
}

function view(whyNotFound?: () => Promise<'file-missing' | 'document-deleted' | null>) {
  render(<DocumentViewer source="/api/v1/documents/d1/file" format="md" name="notes.md" whyNotFound={whyNotFound} />)
  return screen.findByRole('alert')
}

describe('a document that cannot be shown', () => {
  it('says its original file is missing when its document is still there', async () => {
    serves(404)
    const alert = await view(async () => 'file-missing')
    await waitFor(() => expect(alert).toHaveTextContent('notes.md cannot be shown: its original file is missing.'))
  })

  it('says the document no longer exists when it is gone', async () => {
    serves(404)
    const alert = await view(async () => 'document-deleted')
    await waitFor(() => expect(alert).toHaveTextContent('notes.md cannot be shown: the document no longer exists.'))
  })

  it('says only that its file cannot be found when why cannot be told', async () => {
    serves(404)
    const alert = await view(async () => null)
    await waitFor(() => expect(alert).toHaveTextContent('notes.md cannot be shown: its file cannot be found.'))
    expect(await screen.findByRole('alert')).not.toHaveTextContent(/missing|no longer/)
  })

  it('gives any other failure as it is, never as a missing file', async () => {
    serves(500, { detail: 'storage is unavailable' })
    const alert = await view(async () => 'file-missing')
    await waitFor(() => expect(alert).toHaveTextContent('notes.md cannot be shown: storage is unavailable.'))
  })
})

describe('a failure to read a file', () => {
  it('is classified by its status, whichever renderer read it', () => {
    expect(viewerFailure(new ApiError(404, 'whatever it says'))).toEqual({ kind: 'file-not-found' })
    expect(viewerFailure({ status: 404 })).toEqual({ kind: 'file-not-found' }) // PDF.js reports the status alone
    expect(viewerFailure({ status: 500 })).toEqual({ kind: 'failed', message: 'the file could not be read (500)' })
    expect(viewerFailure(new Error('network down'))).toEqual({ kind: 'failed', message: 'network down' })
  })
})
