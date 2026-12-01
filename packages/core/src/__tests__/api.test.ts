import { describe, expect, it } from 'vitest'
import { ApiError, createYadaClient } from '../api/client.ts'
import { deleteDocument, uploadDocument } from '../api/documents.ts'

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
