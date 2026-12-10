import type { Document, Processing } from '@yada/core'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { DocumentItem } from './DocumentItem'

function document(processing: Processing): Document {
  return { id: 'd1', name: 'report.pdf', file_type: 'pdf', created_at: '2026-12-02T10:00:00Z', processing }
}

const READY = document({ status: 'ready' })
const QUEUED = document({ status: 'queued' })
const RUNNING = document({
  status: 'running',
  progress: { stage: 'analyse_layout', done: 3, total: 12, finished: false },
})
const FAILED = document({ status: 'failed', error: 'the model crashed' })

function actions(item: Document) {
  const callbacks = { onRetry: vi.fn(), onDelete: vi.fn(), onOpen: vi.fn() }
  render(<DocumentItem document={item} {...callbacks} />)
  return callbacks
}

describe('DocumentItem', () => {
  it('shows a ready document with the day it was added, and no status', () => {
    actions(READY)

    expect(screen.getByText(/^Added /)).toBeInTheDocument()
    expect(screen.queryByRole('img')).not.toBeInTheDocument()
  })

  it('shows where processing is', () => {
    actions(RUNNING)

    expect(screen.getByText('Analysing layout · 3 of 12 pages')).toBeInTheDocument()
    expect(screen.getByRole('progressbar', { name: 'Processing report.pdf' })).toBeInTheDocument()
  })

  it('shows a queued document as waiting', () => {
    actions(QUEUED)

    expect(screen.getByText('Waiting to be processed')).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Waiting to be processed' })).toBeInTheDocument()
  })

  it('shows why processing failed, and offers Retry', async () => {
    const { onRetry } = actions(FAILED)

    expect(screen.getByText('The model crashed')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(onRetry).toHaveBeenCalledWith(FAILED)
  })

  it.each([
    ['ready', READY, true, false],
    ['queued', QUEUED, true, false],
    ['running', RUNNING, false, false],
    ['failed', FAILED, true, true],
  ])('offers the actions a %s document allows', (_status, item, canDelete, canRetry) => {
    actions(item)

    expect(screen.queryByRole('button', { name: 'Delete' }) !== null).toBe(canDelete)
    expect(screen.queryByRole('button', { name: 'Retry' }) !== null).toBe(canRetry)
  })

  it('is opened by its name, and only when it can be', async () => {
    const { onOpen } = actions(READY)

    await userEvent.click(screen.getByRole('button', { name: 'report.pdf' }))
    expect(onOpen).toHaveBeenCalledWith(READY)
  })

  it('is plain text without onOpen', () => {
    render(<DocumentItem document={READY} />)

    expect(screen.queryByRole('button', { name: 'report.pdf' })).not.toBeInTheDocument()
    expect(screen.getByText('report.pdf')).toBeInTheDocument()
  })
})
