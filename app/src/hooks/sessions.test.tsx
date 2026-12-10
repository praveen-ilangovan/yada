import type { Conversation, Investigation, Session, SessionProgress, Turn, Update } from '@yada/core'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { createQueryClient } from '@/data/queryClient'
import { queryKeys } from '@/data/queryKeys'
import { answer, json, page, requests } from '@/test/api'

import { MAX_RETRY_INTERVAL, retryInterval, useConversation } from './useConversation'
import { useEligibleCollections } from './useEligibleCollections'
import { useAskQuestion, useCreateSession, useDeleteSession, useStopSession } from './useSessionMutations'
import { useSessions } from './useSessions'

const SUBMITTED = '2026-12-03T10:00:00.000000Z'

function investigation(status: Investigation['status'], more: Partial<Investigation> = {}): Investigation {
  return {
    id: 'job-1',
    operation: 'ask',
    status,
    turn: 1,
    question: 'What does it protect?',
    started: status !== 'queued',
    unstarted_question: status === 'queued' ? 'What does it protect?' : null,
    error: null,
    submitted_at: SUBMITTED,
    started_at: null,
    phase: null,
    finished_at: null,
    stop_requested_at: null,
    ...more,
  }
}

function session(latest: Investigation | null = null, id = 's1'): Session {
  return {
    id,
    title: 'Session 1',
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
  answer: 'It protects privacy [S1].',
  citations: ['S1'],
  sources: [],
  validation: 'valid',
  warnings: [],
  activity: [{ position: 2, kind: 'tool', text: 'Listed the collection’s documents.', failed: false, structured: null }],
}

const update = (position: number, kind: Update['kind'], more: Partial<Update> = {}): Update => ({
  position,
  turn: 1,
  kind,
  question: null,
  activity: null,
  outcome: null,
  reason: null,
  ...more,
})

const STARTED = update(0, 'started', { question: 'What does it protect?' })
const LISTED = update(2, 'activity', { activity: ANSWERED.activity[0] })
const FINISHED = update(3, 'finished', { outcome: 'answered' })

/**
 * A session served by the fake API: its conversation (as the API derives it at each read), its log's updates (from
 * which progress is answered from any cursor), and its latest investigation. A test changes them as the worker would.
 */
function served() {
  const state = {
    investigation: null as Investigation | null,
    updates: [] as Update[],
    length: 0,
    turns: [] as Turn[],
    /** Holds the conversation's answers until released (a read that arrives late). */
    holdConversation: null as Promise<void> | null,
    progressStatus: 200,
    /** How many reads of each kind fail next as if the API could not be reached. */
    unreachable: { progress: 0, conversation: 0 },
    /** How many conversation reads fail next with a server error. */
    conversationErrors: 0,
  }
  answer(async (request, url) => {
    const path = url.pathname
    if (request.method === 'GET' && path === '/api/v1/sessions/s1/conversation') {
      if (state.unreachable.conversation > 0 && state.unreachable.conversation--) throw new TypeError('fetch failed')
      if (state.conversationErrors > 0 && state.conversationErrors--) return json({ detail: 'internal error' }, 500)
      const read: Conversation = { session: session(state.investigation), turns: state.turns, cursor: state.length }
      const hold = state.holdConversation // read now; answered when released
      state.holdConversation = null
      if (hold) await hold
      return json(read)
    }
    if (request.method === 'GET' && path === '/api/v1/sessions/s1/progress') {
      if (state.unreachable.progress > 0 && state.unreachable.progress--) throw new TypeError('fetch failed')
      if (state.progressStatus !== 200) return json({ detail: 'refused' }, state.progressStatus)
      const cursor = Number(url.searchParams.get('cursor'))
      if (cursor > state.length) return json({ detail: `cursor ${cursor} is not in the log` }, 422)
      const progress: SessionProgress = {
        cursor: state.length,
        investigation: state.investigation,
        updates: state.updates.filter((u) => u.position >= cursor),
      }
      return json(progress)
    }
    if (request.method === 'POST' && path === '/api/v1/sessions/s1/turns') {
      state.investigation = investigation('queued')
      return json(session(state.investigation), 202)
    }
    if (request.method === 'POST' && path === '/api/v1/sessions/s1/stop') {
      state.investigation = { ...investigation('running'), stop_requested_at: '2026-12-03T10:00:05.000000Z' }
      return json(session(state.investigation), 202)
    }
    return undefined
  })
  return state
}

/** The worker recorded the turn up to `position` (exclusive), and the job is `status`. */
function recorded(state: ReturnType<typeof served>, length: number, status: Investigation['status']) {
  state.length = length
  state.updates = [STARTED, LISTED, FINISHED].filter((u) => u.position < length)
  state.investigation = investigation(status)
  // The conversation as the API derives it: the turn being investigated is unfinished, with what it has done so far.
  const running: Turn = {
    ...ANSWERED,
    state: 'interrupted',
    outcome: null,
    answer: null,
    citations: [],
    validation: null,
    activity: ANSWERED.activity.filter((a) => a.position < length),
  }
  state.turns = status === 'succeeded' ? [ANSWERED] : length > 0 ? [running] : []
}

function cache() {
  const queryClient: QueryClient = createQueryClient()
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  )
  const conversation = () => queryClient.getQueryData<Conversation>(queryKeys.sessions.conversation('s1'))
  return { queryClient, wrapper, conversation }
}

const progressReads = () => requests.filter((r) => new URL(r.url).pathname.endsWith('/progress'))
const conversationReads = () => requests.filter((r) => new URL(r.url).pathname.endsWith('/conversation')).length
const pass = (seconds: number) => act(() => vi.advanceTimersByTimeAsync(seconds * 1000))

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true })
})

afterEach(() => {
  vi.useRealTimers()
})

describe('following an investigation', () => {
  it('applies progress to the one cached conversation, reads it once more when it ends, and stops', async () => {
    const state = served()
    const { wrapper, conversation } = cache()
    const { result } = renderHook(() => ({ read: useConversation('s1'), ask: useAskQuestion() }), { wrapper })
    await waitFor(() => expect(result.current.read.data?.cursor).toBe(0))

    await act(() => result.current.ask.mutateAsync({
        id: 's1',
        question: 'What does it protect?',
        selection: { investigator: 'gemma4-31b', curator: 'gemma4-31b' },
      }))
    expect(conversation()?.session.investigation?.status).toBe('queued') // the action's answer: followed from now
    recorded(state, 3, 'running') // the turn began, and listed the documents
    await pass(1)

    await waitFor(() => expect(conversation()?.cursor).toBe(3))
    const [running] = conversation()!.turns
    expect([running.question, running.activity.map((a) => a.text)]).toEqual([
      'What does it protect?',
      ['Listed the collection’s documents.'],
    ])
    expect(result.current.read.data).toBe(conversation()) // what the view shows is the cached conversation itself

    const readsBefore = conversationReads()
    recorded(state, 4, 'succeeded')
    await pass(1)

    await waitFor(() => expect(conversation()?.turns[0].answer).toBe('It protects privacy [S1].')) // read again
    expect(conversation()?.session.investigation?.status).toBe('succeeded')
    expect(conversationReads()).toBe(readsBefore + 1)
    const asked = progressReads().length
    await pass(3)
    expect(progressReads()).toHaveLength(asked) // it has stopped
    expect(progressReads().map((r) => new URL(r.url).searchParams.get('cursor'))).toEqual(
      expect.arrayContaining(['0', '3']), // each read from the cursor cached when it was asked
    )
  })

  it('never takes the conversation back when a read begun earlier arrives later', async () => {
    const state = served()
    recorded(state, 3, 'running')
    const { wrapper, conversation, queryClient } = cache()
    renderHook(() => useConversation('s1'), { wrapper })
    await waitFor(() => expect(conversation()?.cursor).toBe(3))

    let release = () => {}
    state.holdConversation = new Promise((resolve) => (release = resolve))
    const reads = conversationReads()
    void queryClient.invalidateQueries({ queryKey: queryKeys.sessions.conversation('s1') })
    await waitFor(() => expect(conversationReads()).toBe(reads + 1)) // a read of the conversation at cursor 3...
    recorded(state, 4, 'running') // ...held, while progress reads on to the turn's end
    state.updates = [STARTED, LISTED, FINISHED]
    await pass(1)
    await waitFor(() => expect(conversation()?.cursor).toBe(4))
    release()
    await pass(0)

    expect(conversation()?.cursor).toBe(4) // the late read did not take it back
    expect(conversation()?.turns[0].state).toBe('finished')
  })

  it('stops when the view is left, and on return resumes from the cached cursor, or shows how it ended', async () => {
    const state = served()
    recorded(state, 3, 'running')
    const { wrapper, conversation } = cache()
    const first = renderHook(() => useConversation('s1'), { wrapper })
    await waitFor(() => expect(conversation()?.cursor).toBe(3))
    first.unmount() // left

    const asked = progressReads().length
    await pass(3)
    expect(progressReads()).toHaveLength(asked) // nothing follows a view no one shows

    const back = renderHook(() => useConversation('s1'), { wrapper }) // returned, still running
    await pass(1)
    expect(progressReads().length).toBeGreaterThan(asked)
    expect(new URL(progressReads().at(-1)!.url).searchParams.get('cursor')).toBe('3')
    back.unmount()

    recorded(state, 4, 'succeeded') // it ended while the view was left
    const again = progressReads().length
    renderHook(() => useConversation('s1'), { wrapper })
    await waitFor(() => expect(conversation()?.turns[0].answer).toBe('It protects privacy [S1].'))
    await pass(3)
    expect(progressReads().length - again).toBeLessThanOrEqual(1) // at most a read begun before the end was known
  })

  it.each([404, 409])('stops following when the API answers %i (the session gone, or unreadable)', async (status) => {
    const state = served()
    recorded(state, 3, 'running')
    const { wrapper, conversation } = cache()
    const { result } = renderHook(() => useConversation('s1'), { wrapper })
    await waitFor(() => expect(conversation()?.cursor).toBe(3))

    state.progressStatus = status
    await pass(2)
    const asked = progressReads().length
    await pass(15)

    expect(progressReads()).toHaveLength(asked)
    expect(result.current.connection).toBe('connected') // not a failure to reach the API
  })

  it('keeps following through reads that fail to reach the API, waiting longer each time, then as before', async () => {
    const state = served()
    recorded(state, 3, 'running')
    const { wrapper, conversation } = cache()
    const { result } = renderHook(() => useConversation('s1'), { wrapper })
    await waitFor(() => expect(conversation()?.cursor).toBe(3))

    state.unreachable.progress = 3 // the API restarting
    const before = progressReads().length
    await pass(1 + 2 + 4) // the failed read, then two more, each after a longer wait
    expect(progressReads().length - before).toBe(3)
    expect(result.current.connection).toBe('reconnecting')

    recorded(state, 4, 'running')
    state.updates = [STARTED, LISTED, FINISHED]
    await pass(8) // the next try succeeds
    await waitFor(() => expect(conversation()?.cursor).toBe(4))
    expect(result.current.connection).toBe('connected')
    const recovered = progressReads().length
    await pass(3)
    expect(progressReads().length - recovered).toBeGreaterThanOrEqual(2) // back to once a second
    expect([retryInterval(0), retryInterval(1), retryInterval(10)]).toEqual([1000, 2000, MAX_RETRY_INTERVAL])
  })

  it('reads the conversation again when its cursor is not in the log, and follows from the cursor read', async () => {
    const state = served()
    recorded(state, 4, 'running')
    state.updates = [STARTED, LISTED, FINISHED]
    const { wrapper, conversation } = cache()
    renderHook(() => useConversation('s1'), { wrapper })
    await waitFor(() => expect(conversation()?.cursor).toBe(4))

    recorded(state, 3, 'running') // the library restored from an earlier copy: the log is shorter than the cursor
    await pass(1)

    await waitFor(() => expect(conversation()?.cursor).toBe(3)) // replaced, though lower: the cursor cached was wrong
    expect(conversation()?.turns[0].activity).toHaveLength(1)
    recorded(state, 4, 'running')
    state.updates = [STARTED, LISTED, FINISHED]
    await pass(2)
    await waitFor(() => expect(conversation()?.cursor).toBe(4))
    expect(progressReads().map((r) => new URL(r.url).searchParams.get('cursor'))).toContain('3')
  })

  it('tries the last read of the conversation again until it reaches the API, for the answer', async () => {
    const state = served()
    recorded(state, 3, 'running')
    const { wrapper, conversation } = cache()
    const { result } = renderHook(() => useConversation('s1'), { wrapper })
    await waitFor(() => expect(conversation()?.cursor).toBe(3))

    recorded(state, 4, 'succeeded')
    state.unreachable.conversation = 1
    state.conversationErrors = 1 // then the API fails once
    await pass(1)
    await waitFor(() => expect(result.current.connection).toBe('reconnecting'))
    await pass(10)

    await waitFor(() => expect(conversation()?.turns[0].answer).toBe('It protects privacy [S1].'))
    expect(result.current.connection).toBe('connected')
    expect(result.current.isError).toBe(false)
  })

  it('keeps following a stopping investigation until it ends', async () => {
    const state = served()
    recorded(state, 3, 'running')
    const { wrapper, conversation } = cache()
    const { result } = renderHook(() => ({ read: useConversation('s1'), stop: useStopSession() }), { wrapper })
    await waitFor(() => expect(conversation()?.cursor).toBe(3))

    await act(() => result.current.stop.mutateAsync('s1'))
    expect(conversation()?.session.investigation?.stop_requested_at).not.toBeNull()
    const asked = progressReads().length
    await pass(2)

    expect(progressReads().length).toBeGreaterThan(asked)
  })
})

describe('Recents', () => {
  it('is read again while one of its sessions is being investigated, and no longer once none is', async () => {
    let listed = [session(investigation('running'), 's1'), session(null, 's2')]
    answer((_request, url) => (url.pathname === '/api/v1/sessions' ? json(page(listed)) : undefined))
    const { wrapper } = cache()
    const { result } = renderHook(() => useSessions(), { wrapper })
    await waitFor(() => expect(result.current.items).toHaveLength(2))

    const reads = () => requests.filter((r) => new URL(r.url).pathname === '/api/v1/sessions').length
    const before = reads()
    await pass(2.5)
    expect(reads()).toBeGreaterThan(before)

    listed = [session(investigation('succeeded'), 's1'), session(null, 's2')]
    await pass(2.5)
    const idle = reads()
    await pass(5)
    expect(reads()).toBe(idle)
  })
})

describe('session mutations', () => {
  it('create a session, then read Recents again; delete one, dropping what was read of it', async () => {
    answer((request, url) => {
      if (request.method === 'POST' && url.pathname === '/api/v1/sessions') return json(session(), 201)
      if (request.method === 'DELETE') return new Response(null, { status: 204 })
      return undefined
    })
    const { wrapper, queryClient } = cache()
    queryClient.setQueryData(queryKeys.sessions.lists, 'cached')
    queryClient.setQueryData(queryKeys.sessions.conversation('s1'), 'cached')
    const { result } = renderHook(() => ({ create: useCreateSession(), remove: useDeleteSession() }), { wrapper })

    await act(() => result.current.create.mutateAsync('c1'))
    expect(queryClient.getQueryState(queryKeys.sessions.lists)?.isInvalidated).toBe(true)
    expect(await requests[0].clone().json()).toEqual({ collection_id: 'c1' })

    await act(() => result.current.remove.mutateAsync('s1'))
    expect(queryClient.getQueryData(queryKeys.sessions.conversation('s1'))).toBeUndefined()
  })
})

describe('the collections a session can investigate', () => {
  it('are asked for as eligible, by name', async () => {
    answer((_request, url) => (url.pathname === '/api/v1/collections' ? json(page([])) : undefined))
    const { wrapper } = cache()

    renderHook(() => useEligibleCollections({ name: 'res' }), { wrapper })

    await waitFor(() => expect(requests).toHaveLength(1))
    const asked = new URL(requests[0].url).searchParams
    expect([asked.get('eligible'), asked.get('name')]).toEqual(['true', 'res'])
  })
})
