// Collections (`/api/v1/collections`): listing and creating them. The rest of the API is not used by a frontend yet.
import type { Collection } from '../domain/collections.ts'
import type { PaginatedResponse, PaginationParams } from '../pagination.ts'
import { apiError, type YadaClient } from './client.ts'
import { nameQuery, type NameFilter } from './search.ts'

/**
 * A page of the collections, newest first, each with its number of documents, and how many there are; with `name`,
 * only those whose name contains it (the total counts those).
 */
export async function listCollections(
  client: YadaClient,
  page: PaginationParams & NameFilter = {},
): Promise<PaginatedResponse<Collection>> {
  const { name, ...paging } = page
  const query = { ...paging, ...nameQuery(name) }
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
