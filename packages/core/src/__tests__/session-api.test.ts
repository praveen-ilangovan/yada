import { describe, expect, it } from 'vitest'
import { listCollections } from '../api/collections.ts'
import { ApiError, createYadaClient } from '../api/client.ts'
import {
  askQuestion,
  createSession,
  deleteSession,
  getConversation,
  getProgress,
  getSession,
  getTurnDetails,
  listSessions,
  renameSession,
  resumeSession,
  stopSession,
} from '../api/sessions.ts'

const SESSION = {
  id: 's/1',
  title: 'Session 1',
  collection_id: 'c1',
  collection_name: 'Research',
  created_at: 'then',
  last_active_at: 'now',
  investigation: null,
}
const PAGE = { items: [SESSION], total: 1, offset: 0, limit: 50 }
const GEMMA = { investigator: 'gemma4-31b', curator: 'gemma4-31b' }

/** A client whose requests are recorded (with their bodies) and answered with `status` and `body`. */
function recording(status: number, body: unknown) {
  const seen: { method: string; url: URL; body: unknown }[] = []
  const client = createYadaClient({
    baseUrl: 'http://yada.test',
    fetch: async (input) => {
      const request = input as Request
      const text = await request.text()
      seen.push({ method: request.method, url: new URL(request.url), body: text ? JSON.parse(text) : undefined })
      return status === 204
        ? new Response(null, { status })
        : Response.json(body, { status, headers: { 'Content-Type': 'application/json' } })
    },
  })
  return { client, seen }
}

const requested = (seen: { method: string; url: URL; body: unknown }[]) =>
  seen.map(({ method, url, body }) => [method, url.pathname + url.search, body])

describe('sessions', () => {
  it('are listed a page at a time', async () => {
    const { client, seen } = recording(200, PAGE)

    expect(await listSessions(client, { offset: 50, limit: 50 })).toEqual(PAGE)
    expect(requested(seen)).toEqual([['GET', '/api/v1/sessions?offset=50&limit=50', undefined]])
  })

  it('are created for a collection, read, renamed and deleted by their ID, escaped in the path', async () => {
    const created = recording(201, SESSION)
    expect(await createSession(created.client, 'c1')).toEqual(SESSION)
    expect(requested(created.seen)).toEqual([['POST', '/api/v1/sessions', { collection_id: 'c1' }]])

    const read = recording(200, SESSION)
    await getSession(read.client, 's/1')
    const renamed = recording(200, { ...SESSION, title: 'Privacy' })
    expect((await renameSession(renamed.client, 's/1', 'Privacy')).title).toBe('Privacy')
    const deleted = recording(204, null)
    await deleteSession(deleted.client, 's/1')

    expect([...requested(read.seen), ...requested(renamed.seen), ...requested(deleted.seen)]).toEqual([
      ['GET', '/api/v1/sessions/s%2F1', undefined],
      ['PATCH', '/api/v1/sessions/s%2F1', { title: 'Privacy' }],
      ['DELETE', '/api/v1/sessions/s%2F1', undefined],
    ])
  })

  it('fail with the API status and reason', async () => {
    const busy = recording(409, { detail: "session 's1' is being analysed" })
    await expect(deleteSession(busy.client, 's1')).rejects.toThrow(
      new ApiError(409, "session 's1' is being analysed"),
    )
    const refused = recording(422, { detail: "model profile 'gone' not found" })
    await expect(askQuestion(refused.client, 's1', 'Why?', { investigator: 'gone', curator: 'gemma4-31b' })).rejects
      .toMatchObject({ status: 422, message: "model profile 'gone' not found" })
  })
})

describe('an investigation', () => {
  it('is asked with the models selected, and resumed with either substituted', async () => {
    const asked = recording(202, SESSION)
    await askQuestion(asked.client, 's1', 'Why?', { investigator: 'qwen3.8-27b', curator: 'gemma4-31b' })
    const resumed = recording(202, SESSION)
    await resumeSession(resumed.client, 's1', { curator: 'gemma4-31b' })

    expect([...requested(asked.seen), ...requested(resumed.seen)]).toEqual([
      ['POST', '/api/v1/sessions/s1/turns', { question: 'Why?', investigator: 'qwen3.8-27b', curator: 'gemma4-31b' }],
      ['POST', '/api/v1/sessions/s1/resume', { curator: 'gemma4-31b' }],
    ])
  })

  it('is asked, resumed and stopped, each answered with the session', async () => {
    const asked = recording(202, SESSION)
    expect(await askQuestion(asked.client, 's1', 'What does it protect?', GEMMA)).toEqual(SESSION)
    const resumed = recording(202, SESSION)
    await resumeSession(resumed.client, 's1')
    const stopped = recording(202, SESSION)
    await stopSession(stopped.client, 's1')

    expect([...requested(asked.seen), ...requested(resumed.seen), ...requested(stopped.seen)]).toEqual([
      ['POST', '/api/v1/sessions/s1/turns', { question: 'What does it protect?', ...GEMMA }],
      ['POST', '/api/v1/sessions/s1/resume', undefined],
      ['POST', '/api/v1/sessions/s1/stop', undefined],
    ])
  })

  it('is read as a conversation, and followed from a cursor', async () => {
    const conversation = { session: SESSION, turns: [], cursor: 7 }
    const read = recording(200, conversation)
    expect(await getConversation(read.client, 's1')).toEqual(conversation)
    const progress = { cursor: 9, investigation: null, updates: [] }
    const followed = recording(200, progress)
    expect(await getProgress(followed.client, 's1', 7)).toEqual(progress)

    expect([...requested(read.seen), ...requested(followed.seen)]).toEqual([
      ['GET', '/api/v1/sessions/s1/conversation', undefined],
      ['GET', '/api/v1/sessions/s1/progress?cursor=7', undefined],
    ])
  })
})

describe("a turn's details", () => {
  it('are read by the session and the turn number', async () => {
    const details = { number: 2, question: 'Why?', sources: [], presented: [], activity: [], models: [] }
    const read = recording(200, details)
    expect(await getTurnDetails(read.client, 's/1', 2)).toEqual(details)
    expect(requested(read.seen)).toEqual([['GET', '/api/v1/sessions/s%2F1/turns/2/details', undefined]])
  })

  it('fail with the API status and reason', async () => {
    const missing = recording(404, { detail: "session 's1' has no turn 3" })
    await expect(getTurnDetails(missing.client, 's1', 3)).rejects.toThrow(
      new ApiError(404, "session 's1' has no turn 3"),
    )
  })
})

describe('the collections a session can investigate', () => {
  it('are asked for only when eligible is given', async () => {
    const eligible = recording(200, { items: [], total: 0, offset: 0, limit: 50 })
    await listCollections(eligible.client, { eligible: true, name: 'res' })
    const all = recording(200, { items: [], total: 0, offset: 0, limit: 50 })
    await listCollections(all.client, { eligible: false })

    expect(eligible.seen[0].url.searchParams.get('eligible')).toBe('true')
    expect(eligible.seen[0].url.searchParams.get('name')).toBe('res')
    expect(all.seen[0].url.searchParams.has('eligible')).toBe(false)
  })
})
