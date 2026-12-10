import type { Conversation as ConversationData, Investigation, Source, Turn } from '@yada/core'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Conversation } from './Conversation'

function investigation(more: Partial<Investigation> = {}): Investigation {
  return {
    id: 'job-1',
    operation: 'ask',
    status: 'succeeded',
    turn: 1,
    question: 'Why?',
    started: true,
    unstarted_question: null,
    error: null,
    submitted_at: 'then',
    started_at: null,
    phase: null,
    finished_at: 'now',
    stop_requested_at: null,
    ...more,
  }
}

function source(key: string, document: string | null, pages: number[] = []): Source {
  return {
    key,
    entity: 'block',
    id: `block-${key}`,
    available: document !== null,
    document_id: document,
    document_name: document && `${document}.pdf`,
    block_ids: [],
    unit_id: null,
    pages,
    section: null,
    document_file_type: 'pdf',
    section_path: [],
  }
}

function turn(number: number, more: Partial<Turn> = {}): Turn {
  return {
    number,
    question: `Question ${number}?`,
    state: 'finished',
    outcome: 'answered',
    reason: null,
    answer: `Answer ${number}.`,
    citations: [],
    sources: [],
    validation: 'valid',
    warnings: [],
    activity: [{ position: 2, kind: 'tool', text: 'Searched the collection for “why”.', failed: false, structured: null }],
    ...more,
  }
}

function show(turns: Turn[], latest: Investigation | null = investigation(), selectedTurn: number | null = null) {
  const onOpenDetails = vi.fn()
  const conversation: ConversationData = {
    session: {
      id: 's1',
      title: 'Session 1',
      collection_id: 'c1',
      collection_name: 'Research',
      created_at: 'then',
      last_active_at: 'now',
      investigation: latest,
    },
    turns,
    cursor: 10,
  }
  render(<Conversation conversation={conversation} selectedTurn={selectedTurn} onOpenDetails={onOpenDetails} />)
  return onOpenDetails
}

const question = (n: number) => screen.getByRole('article', { name: `Question ${n}` })

describe('a conversation', () => {
  it('shows an answered turn as its question and its Markdown answer only: its activity and sources are in its details', () => {
    show([
      turn(1, {
        answer: '## Findings\n\n- It protects **privacy** [S1].\n- It limits use [S2].',
        sources: [source('S1', 'act', [4]), source('S2', null)],
      }),
    ])

    const first = question(1)
    expect(within(first).getByText('Question 1?')).toBeInTheDocument()
    expect(within(first).getByRole('heading', { name: 'Findings' })).toBeInTheDocument() // Markdown
    expect(within(first).getByText(/\[S1\]/)).toBeInTheDocument() // its inline citations stay
    expect(within(first).queryByRole('region', { name: 'Sources' })).toBeNull()
    expect(within(first).queryByText('Searched the collection for “why”.')).toBeNull()
    expect(within(first).queryByRole('button', { name: /Activity/ })).toBeNull()
    expect(within(first).getByRole('button', { name: 'Analysis details for question 1' })).toBeInTheDocument()
  })

  it('keeps each citation range in an answer on one line, lets grouped citations wrap, and changes none of its text', () => {
    const answer = 'It fell [S1–S4], then [S5, S9]; see S3-5, (S6 — S7) and [S11–S12]. `S1-S2` is code.'
    show([turn(1, { answer })])

    const kept = [...question(1).querySelectorAll('.type-reading .whitespace-nowrap')].map((element) => element.textContent)
    expect(kept).toEqual(['S1–S4', 'S3-5', 'S6 — S7', 'S11–S12']) // every dash; a group is not one unit; code is left
    expect(within(question(1)).getByText(/^It fell/).textContent).toBe(answer.replace(/`/g, '')) // the model's text
  })

  it('asks for a turn’s details from a click on its answer, or on its details button', async () => {
    const onOpenDetails = show([turn(1), turn(2)])
    const user = userEvent.setup()

    await user.click(within(question(2)).getByText('Answer 2.'))
    expect(onOpenDetails).toHaveBeenLastCalledWith(2)
    await user.click(within(question(1)).getByRole('button', { name: 'Analysis details for question 1' }))
    expect(onOpenDetails).toHaveBeenLastCalledWith(1)

    within(question(2)).getByRole('button', { name: 'Analysis details for question 2' }).focus()
    await user.keyboard('{Enter}')
    expect(onOpenDetails).toHaveBeenLastCalledWith(2)
  })

  it('does not ask for details from a click on a link in the answer, or one that ends a selection of its text', async () => {
    const onOpenDetails = show([turn(1, { answer: 'See [the act](https://example.org/act).' })])
    const user = userEvent.setup()

    await user.click(within(question(1)).getByRole('link', { name: 'the act' }))
    const text = within(question(1)).getByText(/See/)
    await user.pointer([{ target: text, offset: 0, keys: '[MouseLeft>]' }, { offset: 3 }, { keys: '[/MouseLeft]' }])

    expect(globalThis.getSelection()?.toString()).toBe('See')
    expect(onOpenDetails).not.toHaveBeenCalled()
  })

  it('shows the turn being analysed with its activity inline, and no details to open', async () => {
    const running = turn(2, { state: 'interrupted', outcome: null, answer: null, reason: 'It stopped before…' })
    const onOpenDetails = show([turn(1), running], investigation({ status: 'running', turn: 2 }))
    const user = userEvent.setup()

    const second = question(2)
    expect(within(second).getByRole('button', { name: 'Analysing · 1 step' })).toHaveAttribute('aria-expanded', 'true')
    expect(within(second).getByText('Searched the collection for “why”.')).toBeVisible()
    expect(within(second).getByRole('progressbar', { name: 'Analysing' })).toBeInTheDocument()
    expect(within(second).queryByText('It stopped before…')).toBeNull()
    expect(within(second).queryByRole('button', { name: /Analysis details/ })).toBeNull()

    await user.click(within(second).getByText('Question 2?'))
    expect(onOpenDetails).not.toHaveBeenCalled()
    // the turns before it still have theirs
    expect(within(question(1)).getByRole('button', { name: 'Analysis details for question 1' })).toBeInTheDocument()
  })

  it('says why a turn paused, stopped or was interrupted, in place of an answer, and opens its details from that', async () => {
    const onOpenDetails = show(
      [
        turn(1, { state: 'paused', outcome: 'stopped', answer: null, reason: 'It was stopped on request.' }),
        turn(2, { state: 'interrupted', outcome: null, answer: null, reason: 'It stopped before it finished.' }),
      ],
      investigation({ status: 'failed', turn: 2 }),
    )

    expect(within(question(1)).getByText('It was stopped on request.')).toBeInTheDocument()
    await userEvent.setup().click(within(question(2)).getByText('It stopped before it finished.'))
    expect(onOpenDetails).toHaveBeenCalledWith(2)
  })

  it.each([
    ['partially_valid' as const, 'Some citations could not be verified.'],
    ['unverifiable' as const, 'The citations could not be verified.'],
  ])('warns quietly when citations are %s, and the warning opens the details', async (validation, warning) => {
    const onOpenDetails = show([turn(1, { validation, warnings: ['S9 was never shown.'] })])

    await userEvent.setup().click(within(question(1)).getByRole('button', { name: warning }))

    expect(onOpenDetails).toHaveBeenCalledWith(1)
    expect(within(question(1)).queryByText('S9 was never shown.')).toBeNull() // the warnings are in the details
  })

  it('does not warn when every citation resolves', () => {
    show([turn(1, { validation: 'valid' })])

    expect(within(question(1)).queryByText(/could not be verified/)).toBeNull()
  })

  it('marks the turn whose details are showing', () => {
    show([turn(1), turn(2)], investigation(), 2)

    expect(question(2)).toHaveAttribute('aria-current', 'true')
    expect(question(1)).not.toHaveAttribute('aria-current')
  })

  it.each([
    [{ status: 'queued' as const }, 'Waiting to start…'],
    [{ status: 'running' as const }, 'Starting…'],
    [{ status: 'cancelled' as const }, 'Stopped before it started.'],
    [{ status: 'failed' as const, error: 'the provider is unreachable' }, 'It did not start: the provider is unreachable'],
  ])('shows a question with no turn yet, and what became of it (%o)', (state, note) => {
    show([turn(1)], investigation({ ...state, turn: 2, started: false, unstarted_question: 'And then?' }))

    expect(screen.getByText('And then?')).toBeInTheDocument()
    expect(screen.getByText(note)).toBeInTheDocument()
    expect(screen.queryByRole('article', { name: 'Question 2' })).toBeNull()
  })
})
