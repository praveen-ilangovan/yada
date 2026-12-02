// What each change makes stale, in one place (ADR 0012): after an action the API has accepted, these invalidate the
// queries that may show its effect, and those on screen are read again. Each says exactly what it touches.
//
// They never fail: invalidating does not throw when a list cannot be read again (that list shows its own error), so
// an action's outcome is its own, whatever happens to the refresh that follows.
import type { QueryClient } from '@tanstack/react-query'

import { queryFilters, queryKeys } from './queryKeys'

export const invalidate = {
  /** A document was uploaded, or a failed one's ingestion restarted: something is processing. The document lists
   * change, and the processing refresh is asked again, which restarts it. */
  async ingestionStarted(queryClient: QueryClient): Promise<void> {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.documents.lists }),
      queryClient.invalidateQueries({ queryKey: queryKeys.processing }),
    ])
  },

  /** The processing refresh answered (ADR 0012): any document's status may have changed, wherever it is listed. */
  async processingAnswered(queryClient: QueryClient): Promise<void> {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.documents.lists }),
      queryClient.invalidateQueries(queryFilters.everyCollectionsDocuments),
    ])
  },

  /** Document `id` was deleted: it leaves every document list, and every collection it was in (their counts and
   * documents change, also as other documents' memberships show them). What was read of its memberships is dropped. */
  async documentDeleted(queryClient: QueryClient, id: string): Promise<void> {
    queryClient.removeQueries({ queryKey: queryKeys.documents.collectionsOf(id) })
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.documents.lists }),
      queryClient.invalidateQueries({ queryKey: queryKeys.collections.all }),
      queryClient.invalidateQueries(queryFilters.everyDocumentsCollections),
    ])
  },

  /** A collection was created: it joins the lists of collections. */
  async collectionCreated(queryClient: QueryClient): Promise<void> {
    await queryClient.invalidateQueries({ queryKey: queryKeys.collections.lists })
  },

  /** Collection `id` was renamed: the lists of collections, the collection itself, and every document's memberships
   * (which show its name). */
  async collectionRenamed(queryClient: QueryClient, id: string): Promise<void> {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.collections.lists }),
      queryClient.invalidateQueries({ queryKey: queryKeys.collections.one(id), exact: true }),
      queryClient.invalidateQueries(queryFilters.everyDocumentsCollections),
    ])
  },

  /** A document joined or left collection `collectionId`: the collection's count (in the lists and on its own), its
   * documents, and every document's memberships (the document's own, and the others', which show the count). */
  async membershipChanged(queryClient: QueryClient, collectionId: string): Promise<void> {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.collections.lists }),
      queryClient.invalidateQueries({ queryKey: queryKeys.collections.one(collectionId) }),
      queryClient.invalidateQueries(queryFilters.everyDocumentsCollections),
    ])
  },
}
