import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { DocumentUploader } from './DocumentUploader'

const file = (name: string) => new File(['content'], name)

/** The hidden file input the "Choose a file from your computer…" button opens. */
function fileInput(container: HTMLElement): HTMLInputElement {
  const input = container.querySelector<HTMLInputElement>('input[type="file"]')
  if (!input) throw new Error('no file input')
  return input
}

function setup(onUpload = vi.fn(async () => {})) {
  const user = userEvent.setup({ applyAccept: false }) // the browser filters by `accept`; what is refused is tested
  const { container } = render(<DocumentUploader onUpload={onUpload} />)
  return { user, onUpload, input: fileInput(container) }
}

describe('DocumentUploader', () => {
  it('offers to select a document, and nothing else, until one is chosen', () => {
    setup()

    expect(screen.getByRole('button', { name: 'Choose a file from your computer…' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Upload' })).not.toBeInTheDocument()
  })

  it('shows the chosen file, uploads it, confirms it and returns focus to Select', async () => {
    const { user, onUpload, input } = setup()

    await user.upload(input, file('report.pdf'))
    expect(screen.getByText('report.pdf')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Upload' }))

    expect(onUpload).toHaveBeenCalledWith(expect.objectContaining({ name: 'report.pdf' }))
    expect(await screen.findByText(/Document uploaded successfully/)).toBeInTheDocument()
    expect(screen.queryByText('report.pdf')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Choose a file from your computer…' })).toHaveFocus()
  })

  it('hands over to onUploaded, when given, instead of confirming the upload itself', async () => {
    const user = userEvent.setup()
    const onUploaded = vi.fn()
    const { container } = render(<DocumentUploader onUpload={async () => {}} onUploaded={onUploaded} />)

    await user.upload(fileInput(container), file('report.pdf'))
    await user.click(screen.getByRole('button', { name: 'Upload' }))

    expect(onUploaded).toHaveBeenCalledOnce()
    expect(screen.queryByText(/Document uploaded successfully/)).not.toBeInTheDocument()
  })

  it('says Uploading… while the upload is under way', async () => {
    let finish = () => {}
    const { user, input } = setup(vi.fn(() => new Promise<void>((resolve) => (finish = resolve))))

    await user.upload(input, file('notes.md'))
    await user.click(screen.getByRole('button', { name: 'Upload' }))

    expect(screen.getByText('Uploading…')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Upload' })).not.toBeInTheDocument()
    finish()
    expect(await screen.findByText(/Document uploaded successfully/)).toBeInTheDocument()
  })

  it('keeps the file after a failed upload, says why, and puts focus on Upload to try again', async () => {
    const { user, input } = setup(vi.fn(async () => Promise.reject(new Error('the disk is full'))))

    await user.upload(input, file('notes.md'))
    await user.click(screen.getByRole('button', { name: 'Upload' }))

    expect(await screen.findByText('the disk is full')).toBeInTheDocument()
    expect(screen.getByText('notes.md')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Upload' })).toHaveFocus()
  })

  it('refuses an unsupported file and says which formats it takes', async () => {
    const { user, input, onUpload } = setup()

    await user.upload(input, file('notes.txt'))

    expect(screen.getByText('Choose a PDF, DOCX or Markdown file (.pdf, .docx, .md).')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Upload' })).not.toBeInTheDocument()
    expect(onUpload).not.toHaveBeenCalled()
  })

  it('clears the chosen file', async () => {
    const { user, input } = setup()

    await user.upload(input, file('draft.docx'))
    await user.click(screen.getByRole('button', { name: 'Clear draft.docx' }))

    expect(screen.queryByText('draft.docx')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Choose a file from your computer…' })).toHaveFocus()
  })
})
