// Every query's key, in one place, so invalidation reaches exactly what it should (ADR 0012). A key starts with what
// it reads; invalidating a prefix invalidates every query under it, whatever its filters.
import type { DocumentFilters, NameFilter } from '@yada/core'

export const queryKeys = {
  documents: {
    /** Every list of documents, whatever its filters and however many of its pages are loaded. */
    lists: ['documents', 'list'] as const,
    list: (filters: DocumentFilters = {}) => ['documents', 'list', filters] as const,
  },
  collections: {
    /** Every list of collections. */
    lists: ['collections', 'list'] as const,
    list: (filters: NameFilter = {}) => ['collections', 'list', filters] as const,
  },
  /** Whether any document's ingestion is queued or running, anywhere in the library. Kept apart from `documents`, so
   * refreshing the documents never refreshes it. */
  processing: ['processing'] as const,
}
