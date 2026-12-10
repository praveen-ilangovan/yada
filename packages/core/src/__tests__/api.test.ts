import { describe, expect, it } from 'vitest'
import { ApiError, createYadaClient, errorMessage } from '../api/client.ts'
import { deleteDocument, documentFileUrl, getBlockLocations, listDocuments, uploadDocument } from '../api/documents.ts'

function fakeFetch(status: number, body: unknown, seen: Request[] = []): typeof fetch {
  return async (input) => {
    seen.push(input as Request)
    return new Response(body === undefined ? null : JSON.stringify(body), {
      status,
      headers: { 'Content-Type': 'application/json' },
    })
  }
}

describe('documents API', () => {
  it('uploads the file as multipart form data', async () => {
    const seen: Request[] = []
    const created = { id: 'd1', name: 'notes.md', file_type: 'md', created_at: 'now', processing: { status: 'queued' } }
    const client = createYadaClient({ baseUrl: 'http://yada.test', fetch: fakeFetch(201, created, seen) })

    const document = await uploadDocument(client, new File(['# Notes'], 'notes.md'))

    expect(document).toEqual(created)
    expect(seen[0].method).toBe('POST')
    expect(seen[0].url).toBe('http://yada.test/api/v1/documents')
    const form = await seen[0].formData()
    expect((form.get('file') as File).name).toBe('notes.md')
  })

  it("reports a failure with the API's message and status", async () => {
    const client = createYadaClient({
      baseUrl: 'http://yada.test',
      fetch: fakeFetch(409, { detail: 'the document is being ingested' }),
    })

    const failure = deleteDocument(client, 'd1')

    await expect(failure).rejects.toBeInstanceOf(ApiError)
    await expect(failure).rejects.toMatchObject({ status: 409, message: 'the document is being ingested' })
  })
})

describe('listing documents', () => {
  it('asks for the page by offset and limit, and returns it with the total', async () => {
    const seen: Request[] = []
    const body = { items: [], total: 7, offset: 50, limit: 25 }
    const client = createYadaClient({ baseUrl: 'http://yada.test', fetch: fakeFetch(200, body, seen) })

    const listed = await listDocuments(client, { offset: 50, limit: 25 })

    expect(listed).toEqual(body)
    expect(new URL(seen[0].url).searchParams.toString()).toBe('offset=50&limit=25')
  })

  it('asks for some statuses only, each one repeated as a parameter', async () => {
    const seen: Request[] = []
    const client = createYadaClient({
      baseUrl: 'http://yada.test',
      fetch: fakeFetch(200, { items: [], total: 0, offset: 0, limit: 50 }, seen),
    })

    await listDocuments(client, { status: ['queued', 'running'], limit: 10 })
    await listDocuments(client, { status: [] })

    expect(new URL(seen[0].url).searchParams.getAll('status')).toEqual(['queued', 'running'])
    expect(new URL(seen[0].url).searchParams.get('limit')).toBe('10')
    expect(seen[1].url).toBe('http://yada.test/api/v1/documents') // no statuses: every document
  })

  it('searches documents by name, with statuses too, and ignores a blank name', async () => {
    const seen: Request[] = []
    const client = createYadaClient({
      baseUrl: 'http://yada.test',
      fetch: fakeFetch(200, { items: [], total: 0, offset: 0, limit: 50 }, seen),
    })

    await listDocuments(client, { name: 'été', status: ['ready'] })
    await listDocuments(client, { name: '' })

    const params = new URL(seen[0].url).searchParams
    expect([params.get('name'), params.getAll('status')]).toEqual(['été', ['ready']])
    expect(seen[1].url).toBe('http://yada.test/api/v1/documents')
  })

  it('leaves the page to the API when none is asked for', async () => {
    const seen: Request[] = []
    const client = createYadaClient({
      baseUrl: 'http://yada.test',
      fetch: fakeFetch(200, { items: [], total: 0, offset: 0, limit: 50 }, seen),
    })

    await listDocuments(client)

    expect(seen[0].url).toBe('http://yada.test/api/v1/documents')
  })
})

describe("a document's block locations", () => {
  it('asks for every block in one request, each one repeated as a parameter', async () => {
    const seen: Request[] = []
    const located = { blocks: [{ block_id: 'b1', type: 'body', lines: [3, 4] }], missing: ['b2'] }
    const client = createYadaClient({ baseUrl: 'http://yada.test', fetch: fakeFetch(200, located, seen) })

    expect(await getBlockLocations(client, 'd1', ['b1', 'b2'])).toEqual(located)
    expect(new URL(seen[0].url).pathname).toBe('/api/v1/documents/d1/locations')
    expect(new URL(seen[0].url).searchParams.getAll('block')).toEqual(['b1', 'b2'])
  })
})

describe("a document's original file", () => {
  it('is served under the document, its ID escaped', () => {
    expect(documentFileUrl('d1')).toBe('/api/v1/documents/d1/file')
    expect(documentFileUrl('a/b', 'http://yada.test')).toBe('http://yada.test/api/v1/documents/a%2Fb/file')
  })
})

describe('errorMessage', () => {
  it("says what went wrong: an error's message, the API's for an ApiError, or the value thrown", () => {
    expect(errorMessage(new ApiError(409, 'the document is being ingested'))).toBe('the document is being ingested')
    expect(errorMessage(new Error('offline'))).toBe('offline')
    expect(errorMessage('timeout')).toBe('timeout')
  })
})
