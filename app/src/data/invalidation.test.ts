import { QueryClient } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'

import { invalidate } from './invalidation'
import { queryKeys } from './queryKeys'

/** One cached query of every kind the app reads, with a name to report it by. */
const QUERIES = {
  documents: queryKeys.documents.list(),
  failedDocuments: queryKeys.documents.list({ status: ['failed'] }),
  'd1 collections': queryKeys.documents.collectionsOf('d1'),
  'd2 collections': queryKeys.documents.collectionsOf('d2'),
  collections: queryKeys.collections.list(),
  searchedCollections: queryKeys.collections.list({ name: 'res' }),
  c1: queryKeys.collections.one('c1'),
  'c1 documents': queryKeys.collections.documents('c1'),
  'c1 documents searched': queryKeys.collections.documents('c1', { name: 'rep' }),
  c2: queryKeys.collections.one('c2'),
  'c2 documents': queryKeys.collections.documents('c2'),
  processing: queryKeys.processing,
} as const

type Name = keyof typeof QUERIES

/** Run `policy` on a cache holding every query, and say which were invalidated and which were dropped. */
async function affected(policy: (queryClient: QueryClient) => Promise<void>) {
  const queryClient = new QueryClient()
  for (const key of Object.values(QUERIES)) queryClient.setQueryData(key, 'cached')
  await policy(queryClient)
  const names = Object.keys(QUERIES) as Name[]
  return {
    invalidated: names.filter((name) => queryClient.getQueryState(QUERIES[name])?.isInvalidated),
    dropped: names.filter((name) => queryClient.getQueryState(QUERIES[name]) === undefined),
  }
}

describe('invalidation policies', () => {
  it('after an upload or a retry: every document list, and the processing refresh (restarting it)', async () => {
    expect(await affected(invalidate.ingestionStarted)).toEqual({
      invalidated: ['documents', 'failedDocuments', 'processing'],
      dropped: [],
    })
  })

  it("after a processing answer: every list of documents, a collection's too, but not the refresh itself", async () => {
    expect(await affected((client) => invalidate.processingAnswered(client))).toEqual({
      invalidated: ['documents', 'failedDocuments', 'c1 documents', 'c1 documents searched', 'c2 documents'],
      dropped: [],
    })
  })

  it('after a processing answer while ingesting: the collections and memberships too (the default collection grows)', async () => {
    const { invalidated } = await affected((client) => invalidate.processingAnswered(client, true))
    expect(invalidated).toEqual(expect.arrayContaining(['collections', 'searchedCollections', 'd2 collections']))
  })

  it("after a deletion: every document list, everything about collections and every document's memberships; its own are dropped", async () => {
    expect(await affected((client) => invalidate.documentDeleted(client, 'd1'))).toEqual({
      invalidated: [
        'documents',
        'failedDocuments',
        'd2 collections',
        'collections',
        'searchedCollections',
        'c1',
        'c1 documents',
        'c1 documents searched',
        'c2',
        'c2 documents',
      ],
      dropped: ['d1 collections'],
    })
  })

  it("after a deletion: every conversation and every turn's details, whichever session, but not the sessions", async () => {
    const queryClient = new QueryClient()
    const keys = {
      conversation: queryKeys.sessions.conversation('s1'),
      details: queryKeys.sessions.turnDetails('s2', 1, 'finished/3'),
      session: queryKeys.sessions.one('s1'),
    }
    for (const key of Object.values(keys)) queryClient.setQueryData(key, 'cached')

    await invalidate.documentDeleted(queryClient, 'd1')

    expect(Object.entries(keys).map(([name, key]) => [name, queryClient.getQueryState(key)?.isInvalidated])).toEqual([
      ['conversation', true],
      ['details', true],
      ['session', false],
    ])
  })

  it('after a collection is created: the lists of collections', async () => {
    expect(await affected(invalidate.collectionCreated)).toEqual({
      invalidated: ['collections', 'searchedCollections'],
      dropped: [],
    })
  })

  it("after a rename: the lists of collections, that collection (not its documents) and every document's memberships", async () => {
    expect(await affected((client) => invalidate.collectionRenamed(client, 'c1'))).toEqual({
      invalidated: ['d1 collections', 'd2 collections', 'collections', 'searchedCollections', 'c1'],
      dropped: [],
    })
  })

  it("after a membership change: the collections' counts, that collection and its documents, and every document's memberships", async () => {
    expect(await affected((client) => invalidate.membershipChanged(client, 'c1'))).toEqual({
      invalidated: [
        'd1 collections',
        'd2 collections',
        'collections',
        'searchedCollections',
        'c1',
        'c1 documents',
        'c1 documents searched',
      ],
      dropped: [],
    })
  })
})
