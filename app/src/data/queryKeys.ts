// Every query's key, in one place, so invalidation reaches exactly what it should (ADR 0012). A key starts with what
// it reads; invalidating a prefix invalidates every query under it, whatever its filters.
import type { DocumentFilters, EligibleFilter, NameFilter } from '@yada/core'

export const queryKeys = {
  documents: {
    /** Every list of documents, whatever its filters and however many of its pages are loaded. */
    lists: ['documents', 'list'] as const,
    list: (filters: DocumentFilters = {}) => ['documents', 'list', filters] as const,
    /** Document `id` on its own (the evidence viewer's), and (under it) its memberships. */
    one: (id: string) => ['documents', id] as const,
    /** Where blocks `blockIds` of document `id` are in its source (the evidence viewer's highlights). */
    locations: (id: string, blockIds: readonly string[]) => ['documents', id, 'locations', blockIds] as const,
    /** The collections document `id` is in (the picker's memberships). */
    collectionsOf: (id: string) => ['documents', id, 'collections'] as const,
  },
  collections: {
    /** Everything read about collections: their lists, each collection, and each one's documents. */
    all: ['collections'] as const,
    /** Every list of collections. */
    lists: ['collections', 'list'] as const,
    /** With `eligible`, only those a session can investigate (with documents). */
    list: (filters: NameFilter & EligibleFilter = {}) => ['collections', 'list', filters] as const,
    /** Collection `id`, and (under it) its documents. */
    one: (id: string) => ['collections', id] as const,
    documents: (id: string, filters: NameFilter = {}) => ['collections', id, 'documents', filters] as const,
    /** Collection `id`'s first documents, previewing it: under its documents, so whatever reaches them reaches it. */
    preview: (id: string) => ['collections', id, 'documents', 'preview'] as const,
  },
  sessions: {
    /** Every list of sessions (Recents). */
    lists: ['sessions', 'list'] as const,
    /** Session `id`, and (under it) its conversation and the following of its progress. */
    one: (id: string) => ['sessions', id] as const,
    /** Session `id`'s conversation: the one representation of it in the cache, which following updates in place. */
    conversation: (id: string) => ['sessions', id, 'conversation'] as const,
    /** Following session `id`'s investigation: its progress, applied to the conversation (never shown itself). */
    progress: (id: string) => ['sessions', id, 'progress'] as const,
    /** Turn `number` of session `id` in detail, as it was when the conversation showed it at `revision` (its state and
     * how many steps it had): a turn that changes since is read again; one that does not, never. */
    turnDetails: (id: string, number: number, revision: string) =>
      ['sessions', id, 'turns', number, 'details', revision] as const,
  },
  /** Whether any document's ingestion is queued or running, anywhere in the library. Kept apart from `documents`, so
   * refreshing the documents never refreshes it. */
  processing: ['processing'] as const,
  models: {
    /** The models to choose from, with their availability as last read. */
    list: ['models', 'list'] as const,
    /** The investigator and the curator selected (remembered as chosen). */
    preferences: ['models', 'preferences'] as const,
  },
}

/** A query, as a filter's predicate sees it. */
type Query = { queryKey: readonly unknown[] }

/**
 * Filters for queries no key prefix reaches, because the part that varies (an ID) comes before what they read: for
 * invalidating all of them, whichever document or collection.
 */
export const queryFilters = {
  /** Every collection's documents (`collections.documents(id, …)`), whichever collection. */
  everyCollectionsDocuments: {
    predicate: ({ queryKey }: Query) => queryKey[0] === 'collections' && queryKey[2] === 'documents',
  },
  /** Every session's conversation (`sessions.conversation(id)`), whichever session. */
  everyConversation: {
    predicate: ({ queryKey }: Query) => queryKey[0] === 'sessions' && queryKey[2] === 'conversation',
  },
  /** Every turn's details (`sessions.turnDetails(id, …)`), whichever session. */
  everyTurnDetails: {
    predicate: ({ queryKey }: Query) => queryKey[0] === 'sessions' && queryKey[2] === 'turns' && queryKey[4] === 'details',
  },
  /** Every document's memberships (`documents.collectionsOf(id)`), whichever document. */
  everyDocumentsCollections: {
    predicate: ({ queryKey }: Query) => queryKey[0] === 'documents' && queryKey[2] === 'collections',
  },
}
