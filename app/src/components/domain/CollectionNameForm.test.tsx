import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { CollectionNameForm } from './CollectionNameForm'

function setup(onCreate = vi.fn(async (_name: string) => {})) {
  const user = userEvent.setup()
  render(<CollectionNameForm onSubmit={onCreate} />)
  return { user, onCreate, field: screen.getByRole('textbox', { name: 'Collection name' }) }
}

describe('CollectionNameForm', () => {
  it('offers Create only once the name has at least 3 characters', async () => {
    const { user, field } = setup()

    await user.type(field, 'ab')
    expect(screen.queryByRole('button', { name: 'Create' })).not.toBeInTheDocument()
    await user.type(field, 'c')
    expect(screen.getByRole('button', { name: 'Create' })).toBeEnabled()
  })

  it('creates the collection with Enter, trimmed, confirms it and is ready for another', async () => {
    const { user, field, onCreate } = setup()

    await user.type(field, '  Field notes  {Enter}')

    expect(onCreate).toHaveBeenCalledWith('Field notes')
    expect(await screen.findByText('Collection created successfully.')).toBeInTheDocument()
    expect(field).toHaveValue('')
    expect(field).toHaveFocus()
  })

  it('starts from a name, with the action asked for, e.g. to rename a collection', async () => {
    const user = userEvent.setup()
    const onSubmit = vi.fn(async (_name: string) => {})
    render(<CollectionNameForm initialName="Research" submitLabel="Rename" busyLabel="Renaming…" onSubmit={onSubmit} />)
    const field = screen.getByRole('textbox', { name: 'Collection name' })
    expect(field).toHaveValue('Research')

    await user.clear(field)
    await user.type(field, 'Field notes')
    await user.click(screen.getByRole('button', { name: 'Rename' }))

    expect(onSubmit).toHaveBeenCalledWith('Field notes')
  })

  it('can focus its field and select the name on opening, refuse the unchanged name, and give up on Escape', async () => {
    const user = userEvent.setup()
    const onSubmit = vi.fn(async (_name: string) => {})
    const onCancel = vi.fn()
    render(<CollectionNameForm initialName="Research" submitLabel="Rename" selectOnOpen onSubmit={onSubmit} onCancel={onCancel} />)
    const field = screen.getByRole('textbox', { name: 'Collection name' })

    expect(field).toHaveFocus()
    expect([(field as HTMLTextAreaElement).selectionStart, (field as HTMLTextAreaElement).selectionEnd]).toEqual([0, 8])
    expect(screen.getByRole('button', { name: 'Rename' })).toBeDisabled()
    await user.keyboard('{End}  {Enter}') // still the same name, without its surrounding spaces
    expect(onSubmit).not.toHaveBeenCalled()
    await user.keyboard('{Escape}')
    expect(onCancel).toHaveBeenCalledOnce()
  })

  it('hands over to onDone, when given, instead of confirming the creation itself', async () => {
    const onCreated = vi.fn()
    render(<CollectionNameForm onSubmit={async () => {}} onDone={onCreated} />)

    await userEvent.type(screen.getByRole('textbox', { name: 'Collection name' }), 'Field notes{Enter}')

    expect(onCreated).toHaveBeenCalledOnce()
    expect(screen.queryByText('Collection created successfully.')).not.toBeInTheDocument()
  })

  it('keeps the name after a failed creation and says why', async () => {
    const { user, field } = setup(vi.fn(async () => Promise.reject(new Error('the API is not running'))))

    await user.type(field, 'Research')
    await user.click(screen.getByRole('button', { name: 'Create' }))

    expect(await screen.findByText('the API is not running')).toBeInTheDocument()
    expect(field).toHaveValue('Research')
    expect(screen.getByRole('button', { name: 'Create' })).toHaveFocus()
  })

  it('counts characters near the limit and refuses a name over it', async () => {
    const { user, field } = setup()

    await user.click(field)
    await user.paste('x'.repeat(80))
    expect(screen.queryByText(/\/100/)).not.toBeInTheDocument()
    await user.paste('x'.repeat(21))

    expect(screen.getByText('101/100 · 1 over the limit')).toBeInTheDocument()
    expect(field).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByRole('button', { name: 'Create' })).toBeDisabled()
  })

  it('turns pasted line breaks into spaces: a name is one line', async () => {
    const { user, field } = setup()

    await user.click(field)
    await user.paste('Market\nresearch')

    expect(field).toHaveValue('Market research')
  })

  it('clears the name', async () => {
    const { user, field } = setup()

    await user.type(field, 'Research')
    await user.click(screen.getByRole('button', { name: 'Clear the name' }))

    expect(field).toHaveValue('')
    expect(field).toHaveFocus()
  })
})
