// The HTTP client for YADA's API, typed by the generated OpenAPI types.
import createClient from 'openapi-fetch'
import type { paths } from '../types/api.generated.ts'

export type YadaClient = ReturnType<typeof createYadaClient>

export interface ClientOptions {
  /** Where the API is served. '' (the default) means the page's own origin, as in development (Vite proxies /api). */
  baseUrl?: string
  fetch?: typeof globalThis.fetch
}

export function createYadaClient({ baseUrl = '', fetch }: ClientOptions = {}) {
  return createClient<paths>({ baseUrl, ...(fetch ? { fetch } : {}) })
}

/** An API call that failed: the HTTP status and the API's message (its `detail`). */
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

/** What went wrong, in words, whatever was thrown: an Error's message (an ApiError's is the API's), or the value. */
export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}

/** The ApiError for a failed response: the API's `detail` when it gives one. */
export function apiError(response: Response, body: unknown): ApiError {
  const detail = (body as { detail?: unknown } | undefined)?.detail
  const message = typeof detail === 'string' ? detail : `request failed (${response.status} ${response.statusText})`
  return new ApiError(response.status, message)
}

/**
 * Whether a failed call may succeed if made again unchanged: the API could not be reached (a network failure, not an
 * ApiError) or failed itself (5xx: an error, or the API restarting). Not an answer about the request (4xx).
 */
export function isTransientError(error: unknown): boolean {
  return !(error instanceof ApiError) || error.status >= 500
}
