import { describe, expect, it } from 'vitest'
import { ApiError, createYadaClient } from '../api/client.ts'
import {
  addDocumentsToCollection,
  deleteCollection,
  getCollection,
  listCollectionDocuments,
  listDocumentCollections,
  removeDocumentFromCollection,
  renameCollection,
} from '../api/collections.ts'

const RESEARCH = { id: 'c/1', name: 'Research', created_at: 'now', document_count: 2, is_default: false }
const EMPTY_PAGE = { items: [], total: 0, offset: 0, limit: 50 }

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

describe('a collection', () => {
  it('is read by its ID, escaped in the path', async () => {
    const { client, seen } = recording(200, RESEARCH)

    expect(await getCollection(client, 'c/1')).toEqual(RESEARCH)
    expect([seen[0].method, seen[0].url.pathname]).toEqual(['GET', '/api/v1/collections/c%2F1'])
  })

  it('is renamed with the name given, and fails with the API reason', async () => {
    const renamed = recording(200, { ...RESEARCH, name: 'Field notes' })
    expect(await renameCollection(renamed.client, 'c1', 'Field notes')).toEqual({ ...RESEARCH, name: 'Field notes' })
    expect([renamed.seen[0].method, renamed.seen[0].body]).toEqual(['PATCH', { name: 'Field notes' }])

    const refused = recording(422, { detail: "a collection name needs at least 3 characters; 'ab' has 2" })
    await expect(renameCollection(refused.client, 'c1', 'ab')).rejects.toThrow(
      new ApiError(422, "a collection name needs at least 3 characters; 'ab' has 2"),
    )
  })

  it('is deleted, and fails with the API reason while sessions belong to it', async () => {
    const deleted = recording(204, null)
    await deleteCollection(deleted.client, 'c1')
    expect([deleted.seen[0].method, deleted.seen[0].url.pathname]).toEqual(['DELETE', '/api/v1/collections/c1'])

    const refused = recording(409, { detail: 'the collection has investigation sessions' })
    await expect(deleteCollection(refused.client, 'c1')).rejects.toThrow(
      new ApiError(409, 'the collection has investigation sessions'),
    )
  })

  it('lists a page of its documents, searched by name when asked, and a blank name lists them all', async () => {
    const { client, seen } = recording(200, EMPTY_PAGE)

    await listCollectionDocuments(client, 'c1', { name: 'report', offset: 10, limit: 5 })
    await listCollectionDocuments(client, 'c1', { name: ' ' })

    expect(seen[0].url.pathname).toBe('/api/v1/collections/c1/documents')
    expect(seen[0].url.searchParams.toString()).toBe('offset=10&limit=5&name=report')
    expect(seen[1].url.search).toBe('')
  })
})

describe('membership', () => {
  it('adds documents and gives back those that were not already in the collection', async () => {
    const { client, seen } = recording(200, { added: ['d2'] })

    expect(await addDocumentsToCollection(client, 'c1', ['d1', 'd2'])).toEqual(['d2'])
    expect([seen[0].method, seen[0].url.pathname, seen[0].body]).toEqual([
      'POST',
      '/api/v1/collections/c1/documents',
      { document_ids: ['d1', 'd2'] },
    ])
  })

  it("fails with the API's reason when a document cannot join", async () => {
    const { client } = recording(409, { detail: 'd1: not ready: its ingestion has not finished, or it failed and can be retried' })

    await expect(addDocumentsToCollection(client, 'c1', ['d1'])).rejects.toMatchObject({ status: 409 })
  })

  it('removes one document from one collection', async () => {
    const removed = recording(204, undefined)
    await removeDocumentFromCollection(removed.client, 'c1', 'd/1')
    expect([removed.seen[0].method, removed.seen[0].url.pathname]).toEqual([
      'DELETE',
      '/api/v1/collections/c1/documents/d%2F1',
    ])

    const absent = recording(404, { detail: 'document d1 is not in collection c1' })
    await expect(removeDocumentFromCollection(absent.client, 'c1', 'd1')).rejects.toMatchObject({ status: 404 })
  })

  it('lists a page of the collections a document is in', async () => {
    const page = { items: [RESEARCH], total: 3, offset: 0, limit: 1 }
    const { client, seen } = recording(200, page)

    expect(await listDocumentCollections(client, 'd1', { limit: 1 })).toEqual(page)
    expect(`${seen[0].url.pathname}${seen[0].url.search}`).toBe('/api/v1/documents/d1/collections?limit=1')
  })
})
