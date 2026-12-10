// The question composer in a session, as the app runs it: asking, stopping and resuming through the API, the draft
// kept and refused requests explained, and the analysis panel left as it is.
import type {
  ConfiguredModel,
  Investigation,
  Model,
  ModelPreferences,
  ResumeModels,
  Session,
  SessionProgress,
  Turn,
  TurnDetails,
} from '@yada/core'
import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { answer, json, page, requests } from '@/test/api'
import { renderApp } from '@/test/render'

function investigation(status: Investigation['status'], more: Partial<Investigation> = {}): Investigation {
  return {
    id: 'job-2',
    operation: 'ask',
    status,
    turn: 2,
    question: 'And then?',
    started: false,
    unstarted_question: status === 'queued' ? 'And then?' : null,
    error: null,
    submitted_at: '2026-12-04T10:00:00Z',
    started_at: null,
    phase: null,
    finished_at: null,
    stop_requested_at: null,
    ...more,
  }
}

function session(id: string, latest: Investigation | null): Session {
  return {
    id,
    title: id === 's1' ? 'Privacy law' : 'Other',
    collection_id: 'c1',
    collection_name: 'Research',
    created_at: 'then',
    last_active_at: 'now',
    investigation: latest,
  }
}

const ANSWERED: Turn = {
  number: 1,
  question: 'What does it protect?',
  state: 'finished',
  outcome: 'answered',
  reason: null,
  answer: 'It protects privacy.',
  citations: [],
  sources: [],
  validation: 'valid',
  warnings: [],
  activity: [],
}
const PAUSED: Turn = { ...ANSWERED, number: 2, question: 'And then?', state: 'paused', outcome: 'step_limit', answer: null, reason: 'It reached its step limit.' }

function details(number: number): TurnDetails {
  return {
    number,
    question: 'What does it protect?',
    state: 'finished',
    outcome: 'answered',
    reason: null,
    started_at: '2026-12-03T10:00:00Z',
    last_activity_at: '2026-12-03T10:00:30Z',
    elapsed_seconds: 30,
    pauses: [],
    models: [],
    unusable_responses: 0,
    tool_calls: 0,
    failed_tool_calls: 0,
    activity: [],
    presented: [],
    sources: [],
    validation: 'valid',
    warnings: [],
    runs: [],
  }
}

/** Sessions s1 and s2 as the fake API serves them; a test changes them, or refuses the next request, as the API would. */
const GEMMA: Model = {
  id: 'gemma4-31b',
  display_name: 'Gemma 4 31B',
  provider: 'ollama',
  provider_name: null,
  investigator: { model: 'gemma4:31b', available: true, reason: null },
  curator: { model: 'gemma4:31b', available: true, reason: null },
}
const QWEN: Model = {
  id: 'qwen3.8-27b',
  display_name: 'Qwen 3.8 27B',
  provider: 'ollama',
  provider_name: null,
  investigator: { model: 'qwen3.8:27b', available: true, reason: null },
  curator: null,
}

function configured(profile: string, name: string): ConfiguredModel {
  return {
    profile,
    display_name: profile,
    provider: 'ollama',
    name,
    revision: null,
    context_window: 262_144,
    max_output_tokens: 16_384,
    provider_name: null,
  }
}

/** The models the paused turn last ran with: Qwen investigating, Gemma curating. */
const RECORDED: ResumeModels = {
  investigator: configured('qwen3.8-27b', 'qwen3.8:27b'),
  curator: configured('gemma4-31b', 'gemma4:31b'),
}

function served(turns: Turn[], latest: Investigation | null = null, resumeModels: ResumeModels | null = null) {
  const state = {
    turns,
    investigation: latest,
    refuse: null as string | null,
    preferences: { investigator: 'gemma4-31b', curator: 'gemma4-31b' } as ModelPreferences,
    bodies: [] as [string, unknown][],
  }
  answer(async (request, url) => {
    const path = url.pathname
    if (path === '/api/v1/models') return json([GEMMA, QWEN])
    if (path === '/api/v1/preferences/models') {
      if (request.method === 'PUT') state.preferences = { ...state.preferences, ...((await request.json()) as object) }
      return json(state.preferences)
    }
    if (request.method === 'POST') {
      const text = await request.clone().text()
      state.bodies.push([path, text ? JSON.parse(text) : undefined])
    }
    const refuse = () => {
      const detail = state.refuse
      state.refuse = null
      return detail ? json({ detail }, 409) : null
    }
    if (request.method === 'POST' && path === '/api/v1/sessions/s1/turns') {
      const body = (await request.json()) as { question: string }
      state.investigation = investigation('queued', { question: body.question, unstarted_question: body.question })
      return refuse() ?? json(session('s1', state.investigation), 202)
    }
    if (request.method === 'POST' && path === '/api/v1/sessions/s1/stop') {
      state.investigation = investigation('running', { stop_requested_at: '2026-12-04T10:00:05Z' })
      return refuse() ?? json(session('s1', state.investigation), 202)
    }
    if (request.method === 'POST' && path === '/api/v1/sessions/s1/resume') {
      state.investigation = investigation('queued', { id: 'job-3', operation: 'resume', submitted_at: '2026-12-04T11:00:00Z' })
      return refuse() ?? json(session('s1', state.investigation), 202)
    }
    if (request.method !== 'GET') return undefined
    if (path === '/api/v1/sessions') return json(page([session('s1', state.investigation), session('s2', null)]))
    if (path === '/api/v1/sessions/s1') return json(session('s1', state.investigation))
    if (path === '/api/v1/sessions/s2') return json(session('s2', null))
    if (path === '/api/v1/sessions/s1/conversation') {
      return json({ session: session('s1', state.investigation), turns: state.turns, cursor: 5, resume_models: resumeModels })
    }
    if (path === '/api/v1/sessions/s2/conversation') return json({ session: session('s2', null), turns: [], cursor: 0 })
    if (path === '/api/v1/sessions/s1/progress') {
      const progress: SessionProgress = { cursor: 5, investigation: state.investigation, updates: [] }
      return json(progress)
    }
    const asked = path.match(/^\/api\/v1\/sessions\/s1\/turns\/(\d+)\/details$/)
    if (asked) return json(details(Number(asked[1])))
    return undefined
  })
  return state
}

const box = () => screen.getByRole('textbox', { name: 'Question' })
const posted = (action: string) => requests.filter((r) => r.method === 'POST' && new URL(r.url).pathname.endsWith(action))

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
  globalThis.scrollTo = vi.fn() as typeof globalThis.scrollTo // jsdom does not scroll
})

afterEach(() => {
  vi.useRealTimers()
})

const user = () => userEvent.setup({ advanceTimers: vi.advanceTimersByTime })

/** Chooses a role's model as a person does: opens its list and picks the model by name. */
async function choose(person: ReturnType<typeof user>, role: 'Analyser' | 'Curator', name: RegExp) {
  await person.click(screen.getByRole('combobox', { name: role }))
  await person.click(await screen.findByRole('option', { name }))
}

describe('the question composer in a session', () => {
  it('asks a question, clears the draft, goes to the end, then offers to stop the analysis it started', async () => {
    served([ANSWERED])
    await renderApp('/sessions/s1')
    const person = user()

    await person.type(await screen.findByRole('textbox', { name: 'Question' }), 'And then?{Enter}')

    expect(await screen.findByRole('button', { name: 'Stop analysis' })).toBeInTheDocument()
    expect(box()).toHaveValue('')
    expect(box()).toHaveFocus()
    expect(screen.getByText('And then?')).toBeInTheDocument() // the question, waiting to start
    expect(globalThis.scrollTo).toHaveBeenCalled()
    expect(posted('/turns')).toHaveLength(1)
  })

  it('asks with the models remembered, and a model chosen is remembered at once and asked with', async () => {
    const state = served([ANSWERED])
    await renderApp('/sessions/s1')
    const person = user()
    const investigator = await screen.findByRole('combobox', { name: 'Analyser' })
    await waitFor(() => expect(investigator).toHaveTextContent('Gemma 4 31B'))

    await choose(person, 'Analyser', /Qwen 3.8 27B/)
    await waitFor(() => expect(state.preferences.investigator).toBe('qwen3.8-27b')) // remembered as chosen
    await person.type(box(), 'And then?{Enter}')

    await screen.findByRole('button', { name: 'Stop analysis' })
    expect(state.bodies).toEqual([
      ['/api/v1/sessions/s1/turns', { question: 'And then?', investigator: 'qwen3.8-27b', curator: 'gemma4-31b' }],
    ])
  })

  it('stops the analysis, then says it is stopping', async () => {
    served([ANSWERED], investigation('running'))
    await renderApp('/sessions/s1')

    await user().click(await screen.findByRole('button', { name: 'Stop analysis' }))

    expect(await screen.findByRole('button', { name: /Stopping/ })).toBeDisabled()
    expect(posted('/stop')).toHaveLength(1)
  })

  it('resumes a paused analysis, the only way on from it', async () => {
    served([ANSWERED, PAUSED], investigation('succeeded', { turn: 2, started: true }))
    await renderApp('/sessions/s1')

    expect(await screen.findByText(/Resume it to continue/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Ask' })).toBeNull()
    await user().click(screen.getByRole('button', { name: 'Resume analysis' }))

    expect(await screen.findByRole('button', { name: 'Stop analysis' })).toBeInTheDocument()
    expect(posted('/resume')).toHaveLength(1)
  })

  it('resumes with the models the turn last ran with, shown as such, unless one is chosen instead', async () => {
    const state = served([ANSWERED, PAUSED], investigation('succeeded', { turn: 2, started: true }), RECORDED)
    await renderApp('/sessions/s1')
    const investigator = await screen.findByRole('combobox', { name: 'Analyser' })
    await waitFor(() => expect(investigator).toHaveTextContent('Qwen 3.8 27B')) // as last run, not the remembered Gemma

    await user().click(screen.getByRole('button', { name: 'Resume analysis' }))

    await screen.findByRole('button', { name: 'Stop analysis' })
    expect(state.bodies).toEqual([['/api/v1/sessions/s1/resume', undefined]]) // by default: nothing substituted
  })

  it('substitutes the model chosen before resuming, and remembers it', async () => {
    const state = served([ANSWERED, PAUSED], investigation('succeeded', { turn: 2, started: true }), RECORDED)
    await renderApp('/sessions/s1')
    const person = user()
    const investigator = await screen.findByRole('combobox', { name: 'Analyser' })
    await waitFor(() => expect(investigator).toHaveTextContent('Qwen 3.8 27B'))

    await choose(person, 'Analyser', /Gemma 4 31B/)
    await person.click(screen.getByRole('button', { name: 'Resume analysis' }))

    await screen.findByRole('button', { name: 'Stop analysis' })
    expect(state.bodies).toEqual([['/api/v1/sessions/s1/resume', { investigator: 'gemma4-31b' }]])
    expect(state.preferences.investigator).toBe('gemma4-31b')
  })

  it('resumes a turn with no recorded models with the models remembered, both named', async () => {
    const state = served([ANSWERED, PAUSED], investigation('succeeded', { turn: 2, started: true }))
    await renderApp('/sessions/s1')
    await waitFor(() => expect(screen.getByRole('combobox', { name: 'Analyser' })).toHaveTextContent('Gemma 4 31B'))

    await user().click(screen.getByRole('button', { name: 'Resume analysis' }))

    await screen.findByRole('button', { name: 'Stop analysis' })
    expect(state.bodies).toEqual([
      ['/api/v1/sessions/s1/resume', { investigator: 'gemma4-31b', curator: 'gemma4-31b' }],
    ])
  })

  it('keeps the draft when the question is refused, and says why', async () => {
    const state = served([ANSWERED])
    state.refuse = 'the collection has no documents'
    await renderApp('/sessions/s1')

    await user().type(await screen.findByRole('textbox', { name: 'Question' }), 'And then?{Enter}')

    expect(await screen.findByRole('alert')).toHaveTextContent('the collection has no documents')
    expect(box()).toHaveValue('And then?')
  })

  it('keeps each session’s draft while the app runs, and takes focus in a session with nothing asked yet', async () => {
    served([ANSWERED])
    const { router } = await renderApp('/sessions/s1')
    const person = user()
    const first = await screen.findByRole('textbox', { name: 'Question' })
    expect(first).not.toHaveFocus() // the session has turns
    await person.type(first, 'Half a question')

    await router.navigate({ to: '/sessions/$sessionId', params: { sessionId: 's2' } })
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Other', level: 1 })).toBeInTheDocument())
    expect(await screen.findByRole('textbox', { name: 'Question' })).toHaveValue('')
    expect(box()).toHaveFocus() // nothing asked yet

    await router.navigate({ to: '/sessions/$sessionId', params: { sessionId: 's1' } })
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Privacy law', level: 1 })).toBeInTheDocument())
    expect(await screen.findByRole('textbox', { name: 'Question' })).toHaveValue('Half a question')
  })

  it('leaves an open analysis panel open: clicking and typing in it, and asking, keep the panel on its turn', async () => {
    served([ANSWERED])
    await renderApp('/sessions/s1')
    const person = user()
    await person.click(await screen.findByText('It protects privacy.'))
    await screen.findByRole('dialog', { name: 'Analysis of question 1' })

    await person.click(box())
    await person.type(box(), 'And then?')
    expect(screen.getByRole('dialog', { name: 'Analysis of question 1' })).toBeInTheDocument()

    await person.keyboard('{Enter}')
    expect(await screen.findByRole('button', { name: 'Stop analysis' })).toBeInTheDocument()
    expect(screen.getByRole('dialog', { name: 'Analysis of question 1' })).toBeInTheDocument()
    expect(within(screen.getByRole('article', { name: 'Question 1' })).getByText('It protects privacy.')).toBeInTheDocument()
  })
})
