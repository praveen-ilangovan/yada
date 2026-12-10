// Collections (`/api/v1/collections`): listing, creating, reading and renaming them, their documents, and which
// collections a document is in. Membership rules are the API's: these only call it.
import type { Collection } from '../domain/collections.ts'
import type { Document } from '../domain/documents.ts'
import type { PaginatedResponse, PaginationParams } from '../pagination.ts'
import { apiError, type YadaClient } from './client.ts'
import { nameQuery, type NameFilter } from './search.ts'

/** Only the collections a session can investigate: those with documents (ADR 0013). */
export interface EligibleFilter {
  eligible?: boolean
}

/**
 * A page of the collections, newest first, each with its number of documents, and how many there are; with `name`,
 * only those whose name contains it, and with `eligible`, only those with documents (the total counts those).
 */
export async function listCollections(
  client: YadaClient,
  page: PaginationParams & NameFilter & EligibleFilter = {},
): Promise<PaginatedResponse<Collection>> {
  const { name, eligible, ...paging } = page
  const query = { ...paging, ...nameQuery(name), ...(eligible ? { eligible: true } : {}) }
  const { data, error, response } = await client.GET('/api/v1/collections', { params: { query } })
  if (data === undefined) throw apiError(response, error)
  return data
}

/** Create an empty collection named `name`. Fails with the API's reason, e.g. a name too short or too long (422). */
export async function createCollection(client: YadaClient, name: string): Promise<Collection> {
  const { data, error, response } = await client.POST('/api/v1/collections', { body: { name, document_ids: [] } })
  if (data === undefined) throw apiError(response, error)
  return data
}

/** Collection `id`, with its number of documents. Fails with 404 when it does not exist. */
export async function getCollection(client: YadaClient, id: string): Promise<Collection> {
  const { data, error, response } = await client.GET('/api/v1/collections/{collection_id}', {
    params: { path: { collection_id: id } },
  })
  if (data === undefined) throw apiError(response, error)
  return data
}

/**
 * Give collection `id` the name `name`; it keeps its ID, documents and sessions. Fails with the API's reason, e.g.
 * a name too short or too long (422), or 404.
 */
export async function renameCollection(client: YadaClient, id: string, name: string): Promise<Collection> {
  const { data, error, response } = await client.PATCH('/api/v1/collections/{collection_id}', {
    params: { path: { collection_id: id } },
    body: { name },
  })
  if (data === undefined) throw apiError(response, error)
  return data
}

/**
 * Delete collection `id`; its documents are kept, and leave only this collection. Refused (409, with the API's reason)
 * while investigation sessions belong to it; 404 when it does not exist.
 */
export async function deleteCollection(client: YadaClient, id: string): Promise<void> {
  const { error, response } = await client.DELETE('/api/v1/collections/{collection_id}', {
    params: { path: { collection_id: id } },
  })
  if (!response.ok) throw apiError(response, error)
}

/**
 * A page of collection `id`'s documents, the most recently added first, with their processing status, and how many
 * there are; with `name`, only those whose file name contains it. Fails with 404 when the collection does not exist.
 */
export async function listCollectionDocuments(
  client: YadaClient,
  id: string,
  page: PaginationParams & NameFilter = {},
): Promise<PaginatedResponse<Document>> {
  const { name, ...paging } = page
  const { data, error, response } = await client.GET('/api/v1/collections/{collection_id}/documents', {
    params: { path: { collection_id: id }, query: { ...paging, ...nameQuery(name) } },
  })
  if (data === undefined) throw apiError(response, error)
  return data
}

/**
 * Add `documentIds` to collection `id`, and return those that were not already in it (the others are left as they
 * are). Only ready documents can join: otherwise nothing is added and the API says why (409).
 */
export async function addDocumentsToCollection(
  client: YadaClient,
  id: string,
  documentIds: string[],
): Promise<string[]> {
  const { data, error, response } = await client.POST('/api/v1/collections/{collection_id}/documents', {
    params: { path: { collection_id: id } },
    body: { document_ids: documentIds },
  })
  if (data === undefined) throw apiError(response, error)
  return data.added
}

/** Take document `documentId` out of collection `id`; the document itself is kept. 404 when it is not in it. */
export async function removeDocumentFromCollection(
  client: YadaClient,
  id: string,
  documentId: string,
): Promise<void> {
  const { error, response } = await client.DELETE('/api/v1/collections/{collection_id}/documents/{document_id}', {
    params: { path: { collection_id: id, document_id: documentId } },
  })
  if (!response.ok) throw apiError(response, error)
}

/**
 * A page of the collections document `documentId` is in, newest first (as `listCollections` orders them), each with
 * its number of documents, and how many there are. Fails with 404 when the document does not exist.
 */
export async function listDocumentCollections(
  client: YadaClient,
  documentId: string,
  page: PaginationParams = {},
): Promise<PaginatedResponse<Collection>> {
  const { data, error, response } = await client.GET('/api/v1/documents/{document_id}/collections', {
    params: { path: { document_id: documentId }, query: page },
  })
  if (data === undefined) throw apiError(response, error)
  return data
}
