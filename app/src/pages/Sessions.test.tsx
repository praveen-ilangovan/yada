import type { Collection, Investigation, Session, Turn } from '@yada/core'
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { answer, json, pageFor, requests } from '@/test/api'
import { renderApp } from '@/test/render'

const RESEARCH: Collection = { id: 'c1', name: 'Research', created_at: 'then', document_count: 2 }

function session(id: string, title: string, investigation: Investigation | null = null): Session {
  return {
    id,
    title,
    collection_id: 'c1',
    collection_name: 'Research',
    created_at: 'then',
    last_active_at: 'now',
    investigation,
  }
}

const RUNNING: Investigation = {
  id: 'job-1',
  operation: 'ask',
  status: 'running',
  turn: 1,
  question: 'Why?',
  started: true,
  unstarted_question: null,
  error: null,
  submitted_at: 'now',
  finished_at: null,
  stop_requested_at: null,
}

/** Sessions and eligible collections served by the fake API, which a test may change, as the API would. */
function served(sessions: Session[], eligible: Collection[] = [RESEARCH]) {
  const state = {
    sessions,
    eligible,
    refuseDelete: null as string | null,
    turns: {} as Record<string, Turn[]>,
    unreadable: new Set<string>(),
  }
  answer(async (request, url) => {
    const path = url.pathname
    const read = path.match(/^\/api\/v1\/sessions\/([^/]+)\/conversation$/)
    if (read && request.method === 'GET') {
      const found = state.sessions.find((s) => s.id === read[1])
      if (!found) return json({ detail: 'no session' }, 404)
      if (state.unreadable.has(found.id)) return json({ detail: 'recorded by an earlier version of YADA' }, 409)
      return json({ session: found, turns: state.turns[found.id] ?? [], cursor: 0 })
    }
    if (request.method === 'GET' && path === '/api/v1/sessions') return json(pageFor(state.sessions, url))
    if (request.method === 'POST' && path === '/api/v1/sessions') {
      const created = session('s-new', `Session ${state.sessions.length + 1}`)
      state.sessions = [created, ...state.sessions]
      return json(created, 201)
    }
    const one = path.match(/^\/api\/v1\/sessions\/([^/]+)$/)
    const found = one && state.sessions.find((s) => s.id === one[1])
    if (one && request.method === 'GET') return found ? json(found) : json({ detail: 'no session' }, 404)
    if (one && request.method === 'PATCH' && found) {
      const { title } = await request.clone().json()
      if (title.trim().length < 3) return json({ detail: 'a session title needs at least 3 characters' }, 422)
      state.sessions = state.sessions.map((s) => (s.id === found.id ? { ...s, title } : s))
      return json({ ...found, title })
    }
    if (one && request.method === 'DELETE' && found) {
      if (state.refuseDelete) return json({ detail: state.refuseDelete }, 409)
      state.sessions = state.sessions.filter((s) => s.id !== found.id)
      return new Response(null, { status: 204 })
    }
    if (request.method === 'GET' && path === '/api/v1/collections') return json(pageFor(state.eligible, url))
    return undefined
  })
  return state
}

const sidebar = () => screen.getByRole('navigation', { name: 'Application' })
const recents = () => within(sidebar()).queryAllByRole('link').filter((link) => link.textContent !== 'Library')

afterEach(() => vi.restoreAllMocks())

describe('Recents', () => {
  it('lists the sessions most recently active first, each opening its session, the one shown marked current', async () => {
    served([session('s2', 'Privacy law'), session('s1', 'Session 1', RUNNING)])
    const user = userEvent.setup()
    const { router } = await renderApp('/sessions/s1')

    await waitFor(() => expect(recents().map((link) => link.textContent)).toEqual(['Privacy law', 'Session 1']))
    const [privacy, first] = recents()
    expect(first).toHaveAttribute('aria-current', 'page')
    expect(privacy).not.toHaveAttribute('aria-current')
    expect(within(first).getByRole('progressbar', { name: 'Being analysed' })).toBeInTheDocument()
    expect(within(privacy).queryByRole('progressbar')).toBeNull()
    expect(await screen.findByRole('heading', { name: 'Session 1', level: 1 })).toBeInTheDocument()

    await user.click(privacy)

    await waitFor(() => expect(router.state.location.pathname).toBe('/sessions/s2'))
    expect(await screen.findByRole('heading', { name: 'Privacy law', level: 1 })).toBeInTheDocument()
  })

  it('renames a session in place: Enter renames, Escape gives up, a refused title keeps the field', async () => {
    served([session('s1', 'Session 1')])
    const user = userEvent.setup()
    await renderApp('/sessions/s1')
    await waitFor(() => expect(recents()).toHaveLength(1))

    await user.click(within(sidebar()).getByRole('button', { name: 'Actions for Session 1' }))
    await user.click(await screen.findByRole('menuitem', { name: 'Rename' }))
    const field = await within(sidebar()).findByRole('textbox', { name: 'Session title' })
    expect(field).toHaveFocus()
    await user.keyboard('ab{Enter}') // replaces the selected title
    expect(await within(sidebar()).findByRole('alert')).toHaveTextContent('A title has 3 to 100 characters.')

    await user.keyboard('{Escape}')
    expect(within(sidebar()).queryByRole('textbox')).toBeNull()
    expect(recents().map((link) => link.textContent)).toEqual(['Session 1'])

    await user.click(within(sidebar()).getByRole('button', { name: 'Actions for Session 1' }))
    await user.click(await screen.findByRole('menuitem', { name: 'Rename' }))
    await user.keyboard('Privacy law{Enter}')

    await waitFor(() => expect(recents().map((link) => link.textContent)).toEqual(['Privacy law']))
    expect(await screen.findByRole('heading', { name: 'Privacy law', level: 1 })).toBeInTheDocument()
    const patch = requests.find((r) => r.method === 'PATCH')!
    expect(await patch.clone().json()).toEqual({ title: 'Privacy law' })
  })

  it('deletes a session once confirmed, leading to New session if it was shown; not while it is investigated', async () => {
    const state = served([session('s2', 'Privacy law'), session('s1', 'Session 1'), session('s3', 'Busy', RUNNING)])
    const confirm = vi.spyOn(window, 'confirm')
    const user = userEvent.setup()
    const { router } = await renderApp('/sessions/s1')
    await waitFor(() => expect(recents()).toHaveLength(3))

    confirm.mockReturnValueOnce(false)
    await user.click(within(sidebar()).getByRole('button', { name: 'Actions for Session 1' }))
    await user.click(await screen.findByRole('menuitem', { name: 'Delete' }))
    expect(requests.some((r) => r.method === 'DELETE')).toBe(false) // not confirmed

    confirm.mockReturnValueOnce(true)
    await user.click(within(sidebar()).getByRole('button', { name: 'Actions for Session 1' }))
    await user.click(await screen.findByRole('menuitem', { name: 'Delete' }))

    await waitFor(() => expect(router.state.location.pathname).toBe('/sessions/new'))
    await waitFor(() => expect(recents().map((link) => link.textContent)).toEqual(['Privacy law', 'Busy']))
    expect(state.sessions.map((s) => s.id)).toEqual(['s2', 's3'])

    await user.click(within(sidebar()).getByRole('button', { name: 'Actions for Busy' }))
    expect(await screen.findByRole('menuitem', { name: 'Delete' })).toHaveAttribute('aria-disabled', 'true')
  })

  it('says why a deletion was refused', async () => {
    const state = served([session('s1', 'Session 1')])
    state.refuseDelete = "session 's1' is being analysed"
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    const user = userEvent.setup()
    await renderApp('/')
    await waitFor(() => expect(recents()).toHaveLength(1))

    await user.click(within(sidebar()).getByRole('button', { name: 'Actions for Session 1' }))
    await user.click(await screen.findByRole('menuitem', { name: 'Delete' }))

    expect(await within(sidebar()).findByRole('alert')).toHaveTextContent("session 's1' is being analysed")
    expect(recents()).toHaveLength(1)
  })
})

describe('New session', () => {
  it('offers the collections with documents; choosing one creates the session and opens it', async () => {
    served([])
    const user = userEvent.setup()
    const { router } = await renderApp('/sessions/new')

    const card = await screen.findByRole('button', { name: 'Research' })
    const asked = requests.find((r) => new URL(r.url).pathname === '/api/v1/collections')!
    expect(new URL(asked.url).searchParams.get('eligible')).toBe('true')
    await user.click(card)

    await waitFor(() => expect(router.state.location.pathname).toBe('/sessions/s-new'))
    expect(await screen.findByRole('heading', { name: 'Session 1', level: 1 })).toBeInTheDocument()
    await waitFor(() => expect(recents().map((link) => link.textContent)).toEqual(['Session 1'])) // in Recents
    const created = requests.find((r) => r.method === 'POST')!
    expect(await created.clone().json()).toEqual({ collection_id: 'c1' })
  })

  it('leads to the Library when no collection has documents', async () => {
    served([], [])
    await renderApp('/sessions/new')

    expect(await screen.findByText(/No collection has documents yet/)).toBeInTheDocument()
    expect(within(screen.getByRole('main')).getByRole('link', { name: 'Library' })).toHaveAttribute('href', '/')
  })
})

describe('a session', () => {
  it('shows its conversation below its heading', async () => {
    const state = served([session('s1', 'Privacy law')])
    state.turns.s1 = [
      {
        number: 1,
        question: 'What does the act protect?',
        state: 'finished',
        outcome: 'answered',
        reason: null,
        answer: 'It protects **privacy**.',
        citations: [],
        sources: [],
        validation: 'valid',
        warnings: [],
        activity: [],
      },
    ]
    await renderApp('/sessions/s1')

    const turn = await screen.findByRole('article', { name: 'Question 1' })
    expect(within(turn).getByText('What does the act protect?')).toBeInTheDocument()
    expect(within(turn).getByText('privacy').tagName).toBe('STRONG')
    expect(screen.getByRole('heading', { name: 'Privacy law', level: 1 })).toBeInTheDocument()
    expect(screen.getByText('Research')).toBeInTheDocument() // its collection, on the heading's row
  })

  it('recorded by an earlier version says its conversation cannot be shown, and keeps its heading', async () => {
    const state = served([session('s1', 'Session 1')])
    state.unreadable.add('s1')
    await renderApp('/sessions/s1')

    expect(await screen.findByText(/recorded by an earlier version of YADA/)).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Session 1', level: 1 })).toBeInTheDocument()
  })

  it('that does not exist says so', async () => {
    served([])
    await renderApp('/sessions/gone')

    expect(await screen.findByRole('heading', { name: 'Session not found' })).toBeInTheDocument()
  })
})
