// Every query's key, in one place, so invalidation reaches exactly what it should (ADR 0012). A key starts with what
// it reads; invalidating a prefix invalidates every query under it, whatever its filters.
import type { DocumentFilters, NameFilter } from '@yada/core'

export const queryKeys = {
  documents: {
    /** Every list of documents, whatever its filters and however many of its pages are loaded. */
    lists: ['documents', 'list'] as const,
    list: (filters: DocumentFilters = {}) => ['documents', 'list', filters] as const,
    /** The collections document `id` is in (the picker's memberships). */
    collectionsOf: (id: string) => ['documents', id, 'collections'] as const,
  },
  collections: {
    /** Everything read about collections: their lists, each collection, and each one's documents. */
    all: ['collections'] as const,
    /** Every list of collections. */
    lists: ['collections', 'list'] as const,
    list: (filters: NameFilter = {}) => ['collections', 'list', filters] as const,
    /** Collection `id`, and (under it) its documents. */
    one: (id: string) => ['collections', id] as const,
    documents: (id: string, filters: NameFilter = {}) => ['collections', id, 'documents', filters] as const,
  },
  /** Whether any document's ingestion is queued or running, anywhere in the library. Kept apart from `documents`, so
   * refreshing the documents never refreshes it. */
  processing: ['processing'] as const,
}
