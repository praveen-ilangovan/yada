// Documents: upload, list, read, delete, and retry their ingestion (`/api/v1/documents`).
import type { BlockLocations, Document, ProcessingStatus } from '../domain/documents.ts'
import type { PaginatedResponse, PaginationParams } from '../pagination.ts'
import { apiError, type YadaClient } from './client.ts'
import { nameQuery, type NameFilter } from './search.ts'

/** Upload a file: it is stored, its document created and its ingestion queued. */
export async function uploadDocument(client: YadaClient, file: File): Promise<Document> {
  const { data, error, response } = await client.POST('/api/v1/documents', {
    body: { file: file as unknown as string }, // the generated type says string (binary); the body is multipart
    bodySerializer: () => {
      const form = new FormData()
      form.append('file', file, file.name)
      return form
    },
  })
  if (data === undefined) throw apiError(response, error)
  return data
}

/** Which documents a list shows: all of them when neither `status` nor `name` is given (or both are empty). */
export interface DocumentFilters extends NameFilter {
  /** Only the documents with one of these statuses, e.g. `['queued', 'running']`. */
  status?: ProcessingStatus[]
}

/**
 * A page of the documents, newest first, with their processing status, and how many match. With `status`, only the
 * documents with one of those statuses; with `name`, only those whose file name contains it; the total counts the
 * documents that match.
 */
export async function listDocuments(
  client: YadaClient,
  page: PaginationParams & DocumentFilters = {},
): Promise<PaginatedResponse<Document>> {
  const { status, name, ...paging } = page
  const query = { ...paging, ...(status && status.length > 0 ? { status } : {}), ...nameQuery(name) }
  const { data, error, response } = await client.GET('/api/v1/documents', { params: { query } })
  if (data === undefined) throw apiError(response, error)
  return data
}

export async function getDocument(client: YadaClient, id: string): Promise<Document> {
  const { data, error, response } = await client.GET('/api/v1/documents/{document_id}', {
    params: { path: { document_id: id } },
  })
  if (data === undefined) throw apiError(response, error)
  return data
}

/** Where blocks `blockIds` of document `id` are in its source, as stored when it was parsed (for Markdown, the lines
 * that show each), in one request; those that are not its blocks are listed as `missing`. Fails with 404 when the
 * document does not exist. */
export async function getBlockLocations(client: YadaClient, id: string, blockIds: readonly string[]): Promise<BlockLocations> {
  const { data, error, response } = await client.GET('/api/v1/documents/{document_id}/locations', {
    params: { path: { document_id: id }, query: { block: [...blockIds] } },
  })
  if (data === undefined) throw apiError(response, error)
  return data
}

/** Delete a document, removing it from its collections. Refused (409) while its ingestion runs. */
export async function deleteDocument(client: YadaClient, id: string): Promise<void> {
  const { error, response } = await client.DELETE('/api/v1/documents/{document_id}', {
    params: { path: { document_id: id } },
  })
  if (!response.ok) throw apiError(response, error)
}

/**
 * Request a document's ingestion. A failed document restarts from the beginning (what its earlier runs stored is
 * cleared); a queued, running or ready one is left as it is. Either way the document is returned as it now is.
 */
export async function retryIngestion(client: YadaClient, id: string): Promise<Document> {
  const { data, error, response } = await client.POST('/api/v1/documents/{document_id}/ingestion', {
    params: { path: { document_id: id } },
  })
  if (data === undefined) throw apiError(response, error)
  return data
}

/**
 * Where document `id`'s original file is served, for a viewer that loads it itself (PDF.js reads it in byte
 * ranges). Same origin unless `baseUrl` says otherwise.
 */
export function documentFileUrl(id: string, baseUrl = ''): string {
  return `${baseUrl}/api/v1/documents/${encodeURIComponent(id)}/file`
}
