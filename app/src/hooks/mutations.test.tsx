import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { describe, expect, it } from 'vitest'

import { createQueryClient } from '@/data/queryClient'
import { queryKeys } from '@/data/queryKeys'
import { answer, json, requests } from '@/test/api'

import {
  useAddToCollection,
  useCreateCollection,
  useRemoveFromCollection,
  useRenameCollection,
} from './useCollectionMutations'
import { useDeleteDocument, useRetryIngestion, useUploadDocument } from './useDocumentMutations'

const DOCUMENT = { id: 'd1', name: 'a.md', file_type: 'md', created_at: 'now', processing: { status: 'queued' } }
const COLLECTION = { id: 'c1', name: 'Research', created_at: 'now', document_count: 1 }

/** A cache holding the queries a mutation may touch, and a wrapper that provides it. */
function cache() {
  const queryClient: QueryClient = createQueryClient()
  for (const key of [
    queryKeys.documents.list(),
    queryKeys.collections.list(),
    queryKeys.collections.one('c1'),
    queryKeys.documents.collectionsOf('d1'),
    queryKeys.processing,
  ]) {
    queryClient.setQueryData(key, 'cached')
  }
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  )
  const invalidated = (key: readonly unknown[]) => queryClient.getQueryState(key)?.isInvalidated ?? false
  return { queryClient, wrapper, invalidated }
}

/** The one request the mutation made: method, path, and JSON body if any. */
async function sent() {
  const [request] = requests
  const body = request.headers.get('content-type')?.includes('json') ? await request.clone().json() : undefined
  return [request.method, new URL(request.url).pathname, body]
}

describe('document mutations', () => {
  it('upload a file, then refresh the document lists and restart the processing refresh', async () => {
    answer(() => json(DOCUMENT, 201))
    const { wrapper, invalidated } = cache()
    const { result } = renderHook(() => useUploadDocument(), { wrapper })

    expect(await result.current.mutateAsync(new File(['#'], 'a.md'))).toEqual(DOCUMENT)

    expect((await sent()).slice(0, 2)).toEqual(['POST', '/api/v1/documents'])
    expect([invalidated(queryKeys.documents.list()), invalidated(queryKeys.processing)]).toEqual([true, true])
    expect(invalidated(queryKeys.collections.list())).toBe(false)
  })

  it('retry an ingestion, with the same policy as an upload', async () => {
    answer(() => json(DOCUMENT, 202))
    const { wrapper, invalidated } = cache()
    const { result } = renderHook(() => useRetryIngestion(), { wrapper })

    await result.current.mutateAsync('d1')

    expect((await sent()).slice(0, 2)).toEqual(['POST', '/api/v1/documents/d1/ingestion'])
    expect(invalidated(queryKeys.processing)).toBe(true)
  })

  it('delete a document, then refresh the documents and the collections, and drop its memberships', async () => {
    answer(() => new Response(null, { status: 204 }))
    const { queryClient, wrapper, invalidated } = cache()
    const { result } = renderHook(() => useDeleteDocument(), { wrapper })

    await result.current.mutateAsync('d1')

    expect((await sent()).slice(0, 2)).toEqual(['DELETE', '/api/v1/documents/d1'])
    expect([invalidated(queryKeys.documents.list()), invalidated(queryKeys.collections.list())]).toEqual([true, true])
    expect(queryClient.getQueryState(queryKeys.documents.collectionsOf('d1'))).toBeUndefined()
  })

  it('leave the cache alone when the API refuses, and reject with its reason', async () => {
    answer(() => json({ detail: 'the document is being ingested' }, 409))
    const { wrapper, invalidated } = cache()
    const { result } = renderHook(() => useDeleteDocument(), { wrapper })

    await expect(result.current.mutateAsync('d1')).rejects.toThrow('the document is being ingested')
    expect([invalidated(queryKeys.documents.list()), invalidated(queryKeys.collections.list())]).toEqual([false, false])
  })
})

describe('collection mutations', () => {
  it('create a collection, then refresh the lists of collections', async () => {
    answer(() => json(COLLECTION, 201))
    const { wrapper, invalidated } = cache()
    const { result } = renderHook(() => useCreateCollection(), { wrapper })

    await result.current.mutateAsync('Research')

    expect(await sent()).toEqual(['POST', '/api/v1/collections', { name: 'Research', document_ids: [] }])
    expect([invalidated(queryKeys.collections.list()), invalidated(queryKeys.documents.list())]).toEqual([true, false])
  })

  it('rename a collection, then refresh the lists and the collection', async () => {
    answer(() => json({ ...COLLECTION, name: 'Field notes' }))
    const { wrapper, invalidated } = cache()
    const { result } = renderHook(() => useRenameCollection(), { wrapper })

    await result.current.mutateAsync({ id: 'c1', name: 'Field notes' })

    expect(await sent()).toEqual(['PATCH', '/api/v1/collections/c1', { name: 'Field notes' }])
    expect([invalidated(queryKeys.collections.list()), invalidated(queryKeys.collections.one('c1'))]).toEqual([
      true,
      true,
    ])
  })

  it.each([
    [[], false],
    [['d1'], true],
  ])('add a document to a collection (added: %j), then refresh the counts and memberships', async (added, isNew) => {
    answer(() => json({ added }))
    const { wrapper, invalidated } = cache()
    const { result } = renderHook(() => useAddToCollection(), { wrapper })

    expect(await result.current.mutateAsync({ collectionId: 'c1', documentId: 'd1' })).toBe(isNew)

    expect(await sent()).toEqual(['POST', '/api/v1/collections/c1/documents', { document_ids: ['d1'] }])
    expect([
      invalidated(queryKeys.collections.list()),
      invalidated(queryKeys.collections.one('c1')),
      invalidated(queryKeys.documents.collectionsOf('d1')),
    ]).toEqual([true, true, true])
  })

  it('remove a document from a collection, with the same policy as adding one', async () => {
    answer(() => new Response(null, { status: 204 }))
    const { wrapper, invalidated } = cache()
    const { result } = renderHook(() => useRemoveFromCollection(), { wrapper })

    await result.current.mutateAsync({ collectionId: 'c1', documentId: 'd1' })

    expect((await sent()).slice(0, 2)).toEqual(['DELETE', '/api/v1/collections/c1/documents/d1'])
    expect(invalidated(queryKeys.documents.collectionsOf('d1'))).toBe(true)
  })
})
