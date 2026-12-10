// What each change makes stale, in one place (ADR 0012): after an action the API has accepted, these invalidate the
// queries that may show its effect, and those on screen are read again. Each says exactly what it touches.
//
// They never fail: invalidating does not throw when a list cannot be read again (that list shows its own error), so
// an action's outcome is its own, whatever happens to the refresh that follows.
import {
  newerInvestigation,
  withSession,
  type Conversation,
  type ModelPreferences,
  type Session,
} from '@yada/core'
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

  /** The processing refresh answered (ADR 0012): any document's status may have changed, wherever it is listed. With
   * `ingesting` (something is processing, or just was), a document may also have become ready and so joined the
   * default collection (ADR 0009): the lists of collections (their counts, which can be analysed) and the documents'
   * memberships are read again too. */
  async processingAnswered(queryClient: QueryClient, ingesting = false): Promise<void> {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.documents.lists }),
      queryClient.invalidateQueries(queryFilters.everyCollectionsDocuments),
      ...(ingesting
        ? [
            queryClient.invalidateQueries({ queryKey: queryKeys.collections.lists }),
            queryClient.invalidateQueries(queryFilters.everyDocumentsCollections),
          ]
        : []),
    ])
  },

  /** Document `id` was deleted: it leaves every document list, and every collection it was in (their counts and
   * documents change, also as other documents' memberships show them). What was read of it, memberships included, is
   * dropped.
   * Conversations that cite it now show those sources as unavailable, and turns' details also what was presented of it. */
  async documentDeleted(queryClient: QueryClient, id: string): Promise<void> {
    queryClient.removeQueries({ queryKey: queryKeys.documents.one(id) }) // with its memberships
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.documents.lists }),
      queryClient.invalidateQueries({ queryKey: queryKeys.collections.all }),
      queryClient.invalidateQueries(queryFilters.everyDocumentsCollections),
      queryClient.invalidateQueries(queryFilters.everyConversation),
      queryClient.invalidateQueries(queryFilters.everyTurnDetails),
    ])
  },

  /** A collection was created: it joins the lists of collections. */
  async collectionCreated(queryClient: QueryClient): Promise<void> {
    await queryClient.invalidateQueries({ queryKey: queryKeys.collections.lists })
  },

  /** Collection `id` was renamed: the lists of collections, the collection itself, every document's memberships, and
   * the sessions (all of which show its name). */
  async collectionRenamed(queryClient: QueryClient, id: string): Promise<void> {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.collections.lists }),
      queryClient.invalidateQueries({ queryKey: queryKeys.collections.one(id), exact: true }),
      queryClient.invalidateQueries(queryFilters.everyDocumentsCollections),
      queryClient.invalidateQueries({ queryKey: ['sessions'] }),
    ])
  },

  /** Collection `id` was deleted (its documents are kept): it leaves the lists of collections, what was read of it is
   * dropped, and every document's memberships may have changed. */
  async collectionDeleted(queryClient: QueryClient, id: string): Promise<void> {
    queryClient.removeQueries({ queryKey: queryKeys.collections.one(id) }) // with its documents and preview
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.collections.lists }),
      queryClient.invalidateQueries(queryFilters.everyDocumentsCollections),
    ])
  },

  /** A model was chosen and remembered: the API returns the selection as it now is, which replaces it. */
  modelsChosen(queryClient: QueryClient, preferences: ModelPreferences): void {
    queryClient.setQueryData(queryKeys.models.preferences, preferences)
  },

  /** A session was created: it joins Recents. */
  async sessionCreated(queryClient: QueryClient): Promise<void> {
    await queryClient.invalidateQueries({ queryKey: queryKeys.sessions.lists })
  },

  /**
   * An action on a session was accepted (renamed, asked, resumed, stopped), and the API returned it: it replaces the
   * session in its conversation and its own query (keeping the more recent investigation, should a read have
   * overtaken it), which starts or stops following it; Recents is read again (its title, its order, its
   * investigation).
   */
  async sessionUpdated(queryClient: QueryClient, session: Session): Promise<void> {
    queryClient.setQueryData<Conversation>(queryKeys.sessions.conversation(session.id), (shown) =>
      shown === undefined ? undefined : withSession(shown, session),
    )
    queryClient.setQueryData<Session>(queryKeys.sessions.one(session.id), (shown) =>
      shown === undefined
        ? undefined
        : { ...session, investigation: newerInvestigation(shown.investigation, session.investigation) },
    )
    await queryClient.invalidateQueries({ queryKey: queryKeys.sessions.lists })
  },

  /** Session `id`'s investigation is no longer queued or running: its conversation is read again (the answer and
   * sources the progress does not carry), with the session, and Recents. */
  async investigationEnded(queryClient: QueryClient, id: string): Promise<void> {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: queryKeys.sessions.conversation(id), exact: true }),
      queryClient.invalidateQueries({ queryKey: queryKeys.sessions.one(id), exact: true }),
      queryClient.invalidateQueries({ queryKey: queryKeys.sessions.lists }),
    ])
  },

  /** Session `id` was deleted: what was read of it is dropped, and it leaves Recents. */
  async sessionDeleted(queryClient: QueryClient, id: string): Promise<void> {
    queryClient.removeQueries({ queryKey: queryKeys.sessions.one(id) })
    await queryClient.invalidateQueries({ queryKey: queryKeys.sessions.lists })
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
