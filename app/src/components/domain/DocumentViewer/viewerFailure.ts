// Why a document viewer cannot show its document, kept apart from how it says so (ViewerStatus): a failure classified
// by what failed (its HTTP status where there is one, never its words), and the document it is about.
import { ApiError, errorMessage } from '@yada/core'
import { createContext } from 'react'

/** Why a document cannot be shown: its file was not found (404), its document is known to be gone, or another
 * failure (its message). */
export type ViewerFailure =
  | { kind: 'file-not-found' }
  | { kind: 'document-deleted' }
  | { kind: 'failed'; message: string }

/** Why a file was not found, once asked: its document is still there (the original file is missing), or the document
 * is gone; `null` when that cannot be told. */
export type WhyNotFound = () => Promise<'file-missing' | 'document-deleted' | null>

/** The document a viewer shows, for its messages: its name, and how to tell why its file was not found. */
export const ViewerDocument = createContext<{ name: string | null; whyNotFound?: WhyNotFound }>({ name: null })

/** A failure to read a document's file, from what failed: an API error (its status), PDF.js's (its status alone), or
 * anything else (its message). */
export function viewerFailure(error: unknown): ViewerFailure {
  const status =
    error instanceof ApiError ? error.status : (error as { status?: unknown } | null)?.status
  if (status === 404) return { kind: 'file-not-found' }
  if (error instanceof ApiError) return { kind: 'failed', message: error.message }
  if (typeof status === 'number') return { kind: 'failed', message: `the file could not be read (${status})` }
  return { kind: 'failed', message: errorMessage(error) }
}
