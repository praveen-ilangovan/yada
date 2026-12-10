// The analysis panel in a session, as the app runs it: opened from a turn, switched, dismissed, focus returned, and
// independent of an analysis running meanwhile (whose activity keeps updating inline).
import type { Activity, Document, Investigation, Session, SessionProgress, Turn, TurnDetails, Update } from '@yada/core'
import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { answer, json, page, requests } from '@/test/api'
import { renderApp } from '@/test/render'

function investigation(status: Investigation['status'], turn = 3): Investigation {
  return {
    id: 'job-3',
    operation: 'ask',
    status,
    turn,
    question: 'And the exceptions?',
    started: true,
    unstarted_question: null,
    error: null,
    submitted_at: '2026-12-03T10:00:00Z',
    started_at: null,
    phase: null,
    finished_at: status === 'succeeded' ? '2026-12-03T10:09:00Z' : null,
    stop_requested_at: null,
  }
}

const NOTES: Document = {
  id: 'notes',
  name: 'notes.md',
  file_type: 'md',
  created_at: '2026-12-02T10:00:00Z',
  processing: { status: 'ready' },
}

function session(latest: Investigation | null): Session {
  return {
    id: 's1',
    title: 'Privacy law',
    collection_id: 'c1',
    collection_name: 'Research',
    created_at: 'then',
    last_active_at: 'now',
    investigation: latest,
  }
}

const step = (position: number, text: string): Activity => ({ position, kind: 'tool', text, failed: false, structured: null })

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
    activity: [step(number * 10, `Step of turn ${number}.`)],
    ...more,
  }
}

const STOPPED = turn(2, { state: 'paused', outcome: 'stopped', answer: null, reason: 'It was stopped on request.' })
const WARNED = turn(4, { validation: 'partially_valid', warnings: ['S9 does not refer to a presented passage.'] })

function details(number: number): TurnDetails {
  return {
    number,
    question: `Question ${number}?`,
    state: 'finished',
    outcome: 'answered',
    reason: null,
    started_at: '2026-12-03T10:00:00Z',
    last_activity_at: '2026-12-03T10:00:30Z',
    elapsed_seconds: 30,
    pauses: [],
    models: [],
    unusable_responses: 0,
    tool_calls: 1,
    failed_tool_calls: 0,
    activity: [],
    presented: [],
    sources: [],
    validation: 'valid',
    warnings: [],
    runs: [],
  }
}

/** Session s1 as the fake API serves it: its turns, its latest investigation, and its log's updates for progress. */
function served(turns: Turn[], latest: Investigation | null = null) {
  const state = { turns, investigation: latest, updates: [] as Update[], length: 100 }
  answer(async (request, url) => {
    const path = url.pathname
    if (request.method !== 'GET') return undefined
    if (path === '/api/v1/sessions') return json(page([session(state.investigation)]))
    if (path === '/api/v1/sessions/s1') return json(session(state.investigation))
    if (path === '/api/v1/sessions/s1/conversation') {
      return json({ session: session(state.investigation), turns: state.turns, cursor: state.length })
    }
    if (path === '/api/v1/sessions/s1/progress') {
      const cursor = Number(url.searchParams.get('cursor'))
      const progress: SessionProgress = {
        cursor: state.length,
        investigation: state.investigation,
        updates: state.updates.filter((u) => u.position >= cursor),
      }
      return json(progress)
    }
    if (path === '/api/v1/collections/c1') {
      return json({ id: 'c1', name: 'Research', created_at: '2026-12-02T10:00:00Z', document_count: 1, is_default: false })
    }
    if (path === '/api/v1/collections/c1/documents') return json(page([NOTES]))
    const asked = path.match(/^\/api\/v1\/sessions\/s1\/turns\/(\d+)\/details$/)
    if (asked) return json(details(Number(asked[1])))
    return undefined
  })
  return state
}

const question = (n: number) => screen.getByRole('article', { name: `Question ${n}` })
const detailsButton = (n: number) => within(question(n)).getByRole('button', { name: `Analysis details for question ${n}` })
const panel = () => screen.queryByRole('dialog')
const detailsReads = () =>
  requests.filter((r) => /\/turns\/\d+\/details$/.test(new URL(r.url).pathname)).map((r) => new URL(r.url).pathname)
const progressReads = () => requests.filter((r) => new URL(r.url).pathname.endsWith('/progress')).length
const pass = (seconds: number) => act(() => vi.advanceTimersByTimeAsync(seconds * 1000))

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
})

afterEach(() => {
  vi.useRealTimers()
})

function user() {
  return userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
}

describe('a turn’s analysis panel', () => {
  it('opens from a click on the answer, reads that turn’s details, and closes with Escape, returning focus', async () => {
    served([turn(1), STOPPED])
    await renderApp('/sessions/s1')
    const person = user()

    await person.click(await screen.findByText('Answer 1.'))

    const shown = await screen.findByRole('dialog', { name: 'Analysis of question 1' })
    expect(await within(shown).findByText('Answered')).toBeInTheDocument()
    expect(detailsReads()).toEqual(['/api/v1/sessions/s1/turns/1/details'])
    expect(question(1)).toHaveAttribute('aria-current', 'true')

    await person.keyboard('{Escape}')
    await waitFor(() => expect(panel()).toBeNull())
    expect(detailsButton(1)).toHaveFocus() // opened by a click on the answer: its details button
    expect(question(1)).not.toHaveAttribute('aria-current')
  })

  it('opens from the keyboard with the details button, and returns focus to it', async () => {
    served([turn(1), STOPPED])
    await renderApp('/sessions/s1')
    const person = user()

    ;(await screen.findAllByRole('button', { name: /Analysis details/ }))[1].focus()
    await person.keyboard('{Enter}')

    const shown = await screen.findByRole('dialog', { name: 'Analysis of question 2' })
    expect(shown).toContainElement(document.activeElement as HTMLElement)
    await person.keyboard('{Escape}')
    await waitFor(() => expect(panel()).toBeNull())
    expect(detailsButton(2)).toHaveFocus()
  })

  it('opens from a citation warning', async () => {
    served([turn(1), WARNED])
    await renderApp('/sessions/s1')

    await user().click(await screen.findByRole('button', { name: 'Some citations could not be verified.' }))

    expect(await screen.findByRole('dialog', { name: 'Analysis of question 4' })).toBeInTheDocument()
  })

  it('switches to another turn from a click on its answer or reason, without closing', async () => {
    served([turn(1), STOPPED])
    await renderApp('/sessions/s1')
    const person = user()
    await person.click(await screen.findByText('Answer 1.'))
    await screen.findByRole('dialog', { name: 'Analysis of question 1' })

    await person.click(screen.getByText('It was stopped on request.'))

    expect(await screen.findByRole('dialog', { name: 'Analysis of question 2' })).toBeInTheDocument()
    expect(screen.getAllByRole('dialog')).toHaveLength(1)
    expect(question(2)).toHaveAttribute('aria-current', 'true')
    expect(question(1)).not.toHaveAttribute('aria-current')
  })

  it('stays open beside the conversation on a click in it, and closes with its close button', async () => {
    served([turn(1)])
    await renderApp('/sessions/s1')
    const person = user()

    await person.click(await screen.findByText('Answer 1.'))
    await screen.findByRole('dialog')
    await person.click(screen.getByRole('heading', { name: 'Privacy law', level: 1 }))
    expect(panel()).not.toBeNull() // beside the conversation, which stays in use

    await person.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Close' }))
    await waitFor(() => expect(panel()).toBeNull())
  })
})

describe('the analysis panel while another turn is being analysed', () => {
  it('opens and switches between earlier turns, never the one running, which carries on and updates inline', async () => {
    const running = turn(3, { state: 'interrupted', outcome: null, answer: null, validation: null, activity: [] })
    const state = served([turn(1), STOPPED, running], investigation('running'))
    await renderApp('/sessions/s1')
    const person = user()

    // The running turn: its activity inline, and no details to open, from its question or anywhere in it.
    const third = await screen.findByRole('article', { name: 'Question 3' })
    expect(within(third).getByRole('button', { name: 'Analysing' })).toBeInTheDocument()
    expect(within(third).queryByRole('button', { name: /Analysis details/ })).toBeNull()
    await person.click(within(third).getByText('Question 3?'))
    expect(panel()).toBeNull()

    // An earlier turn's details open while it runs...
    await person.click(screen.getByText('Answer 1.'))
    await screen.findByRole('dialog', { name: 'Analysis of question 1' })
    const following = progressReads()

    // ...and the running analysis carries on: its activity updates inline beside the panel.
    state.updates = [{ position: 101, turn: 3, kind: 'activity', question: null, activity: step(101, 'Searched for “exceptions”.'), outcome: null, reason: null }]
    state.length = 102
    await pass(2)
    expect(within(question(3)).getByText('Searched for “exceptions”.')).toBeInTheDocument()
    expect(progressReads()).toBeGreaterThan(following)
    expect(screen.getByRole('dialog', { name: 'Analysis of question 1' })).toBeInTheDocument()

    // Switching to another earlier turn, and closing, leave it running too.
    await person.click(screen.getByText('It was stopped on request.'))
    await screen.findByRole('dialog', { name: 'Analysis of question 2' })
    await person.keyboard('{Escape}')
    await waitFor(() => expect(panel()).toBeNull())
    const closed = progressReads()
    state.updates = [
      ...state.updates,
      { position: 102, turn: 3, kind: 'activity', question: null, activity: step(102, 'Read page 7 of act.pdf.'), outcome: null, reason: null },
    ]
    state.length = 103
    await pass(2)
    expect(within(question(3)).getByText('Read page 7 of act.pdf.')).toBeInTheDocument()
    expect(progressReads()).toBeGreaterThan(closed)

    expect(detailsReads()).not.toContain('/api/v1/sessions/s1/turns/3/details') // never for the running turn
  })

  it('stays open on the turn it shows when the running analysis ends', async () => {
    const running = turn(3, { state: 'interrupted', outcome: null, answer: null, validation: null, activity: [] })
    const state = served([turn(1), STOPPED, running], investigation('running'))
    await renderApp('/sessions/s1')
    const person = user()
    await person.click(await screen.findByText('It was stopped on request.'))
    await screen.findByRole('dialog', { name: 'Analysis of question 2' })

    // The analysis ends: it answers, and the conversation is read again.
    state.turns = [turn(1), STOPPED, turn(3)]
    state.investigation = investigation('succeeded')
    state.updates = [{ position: 101, turn: 3, kind: 'finished', question: null, activity: null, outcome: 'answered', reason: null }]
    state.length = 102
    await pass(3)

    expect(await within(question(3)).findByText('Answer 3.')).toBeInTheDocument()
    expect(screen.getByRole('dialog', { name: 'Analysis of question 2' })).toBeInTheDocument() // neither closed nor switched
    expect(question(2)).toHaveAttribute('aria-current', 'true')
    // Now that it has ended, its own details can be opened.
    await person.click(detailsButton(3))
    expect(await screen.findByRole('dialog', { name: 'Analysis of question 3' })).toBeInTheDocument()
  })
})

describe('the session’s collection', () => {
  it('is for inspection only: its name, count and documents, each opening in the preview, and nothing that changes it', async () => {
    served([turn(1), STOPPED])
    await renderApp('/sessions/s1')
    const person = user()
    await person.click(await screen.findByRole('button', { name: 'Collection: Research' }))

    const shown = await screen.findByRole('dialog', { name: 'Collection Research' })
    expect(shown).toHaveTextContent('Research (1)')
    const opener = await within(shown).findByRole('button', { name: 'notes.md' })
    // Its actions are Close and its documents' openers: no Rename, Delete, Remove, or Manage collections.
    expect(within(shown).getAllByRole('button').map((button) => button.getAttribute('aria-label') ?? button.textContent))
      .toEqual(['Close', 'notes.md'])

    await person.click(opener)
    expect(await screen.findByRole('dialog', { name: 'notes.md' })).toBeInTheDocument()
  })


  it('opens from its pill in the navbar, in place of a turn’s details, and closes again, the session staying', async () => {
    served([turn(1), STOPPED])
    await renderApp('/sessions/s1')
    const person = user()
    const pill = await screen.findByRole('button', { name: 'Collection: Research' })
    expect(pill).toHaveAttribute('aria-expanded', 'false')

    await person.click(detailsButton(1))
    await screen.findByRole('dialog', { name: 'Analysis of question 1' })
    await person.click(pill)

    expect(await screen.findByRole('dialog', { name: 'Collection Research' })).toBeInTheDocument()
    expect(screen.queryByRole('dialog', { name: 'Analysis of question 1' })).toBeNull() // one panel at a time
    expect(pill).toHaveAttribute('aria-expanded', 'true')
    expect(question(1)).toBeInTheDocument() // still the session

    await person.keyboard('{Escape}')
    await waitFor(() => expect(panel()).toBeNull())
    expect(pill).toHaveFocus()
    expect(pill).toHaveAttribute('aria-expanded', 'false')
  })
})
