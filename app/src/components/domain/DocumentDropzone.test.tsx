import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { DocumentDropzone } from './DocumentDropzone'

const input = (container: HTMLElement) => container.querySelector<HTMLInputElement>('input[type="file"]')!

describe('DocumentDropzone', () => {
  it('uploads the files chosen by browsing, one after another, with nothing to confirm', async () => {
    const onUpload = vi.fn().mockResolvedValue(undefined)
    const { container } = render(<DocumentDropzone onUpload={onUpload} />)
    expect(screen.getByRole('button', { name: /Drop your documents here or browse files/ })).toBeInTheDocument()

    await userEvent.upload(input(container), [new File(['#'], 'a.md'), new File(['%'], 'b.pdf')])

    await waitFor(() => expect(onUpload).toHaveBeenCalledTimes(2))
    expect(onUpload.mock.calls.map(([file]) => (file as File).name)).toEqual(['a.md', 'b.pdf'])
  })

  it('uploads dropped files, refusing those it cannot read and saying which formats it reads', async () => {
    const onUpload = vi.fn().mockResolvedValue(undefined)
    render(<DocumentDropzone onUpload={onUpload} />)

    fireEvent.drop(screen.getByRole('button', { name: /Drop your documents here/ }), {
      dataTransfer: { files: [new File(['#'], 'notes.md'), new File(['x'], 'photo.png')] },
    })

    await waitFor(() => expect(onUpload).toHaveBeenCalledOnce())
    expect((onUpload.mock.calls[0][0] as File).name).toBe('notes.md')
    expect(await screen.findByRole('alert')).toHaveTextContent(/photo\.png: choose a PDF, DOCX or Markdown file/)
  })

  it('says why an upload failed', async () => {
    const onUpload = vi.fn().mockRejectedValue(new Error('the disk is full'))
    const { container } = render(<DocumentDropzone onUpload={onUpload} />)

    await userEvent.upload(input(container), new File(['#'], 'a.md'))

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('a.md: the disk is full')
    // The filename is set apart from the words around it, as an identifier.
    expect(within(alert).getByText('a.md')).toHaveClass('type-identifier')
  })

  it('hands over to onUploaded once every file is added: e.g. to close the panel it is in', async () => {
    const onUploaded = vi.fn()
    const { container } = render(<DocumentDropzone onUpload={vi.fn().mockResolvedValue(undefined)} onUploaded={onUploaded} />)

    await userEvent.upload(input(container), [new File(['#'], 'a.md'), new File(['%'], 'b.pdf')])

    await waitFor(() => expect(onUploaded).toHaveBeenCalledOnce())
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('stays, saying why, when any file was not added', async () => {
    const onUploaded = vi.fn()
    const onUpload = vi.fn().mockResolvedValue(undefined)
    render(<DocumentDropzone onUpload={onUpload} onUploaded={onUploaded} />)

    fireEvent.drop(screen.getByRole('button', { name: /Drop your documents here/ }), {
      dataTransfer: { files: [new File(['#'], 'notes.md'), new File(['x'], 'photo.png')] },
    })

    expect(await screen.findByRole('alert')).toHaveTextContent(/photo\.png/)
    expect(onUpload).toHaveBeenCalledOnce()
    expect(onUploaded).not.toHaveBeenCalled()
  })

  it('opens the file picker from anywhere in it, by click or from the keyboard', async () => {
    const { container } = render(<DocumentDropzone onUpload={vi.fn()} />)
    const picker = vi.spyOn(input(container), 'click')
    const zone = screen.getByRole('button', { name: /Drop your documents here/ })

    await userEvent.click(zone)
    zone.focus()
    await userEvent.keyboard('{Enter}')
    await userEvent.keyboard(' ')

    expect(picker).toHaveBeenCalledTimes(3)
  })
})
