import { describe, expect, it } from 'vitest'
import { createCollection, listCollections } from '../api/collections.ts'
import { createYadaClient } from '../api/client.ts'
import { canAnalyse, collectionNameLength, collectionNameState, documentCountLabel } from '../domain/collections.ts'

describe('collections', () => {
  it('counts documents in words, singular for one', () => {
    expect([0, 1, 2, 12].map(documentCountLabel)).toEqual(['0 documents', '1 document', '2 documents', '12 documents'])
  })

  it('lists a page of collections by offset and limit', async () => {
    const seen: Request[] = []
    const body = {
      items: [{ id: 'c1', name: 'Research', created_at: 'now', document_count: 3, is_default: false }],
      total: 1,
      offset: 0,
      limit: 20,
    }
    const client = createYadaClient({
      baseUrl: 'http://yada.test',
      fetch: async (input) => {
        seen.push(input as Request)
        return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } })
      },
    })

    expect(await listCollections(client, { limit: 20 })).toEqual(body)
    expect(seen[0].url).toBe('http://yada.test/api/v1/collections?limit=20')
  })

  it('searches collections by name, and lists them all for a blank name', async () => {
    const seen: Request[] = []
    const client = createYadaClient({
      baseUrl: 'http://yada.test',
      fetch: async (input) => {
        seen.push(input as Request)
        return Response.json({ items: [], total: 0, offset: 0, limit: 50 })
      },
    })

    await listCollections(client, { name: 'Fin Report', limit: 10 })
    await listCollections(client, { name: '   ' })

    expect(new URL(seen[0].url).searchParams.get('name')).toBe('Fin Report')
    expect(new URL(seen[0].url).searchParams.get('limit')).toBe('10')
    expect(seen[1].url).toBe('http://yada.test/api/v1/collections')
  })

  it('counts a name as the API does: code points, without surrounding whitespace', () => {
    expect(collectionNameLength('  Research  ')).toBe(8)
    expect(collectionNameLength('日本語')).toBe(3)
    expect(collectionNameLength('👍👍')).toBe(2) // '👍👍'.length is 4
    expect(collectionNameLength('e\u0301e')).toBe(3) // a combining accent is a code point of its own
  })

  it('checks a name against the 3 to 100 character rule, as the API does', () => {
    const cases: [string, string][] = [
      ['', 'empty'],
      ['   ', 'empty'],
      ['ab', 'too-short'],
      ['  ab  ', 'too-short'],
      ['abc', 'valid'],
      ['x'.repeat(80), 'valid'],
      ['x'.repeat(81), 'valid'],
      ['x'.repeat(100), 'valid'],
      ['x'.repeat(101), 'too-long'],
      ['日本語', 'valid'],
      ['👍👍', 'too-short'],
      ['👍👍👍', 'valid'],
    ]
    expect(cases.map(([name]) => collectionNameState(name))).toEqual(cases.map(([, state]) => state))
  })

  it('creates a collection by name, and reports the API\'s reason when it refuses', async () => {
    const seen: Request[] = []
    const created = { id: 'c1', name: 'Research', created_at: 'now', document_count: 0, is_default: false }
    const respond = (status: number, body: unknown) => async (input: RequestInfo | URL) => {
      seen.push(input as Request)
      return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
    }

    const ok = createYadaClient({ baseUrl: 'http://yada.test', fetch: respond(201, created) })
    expect(await createCollection(ok, 'Research')).toEqual(created)
    expect(await seen[0].json()).toEqual({ name: 'Research', document_ids: [] })

    const refused = createYadaClient({
      baseUrl: 'http://yada.test',
      fetch: respond(422, { detail: 'a collection name needs at least 3 characters' }),
    })
    await expect(createCollection(refused, 'ab')).rejects.toMatchObject({ status: 422 })
  })
})

describe('canAnalyse', () => {
  it('is true only for a collection with documents, as the API requires', () => {
    const collection = (count: number) => ({ id: 'c1', name: 'Research', created_at: 'now', document_count: count, is_default: false })
    expect([0, 1, 7].map((count) => canAnalyse(collection(count)))).toEqual([false, true, true])
  })
})
